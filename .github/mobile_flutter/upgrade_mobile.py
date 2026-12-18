import os

# 1. Ремонт lib/services/telemetry_service.dart
ts_path = os.path.join("lib", "services", "telemetry_service.dart")
with open(ts_path, "r", encoding="utf-8") as f:
    ts = f.read()

ts = ts.replace("trimmed.startsWith('$')", "trimmed.startsWith(r'$')")
ts = ts.replace("catch ()", "catch (_)")
ts_fixes = [
    ("trackFile =", "_trackFile ="),
    ("if (trackFile !=", "if (_trackFile !="),
    ("await trackFile!", "await _trackFile!"),
    ("sensorStream.receiveBroadcastStream", "_sensorStream.receiveBroadcastStream"),
    ("startFallbackSensors()", "_startFallbackSensors()"),
    ("tickTimer = Timer.periodic(const Duration(seconds: 1), () =>", "_tickTimer = Timer.periodic(const Duration(seconds: 1), (_) =>"),
    ("await battery.batteryLevel", "await _battery.batteryLevel"),
    ("ws!.sink.add", "_ws!.sink.add"),
    ("ws?.sink.close()", "_ws?.sink.close()"),
    ("onDone: onWsDisconnected, onError: () => onWsDisconnected()", "onDone: _onWsDisconnected, onError: (_) => _onWsDisconnected()"),
]
for a, b in ts_fixes:
    ts = ts.replace(a, b)

with open(ts_path, "w", encoding="utf-8") as f:
    f.write(ts)

# 2. Ремонт и улучшение lib/ui/judge_coach_screen.dart
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8") as f:
    jc = f.read()

jc = jc.replace("List buildStartJudgePanel(", "List<Widget> _buildStartJudgePanel(")
jc = jc.replace("List _buildFinishJudgePanel(", "List<Widget> _buildFinishJudgePanel(")
jc = jc.replace("List _buildUmpirePanel(", "List<Widget> _buildUmpirePanel(")
jc = jc.replace("List _buildMeasurerPanel(", "List<Widget> _buildMeasurerPanel(")
jc = jc.replace("List _buildShoreJudgePanel(", "List<Widget> _buildShoreJudgePanel(")
jc = jc.replace("selectedFlag ==", "_selectedFlag ==")
jc = jc.replace("onSelected: () =>", "onSelected: (_) =>")

with open(jc_path, "w", encoding="utf-8") as f:
    f.write(jc)

# 3. Ремонт и улучшение lib/ui/racer_screen.dart
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8") as f:
    rs = f.read()

rs = rs.replace("'openstreetmap.org{z}/{x}/{y}.png'", "'https://openstreetmap.org{z}/{x}/{y}.png'")

# Улучшаем боевой экран режима «Гонка» (добавляем дистанцию до линии и скорость км/ч)
old_timer_block = """                Text(
                  _formatStartTimer(),
                  style: const TextStyle(fontSize: 64, fontWeight: FontWeight.w900, fontFamily: 'monospace'),
                ),
                const SizedBox(height: 12),
                Text('Подготовительный флаг: ${s.prepFlag}', style: const TextStyle(fontSize: 18, color: Colors.amber)),"""

new_timer_block = """                Text(
                  _formatStartTimer(),
                  style: const TextStyle(fontSize: 68, fontWeight: FontWeight.w900, fontFamily: 'monospace', color: Color(0xFF38BDF8)),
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
                        decoration: BoxDecoration(color: const Color(0xFF111827), borderRadius: BorderRadius.circular(10), border: Border.all(color: s.distToStartLineM < 0 ? Colors.red : const Color(0xFF0284C7))),
                        child: Column(children: [
                          Text(s.distToStartLineM < 0 ? 'OCS (ЗА ЛИНИЕЙ)' : 'ДО ЛИНИИ СТАРТА', style: const TextStyle(fontSize: 11, color: Colors.white60)),
                          const SizedBox(height: 4),
                          Text('${s.distToStartLineM.abs().toStringAsFixed(1)} м', style: TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: s.distToStartLineM < 0 ? Colors.redAccent : Colors.white)),
                        ]),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(color: const Color(0xFF111827), borderRadius: BorderRadius.circular(10), border: Border.all(color: const Color(0xFF16A34A))),
                        child: Column(children: [
                          const Text('СКОРОСТЬ (SOG)', style: TextStyle(fontSize: 11, color: Colors.white60)),
                          const SizedBox(height: 4),
                          Text('${s.sogKmh.toStringAsFixed(1)} км/ч', style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w900, color: Color(0xFF4ADE80))),
                        ]),
                      ),
                    ),
                  ],
                ),"""

if old_timer_block in rs:
    rs = rs.replace(old_timer_block, new_timer_block)

with open(rs_path, "w", encoding="utf-8") as f:
    f.write(rs)

print("MOBILE_APP_FIXED_AND_UPGRADED_OK")