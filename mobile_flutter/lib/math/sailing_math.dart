import 'dart:math';

class GeoPoint {
  final double lat;
  final double lon;
  GeoPoint(this.lat, this.lon);
}

class SailingMath {
  /// Расстояние в метрах от яхты (p) до стартовой линии (rc - Судно ГК, pin - Буй)
  /// Отрицательное значение = фальстарт (OCS)
  static double distanceToStartLine(GeoPoint p, GeoPoint rc, GeoPoint pin) {
    double kx = 111320.0 * cos(rc.lat * pi / 180.0);
    double ky = 110540.0;

    double px = (p.lon - rc.lon) * kx;
    double py = (p.lat - rc.lat) * ky;
    double bx = (pin.lon - rc.lon) * kx;
    double by = (pin.lat - rc.lat) * ky;

    double len = sqrt(bx * bx + by * by);
    if (len == 0) return 0.0;
    return (px * by - py * bx) / len;
  }

  /// VMG (скорость приближения к знаку)
  static double calculateVMG(double sog, double cogDeg, double targetBearingDeg) {
    return sog * cos((cogDeg - targetBearingDeg) * pi / 180.0);
  }
}