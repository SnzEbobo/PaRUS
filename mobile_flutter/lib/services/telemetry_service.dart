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
  }