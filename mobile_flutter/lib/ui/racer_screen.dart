import 'dart:async';
import 'package:flutter/material.dart';
import 'package:sensors_plus/sensors_plus.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong2.dart';
import '../services/telemetry_service.dart';

class RacerScreen extends StatefulWidget {
  final TelemetryService service;
  const RacerScreen({super.key, required this.service});
  @override
  State<RacerScreen> createState() => _RacerScreenState();
}

class _RacerScreenState extends State<RacerScreen> {
  bool _bb = false, _showMap = false;
  double _sc = 1.0;
  Timer? _t;
  final _v = {'t1': true, 'line': true, 'speed': true, 'cog': true, 'polar': true, 'mark1': true, 'vmg': true, 'heel': true, 'rudder': true, 'tacks': true};

  @override
  void initState() {
    super.initState();
    _t = Timer.periodic(const Duration(milliseconds: 500), (_) { if (mounted) setState(() {}); });
  }

  @override
  void dispose() { _t?.cancel(); super.dispose(); }

  String _ft() {
    final n = DateTime.now().millisecondsSinceEpoch / 1000.0, g = widget.service.startTimestamp;
    if (g <= 0) return '05:00';
    final d = (g - n).round(), a = d.abs();
    return '${d > 0 ? '-' : '+'}${(a ~/ 60).toString().padLeft(2, '0')}:${(a % 60).toString().padLeft(2, '0')}';
  }

