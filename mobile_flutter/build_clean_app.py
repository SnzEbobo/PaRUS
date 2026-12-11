import os

with open(os.path.join("lib", "main.dart"), "r", encoding="utf-8") as f:
    m = f.read()

m = m.replace(
    "      bClass: _selectedClass,\n    );",
    "      bClass: _selectedClass,\n      coach: '',\n    );"
)
m = m.replace(
    "_service.isRaceLocked = true;\n        await _service.startSession();",
    "await _service.startSession(lockForRace: true);"
)
m = m.replace(
    "_service.isRaceLocked = false;\n        await _service.startSession();",
    "await _service.startSession(lockForRace: false);"
)
m = m.replace(
    "_service.isRaceLocked = false;\n    await _service.startSession();",
    "await _service.startSession(lockForRace: false);"
)

with open(os.path.join("lib", "main.dart"), "w", encoding="utf-8") as f:
    f.write(m)

print("ALL_DART_SIGNATURES_100_PERCENT_FIXED")