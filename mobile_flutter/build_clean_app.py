import os
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8-sig") as f:
    src = f.read().replace("\ufeff", "")
# 1. Обновляем _buildStartJudgePanel (Журнал сигналов ГК + Флаг X + отправка Протокола №2)
s_idx = src.find("List<Widget> _buildStartJudgePanel(TelemetryService s) {")
e_idx = src.find("List<Widget> _buildFinishJudgePanel() {")
assert s_idx != -1 and e_idx != -1, "Anchor _buildStartJudgePanel not found"
new_start_dart = """List<Widget> _buildStartJudgePanel(TelemetryService s) {
    final ocsBoats = s.allBoats.values.where((b) => (b['auto_ocs_flag'] ?? '').toString().isNotEmpty).toList();
    Future<void> logSig(String flg, String snd) async {
      try {
        await http.post(s.buildHttpUri('/api/v5/gk/signals/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_num': s.raceNumber, 'flag_code': flg, 'sound_info': snd, 'wind_info': '${s.targetWindDirDeg.round()}° / ${s.targetWindSpeedKts.toStringAsFixed(1)} уз'}));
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
              style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700, padding: const EdgeInsets.symmetric(vertical: 14)),
              onPressed: () { s.sendRaceCommand('START_TIMER', {'seconds': 300, 'prep_flag': s.prepFlag}); logSig('Предупр. + ${s.prepFlag}', 'Старт 5 мин'); },
              child: const Text('СТАРТ 5 МИН', style: TextStyle(fontWeight: FontWeight.bold)),
            ),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: ElevatedButton(
              style: ElevatedButton.styleFrom(backgroundColor: Colors.blue.shade700, padding: const EdgeInsets.symmetric(vertical: 14)),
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
            await http.post(s.buildHttpUri('/api/races/1/protocols'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'protocol_type': 'START', 'rows': rows}));
            if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Протокол №2 (${rows.length} наруш.) передан Секретарю!')));
          } catch (_) {}
        },
        child: Text('Передать Протокол №2 Секретарю (OCS: ${ocsBoats.length})'),
      ),
    ];
  }
  """
src = src[:s_idx] + new_start_dart + src[e_idx:]
# 2. Связываем Мерителя и Берегового судью с новыми эндпоинтами
src = src.replace(
    "onPressed: () => s.sendJudgeLog({'sail_number': _sailCtrl.text, 'measured_ok': true, 'notes': _noteCtrl.text}),",
    "onPressed: () async { final sail = _sailCtrl.text.trim().toUpperCase(); await s.sendJudgeLog({'sail_number': sail, 'measured_ok': true, 'notes': _noteCtrl.text}); try { await http.post(s.buildHttpUri('/api/v5/measurer/sync_entry/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'status': 'PASSED', 'notes': _noteCtrl.text})); } catch (_) {} },",
    1
)
src = src.replace(
    "onPressed: () => s.sendJudgeLog({'sail_number': _sailCtrl.text, 'shore_state': 'ON_WATER'}),",
    "onPressed: () async { await s.sendJudgeLog({'sail_number': _sailCtrl.text, 'shore_state': 'ON_WATER'}); try { await http.post(s.buildHttpUri('/api/v5/shore/state/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'shore_state': 'ON_WATER'})); } catch (_) {} },",
    1
)
with open(jc_path, "w", encoding="utf-8") as f:
    f.write(src.replace("\ufeff", ""))
assert "/api/v5/gk/signals/1" in src and "/api/v5/measurer/sync_entry/1" in src
print("[OK] Step 4: Mobile Judge/Coach screen synced with GK Signal Log, Protocol #2, Measurer & Shore Board!")