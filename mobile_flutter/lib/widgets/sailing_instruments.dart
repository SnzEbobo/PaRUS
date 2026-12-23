import 'dart:math';
import 'package:flutter/material.dart';

class SailingInstrumentsGrid8 extends StatelessWidget {
  final double awa, twa, aws, tws, hdg, cog, twd, bs, sog, vmg, heel, pitch, rudder, depth, curSet, curDrift, loadKg, polarPct;
  const SailingInstrumentsGrid8({
    super.key,
    this.awa = 32, this.twa = 42, this.aws = 14.5, this.tws = 11.2,
    this.hdg = 45, this.cog = 49, this.twd = 88, this.bs = 6.85,
    this.sog = 7.12, this.vmg = 5.10, this.heel = 14.0, this.pitch = -1.8,
    this.rudder = 3.5, this.depth = 12.4, this.curSet = 135, this.curDrift = 0.65,
    this.loadKg = 185, this.polarPct = 96.4,
  });

  @override
  Widget build(BuildContext context) {
    final items = [
      _DialCard("1. WIND", "AWA ${awa.abs().round()}°", "${aws.toStringAsFixed(1)} kt", "TWS ${tws.toStringAsFixed(1)}", const Color(0xFFFFA500), awa / 180),
      _DialCard("2. COMPASS", "${hdg.round().toString().padLeft(3,'0')}°", "COG ${cog.round()}°", "TWD ${twd.round()}°", const Color(0xFF00C8FF), hdg / 360),
      _DialCard("3. SPEED", "${bs.toStringAsFixed(2)} kt", "SOG ${sog.toStringAsFixed(1)}", "VMG ${vmg.toStringAsFixed(1)}", const Color(0xFF00E676), (bs / 15).clamp(0, 1)),
      _DialCard("4. HEEL/PITCH", "${heel.abs().toStringAsFixed(1)}°", "PITCH ${pitch >= 0 ? '+' : ''}${pitch.toStringAsFixed(1)}°", heel.abs() > 25 ? "ПЕРЕКРЕН!" : "НОРМА", heel.abs() > 25 ? const Color(0xFFEB3241) : const Color(0xFF00E676), (heel.abs() / 45).clamp(0, 1)),
      _DialCard("5. RUDDER", "${rudder.abs().toStringAsFixed(1)}°", rudder > 0.2 ? "STBD" : "PORT", rudder.abs() > 8 ? "ТОРМОЗ РУЛЁМ" : "НОРМА 2-4°", rudder.abs() > 8 ? const Color(0xFFEB3241) : const Color(0xFFFFA500), (rudder.abs() / 40).clamp(0, 1)),
      _DialCard("6. DEPTH", "${depth.toStringAsFixed(1)} m", depth < 3.0 ? "МЕЛЬ!" : "ГЛУБИНА ОК", "ALARM < 3.0m", depth < 3.0 ? const Color(0xFFEB3241) : const Color(0xFF00AAFF), (depth / 30).clamp(0, 1)),
      _DialCard("7. CURRENT", "${curDrift.toStringAsFixed(2)} kt", "SET ${curSet.round()}°", "REL ${((curSet - hdg + 360) % 360).round()}°", const Color(0xFF00DCFF), (curDrift / 3).clamp(0, 1)),
      _DialCard("8. LOAD/POLAR", "${polarPct.toStringAsFixed(1)}%", "${loadKg.round()} kg", "FORESTAY & VPP", const Color(0xFF00E676), (polarPct / 110).clamp(0, 1)),
    ];
    return GridView.count(
      crossAxisCount: 2,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      mainAxisSpacing: 8,
      crossAxisSpacing: 8,
      childAspectRatio: 1.25,
      children: items,
    );
  }
}

class _DialCard extends StatelessWidget {
  final String title, mainVal, sub1, sub2;
  final Color accent;
  final double ratio;
  const _DialCard(this.title, this.mainVal, this.sub1, this.sub2, this.accent, this.ratio);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: const Color(0xFF0C0F14), borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0xFF2D3746), width: 1.5)),
      child: Stack(
        alignment: Alignment.center,
        children: [
          CustomPaint(size: const Size(110, 110), painter: _ArcGaugePainter(accent, ratio)),
          Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(title, style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 10, fontWeight: FontWeight.bold, fontFamily: 'monospace')),
              const SizedBox(height: 2),
              Text(mainVal, style: TextStyle(color: accent, fontSize: 19, fontWeight: FontWeight.w900, fontFamily: 'monospace')),
              Text(sub1, style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.bold, fontFamily: 'monospace')),
              Text(sub2, style: const TextStyle(color: Color(0xFF64748B), fontSize: 9.5, fontFamily: 'monospace')),
            ],
          ),
        ],
      ),
    );
  }
}

class _ArcGaugePainter extends CustomPainter {
  final Color color;
  final double ratio;
  _ArcGaugePainter(this.color, this.ratio);

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromLTWH(4, 4, size.width - 8, size.height - 8);
    canvas.drawArc(rect, 150 * pi / 180, 240 * pi / 180, false, Paint()..color = const Color(0xFF1E293B)..style = PaintingStyle.stroke..strokeWidth = 7..strokeCap = StrokeCap.round);
    canvas.drawArc(rect, 150 * pi / 180, 240 * ratio * pi / 180, false, Paint()..color = color..style = PaintingStyle.stroke..strokeWidth = 7..strokeCap = StrokeCap.round);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}

class StartLineRadarWidget extends StatelessWidget {
  final double dtl, ttb;
  final int secToStart;
  final double cog, sog;
  final VoidCallback? onPingPin, onSyncTimer, onPingBoat;
  const StartLineRadarWidget({super.key, this.dtl = 18.5, this.ttb = -1.2, this.secToStart = 38, this.cog = 12, this.sog = 5.4, this.onPingPin, this.onSyncTimer, this.onPingBoat});

  @override
  Widget build(BuildContext context) {
    final ttbCol = ttb > 2 ? const Color(0xFFEB3241) : (ttb < -2 ? const Color(0xFFFFB400) : const Color(0xFF00E676));
    final mm = (secToStart ~/ 60).toString().padLeft(2, '0');
    final ss = (secToStart % 60).toString().padLeft(2, '0');
    return Container(
      margin: const EdgeInsets.only(top: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: const Color(0xFF0C0F14), borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0xFF2D3746), width: 1.5)),
      child: Column(
        children: [
          const Text("9. START LINE RADAR (DTL / TTB)", style: TextStyle(color: Color(0xFF38BDF8), fontSize: 11, fontWeight: FontWeight.bold, fontFamily: 'monospace')),
          SizedBox(height: 120, width: double.infinity, child: CustomPaint(painter: _RadarPainter(cog, sog, dtl))),
          const SizedBox(height: 8),
          Row(
            children: [
              Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFD97706), padding: const EdgeInsets.symmetric(vertical: 12)), onPressed: onPingPin, child: const Text("PING PIN", style: TextStyle(fontWeight: FontWeight.bold)))),
              const SizedBox(width: 6),
              Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF2563EB), padding: const EdgeInsets.symmetric(vertical: 12)), onPressed: onSyncTimer, child: const Text("SYNC 5:00", style: TextStyle(fontWeight: FontWeight.bold)))),
              const SizedBox(width: 6),
              Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF059669), padding: const EdgeInsets.symmetric(vertical: 12)), onPressed: onPingBoat, child: const Text("PING BOAT", style: TextStyle(fontWeight: FontWeight.bold)))),
            ],
          ),
          const SizedBox(height: 6),
          Container(
            padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 8),
            decoration: BoxDecoration(color: const Color(0xFF141922), borderRadius: BorderRadius.circular(8)),
            child: Row(
              mainAxisAlignment: MainAxisAlignment.spaceAround,
              children: [
                Column(children: [Text("${dtl.toStringAsFixed(1)}m", style: TextStyle(color: dtl < 0 ? const Color(0xFFEB3241) : Colors.white, fontSize: 16, fontWeight: FontWeight.bold, fontFamily: 'monospace')), const Text("DIST TO LINE", style: TextStyle(color: Color(0xFF8C9BB0), fontSize: 9))]),
                Column(children: [Text("$mm:$ss", style: const TextStyle(color: Color(0xFF00C8FF), fontSize: 18, fontWeight: FontWeight.bold, fontFamily: 'monospace')), const Text("START TIMER", style: TextStyle(color: Color(0xFF8C9BB0), fontSize: 9))]),
                Column(children: [Text("${ttb >= 0 ? '+' : ''}${ttb.toStringAsFixed(1)}s", style: TextStyle(color: ttbCol, fontSize: 16, fontWeight: FontWeight.bold, fontFamily: 'monospace')), const Text("TIME TO BURN", style: TextStyle(color: Color(0xFF8C9BB0), fontSize: 9))]),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _RadarPainter extends CustomPainter {
  final double cog, sog, dtl;
  _RadarPainter(this.cog, this.sog, this.dtl);
  @override
  void paint(Canvas canvas, Size size) {
    final c = Offset(size.width / 2, size.height * 0.55);
    canvas.drawLine(Offset(c.dx - 90, c.dy - 8), Offset(c.dx + 90, c.dy + 8), Paint()..color = Colors.white70..strokeWidth = 2.5);
    canvas.drawCircle(Offset(c.dx - 90, c.dy - 8), 6, Paint()..color = const Color(0xFFFF9600));
    canvas.drawRect(Rect.fromCenter(center: Offset(c.dx + 90, c.dy + 8), width: 16, height: 8), Paint()..color = const Color(0xFF00D264));
    final yPos = Offset(c.dx - 12, c.dy + (dtl.clamp(-30, 50) * 0.8));
    canvas.drawLine(yPos, Offset(yPos.dx + 12 * sin(cog * pi / 180), yPos.dy - 35 * cos(cog * pi / 180)), Paint()..color = const Color(0xFF00C8FF)..strokeWidth = 2);
    canvas.save(); canvas.translate(yPos.dx, yPos.dy); canvas.rotate(cog * pi / 180);
    final p = Path()..moveTo(0, -10)..lineTo(-5, 8)..lineTo(5, 8)..close();
    canvas.drawPath(p, Paint()..color = Colors.white);
    canvas.restore();
  }
  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => true;
}
