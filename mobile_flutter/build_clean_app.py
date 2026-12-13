import os

fixed_count = 0
for root, _, files in os.walk("lib"):
    for fn in files:
        if fn.endswith(".dart"):
            path = os.path.join(root, fn)
            with open(path, "r", encoding="utf-8-sig") as f:
                content = f.read()
            cleaned = content.replace("\ufeff", "")
            with open(path, "w", encoding="utf-8") as f:
                f.write(cleaned)
            fixed_count += 1

print(f"[OK] Cleaned UTF-8 BOM from {fixed_count} Dart files! Ready for git push.")