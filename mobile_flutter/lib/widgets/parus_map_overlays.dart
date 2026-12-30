import 'dart:math';
import 'package:flutter/material.dart';
class BoatPlanformWidget extends StatelessWidget {
  final String boatClass;
  final double headingDeg;
  final double size;
  final Color hullColor;
  const BoatPlanformWidget({super.key, required this.boatClass, this.headingDeg = 0, this.size = 28, this.hullColor = const Color(0xFF0EA5E9)});
  @override
  Widget build(BuildContext context) {
    return SizedBox(width: size, height: size, child: Transform.rotate(angle: headingDeg * pi / 180.0, child: CustomPaint(painter: _HullPainter(boatClass, hullColor))));
  }
}
class _HullPainter extends CustomPainter {
  final String boatClass;
  final Color hullColor;
  _HullPainter(this.boatClass, this.hullColor);
  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width, h = size.height;
    final c = boatClass.toLowerCase();
    final fill = Paint()..color = hullColor;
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
  bool shouldRepaint(covariant _HullPainter old) => old.boatClass != boatClass || old.hullColor != hullColor;
}
class WindRibbonsOverlay extends StatefulWidget {
  final double twdDeg;
  final double twsKts;
  final double shiftDeg;
  final double zoom;
  final bool fillParent;
  const WindRibbonsOverlay({super.key, required this.twdDeg, required this.twsKts, this.shiftDeg = 0, this.zoom = 16, this.fillParent = false});
  @override
  State<WindRibbonsOverlay> createState() => _WindRibbonsOverlayState();
}
class _WindRibbonsOverlayState extends State<WindRibbonsOverlay> with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;
  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(vsync: this, duration: const Duration(seconds: 6))..repeat();
  }
  @override
  void dispose() { _ctrl.dispose(); super.dispose(); }
  @override
  Widget build(BuildContext context) {
    final body = IgnorePointer(child: ClipRect(child: AnimatedBuilder(animation: _ctrl, builder: (_, __) => CustomPaint(size: Size.infinite, painter: _RibbonsPainter(widget.twdDeg, widget.twsKts, widget.shiftDeg, widget.zoom, _ctrl.value * 2 * pi)))));
    return widget.fillParent ? Positioned.fill(child: body) : SizedBox(height: 54, width: double.infinity, child: body);
  }
}
class _RibbonsPainter extends CustomPainter {
  final double twdDeg, twsKts, shiftDeg, zoom, phase;
  _RibbonsPainter(this.twdDeg, this.twsKts, this.shiftDeg, this.zoom, this.phase);
  @override
  void paint(Canvas canvas, Size size) {
    final d = sqrt(size.width * size.width + size.height * size.height);
    final step = (46.0 - (zoom - 14.0) * 3.0).clamp(28.0, 52.0);
    final amp = (6.0 + shiftDeg.abs() * 0.6).clamp(6.0, 18.0);
    canvas.save();
    canvas.translate(size.width / 2, size.height / 2);
    canvas.rotate((twdDeg + shiftDeg + 180.0) * pi / 180.0);
    for (double x = -d / 2; x <= d / 2; x += step) {
      final wave = sin(x * 0.025 + phase) + shiftDeg * 0.08;
      final col = wave >= 0 ? const Color(0xFFF59E0B) : const Color(0xFF2DD4BF);
      final pt = Paint()..color = col.withValues(alpha: 0.30)..strokeWidth = 1.4..style = PaintingStyle.stroke;
      final path = Path();
      for (double y = -d / 2; y <= d / 2; y += 28.0) {
        final px = x + sin(y * 0.016 - phase) * amp;
        if (y == -d / 2) { path.moveTo(px, y); } else { path.lineTo(px, y); }
      }
      canvas.drawPath(path, pt);
    }
    canvas.restore();
  }
  @override
  bool shouldRepaint(covariant _RibbonsPainter old) => true;
}
