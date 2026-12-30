import 'dart:math';
import 'package:flutter/material.dart';
class BoatPlanformWidget extends StatelessWidget {
  final String boatClass;
  final double headingDeg;
  final double size;
  const BoatPlanformWidget({super.key, required this.boatClass, this.headingDeg = 0, this.size = 28});
  @override
  Widget build(BuildContext context) {
    return SizedBox(width: size, height: size, child: Transform.rotate(angle: headingDeg * pi / 180.0, child: CustomPaint(painter: _HullPainter(boatClass))));
  }
}
class _HullPainter extends CustomPainter {
  final String boatClass;
  _HullPainter(this.boatClass);
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final c = boatClass.toLowerCase();
    final fill = Paint()..color = const Color(0xFF0EA5E9);
    final line = Paint()..color = const Color(0xFFE0F2FE)..style = PaintingStyle.stroke..strokeWidth = 1.3;
    final p = Path();
    if (c.contains('49') || c.contains('29')) {
      canvas.drawRect(Rect.fromLTWH(w * 0.08, h * 0.36, w * 0.84, h * 0.42), line);
      canvas.drawLine(Offset(w * 0.5, h * 0.14), Offset(w * 0.5, h * 0.02), line);
      p..moveTo(w * 0.5, h * 0.14)..lineTo(w * 0.62, h * 0.9)..lineTo(w * 0.38, h * 0.9)..close();
    } else {
      p..moveTo(w * 0.28, h * 0.1)..lineTo(w * 0.72, h * 0.1)..lineTo(w * 0.76, h * 0.9)..lineTo(w * 0.24, h * 0.9)..close();
    }
    canvas.drawPath(p, fill);
    canvas.drawPath(p, line);
  }
  @override
  bool shouldRepaint(covariant _HullPainter old) => old.boatClass != boatClass;
}
class WindRibbonsOverlay extends StatelessWidget {
  final double twdDeg;
  final double twsKts;
  const WindRibbonsOverlay({super.key, required this.twdDeg, required this.twsKts});
  @override
  Widget build(BuildContext context) {
    return SizedBox(height: 54, width: double.infinity, child: ClipRect(child: CustomPaint(painter: _RibbonsPainter(twdDeg, twsKts))));
  }
}
class _RibbonsPainter extends CustomPainter {
  final double twdDeg, twsKts;
  _RibbonsPainter(this.twdDeg, this.twsKts);
  @override
  void paint(Canvas canvas, Size size) {
    final d = sqrt(size.width * size.width + size.height * size.height);
    canvas.save();
    canvas.translate(size.width / 2, size.height / 2);
    canvas.rotate((twdDeg + 180.0) * pi / 180.0);
    for (double x = -d / 2; x <= d / 2; x += 36.0) {
      final col = sin(x * 0.03) >= 0 ? const Color(0xFFF59E0B) : const Color(0xFF2DD4BF);
      final pt = Paint()..color = col.withValues(alpha: 0.35)..strokeWidth = 1.6..style = PaintingStyle.stroke;
      final path = Path()..moveTo(x, -d / 2)..quadraticBezierTo(x + 9, 0, x, d / 2);
      canvas.drawPath(path, pt);
    }
    canvas.restore();
  }
  @override
  bool shouldRepaint(covariant _RibbonsPainter old) => (old.twdDeg - twdDeg).abs() > 0.5 || (old.twsKts - twsKts).abs() > 0.3;
}
