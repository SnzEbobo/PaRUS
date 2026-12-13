import os
# 1. Обновляем judge_coach_screen.dart (привязка жёлтого флага Пр. 42 и Мерителя к /api/v5/pk/*)
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8") as f:
    jc = f.read()
old_ump = """onPressed: () {
final turns = _selectedFlag == 'RED_1' ? 1 : (_selectedFlag == 'RED_2' ? 2 : 0);
s.sendRaceCommand('UMPIRE_DECISION', {
'sail_number': _sailCtrl.text.trim().toUpperCase(),
'flag': _selectedFlag,
'turns': turns,
'rule': _selectedRule,
'note': _noteCtrl.text.trim(),
'lat': s.lat,
'lon': s.lon,
});
_sailCtrl.clear();
},"""
new_ump = """onPressed: () async {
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
    final res = await http.post(s.buildHttpUri('/api/v5/pk/rule42/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'race_name': 'Гонка ${s.raceNumber}', 'judge_name': s.helmName}));
    if (res.statusCode == 200 && mounted) {
      final d = jsonDecode(res.body);
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(backgroundColor: Colors.amber.shade900, content: Text('$sail → ${d['action_taken']}')));
    }
  } catch (_) {}
}
_sailCtrl.clear();
},"""
assert old_ump in jc, "Anchor _buildUmpirePanel onPressed not found"
jc = jc.replace(old_ump, new_ump, 1)
jc = jc.replace(
    "await http.post(s.buildHttpUri('/api/regattas/1/protests'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'protestor_sail': 'МЕРИТЕЛЬ', 'protestee_sail': sail, 'rule_cited': 'Пр. 78 (Обмер)', 'decision': 'На рассмотрении ПК: ${_noteCtrl.text}'}));",
    "await http.post(s.buildHttpUri('/api/v5/pk/protests/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_name': 'Гонка ${s.raceNumber}', 'case_type': 'Протест ПК / МК', 'protestor_sail': 'МЕРИТЕЛЬ', 'protestee_sail': sail, 'hail_info': 'Не требовалось', 'rule_cited': 'Пр. 78 (Обмер)', 'incident_desc': _noteCtrl.text, 'decision': 'На рассмотрении ПК'}));",
    1
)
with open(jc_path, "w", encoding="utf-8") as f:
    f.write(jc)
# 2. Обновляем racer_screen.dart (регистрация GPS-метки протеста в /api/v5/pk/protests/1)
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8") as f:
    rs = f.read()
if "package:http/http.dart" not in rs:
    rs = "import 'dart:convert';\nimport 'package:http/http.dart' as http;\n" + rs
old_pr = """                        onPressed: () {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PROTEST_INTENT', 'lat': s.lat, 'lon': s.lon, 'note': 'Заявление о протесте с воды'});
                          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Метка ПРОТЕСТА отправлена в ГК')));
                        },"""
new_pr = """                        onPressed: () async {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PROTEST_INTENT', 'lat': s.lat, 'lon': s.lon, 'note': 'Заявление о протесте с воды'});
                          try {
                            await http.post(s.buildHttpUri('/api/v5/pk/protests/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_name': 'Гонка ${s.raceNumber}', 'case_type': 'Протест яхты', 'protestor_sail': s.sailNumber, 'protestee_sail': 'УТОЧНИТЬ', 'hail_info': 'Окрик с воды (GPS ${s.lat.toStringAsFixed(5)}, ${s.lon.toStringAsFixed(5)})', 'rule_cited': 'ППГ', 'incident_desc': 'GPS-метка поставлена гонщиком на воде', 'decision': 'Подан с воды (Ожидает заполнения)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('GPS-метка ПРОТЕСТА отправлена в Протестовый комитет!')));
                        },"""
assert old_pr in rs, "Anchor racer PROTEST button not found"
rs = rs.replace(old_pr, new_pr, 1)
with open(rs_path, "w", encoding="utf-8") as f:
    f.write(rs)
assert "/api/v5/pk/rule42/1" in jc and "/api/v5/pk/protests/1" in rs
print("[OK] Step 7: Mobile Umpire Rule 42 & Racer GPS Protest synced with PK!")