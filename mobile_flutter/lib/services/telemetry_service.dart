import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'package:battery_plus/battery_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:sensors_plus/sensors_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:wakelock_plus/wakelock_plus.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../math/sailing_math.dart';

class TelemetryService extends ChangeNotifier {
  String serverIp = '10.223.4.136';
  String serverPort = '8000';
  String boatId = 'RUS_101';
  String sailNumber = 'RUS 101';
  String role = 'racer';
  String boatClass = 'Optimist Carter';

  bool isRunning = false;
  bool isConnected = false;
  bool isSleeping = false;
  int batteryLevel = 100;
  int recordedPoints = 0;
  String lastStatusMsg = 'отов к выходу';

  double lat = 56.0915;
  double lon = 60.7302;
  double sogKnots = 0.0;
  double cogDeg = 0.0;
  double rawHeelDeg = 0.0;
  double rawRudderDeg = 0.0;
  double appWindDeg = 0.0;
  double heelOffset = 0.0;
  double rudderOffset = 0.0;

  double get heelDeg => double.parse((rawHeelDeg - heelOffset).toStringAsFixed(1));
  double get rudderDeg => double.parse((rawRudderDeg - rudderOffset).toStringAsFixed(1));
  double get sogKmh => sogKnots * 1.852;

  Map<String, dynamic> marks = {};
  Map<String, dynamic> allBoats = {};
  double startTimestamp = 0.0;
  double windDirDeg = 180.0;

  double distToStartLineM = 0.0;
  double distToMark1M = 0.0;
  double vmgKnots = 0.0;
  int tackCount = 0;
  int gybeCount = 0;
  double? _prevCog;

  String get polarAdvice {
    final diff = ((cogDeg - windDirDeg + 540) % 360) - 180;
    final absWindAngle = diff.abs();
    final targetAngle = boatClass.contains('Optimist') ? 45.0 : (boatClass.contains('SB20') ? 38.0 : 42.0);
    if (absWindAngle > 130) return '';
    final delta = absWindAngle - targetAngle;
    if (delta.abs() <= 4) return 'ТЬ';
    return delta > 0 ? 'СТСЬ (+${delta.round()}°)' : 'ТЬСЯ (${delta.round()}°)';
  }

  WebSocketChannel? _channel;
  RawDatagramSocket? _udpSocket;
  StreamSubscription<Position>? _gpsSub;
  StreamSubscription<AccelerometerEvent>? _accelSub;
  Timer? _tickTimer;
  Timer? _reconnectTimer;
  File? _trackFile;
  final Battery _battery = Battery();

  Future<void> loadSettings() async {
    final prefs = await SharedPreferences.getInstance();
    serverIp = prefs.getString('serverIp') ?? serverIp;
    serverPort = prefs.getString('serverPort') ?? serverPort;
    boatId = prefs.getString('boatId') ?? boatId;
    sailNumber = prefs.getString('sailNumber') ?? sailNumber;
    role = prefs.getString('role') ?? role;
    boatClass = prefs.getString('boatClass') ?? boatClass;
    heelOffset = prefs.getDouble('heelOffset') ?? 0.0;
    rudderOffset = prefs.getDouble('rudderOffset') ?? 0.0;
    notifyListeners();
  }

  Future<void> saveSettings({required String ip, required String port, required String id, required String sail, required String userRole}) async {
    serverIp = ip.trim();
    serverPort = port.trim();
    boatId = id.trim();
    sailNumber = sail.trim();
    role = userRole;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('serverIp', serverIp);
    await prefs.setString('serverPort', serverPort);
    await prefs.setString('boatId', boatId);
    await prefs.setString('sailNumber', sailNumber);
    await prefs.setString('role', role);
    notifyListeners();
  }

  Future<void> setBoatClass(String cls) async {
    boatClass = cls;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('boatClass', cls);
    notifyListeners();
  }

  Future<void> calibrateZero() async {
    heelOffset = rawHeelDeg;
    rudderOffset = rawRudderDeg;
    final prefs = await SharedPreferences.getInstance();
    await prefs.setDouble('heelOffset', heelOffset);
    await prefs.setDouble('rudderOffset', rudderOffset);
    lastStatusMsg = 'оль датчиков установлен!';
    notifyListeners();
  } Future<void> startSession() async { if (isRunning) return; isRunning = true; isSleeping = false; recordedPoints = 0; tackCount = 0; gybeCount = 0; await WakelockPlus.enable(); final dir = await getApplicationDocumentsDirectory(); _trackFile = File('${dir.path}/track_${boatId}_${DateTime.now().millisecondsSinceEpoch}.jsonl'); var perm = await Geolocator.checkPermission(); if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission(); _gpsSub = Geolocator.getPositionStream(locationSettings: const LocationSettings(accuracy: LocationAccuracy.bestForNavigation)).listen((pos) { lat = pos.latitude; lon = pos.longitude; sogKnots = pos.speed * 1.94384; if (pos.heading >= 0 && sogKnots > 0.3) { _checkManeuver(pos.heading); cogDeg = pos.heading; } _recalcTactics(); }); _accelSub = accelerometerEventStream().listen((ev) { final deg = atan2(ev.x, sqrt(ev.y * ev.y + ev.z * ev.z)) * 180.0 / pi; rawHeelDeg = rawHeelDeg * 0.8 + deg * 0.2; }); try { _udpSocket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 8888); _udpSocket?.listen((e) { if (e == RawSocketEvent.read) { final dg = _udpSocket?.receive(); if (dg != null) _parseSignalK(utf8.decode(dg.data, allowMalformed: true)); } }); } catch (_) {} _connectWebSocket(); _tickTimer = Timer.periodic(const Duration(seconds: 1), (_) => _onSecondTick()); } void _checkManeuver(double newCog) { if (_prevCog != null) { final turn = ((newCog - _prevCog! + 540) % 360) - 180; final d1 = ((_prevCog! - windDirDeg + 540) % 360) - 180; final d2 = ((newCog - windDirDeg + 540) % 360) - 180; if (turn.abs() >= 50 && d1.abs() < 90 && d2.abs() < 90 && (d1 * d2) < 0) tackCount++; final l1 = ((_prevCog! - (windDirDeg + 180) + 540) % 360) - 180; final l2 = ((newCog - (windDirDeg + 180) + 540) % 360) - 180; if (turn.abs() >= 60 && l1.abs() < 90 && l2.abs() < 90 && (l1 * l2) < 0) gybeCount++; } _prevCog = newCog; } void _parseSignalK(String raw) { try { final json = jsonDecode(raw); for (final u in (json['updates'] as List? ?? [])) { for (final v in (u['values'] as List? ?? [])) { final val = (v['value'] as num?)?.toDouble(); if (val == null) continue; if (v['path'] == 'steering.rudderAngle') rawRudderDeg = val * 180.0 / pi; if (v['path'] == 'environment.wind.angleApparent') appWindDeg = (val * 180.0 / pi + 360.0) % 360.0; } } } catch (_) {} } void _recalcTactics() { final rc = marks['rc_boat']; final pin = marks['start_pin']; final m1 = marks['mark_1']; if (rc != null && pin != null && m1 != null) { distToStartLineM = SailingMath.distanceToStartLine(boatLat: lat, boatLon: lon, rcLat: (rc['lat'] as num).toDouble(), rcLon: (rc['lon'] as num).toDouble(), pinLat: (pin['lat'] as num).toDouble(), pinLon: (pin['lon'] as num).toDouble(), mark1Lat: (m1['lat'] as num).toDouble(), mark1Lon: (m1['lon'] as num).toDouble()); } if (m1 != null) { final m1Lat = (m1['lat'] as num).toDouble(); final m1Lon = (m1['lon'] as num).toDouble(); distToMark1M = SailingMath.distanceMeters(lat, lon, m1Lat, m1Lon); vmgKnots = SailingMath.calcVmgKnots(sogKnots: sogKnots, cogDeg: cogDeg, bearingToTargetDeg: SailingMath.bearingDeg(lat, lon, m1Lat, m1Lon)); } } void _connectWebSocket() { if (!isRunning || isSleeping) return; try { _channel = WebSocketChannel.connect(Uri.parse('ws://$serverIp:$serverPort/ws/$role/$boatId')); isConnected = true; notifyListeners(); _channel!.stream.listen((msg) { final data = jsonDecode(msg); if (data['type'] == 'STATE_UPDATE') { final race = data['race']; if (race != null) { marks = Map<String, dynamic>.from(race['marks'] ?? {}); startTimestamp = (race['start_timestamp'] as num?)?.toDouble() ?? 0.0; windDirDeg = (race['wind_dir_deg'] as num?)?.toDouble() ?? windDirDeg; } if (data['boats'] != null) allBoats = Map<String, dynamic>.from(data['boats']); _recalcTactics(); notifyListeners(); } else if (data['type'] == 'CMD' && data['command'] == 'UPLOAD_AND_STOP') { uploadTrackAndSleep(); } }, onDone: _onWsClose, onError: (_) => _onWsClose()); } catch (_) { _onWsClose(); } } void _onWsClose() { isConnected = false; notifyListeners(); if (isRunning && !isSleeping) { _reconnectTimer?.cancel(); _reconnectTimer = Timer(const Duration(seconds: 3), _connectWebSocket); } } Future<void> _onSecondTick() async { if (!isRunning || isSleeping) return; if (recordedPoints % 15 == 0) { try { batteryLevel = await _battery.batteryLevel; } catch (_) {} } final pt = {'ts': DateTime.now().millisecondsSinceEpoch, 'lat': double.parse(lat.toStringAsFixed(6)), 'lon': double.parse(lon.toStringAsFixed(6)), 'sog': double.parse(sogKnots.toStringAsFixed(2)), 'cog': double.parse(cogDeg.toStringAsFixed(1)), 'heel': heelDeg, 'rudder': rudderDeg, 'tacks': tackCount, 'gybes': gybeCount}; if (_trackFile != null) { await _trackFile!.writeAsString('${jsonEncode(pt)}\n', mode: FileMode.append); recordedPoints++; } if (isConnected && _channel != null && role == 'racer') { try { _channel!.sink.add(jsonEncode({'type': 'TELEMETRY', 'sail_number': sailNumber, 'boat_class': boatClass, 'battery': batteryLevel, ...pt})); } catch (_) {} } notifyListeners(); } void pingMark(String markKey) { if (isConnected && _channel != null) { _channel!.sink.add(jsonEncode({'type': 'PING_MARK', 'key': markKey, 'lat': lat, 'lon': lon})); } } Future<void> uploadTrackAndSleep() async { if (_trackFile == null || !await _trackFile!.exists()) return; try { final gzBytes = gzip.encode(await _trackFile!.readAsBytes()); final req = http.MultipartRequest('POST', Uri.parse('http://$serverIp:$serverPort/upload_track/$boatId'))..files.add(http.MultipartFile.fromBytes('file', gzBytes, filename: 'track.jsonl.gz')); final resp = await req.send(); if (resp.statusCode == 200) { isSleeping = true; _channel?.sink.close(); isConnected = false; } } catch (_) {} notifyListeners(); } Future<void> stopSession() async { isRunning = false; _tickTimer?.cancel(); _reconnectTimer?.cancel(); await _gpsSub?.cancel(); await _accelSub?.cancel(); _udpSocket?.close(); await _channel?.sink.close(); isConnected = false; await WakelockPlus.disable(); notifyListeners(); } }