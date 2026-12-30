import 'package:flutter/material.dart';
import '../services/role_hub_controller.dart';
import '../services/telemetry_service.dart';
import 'parus_tactics_panel.dart';
class ParusRoleConsole extends StatefulWidget {
  final TelemetryService service;
  const ParusRoleConsole({super.key, required this.service});
  @override
  State<ParusRoleConsole> createState() => _ParusRoleConsoleState();
}
class _ParusRoleConsoleState extends State<ParusRoleConsole> {
  late final RoleHubController _hub;
  @override
  void initState() {
    super.initState();
    _hub = RoleHubController(widget.service)..addListener(() { if (mounted) setState(() {}); });
    _hub.refreshHealth();
  }
  @override
  void dispose() { _hub.dispose(); super.dispose(); }
  Widget _scoreRow(String label, int val, ValueChanged<int> onPick) {
    return Padding(padding: const EdgeInsets.symmetric(vertical: 2), child: Row(children: [
      SizedBox(width: 96, child: Text(label, style: const TextStyle(color: Color(0xFFCBD5E1), fontSize: 11.5))),
      Expanded(child: Wrap(spacing: 4, children: [1, 2, 3, 4, 5].map((n) => ChoiceChip(label: Text("$n", style: const TextStyle(fontSize: 11)), selected: val == n, visualDensity: VisualDensity.compact, onSelected: (_) => onPick(n))).toList())),
    ]));
  }
  @override
  Widget build(BuildContext context) {
    final s = widget.service;
    const labels = {
      ParusRoleView.racer: "Гонщик",
      ParusRoleView.kids: "Детский",
      ParusRoleView.coach: "Тренер",
      ParusRoleView.judge: "Судья",
      ParusRoleView.course: "Дистанция",
    };
    return SafeArea(child: SingleChildScrollView(padding: const EdgeInsets.symmetric(vertical: 6), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Wrap(spacing: 6, runSpacing: 4, alignment: WrapAlignment.spaceBetween, children: [
        Text("Узел: ${_hub.activeNode} (${_hub.activePingMs} мс)", style: const TextStyle(color: Color(0xFF7DD3FC), fontSize: 11)),
        Text("Батарея: ${_hub.batteryPct}%${_hub.ecoMode ? " · ЭКО" : ""}", style: const TextStyle(color: Color(0xFF94A3B8), fontSize: 11)),
      ]),
      const SizedBox(height: 6),
      Wrap(spacing: 6, runSpacing: 4, children: labels.entries.map((e) => ChoiceChip(label: Text(e.value, style: const TextStyle(fontSize: 11.5)), selected: _hub.view == e.key, visualDensity: VisualDensity.compact, onSelected: (_) => _hub.setView(e.key))).toList()),
      const SizedBox(height: 8),
      if (_hub.view == ParusRoleView.kids) Card(color: const Color(0xFF071326), child: Padding(padding: const EdgeInsets.all(14), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Text(_hub.kidsSimpleCue, textAlign: TextAlign.center, style: const TextStyle(color: Color(0xFFFDE047), fontSize: 18, fontWeight: FontWeight.w800)),
        const SizedBox(height: 10),
        _scoreRow("Сон", _hub.sleepScore, (v) => setState(() => _hub.sleepScore = v)),
        _scoreRow("Тепло", _hub.coldScore, (v) => setState(() => _hub.coldScore = v)),
        _scoreRow("Внимание", _hub.focusScore, (v) => setState(() => _hub.focusScore = v)),
        _scoreRow("Нагрузка", _hub.rpeScore, (v) => setState(() => _hub.rpeScore = v)),
        const SizedBox(height: 6),
        ElevatedButton(onPressed: _hub.saveCheckin, child: const Text("Сохранить чек-ин")),
      ]))),
      if (_hub.view == ParusRoleView.coach || _hub.view == ParusRoleView.racer) ...[
        ParusTacticsPanel(service: s),
        Wrap(spacing: 8, runSpacing: 4, children: [
          OutlinedButton(onPressed: () => _hub.startLagCalibrationLeg(1, s.cogDeg * 0 + s.targetPolarKnots), child: const Text("k_STW Галс 1 (90 с)")),
          OutlinedButton(onPressed: () => _hub.startLagCalibrationLeg(2, s.targetPolarKnots), child: const Text("k_STW Галс 2 (90 с)")),
          if (_hub.calibSecLeft > 0) Text("Осталось: ${_hub.calibSecLeft} с", style: const TextStyle(color: Colors.amber)),
          if (_hub.estDriftKts > 0) Text("Оценка течения: ${_hub.estDriftKts.toStringAsFixed(2)} уз", style: const TextStyle(color: Color(0xFF38BDF8))),
        ]),
      ],
      if (_hub.view == ParusRoleView.judge) Card(color: const Color(0xFF0F172A), child: Padding(padding: const EdgeInsets.all(10), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Wrap(spacing: 8, runSpacing: 4, children: [
          ElevatedButton.icon(onPressed: _hub.toggleVoiceLog, icon: Icon(_hub.listening ? Icons.stop : Icons.mic), label: Text(_hub.listening ? "Стоп запись" : "Голос: ППГ 18 / 42")),
          FilterChip(label: Text(s.flagO ? "Флаг O: ВКЛ" : "Флаг O"), selected: s.flagO, onSelected: (v) => setState(() => s.flagO = v)),
        ]),
        const SizedBox(height: 6),
        Text("Очередь отправки: ${s.offlineRule42Queue.length} · Фраза: ${_hub.lastVoice}", style: const TextStyle(color: Color(0xFFE2E8F0), fontSize: 11.5)),
      ]))),
      if (_hub.view == ParusRoleView.course) Card(color: const Color(0xFF0F172A), child: Padding(padding: const EdgeInsets.all(10), child: Text("Класс: ${s.boatClass} · LOA ${s.hullLoa.toStringAsFixed(2)} м · Зона 3×LOA = ${s.zone3LoaM.toStringAsFixed(2)} м · Цель VPP = ${s.targetPolarKnots.toStringAsFixed(1)} уз", style: const TextStyle(color: Color(0xFFE2E8F0), fontSize: 12)))),
    ])));
  }
}
