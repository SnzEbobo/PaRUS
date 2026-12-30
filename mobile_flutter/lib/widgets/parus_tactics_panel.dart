import 'package:flutter/material.dart';
import '../services/telemetry_service.dart';
import 'parus_map_overlays.dart';
class ParusTacticsPanel extends StatefulWidget {
  final TelemetryService service;
  const ParusTacticsPanel({super.key, required this.service});
  @override
  State<ParusTacticsPanel> createState() => _ParusTacticsPanelState();
}
class _ParusTacticsPanelState extends State<ParusTacticsPanel> {
  Map<String, dynamic>? _data;
  @override
  void initState() { super.initState(); _reload(); }
  Future<void> _reload() async {
    final r = await widget.service.fetchProAnalytics();
    if (mounted) setState(() => _data = r);
  }
  @override
  Widget build(BuildContext context) {
    final s = widget.service;
    final rat = (_data?['ratios'] as Map?) ?? const {};
    final qc = (_data?['qc'] as Map?) ?? const {};
    final r42 = (_data?['rule42'] as Map?) ?? const {};
    final keys = const ['VMG/SOG', 'VMG/STW', 'SOG/STW', 'СКО/крен', 'Руль/крен', 'Поворот/ветер'];
    String fmt(dynamic v) => v is num ? v.toStringAsFixed(3) : '-';
    return Card(
      color: const Color(0xFF0F172A),
      margin: const EdgeInsets.symmetric(vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(10),
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            BoatPlanformWidget(boatClass: s.boatClass, headingDeg: s.compassDeg),
            const SizedBox(width: 8),
            Expanded(child: Text(' ·  · VPP  уз · 3×LOA  м', maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700))),
            IconButton(onPressed: _reload, icon: const Icon(Icons.refresh, color: Color(0xFF38BDF8), size: 18)),
          ]),
          const SizedBox(height: 6),
          LayoutBuilder(builder: (ctx, cs) {
            final cols = cs.maxWidth >= 460 ? 3 : 2;
            final w = (cs.maxWidth - 6.0 * (cols - 1)) / cols;
            return Wrap(spacing: 6, runSpacing: 6, children: keys.map((k) => Container(
              width: w, padding: const EdgeInsets.all(6),
              decoration: BoxDecoration(color: const Color(0xFF071326), borderRadius: BorderRadius.circular(6)),
              child: Row(children: [Expanded(child: Text(k, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: Color(0xFFCBD5E1), fontSize: 11))), Text(fmt(rat[k]), style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700))]),
            )).toList());
          }),
          const SizedBox(height: 6),
          Text('ИТОГО: STW= · 3×LOA= · ППГ42= · Очередь=', style: const TextStyle(color: Color(0xFFE2E8F0), fontSize: 11.5)),
        ]),
      ),
    );
  }
}
