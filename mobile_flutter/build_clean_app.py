import os

# 1. Обновляем file_picker в pubspec.yaml до версии 10.1.0 (совместимой с Android SDK 36)
with open("pubspec.yaml", "r", encoding="utf-8") as f:
    pub = f.read()
for ver in ["^8.0.0", "^8.3.7", "^9.0.0", "any"]:
    pub = pub.replace(f"file_picker: {ver}", "file_picker: ^10.1.0")
with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.write(pub)

# 2. Добавляем для Установщика дистанции авто-расчет точки Знака 1 против ветра в judge_coach_screen.dart
jc_path = os.path.join("lib", "ui", "judge_coach_screen.dart")
with open(jc_path, "r", encoding="utf-8") as f:
    jc = f.read()

old_cs = """      const Text('Установка буев по GPS катера («Пинг знака»)', style: TextStyle(fontWeight: FontWeight.bold)),"""
new_cs = """      Container(
        padding: const EdgeInsets.all(10),
        margin: const EdgeInsets.only(bottom: 10),
        decoration: BoxDecoration(color: const Color(0xFF1E293B), borderRadius: BorderRadius.circular(8), border: Border.all(color: const Color(0xFF0284C7))),
        child: Text(
          'Ветер (TWD): ${s.targetWindDirDeg.round()}° · Курс на верхний знак: ${s.targetWindDirDeg.round()}° (строго против ветра)',
          style: const TextStyle(color: Color(0xFF38BDF8), fontWeight: FontWeight.bold, fontSize: 12),
        ),
      ),
      const Text('Установка буев по GPS катера («Пинг знака»)', style: TextStyle(fontWeight: FontWeight.bold)),"""

if old_cs in jc and "Ветер (TWD):" not in jc:
    jc = jc.replace(old_cs, new_cs)
    with open(jc_path, "w", encoding="utf-8") as f:
        f.write(jc)

# 3. Усиливаем ../.github/workflows/build.yml (ставим compileSdk = 36 в android/app/build.gradle.kts и subprojects)
wf_path = os.path.join("..", ".github", "workflows", "build.yml")
with open(wf_path, "r", encoding="utf-8") as f:
    wtxt = f.read()

# Очищаем старые попытки вставки и пишем чистый шаг перед flutter build apk
lines = wtxt.splitlines()
clean_lines = list()
for line in lines:
    if "compileSdkVersion" in line or "LibraryExtension" in line or "compileSdk =" in line:
        continue
    if "flutter build apk" in line:
        indent = line[:len(line) - len(line.lstrip())]
        clean_lines.append(indent + "sed -i 's/compileSdk = flutter.compileSdkVersion/compileSdk = 36/g' android/app/build.gradle.kts")
        clean_lines.append(indent + "sed -i 's/targetSdk = flutter.targetSdkVersion/targetSdk = 35/g' android/app/build.gradle.kts")
    clean_lines.append(line)

with open(wf_path, "w", encoding="utf-8") as f:
    f.write("\n".join(clean_lines) + "\n")

print("ALL_MOBILE_UPGRADES_AND_SDK36_DONE")