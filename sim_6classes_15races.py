import asyncio
import json
import math
import os
import random
import time
import urllib.request
import websockets

BASE_URL = "http://127.0.0.1:8000"
OUT_DIR = "Results_All_Regata"
os.makedirs(OUT_DIR, exist_ok=True)

def api(path, method="GET", data=None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else {}
    req = urllib.request.Request(BASE_URL + path, body, headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        ctype = resp.headers.get("Content-Type", "")
        if "json" in ctype or raw.startswith((b"{", b"[")):
            return json.loads(raw.decode("utf-8"))
        return raw

MARKS = {
    "rc_boat":    {"lat": 56.0888, "lon": 60.7316, "name": "Судно ГК"},
    "start_pin":  {"lat": 56.0888, "lon": 60.7288, "name": "Старт (Красный)"},
    "mark_1":     {"lat": 56.0918, "lon": 60.7302, "name": "Знак 1 (Север)"},
    "mark_2":     {"lat": 56.0882, "lon": 60.7302, "name": "Знак 2 (Юг)"},
    "finish_rc":  {"lat": 56.0904, "lon": 60.7314, "name": "Финиш ГК"},
    "finish_pin": {"lat": 56.0904, "lon": 60.7290, "name": "Финиш (Синий)"},
}

CLASSES_SPEC = [
    {"name": "Оптимист", "code": "OPT", "spd": 8.5,  "offset": 0},
    {"name": "Кадет",    "code": "CAD", "spd": 9.8,  "offset": 1},
    {"name": "Луч",      "code": "LCH", "spd": 11.2, "offset": 2},
    {"name": "420",      "code": "420", "spd": 12.1, "offset": 3},
    {"name": "49er",     "code": "49R", "spd": 16.5, "offset": 4},
    {"name": "Микро",    "code": "MIC", "spd": 12.6, "offset": 5},
]

OPTI_SUBS = [
    ("М", "Юноши"), ("М", "Юноши"), ("М", "Младшие мальчики"), ("М", "Младшие мальчики"), ("М", "Младшие мальчики"),
    ("Ж", "Девушки"), ("Ж", "Девушки"), ("Ж", "Младшие девочки"), ("Ж", "Младшие девочки"), ("Ж", "Младшие девочки"),
]

MICRO_SUBS = ["Круизер"] * 5 + ["Прото"] * 5

INCIDENTS_POOL = [
    ("OCS", "Флаг P", "Фальстарт: пересечение линии до сигнала «Старт» (Пр. 29.1)"),
    ("ZFP", "Флаг Z", "Штраф 20% в последней минуте под флагом Z (Пр. 30.2)"),
    ("UFD", "Флаг U", "Дисквалификация в последней минуте под флагом U (Пр. 30.3)"),
    ("BFD", "Чёрный флаг", "Дисквалификация под Чёрным флагом BFD (Пр. 30.4)"),
    ("DSQ", "Красный флаг ПК", "Не уступила дорогу правому галсу (Пр. 10 ППГ)"),
    ("DSQ", "Красный флаг ПК", "Не предоставила место у знака в зоне 3 корпусов (Пр. 18.2)"),
    ("DPI", "Жёлтый флаг Ампайра", "Нарушение средств движения / пампинг (Пр. 42 ППГ)"),
    ("NSC", "Судейский контроль", "Не исправила ошибку прохождения дистанции (Пр. 28 / Верёвочка)"),
]

def build_fleet():
    fleet = []
    cities = ["Снежинск", "Екатеринбург", "Челябинск", "Миасс", "Озёрск", "Тюмень", "Пермь", "Москва", "Санкт-Петербург", "Тольятти"]
    for c_idx, cspec in enumerate(CLASSES_SPEC):
        for i in range(10):
            num = (c_idx + 1) * 100 + i + 1
            sail = f"RUS {num}"
            gender, sub_cat, b_year = "М", "", "2008"
            if cspec["name"] == "Оптимист":
                gender, sub_cat = OPTI_SUBS[i]
                b_year = "2014" if "Младшие" in sub_cat else "2012"
            elif cspec["name"] == "Микро":
                sub_cat = MICRO_SUBS[i]
                b_year = "1995"
            fleet.append({
                "id": f"{cspec['code']}_{num}",
                "sail": sail,
                "helm": f"Рулевой {cspec['code']}-{i+1} ({sub_cat})" if sub_cat else f"Рулевой {cspec['code']}-{i+1}",
                "gender": gender,
                "birth_year": b_year,
                "sub_cat": sub_cat,
                "city": cities[i % len(cities)],
                "class": cspec["name"],
                "spd": cspec["spd"] * random.uniform(0.93, 1.07),
                "class_idx": c_idx,
                "slot": i,
            })
    return fleet

def setup_regatta(fleet):
    res = api("/api/regattas", "POST", {"name": "Большая Регата оз. Синара — 6 классов (15 гонок)"})
    reg_id = res["regatta_id"]
    api("/api/regatta/start", "POST", {"regatta_id": reg_id})

    full = api(f"/api/regattas/{reg_id}/full")
    cls_map = {c["name"]: c["id"] for c in (full.get("classes") or [])}
    for cspec in CLASSES_SPEC:
        if cspec["name"] not in cls_map:
            api(f"/api/regattas/{reg_id}/classes", "POST", {"name": cspec["name"]})

    full = api(f"/api/regattas/{reg_id}/full")
    cls_map = {c["name"]: c["id"] for c in (full.get("classes") or [])}

    for b in fleet:
        cid = cls_map[b["class"]]
        api(f"/api/regattas/{reg_id}/entries/extended", "POST", {
            "class_id": cid,
            "country": "RUS",
            "sail_number": b["sail"],
            "yacht_name": b["sub_cat"],
            "helm_name": b["helm"],
            "birth_year": b["birth_year"],
            "rank_title": "КМС" if b["class"] in ("49er", "Микро") else "1ю",
            "city": b["city"],
            "coach_name": f"Тренер {b['city']}",
            "handicap": 0.96 if b["sub_cat"] == "Круизер" else 1.0,
        })

    for k, v in MARKS.items():
        api("/api/race/command", "POST", {"action": "UPDATE_MARK", "value": {"key": k, "lat": v["lat"], "lon": v["lon"]}})
    api("/api/race/command", "POST", {"action": "SET_WIND", "value": {"mode": "MANUAL", "dir": 0, "speed": 12.0}})
    api("/api/race/command", "POST", {"action": "SET_BOUNDARY", "value": {"points": [
        [56.0870, 60.7274], [56.0928, 60.7274], [56.0928, 60.7330], [56.0870, 60.7330]
    ]}})
    return reg_id, cls_map

def ensure_race_id(reg_id, race_num):
    full = api(f"/api/regattas/{reg_id}/full")
    races = full.get("races") or []
    while len(races) < race_num:
        api(f"/api/regattas/{reg_id}/races", "POST", {})
        full = api(f"/api/regattas/{reg_id}/full")
        races = full.get("races") or []
    return races[race_num - 1]["id"]

async def run_simulation():
    fleet = build_fleet()
    reg_id, cls_map = setup_regatta(fleet)
    print(f"[OK] Создана регата ID={reg_id}. Заявлено лодок: {len(fleet)} (6 классов по 10 лодок).")

    wss = []
    for b in fleet:
        ws = await websockets.connect(f"ws://127.0.0.1:8000/ws/racer/{b['id']}", ping_interval=None)
        wss.append(ws)

    # 15 гонок для всех 6 классов с 3-минутной стартовой процедурой (ускоренный масштаб 18с = 3 мин)
    for race_num in range(1, 16):
        rid = ensure_race_id(reg_id, race_num)
        prep_flag = ["P", "I", "Z", "U", "BLACK"][(race_num - 1) % 5]
        api("/api/race/command", "POST", {"action": "RESET_RACE"})
        api("/api/race/command", "POST", {"action": "START_TIMER", "value": {"seconds": 180, "prep_flag": prep_flag}})

        # Выбираем 1 лодку-нарушителя в этой гонке под флаг/правило
        incident_boat = fleet[(race_num * 7) % len(fleet)]
        pen_code, flag_label, reason_txt = INCIDENTS_POOL[(race_num - 1) % len(INCIDENTS_POOL)]

        print(f"=== ГОНКА #{race_num}/15 | Старт 3 мин (Флаг {prep_flag}) | Инцидент: {incident_boat['sail']} ({incident_boat['class']}) -> {pen_code} ({flag_label}: {reason_txt}) ===")

        # Фаза предстарта и движения по дистанции (живая телеметрия на карту)
        for step in range(16):
            progress = step / 15.0
            for idx, b in enumerate(fleet):
                tack = 1 if ((step + idx) % 2 == 0) else -1
                if progress < 0.25:
                    # Предстарт 3 минуты
                    lat = 56.0884 + (progress / 0.25) * 0.0004
                    lon = 60.7290 + (b["slot"] / 10.0) * 0.0024
                    cog = 0.0
                elif progress < 0.65:
                    # Лавировка к Знаку 1
                    p = (progress - 0.25) / 0.40
                    lat = 56.0888 + p * 0.0030
                    lon = 60.7302 + tack * 0.0005 * math.sin(p * math.pi)
                    cog = 35.0 if tack > 0 else 325.0
                else:
                    # Полный курс к Знаку 2 и Финишу
                    p = (progress - 0.65) / 0.35
                    lat = 56.0918 - p * 0.0014
                    lon = 60.7302 + tack * 0.0003
                    cog = 180.0

                payload = json.dumps({
                    "type": "TELEMETRY",
                    "sail_number": b["sail"],
                    "helm_name": b["helm"],
                    "boat_class": b["class"],
                    "city": b["city"],
                    "lat": round(lat, 6),
                    "lon": round(lon, 6),
                    "sog": round(b["spd"] * random.uniform(0.95, 1.05), 2),
                    "cog": cog,
                    "heel": round(11.0 * tack, 1),
                    "battery": 95,
                })
                await wss[idx].send(payload)
            await asyncio.sleep(0.35)

        # Запись официальных протоколов гонки (Финиш, Старт/Зона, Протесты)
        finish_rows = []
        for cspec in CLASSES_SPEC:
            c_boats = [b for b in fleet if b["class"] == cspec["name"]]
            c_boats.sort(key=lambda x: x["spd"] * random.uniform(0.88, 1.12), reverse=True)
            for pos, b in enumerate(c_boats, start=1):
                code = pen_code if b["sail"] == incident_boat["sail"] else ""
                et_sec = 1400 + pos * 18 + random.randint(0, 12)
                hh, mm, ss = et_sec // 3600, (et_sec % 3600) // 60, et_sec % 60
                finish_rows.append({
                    "sail_number": b["sail"],
                    "penalty_code": code,
                    "finish_time": f"{hh:02d}:{mm:02d}:{ss:02d}",
                })

        api(f"/api/races/{rid}/protocols/FINISH", "POST", {"rows": finish_rows})
        if pen_code in ("OCS", "ZFP", "UFD", "BFD"):
            api(f"/api/races/{rid}/protocols/START", "POST", {"rows": [{"sail_number": incident_boat["sail"], "penalty_code": pen_code}]})
        elif pen_code == "NSC":api(f"/api/races/{rid}/protocols/ZONE", "POST", {"rows": [{"sail_number": incident_boat["sail"], "penalty_code": pen_code}]})
else:
api(f"/api/races/{rid}/protocols/PROTEST", "POST", {"rows": [{"sail_number": incident_boat["sail"], "penalty_code": pen_code}]})
api(f"/api/regattas/{reg_id}/protests", "POST", {
"protestor_sail": "ГК / Ампайр",
"protestee_sail": incident_boat["sail"],
"rule_cited": flag_label,
"decision": f"{pen_code}: {reason_txt}",
})
for ws in wss:
await ws.close()
# Выгрузка полного пакета официальных документов (.docx, .html, .csv, .json)
print("\n=== ВЫГРУЗКА ПАКЕТА ОФИЦИАЛЬНЫХ ДОКУМЕНТОВ В ПАПКУ Results_All_Regata ===")
for cname, cid in cls_map.items():
safe = cname.replace(" ", "")
for fmt, ext in [("docx", "docx"), ("html", "html"), ("csv_utf8", "csv")]:
blob = api(f"/api/regattas/{reg_id}/export/{cid}?fmt={fmt}")
out_file = os.path.join(OUT_DIR, f"Protocol{safe}_{reg_id}.{ext}")
mode = "wb" if isinstance(blob, bytes) else "w"
with open(out_file, mode, **({} if mode == "wb" else {"encoding": "utf-8"})) as f:
f.write(blob)
print("SAVED:", out_file)
bundle = api(f"/api/sync/export_bundle/{reg_id}")
json_path = os.path.join(OUT_DIR, f"Full_Regatta_Archive_{reg_id}.json")
with open(json_path, "w", encoding="utf-8") as f:
json.dump(bundle, f, ensure_ascii=False, indent=2)
print("SAVED:", json_path)
api("/api/regatta/stop", "POST")
print("\n[ГОТОВО] Все 15 гонок для 6 классов проведены, протоколы и Word/CSV-ведомости сохранены в Results_All_Regata!")
if name == "main":
asyncio.run(run_simulation())