import asyncio, json, math, time, random, urllib.request, websockets

BASE_URL = "http://127.0.0.1:8000"

def api(path, method="GET", data=None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else dict()
    req = urllib.request.Request(BASE_URL + path, body, headers, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))

MARKS = {
    "rc_boat":    {"lat": 56.0885, "lon": 60.7318, "name": "Судно ГК"},
    "start_pin":  {"lat": 56.0885, "lon": 60.7286, "name": "Старт (Красный)"},
    "mark_1":     {"lat": 56.0932, "lon": 60.7302, "name": "Знак 1 (Верх)"},
    "mark_2":     {"lat": 56.0882, "lon": 60.7302, "name": "Знак 2 (Низ)"},
    "finish_rc":  {"lat": 56.0910, "lon": 60.7315, "name": "Финиш ГК"},
    "finish_pin": {"lat": 56.0910, "lon": 60.7289, "name": "Финиш (Синий)"}
}

WAYPOINTS = [
    (56.0932, 60.7305, "upwind"),
    (56.0935, 60.7302, "round"),
    (56.0932, 60.7299, "round"),
    (56.0882, 60.7299, "downwind"),
    (56.0879, 60.7302, "round"),
    (56.0882, 60.7305, "round"),
    (56.0910, 60.7302, "finish")
]

RACE_DAY_PLAN = ["P", "I", "Z", "U", "BLACK"]

FLEET_META = [
    {"id": "SIM_101", "sail": "RUS 101", "helm": "Иванов А.",  "city": "Снежинск",     "lat": 56.0878, "lon": 60.7293, "spd": 6.6, "tack": 1},
    {"id": "SIM_205", "sail": "RUS 205", "helm": "Петрова М.", "city": "Екатеринбург", "lat": 56.0879, "lon": 60.7302, "spd": 6.9, "tack": -1},
    {"id": "SIM_312", "sail": "RUS 312", "helm": "Сидоров Д.", "city": "Челябинск",    "lat": 56.0877, "lon": 60.7311, "spd": 6.3, "tack": 1}
]

def ensure_regatta_entries():
    full = api("/api/regattas/1/full")
    cls_id = full["classes"][0]["id"] if full.get("classes") else 1
    existing = {e["sail_number"] for e in full.get("entries") or list()}
    for b in FLEET_META:
        if b["sail"] not in existing:
            api("/api/regattas/1/entries", "POST", {
                "class_id": cls_id, "sail_number": b["sail"], "helm_name": b["helm"], "city": b["city"]
            })

def get_or_create_race(race_num):
    full = api("/api/regattas/1/full")
    races = full.get("races") or list()
    while len(races) < race_num:
        api("/api/regattas/1/races", "POST", dict())
        full = api("/api/regattas/1/full")
        races = full.get("races") or list()
    return races[race_num - 1]["id"]

def init_boats(race_num):
    res = list()
    for idx, b in enumerate(FLEET_META):
        item = dict(b)
        item["stage"] = 0
        item["finished"] = False
        item["rule30_pen"] = ""
        item["spd"] = b["spd"] + random.uniform(-0.35, 0.45)
        item["push_line"] = (race_num >= 3 and idx == (race_num % 3))
        res.append(item)
    return res

async def connect_boat(boat_id):
    return await websockets.connect("ws://127.0.0.1:8000/ws/racer/" + boat_id, ping_interval=None)

async def run_day():
    ensure_regatta_entries()
    api("/api/course/config", "POST", {"split_rc": True})
    for k, v in MARKS.items():
        api("/api/race/command", "POST", {"action": "UPDATE_MARK", "value": {"key": k, "lat": v["lat"], "lon": v["lon"]}})
    api("/api/race/command", "POST", {"action": "SET_WIND", "value": {"mode": "MANUAL", "dir": 0, "speed": 10.5}})
    api("/api/race/command", "POST", {"action": "SET_BOUNDARY", "value": {"points": [
        [56.0868, 60.7270], [56.0945, 60.7270], [56.0945, 60.7334], [56.0868, 60.7334]
    ]}})

    wss = [await connect_boat(b["id"]) for b in FLEET_META]

    for race_num, cur_flag in enumerate(RACE_DAY_PLAN, start=1):
        boats = init_boats(race_num)
        finish_order = list()
        start_penalties = list()
        # 45 сек стартовая процедура (демо-масштаб 5 минут) + ~2.5 мин гонка
        api("/api/race/command", "POST", {"action": "START_TIMER", "value": {"seconds": 45, "prep_flag": cur_flag}})
        t0 = time.time()
        print(f"=== ГОНОЧНЫЙ ДЕНЬ: Гонка #{race_num}/5 | Флаг Правила 30: {cur_flag} ===")

        while True:
            dt = time.time() - t0
            rem = 45.0 - dt

            for i, b in enumerate(boats):
                if b["finished"]:
                    cog = 90
                    sog = 1.6
                elif rem > 10.0:
                    if int(dt) % 10 == 0:
                        b["tack"] *= -1
                    cog = 78 if b["tack"] > 0 else 282
                    if b["lat"] > 56.0882:
                        cog = 180
                    elif b["lat"] < 56.0872:
                        cog = 0
                    if b["push_line"] and rem < 25.0 and b["lat"] < 56.0887:
                        cog = 0
                    sog = 5.0 + random.uniform(-0.3, 0.4)
                elif rem > 0.0:
                    cog = 0
                    sog = b["spd"] * 0.92
                else:
                    tlat, tlon, mode = WAYPOINTS[b["stage"]]
                    dl = tlat - b["lat"]
                    dn = (tlon - b["lon"]) * math.cos(math.radians(b["lat"]))
                    dist = math.hypot(dl * 111132.0, dn * 111132.0)
                    brg = (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0
                    if mode == "upwind" and dist > 48.0:
                        if int(dt) % 14 == 0:
                            b["tack"] *= -1
                        cog = (40.0 * b["tack"] + 360.0) % 360.0
                    elif mode == "downwind" and dist > 48.0:
                        if int(dt) % 16 == 0:
                            b["tack"] *= -1
                        cog = (180.0 + 22.0 * b["tack"]) % 360.0
                    else:
                        cog = brg
                    sog = b["spd"] + random.uniform(-0.25, 0.35)
                    if dist < 24.0:
                        if b["stage"] < len(WAYPOINTS) - 1:
                            b["stage"] += 1
                        else:
                            b["finished"] = True
                            finish_order.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})
                            print(f"Финиш Гонки #{race_num}: {b['sail']} {b['rule30_pen']}")

                if 0.0 < rem <= 25.0 and b["lat"] > 56.0885 and not b["rule30_pen"]:
                    if cur_flag == "Z":
                        b["rule30_pen"] = "ZFP"
                    elif cur_flag == "U":
                        b["rule30_pen"] = "UFD"
                    elif cur_flag == "BLACK":
                        b["rule30_pen"] = "BFD"
                    if b["rule30_pen"]:
                        start_penalties.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})
                        print(f"Нарушение Пр. 30 ({cur_flag}): {b['sail']} -> {b['rule30_pen']}")

                rad = math.radians(cog)
                ms = sog * 0.5144
                b["lat"] += (ms * math.cos(rad)) / 111132.0
                b["lon"] += (ms * math.sin(rad)) / (111132.0 * math.cos(math.radians(b["lat"])))

                payload = json.dumps({
                    "type": "TELEMETRY",
                    "sail_number": b["sail"],
                    "helm_name": b["helm"],
                    "boat_class": "Оптимист",
                    "lat": round(b["lat"], 6),
                    "lon": round(b["lon"], 6),
                    "sog": round(sog, 2),
                    "cog": round(cog, 1),
                    "heel": round(12.0 * b["tack"], 1),
                    "rudder": round(3.0 * b["tack"], 1),
                    "battery": 98
                })
                try:
                    await wss[i].send(payload)
                except Exception:
                    wss[i] = await connect_boat(b["id"])
                    await wss[i].send(payload)

            if all(b["finished"] for b in boats) or dt > 220.0:
                for b in boats:
                    if not b["finished"]:
                        finish_order.append({"sail_number": b["sail"], "penalty_code": "DNF"})
                rid = get_or_create_race(race_num)
                api("/api/races/" + str(rid) + "/protocols/FINISH", "POST", {"rows": finish_order})
                if start_penalties:
                    api("/api/races/" + str(rid) + "/protocols/START", "POST", {"rows": start_penalties})
                print(f"Протоколы Гонки #{race_num} сохранены! Пауза 30 сек до следующей гонки...")
                if race_num < len(RACE_DAY_PLAN):
                    await asyncio.sleep(30.0)
                break

            await asyncio.sleep(0.75)

    print("=== ГОНОЧНЫЙ ДЕНЬ ИЗ 5 ГОНОК ЗАВЕРШЁН! Перезапуск цикла через 15 сек... ===")
    await asyncio.sleep(15.0)

async def main():
    while True:
        try:
            await run_day()
        except Exception as e:
            print("Перезапуск симуляции после сбоя:", e)
            await asyncio.sleep(3.0)

asyncio.run(main())
