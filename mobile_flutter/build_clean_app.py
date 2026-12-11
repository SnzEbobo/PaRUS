pubspec_clean = """name: parus
description: PaRUS v3.0 Sailing Telemetry & Regatta Terminal
publish_to: 'none'
version: 3.0.0+1

environment:
  sdk: '>=3.2.0 <4.0.0'

dependencies:
  flutter:
    sdk: flutter
  geolocator: ^13.0.1
  sensors_plus: ^6.1.0
  web_socket_channel: ^3.0.1
  http: ^1.2.2
  shared_preferences: ^2.3.2
  path_provider: ^2.1.4
  battery_plus: ^6.1.0
  wakelock_plus: ^1.2.8
  flutter_map: ^7.0.2
  latlong2: ^0.9.1
  speech_to_text: ^7.0.0
  flutter_ringtone_player: ^4.0.0+4
  file_picker: ^13.6.1

dev_dependencies:
  flutter_test:
    sdk: flutter
  flutter_lints: ^4.0.0

flutter:
  uses-material-design: true
"""

with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.write(pubspec_clean)

print("PUBSPEC_YAML_RESTORED_CLEAN_OK")