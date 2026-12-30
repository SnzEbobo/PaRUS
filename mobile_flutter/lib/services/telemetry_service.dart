import 'node_failover.dart';
import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';

import 'package:battery_plus/battery_plus.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:geolocator/geolocator.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:sensors_plus/sensors_plus.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:wakelock_plus/wakelock_plus.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import '../math/sailing_math.dart';

class TelemetryService extends ChangeNotifier {
  static const MethodChannel _sensorCtrl = MethodChannel('ru.parus.app/sensors_ctrl');
  static const EventChannel _sensorStream = EventChannel('ru.parus.app/sensors_stream');

  static const Map<String, Map<String, double>> defaultBoatClasses = {
    'Оптимист': {'loa': 2.31, 'beam': 1.13, 'opt': 45.0, 'target_kmh': 7.4},
    'Кадет': {'loa': 3.22, 'beam': 1.27, 'opt': 43.0, 'target_kmh': 8.9},
    'Луч': {'loa': 4.23, 'beam': 1.37, 'opt': 42.0, 'target_kmh': 10.2},
    '420': {'loa': 4.20, 'beam': 1.64, 'opt': 41.0, 'target_kmh': 11.1},
    'ILCA 4': {'loa': 4.23, 'beam': 1.39, 'opt': 43.0, 'target_kmh': 9.6},
    'ILCA 6': {'loa': 4.23, 'beam': 1.39, 'opt': 42.0, 'target_kmh': 10.1},
    'ILCA 7': {'loa': 4.23, 'beam': 1.39, 'opt': 42.0, 'target_kmh': 10.6},
    '29er': {'loa': 4.40, 'beam': 1.70, 'opt': 40.0, 'target_kmh': 13.0},
    '49er': {'loa': 4.99, 'beam': 2.90, 'opt': 50.0, 'target_kmh': 19.4},
    '49er FX': {'loa': 4.99, 'beam': 2.90, 'opt': 50.0, 'target_kmh': 18.2},
    'Финн': {'loa': 4.50, 'beam': 1.49, 'opt': 42.0, 'target_kmh': 11.0},
    '470': {'loa': 4.70, 'beam': 1.72, 'opt': 40.0, 'target_kmh': 11.8},
    'Микро': {'loa': 5.50, 'beam': 2.45, 'opt': 41.0, 'target_kmh': 11.5},
    'SB20': {'loa': 6.15, 'beam': 2.15, 'opt': 38.0, 'target_kmh': 13.5},
    'MX700': {'loa': 6.93, 'beam': 2.28, 'opt': 38.0, 'target_kmh': 14.2},
    'Open 800': {'loa': 8.00, 'beam': 2.50, 'opt': 39.0, 'target_kmh': 15.0},
  };

  Map<String, Map<String, double>> boatClasses = Map.from(defaultBoatClasses);

  // Подключение и PIN-авторизация
  String serverHost = '10.99.11.136';
  String serverPort = '8000';
  String activePin = '';
  String role = 'racer'; // racer | chief_judge | course_setter | start_judge | finish_judge | umpire | measurer | shore_judge
  bool regattaLocked = false;
  String sessionMode = 'ONLINE'; // ONLINE | TRAINING | RACE
  String regattaName = 'PaRUS Regatta';

  // Профиль спортсмена и ORC
  String helmName = '';
  String vfpsId = '';
  String clubSchool = '';
  String coachName = '';
  String birthYear = '2015';
  String rankTitle = '1 юн.';
  String regionRf = 'УРФО';
  String insuranceInfo = 'Полис-2026';
  String rusadaOk = 'OK';
  String deviceUuid = '';
  String staffCategory = 'СС1К / Тренер';
  String staffCity = 'Снежинск';
  String staffValidTo = '2028-12-31';
  double liveWindSpeedKts = 12.0;
  double liveLeewayDeg = 2.8;
  double liveVppTargetKts = 4.2;
  double get deltaVmgKts => vmgKnots - (liveVppTargetKts * 0.68);
  String sailNumber = 'RUS 101';
  String boatClass = 'Оптимист';
  String mountMode = 'VERTICAL'; // VERTICAL | FLAT
  Map<String, dynamic> orcCert = {};

  // Состояние сессии
  bool isRunning = false;
  bool isConnected = false;
  bool isSleeping = false;
  int batteryLevel = 100;
  int recordedPoints = 0;
  int tackCount = 0;
  int gybeCount = 0;
  String statusMessage = 'Готов к работе';

  // Живая телеметрия
  double lat = 56.0885;
  double lon = 60.7302;
  double sogKnots = 0.0;
  double cogDeg = 0.0;
  double compassDeg = 0.0;
  double heelDeg = 0.0;
  double pitchDeg = 0.0;

  // Датчики бортового контроллера ESP32-S (Signal K / NMEA 0183)
  double rudderDeg = 0.0;
  double appWindDeg = 0.0;
  double appWindKts = 0.0;
  double sheetLoadKg = 0.0;
  int engineRpm = 0;

  // Ветер (ручной, галсы, авто по биссектрисе)
  double targetWindDirDeg = 180.0;
  double? portTackSampleCog;
  double? stbdTackSampleCog;

  // Данные гонки с сервера
  int activeRegattaId = 1;
  int raceNumber = 1;
  int activeRaceId = 1;
  bool sunMode = false;
  final List<Map<String, dynamic>> offlineRule42Queue = [];
  String prepFlag = 'P';
  double startTimestamp = 0.0;
  Map<String, dynamic> marks = {};
  List<dynamic> boundary = [];
  Map<String, dynamic> allBoats = {};
  String activeAlertBanner = '';

  double distToStartLineM = 0.0;
  String lineBiasLabel = 'Линия ровная';
  double timeToLineSec = 0.0;
  double burnTimeSec = 0.0;
  int timerSyncOffsetSec = 0;
  double distToMark1M = 0.0;
  double vmgKnots = 0.0;
  double? _prevCog;

  WebSocketChannel? _ws;
  RawDatagramSocket? _udpSocket;
  StreamSubscription<Position>? _gpsSub;
  StreamSubscription<dynamic>? _nativeSensorSub;
  StreamSubscription<AccelerometerEvent>? _fallbackAccelSub;
  StreamSubscription<MagnetometerEvent>? _fallbackMagSub;
  Timer? _tickTimer;
  Timer? _reconnectTimer;
  File? _trackFile;
  final Battery _battery = Battery();
  final List<String> _offlineQueue = <String>[];

  String get boatId => '${sailNumber.replaceAll(' ', '_')}_${vfpsId.isNotEmpty ? vfpsId : 'BOAT'}';
  double get sogKmh => sogKnots * 1.852;
  double get vmgKmh => vmgKnots * 1.852;
  double get hullLoa => boatClasses[boatClass]?['loa'] ?? 2.31;
  double get zone3LoaM => hullLoa * 3.0;
  bool flagO = false;
  double heelStdDeg = 0.0;
  int pumpCount = 0;
  final List<double> _heelHist = [];
  bool get inZone3Loa => distToMark1M > 0 && distToMark1M <= zone3LoaM;
  double get targetPolarKnots => SailingMath.basePolarKnots(boatClass, liveWindSpeedKts, SailingMath.angleDiffSigned(compassDeg, targetWindDirDeg).abs());
  final Map<String, DateTime> _lastRuleTs = {};
  void evaluateAndQueueRaceEvents() {
    _heelHist.add(heelDeg);
    if (_heelHist.length > 15) _heelHist.removeAt(0);
    final mean = _heelHist.fold(0.0, (a, b) => a + b) / _heelHist.length;
    final varSum = _heelHist.fold(0.0, (a, b) => a + (b - mean) * (b - mean)) / _heelHist.length;
    heelStdDeg = varSum > 0 ? (varSum < 0.0001 ? 0.0 : varSum) : 0.0;
    final now = DateTime.now();
    bool ok(String k) { final p = _lastRuleTs[k]; if (p != null && now.difference(p).inSeconds < 45) return false; _lastRuleTs[k] = now; return true; }
    if (inZone3Loa && ok('R18')) offlineRule42Queue.add({'sail_number': sailNumber, 'race_name': 'Гонка $raceNumber', 'judge_name': 'auto_mobile', 'flag_num': 1, 'action_taken': 'RRS 18 (3L)'});
    final maxRud = flagO ? 14.0 : (liveWindSpeedKts <= 7.0 ? 7.0 : 10.0);
    final maxHs = flagO ? 20.0 : (liveWindSpeedKts <= 7.0 ? 2.6 : 6.8);
    final maxPmp = flagO ? 99 : (liveWindSpeedKts <= 7.0 ? 1 : 2);
    if ((rudderDeg.abs() > maxRud || heelStdDeg > maxHs || pumpCount > maxPmp) && ok('R42')) {
      offlineRule42Queue.add({'sail_number': sailNumber, 'race_name': 'Гонка $raceNumber', 'judge_name': 'auto_mobile', 'flag_num': 2, 'action_taken': 'RRS 42 (O=${flagO ? 1 : 0})'});
    }
  }
  Future<Map<String, dynamic>?> fetchProAnalytics() async {
    try { final r = await http.get(buildHttpUri('/api/v5/pro_analytics/$boatId')).timeout(const Duration(seconds: 4)); if (r.statusCode == 200) return jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>; } catch (_) {}
    return null;
  }
  double get distLineHulls => distToStartLineM / hullLoa;
  double get distMark1Hulls => distToMark1M / hullLoa;

  String get polarAdvice {
    final absWind = SailingMath.angleDiffSigned(cogDeg, targetWindDirDeg).abs();
    final opt = boatClasses[boatClass]?['opt'] ?? 45.0;
    if (absWind > 130.0) return 'ФОРДЕВИНД';
    final delta = absWind - opt;
    if (delta.abs() <= 3.5) return 'ОПТИМАЛЬНО (VMG)';
    return delta > 0 ? 'ПРИВЕСТИСЬ (+${delta.round()}°)' : 'УВАЛИТЬСЯ (${delta.round()}°)';
  }


  bool get _isPublicDomain {
    final h = serverHost.replaceAll('https://', '').replaceAll('http://', '').split('/').first.trim();
    return serverHost.startsWith('https://') || serverPort == '443' || !RegExp(r'^[0-9.]+$').hasMatch(h);
  }
  String get _cleanHost => serverHost.replaceAll('https://', '').replaceAll('http://', '').split('/').first.trim();
  Uri buildHttpUri(String path) => _isPublicDomain
      ? Uri.parse('https://$_cleanHost$path')
      : Uri.parse('http://$_cleanHost:${serverPort.isEmpty ? '8000' : serverPort}$path');
  Uri buildWsUri(String path) => _isPublicDomain
      ? Uri.parse('wss://$_cleanHost$path')
      : Uri.parse('ws://$_cleanHost:${serverPort.isEmpty ? '8000' : serverPort}$path');

  Future<bool> pingServer() async {
    try {
      final res = await http.get(buildHttpUri('/api/tracks')).timeout(const Duration(seconds: 4));
      statusMessage = res.statusCode == 200 ? 'Связь с сервером отличная (OK)' : 'Сервер ответил: ${res.statusCode}';
      notifyListeners();
      return res.statusCode == 200;
    } catch (_) {
      statusMessage = 'Сервер недоступен ($serverHost)';
      notifyListeners();
      return false;
    }
  }


  String get _portfolioPrefix => 'pf_${activePin.isEmpty ? "local" : activePin}_${deviceUuid.isEmpty ? "dev" : deviceUuid}_';

  Future<void> ensureDeviceBinding() async {
    final p = await SharedPreferences.getInstance();
    deviceUuid = p.getString('device_uuid') ?? '';
    if (deviceUuid.isEmpty) {
      deviceUuid = 'DEV_${DateTime.now().millisecondsSinceEpoch}_${Random().nextInt(9999)}';
      await p.setString('device_uuid', deviceUuid);
    }
    birthYear = p.getString('${_portfolioPrefix}birthYear') ?? birthYear;
    rankTitle = p.getString('${_portfolioPrefix}rankTitle') ?? rankTitle;
    regionRf = p.getString('${_portfolioPrefix}regionRf') ?? regionRf;
    insuranceInfo = p.getString('${_portfolioPrefix}insuranceInfo') ?? insuranceInfo;
    rusadaOk = p.getString('${_portfolioPrefix}rusadaOk') ?? rusadaOk;
    staffCategory = p.getString('${_portfolioPrefix}staffCategory') ?? staffCategory;
    staffCity = p.getString('${_portfolioPrefix}staffCity') ?? staffCity;
    staffValidTo = p.getString('${_portfolioPrefix}staffValidTo') ?? staffValidTo;
  }

  Future<void> saveBoundPortfolio({
    required String bYear,
    required String rank,
    required String region,
    required String insurance,
    required String rusada,
  }) async {
    birthYear = bYear.trim();
    rankTitle = rank.trim();
    regionRf = region.trim();
    insuranceInfo = insurance.trim();
    rusadaOk = rusada.trim();
    final p = await SharedPreferences.getInstance();
    await p.setString('${_portfolioPrefix}birthYear', birthYear);
    await p.setString('${_portfolioPrefix}rankTitle', rankTitle);
    await p.setString('${_portfolioPrefix}regionRf', regionRf);
    await p.setString('${_portfolioPrefix}insuranceInfo', insuranceInfo);
    await p.setString('${_portfolioPrefix}rusadaOk', rusadaOk);
    await p.setString('birthYear', birthYear);
    await p.setString('rankTitle', rankTitle);
    await p.setString('regionRf', regionRf);
    await p.setString('insuranceInfo', insuranceInfo);
    await p.setString('rusadaOk', rusadaOk);
    notifyListeners();
  }


  Future<void> saveStaffPortfolio({required String category, required String city, required String validTo}) async {
    staffCategory = category.trim();
    staffCity = city.trim();
    staffValidTo = validTo.trim();
    final p = await SharedPreferences.getInstance();
    await p.setString('${_portfolioPrefix}staffCategory', staffCategory);
    await p.setString('${_portfolioPrefix}staffCity', staffCity);
    await p.setString('${_portfolioPrefix}staffValidTo', staffValidTo);
    notifyListeners();
  }

  Future<void> loadProfile() async {
    final p = await SharedPreferences.getInstance();
    serverHost = p.getString('serverHost') ?? serverHost;
    serverPort = p.getString('serverPort') ?? serverPort;
    helmName = p.getString('helmName') ?? '';
    vfpsId = p.getString('vfpsId') ?? '';
    clubSchool = p.getString('clubSchool') ?? '';
    coachName = p.getString('coachName') ?? '';
birthYear = p.getString('birthYear') ?? birthYear;
rankTitle = p.getString('rankTitle') ?? rankTitle;
regionRf = p.getString('regionRf') ?? regionRf;
insuranceInfo = p.getString('insuranceInfo') ?? insuranceInfo;
rusadaOk = p.getString('rusadaOk') ?? rusadaOk;
    sailNumber = p.getString('sailNumber') ?? sailNumber;
    boatClass = p.getString('boatClass') ?? boatClass;
    if (!boatClasses.containsKey(boatClass)) boatClass = 'Оптимист';
    mountMode = p.getString('mountMode') ?? 'VERTICAL';
    final orcRaw = p.getString('orcCert') ?? '{}';
    orcCert = jsonDecode(orcRaw);
    await ensureDeviceBinding();
    await applyMountMode(mountMode);
    notifyListeners();
  }

  Future<void> saveProfile({
    required String host,
    required String port,
    required String helm,
    required String vfps,
    required String school,
    required String coach,
    required String sail,
    required String bClass,
    required String mount,
  }) async {
    serverHost = host.trim();
    serverPort = port.trim();
    helmName = helm.trim();
    vfpsId = vfps.trim();
    clubSchool = school.trim();
    coachName = coach.trim();
    sailNumber = sail.trim().toUpperCase();
    boatClass = bClass;
    mountMode = mount;

    final p = await SharedPreferences.getInstance();
    await p.setString('serverHost', serverHost);
    await p.setString('serverPort', serverPort);
    await p.setString('helmName', helmName);
    await p.setString('vfpsId', vfpsId);
    await p.setString('clubSchool', clubSchool);
    await p.setString('coachName', coachName);
await p.setString('birthYear', birthYear);
await p.setString('rankTitle', rankTitle);
await p.setString('regionRf', regionRf);
await p.setString('insuranceInfo', insuranceInfo);
await p.setString('rusadaOk', rusadaOk);
    await p.setString('sailNumber', sailNumber);
    await p.setString('boatClass', boatClass);
    await p.setString('mountMode', mountMode);
    await applyMountMode(mountMode);
    notifyListeners();
  }

  Future<void> applyMountMode(String mode) async {
    mountMode = mode;
    try {
      await _sensorCtrl.invokeMethod('setMountMode', {'mode': mode});
    } catch (_) {}
  }


  void toggleSunMode() {
    sunMode = !sunMode;
    HapticFeedback.selectionClick();
    notifyListeners();
  }

  Future<void> flushRule42Queue() async {
    while (offlineRule42Queue.isNotEmpty) {
      final item = offlineRule42Queue.first;
      try {
        final res = await http.post(
          buildHttpUri('/api/v5/pk/rule42/$activeRegattaId'),
          headers: {'Content-Type': 'application/json'},
          body: jsonEncode(item),
        ).timeout(const Duration(seconds: 4));
        if (res.statusCode == 200) {
          offlineRule42Queue.removeAt(0);
        } else {
          break;
        }
      } catch (_) {
        break;
      }
    }
    notifyListeners();
  }

  Future<void> calibrateZeroHeel() async {
    try {
      await _sensorCtrl.invokeMethod('calibrateZero');
    } catch (_) {}
    heelDeg = 0.0;
    pitchDeg = 0.0;
    statusMessage = 'Ноль крена откалиброван';
    notifyListeners();
  }

  /// Подключение по 4-значному PIN-коду регаты или судейской роли
  Future<bool> loginWithPin(String pin, {String? customHost}) async {
    if (customHost != null && customHost.trim().isNotEmpty) {
      serverHost = customHost.trim();
    }
    try {
      final v5Res = await http
          .post(buildHttpUri('/api/v5/auth/verify_pin'),
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({'pin': pin.trim()}))
          .timeout(const Duration(seconds: 6));
      if (v5Res.statusCode == 200) {
        final v5 = jsonDecode(v5Res.body);
        activePin = pin.trim();
        role = (v5['role'] ?? 'racer').toString();
        final usr = v5['user'] as Map<String, dynamic>?;
        if (usr != null && (usr['full_name'] ?? '').toString().isNotEmpty) {
          helmName = usr['full_name'].toString();
        }
        final areg = v5['active_regatta'] as Map<String, dynamic>?;
        if (areg != null && (areg['name'] ?? '').toString().isNotEmpty) {
          regattaName = areg['name'].toString();
          activeRegattaId = (areg['id'] as num?)?.toInt() ?? activeRegattaId;
        }
        await ensureDeviceBinding();
        regattaLocked = (role == 'racer');
        notifyListeners();
        return true;
      }
      final uri = buildHttpUri('/api/auth/pin');
      final res = await http
          .post(uri, headers: {'Content-Type': 'application/json'}, body: jsonEncode({'pin': pin.trim()}))
          .timeout(const Duration(seconds: 6));
      if (res.statusCode == 200) {
        final data = jsonDecode(res.body);
        activePin = pin.trim();
        role = data['role'] ?? 'racer';
        regattaName = data['regatta_name'] ?? 'PaRUS Regatta';
        regattaLocked = (role == 'racer' && (data['is_running'] == true));
        final r = data['race'] ?? {};
        raceNumber = r['race_number'] ?? 1;
        prepFlag = r['prep_flag'] ?? 'P';
        marks = Map<String, dynamic>.from(r['marks'] ?? {});
        boundary = List<dynamic>.from(r['boundary'] ?? []);
        notifyListeners();
        return true;
      }
      statusMessage = 'Неверный PIN-код';
    } catch (e) {
      statusMessage = 'Нет связи с сервером ($serverHost)';
    }
    notifyListeners();
    return false;
  }

  /// Загрузка обмерного сертификата ORC по номеру паруса
  Future<bool> fetchOrcCertificate() async {
    try {
      final cleanSail = Uri.encodeComponent(sailNumber);
      final uri = Uri.parse('https://orc.org' + '/sail/$cleanSail');
      final res = await http.get(uri).timeout(const Duration(seconds: 8));
      if (res.statusCode == 200 && res.body.contains('{')) {
        orcCert = {'sail_number': sailNumber, 'raw_source': 'orc.org', 'loaded_at': DateTime.now().toIso8601String()};
        final p = await SharedPreferences.getInstance();
        await p.setString('orcCert', jsonEncode(orcCert));
        statusMessage = 'Сертификат ORC загружен';
        notifyListeners();
        return true;
      }
    } catch (_) {}
    statusMessage = 'Сертификат ORC не найден в сети — проверьте номер паруса';
    notifyListeners();
    return false;
  }

  void recordTackSample(bool isPortTack) {
    if (isPortTack) {
      portTackSampleCog = cogDeg;
    } else {
      stbdTackSampleCog = cogDeg;
    }
    if (portTackSampleCog != null && stbdTackSampleCog != null) {
      targetWindDirDeg = SailingMath.bisectWindDirection(portTackSampleCog!, stbdTackSampleCog!);
    }
    notifyListeners();
  }

  void syncStartTimerToNearestMinute() {
  if (startTimestamp <= 0) return;
  final now = DateTime.now().millisecondsSinceEpoch / 1000.0;
  final rem = (startTimestamp + timerSyncOffsetSec) - now;
  final targetRem = (rem / 60.0).round() * 60.0;
  timerSyncOffsetSec += (targetRem - rem).round();
  notifyListeners();
}

Future<Map<String, dynamic>?> fetchPostRaceDebrief() async {
  try {
    final res = await http.get(buildHttpUri('/api/v5/pro_analytics/$boatId')).timeout(const Duration(seconds: 6));
    if (res.statusCode == 200) return jsonDecode(res.body) as Map<String, dynamic>;
  } catch (_) {}
  return null;
}

void adjustWindDir(double delta) { targetWindDirDeg = SailingMath.normalizeAngle(targetWindDirDeg + delta); sendRaceCommand('SET_WIND', {'mode': 'MANUAL', 'dir': targetWindDirDeg, 'speed': liveWindSpeedKts}); notifyListeners(); }
Future startSession({required bool lockForRace}) async {
if (isRunning) return;
isRunning = true;
isSleeping = false;
regattaLocked = lockForRace && role == 'racer';
recordedPoints = 0;
tackCount = 0;
gybeCount = 0;
await WakelockPlus.enable();
final dir = await getApplicationDocumentsDirectory();
_trackFile = File('${dir.path}/parus${boatId}_${DateTime.now().millisecondsSinceEpoch}.jsonl');
// 1. GPS 2 Гц
var perm = await Geolocator.checkPermission();
if (perm == LocationPermission.denied) perm = await Geolocator.requestPermission();
_gpsSub = Geolocator.getPositionStream(
locationSettings: LocationSettings(accuracy: sessionMode == 'ONLINE' ? LocationAccuracy.medium : LocationAccuracy.bestForNavigation, distanceFilter: sessionMode == 'ONLINE' ? 5 : 0),
).listen((pos) {
lat = pos.latitude;
lon = pos.longitude;
sogKnots = pos.speed * 1.94384;
if (pos.heading >= 0 && sogKnots > 0.4) {
_detectManeuverAndAutoWind(pos.heading);
cogDeg = pos.heading;
} else {
cogDeg = compassDeg;
}
_recalcTactics();
});
// 2. Нативный канал Sensor.TYPE_ROTATION_VECTOR + remapCoordinateSystem
try {
_nativeSensorSub = _sensorStream.receiveBroadcastStream().listen((event) {
if (event is Map) {
heelDeg = (event['heel'] as num?)?.toDouble() ?? heelDeg;
pitchDeg = (event['pitch'] as num?)?.toDouble() ?? pitchDeg;
compassDeg = (event['azimuth'] as num?)?.toDouble() ?? compassDeg;
if (sogKnots <= 0.4) cogDeg = compassDeg;
}
}, onError: () => startFallbackSensors());
} catch (_) {
startFallbackSensors();
}
// 3. Прием UDP 8888 (Signal K JSON и NMEA 0183) от ESP32-S
try {
_udpSocket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 8888);
_udpSocket?.listen((ev) {
if (ev == RawSocketEvent.read) {
final dg = _udpSocket?.receive();
if (dg != null) {
parseBoardBusPacket(utf8.decode(dg.data, allowMalformed: true));
}
}
});
} catch (_) {}
_connectWebSocket();
_tickTimer = Timer.periodic(const Duration(seconds: 1), (_) => _onSecondTick());
notifyListeners();
}
void startFallbackSensors() {
_fallbackAccelSub = accelerometerEventStream().listen((ev) {
final deg = atan2(ev.x, sqrt(ev.y * ev.y + ev.z * ev.z)) * 180.0 / pi;
heelDeg = double.parse((heelDeg * 0.8 + deg * 0.2).toStringAsFixed(1));
});
_fallbackMagSub = magnetometerEventStream().listen((ev) {
final h = SailingMath.toDeg(atan2(ev.y, ev.x));
compassDeg = compassDeg * 0.8 + h * 0.2;
if (sogKnots <= 0.4) cogDeg = compassDeg;
});
}
void _detectManeuverAndAutoWind(double newCog) {
if (_prevCog != null) {
final turn = SailingMath.angleDiffSigned(newCog, _prevCog!);
final d1 = SailingMath.angleDiffSigned(_prevCog!, targetWindDirDeg);
final d2 = SailingMath.angleDiffSigned(newCog, targetWindDirDeg);
if (turn.abs() >= 50.0 && d1.abs() < 90.0 && d2.abs() < 90.0 && (d1 * d2) < 0) {
tackCount++;
// Автообновление направления ветра по биссектрисе двух последних галсов
targetWindDirDeg = SailingMath.bisectWindDirection(_prevCog!, newCog);
}
final l1 = SailingMath.angleDiffSigned(_prevCog!, (targetWindDirDeg + 180.0) % 360.0);
final l2 = SailingMath.angleDiffSigned(newCog, (targetWindDirDeg + 180.0) % 360.0);
if (turn.abs() >= 60.0 && l1.abs() < 90.0 && l2.abs() < 90.0 && (l1 * l2) < 0) {
gybeCount++;
}
}
_prevCog = newCog;
}
void parseBoardBusPacket(String raw) {
final trimmed = raw.trim();
if (trimmed.startsWith(r'$')) {
// NMEA 0183 ($--MWV, $--RSA, $--RPM)
final parts = trimmed.split('*').first.split(',');
if (parts.isNotEmpty && parts[0].endsWith('MWV') && parts.length >= 4) {
appWindDeg = double.tryParse(parts[1]) ?? appWindDeg;
appWindKts = double.tryParse(parts[3]) ?? appWindKts;
} else if (parts.isNotEmpty && parts[0].endsWith('RSA') && parts.length >= 2) {
rudderDeg = double.tryParse(parts[1]) ?? rudderDeg;
} else if (parts.isNotEmpty && parts[0].endsWith('RPM') && parts.length >= 4) {
engineRpm = double.tryParse(parts[3])?.round() ?? engineRpm;
}
return;
}
try {
final j = jsonDecode(trimmed);
for (final u in (j['updates'] as List? ?? [])) {
for (final v in (u['values'] as List? ?? [])) {
final path = v['path']?.toString() ?? '';
final val = (v['value'] as num?)?.toDouble();
if (val == null) continue;
if (path == 'steering.rudderAngle') rudderDeg = double.parse((val * 180.0 / pi).toStringAsFixed(1));
if (path == 'environment.wind.angleApparent') appWindDeg = SailingMath.toDeg(val);
if (path == 'environment.wind.speedApparent') appWindKts = val * 1.94384;
if (path == 'rigging.sheetLoad') sheetLoadKg = val;
if (path == 'propulsion.main.revolutions') engineRpm = (val * 60.0).round();
}
}
} catch (_) {}
}
void _recalcTactics() {
final rc = marks['rc_boat'];
final pin = marks['start_pin'];
final m1 = marks['mark_1'];
if (rc != null && pin != null && m1 != null) {
final rcLat = (rc['lat'] as num).toDouble(), rcLon = (rc['lon'] as num).toDouble();
final pinLat = (pin['lat'] as num).toDouble(), pinLon = (pin['lon'] as num).toDouble();
distToStartLineM = SailingMath.distanceToStartLine(
boatLat: lat,
boatLon: lon,
rcLat: rcLat,
rcLon: rcLon,
pinLat: pinLat,
pinLon: pinLon,
mark1Lat: (m1['lat'] as num).toDouble(),
mark1Lon: (m1['lon'] as num).toDouble(),
);
final lineBrg = SailingMath.bearingDeg(pinLat, pinLon, rcLat, rcLon);
final lineLen = SailingMath.distanceMeters(pinLat, pinLon, rcLat, rcLon);
final normWind = SailingMath.normalizeAngle(lineBrg - 90.0);
final biasDeg = SailingMath.angleDiffSigned(targetWindDirDeg, normWind);
final gainM = (lineLen * sin(biasDeg * pi / 180.0)).abs();
if (biasDeg.abs() < 2.0) {
  lineBiasLabel = 'Линия ровная (0°)';
} else if (biasDeg > 0) {
  lineBiasLabel = 'Выгоднее ГК +${biasDeg.round()}° (${gainM.toStringAsFixed(1)} м)';
} else {
  lineBiasLabel = 'Выгоднее Буй +${biasDeg.abs().round()}° (${gainM.toStringAsFixed(1)} м)';
}
final vMs = max(0.3, sogKnots * 0.5144);
final bowDist = max(0.0, distToStartLineM - hullLoa * 0.5);
timeToLineSec = bowDist / vMs;
if (startTimestamp > 0) {
  final rem = (startTimestamp + timerSyncOffsetSec) - DateTime.now().millisecondsSinceEpoch / 1000.0;
  burnTimeSec = rem - timeToLineSec;
} else {
  burnTimeSec = 0.0;
}
}
if (m1 != null) {
final m1Lat = (m1['lat'] as num).toDouble();
final m1Lon = (m1['lon'] as num).toDouble();
distToMark1M = SailingMath.distanceMeters(lat, lon, m1Lat, m1Lon);
final brg = SailingMath.bearingDeg(lat, lon, m1Lat, m1Lon);
vmgKnots = SailingMath.calcVmgKnots(sogKnots: sogKnots, cogDeg: cogDeg, targetDeg: brg);
}
}
void _connectWebSocket() {
if (!isRunning || isSleeping) return;
try {
final uri = buildWsUri('/ws/$role/$boatId');
_ws = WebSocketChannel.connect(uri);
isConnected = true;
while (_offlineQueue.isNotEmpty && _ws != null) {
  try {
    _ws!.sink.add(_offlineQueue.removeAt(0));
  } catch (_) {
    break;
  }
}
evaluateAndQueueRaceEvents();
flushRule42Queue();
notifyListeners();
_ws!.stream.listen((raw) {
final msg = jsonDecode(raw);
if (msg['type'] == 'STATE_UPDATE') {
final r = msg['race'] ?? {};
activeRegattaId = (r['active_regatta_id'] as num?)?.toInt() ?? activeRegattaId;
raceNumber = r['race_number'] ?? raceNumber;
activeRaceId = (r['active_race_id'] as num?)?.toInt() ?? raceNumber;
prepFlag = r['prep_flag'] ?? prepFlag;
startTimestamp = (r['start_timestamp'] as num?)?.toDouble() ?? 0.0;
targetWindDirDeg = (r['wind_dir_deg'] as num?)?.toDouble() ?? targetWindDirDeg;
liveWindSpeedKts = (r['wind_speed_kts'] as num?)?.toDouble() ?? liveWindSpeedKts;
marks = Map<String, dynamic>.from(r['marks'] ?? {});
boundary = List.from(r['boundary'] ?? []);
allBoats = Map<String, dynamic>.from(msg['boats'] ?? {});
final meT = (allBoats[boatId]?['telemetry'] as Map?) ?? {};
liveLeewayDeg = (meT['leeway_deg'] as num?)?.toDouble() ?? liveLeewayDeg;
liveVppTargetKts = (meT['vpp_target_kts'] as num?)?.toDouble() ?? liveVppTargetKts;
if (r['is_running'] == false && regattaLocked) {
regattaLocked = false;
stopSession();
}
_recalcTactics();
notifyListeners();
} else if (msg['type'] == 'CMD') {
final c = msg['command'];
if (c == 'START_SIGNAL') {
SystemSound.play(SystemSoundType.alert); HapticFeedback.mediumImpact();
} else if (c == 'GENERAL_RECALL') {
activeAlertBanner = 'ОБЩИЙ ОТЗЫВ! Возврат на старт';
SystemSound.play(SystemSoundType.alert); HapticFeedback.heavyImpact();
} else if (c == 'REGATTA_STOPPED') {
regattaLocked = false;
stopSession();
} else if (c == 'UPLOAD_AND_STOP') {
uploadTrackAndSleep();
}
notifyListeners();
} else if (msg['type'] == 'UMPIRE_EVENT') {
final ev = msg['event'] ?? {};
if (ev['sail_number'] == sailNumber) {
activeAlertBanner = 'СУДЬЯ: ${ev['flag']} (${ev['note'] ?? ev['rule']})';
SystemSound.play(SystemSoundType.alert); HapticFeedback.heavyImpact();
notifyListeners();
}
}
}, onDone: _onWsDisconnected, onError: (_) => _onWsDisconnected());
} catch (_) {
_onWsDisconnected();
}
}
void _onWsDisconnected() {
isConnected = false;
notifyListeners();
if (isRunning && !isSleeping) {
_reconnectTimer?.cancel();
_reconnectTimer = Timer(const Duration(seconds: 3), _connectWebSocket);
}
}
Future _onSecondTick() async {
if (!isRunning || isSleeping) return;
if (recordedPoints % 15 == 0) {
try {
batteryLevel = await _battery.batteryLevel;
} catch (_) {}
}
final pt = {
'ts': DateTime.now().millisecondsSinceEpoch,
'lat': double.parse(lat.toStringAsFixed(6)),
'lon': double.parse(lon.toStringAsFixed(6)),
'sog': double.parse(sogKnots.toStringAsFixed(2)),
'cog': double.parse(cogDeg.toStringAsFixed(1)),
'heel': heelDeg,
'pitch': pitchDeg,
'rudder': rudderDeg,
'awa': appWindDeg,
'aws': appWindKts,
'bs': double.parse(sogKnots.toStringAsFixed(2)),
'hdg': double.parse(compassDeg.toStringAsFixed(1)),
'tws': double.parse(liveWindSpeedKts.toStringAsFixed(1)),
'twa': double.parse(SailingMath.angleDiffSigned(compassDeg, targetWindDirDeg).toStringAsFixed(1)),
'twd': double.parse(targetWindDirDeg.toStringAsFixed(1)),
'twd_est': targetWindDirDeg,
'vmg': double.parse(vmgKnots.toStringAsFixed(2)),
'leeway_deg': double.parse(liveLeewayDeg.toStringAsFixed(1)),
'vpp_target_kts': double.parse(liveVppTargetKts.toStringAsFixed(2)),
'delta_vmg': double.parse(deltaVmgKts.toStringAsFixed(2)),
'birth_year': birthYear,
'rank_title': rankTitle,
'coach_name': coachName,
'club_name': clubSchool,
'region_rf': regionRf,
'insurance_info': insuranceInfo,
'rusada_ok': rusadaOk,
'polar_pct': null,
'hr_bpm': null,
'stage': regattaLocked ? 'LEG1_BEAT' : 'PRESTART',
'sail_mode': 'TRIMMED',
'session_mode': sessionMode,
'racer_pin': activePin,
'tacks': tackCount,
'gybes': gybeCount,
};
if (sessionMode == 'ONLINE' && recordedPoints % 5 != 0) { recordedPoints++; notifyListeners(); return; }
if (_trackFile != null && (sessionMode == 'TRAINING' || sessionMode == 'RACE')) {
await _trackFile!.writeAsString('${jsonEncode(pt)}\n', mode: FileMode.append);
recordedPoints++;
}
final packet = jsonEncode({
'type': 'TELEMETRY',
'sail_number': sailNumber,
'helm_name': helmName,
'vfps_id': vfpsId,
'boat_class': boatClass,
'battery': batteryLevel,
...pt,
});
if (isConnected && _ws != null) {
try {
_ws!.sink.add(packet);
} catch (_) {
if (_offlineQueue.length >= 600) _offlineQueue.removeAt(0);
_offlineQueue.add(packet);
}
} else {
if (_offlineQueue.length >= 600) _offlineQueue.removeAt(0);
_offlineQueue.add(packet);
}
notifyListeners();
}
void pingMark(String key, {String? name}) {
if (isConnected && _ws != null) {
_ws!.sink.add(jsonEncode({'type': 'PING_MARK', 'key': key, 'name': name ?? key, 'lat': lat, 'lon': lon}));
}
}
Future sendRaceCommand(String action, [Map<String, dynamic>? val]) async {
try {
await http.post(
buildHttpUri('/api/race/command'),
headers: {'Content-Type': 'application/json'},
body: jsonEncode({'action': action, 'value': val}),
);
} catch (_) {}
}
Future sendJudgeLog(Map<String, dynamic> payload) async {
try {
await http.post(
buildHttpUri('/api/judge/log'),
headers: {'Content-Type': 'application/json'},
body: jsonEncode({'role': role, 'race_number': raceNumber, ...payload}),
);
} catch (_) {}
}
Future uploadTrackAndSleep() async {
if (_trackFile == null || !await _trackFile!.exists()) return;
try {
final gz = gzip.encode(await _trackFile!.readAsBytes());
final req = http.MultipartRequest('POST', buildHttpUri('/upload_track/$boatId'))
..files.add(http.MultipartFile.fromBytes('file', gz, filename: 'track.jsonl.gz'));
if ((await req.send()).statusCode == 200) {
isSleeping = true;
_ws?.sink.close();
isConnected = false;
}
} catch (_) {}
notifyListeners();
}
Future emergencyExitWithDnf() async {
await sendJudgeLog({'sail_number': sailNumber, 'penalty_code': 'DNF', 'note': 'Экстренный сход спортсмена с гонки'});
regattaLocked = false;
await stopSession();
}
Future stopSession() async {
if (regattaLocked) return;
isRunning = false;
_tickTimer?.cancel();
_reconnectTimer?.cancel();
await _gpsSub?.cancel();
await _nativeSensorSub?.cancel();
await _fallbackAccelSub?.cancel();
await _fallbackMagSub?.cancel();
_udpSocket?.close();
await _ws?.sink.close();
isConnected = false;
await WakelockPlus.disable();
notifyListeners();
}

  Future<String> resolveActiveHost([String? preferred]) async {
    return NodeFailover.pickLiveHost(preferred: preferred);
  }
}
