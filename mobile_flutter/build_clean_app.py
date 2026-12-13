import os

target = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(target, "r", encoding="utf-8") as f:
    src = f.read()

# 1. Добавляем название роли Тренера в _roleTitle
old_map = "'shore_judge': 'Береговой судья (Безопасность)',"
new_map = "'shore_judge': 'Береговой судья (Безопасность)',\n      'coach': 'Тренер команды (Аналитика на воде)',"
assert old_map in src, "Anchor _roleTitle not found"
src = src.replace(old_map, new_map, 1)

# 2. Подключаем панель тренера в ListView
old_lv = "if (r == 'shore_judge') ..._buildShoreJudgePanel(s),"
new_lv = "if (r == 'shore_judge') ..._buildShoreJudgePanel(s),\n                if (r == 'coach') ..._buildCoachWaterPanel(s),"
assert old_lv in src, "Anchor ListView role switch not found"
src = src.replace(old_lv, new_lv, 1)

# 3. Связываем Мерителя на воде с Протестовым комитетом (Пр. 78)
old_meas = "onPressed: () => s.sendJudgeLog({'sail_number': _sailCtrl.text, 'measured_ok': false, 'notes': _noteCtrl.text}),"
new_meas = """onPressed: () async {
  final sail = _sailCtrl.text.trim().toUpperCase();
  await s.sendJudgeLog({'sail_number': sail, 'measured_ok': false, 'notes': _noteCtrl.text});
  try {
    await http.post(s.buildHttpUri('/api/regattas/1/protests'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'protestor_sail': 'МЕРИТЕЛЬ', 'protestee_sail': sail, 'rule_cited': 'Пр. 78 (Обмер)', 'decision': 'На рассмотрении ПК: ${_noteCtrl.text}'}));
  } catch (_) {}
  if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Нарушение обмера передано в Протестовый комитет (Пр. 78)')));
},"""
assert old_meas in src, "Anchor measurer fail button not found"
src = src.replace(old_meas, new_meas, 1)

# 4. Добавляем импорт http/convert и метод _buildCoachWaterPanel + объявления ГК
if "package:http/http.dart" not in src:
    src = "import 'dart:convert';\nimport 'package:http/http.dart' as http;\n" + src

coach_panel_code = """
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
                  final res = await http.get(s.buildHttpUri('/api/analytics/live/$cid')).timeout(const Duration(seconds: 5));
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
"""

last_brace = src.rfind("}")
assert last_brace != -1
src = src[:last_brace] + coach_panel_code + "\n}\n"

with open(target, "w", encoding="utf-8") as f:
    f.write(src)

assert "_buildCoachWaterPanel" in src and "/api/regattas/1/protests" in src
print("[OK] Step 6: Mobile Coach Water Panel & Measurer->PK link added!")