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
    "mark_1":     {"lat": 56.0930, "lon": 60.7302, "name": "Знак 1 (Верх)"},
    "mark_2":     {"lat": 56.0882, "lon": 60.7302, "name": "Знак 2 (Низ)"},
    "finish_rc":  {"lat": 56.0908, "lon": 60.7315, "name": "Финиш ГК"},
    "finish_pin": {"lat": 56.0908, "lon": 60.7289, "name": "Финиш (Синий)"}
}

def offset_ll(lat, lon, north_m, east_m):
    dlat = north_m / 111132.0
    dlon = east_m / (111320.0 * math.cos(math.radians(lat)))
    return (lat + dlat, lon + dlon)

def build_course_waypoints():
    m1_lat, m1_lon = MARKS["mark_1"]["lat"], MARKS["mark_1"]["lon"]
    m2_lat, m2_lon = MARKS["mark_2"]["lat"], MARKS["mark_2"]["lon"]
    fin_lat = (MARKS["finish_rc"]["lat"] + MARKS["finish_pin"]["lat"]) / 2.0
    fin_lon = (MARKS["finish_rc"]["lon"] + MARKS["finish_pin"]["lon"]) / 2.0
    return [
        (*offset_ll(m1_lat, m1_lon, -22, 18), "upwind"),
        (*offset_ll(m1_lat, m1_lon, 16, 10),  "round"),
        (*offset_ll(m1_lat, m1_lon, 16, -12), "round"),
        (*offset_ll(m1_lat, m1_lon, -22, -16),"round"),
        (*offset_ll(m2_lat, m2_lon, 22, -16), "downwind"),
        (*offset_ll(m2_lat, m2_lon, -16, -10),"round"),
        (*offset_ll(m2_lat, m2_lon, -16, 12), "round"),
        (*offset_ll(m2_lat, m2_lon, 22, 16),  "round"),
        (fin_lat + 0.00025, fin_lon,          "finish")
    ]

RACE_DAY_PLAN = ["P", "I", "Z", "U", "BLACK"]

FLEET_META = [
    {"id": "SIM_101", "sail": "RUS 101", "helm": "Иванов А.",  "city": "Снежинск",     "lat": 56.0879, "lon": 60.7294, "spd": 6.8, "tack": 1},
    {"id": "SIM_205", "sail": "RUS 205", "helm": "Петрова М.", "city": "Екатеринбург", "lat": 56.0880, "lon": 60.7302, "spd": 7.1, "tack": -1},
    {"id": "SIM_312", "sail": "RUS 312", "helm": "Сидоров Д.", "city": "Челябинск",    "lat": 56.0878, "lon": 60.7310, "spd": 6.6, "tack": 1}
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
        item["zone1_logged"] = False
        item["finished"] = False
        item["ocs_return"] = False
        item["rule30_pen"] = ""
        item["spd"] = b["spd"] + random.uniform(-0.3, 0.4)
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
        [56.0868, 60.7270], [56.0942, 60.7270], [56.0942, 60.7334], [56.0868, 60.7334]
    ]}})

    waypoints = build_course_waypoints()
    wss = [await connect_boat(b["id"]) for b in FLEET_META]

    for race_num, cur_flag in enumerate(RACE_DAY_PLAN, start=1):
        boats = init_boats(race_num)
        finish_order = list()
        zone_order = list()
        start_penalties = list()
        api("/api/race/command", "POST", {"action": "START_TIMER", "value": {"seconds": 30, "prep_flag": cur_flag}})
        t0 = time.time()
        print(f"=== ГОНОЧНЫЙ ДЕНЬ: Гонка #{race_num}/5 | Флаг Правила 30: {cur_flag} ===")

        while True:
            dt = time.time() - t0
            rem = 30.0 - dt

            for i, b in enumerate(boats):
                if b["finished"]:
                    cog = 90
                    sog = 1.5
                elif rem > 6.0:
                    if int(dt) % 8 == 0:
                        b["tack"] *= -1
                    cog = 82 if b["tack"] > 0 else 278
                    if b["lat"] > 56.0881:
                        cog = 180
                    elif b["lat"] < 56.0874:
                        cog = 0
                    if b["push_line"] and rem < 16.0 and b["lat"] < 56.0887:
                        cog = 0
                    sog = 4.5 + random.uniform(-0.2, 0.3)
                elif rem > 0.0:
                    cog = 0
                    sog = b["spd"] * 0.85
                elif b["ocs_return"]:
                    cog = 180
                    sog = b["spd"]
                    if b["lat"] <= 56.0883:
                        b["ocs_return"] = False
                        api("/api/race/command", "POST", {"action": "CLEAR_OCS", "value": {"boat_id": b["id"]}})
                        print(f"Оправдание OCS (Пр. 29.1): {b['sail']} вернулась за линию и стартовала чисто!")
                else:
                    tlat, tlon, mode = waypoints[b["stage"]]
                    dl = tlat - b["lat"]
                    dn = (tlon - b["lon"]) * math.cos(math.radians(b["lat"]))
                    dist = math.hypot(dl * 111132.0, dn * 111132.0)
                    brg = (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0
                    east_err = dn * 111320.0

                    if mode == "upwind" and dist > 55.0:
                        if east_err > 55.0:
                            b["tack"] = -1
                        elif east_err < -55.0:
                            b["tack"] = 1
                        elif int(dt) % 11 == 0:
                            b["tack"] *= -1
                        cog = (36.0 * b["tack"] + 360.0) % 360.0
                    elif mode == "downwind" and dist > 55.0:
                        if east_err > 55.0:
                            b["tack"] = -1
                        elif east_err < -55.0:
                            b["tack"] = 1
                        elif int(dt) % 12 == 0:
                            b["tack"] *= -1
                        cog = (180.0 - 20.0 * b["tack"]) % 360.0
                    else:
                        cog = brg

                    sog = b["spd"] + random.uniform(-0.2, 0.3)

                    if b["stage"] >= 1 and not b["zone1_logged"]:
                        b["zone1_logged"] = True
                        zone_order.append({"sail_number": b["sail"], "penalty_code": ""})
                        print(f"Огибание Знака 1 (Пр. 18): {b['sail']}")

                    if dist < 18.0:
                        if b["stage"] < len(waypoints) - 1:
                            b["stage"] += 1
                        else:
                            b["finished"] = True
                            finish_order.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})
                            print(f"ФИНИШ Гонки #{race_num}: {b['sail']} (место {len(finish_order)}) {b['rule30_pen']}")

                if 0.0 < rem <= 16.0 and b["lat"] > 56.0885 and not b["rule30_pen"] and not b["ocs_return"]:
                    if cur_flag in ("P", "I"):
                        b["ocs_return"] = True
                        print(f"Фальстарт {b['sail']} под флагом {cur_flag} -> возврат для оправдания по Пр. 29.1")
                    elif cur_flag == "Z":
                        b["rule30_pen"] = "ZFP"
                    elif cur_flag == "U":
                        b["rule30_pen"] = "UFD"
                    elif cur_flag == "BLACK":
                        b["rule30_pen"] = "BFD"
                    if b["rule30_pen"]:
                        start_penalties.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})

                rad = math.radians(cog)
                ms = sog * 0.5144
                b["lat"] += (ms * math.cos(rad)) / 111132.0
                b["lon"] += (ms * math.sin(rad)) / (111320.0 * math.cos(math.radians(b["lat"])))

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
                if zone_order:
                    api("/api/races/" + str(rid) + "/protocols/ZONE", "POST", {"rows": zone_order})
                if start_penalties:
                    api("/api/races/" + str(rid) + "/protocols/START", "POST", {"rows": start_penalties})
                print(f"Протоколы Гонки #{race_num} сохранены в Офис регаты! Пауза 20 сек...")
                if race_num < len(RACE_DAY_PLAN):
                    await asyncio.sleep(20.0)
                break

            await asyncio.sleep(0.7)

    print("=== ГОНОЧНЫЙ ДЕНЬ ИЗ 5 ГОНОК ЗАВЕРШЁН! ===")
    await asyncio.sleep(10.0)

async def main():
    while True:
        try:
            await run_day()
        except Exception as e:
            print("Перезапуск симуляции:", e)
            await asyncio.sleep(3.0)

asyncio.run(main())
