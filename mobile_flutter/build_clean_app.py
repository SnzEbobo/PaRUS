import os

# 1. Ставим file_picker: any в pubspec.yaml, чтобы pub выбрал версию под SDK 36 (10.x / 13.x)
with open("pubspec.yaml", "r", encoding="utf-8") as f:
    pub = f.read()
for old_fp in ["file_picker: ^8.0.0", "file_picker: ^8.3.7", "file_picker: ^9.0.0"]:
    pub = pub.replace(old_fp, "file_picker: ^10.1.0")
with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.write(pub)

# 2. Обновляем ../.github/workflows/build.yml напрямую
wf_path = os.path.join("..", ".github", "workflows", "build.yml")
with open(wf_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = list()
for line in lines:
    if "compileSdkVersion" in line or "beforeProject" in line:
        continue
    if "flutter build apk" in line:
        indent = line[:len(line) - len(line.lstrip())]
        new_lines.append(indent + 'printf "\\nsubprojects { project.plugins.withId(\\"com.android.library\\") { project.extensions.configure<com.android.build.gradle.LibraryExtension> { compileSdk = 36 } } }\\n" >> android/build.gradle.kts\n')
    new_lines.append(line)

with open(wf_path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("CI_AND_PUBSPEC_FINAL_OK")