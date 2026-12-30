import 'dart:convert';
import 'dart:math';

class SailingMath {
  static const double earthRadius = 6371000.0;

  static double toRad(double deg) => deg * pi / 180.0;
  static double toDeg(double rad) => (rad * 180.0 / pi + 360.0) % 360.0;

  static double normalizeAngle(double deg) => (deg % 360.0 + 360.0) % 360.0;

  static double angleDiffSigned(double a, double b) {
    return ((a - b + 540.0) % 360.0) - 180.0;
  }

  /// Дистанция в метрах по формуле гаверсинусов
  static double distanceMeters(double lat1, double lon1, double lat2, double lon2) {
    final dLat = toRad(lat2 - lat1);
    final dLon = toRad(lon2 - lon1);
    final a = sin(dLat / 2.0) * sin(dLat / 2.0) +
        cos(toRad(lat1)) * cos(toRad(lat2)) * sin(dLon / 2.0) * sin(dLon / 2.0);
    return earthRadius * 2.0 * atan2(sqrt(a), sqrt(1.0 - a));
  }

  /// Истинный пеленг (0..359°)
  static double bearingDeg(double lat1, double lon1, double lat2, double lon2) {
    final y = sin(toRad(lon2 - lon1)) * cos(toRad(lat2));
    final x = cos(toRad(lat1)) * sin(toRad(lat2)) -
        sin(toRad(lat1)) * cos(toRad(lat2)) * cos(toRad(lon2 - lon1));
    return toDeg(atan2(y, x));
  }

  /// Расстояние до стартовой линии (отрицательное = до линии, положительное = OCS)
  static double distanceToStartLine({
    required double boatLat,
    required double boatLon,
    required double rcLat,
    required double rcLon,
    required double pinLat,
    required double pinLon,
    required double mark1Lat,
    required double mark1Lon,
  }) {
    final ref = toRad((rcLat + pinLat) / 2.0);
    final mLat = 111132.0;
    final mLon = 111320.0 * cos(ref);
    final bx = (boatLon - pinLon) * mLon;
    final by = (boatLat - pinLat) * mLat;
    final rx = (rcLon - pinLon) * mLon;
    final ry = (rcLat - pinLat) * mLat;
    final mx = (mark1Lon - pinLon) * mLon;
    final my = (mark1Lat - pinLat) * mLat;
    final len = sqrt(rx * rx + ry * ry);
    if (len < 0.5) return 0.0;
    final cb = (rx * by - ry * bx) / len;
    final cm = (rx * my - ry * mx) / len;
    return (cb * cm) > 0 ? cb.abs() : -cb.abs();
  }

  /// VMG (узлы) на ветер или на следующий знак
  static double calcVmgKnots({
    required double sogKnots,
    required double cogDeg,
    required double targetDeg,
  }) {
    final diff = angleDiffSigned(cogDeg, targetDeg).abs();
    return sogKnots * cos(toRad(diff));
  }

  /// Биссектриса угла между левым и правым галсом (авторасчет направления ветра TWD)
  static double bisectWindDirection(double portTackCog, double stbdTackCog) {
    final s = sin(toRad(portTackCog)) + sin(toRad(stbdTackCog));
    final c = cos(toRad(portTackCog)) + cos(toRad(stbdTackCog));
    return toDeg(atan2(s, c));
  }

  /// Парсер импорта треков с яхтенных приборов (.gpx, .vkx, .vtk, .fit, RaceSense CSV/JSON)
  static List<Map<String, dynamic>> parseExternalTrack(String filename, String content) {
    final lower = filename.toLowerCase();
    final points = <Map<String, dynamic>>[];

    if (lower.endsWith('.gpx')) {
      final reg = RegExp(r'<trkpt[^>]*lat="([^"]+)"[^>]*lon="([^"]+)"', caseSensitive: false);
      for (final m in reg.allMatches(content)) {
        final lat = double.tryParse(m.group(1) ?? '');
        final lon = double.tryParse(m.group(2) ?? '');
        if (lat != null && lon != null) {
          points.add({'ts': DateTime.now().millisecondsSinceEpoch, 'lat': lat, 'lon': lon, 'sog': 0.0, 'cog': 0.0});
        }
      }
      return points;
    }

    // JSON / JSONL / RaceSense
    if (content.trimLeft().startsWith('{') || content.trimLeft().startsWith('[')) {
      try {
        final decoded = jsonDecode(content);
        final list = decoded is List ? decoded : (decoded['points'] ?? decoded['track'] ?? []);
        for (final item in list) {
          if (item is Map && item['lat'] != null && item['lon'] != null) {
            points.add(Map<String, dynamic>.from(item));
          }
        }
        if (points.isNotEmpty) return points;
      } catch (_) {}
    }

    // CSV / Vakaros (.vkx) / Velocitek (.vtk) / Garmin (.fit экспорт) / RaceSense CSV
    final lines = const LineSplitter().convert(content);
    for (final line in lines) {
      final sep = line.contains(';') ? ';' : ',';
      final cols = line.split(sep).map((e) => e.trim()).toList();
      if (cols.length < 2) continue;
      double? lat;
      double? lon;
      double sog = 0.0;
      double cog = 0.0;
      for (int i = 0; i < cols.length - 1; i++) {
        final v1 = double.tryParse(cols[i]);
        final v2 = double.tryParse(cols[i + 1]);
        if (v1 != null && v2 != null && v1.abs() <= 90 && v2.abs() <= 180 && (v1.abs() > 1 && v2.abs() > 1)) {
          lat = v1;
          lon = v2;
          if (i + 2 < cols.length) sog = double.tryParse(cols[i + 2]) ?? 0.0;
          if (i + 3 < cols.length) cog = double.tryParse(cols[i + 3]) ?? 0.0;
          break;
        }
      }
      if (lat != null && lon != null) {
        points.add({'ts': DateTime.now().millisecondsSinceEpoch, 'lat': lat, 'lon': lon, 'sog': sog, 'cog': cog});
      }
    }
    return points;
  }
  static double basePolarKnots(String boatClass, double twsKts, double absTwa) {
    final c = boatClass.trim().toLowerCase();
    if (c.contains('49') || c.contains('29') || c.contains('nacra')) {
      final w = (twsKts / 12.0).clamp(0.32, 1.75).toDouble();
      final a = absTwa.abs();
      final k = c.contains('49') ? 1.0 : (c.contains('nacra') ? 1.12 : 0.78);
      final b = a < 55 ? 6.8 : (a < 85 ? 8.4 : (a < 120 ? 11.2 : (a < 155 ? 12.2 : 9.8)));
      return double.parse((b * w * k).toStringAsFixed(2));
    }
    return double.parse((3.7 * (twsKts / 11.5).clamp(0.28, 1.18)).toStringAsFixed(2));
  }
}
