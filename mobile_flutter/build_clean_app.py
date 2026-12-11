import os, glob

for path in glob.glob("lib/**/*.dart", recursive=True):
    with open(path, "r", encoding="utf-8") as f:
        code = f.read()
    if "flutter_ringtone_player" in code or "FlutterRingtonePlayer" in code:
        code = code.replace("import 'package:flutter_ringtone_player/flutter_ringtone_player.dart';\n", "")
        if "package:flutter/services.dart" not in code:
            code = "import 'package:flutter/services.dart';\n" + code
        code = code.replace("FlutterRingtonePlayer().playNotification();", "SystemSound.play(SystemSoundType.alert); HapticFeedback.mediumImpact();")
        code = code.replace("FlutterRingtonePlayer().playAlarm();", "SystemSound.play(SystemSoundType.alert); HapticFeedback.heavyImpact();")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        print("CLEANED_RINGTONE_IN:", path)

print("ALL_LIB_FILES_CLEAN_OK")