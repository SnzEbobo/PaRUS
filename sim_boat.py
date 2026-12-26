import asyncio, json, math, time, random, urllib.request, websockets
BASE_URL = "http://127.0.0.1:8000"
def api(path, method="GET", data=None):
    body = json.dumps(data).encode("utf-8") if data is not None else None
    headers = {"Content-Type": "application/json"} if data is not None else dict()
    req = urllib.request.Request(BASE_URL + path, body, headers, method=method)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))
MARKS = {
    "rc_boat":    {"lat": 56.0888, "lon": 60.7316, "name": "Судно ГК"},
    "start_pin":  {"lat": 56.0888, "lon": 60.7288, "name": "Старт (Красный)"},
    "mark_1":     {"lat": 56.0918, "lon": 60.7302, "name": "Знак 1 (Север)"},
    "mark_2":     {"lat": 56.0882, "lon": 60.7302, "name": "Знак 2 (Юг)"},
    "finish_rc":  {"lat": 56.0904, "lon": 60.7314, "name": "Финиш ГК"},
    "finish_pin": {"lat": 56.0904, "lon": 60.7290, "name": "Финиш (Синий)"}
}
def offset_ll(lat, lon, north_m, east_m):
    return (lat + north_m / 111132.0, lon + east_m / (111320.0 * math.cos(math.radians(lat))))
def lines_intersect(p1, p2, q1, q2):
    def ccw(a, b, c):
        return (c[0] - a[0]) * (b[1] - a[1]) > (b[0] - a[0]) * (c[1] - a[1])
    return (ccw(p1, q1, q2) != ccw(p2, q1, q2)) and (ccw(p1, p2, q1) != ccw(p1, p2, q2))
def build_course_plan(m_dict=None):
    src = m_dict if (m_dict and "mark_1" in m_dict and "mark_2" in m_dict) else MARKS
    rc = src.get("rc_boat") or MARKS["rc_boat"]
    sp = src.get("start_pin") or MARKS["start_pin"]
    m1 = src["mark_1"]
    m2 = src["mark_2"]
    frc = src.get("finish_rc") or rc
    fpin = src.get("finish_pin") or sp
    st_lat = (float(rc["lat"]) + float(sp["lat"])) / 2.0
    st_lon = (float(rc["lon"]) + float(sp["lon"])) / 2.0
    fin_lat = (float(frc["lat"]) + float(fpin["lat"])) / 2.0
    fin_lon = (float(frc["lon"]) + float(fpin["lon"])) / 2.0
    waypoints = [
        (st_lat + 0.00018, st_lon, "start_cross"),
        (*offset_ll(float(m1["lat"]), float(m1["lon"]), -18, 15), "upwind_m1"),
        (*offset_ll(float(m1["lat"]), float(m1["lon"]), 14, 11), "round_m1"),
        (*offset_ll(float(m1["lat"]), float(m1["lon"]), 14, -12), "round_m1"),
        (*offset_ll(float(m1["lat"]), float(m1["lon"]), -18, -15), "round_m1"),
        (*offset_ll(float(m2["lat"]), float(m2["lon"]), 18, -15), "downwind_m2"),
        (*offset_ll(float(m2["lat"]), float(m2["lon"]), -14, -11), "round_m2"),
        (*offset_ll(float(m2["lat"]), float(m2["lon"]), -14, 12), "round_m2"),
        (*offset_ll(float(m2["lat"]), float(m2["lon"]), 18, 15), "round_m2"),
        (fin_lat + 0.00022, fin_lon, "finish_cross")
    ]
    return waypoints, src
PREP_FLAGS = ["P", "I", "Z", "U", "BLACK"]
LUCH_FLEET = [
    {"id": "LUCH_101", "sail": "RUS 101", "helm": "Соколов А.",   "city": "Снежинск",     "class": "Луч", "spd": 11.2},
    {"id": "LUCH_102", "sail": "RUS 102", "helm": "Морозов Д.",   "city": "Екатеринбург", "class": "Луч", "spd": 10.9},
    {"id": "LUCH_103", "sail": "RUS 103", "helm": "Волкова Е.",   "city": "Челябинск",    "class": "Луч", "spd": 11.4},
    {"id": "LUCH_104", "sail": "RUS 104", "helm": "Лебедев К.",   "city": "Миасс",        "class": "Луч", "spd": 10.7},
    {"id": "LUCH_105", "sail": "RUS 105", "helm": "Новиков И.",   "city": "Озёрск",       "class": "Луч", "spd": 11.1},
    {"id": "LUCH_106", "sail": "RUS 106", "helm": "Козлов М.",    "city": "Тюмень",       "class": "Луч", "spd": 10.6},
    {"id": "LUCH_107", "sail": "RUS 107", "helm": "Павлова О.",   "city": "Снежинск",     "class": "Луч", "spd": 11.3},
    {"id": "LUCH_108", "sail": "RUS 108", "helm": "Семёнов В.",   "city": "Екатеринбург", "class": "Луч", "spd": 10.8},
    {"id": "LUCH_109", "sail": "RUS 109", "helm": "Голубев Р.",   "city": "Пермь",        "class": "Луч", "spd": 11.0},
    {"id": "LUCH_110", "sail": "RUS 110", "helm": "Виноградов Н.","city": "Челябинск",    "class": "Луч", "spd": 10.5}
]
OPTI_FLEET = [
    {"id": "OPTI_201", "sail": "RUS 201", "helm": "Иванов А.",    "city": "Снежинск",     "class": "Оптимист", "spd": 8.6},
    {"id": "OPTI_202", "sail": "RUS 202", "helm": "Петрова М.",   "city": "Екатеринбург", "class": "Оптимист", "spd": 8.9},
    {"id": "OPTI_203", "sail": "RUS 203", "helm": "Сидоров Д.",   "city": "Челябинск",    "class": "Оптимист", "spd": 8.4},
    {"id": "OPTI_204", "sail": "RUS 204", "helm": "Кузнецов Т.",  "city": "Миасс",        "class": "Оптимист", "spd": 8.8},
    {"id": "OPTI_205", "sail": "RUS 205", "helm": "Смирнова А.",  "city": "Озёрск",       "class": "Оптимист", "spd": 8.5},
    {"id": "OPTI_206", "sail": "RUS 206", "helm": "Попов Л.",     "city": "Снежинск",     "class": "Оптимист", "spd": 8.7},
    {"id": "OPTI_207", "sail": "RUS 207", "helm": "Васильев Е.",  "city": "Тюмень",       "class": "Оптимист", "spd": 8.3},
    {"id": "OPTI_208", "sail": "RUS 208", "helm": "Зайцева К.",   "city": "Екатеринбург", "class": "Оптимист", "spd": 9.0},
    {"id": "OPTI_209", "sail": "RUS 209", "helm": "Белов Г.",     "city": "Челябинск",    "class": "Оптимист", "spd": 8.5},
    {"id": "OPTI_210", "sail": "RUS 210", "helm": "Орлова Д.",    "city": "Снежинск",     "class": "Оптимист", "spd": 8.8}
]
ALL_FLEET = LUCH_FLEET + OPTI_FLEET
def create_regatta_series(series_num):
    res = api("/api/regattas", "POST", {"name": f"Кубок оз. Синара (Луч + Оптимист) — Серия #{series_num}"})
    reg_id = res["regatta_id"]
    api("/api/regatta/start", "POST", {"regatta_id": reg_id})
    full = api(f"/api/regattas/{reg_id}/full")
    cls_map = {c["name"]: c["id"] for c in (full.get("classes") or list())}
    for cname in ("Луч", "Оптимист"):
        if cname not in cls_map:
            api(f"/api/regattas/{reg_id}/classes", "POST", {"name": cname})
    full = api(f"/api/regattas/{reg_id}/full")
    cls_map = {c["name"]: c["id"] for c in (full.get("classes") or list())}
    for b in ALL_FLEET:
        cid = cls_map.get(b["class"]) or 1
        api(f"/api/regattas/{reg_id}/entries", "POST", {"class_id": cid, "sail_number": b["sail"], "helm_name": b["helm"], "city": b["city"]})
    return reg_id
def get_race_id(reg_id, race_num):
    full = api(f"/api/regattas/{reg_id}/full")
    races = full.get("races") or list()
    while len(races) < race_num:
        api(f"/api/regattas/{reg_id}/races", "POST", dict())
        full = api(f"/api/regattas/{reg_id}/full")
        races = full.get("races") or list()
    return races[race_num - 1]["id"]
def init_boats(race_num, cur_marks):
    rc = cur_marks.get("rc_boat") or MARKS["rc_boat"]
    sp = cur_marks.get("start_pin") or MARKS["start_pin"]
    base_lat = min(float(rc["lat"]), float(sp["lat"])) - 0.00045
    center_lon = (float(rc["lon"]) + float(sp["lon"])) / 2.0
    res = list()
    for idx, b in enumerate(ALL_FLEET):
        item = dict(b)
        is_luch = (b["class"] == "Луч")
        slot = idx % 10
        item["lat"] = base_lat - (0.0001 if is_luch else 0.00045) - (slot % 2) * 0.00008
        item["lon"] = center_lon + (slot - 4.5) * 0.00022
        item["stage"] = 0
        item["started_ok"] = False
        item["m1_rounded"] = False
        item["m2_rounded"] = False
        item["finished"] = False
        item["ocs_return"] = False
        item["rule30_pen"] = ""
        item["tack"] = 1 if (slot % 2 == 0) else -1
        item["tack_period"] = random.randint(8, 14)
        item["upwind_ang"] = random.uniform(32.0, 38.0)
        item["spd"] = b["spd"] * random.uniform(0.92, 1.08)
        item["push_line"] = (race_num >= 3 and slot == (race_num % 10))
        res.append(item)
    return res
async def connect_boat(boat_id):
    return await websockets.connect("ws://127.0.0.1:8000/ws/racer/" + boat_id, ping_interval=None)
async def run_series(series_num):
    reg_id = create_regatta_series(series_num)
    api("/api/course/config", "POST", {"split_rc": True})
    for k, v in MARKS.items():
        api("/api/race/command", "POST", {"action": "UPDATE_MARK", "value": {"key": k, "lat": v["lat"], "lon": v["lon"]}})
    api("/api/race/command", "POST", {"action": "SET_WIND", "value": {"mode": "MANUAL", "dir": 0, "speed": 11.5}})
    api("/api/race/command", "POST", {"action": "SET_BOUNDARY", "value": {"points": [[56.0870, 60.7274], [56.0928, 60.7274], [56.0928, 60.7330], [56.0870, 60.7330]]}})
    waypoints, cur_marks = build_course_plan()
    wss = [await connect_boat(b["id"]) for b in ALL_FLEET]
    for race_num in range(1, 11):
        cur_flag = PREP_FLAGS[(race_num - 1) % len(PREP_FLAGS)]
        try:
            st_live = api("/api/race/state")
            live_m = (st_live.get("race") or dict()).get("marks")
            if live_m:
                waypoints, cur_marks = build_course_plan(live_m)
        except Exception:
            pass
        boats = init_boats(race_num, cur_marks)
        finish_order = list()
        zone_order = list()
        start_penalties = list()
        opti_timer_started = False
        api("/api/race/command", "POST", {"action": "RESET_RACE"})
        api("/api/race/command", "POST", {"action": "START_TIMER", "value": {"seconds": 180, "prep_flag": cur_flag}})
        t0 = time.time()
        print(f"=== СЕРИЯ #{series_num} | Гонка #{race_num}/10 | Старт ЛУЧ (3 мин) -> затем ОПТИМИСТ (3 мин) ===")
        tick_cnt = 0
        while True:
            dt = time.time() - t0
            rem_luch = 180.0 - dt
            rem_opti = 360.0 - dt
            if rem_luch <= 0.0 and not opti_timer_started:
                opti_timer_started = True
                api("/api/race/command", "POST", {"action": "START_TIMER", "value": {"seconds": 180, "prep_flag": cur_flag}})
                print("СТАРТ КЛАССА ЛУЧ! Запущена 3-минутная стартовая процедура класса ОПТИМИСТ...")
            tick_cnt += 1
            if tick_cnt % 4 == 0:
                try:
                    st_live = api("/api/race/state")
                    live_m = (st_live.get("race") or dict()).get("marks")
                    if live_m:
                        waypoints, cur_marks = build_course_plan(live_m)
                except Exception:
                    pass
            rc = cur_marks.get("rc_boat") or MARKS["rc_boat"]
            sp = cur_marks.get("start_pin") or MARKS["start_pin"]
            frc = cur_marks.get("finish_rc") or rc
            fpin = cur_marks.get("finish_pin") or sp
            axis_lon = (float(cur_marks["mark_1"]["lon"]) + float(cur_marks["mark_2"]["lon"])) / 2.0
            start_lat = (float(rc["lat"]) + float(sp["lat"])) / 2.0
            for i, b in enumerate(boats):
                prev_pt = (b["lat"], b["lon"])
                is_luch = (b["class"] == "Луч")
                rem = rem_luch if is_luch else rem_opti
                hold_top = start_lat - (0.00022 if is_luch else 0.00055)
                hold_bot = start_lat - (0.00095 if is_luch else 0.00135)
                if b["finished"]:
                    cog = 90
                    sog = 1.5
                elif rem > 8.0:
                    if int(dt + i) % b["tack_period"] == 0:
                        b["tack"] *= -1
                    cog = 82 if b["tack"] > 0 else 278
                    if b["lat"] > hold_top:
                        cog = 180
                    elif b["lat"] < hold_bot:
                        cog = 0
                    if b["push_line"] and rem < 18.0 and b["lat"] < start_lat + 0.00015:
                        cog = 0
                    sog = (5.8 if is_luch else 4.4) + random.uniform(-0.3, 0.3)
                elif rem > 0.0:
                    cog = 0
                    sog = b["spd"] * 0.88
                elif b["ocs_return"]:
                    cog = 180
                    sog = b["spd"]
                    if b["lat"] <= start_lat - 0.0002:
                        b["ocs_return"] = False
                        api("/api/race/command", "POST", {"action": "CLEAR_OCS", "value": {"boat_id": b["id"]}})
                else:
                    tlat, tlon, mode = waypoints[b["stage"]]
                    dl = tlat - b["lat"]
                    dn = (tlon - b["lon"]) * math.cos(math.radians(b["lat"]))
                    dist = math.hypot(dl * 111132.0, dn * 111132.0)
                    brg = (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0
                    corridor_x = (b["lon"] - axis_lon) * 111320.0 * math.cos(math.radians(b["lat"]))
                    if mode == "upwind_m1" and dist > 48.0:
                        if corridor_x > 46.0:
                            b["tack"] = -1
                        elif corridor_x < -46.0:
                            b["tack"] = 1
                        elif int(dt + i * 2) % b["tack_period"] == 0:
                            b["tack"] *= -1
                        cog = (b["upwind_ang"] * b["tack"] + 360.0) % 360.0
                    elif mode == "downwind_m2" and dist > 48.0:
                        if corridor_x > 46.0:
                            b["tack"] = -1
                        elif corridor_x < -46.0:
                            b["tack"] = 1
                        elif int(dt + i * 2) % (b["tack_period"] + 2) == 0:
                            b["tack"] *= -1
                        cog = (180.0 - 18.0 * b["tack"]) % 360.0
                    else:
                        cog = brg
                    sog = b["spd"] * random.uniform(0.94, 1.07)
                    if b["stage"] == 0 and (b["lat"] >= start_lat or dist < 18.0):
                        b["started_ok"] = True
                        b["stage"] = 1
                    elif b["stage"] in (1, 2, 3, 4) and dist < 20.0:
                        if b["stage"] == 4:
                            b["m1_rounded"] = True
                            zone_order.append({"sail_number": b["sail"], "penalty_code": ""})
                        b["stage"] += 1
                    elif b["stage"] in (5, 6, 7, 8) and dist < 20.0:
                        if b["stage"] == 8:
                            b["m2_rounded"] = True
                        b["stage"] += 1
                if 0.0 < rem <= 15.0 and b["lat"] > start_lat and not b["rule30_pen"] and not b["ocs_return"]:
                    if cur_flag in ("P", "I"):
                        b["ocs_return"] = True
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
                cur_pt = (b["lat"], b["lon"])
                if not b["finished"] and rem <= 0.0 and b["started_ok"] and b["m1_rounded"] and b["m2_rounded"] and b["stage"] == len(waypoints) - 1:
                    crossed = lines_intersect(prev_pt, cur_pt, (float(frc["lat"]), float(frc["lon"])), (float(fpin["lat"]), float(fpin["lon"])))
                    fin_mid_lat = (float(frc["lat"]) + float(fpin["lat"])) / 2.0
                    fin_mid_lon = (float(frc["lon"]) + float(fpin["lon"])) / 2.0
                    d_fin = math.hypot((b["lat"] - fin_mid_lat) * 111132.0, (b["lon"] - fin_mid_lon) * 111320.0 * math.cos(math.radians(fin_mid_lat)))
                    if crossed or d_fin < 16.0:
                        b["finished"] = True
                        finish_order.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})
                        print("ФИНИШ:", len(finish_order), b["class"], b["sail"], b["helm"], b["rule30_pen"])
                payload = json.dumps({"type": "TELEMETRY", "sail_number": b["sail"], "helm_name": b["helm"], "boat_class": b["class"], "lat": round(b["lat"], 6), "lon": round(b["lon"], 6), "sog": round(sog, 2), "cog": round(cog, 1), "heel": round(12.0 * b["tack"], 1), "rudder": round(3.0 * b["tack"], 1), "battery": 98})
                try:
                    await wss[i].send(payload)
                except Exception:
                    wss[i] = await connect_boat(b["id"])
                    await wss[i].send(payload)
            if all(b["finished"] for b in boats):
                rid = get_race_id(reg_id, race_num)
                api(f"/api/races/{rid}/protocols/FINISH", "POST", {"rows": finish_order})
                if zone_order:
                    api(f"/api/races/{rid}/protocols/ZONE", "POST", {"rows": zone_order})
                if start_penalties:
                    api(f"/api/races/{rid}/protocols/START", "POST", {"rows": start_penalties})
                print(f"=== ВСЕ 20 ЯХТ ФИНИШИРОВАЛИ! Гонка #{race_num}/10 записана. Пауза 10 сек... ===")
                await asyncio.sleep(10.0)
                break
            await asyncio.sleep(0.75)
    api("/api/regatta/stop", "POST")
    print("=== СЕРИЯ ИЗ 10 ГОНОК ЗАВЕРШЕНА! ===", series_num)
async def main():
    series_num = 1
    while True:
        try:
            await run_series(series_num)
            series_num += 1
        except Exception as e:
            print("Перезапуск симуляции:", e)
            await asyncio.sleep(3.0)
asyncio.run(main())
