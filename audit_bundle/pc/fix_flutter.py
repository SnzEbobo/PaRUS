import os

# 1. Ремонт lib/services/telemetry_service.dart
ts_path = os.path.join("lib", "services", "telemetry_service.dart")
if os.path.exists(ts_path):
    with open(ts_path, "r", encoding="utf-8") as f:
        code = f.read()

    # Исправляем экранирование доллара и catch ()
    code = code.replace("trimmed.startsWith('$')", "trimmed.startsWith(r'$')")
    code = code.replace("catch ()", "catch (_)")

    # Возвращаем подчеркивания приватным полям и методам
    replacements = [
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
    for old, new in replacements:
        code = code.replace(old, new)

    with open(ts_path, "w", encoding="utf-8") as f:
        f.write(code)
    print("FIXED:", ts_path)

# 2. Ремонт lib/ui/racer_screen.dart (рабочие тайлы карты)
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
if os.path.exists(rs_path):
    with open(rs_path, "r", encoding="utf-8") as f:
        rcode = f.read()

    rcode = rcode.replace("'openstreetmap.org{z}/{x}/{y}.png'", "'https://openstreetmap.org{z}/{x}/{y}.png'")
    with open(rs_path, "w", encoding="utf-8") as f:
        f.write(rcode)
    print("FIXED:", rs_path)

# 3. Ремонт lib/ui/judge_coach_screen.dart (selectedFlag, onSelected и _buildStartJudgePanel)
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
if os.path.exists(jc_path):
    with open(jc_path, "r", encoding="utf-8") as f:
        jcode = f.read()

    jcode = jcode.replace("selectedFlag ==", "_selectedFlag ==")
    jcode = jcode.replace("onSelected: () =>", "onSelected: (_) =>")
    jcode = jcode.replace("catch ()", "catch (_)")

    if "Widget _buildStartJudgePanel" not in jcode and "_buildStartJudgePanel(s)" in jcode:
        start_panel_code = '''
  List<Widget> _buildStartJudgePanel(TelemetryService s) {
    return [
      const Text('СТАРТОВАЯ ПРОЦЕДУРА (Пр. 26 / Пр. 30)', style: TextStyle(fontWeight: FontWeight.bold, color: Color(0xFF38BDF8))),
      const SizedBox(height: 8),
      Wrap(
        spacing: 6,
        children: ['P', 'I', 'Z', 'U', 'BLACK'].map((f) => ChoiceChip(
          label: Text('Флаг $f'),
          selected: s.prepFlag == f,
          onSelected: (_) => setState(() => s.prepFlag = f),
        )).toList(),
      ),
      const SizedBox(height: 10),
      Row(
        children: [
          Expanded(child: ElevatedButton(onPressed: () => s.sendRaceCommand('START_TIMER', {'seconds': 300, 'prep_flag': s.prepFlag}), child: const Text('Старт 5 мин'))),
          const SizedBox(width: 8),
          Expanded(child: ElevatedButton(style: ElevatedButton.styleFrom(backgroundColor: Colors.red), onPressed: () => s.sendRaceCommand('GENERAL_RECALL'), child: const Text('Общий отзыв'))),
        ],
      ),
      const SizedBox(height: 12),
    ];
  }
'''
        last_brace = jcode.rfind("}")
        if last_brace > 0:
            jcode = jcode[:last_brace] + start_panel_code + "\n}\n"

    with open(jc_path, "w", encoding="utf-8") as f:
        f.write(jcode)
    print("FIXED:", jc_path)