import os, re

# 1. Читаем точную сигнатуру saveProfile из telemetry_service.dart
ts_path = os.path.join("lib", "services", "telemetry_service.dart")
with open(ts_path, "r", encoding="utf-8") as f:
    ts = f.read()

m_sig = re.search(r"Future<void>\s+saveProfile\s*\(\{([^}]+)\}\)", ts)
print("FOUND_SIGNATURE:", m_sig.group(1) if m_sig else "NOT_FOUND")

# 2. Обновляем вызов saveProfile в lib/main.dart с учётом всех параметров (включая school: '')
m_path = os.path.join("lib", "main.dart")
with open(m_path, "r", encoding="utf-8") as f:
    main_code = f.read()

old_call = re.search(r"await _service\.saveProfile\([^;]+\);", main_code)
if old_call and m_sig:
    params_raw = [p.strip() for p in m_sig.group(1).split(",") if p.strip()]
    known_map = {
        "host": "_hostCtrl.text.trim()",
        "port": "_portCtrl.text.trim()",
        "sail": "_sailCtrl.text.trim().toUpperCase()",
        "helm": "_helmCtrl.text.trim()",
        "bClass": "_selectedClass",
        "coach": "''",
        "mount": "'DECK'",
        "school": "''",
        "club": "''",
        "city": "''",
        "role": "_selectedRole",
    }
    args = list()
    for p in params_raw:
        # извлекаем имя параметра (последнее слово до '=' если есть дефолт)
        left = p.split("=")[0].strip()
        pname = left.split()[-1]
        val = known_map.get(pname, "''")
        args.append(f"      {pname}: {val},")
    new_call = "await _service.saveProfile(\n" + "\n".join(args) + "\n    );"
    main_code = main_code.replace(old_call.group(0), new_call)
    with open(m_path, "w", encoding="utf-8") as f:
        f.write(main_code)
    print("UPDATED_SAVE_PROFILE_CALL:\n" + new_call)