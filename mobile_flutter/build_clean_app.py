import os

with open("pubspec.yaml", "r", encoding="utf-8") as f:
    lines = f.readlines()

new_lines = list()
for line in lines:
    if line.strip().startswith("file_picker:"):
        new_lines.append("  file_picker: ^15.0.0\n")
    else:
        new_lines.append(line)

with open("pubspec.yaml", "w", encoding="utf-8") as f:
    f.writelines(new_lines)

if os.path.exists("pubspec.lock"):
    os.remove("pubspec.lock")

print("FILE_PICKER_15_SET_OK")