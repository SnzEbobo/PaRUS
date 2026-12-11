import os

# 1. Прокачиваем main.dart (кнопка проверки связи с сервером)
main_path = os.path.join("lib", "main.dart")
with open(main_path, "r", encoding="utf-8") as f:
    mcode = f.read()

old_port_row = """Expanded(child: TextField(controller: _portCtrl, decoration: const InputDecoration(labelText: 'Порт', border: OutlineInputBorder(), isDense: true))),
],
),"""

new_port_row = """Expanded(child: TextField(controller: _portCtrl, decoration: const InputDecoration(labelText: 'Порт', border: OutlineInputBorder(), isDense: true))),
const SizedBox(width: 8),
ElevatedButton(
  style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFF0284C7), padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 14)),
  onPressed: () async {
    await _persistProfile();
    await widget.service.pingServer();
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(widget.service.statusMessage)));
    }
  },
  child: const Text('Ping', style: TextStyle(fontWeight: FontWeight.bold)),
),
],
),"""

if old_port_row in mcode:
    mcode = mcode.replace(old_port_row, new_port_row)
    with open(main_path, "w", encoding="utf-8") as f:
        f.write(mcode)

# 2. Прокачиваем racer_screen.dart (боевые кнопки Протест / Штраф 360 в режиме Гонка + звуковой отсчет)
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8") as f:
    rs = f.read()

if "import 'package:flutter_ringtone_player/flutter_ringtone_player.dart';" not in rs:
    rs = "import 'package:flutter_ringtone_player/flutter_ringtone_player.dart';\n" + rs

if "int _lastBeepSec = -999;" not in rs:
    rs = rs.replace("Timer? _uiTimer;", "Timer? _uiTimer;\n  int _lastBeepSec = -999;")

old_timer_init = """    _uiTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
      if (mounted) setState(() {});
    });"""

new_timer_init = """    _uiTimer = Timer.periodic(const Duration(milliseconds: 500), (_) {
      final target = widget.service.startTimestamp;
      if (target > 0) {
        final rem = (target - DateTime.now().millisecondsSinceEpoch / 1000.0).round();
        if (rem != _lastBeepSec && (rem == 10 || (rem >= 1 && rem <= 5) || rem == 0)) {
          _lastBeepSec = rem;
          FlutterRingtonePlayer().playNotification();
        }
      }
      if (mounted) setState(() {});
    });"""

if old_timer_init in rs:
    rs = rs.replace(old_timer_init, new_timer_init)

old_bbox = """                Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: const Color(0xFF111827),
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
                ),"""

new_bbox = """                Row(
                  children: [
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFB91C1C), padding: const EdgeInsets.symmetric(vertical: 14)),
                        onPressed: () {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PROTEST_INTENT', 'lat': s.lat, 'lon': s.lon, 'note': 'Заявление о протесте с воды'});
                          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Метка ПРОТЕСТА отправлена в ГК')));
                        },
                        icon: const Icon(Icons.flag),
                        label: const Text('ПРОТЕСТ', style: TextStyle(fontWeight: FontWeight.bold)),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(backgroundColor: const Color(0xFFD97706), padding: const EdgeInsets.symmetric(vertical: 14)),
                        onPressed: () {
                          s.sendJudgeLog({'sail_number': s.sailNumber, 'event': 'PENALTY_TAKEN', 'lat': s.lat, 'lon': s.lon, 'note': 'Выполнен штрафной оборот (Пр. 44)'});
                          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Выполнение штрафа зафиксировано')));
                        },
                        icon: const Icon(Icons.rotate_right),
                        label: const Text('ШТРАФ 360°', style: TextStyle(fontWeight: FontWeight.bold)),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 16),
                Container(
                  padding: const EdgeInsets.all(14),
                  decoration: BoxDecoration(
                    color: const Color(0xFF111827),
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
                ),"""

if old_bbox in rs:
    rs = rs.replace(old_bbox, new_bbox)

with open(rs_path, "w", encoding="utf-8") as f:
    f.write(rs)

# 3. Прокачиваем judge_coach_screen.dart (цифровая клавиатура финиша + быстрый выбор яхт у ампайра)
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8") as f:
    jc = f.read()

old_fin_row = """const SizedBox(height: 8),
ElevatedButton(
style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700, padding: const EdgeInsets.symmetric(vertical: 14)),
onPressed: _recordFinishTap,
child: const Text('ЗАФИКСИРОВАТЬ ФИНИШ (СЕЙЧАС)', style: TextStyle(fontWeight: FontWeight.bold)),
),"""

new_fin_row = """const SizedBox(height: 8),
Wrap(
spacing: 4,
runSpacing: 4,
children: [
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
style: ElevatedButton.styleFrom(backgroundColor: Colors.green.shade700, padding: const EdgeInsets.symmetric(vertical: 14)),
onPressed: _recordFinishTap,
child: const Text('ЗАФИКСИРОВАТЬ ФИНИШ (СЕЙЧАС)', style: TextStyle(fontWeight: FontWeight.bold)),
),"""

if old_fin_row in jc:
    jc = jc.replace(old_fin_row, new_fin_row)

with open(jc_path, "w", encoding="utf-8") as f:
    f.write(jc)

print("STEP2_MOBILE_PRO_UPGRADE_OK")