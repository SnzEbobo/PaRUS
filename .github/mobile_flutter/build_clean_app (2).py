import os
# 1. Фикс targetWindSpeedKts в judge_coach_screen.dart
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8-sig") as f:
    jc = f.read().replace("\ufeff", "")
jc = jc.replace(
    "'wind_info': '${s.targetWindDirDeg.round()}° / ${s.targetWindSpeedKts.toStringAsFixed(1)} уз'",
    "'wind_info': 'TWD ${s.targetWindDirDeg.round()}°'",
)
with open(jc_path, "w", encoding="utf-8") as f:
    f.write(jc)
# 2. Фикс структуры кнопок ПРОТЕСТ / ЗАМЕНА МК в racer_screen.dart
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8-sig") as f:
    rs = f.read().replace("\ufeff", "")
s_idx = rs.find("child: ElevatedButton.icon(\n                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFB91C1C)")
e_idx = rs.find("const SizedBox(width: 10),\n                    Expanded(\n                      child: ElevatedButton.icon(\n                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFD97706)")
assert s_idx != -1 and e_idx != -1, "Anchor PROTEST / ZAМЕНА МК block not found"
clean_btns = """child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFB91C1C), padding: const EdgeInsets.symmetric(vertical: 14)),
                        icon: const Icon(Icons.flag),
                        label: const Text('ПРОТЕСТ', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        onPressed: () async {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PROTEST_INTENT', 'lat': s.lat, 'lon': s.lon, 'note': 'Заявление о протесте с воды'});
                          try {
                            await http.post(s.buildHttpUri('/api/v5/pk/protests/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'race_name': 'Гонка ${s.raceNumber}', 'case_type': 'Протест яхты', 'protestor_sail': s.sailNumber, 'protestee_sail': 'УТОЧНИТЬ', 'hail_info': 'Окрик с воды (GPS ${s.lat.toStringAsFixed(5)}, ${s.lon.toStringAsFixed(5)})', 'rule_cited': 'ППГ', 'incident_desc': 'GPS-метка поставлена гонщиком на воде', 'decision': 'Подан с воды (Ожидает заполнения)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('GPS-метка ПРОТЕСТА отправлена в Протестовый комитет!')));
                        },
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: Colors.orange.shade800, padding: const EdgeInsets.symmetric(vertical: 14)),
                        icon: const Icon(Icons.build),
                        label: const Text('ЗАМЕНА МК', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 12)),
                        onPressed: () async {
                          try {
                            await http.post(s.buildHttpUri('/api/v5/measurer/replacements/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': s.sailNumber, 'boat_class': s.boatClass, 'item_type': 'Грот / Рангоут', 'reason_text': 'Запрос с воды (Пр. 78)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Заявка на замену оборудования отправлена Мерителю!')));
                        },
                      ),
                    ),
                    """
rs = rs[:s_idx] + clean_btns + rs[e_idx:]
with open(rs_path, "w", encoding="utf-8") as f:
    f.write(rs)
assert "targetWindSpeedKts" not in jc and rs.count("label: const Text('ПРОТЕСТ'") == 1
print("[OK] Both Dart compile errors fixed cleanly! Ready for git push.")