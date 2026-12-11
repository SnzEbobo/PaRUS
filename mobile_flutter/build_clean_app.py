import os

p = os.path.join("lib", "main.dart")
with open(p, "r", encoding="utf-8") as f:
    s = f.read()

if "mount:" not in s:
    s = s.replace("coach: '',", "coach: '', mount: 'DECK',")
    with open(p, "w", encoding="utf-8") as f:
        f.write(s)

print("MOUNT_DECK_ADDED_OK")