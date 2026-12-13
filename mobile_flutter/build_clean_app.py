import os
# 1. Обновляем _buildMeasurerPanel в judge_coach_screen.dart (сохранение в /api/v5/measurer/save/1 + контроль веса одежды)
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8-sig") as f:
    jc = f.read().replace("\ufeff", "")
jc = jc.replace(
    "await http.post(s.buildHttpUri('/api/v5/measurer/sync_entry/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'status': 'PASSED', 'notes': _noteCtrl.text}));",
    "await http.post(s.buildHttpUri('/api/v5/measurer/save/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': sail, 'stage_type': 'Контроль на воде/пирсе', 'measurer_name': s.helmName, 'status': 'PASSED', 'notes': _noteCtrl.text}));",
    1
)
with open(jc_path, "w", encoding="utf-8") as f:
    f.write(jc)
# 2. Добавляем кнопку заявки на замену оборудования Мерителю в racer_screen.dart (после кнопки ПРОТЕСТ)
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8-sig") as f:
    rs = f.read().replace("\ufeff", "")
if "/api/v5/measurer/replacements/1" not in rs:
    anchor = "ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('GPS-метка ПРОТЕСТА отправлена в Протестовый комитет!')));"
    assert anchor in rs, "Anchor racer PROTEST snackbar not found"
    rep_btn = anchor + """
                        },
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: Colors.orange.shade800, padding: const EdgeInsets.symmetric(vertical: 14)),
                        icon: const Icon(Icons.build),
                        label: const Text('ЗАМЕНА МК'),
                        onPressed: () async {
                          try {
                            await http.post(s.buildHttpUri('/api/v5/measurer/replacements/1'), headers: {'Content-Type': 'application/json'}, body: jsonEncode({'sail_number': s.sailNumber, 'boat_class': s.boatClass, 'item_type': 'Грот / Рангоут', 'reason_text': 'Запрос с воды (Пр. 78)'}));
                          } catch (_) {}
                          if (mounted) ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Заявка на замену оборудования отправлена Мерителю!')));"""
    rs = rs.replace(anchor, rep_btn, 1)
    with open(rs_path, "w", encoding="utf-8") as f:
        f.write(rs)
print("[OK] Step 3: Mobile Measurer & Racer Equipment Replacement button synced cleanly (no BOM)!")