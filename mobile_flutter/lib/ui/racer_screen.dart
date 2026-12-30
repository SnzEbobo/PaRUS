import '../widgets/parus_role_console.dart';
// PARUS_MAG_BOARD_BRIDGE: toggleMagneticBoard('coach' | 'umpire' | 'start' | 'finish' | 'pk' | 'course' | 'measurer' | 'racer' | 'locker')
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:latlong2/latlong.dart';
import '../services/telemetry_service.dart';

class RacerScreen extends StatefulWidget {
  final TelemetryService service;
  const RacerScreen({super.key, required this.service});

  @override
  State<RacerScreen> createState() => _RacerScreenState();
}

class _RacerScreenState extends State<RacerScreen> {
  bool isRaceCompliant = false;
  bool showMiniMap = true;
  double miniMapHeight = 0.3;
  void toggleRaceCompliant() { setState(() { isRaceCompliant = !isRaceCompliant; }); }
  bool _showMiniMap = false;
  double _tileScale = 1.0;
  Timer? _uiTimer;
  int _lastBeepSec = -999;

  final Map<String, bool> _visibleTiles = {
    'timer': true,
    'line': true, 'bias': true,
    'speed': true,
    'compass': true,
    'vmg': true,
    'polar': true,
    'heel': true,
    'rudder': true,
    'wind_esp': true,
    'tacks': true,
    'mark1': true,
    'engine': false,
  };

  @override
  void initState() {
    super.initState();
    _uiTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
      final target = widget.service.startTimestamp;
      if (target > 0) {
        final rem = ((target + widget.service.timerSyncOffsetSec) - DateTime.now().millisecondsSinceEpoch / 1000.0).round();
        if (rem != _lastBeepSec && (rem == 10 || (rem >= 1 && rem <= 5) || rem == 0)) {
          _lastBeepSec = rem;
          SystemSound.play(SystemSoundType.alert);
          HapticFeedback.heavyImpact();
        }
      }
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _uiTimer?.cancel();
    super.dispose();
  }

  String _formatStartTimer() {
    final now = DateTime.now().millisecondsSinceEpoch / 1000.0;
    final target = widget.service.startTimestamp;
    if (target <= 0) return '05:00';
    final diff = ((target + widget.service.timerSyncOffsetSec) - now).round();
    final abs = diff.abs();
    final mm = (abs ~/ 60).toString().padLeft(2, '0');
    final ss = (abs % 60).toString().padLeft(2, '0');
    return '${diff > 0 ? '-' : '+'}$mm:$ss';
  }

  Future<void> _confirmEmergencyExit() async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: const Color(0xFF111827),
        title: const Text('Экстренный выход из гонки'),
        content: const Text(
          'Регата еще идет! При принудительном выходе в протокол будет автоматически записан сход с гонки (DNF). Продолжить?',
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Отмена')),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: Colors.red),
            onPressed: () => Navigator.pop(ctx, true),
            child: const Text('Подтвердить DNF и выйти'),
          ),
        ],
      ),
    );
    if (ok == true) {
      await widget.service.emergencyExitWithDnf();
      if (mounted) Navigator.pop(context);
    }
  }

  Future<void> _openDebriefSheet() async {
    final data = await widget.service.fetchPostRaceDebrief();
    if (!mounted) return;
    showModalBottomSheet(
      context: context,
      backgroundColor: const Color(0xFF0F172A),
      builder: (ctx) {
        if (data == null || data['ok'] != true) {
          return const Padding(padding: EdgeInsets.all(20), child: Text('Недостаточно точек трека для дебрифинга. Пройдите дистанцию с включённой записью.'));
        }
        final sm = data['summary'] ?? {};
        final tc = data['tacks_compare'] ?? {};
        final cards = (data['coach_cards'] as List? ?? []);
        return ListView(
          padding: const EdgeInsets.all(16),
          children: [
            const Text('ДЕБРИФИНГ ЗАЕЗДА (COACH CARD)', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
            const SizedBox(height: 8),
            Text('Дистанция: ${sm['distance_m']} м · Оверштаги: ${sm['tacks']} · Фордевинды: ${sm['gybes']} · Потери: -${sm['lost_loa']} LOA'),
            Text('Левый галс: ${tc['port_pct']}% (${tc['port_vmg']} уз VMG) · Правый галс: ${tc['stbd_pct']}% (${tc['stbd_vmg']} уз VMG)'),
            const SizedBox(height: 10),
            ...cards.map((c) => Card(
              color: const Color(0xFF1E293B),
              child: ListTile(
                title: Text(c['title'] ?? '', style: const TextStyle(color: Colors.amberAccent, fontWeight: FontWeight.bold, fontSize: 13)),
                subtitle: Text('${c['detail'] ?? ''}\n💡 ${c['drill'] ?? ''}', style: const TextStyle(fontSize: 12)),
              ),
            )),
          ],
        );
      },
    );
  }


  void _openPortfolioSheet() {
    final s = widget.service;
    final yCtrl = TextEditingController(text: s.birthYear);
    final rCtrl = TextEditingController(text: s.rankTitle);
    final regCtrl = TextEditingController(text: s.regionRf);
    final insCtrl = TextEditingController(text: s.insuranceInfo);
    final rusCtrl = TextEditingController(text: s.rusadaOk);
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
              Text('Портфолио роли (привязано к телефону ${s.deviceUuid})', style: const TextStyle(fontSize: 13, fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
              const SizedBox(height: 10),
              TextField(controller: yCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'Год рождения (IODA ≤ 15 лет)', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: rCtrl, decoration: const InputDecoration(labelText: 'Разряд (б/р, 1 юн., КМС...)', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: regCtrl, decoration: const InputDecoration(labelText: 'Субъект РФ / город', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: insCtrl, decoration: const InputDecoration(labelText: 'Страховка (полис и срок)', isDense: true)),
              const SizedBox(height: 8),
              TextField(controller: rusCtrl, decoration: const InputDecoration(labelText: 'Лицензия ВФПС / РУСАДА', isDense: true)),
              const SizedBox(height: 12),
              ElevatedButton(
                onPressed: () async {
                  await s.saveBoundPortfolio(bYear: yCtrl.text, rank: rCtrl.text, region: regCtrl.text, insurance: insCtrl.text, rusada: rusCtrl.text);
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

  void _openDashboardConfig() {
    final labels = {
      'timer': 'Таймер старта',
      'line': 'Дистанция до линии',
      'speed': 'Скорость (км/ч)',
      'compass': 'Компас / COG',
      'vmg': 'VMG (км/ч)',
      'polar': 'Полярный советник',
      'heel': 'Крен (ROTATION_VECTOR)',
      'rudder': 'Руль (ESP32)',
      'wind_esp': 'Ветер / Шкоты ESP32',
      'tacks': 'Оверштаг / Фордевинд',
      'mark1': 'До Знака 1',
      'engine': 'Обороты двигателя',
    };
    showModalBottomSheet(
      context: context,
      backgroundColor: const Color(0xFF0F172A),
      builder: (ctx) => StatefulBuilder(
        builder: (c, setModalState) => Padding(
          padding: const EdgeInsets.all(14),
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text('Настройка приборов и ветра', style: TextStyle(fontSize: 16, fontWeight: FontWeight.bold)),
                const SizedBox(height: 8),
                Row(
                  children: [
                    const Text('Размер шрифта: '),
                    Expanded(
                      child: Slider(
                        min: 0.75,
                        max: 1.45,
                        value: _tileScale,
                        onChanged: (v) {
                          setState(() => _tileScale = v);
                          setModalState(() {});
                        },
                      ),
                    ),
                  ],
                ),
                const Text('Калибровка ветра (TWD):', style: TextStyle(fontSize: 12, color: Colors.white70)),
                const SizedBox(height: 6),
                Wrap(
                  spacing: 6,
                  children: [
                    ElevatedButton(
                      onPressed: () {
                        widget.service.recordTackSample(true);
                        setModalState(() {});
                      },
                      child: const Text('Левый галс'),
                    ),
                    ElevatedButton(
                      onPressed: () {
                        widget.service.recordTackSample(false);
                        setModalState(() {});
                      },
                      child: const Text('Правый галс'),
                    ),
                    OutlinedButton(
                      onPressed: () {
                        widget.service.adjustWindDir(-5);
                        setModalState(() {});
                      },
                      child: const Text('-5°'),
                    ),
                    OutlinedButton(
                      onPressed: () {
                        widget.service.adjustWindDir(5);
                        setModalState(() {});
                      },
                      child: const Text('+5°'),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  children: labels.entries.map((e) {
                    return FilterChip(
                      label: Text(e.value, style: const TextStyle(fontSize: 11)),
                      selected: _visibleTiles[e.key] ?? false,
                      onSelected: (v) {
                        setState(() => _visibleTiles[e.key] = v);
                        setModalState(() {});
                      },
                    );
                  }).toList(),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }

    Widget _buildMiniMap() {
    return Container(
      height: MediaQuery.of(context).size.height * miniMapHeight,
      decoration: BoxDecoration(color: Color(0xFF090d16), border: Border(top: BorderSide(color: Color(0xFF1e293b)))),
      child: Center(child: Text('MINIMAP · Пр.42: ' + (isRaceCompliant ? 'BLACK BOX' : 'FULL'), style: TextStyle(color: Colors.cyanAccent, fontSize: 12))),
    );
  }
@override
Widget build(BuildContext context) {
    final s = widget.service;

    // РЕЖИМ «ГОНКА» (Блокировка выхода + соблюдение ППГ п. 42)
    if (s.regattaLocked) {
      return PopScope(
        canPop: false,
        onPopInvokedWithResult: (didPop, _) {
          if (!didPop) _confirmEmergencyExit();
        },
        child: Scaffold(
          backgroundColor: s.sunMode ? Colors.white : const Color(0xFF070B14),
          appBar: AppBar(
            backgroundColor: const Color(0xFF991B1B),
            automaticallyImplyLeading: false,
            title: Text('ИДЁТ РЕГАТА · ${s.sailNumber}'),
            actions: [
              TextButton(
                onPressed: _confirmEmergencyExit,
                child: const Text('Сход (DNF)', style: TextStyle(color: Colors.white70)),
              ),
            ],
          ),
          body: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                if (s.activeAlertBanner.isNotEmpty)
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    margin: const EdgeInsets.only(bottom: 16),
                    decoration: BoxDecoration(color: Colors.red.shade800, borderRadius: BorderRadius.circular(10)),
                    child: Text(
                      s.activeAlertBanner,
                      textAlign: TextAlign.center,
                      style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
                    ),
                  ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    const Text('СТАРТОВЫЙ ТАЙМЕР (ППГ ПР. 42)', style: TextStyle(color: Colors.white60, fontSize: 13)),
                    const SizedBox(width: 10),
                    OutlinedButton(
                      style: OutlinedButton.styleFrom(padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 2), side: const BorderSide(color: Color(0xFF38BDF8))),
                      onPressed: s.syncStartTimerToNearestMinute,
                      child: const Text('SYNC', style: TextStyle(color: Color(0xFF38BDF8), fontWeight: FontWeight.bold, fontSize: 12)),
                    ),
                  ],
                ),
                const SizedBox(height: 4),
                Text(
                  _formatStartTimer(),
                  style: const TextStyle(fontSize: 64, fontWeight: FontWeight.w900, fontFamily: 'monospace', color: Color(0xFF38BDF8)),
                ),
                const SizedBox(height: 8),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 6),
                  decoration: BoxDecoration(color: Colors.amber.withOpacity(0.18), borderRadius: BorderRadius.circular(8), border: Border.all(color: Colors.amber)),
                  child: Text('Подготовительный флаг: ${s.prepFlag} · Гонка #${s.raceNumber}', style: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold, color: Colors.amber)),
                ),
                const SizedBox(height: 18),
                Row(
                  children: [
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(color: s.sunMode ? const Color(0xFFF1F5F9) : const Color(0xFF111827), borderRadius: BorderRadius.circular(10), border: Border.all(color: s.distToStartLineM > 0 ? Colors.red : const Color(0xFF0284C7))),
                        child: Column(children: [
                          Text(s.distToStartLineM > 0 ? 'OCS (ЗА ЛИНИЕЙ)' : 'ДО ЛИНИИ СТАРТА', style: const TextStyle(fontSize: 11, color: Colors.white60)),
                          const SizedBox(height: 4),
                          Text('${s.distToStartLineM.abs().toStringAsFixed(1)} м', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: s.distToStartLineM > 0 ? Colors.redAccent : Colors.white)),
                        ]),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(color: s.sunMode ? const Color(0xFFF1F5F9) : const Color(0xFF111827), borderRadius: BorderRadius.circular(10), border: Border.all(color: const Color(0xFF16A34A))),
                        child: Column(children: [
                          const Text('СКОРОСТЬ (SOG)', style: TextStyle(fontSize: 11, color: Colors.white60)),
                          const SizedBox(height: 4),
                          Text('${s.sogKmh.toStringAsFixed(1)} км/ч', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: Color(0xFF4ADE80))),
                        ]),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 28),
                Row(
                  children: [
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFB91C1C), minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
                        icon: const Icon(Icons.flag),
                        label: const Text('ПРОТЕСТ', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        onPressed: () async {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PROTEST_INTENT', 'lat': s.lat, 'lon': s.lon, 'note': 'Заявление о протесте с воды'});
                          try {
                            await http.post(s.buildHttpUri('/api/v5/pk/protests/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_name': 'Гонка ${s.raceNumber}', 'case_type': 'Протест яхты', 'protestor_sail': s.sailNumber, 'protestee_sail': 'УТОЧНИТЬ', 'hail_info': 'Окрик с воды (GPS ${s.lat.toStringAsFixed(5)}, ${s.lon.toStringAsFixed(5)})', 'rule_cited': 'ППГ', 'incident_desc': 'GPS-метка поставлена гонщиком на воде', 'decision': 'Подан с воды (Ожидает заполнения)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('GPS-метка ПРОТЕСТА отправлена в Протестовый комитет!')));
                        },
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: Colors.orange.shade800, minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
                        icon: const Icon(Icons.build),
                        label: const Text('ЗАМЕНА МК', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        onPressed: () async {
                          try {
                            await http.post(s.buildHttpUri('/api/v5/measurer/replacements/${s.activeRegattaId}'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': s.sailNumber, 'boat_class': s.boatClass, 'item_type': 'Грот / Рангоут', 'reason_text': 'Запрос с воды (Пр. 78)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Заявка на замену оборудования отправлена Мерителю!')));
                        },
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFD97706), minimumSize: const Size.fromHeight(58), padding: const EdgeInsets.symmetric(vertical: 16)),
                        onPressed: () {
                          HapticFeedback.heavyImpact();
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PENALTY_TAKEN', 'lat': s.lat, 'lon': s.lon, 'note': 'Выполнен штрафной оборот (Пр. 44)'});
                          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Выполнение штрафа зафиксировано')));
                        },
                        icon: const Icon(Icons.rotate_right),
                        label: const Text('ШТРАФ 360° / 720°', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 11)),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: s.sunMode ? const Color(0xFFF1F5F9) : const Color(0xFF111827),
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: Colors.green.shade700),
                  ),
                  child: Column(
                    children: [
                      Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          Icon(s.isConnected ? Icons.cloud_done : Icons.sd_storage, color: Colors.greenAccent),
                          const SizedBox(width: 8),
                          Text(s.isConnected ? 'Телеметрия передается в ГК' : 'Запись в черный ящик (.jsonl)'),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Записано точек: ${s.recordedPoints} · АКБ: ${s.batteryLevel}%',
                        style: const TextStyle(color: Colors.white60, fontSize: 12),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
      );
    }

    // РЕЖИМ «ТРЕНИРОВКА» (Конструктор приборной панели SailGP HUD)
    final tiles = <Widget>[];
    void addTile(String key, String label, String val, [Color accent = const Color(0xFF38BDF8)]) {
      if (_visibleTiles[key] != true) return;
      tiles.add(
        Container(
          decoration: BoxDecoration(color: s.sunMode ? const Color(0xFFF1F5F9) : const Color(0xFF111827),
border: Border(left: BorderSide(color: accent, width: 5)),
borderRadius: BorderRadius.circular(10),
),
padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
child: Column(
mainAxisAlignment: MainAxisAlignment.center,
children: [
Text(label, style: TextStyle(fontSize: 10.5 * _tileScale, color: s.sunMode ? Colors.black54 : Colors.white60, fontWeight: FontWeight.w700)),
const SizedBox(height: 2),
Text(
val,
textAlign: TextAlign.center,
style: TextStyle(fontSize: (s.sunMode ? 36 : 22) * _tileScale, fontWeight: FontWeight.w900, color: s.sunMode ? Colors.black : Colors.white),
),
],
),
),
);
}
final polarCol = s.polarAdvice.contains('ОПТ') ? const Color(0xFF22C55E) : const Color(0xFFF59E0B);
addTile('timer', 'ТАЙМЕР', _formatStartTimer(), const Color(0xFFEF4444));
addTile('line', 'ДО СТАРТА / BURN', '${s.distToStartLineM.toStringAsFixed(1)} м · ${s.burnTimeSec >= 0 ? '+${s.burnTimeSec.round()}с' : '${s.burnTimeSec.round()}с'}');
addTile('bias', 'ВЫГОДНЫЙ КОНЕЦ', s.lineBiasLabel, const Color(0xFFF59E0B));
addTile('speed', 'СКОРОСТЬ', '${s.sogKmh.toStringAsFixed(1)} км/ч', const Color(0xFF22C55E));
addTile('compass', 'КОМПАС / COG', '${s.compassDeg.round()}° / ${s.cogDeg.round()}°');
addTile('vmg', 'VMG / ВЕТЕР', '${s.vmgKmh.toStringAsFixed(1)} км/ч (${s.targetWindDirDeg.round()}°)');
addTile('polar', 'ПОЛЯРА (${s.boatClass})', s.polarAdvice, polarCol);
addTile('heel', 'КРЕН (${s.mountMode == 'VERTICAL' ? 'Мачта' : 'Палуба'})', '${s.heelDeg.toStringAsFixed(1)}°');
addTile('rudder', 'РУЛЬ (ESP32)', '${s.rudderDeg.toStringAsFixed(1)}°');
addTile('wind_esp', 'ВЫМП. ВЕТЕР / ШКОТ', '${s.appWindDeg.round()}° · ${s.sheetLoadKg.toStringAsFixed(0)} кг');
addTile('tacks', 'ОВЕРШТАГ / ФОРД', '${s.tackCount} / ${s.gybeCount}');
addTile('mark1', 'ДО ЗНАКА 1', '${s.distToMark1M.round()} м (${s.zone3LoaM.toStringAsFixed(1)} m VPP ${s.targetPolarKnots.toStringAsFixed(1)})');
addTile('engine', 'ДВИГАТЕЛЬ (RPM)', '${s.engineRpm} об/м');
// Маркеры для интерактивной мини-карты флота
final mapMarkers = [
Marker(
point: LatLng(s.lat, s.lon),
width: 36,
height: 36,
child: const Icon(Icons.navigation, color: Colors.cyanAccent, size: 30),
),
];
s.allBoats.forEach((id, b) {
final t = b['telemetry'] ?? {};
if (t['lat'] != null && t['lon'] != null && b['sail_number'] != s.sailNumber) {
final kmh = (((t['sog'] ?? 0) as num) * 1.852).toStringAsFixed(1);
mapMarkers.add(
Marker(
point: LatLng((t['lat'] as num).toDouble(), (t['lon'] as num).toDouble()),
width: 78,
height: 36,
child: GestureDetector(
onTap: () {
ScaffoldMessenger.of(context).showSnackBar(
SnackBar(
content: Text(
'${b['sail_number']} (${b['boat_class']}): $kmh км/ч · Курс ${t['cog'] ?? 0}° · Крен ${t['heel'] ?? 0}°',
),
),
);
},
child: Container(
padding: const EdgeInsets.symmetric(horizontal: 4, vertical: 2),
decoration: BoxDecoration(color: Colors.blue.shade800, borderRadius: BorderRadius.circular(4)),
child: Text('${b['sail_number']}\n$kmh км/ч', style: const TextStyle(fontSize: 9, fontWeight: FontWeight.bold)),
),
),
),
);
}
});
return Scaffold(
backgroundColor: s.sunMode ? Colors.white : const Color(0xFF090D16),
appBar: AppBar(
backgroundColor: const Color(0xFF111827),
title: Text('${s.sailNumber} · ${s.sogKmh.toStringAsFixed(1)} км/ч'),
actions: [
IconButton(
tooltip: 'Солнце / Ночь', icon: Icon(s.sunMode ? Icons.dark_mode : Icons.wb_sunny), onPressed: s.toggleSunMode),
IconButton(
tooltip: 'Мини-карта флота',
icon: Icon(_showMiniMap ? Icons.grid_view : Icons.map),
onPressed: () => setState(() => _showMiniMap = !_showMiniMap),
),
IconButton(
tooltip: 'Выбор приборов и ветра',
icon: const Icon(Icons.tune),
onPressed: _openDashboardConfig,
),
IconButton(
tooltip: 'Портфолио (привязано к телефону)', icon: const Icon(Icons.badge_outlined), onPressed: _openPortfolioSheet),
IconButton(
tooltip: 'Дебрифинг (Coach Card)', icon: const Icon(Icons.analytics), onPressed: _openDebriefSheet),
IconButton(
tooltip: 'Калибровать ноль крена',
icon: const Icon(Icons.balance),
onPressed: s.calibrateZeroHeel,
),
],
),
body: Column(children: [if (s.sessionMode == 'TRAINING')
  FutureBuilder<http.Response>(
    future: http.get(s.buildHttpUri('/api/v5/trener_docs/mobile_summary')),
    builder: (ctx, snap) {
      if (!snap.hasData || snap.data!.statusCode != 200) return const SizedBox.shrink();
      final m = jsonDecode(snap.data!.body);
      return Container(
        width: double.infinity,
        margin: const EdgeInsets.fromLTRB(8, 8, 8, 0),
        padding: const EdgeInsets.all(8),
        decoration: BoxDecoration(color: s.sunMode ? const Color(0xFFE2E8F0) : const Color(0xFF0F172A), borderRadius: BorderRadius.circular(10), border: Border.all(color: const Color(0xFF0284C7))),
        child: Text('Задание Ebobo · TWS ${m['tws']} уз · Рейк ${m['rake_cm']} см · Сезинги ${m['sail_ties_mm']} мм', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: s.sunMode ? Colors.black : const Color(0xFF38BDF8))),
      );
    },
  ),
Expanded(child: _showMiniMap
? FlutterMap(
options: MapOptions(initialCenter: LatLng(s.lat, s.lon), initialZoom: 15.5),
children: [
TileLayer(urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', userAgentPackageName: 'ru.parus.app'),
MarkerLayer(markers: mapMarkers),
],
)
: GridView.count(
padding: const EdgeInsets.all(8),
crossAxisCount: 2,
childAspectRatio: 1.5,
mainAxisSpacing: 8,
crossAxisSpacing: 8,
children: tiles,
)),]),
);
}
}
