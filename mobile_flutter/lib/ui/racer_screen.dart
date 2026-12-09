import 'dart:async';
import 'package:flutter/material.dart';
import '../services/telemetry_service.dart';

class RacerScreen extends StatefulWidget {
  final TelemetryService service;
  const RacerScreen({super.key, required this.service});
  @override
  State<RacerScreen> createState() => _RacerScreenState();
}

class _RacerScreenState extends State<RacerScreen> {
  bool _blackBox = false;
  double _fontScale = 1.0;
  final Map<String, bool> _visible = {'timer': true, 'line': true, 'speed': true, 'cog': true, 'vmg_opt': true, 'mark1': true, 'heel': true, 'rudder': true, 'tacks': true};
  Timer? _t;
  @override
  void initState() { super.initState(); _t = Timer.periodic(const Duration(milliseconds: 500), (_) { if (mounted) setState(() {}); }); }
  @override
  void dispose() { _t?.cancel(); super.dispose(); }
  String _fmtTimer() { final now = DateTime.now().millisecondsSinceEpoch / 1000.0; final tgt = widget.service.startTimestamp; if (tgt <= 0) return '05:00'; final d = (tgt - now).round(); final a = d.abs(); return (d > 0 ? '-' : '+') + (a ~/ 60).toString().padLeft(2, '0') + ':' + (a % 60).toString().padLeft(2, '0'); }

  void _openConfig() { showModalBottomSheet(context: context, builder: (ctx) => StatefulBuilder(builder: (c, st) => Padding(padding: const EdgeInsets.all(14), child: Column(mainAxisSize: MainAxisSize.min, children: [DropdownButton<String>(value: widget.service.boatClass, items: ['Optimist Carter','Cadet','ILCA','SB20'].map((e) => DropdownMenuItem(value: e, child: Text(e))).toList(), onChanged: (v) { if (v != null) { setState(() => widget.service.boatClass = v); st(() {}); } }), Row(children: [const Text('Размер: '), Expanded(child: Slider(min: 0.7, max: 1.5, value: _fontScale, onChanged: (v) { setState(() => _fontScale = v); st(() {}); }))]), Wrap(spacing: 6, children: _visible.keys.map((k) => FilterChip(label: Text(k), selected: _visible[k]!, onSelected: (v) { setState(() => _visible[k] = v); st(() {}); })).toList())])))); }
  void _openFleetMap() { showDialog(context: context, builder: (_) => AlertDialog(title: const Text('Мини-карта флота (нажмите на яхту)'), content: SizedBox(width: 300, height: 260, child: ListView(children: widget.service.allBoats.values.map((b) { final t = b['telemetry'] ?? {}; final kmh = (((t['sog'] ?? 0) as num) * 1.852).toStringAsFixed(1); return ListTile(title: Text(' ·  км/ч'), subtitle: Text('Курс: ° | Крен: °'), onTap: () => ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(':  км/ч, курс °, крен °')))); }).toList())), actions: [TextButton(onPressed: () => Navigator.pop(context), child: const Text('Закрыть'))])); }
  @override
  Widget build(BuildContext context) { final s = widget.service; if (_blackBox) return Scaffold(backgroundColor: Colors.black, body: Center(child: ElevatedButton(onPressed: () => setState(() => _blackBox = false), child: Text('Черный ящик ( тчк) - Вкл. экран')))); final tiles = <Widget>[]; void addT(String k, String lbl, String val) { if (_visible[k] == true) tiles.add(Container(decoration: BoxDecoration(border: Border.all(color: Colors.black, width: 2), borderRadius: BorderRadius.circular(8)), child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [Text(lbl, style: TextStyle(fontSize: 11 * _fontScale, fontWeight: FontWeight.bold, color: Colors.black54)), Text(val, textAlign: TextAlign.center, style: TextStyle(fontSize: 28 * _fontScale, fontWeight: FontWeight.w900, color: Colors.black))]))); } addT('timer', 'ТАЙМЕР', _fmtTimer()); addT('line', 'ДО ЛИНИИ', ' м'); addT('speed', 'СКОРОСТЬ', ' км/ч'); addT('cog', 'КУРС/КОМПАС', '°'); addT('vmg_opt', 'ПОЛЯРА ()', s.polarAdvice); addT('mark1', 'ДО ЗНАКА 1', ' м'); addT('heel', 'КРЕН', '°'); addT('rudder', 'РУЛЬ ESP', '°'); addT('tacks', 'ПОВОРОТЫ О/Ф', ' / '); return Scaffold(backgroundColor: Colors.white, appBar: AppBar(backgroundColor: Colors.black, foregroundColor: Colors.white, title: Text(' ·  км/ч'), actions: [IconButton(icon: const Icon(Icons.map), onPressed: _openFleetMap), IconButton(icon: const Icon(Icons.tune), onPressed: _openConfig), IconButton(icon: const Icon(Icons.balance), onPressed: s.calibrateZero), IconButton(icon: const Icon(Icons.visibility_off), onPressed: () => setState(() => _blackBox = true))]), body: GridView.count(padding: const EdgeInsets.all(8), crossAxisCount: 2, childAspectRatio: 1.45, mainAxisSpacing: 8, crossAxisSpacing: 8, children: tiles)); }
}
