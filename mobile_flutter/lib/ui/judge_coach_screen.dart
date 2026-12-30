import '../widgets/parus_role_console.dart';
import '../widgets/parus_tactics_panel.dart';
import '../widgets/parus_map_overlays.dart';
// PARUS_MAG_BOARD_BRIDGE: toggleMagneticBoard('coach' | 'umpire' | 'start' | 'finish' | 'pk' | 'course' | 'measurer' | 'racer' | 'locker')
import '../widgets/sailing_instruments.dart';
// v5JudgeTabs: Start | Race | Debriefing ready
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import 'package:speech_to_text/speech_to_text.dart';
import '../services/telemetry_service.dart';

class JudgeCoachScreen extends StatefulWidget {
  final TelemetryService service;
  const JudgeCoachScreen({super.key, required this.service});

  @override
  State<JudgeCoachScreen> createState() => _JudgeCoachScreenState();
}

class _JudgeCoachScreenState extends State<JudgeCoachScreen> {
  final MapController _mapCtrl = MapController();
  final SpeechToText _speech = SpeechToText();
  final TextEditingController _sailCtrl = TextEditingController();
  final TextEditingController _noteCtrl = TextEditingController();

  String _selectedMarkKey = 'rc_boat';
  String _selectedFlag = 'RED_1';
  String _selectedRule = 'Пр. 10';
  String _shoreFilter = 'ALL';
  String _voiceTranscript = '';
  bool _isListening = false;
  final List<String> _finishLog = [];
  final List<List<double>> _boundaryPoints = [];
  Timer? _tm;

  @override
  void initState() {
    super.initState();
    _tm = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _tm?.cancel();
    _sailCtrl.dispose();
    _noteCtrl.dispose();
    super.dispose();
  }

  String _roleTitle(String role) {
    const map = {
      'chief_judge': 'Главный судья (Председатель ГК)',
      'course_setter': 'Установщик дистанции',
      'start_judge': 'Стартовый судья',
      'finish_judge': 'Судья на финише (Диктофон)',
      'umpire': 'Ампайр (Umpire)',
      'measurer': 'Меритель',
      'shore_judge': 'Береговой судья (Безопасность)',
      'coach': 'Тренер команды (Аналитика на воде)',
    };
    return map[role] ?? 'Судья / Тренер';
  }

  Future<void> _toggleVoiceDictation() async {
    if (_isListening) {
      await _speech.stop();
      setState(() => _isListening = false);
      return;
    }
    final avail = await _speech.initialize();
    if (!avail) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Голосовой ввод недоступен на устройстве')),
        );
      }
      return;
    }
    setState(() => _isListening = true);
    await _speech.listen(
      localeId: 'ru_RU',
      onResult: (res) {
        setState(() {
          _voiceTranscript = res.recognizedWords;
        });
      },
    );
  }

  void _recordFinishTap() {
    final nowStr = TimeOfDay.now().format(context);
    final sail = _sailCtrl.text.trim().toUpperCase();
    final entry = '$nowStr — Парус ${sail.isEmpty ? '?' : sail} ${_voiceTranscript.isNotEmpty ? '($_voiceTranscript)' : ''}';
    setState(() {
      _finishLog.insert(0, entry);
    });
    widget.service.sendJudgeLog({
      'sail_number': sail,
      'finish_time': nowStr,
      'transcript': _voiceTranscript,
    });
    _sailCtrl.clear();
  }


  void _openStaffPortfolioSheet() {
    final s = widget.service;
    final catCtrl = TextEditingController(text: s.staffCategory);
    final cityCtrl = TextEditingController(text: s.staffCity);
    final valCtrl = TextEditingController(text: s.staffValidTo);
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: const Color(0xFF0F172A),
      builder: (ctx) => Padding(
        padding: EdgeInsets.fromLTRB(16, 16, 16, MediaQuery.of(ctx).viewInsets.bottom + 16),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Портфолио (${_roleTitle(s.role)}) · ${s.deviceUuid}', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
              const SizedBox(height: 10),
              TextField(controller: catCtrl, decoration: const InputDecoration(labelText: 'Категория судьи / тренера (ССВК, СС1К, Тренер)', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: cityCtrl, decoration: const InputDecoration(labelText: 'Город / Субъект РФ', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: valCtrl, decoration: const InputDecoration(labelText: 'Срок действия удостоверения (ГГГГ-ММ-ДД)', isDense: true)),
              const SizedBox(height: 12),
              ElevatedButton(
                onPressed: () async {
                  await s.saveStaffPortfolio(category: catCtrl.text, city: cityCtrl.text, validTo: valCtrl.text);
                  if (ctx.mounted) Navigator.pop(ctx);
                },
                child: const Text('Сохранить на этом телефоне'),
              ),
            ],
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final s = widget.service;
    final r = s.role;

    final markers = <Marker>[
      Marker(
        point: LatLng(s.lat, s.lon),
        width: 34,
        height: 34,
        child: BoatPlanformWidget(boatClass: s.boatClass, headingDeg: s.compassDeg, size: 28),
      ),
    ];
    s.marks.forEach((k, m) {
      final col = k == 'start_pin'
          ? Colors.red
          : (k == 'finish_pin' ? Colors.blue : (k.contains('rc') ? Colors.lightBlueAccent : Colors.amber));
      markers.add(
        Marker(
          point: LatLng((m['lat'] as num).toDouble(), (m['lon'] as num).toDouble()),
          width: 72,
          height: 40,
          child: Column(
            children: [
              Icon(Icons.location_on, color: col, size: 22),
              Text(
                m['name'] ?? k,
                style: const TextStyle(fontSize: 9, backgroundColor: Colors.black87, color: Colors.white),
              ),
            ],
          ),
        ),
      );
    });
    s.allBoats.forEach((_, b) {
      final t = b['telemetry'] ?? {};
      if (t['lat'] != null && t['lon'] != null) {
        final ocs = (b['auto_ocs_flag'] ?? '').toString().isNotEmpty;
        markers.add(
          Marker(
            point: LatLng((t['lat'] as num).toDouble(), (t['lon'] as num).toDouble()),
            width: 68,
            height: 28,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
              decoration: BoxDecoration(
                color: ocs ? Colors.red.shade800 : Colors.green.shade800,
                borderRadius: BorderRadius.circular(4),
              ),
              child: Text('${b['sail_number']}', style: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold)),
            ),
          ),
        );
      }
    });

    return Scaffold(
      backgroundColor: s.sunMode ? Colors.white : const Color(0xFF090D16),
      appBar: AppBar(
        backgroundColor: const Color(0xFF111827),
        title: Text('${_roleTitle(r)} · ${s.isConnected ? '4G OK' : 'ОФФЛАЙН'}'),
        actions: [
          IconButton(tooltip: 'Солнце / Ночь', icon: Icon(s.sunMode ? Icons.dark_mode : Icons.wb_sunny), onPressed: s.toggleSunMode),
          IconButton(tooltip: 'Портфолио', icon: const Icon(Icons.badge_outlined), onPressed: _openStaffPortfolioSheet),
          IconButton(
            icon: const Icon(Icons.my_location),
            onPressed: () => _mapCtrl.move(LatLng(s.lat, s.lon), 15.5),
          ),
        ],
      ),
      body: Column(
        children: [
          // Верхняя часть: Карта акватории (общая для всех судейских ролей)
          Expanded(
            flex: 4,
            child: Stack(children: [FlutterMap(
              mapController: _mapCtrl,
              options: MapOptions(initialCenter: LatLng(s.lat, s.lon), initialZoom: 15.0),
              children: [
                TileLayer(urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', userAgentPackageName: 'ru.parus.app'),
                MarkerLayer(markers: markers),
              ],
            ), WindRibbonsOverlay(twdDeg: s.targetWindDirDeg, twsKts: s.liveWindSpeedKts, fillParent: true)]), WindRibbonsOverlay(twdDeg: s.targetWindDirDeg, twsKts: s.liveWindSpeedKts, fillParent: true)]), WindRibbonsOverlay(twdDeg: s.targetWindDirDeg, twsKts: s.liveWindSpeedKts, fillParent: true)]),
          ),

          // Нижняя часть: Специализированный пульт выбранной судейской роли
          Expanded(
            flex: 6,
            child: ListView(
              padding: const EdgeInsets.all(12),
              children: [
                if (r == 'chief_judge') ..._buildChiefJudgePanel(s),
                if (r == 'course_setter') ..._buildCourseSetterPanel(s),
                if (r == 'start_judge') ..._buildStartJudgePanel(s),
                if (r == 'finish_judge') ..._buildFinishJudgePanel(),
                if (r == 'umpire') ..._buildUmpirePanel(s),
                if (r == 'measurer') ..._buildMeasurerPanel(s),
                if (r == 'shore_judge') ..._buildShoreJudgePanel(s),
                if (r == 'coach') ...[FutureBuilder<List<http.Response>>(
  future: Future.wait([
    http.get(s.buildHttpUri('/api/v5/trener_docs/mobile_summary')),
    http.get(s.buildHttpUri('/api/v5/standings/${s.activeRegattaId}/1')),
  ]),
  builder: (ctx, snap) {
    if (!snap.hasData) return const SizedBox.shrink();
    final m = snap.data![0].statusCode == 200 ? jsonDecode(snap.data![0].body) : {};
    final st = snap.data![1].statusCode == 200 ? jsonDecode(snap.data![1].body) : {};
    final ban = (st['series_status']?['banner'] ?? 'Серия зачётна (IODA 2024)').toString();
    return Container(
      padding: const EdgeInsets.all(10),
      margin: const EdgeInsets.only(bottom: 8),
      decoration: BoxDecoration(color: const Color(0xFF0F172A), borderRadius: BorderRadius.circular(10), border: Border.all(color: const Color(0xFF38BDF8))),
      child: Text('Ebobo · TWS ${m['tws'] ?? 12} уз · Рейк ${m['rake_cm'] ?? 279} см · Сезинги ${m['sail_ties_mm'] ?? '0-2-2-2-3-3-2-1'} мм\n$ban', style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: Color(0xFFBAE6FD))),
    );
  },
), ListTile(dense: true, tileColor: const Color(0xFF0F172A), title: const Text('Кабинет Тренера: RUS 101 vs RUS 102', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)), subtitle: const Text('3 фазы: Старт 60 с · Лавировка (8–12°) · Огибания 3×LOA', style: TextStyle(fontSize: 11)), trailing: const Icon(Icons.analytics_outlined), onTap: () async { try { final m = jsonDecode((await http.get(s.buildHttpUri('/api/v5/trener_docs/mobile_summary'))).body); final st = jsonDecode((await http.get(s.buildHttpUri('/api/v5/standings/${s.activeRegattaId}/1'))).body); final ban = (st['series_status']?['banner'] ?? 'Серия зачётна (IODA 2024)').toString(); if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(duration: const Duration(seconds: 7), content: Text('TWS ${m['tws']} уз · Рейк ${m['rake_cm']} см · Сезинги ${m['sail_ties_mm']} мм · $ban'))); } catch (_) {} }), ParusRoleConsole(service: s), SailingInstrumentsGrid8(
      awa: s.appWindDeg, twa: (s.compassDeg - s.targetWindDirDeg + 540) % 360 - 180,
      aws: s.appWindKts, tws: s.liveWindSpeedKts, hdg: s.compassDeg, cog: s.cogDeg,
      twd: s.targetWindDirDeg, bs: s.sogKnots, sog: s.sogKnots, vmg: s.vmgKnots,
      heel: s.heelDeg, pitch: s.pitchDeg, rudder: s.rudderDeg, loadKg: s.sheetLoadKg,
    ),
    StartLineRadarWidget(
      dtl: s.distToStartLineM, ttb: s.burnTimeSec, cog: s.cogDeg, sog: s.sogKnots, onPingPin: () => s.pingMark('start_pin'), onSyncTimer: s.syncStartTimerToNearestMinute, onPingBoat: () => s.pingMark('rc_boat'),
      secToStart: s.startTimestamp > 0 ? ((s.startTimestamp + s.timerSyncOffsetSec) - DateTime.now().millisecondsSinceEpoch / 1000).round().clamp(0, 3600) : 0,
    ), const SizedBox(height: 10), ..._buildCoachWaterPanel(s)],
              ],
            ),
          ),
        ],
      ),
    );
  }

  List<Widget> _buildChiefJudgePanel(TelemetryService s) {
    final ocsBoats = s.allBoats.values.where((b) => (b['auto_ocs_flag'] ?? '').toString().isNotEmpty).toList();
    return [
      const Text('Контроль фальстартов (OCS / UFD / BFD)', style: TextStyle(fontWeight: FontWeight.bold, color: Colors.amber)),
      const SizedBox(height: 8),
      if (ocsBoats.isEmpty)
        const Text('Нарушений линии старта не зафиксировано.', style: TextStyle(color: Colors.white60))
      else
        ...ocsBoats.map((b) => Card(
              color: Colors.red.shade900,
              child: ListTile(
                title: Text('${b['sail_number']} — ${b['auto_ocs_flag']}', style: const TextStyle(fontWeight: FontWeight.bold)),
                trailing: ElevatedButton(
                  onPressed: () => s.sendRaceCommand('CLEAR_OCS', {'boat_id': b['boat_id']}),
                  child: const Text('Снять OCS'),
                ),
              ),
            )),
      const SizedBox(height: 12),
      Row(
        children: [
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700),
              onPressed: () => s.sendRaceCommand('REQUEST_ALL_TRACKS'),
              child: const Text('Собрать треки флота'),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.red.shade700),
              onPressed: () => s.sendRaceCommand('GENERAL_RECALL'),
              child: const Text('Общий отзыв'),
            ),
          ),
        ],
      ),
    ];
  }

  List<Widget> _buildCourseSetterPanel(TelemetryService s) {
    return [
      Container(
        padding: const EdgeInsets.all(10),
        margin: const EdgeInsets.only(bottom: 10),
        decoration: BoxDecoration(color: const Color(0xFF1E293B), borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFF0284C7))),
        child: Text(
          'Ветер (TWD): ${s.targetWindDirDeg.round()}° · Линия: ${s.lineBiasLabel} · Курс на Зн.1: ${s.targetWindDirDeg.round()}°',
          style: const TextStyle(color: Color(0xFF38BDF8), fontWeight: FontWeight.bold, fontSize: 12),
        ),
      ),
      const Text('Установка буев по GPS катера («Пинг знака»)', style: TextStyle(fontWeight: FontWeight.bold)),
      const SizedBox(height: 8),
      Wrap(
        spacing: 6,
        children: s.marks.keys.map((k) {
          return ChoiceChip(
            label: Text(s.marks[k]['name'] ?? k),
            selected: _selectedMarkKey == k,
            onSelected: (_) => setState(() => _selectedMarkKey = k),
          );
        }).toList(),
      ),
      const SizedBox(height: 8),
      Row(
        children: [
          Expanded(
            child: ElevatedButton.icon(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.blue.shade700, minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
              onPressed: () => s.pingMark(_selectedMarkKey),
              icon: const Icon(Icons.my_location),
              label: Text('Пинг знака ($_selectedMarkKey)'),
            ),
          ),
        ],
      ),
      const SizedBox(height: 8),
      Row(
        children: [
          Expanded(
            child: OutlinedButton(
              onPressed: () {
                _boundaryPoints.add([s.lat, s.lon]);
                setState(() {});
              },
              child: Text('+ Точка границы (${_boundaryPoints.length})'),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: ElevatedButton(
              onPressed: () {
                s.sendRaceCommand('SET_BOUNDARY', {'points': _boundaryPoints});
                _boundaryPoints.clear();
              },
              child: const Text('Сохранить BOUNDARY'),
            ),),
],
),
];
}
List<Widget> _buildStartJudgePanel(TelemetryService s) {
    final ocsBoats = s.allBoats.values.where((b) => (b['auto_ocs_flag'] ?? '').toString().isNotEmpty).toList();
    Future<void> logSig(String flg, String snd) async {
      try {
        await http.post(s.buildHttpUri('/api/v5/gk/signals/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_num': s.raceNumber, 'flag_code': flg, 'sound_info': snd, 'wind_info': 'TWD ${s.targetWindDirDeg.round()}°'}));
      } catch (_) {}
    }
    return [
      const Text('Стартовая процедура (ППГ Пр. 26, 29, 30)', style: TextStyle(fontWeight: FontWeight.bold)),
      const SizedBox(height: 8),
      Wrap(
        spacing: 6,
        children: ['P', 'I', 'Z', 'U', 'BLACK'].map((f) {
          return ChoiceChip(label: Text('Флаг $f'), selected: s.prepFlag == f, onSelected: (_) => setState(() => s.prepFlag = f));
        }).toList(),
      ),
      const SizedBox(height: 10),
      Row(
        children: [
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700, minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
              onPressed: () { s.sendRaceCommand('START_TIMER', {'seconds': 300, 'prep_flag': s.prepFlag}); logSig('Предупр. + ${s.prepFlag}', 'Старт 5 мин'); },
              child: const Text('СТАРТ 5 МИН', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.blue.shade700, minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
              onPressed: () { s.sendRaceCommand('START_TIMER', {'seconds': 180, 'prep_flag': s.prepFlag}); logSig('Предупр. + ${s.prepFlag}', 'Старт 3 мин'); },
              child: const Text('СТАРТ 3 МИН', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
        ],
      ),
      const SizedBox(height: 8),
      Row(
        children: [
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.amber.shade800),
              onPressed: () { s.sendRaceCommand('INDIVIDUAL_RECALL'); logSig('Флаг X', '1 звук · Индив. отзыв'); },
              child: const Text('Флаг X (Отзыв)'),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.red.shade700),
              onPressed: () { s.sendRaceCommand('GENERAL_RECALL'); logSig('1-й заменитель', '2 звука · Общий отзыв'); },
              child: const Text('ОБЩИЙ ОТЗЫВ'),
            ),
          ),
        ],
      ),
      const SizedBox(height: 8),
      ElevatedButton(
        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7)),
        onPressed: () async {
          final rows = List.generate(ocsBoats.length, (i) => {'row_order': i + 1, 'sail_number': ocsBoats[i]['sail_number'], 'penalty_code': ocsBoats[i]['auto_ocs_flag'], 'note': 'Старт. судно'});
          try {
            await http.post(s.buildHttpUri('/api/races/${s.activeRaceId}/protocols'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'protocol_type': 'START', 'rows': rows}));
            if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Протокол №2 (${rows.length} наруш.) передан Секретарю!')));
          } catch (_) {}
        },
        child: Text('Передать Протокол №2 Секретарю (OCS: ${ocsBoats.length})'),
      ),
    ];
  }
  List<Widget> _buildFinishJudgePanel() {
return [
const Text('Финишный протокол и Офлайн-диктофон', style: TextStyle(fontWeight: FontWeight.bold)),
const SizedBox(height: 8),
Row(
children: [
Expanded(
child: TextField(
controller: _sailCtrl,
decoration: const InputDecoration(labelText: 'Номер паруса', border: OutlineInputBorder(), isDense: true),
),
),
const SizedBox(width: 8),
ElevatedButton.icon(
style: ElevatedButton.styleFrom(backgroundColor: _isListening ? Colors.red : Colors.teal),
onPressed: _toggleVoiceDictation,
icon: Icon(_isListening ? Icons.mic_off : Icons.mic),
label: Text(_isListening ? 'Стоп' : 'Голос'),
),
],
),
if (_voiceTranscript.isNotEmpty)
Padding(
padding: const EdgeInsets.only(top: 6),
child: Text('Распознано: $_voiceTranscript', style: const TextStyle(color: Colors.cyanAccent)),
),
const SizedBox(height: 8),
Wrap(
spacing: 4,
runSpacing: 4,
children: [
  ...List.generate(11, (i) => 'RUS ${101 + i}').map((sl) => ActionChip(label: Text(sl, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.bold)), onPressed: () { _sailCtrl.text = sl; _recordFinishTap(); })),
  ...['1', '2', '3', '4', '5', '6', '7', '8', '9', '0'].map((d) => SizedBox(
    width: 44,
    height: 38,
    child: OutlinedButton(
      style: OutlinedButton.styleFrom(padding: EdgeInsets.zero),
      onPressed: () => setState(() => _sailCtrl.text += d),
      child: Text(d, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
    ),
  )),
  SizedBox(
    height: 38,
    child: OutlinedButton(
      onPressed: () => setState(() => _sailCtrl.clear()),
      child: const Text('Сброс'),
    ),
  ),
],
),
const SizedBox(height: 8),
ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700, minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
onPressed: _recordFinishTap,
child: const Text('ЗАФИКСИРОВАТЬ ФИНИШ (СЕЙЧАС)', style: TextStyle(fontWeight: FontWeight.bold)),
),
const SizedBox(height: 8),
..._finishLog.map((item) => Text(item, style: const TextStyle(fontSize: 12, color: Colors.white70))),
];
}
List<Widget> _buildUmpirePanel(TelemetryService s) {
return [
const Text('Пульт решений Ампайра (с привязкой к GPS)', style: TextStyle(fontWeight: FontWeight.bold)),
const SizedBox(height: 8),
TextField(
controller: _sailCtrl,
decoration: const InputDecoration(labelText: 'Номер паруса (напр. RUS 101)', border: OutlineInputBorder(), isDense: true),
),
const SizedBox(height: 8),
Wrap(
spacing: 6,
children: [
ChoiceChip(label: const Text('Красный (1 оборот)'), selected: _selectedFlag == 'RED_1', onSelected: (_) => setState(() => _selectedFlag = 'RED_1')),
ChoiceChip(label: const Text('Красный (2 оборота)'), selected: _selectedFlag == 'RED_2', onSelected: (_) => setState(() => _selectedFlag = 'RED_2')),
ChoiceChip(label: const Text('Желтый (Пр. 42)'), selected: _selectedFlag == 'YELLOW', onSelected: (_) => setState(() => _selectedFlag = 'YELLOW')),
ChoiceChip(label: const Text('Зелено-белый (ОК)'), selected: _selectedFlag == 'GREEN_WHITE', onSelected: (_) => setState(() => _selectedFlag = 'GREEN_WHITE')),
ChoiceChip(label: const Text('Синий флаг'), selected: _selectedFlag == 'BLUE', onSelected: (_) => setState(() => _selectedFlag = 'BLUE')),
],
),
const SizedBox(height: 8),
TextField(
controller: _noteCtrl,
decoration: const InputDecoration(labelText: 'Пункт ППГ / Комментарий', border: OutlineInputBorder(), isDense: true),
),
const SizedBox(height: 8),
ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.amber.shade800),
onPressed: () async {
final sail = _sailCtrl.text.trim().toUpperCase();
final turns = _selectedFlag == 'RED_1' ? 1 : (_selectedFlag == 'RED_2' ? 2 : 0);
s.sendRaceCommand('UMPIRE_DECISION', {
'sail_number': sail,
'flag': _selectedFlag,
'turns': turns,
'rule': _selectedRule,
'note': _noteCtrl.text.trim(),
'lat': s.lat,
'lon': s.lon,
});
if (_selectedFlag == 'YELLOW' && sail.isNotEmpty) {
  try {
    final res = await http.post(s.buildHttpUri('/api/v5/pk/rule42/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'race_name': 'Гонка ${s.raceNumber}', 'judge_name': s.helmName}));
    if (res.statusCode == 200 && mounted) {
      final d = jsonDecode(res.body);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(backgroundColor: Colors.amber.shade900, content: Text('$sail → ${d['action_taken']}')));
    }
  } catch (_) {
    s.offlineRule42Queue.add({'sail_number': sail, 'race_name': 'Гонка ${s.raceNumber}', 'judge_name': s.helmName});
  }
}
_sailCtrl.clear();
},
child: const Text('Отправить решение ампайра в эфир'),
),
];
}
List<Widget> _buildMeasurerPanel(TelemetryService s) {
return [
const Text('Чек-лист Мерителя (Контрольный и внезапный обмер)', style: TextStyle(fontWeight: FontWeight.bold)),
const SizedBox(height: 8),
TextField(
controller: _sailCtrl,
decoration: const InputDecoration(labelText: 'Номер паруса', border: OutlineInputBorder(), isDense: true),
),
const SizedBox(height: 8),
TextField(
controller: _noteCtrl,
decoration: const InputDecoration(labelText: 'Замечания (вес корпуса, плавучесть, паруса, ORC)', border: OutlineInputBorder(), isDense: true),
),
const SizedBox(height: 8),
Row(
children: [
Expanded(
child: ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700),
onPressed: () async { final sail = _sailCtrl.text.trim().toUpperCase(); await s.sendJudgeLog({'sail_number': sail, 'measured_ok': true, 'notes': _noteCtrl.text}); try { await http.post(s.buildHttpUri('/api/v5/measurer/save/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'stage_type': 'Контроль на воде/пирсе', 'measurer_name': s.helmName, 'status': 'PASSED', 'notes': _noteCtrl.text})); } catch (_) {} },
child: const Text('Обмер пройден (ОК)'),
),
),
const SizedBox(width: 8),
Expanded(
child: ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.red.shade700),
onPressed: () async {
  final sail = _sailCtrl.text.trim().toUpperCase();
  await s.sendJudgeLog({'sail_number': sail, 'measured_ok': false, 'notes': _noteCtrl.text});
  try {
    await http.post(s.buildHttpUri('/api/v5/pk/protests/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_name': 'Гонка ${s.raceNumber}', 'case_type': 'Протест ПК / МК', 'protestor_sail': 'МЕРИТЕЛЬ', 'protestee_sail': sail, 'hail_info': 'Не требовалось', 'rule_cited': 'Пр. 78 (Обмер)', 'incident_desc': _noteCtrl.text, 'decision': 'На рассмотрении ПК'}));
  } catch (_) {}
  if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Нарушение обмера передано в Протестовый комитет (Пр. 78)')));
},
child: const Text('Нарушение обмера'),
),
),
],
),
];
}
List<Widget> _buildShoreJudgePanel(TelemetryService s) {
return [
const Text('Журнал Берегового судьи (Выход на воду / На берегу)', style: TextStyle(fontWeight: FontWeight.bold)),
const SizedBox(height: 8),
TextField(
controller: _sailCtrl,
decoration: const InputDecoration(labelText: 'Номер паруса', border: OutlineInputBorder(), isDense: true),
),
const SizedBox(height: 8),
Row(
children: [
Expanded(
child: ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.blue.shade700),
onPressed: () async { await s.sendJudgeLog({'sail_number': _sailCtrl.text, 'shore_state': 'ON_WATER'}); try { await http.post(s.buildHttpUri('/api/v5/shore/state/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': _sailCtrl.text.trim().toUpperCase(), 'shore_state': 'ON_WATER'})); } catch (_) {} },
child: const Text('Вышел на воду'),
),
),
const SizedBox(width: 8),
Expanded(
child: ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700),
onPressed: () async { final sail = _sailCtrl.text.trim().toUpperCase(); await s.sendJudgeLog({'sail_number': sail, 'shore_state': 'ASHORE'}); try { await http.post(s.buildHttpUri('/api/v5/shore/state/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'shore_state': 'ASHORE'})); } catch (_) {} },
child: const Text('Вернулся на берег'),
),
),
],
),
const SizedBox(height: 8),
Wrap(spacing: 6, children: ['ALL', 'ON_WATER', 'ASHORE'].map((f) => ChoiceChip(label: Text(f == 'ALL' ? 'Весь флот' : (f == 'ON_WATER' ? 'На воде (контроль)' : 'На берегу')), selected: _shoreFilter == f, onSelected: (_) => setState(() => _shoreFilter = f))).toList()),
];
}

  List<Widget> _buildCoachWaterPanel(TelemetryService s) {
    final boats = s.allBoats.values.toList();
    return [
      const Text('Пульт Тренера на воде (Sail Tactician Live)', style: TextStyle(fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
      const SizedBox(height: 6),
      Text('Ветер ГК: ${s.targetWindDirDeg.round()}° · Активных яхт: ${boats.length}', style: const TextStyle(fontSize: 12, color: Colors.white70)),
      const SizedBox(height: 8),
      ...boats.map((b) {
        final t = b['telemetry'] ?? {};
        final kmh = (((t['sog'] ?? 0) as num) * 1.852).toStringAsFixed(1);
        final cid = (b['boat_id'] ?? b['client_id'] ?? '').toString();
        return Card(
          color: const Color(0xFF111827),
          child: ListTile(
            dense: true,
            title: Text('${b['sail_number']} (${b['boat_class']}) · $kmh км/ч', style: const TextStyle(fontWeight: FontWeight.bold)),
            subtitle: Text('Курс: ${t['cog'] ?? 0}° · Крен: ${t['heel'] ?? 0}° · Поворотов: ${t['tacks'] ?? 0}'),
            trailing: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7), padding: const EdgeInsets.symmetric(horizontal: 8)),
              onPressed: () async {
                try {
                  final res = await http.get(s.buildHttpUri('/api/v5/pro_analytics/$cid')).timeout(const Duration(seconds: 5));
                  if (res.statusCode == 200 && mounted) {
                    final d = jsonDecode(res.body);
                    final cards = (d['coach_cards'] as List? ?? []);
                    final msg = cards.isNotEmpty ? '${cards[0]['title']}: ${cards[0]['detail']}' : 'Недостаточно точек трека';
                    ScaffoldMessenger.of(context).showSnackBar(SnackBar(duration: const Duration(seconds: 6), content: Text('${b['sail_number']} → $msg')));
                  }
                } catch (_) {}
              },
              child: const Text('Разбор', style: TextStyle(fontSize: 11)),
            ),
          ),
        );
      }),
    ];
  }

}
