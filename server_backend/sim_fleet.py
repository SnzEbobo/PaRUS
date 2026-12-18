import os, json, time, math, random, asyncio, urllib.request
import websockets
from database import get_db, new_uuid, now_ms
import rules_class_specs as rcs

BASE_HTTP = "http://127.0.0.1:8000"
WS_BASE = "ws://127.0.0.1:8000/ws/racer"
OUT_DIR = "Results_All_Regata"
os.makedirs(OUT_DIR, exist_ok=True)
PREP_FLAGS = ["P", "I", "Z", "U", "BLACK"]

def _post(path, payload):
    req = urllib.request.Request(BASE_HTTP + path, json.dumps(payload, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as r: return json.loads(r.read().decode("utf-8"))

def _get(path):
    with urllib.request.urlopen(BASE_HTTP + path, timeout=10) as r: return json.loads(r.read().decode("utf-8"))

def _move_ll(lat, lon, brg, dist_m):
    rad = math.radians(brg)
    return (lat + (dist_m * math.cos(rad)) / 111132.0, lon + (dist_m * math.sin(rad)) / (111320.0 * math.cos(math.radians(lat))))

def _intersect(p1, p2, q1, q2):
    ccw = lambda a, b, c: (c[0] - a[0]) * (b[1] - a[1]) > (b[0] - a[0]) * (c[1] - a[1])
    return (ccw(p1, q1, q2) != ccw(p2, q1, q2)) and (ccw(p1, p2, q1) != ccw(p1, p2, q2))

def build_course(center_lat=56.0890, center_lon=60.7302, twd=0.0):
    rc_lat, rc_lon = _move_ll(center_lat, center_lon, (twd + 90) % 360, 20.0)
    sp_lat, sp_lon = _move_ll(center_lat, center_lon, (twd + 270) % 360, 20.0)
    m1_lat, m1_lon = _move_ll(center_lat, center_lon, twd, 160.0)
    m2_lat, m2_lon = _move_ll(center_lat, center_lon, (twd + 180) % 360, 35.0)
    fc_lat, fc_lon = _move_ll(center_lat, center_lon, (twd + 180) % 360, 60.0)
    frc_lat, frc_lon = _move_ll(fc_lat, fc_lon, (twd + 90) % 360, 18.0)
    fpin_lat, fpin_lon = _move_ll(fc_lat, fc_lon, (twd + 270) % 360, 18.0)
    return {
        "rc_boat": {"lat": round(rc_lat, 6), "lon": round(rc_lon, 6), "name": "Судно ГК", "round": "PORT"},
        "start_pin": {"lat": round(sp_lat, 6), "lon": round(sp_lon, 6), "name": "Старт. буй", "round": "PORT"},
        "mark_1": {"lat": round(m1_lat, 6), "lon": round(m1_lon, 6), "name": "Знак 1 (Верх)", "round": "PORT"},
        "mark_2": {"lat": round(m2_lat, 6), "lon": round(m2_lon, 6), "name": "Знак 2 (Нижний)", "round": "PORT"},
        "finish_rc": {"lat": round(frc_lat, 6), "lon": round(frc_lon, 6), "name": "Финиш ГК", "round": "PORT"},
        "finish_pin": {"lat": round(fpin_lat, 6), "lon": round(fpin_lon, 6), "name": "Финиш буй", "round": "PORT"},
    }

def setup_regatta():
    specs = rcs.load_all_class_specs()
    marks = build_course(56.0890, 60.7302, 0.0)
    conn = get_db()
    for tbl in ("race_protocols", "races", "entries", "regatta_classes", "regattas", "signal_logs", "protest_forms", "measurements", "rule42_flags", "live_telemetry", "live_trail_history"):
        conn.execute(f"DELETE FROM {tbl}")
    conn.execute("UPDATE regatta_state SET marks_json = ?, wind_dir_deg = 0, wind_speed_kts = 12.0, prep_flag = 'P', prep_duration_sec = 60 WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
    conn.commit(); conn.close()
    rid = int(_post("/api/v5/judge/create_regatta", {"pin_id": 1, "name": "Регата ППГ-25 (Эталон V3 + H5000)"})["regatta_id"])
    conn = get_db()
    conn.execute("UPDATE regatta_state SET active_regatta_id = ?, is_running = 1 WHERE id = 1", (rid,))
    conn.execute("DELETE FROM regatta_classes WHERE regatta_id = ?", (rid,))
    conn.execute("DELETE FROM races WHERE regatta_id = ?", (rid,))
    c = conn.cursor(); cls_map, fleet = {}, []
    for c_idx, (cname, sp) in enumerate(specs.items()):
        c.execute("INSERT INTO regatta_classes (sync_uuid, updated_at_ms, regatta_id, name, boat_spec_key) VALUES (?, ?, ?, ?, ?)", (new_uuid(), now_ms(), rid, cname, cname))
        cid = c.lastrowid; cls_map[cname] = cid
        for i in range(2):
            num = (c_idx + 1) * 100 + i + 1; sail = f"RUS {num}"; helm = f"Рулевой {sp['code']}-{i+1}"
            c.execute("INSERT INTO entries (sync_uuid, updated_at_ms, regatta_id, class_id, sail_number, yacht_name, helm_name, birth_date, rank_title, coach_name, club_name, region_rf, status) VALUES (?, ?, ?, ?, ?, ?, ?, '2012-05-12', '1ю', 'Тренер Синара', 'СШОР Парус', 'Челябинская обл.', 'APPROVED')", (new_uuid(), now_ms(), rid, cid, sail, "", helm))
            fleet.append({"cid": f"{sp['code']}_{num}", "sail": sail, "helm": helm, "cls": cname, "slot": i, "spec": sp})
    conn.commit(); conn.close()
    _post("/api/course/config", {"split_rc": True})
    return rid, cls_map, fleet, marks

async def run_simulation():
    await asyncio.sleep(0.8)
    rid, cls_map, fleet, marks = setup_regatta()
    sockets = {b["cid"]: await websockets.connect(f"{WS_BASE}/{b['cid']}", ping_interval=None) for b in fleet}
    PREP_SEC, DT = 60.0, 0.25
    for r_num in range(1, 11):
        p_flag = PREP_FLAGS[(r_num - 1) % len(PREP_FLAGS)]
        conn = get_db(); cur = conn.cursor()
        cur.execute("INSERT INTO races (sync_uuid, updated_at_ms, regatta_id, name, race_order, included, prep_flag) VALUES (?, ?, ?, ?, ?, 1, ?)", (new_uuid(), now_ms(), rid, f"Гонка #{r_num}", r_num, p_flag))
        race_id = cur.lastrowid
        conn.execute("UPDATE regatta_state SET race_number = ?, prep_flag = ?, prep_duration_sec = 60 WHERE id = 1", (r_num, p_flag))
        conn.commit(); conn.close()
        _post("/api/race/command", {"action": "RESET_RACE"})
        await asyncio.sleep(0.2)
        _post("/api/race/command", {"action": "START_TIMER", "value": {"seconds": 60, "prep_flag": p_flag}})
        st = _get("/api/race/state").get("race") or {}
        m_live = st.get("marks") or marks
        w_dir = float(st.get("wind_dir_deg") or 0.0)
        rc, sp = m_live.get("rc_boat", marks["rc_boat"]), m_live.get("start_pin", marks["start_pin"])
        boats = []
        for idx_b, b in enumerate(fleet):
            frac = 0.08 + 0.84 * (idx_b / max(1, len(fleet) - 1))
            s_lat = float(sp["lat"]) + (float(rc["lat"]) - float(sp["lat"])) * frac
            s_lon = float(sp["lon"]) + (float(rc["lon"]) - float(sp["lon"])) * frac
            lat0, lon0 = _move_ll(s_lat, s_lon, (w_dir + 180) % 360, 14.0 + b["slot"] * 5.0)
            boats.append(dict(b, lat=lat0, lon=lon0, stage=0, frac=frac, tack=1 if idx_b%2==0 else -1, spd_cur=min(10.5, float(b["spec"].get("base_kts", 5.5)))*random.uniform(0.96, 1.05), fin=False, m1_ok=False, m2_ok=False))
        finish_order, zone_order, step = [], [], 0
        while len(finish_order) < len(boats) and step < 2600:
            step += 1
            if step % 4 == 1:
                st = _get("/api/race/state").get("race") or {}
                m_live = st.get("marks") or m_live; w_dir = float(st.get("wind_dir_deg") or w_dir)
            rc, sp = m_live.get("rc_boat", marks["rc_boat"]), m_live.get("start_pin", marks["start_pin"])
            m1, m2 = m_live.get("mark_1", marks["mark_1"]), m_live.get("mark_2", marks["mark_2"])
            frc, fpin = m_live.get("finish_rc", marks["finish_rc"]), m_live.get("finish_pin", marks["finish_pin"])
            rem = PREP_SEC - step * DT
            for b in boats:
                prev_pt = (b["lat"], b["lon"])
                st_lat = float(sp["lat"]) + (float(rc["lat"]) - float(sp["lat"])) * b["frac"]
                st_lon = float(sp["lon"]) + (float(rc["lon"]) - float(sp["lon"])) * b["frac"]
                fin_lat = float(fpin["lat"]) + (float(frc["lat"]) - float(fpin["lat"])) * b["frac"]
                fin_lon = float(fpin["lon"]) + (float(frc["lon"]) - float(fpin["lon"])) * b["frac"]
                if rem > 0:
                    if step % 20 == 0: b["tack"] *= -1
                    hd = (12.0 + b["slot"] * 4.0) if rem > 12.0 else max(1.5, rem * 1.0)
                    t_lat, t_lon = _move_ll(st_lat, st_lon, (w_dir + 180) % 360, hd)
                    t_lat, t_lon = _move_ll(t_lat, t_lon, (w_dir + 90 * b["tack"]) % 360, 7.0)
                else:
                    wps = [(st_lat, st_lon), _move_ll(float(m1["lat"]), float(m1["lon"]), (w_dir+90)%360, 7.0), _move_ll(float(m1["lat"]), float(m1["lon"]), (w_dir+330)%360, 7.0), _move_ll(float(m2["lat"]), float(m2["lon"]), (w_dir+270)%360, 7.0), _move_ll(float(m2["lat"]), float(m2["lon"]), (w_dir+150)%360, 7.0), (fin_lat, fin_lon)]
                    t_lat, t_lon = wps[min(b["stage"], 5)]
                dl, dn = (t_lat - b["lat"]) * 111132.0, (t_lon - b["lon"]) * 111320.0 * math.cos(math.radians(b["lat"]))
                dist, brg = math.hypot(dl, dn), (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0
                if rem <= 0 and b["stage"] == 1 and dist > 26.0:
                    if step % 24 == 0: b["tack"] *= -1
                    cog = (w_dir + float(b["spec"].get("twa_up", 42.0)) * b["tack"] + 360.0) % 360.0
                else: cog = brg
                sm = 0.35 if b["fin"] else 1.0
                b["lat"], b["lon"] = _move_ll(b["lat"], b["lon"], cog, min(dist, b["spd_cur"]*0.5144*DT*sm) if dist > 1.0 else 0.3)
                if rem <= 0 and dist < 6.0 and b["stage"] < 5:
                    if b["stage"] == 2 and not b["m1_ok"]: b["m1_ok"] = True; zone_order.append({"sail_number": b["sail"], "penalty_code": ""})
                    if b["stage"] == 4: b["m2_ok"] = True
                    b["stage"] += 1
                if rem <= 0 and not b["fin"] and b["m1_ok"] and b["m2_ok"] and b["stage"] == 5:
                    if _intersect(prev_pt, (b["lat"], b["lon"]), (float(frc["lat"]), float(frc["lon"])), (float(fpin["lat"]), float(fpin["lon"]))) or dist < 6.0:
                        b["fin"] = True
                        finish_order.append({"row_order": len(finish_order)+1, "sail_number": b["sail"], "penalty_code": "", "finish_time": time.strftime("%H:%M:%S")})
                await sockets[b["cid"]].send(json.dumps({"type": "TELEMETRY", "sail_number": b["sail"], "helm_name": b["helm"], "boat_class": b["cls"], "lat": round(b["lat"], 6), "lon": round(b["lon"], 6), "sog": round(b["spd_cur"]*sm, 2), "cog": round(cog, 1), "heel": round(12.5*b["tack"], 1), "rudder": round(3.0*b["tack"], 1), "battery": 98}))
            await asyncio.sleep(DT)
        _post(f"/api/races/{race_id}/protocols/FINISH", {"rows": finish_order})
        if zone_order: _post(f"/api/races/{race_id}/protocols/ZONE", {"rows": zone_order})
        await asyncio.sleep(3.0)

if __name__ == "__main__": asyncio.run(run_simulation())
