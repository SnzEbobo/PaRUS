import os

# 1. Убираем устаревший flutter_ringtone_player из pubspec.yaml
with open("pubspec.yaml", "r", encoding="utf-8") as f:
    pub_lines = [l for l in f.readlines() if "flutter_ringtone_player" not in l]
with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.writelines(pub_lines)

# 2. Заменяем вызов FlutterRingtonePlayer на встроенный SystemSound + HapticFeedback в racer_screen.dart
rs_path = os.path.join("lib", "ui", "racer_screen.dart")
with open(rs_path, "r", encoding="utf-8") as f:
    rs = f.read()

rs = rs.replace("import 'package:flutter_ringtone_player/flutter_ringtone_player.dart';\n", "")
rs = rs.replace("import 'package:flutter/material.dart';", "import 'package:flutter/material.dart';\nimport 'package:flutter/services.dart';")
rs = rs.replace("FlutterRingtonePlayer().playNotification();", "SystemSound.play(SystemSoundType.alert);\n          HapticFeedback.heavyImpact();")

with open(rs_path, "w", encoding="utf-8") as f:
    f.write(rs)

print("RINGTONE_REPLACED_WITH_NATIVE_SYSTEM_SOUND_OK")