import 'dart:async';
import 'dart:math';
import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:sensors_plus/sensors_plus.dart';
import '../math/sailing_math.dart';
import '../services/telemetry_service.dart';

class RacerScreen extends StatefulWidget {
  final String serverIp;
  final String boatId;
  const RacerScreen({super.key, required this.serverIp, required this.boatId});

  @override
  State<RacerScreen> createState() => _RacerScreenState();
}

class _RacerScreenState extends State<RacerScreen> {
  late TelemetryService _telemetry;
  int _secToStart = 300;
  Timer? _raceTimer;
  StreamSubscription? _gpsSub, _accSub;

  double sog = 0.0, distToLine = 0.0, heelDeg = 0.0;
  int cog = 0, _tick = 0;

  @override
  void initState() {
    super.initState();
    _telemetry = TelemetryService(serverIp: widget.serverIp, boatId: widget.boatId);
    _telemetry.connect('racer');

    // Чтение крена яхты с акселерометра
    _accSub = accelerometerEventStream().listen((e) {
      setState(() => heelDeg = atan2(e.x, e.z) * 180 / pi);
    });

    // Чтение GPS (5 Гц запись локально, 1 Гц отправка в эфир)
    _gpsSub = Geolocator.getPositionStream(
      locationSettings: const LocationSettings(accuracy: LocationAccuracy.bestForNavigation, distanceFilter: 0),
    ).listen((pos) {
      setState(() {
        sog = pos.speed * 1.94384; // м/с -> узлы
        cog = pos.heading.round();
        final rc = _telemetry.courseMarks['rc_boat'];
        final pin = _telemetry.courseMarks['pin_end'];
        if (rc != null && pin != null) {
          distToLine = SailingMath.distanceToStartLine(
            GeoPoint(pos.latitude, pos.longitude),
            GeoPoint(rc[0], rc[1]),
            GeoPoint(pin[0], pin[1]),
          );
        }
      });

      _tick++;
      final pt = {'lat': pos.latitude, 'lon': pos.longitude, 'sog': double.parse(sog.toStringAsFixed(1)), 'cog': cog, 'heel': heelDeg.round(), 'rudder': _telemetry.rudderDeg.round()};
      if (_tick % 5 == 0) _telemetry.recordAndSendPoint(pt);
    });
  }

  void _startTimer() {
    _raceTimer?.cancel();
    _raceTimer = Timer.periodic(const Duration(seconds: 1), (_) => setState(() { if (_secToStart > 0) _secToStart--; }));
  }

  void _syncTimer() => setState(() => _secToStart = (_secToStart / 60).round() * 60);

  @override
  void dispose() {
    _raceTimer?.cancel();
    _gpsSub?.cancel();
    _accSub?.cancel();
    _telemetry.dispose();
    super.dispose();
  }

  Widget _cell(String title, String val) => Expanded(
        child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
          Text(title, style: const TextStyle(fontSize: 15, fontWeight: FontWeight.bold, color: Colors.black54)),
          Text(val, style: const TextStyle(fontSize: 48, fontWeight: FontWeight.w900, color: Colors.black)),
        ]),
      );

  @override
  Widget build(BuildContext context) {
    final isOCS = distToLine < 0;
    final mins = (_secToStart ~/ 60).toString().padLeft(2, '0');
    final secs = (_secToStart % 60).toString().padLeft(2, '0');

    return Scaffold(
      backgroundColor: Colors.white,
      appBar: AppBar(title: Text('PaRUS | ${widget.boatId}'), backgroundColor: Colors.black, foregroundColor: Colors.white),
      body: Column(children: [
        Container(
          color: _secToStart <= 60 ? Colors.amber.shade200 : Colors.grey.shade200,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
            Text('$mins:$secs', style: const TextStyle(fontSize: 54, fontWeight: FontWeight.w900)),
            Column(children: [
              ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: Colors.black), onPressed: _startTimer, child: const Text('START', style: TextStyle(color: Colors.white))),
              OutlinedButton(onPressed: _syncTimer, child: const Text('SYNC', style: TextStyle(color: Colors.black, fontWeight: FontWeight.bold))),
            ])
          ]),
        ),
        Container(
          width: double.infinity,
          color: isOCS ? Colors.red.shade700 : Colors.black,
          padding: const EdgeInsets.all(10),
          child: Column(children: [
            Text(isOCS ? 'OCS (ФАЛЬСТАРТ)' : 'ДО ЛИНИИ СТАРТА', style: const TextStyle(color: Colors.white70, fontWeight: FontWeight.bold)),
            Text('${distToLine.abs().toStringAsFixed(1)} м', style: const TextStyle(color: Colors.white, fontSize: 44, fontWeight: FontWeight.bold)),
          ]),
        ),
        Expanded(child: Row(children: [_cell('SOG (узлы)', sog.toStringAsFixed(1)), Container(width: 2, color: Colors.black), _cell('COG (°)', '$cog°')])),
        Container(height: 2, color: Colors.black),
        Expanded(child: Row(children: [_cell('КРЕН', '${heelDeg.round()}°'), Container(width: 2, color: Colors.black), _cell('РУЛЬ (ESP32)', '${_telemetry.rudderDeg.round()}°')])),
      ]),
    );
  }
}