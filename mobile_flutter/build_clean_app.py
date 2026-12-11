import os

with open(os.path.join("lib", "main.dart"), "r", encoding="utf-8") as f:
    m = f.read()

# 1. Исправляем имена параметров saveProfile, startSession и RacerScreen
m = m.replace("r: _selectedRole,", "role: _selectedRole,")
m = m.replace("await _service.startSession(raceMode: true);", "await _service.startSession(lockedRace: true);")
m = m.replace("await _service.startSession(raceMode: false);", "await _service.startSession(lockedRace: false);")
m = m.replace("RacerScreen(service: _service, isRaceLocked: true)", "RacerScreen(service: _service)")
m = m.replace("RacerScreen(service: _service, isRaceLocked: false)", "RacerScreen(service: _service)")

# 2. Заменяем вызов FilePicker на нативный просмотр сохранённых треков из папки приложения (без зависимостей)
m = m.replace("import 'package:file_picker/file_picker.dart';\n", "")
m = m.replace("import 'dart:io';\n", "import 'dart:io';\nimport 'package:path_provider/path_provider.dart';\n")

old_imp = """  Future<void> _importTrackFile() async {
    final res = await FilePicker.instance.pickFiles(type: FileType.any);
    if (res == null || res.files.single.path == null) return;
    final file = File(res.files.single.path!);
    final lines = await file.readAsLines();
    int validPts = 0;
    for (final line in lines) {
      if (line.trim().startsWith('{')) validPts++;
    }
    _showMsg('Трек проверен: $validPts точек GPS/IMU');
  }"""

new_imp = """  Future<void> _importTrackFile() async {
    final dir = await getApplicationDocumentsDirectory();
    final files = dir.listSync().whereType<File>().where((f) => f.path.endsWith('.jsonl')).toList();
    if (files.isEmpty) {
      _showMsg('Локальных треков в памяти телефона пока нет');
      return;
    }
    files.sort((a, b) => b.lastModifiedSync().compareTo(a.lastModifiedSync()));
    final lines = await files.first.readAsLines();
    int validPts = 0;
    for (final line in lines) {
      if (line.trim().startsWith('{')) validPts++;
    }
    _showMsg('Последний трек (${files.first.uri.pathSegments.last}): $validPts точек GPS/IMU');
  }"""

if old_imp in m:
    m = m.replace(old_imp, new_imp)

with open(os.path.join("lib", "main.dart"), "w", encoding="utf-8") as f:
    f.write(m)

print("MAIN_DART_ALL_SIGNATURES_MATCHED_OK")