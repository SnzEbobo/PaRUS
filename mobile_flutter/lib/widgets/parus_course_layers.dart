import 'dart:math';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
List<CircleMarker> buildZone3LoaCircles(List<LatLng> marks, double zone3LoaM) {
  return marks.map((pt) => CircleMarker(point: pt, radius: zone3LoaM, useRadiusInMeter: true, color: const Color(0x2238BDF8), borderColor: const Color(0xFF38BDF8), borderStrokeWidth: 1.6)).toList();
}
List<Polyline> buildLaylinePolylines(LatLng mark, double twdDeg, double tackHalfDeg, double shiftDeg, {double lengthM = 220}) {
  LatLng step(double brgDeg) {
    final r = brgDeg * pi / 180.0;
    final dLat = (lengthM * cos(r)) / 111320.0;
    final dLon = (lengthM * sin(r)) / (111320.0 * max(0.2, cos(mark.latitude * pi / 180.0)));
    return LatLng(mark.latitude + dLat, mark.longitude + dLon);
  }
  final base = (twdDeg + shiftDeg + 180.0) % 360.0;
  return [
    Polyline(points: [mark, step((base + tackHalfDeg) % 360.0)], strokeWidth: 1.8, color: const Color(0xAA22C55E)),
    Polyline(points: [mark, step((base - tackHalfDeg + 360.0) % 360.0)], strokeWidth: 1.8, color: const Color(0xAAEF4444)),
  ];
}
