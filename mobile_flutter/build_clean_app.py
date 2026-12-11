import os

# 1. Ставим file_picker: ^10.3.2 в pubspec.yaml и удаляем старый pubspec.lock
with open("pubspec.yaml", "r", encoding="utf-8") as f:
    pub = f.read()

for old_v in ["^8.0.0", "^8.3.7", "^9.0.0", "^10.1.0", "any"]:
    pub = pub.replace(f"file_picker: {old_v}", "file_picker: ^10.3.2")

with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.write(pub)

if os.path.exists("pubspec.lock"):
    os.remove("pubspec.lock")

# 2. В ../.github/workflows/build.yml ставим compileSdk = 36 и флаг AGP для плагинов
wf_path = os.path.join("..", ".github", "workflows", "build.yml")
with open(wf_path, "r", encoding="utf-8") as f:
    wtxt = f.read()

lines = wtxt.splitlines()
new_lines = list()
for line in lines:
    if "compileSdk =" in line or "targetSdk =" in line or "useCompileSdkFromApp" in line:
        continue
    if "flutter build apk" in line:
        indent = line[:len(line) - len(line.lstrip())]
        new_lines.append(indent + "sed -i 's/compileSdk = flutter.compileSdkVersion/compileSdk = 36/g' android/app/build.gradle.kts")
        new_lines.append(indent + "sed -i 's/targetSdk = flutter.targetSdkVersion/targetSdk = 35/g' android/app/build.gradle.kts")
        new_lines.append(indent + "echo 'android.experimental.dependency.useCompileSdkFromApp=true' >> android/gradle.properties")
    new_lines.append(line)

with open(wf_path, "w", encoding="utf-8") as f:
    f.write("\n".join(new_lines) + "\n")

print("SDK36_AND_LOCK_CLEANED_OK")