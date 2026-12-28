import os as _os, sys as _sys
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)
import os, json, time, math, asyncio, urllib.request, statistics, websockets
from database import get_db, new_uuid, now_ms, safe_insert
import v5_coaches_db as vcd
import sailing_math_engine as sm
import wind_shadow as wsh
import coach_learning_engine as cle
from SIMULATION import fleet_ai as fai
from physics_telemetry_loop import build_full_telemetry_row

BASE_HTTP = os.environ.get("PARUS_BASE_HTTP", "http://127.0.0.1:8000")
WS_BASE = os.environ.get("PARUS_WS_BASE", "ws://127.0.0.1:8000/ws/racer")

def _post(path, payload):
    try:
        req = urllib.request.Request(BASE_HTTP + path, json.dumps(payload, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}

def _move_ll(lat, lon, brg, dist_m):
    rad = math.radians(brg)
    return (lat + (dist_m * math.cos(rad)) / 111132.0, lon + (dist_m * math.sin(rad)) / (111320.0 * math.cos(math.radians(lat))))

def _dist_brg(lat1, lon1, lat2, lon2):
    dl = (lat2 - lat1) * 111132.0
    dn = (lon2 - lon1) * 111320.0 * math.cos(math.radians((lat1 + lat2) / 2.0))
    return math.hypot(dl, dn), (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0

def calc_dynamic_heel(ws_now, twa_deg, weight_kg, tack_sign, prev_heel, gust_delta_kts, shift_deg):
    tws_ms = max(0.5, ws_now * 0.5144)
    sin_twa = max(0.18, abs(math.sin(math.radians(min(145.0, max(25.0, twa_deg))))))
    depower = max(0.42, min(1.0, 1.0 - max(0.0, ws_now - 8.5) * 0.045 - max(0.0, 32.0 - weight_kg) * 0.015))
    m_aero = 0.5 * 1.225 * (tws_ms ** 2) * 3.3 * 1.15 * 1.35 * sin_twa * depower
    rm_righting = (weight_kg * 0.62 + 35.0 * 0.24) * 9.81
    raw_deg = math.degrees(math.atan2(m_aero, max(75.0, rm_righting)))
    gust_spike = gust_delta_kts * (1.85 * (35.0 / max(20.0, weight_kg))) + abs(shift_deg) * 0.22
    target = max(2.0, min(16.5, raw_deg + gust_spike * 0.52)) * (1.0 if tack_sign >= 0 else -1.0)
    return round(prev_heel + (target - prev_heel) * 0.28, 1)

def _adiff(t, c):
    return ((t - c + 540.0) % 360.0) - 180.0

def _intersect(p1, p2, q1, q2):
    ccw = lambda a, b, c: (c[0] - a[0]) * (b[1] - a[1]) > (b[0] - a[0]) * (c[1] - a[1])
    return (ccw(p1, q1, q2) != ccw(p2, q1, q2)) and (ccw(p1, p2, q1) != ccw(p1, p2, q2))



def _safe_jload(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding='utf-8') as _f:
            _t = _f.read().strip()
            return json.loads(_t) if _t else default
    except Exception:
        return default

def _safe_jdump(path, obj, indent=None):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as _f:
        json.dump(obj, _f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)

_LAST_MARKS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "last_marks.json")
def read_live_course():
    conn = get_db()
    rs = conn.execute("SELECT marks_json, wind_dir_deg, wind_speed_kts FROM regatta_state WHERE id=1").fetchone()
    conn.close()
    raw = json.loads(rs["marks_json"]) if (rs and rs["marks_json"]) else {}
    saved = {}
    if os.path.exists(_LAST_MARKS_FILE):
        try:
            with open(_LAST_MARKS_FILE, encoding="utf-8") as _mf:
                _txt = _mf.read().strip()
                if _txt:
                    saved = json.loads(_txt)
        except Exception:
            saved = {}
    pick = lambda *ks: next((raw[k] for k in ks if isinstance(raw.get(k), dict) and raw[k].get("lat") and raw[k].get("lon")), None)
    cur = {"rc": pick("rc_boat", "rc") or saved.get("rc") or {"lat": 56.088736, "lon": 60.73066}, "sp": pick("start_pin", "pin") or saved.get("sp") or {"lat": 56.088727, "lon": 60.729962}, "m1": pick("mark_1", "m1") or saved.get("m1") or {"lat": 56.089526, "lon": 60.730222}, "m2": pick("mark_2", "m2") or saved.get("m2") or {"lat": 56.087467, "lon": 60.73018}}
    cur["frc"] = pick("finish_rc", "frc") or saved.get("frc") or {"lat": round(float(cur["rc"]["lat"]) + 0.00045, 6), "lon": float(cur["rc"]["lon"])}
    cur["fpin"] = pick("finish_pin", "fpin") or saved.get("fpin") or {"lat": round(float(cur["sp"]["lat"]) + 0.00045, 6), "lon": float(cur["sp"]["lon"])}
    _safe_jdump(_LAST_MARKS_FILE, cur)
    _wp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wind_config.json")
    _wc = _safe_jload(_wp, {})
    _wd = float(_wc["wind_dir_deg"]) if "wind_dir_deg" in _wc else float(rs["wind_dir_deg"] or 0.0)
    _ws = float(_wc["wind_speed_kts"]) if "wind_speed_kts" in _wc else float(rs["wind_speed_kts"] or 12.0)
    cur["_gust_pct"] = float(_wc.get("gust_pct", 15.0))
    cur["_shift_deg"] = float(_wc.get("shift_deg", 6.5))
    return cur, _wd, _ws

_BRAIN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fleet_brain.json")

def _compute_line_bias(m, wd):
    sp, rc = m.get("sp") or {}, m.get("rc") or {}
    if not sp.get("lat") or not rc.get("lat"):
        return 0.0, 0.0, 0.50
    dist_m, brg = _dist_brg(float(sp["lat"]), float(sp["lon"]), float(rc["lat"]), float(rc["lon"]))
    perp = (wd + 90.0) % 360.0
    bias_deg = _adiff(brg, perp)
    gain_m = round(dist_m * math.sin(math.radians(bias_deg)), 1)
    fav_frac = 0.16 if gain_m < -0.5 else (0.84 if gain_m > 0.5 else 0.50)
    return round(bias_deg, 1), gain_m, fav_frac

def _update_fleet_brain(boats, m, wd):
    brain = _safe_jload(_BRAIN_FILE, {})
    bdeg, bgain, bfrac = _compute_line_bias(m, wd)
    for bt in boats:
        ah = round(statistics.mean(bt["heel_log"]), 1) if bt.get("heel_log") else 10.0
        opt_twa = 45.0 if ah <= 12.5 else 46.5
        trim_k = 0.88 if ah > 12.5 else 1.0
        span = max(-0.26, min(0.26, (bfrac - 0.50) * 0.65))
        next_frac = max(0.10, min(0.90, round(0.50 + span + (int(bt["cid"].split("_")[-1]) - 105.5) * 0.045, 3)))
        brain[bt["cid"]] = {"sail": bt["sail"], "opt_twa": opt_twa, "heel_trim": trim_k, "start_frac": next_frac, "bias_deg": bdeg, "bias_m": bgain, "avg_heel": ah}
        bt["frac"] = next_frac
    _safe_jdump(_BRAIN_FILE, brain, indent=2)
    return brain

def _load_sim_cfg():
    cp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sim_config.json")
    d = {"boat_class": "Оптимист", "boats_count": 10, "races_count": 5, "prep_flag": "P", "age_min": 9, "age_max": 14, "coach": "Ebobo"}
    if os.path.exists(cp):
        d.update(_safe_jload(cp, {}))
    return d

def setup_opti_regatta():
    import sqlite3, glob
    for _db in glob.glob("*.db"):
        _c = sqlite3.connect(_db)
        _row = _c.execute("SELECT id FROM regattas ORDER BY id DESC LIMIT 1").fetchone()
        _c.close()
        if _row and False:
            return _row[0], []
    vcd.init_coaches_tables()
    conn = get_db()
    if os.environ.get("PARUS_SIM_RESET_DB") == "1":
        for t in ("race_protocols", "races", "entries", "regatta_classes", "regattas", "live_telemetry", "live_trail_history"):
            conn.execute(f"DELETE FROM {t}")
    else:
        for t in ("live_telemetry", "live_trail_history"):
            try:
                conn.execute(f"DELETE FROM {t}")
            except Exception:
                pass
    conn.commit(); conn.close()
    rid = int(_post("/api/v5/judge/create_regatta", {"pin_id": 1, "name": 'Новая регата Симуляция "*"'}).get("regatta_id") or 1)
    conn = get_db()
    conn.execute("UPDATE regatta_state SET active_regatta_id=? WHERE id=1", (rid,))
    conn.execute("DELETE FROM regatta_classes WHERE regatta_id=?", (rid,))
    conn.execute("DELETE FROM races WHERE regatta_id=?", (rid,))
    cid = safe_insert(conn, "regatta_classes", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "name": _load_sim_cfg()["boat_class"], "boat_spec_key": _load_sim_cfg()["boat_class"]})
    fleet = []
    _sc = _load_sim_cfg()
    for i in range(max(2, min(30, int(_sc['boats_count'])))):
        num = 101 + i; sail = f"RUS {num}"
        coach = vcd.COACHES_ROSTER["coach_1"] if i < 5 else vcd.COACHES_ROSTER["coach_2"]
        helm = vcd.ATHLETE_NAMES.get(sail) or f"Оптимист-{i+1}"
        safe_insert(conn, "entries", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "class_id": cid, "sail_number": sail, "yacht_name": "H5000", "helm_name": helm, "birth_year": str(2017 - (i % 5)), "rank_title": "1 юн.", "vfps_id": f"VFPS-{num}", "insurance_info": "Полис-2026", "rusada_ok": "OK", "coach_name": _sc["coach"], "club_name": "Неутомимые (г. Далекий, УРФО)", "region_rf": "УРФО", "status": "APPROVED"})
        fleet.append({"cid": f"OPTI_{num}", "sail": sail, "helm": helm, "coach_id": "Ebobo", "coach_name": _sc["coach"], "weight_kg": round(20.0 + 30.0 * i / 9.0, 1), "heel_cur": 8.0, "skill": 0.94 + 0.013 * i})
    conn.execute("UPDATE entries SET division='Младшие девочки' WHERE regatta_id=? AND sail_number IN ('RUS 107', 'RUS 105')", (rid,))
    conn.commit(); conn.close()
    _rp = os.path.abspath(os.path.join(_ROOT, "..", "trener_Docs", "Ebobo", "roster.json"))
    if os.path.exists(_rp):
        _wmap = {a["sail_number"]: float(a.get("weight_kg") or 35.0) for a in json.load(open(_rp, encoding="utf-8")).get("athletes", [])}
        for _fl in fleet:
            if _fl["sail"] in _wmap:
                _fl["weight_kg"] = _wmap[_fl["sail"]]
    if os.path.exists(_BRAIN_FILE):
        _old_b = _safe_jload(_BRAIN_FILE, {})
        for _fl in fleet:
            if _fl["cid"] in _old_b and isinstance(_old_b[_fl["cid"]], dict):
                _fl["advice"] = _old_b[_fl["cid"]]
                _fl["frac"] = float(_old_b[_fl["cid"]].get("start_frac", 0.5))
    fleet = cle.apply_experience_to_fleet(fleet, _load_sim_cfg()['coach'])
    return rid, fleet


_last_timer_ts = 0.0

SIM_DIR = os.path.dirname(os.path.abspath(__file__))

async def run_simulation():
    global _last_timer_ts
    await asyncio.sleep(0.8)
    _pol = sm.build_polar_from_logs(())
    while True:
        rid, fleet = setup_opti_regatta()
        if not fleet:
            await asyncio.sleep(2.0)
            continue
        sockets = {}
        for _b in fleet:
            try:
                sockets[_b['cid']] = await websockets.connect(f"{WS_BASE}/{_b['cid']}", ping_interval=None)
            except Exception:
                sockets[_b['cid']] = None
        for r_num in range(1, max(1, min(15, int(_load_sim_cfg()['races_count']))) + 1):
            conn = get_db()
            race_id = safe_insert(conn, "races", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "name": f"Гонка #{r_num}", "race_order": r_num, "included": 1, "prep_flag": _load_sim_cfg()["prep_flag"]})
            conn.execute("UPDATE regatta_state SET race_number=?, prep_flag=?, prep_duration_sec=20 WHERE id=1", (r_num, _load_sim_cfg()["prep_flag"]))
            conn.commit(); conn.close()
            if time.time() - _last_timer_ts > 120.0:
                _last_timer_ts = time.time()
                _post("/api/race/command", {"action": "START_TIMER", "value": {"seconds": 20, "prep_flag": _load_sim_cfg()["prep_flag"]}})
            m, wd, ws = read_live_course()
            boats = [dict(b, lat=_move_ll(float(m["sp"]["lat"]) + (float(m["rc"]["lat"]) - float(m["sp"]["lat"])) * (0.12 + 0.76 * (i / 9.0)), float(m["sp"]["lon"]) + (float(m["rc"]["lon"]) - float(m["sp"]["lon"])) * (0.12 + 0.76 * (i / 9.0)), (wd + 180) % 360, 13.0 + (i % 3) * 2.5)[0], lon=_move_ll(float(m["sp"]["lat"]) + (float(m["rc"]["lat"]) - float(m["sp"]["lat"])) * (0.12 + 0.76 * (i / 9.0)), float(m["sp"]["lon"]) + (float(m["rc"]["lon"]) - float(m["sp"]["lon"])) * (0.12 + 0.76 * (i / 9.0)), (wd + 180) % 360, 13.0 + (i % 3) * 2.5)[1], hdg=(wd + 88.0) % 360.0, sog=1.1, frac=float(b.get('frac', 0.12 + 0.76 * (i / 9.0))), stage="PRESTART", tack=1 if i % 2 == 0 else -1, tcd=1.5, fin=False, m1_ok=False, sail_mode="EASED", sog_log=[], heel_log=[]) for i, b in enumerate(fleet)]
            fin_rows, zone_rows, elapsed, dt, first_fin_t, all_fin_t = [], [], 0.0, 0.2, None, None
            wd_base, ws_base, gust_d, shift_d = wd, ws, 0.0, 0.0
            while (not os.path.exists(os.path.join(SIM_DIR, 'stop.flag'))) and elapsed < 420.0 and not ((first_fin_t is not None and elapsed - first_fin_t >= 60.0) or (all_fin_t is not None and elapsed - all_fin_t >= 10.0)):
                elapsed += dt
                if int(elapsed * 2) % 2 == 0: m, wd_base, ws_base = read_live_course()
                gust_d = ws_base * (float(m.get('_gust_pct', 15.0)) / 100.0) * (0.65 * math.sin(elapsed * 0.27) + 0.35 * math.cos(elapsed * 0.71))
                shift_d = float(m.get('_shift_deg', 6.5)) * math.sin(elapsed * 0.14 + 0.8) + 2.0 * math.cos(elapsed * 0.43)
                ws = round(max(2.0, min(26.0, ws_base + gust_d)), 2); wd = (wd_base + shift_d) % 360.0
                for b in boats:
                    prev = (b["lat"], b["lon"]); b["tcd"] = max(0.0, b["tcd"] - dt)
                    st_la = float(m["sp"]["lat"]) + (float(m["rc"]["lat"]) - float(m["sp"]["lat"])) * b["frac"]
                    st_lo = float(m["sp"]["lon"]) + (float(m["rc"]["lon"]) - float(m["sp"]["lon"])) * b["frac"]
                    if elapsed < 20.0:
                        rem = 20.0 - elapsed
                        b["sail_mode"] = "BACKING" if (rem > 14.5 and b["cid"] in ("OPTI_101", "OPTI_104")) else ("EASED" if rem > 10.5 else ("IRONS" if rem > 5.5 else "TRIMMED"))
                        dcog = (wd + (14.0 if b["sail_mode"] == "BACKING" else (86.0 if b["sail_mode"] == "EASED" else 5.0))) % 360.0 if rem > 5.5 else (wd + (42.0 if b["tack"] == 1 else -42.0)) % 360.0
                    else:
                        if b["stage"] == "PRESTART": b["ocs"] = b["lat"] > st_la; b["stage"], b["sail_mode"] = "LEG1_BEAT", "TRIMMED"
                        m1a, m1o = float(m["m1"]["lat"]), float(m["m1"]["lon"])
                        m2a, m2o = float(m["m2"]["lat"]), float(m["m2"]["lon"])
                        wp_map = {
                            "LEG1_BEAT": _move_ll(m1a, m1o, (wd + 95) % 360, 6.0),
                            "LEG1_TOP": _move_ll(m1a, m1o, wd % 360, 5.5),
                            "LEG1_ROUND": _move_ll(m1a, m1o, (wd + 245) % 360, 6.5),
                            "LEG2_RUN": _move_ll(m2a, m2o, (wd + 265) % 360, 6.0),
                            "LEG2_BOT": _move_ll(m2a, m2o, (wd + 180) % 360, 5.5),
                            "LEG2_ROUND": _move_ll(m2a, m2o, (wd + 65) % 360, 6.5),
                        }
                        tlat, tlon = wp_map.get(b["stage"], (float(m["fpin"]["lat"]) + (float(m["frc"]["lat"]) - float(m["fpin"]["lat"])) * b["frac"], float(m["fpin"]["lon"]) + (float(m["frc"]["lon"]) - float(m["fpin"]["lon"])) * b["frac"]))
                        dist, brg = _dist_brg(b["lat"], b["lon"], tlat, tlon); aw = _adiff(brg, wd)
                        if b["stage"] in ("LEG1_BEAT", "LEG3_FINISH") and abs(aw) < 45.0 and dist > 9.0:
                            _ll = sm.compute_laylines_and_intersection(b["lat"], b["lon"], b["hdg"], max(0.5, abs(b["sog"])), tlat, tlon, wd, 45.0, "UPWIND")
                            _hit = _ll.get("hit_stbd") if b["tack"] == 1 else _ll.get("hit_port")
                            _at_ll = bool(_hit and float(_hit.get("dist_to_layline_m") or 99.0) <= 4.0)
                            _is_header = (shift_d * b["tack"]) < -float((b.get("advice") or {}).get("header_sens_deg", 3.2))
                            if b["tcd"] <= 0.0 and (_at_ll or _is_header or (b["tack"] == 1 and aw < -15.0) or (b["tack"] == -1 and aw > 15.0)):
                                b["tack"] *= -1; b["tcd"] = 18.0
                            _btwa = float((b.get("advice") or {}).get("opt_twa", 45.0))
                            dcog = (wd + _btwa * b["tack"] + 360.0) % 360.0
                        elif b["stage"] == "LEG2_RUN" and abs(aw) > 158.0 and dist > 9.0:
                            if b["tcd"] <= 0.0 and ((b["tack"] == 1 and aw > 0) or (b["tack"] == -1 and aw < 0)): b["tack"] *= -1; b["tcd"] = 18.0
                            dcog = (wd + 155.0 * b["tack"] + 360.0) % 360.0
                        else: dcog = brg
                        if dist < 7.5 and not b["fin"]:
                            if b["stage"] == "LEG1_BEAT" and not b["m1_ok"]: b["m1_ok"] = True; zone_rows.append({"sail_number": b["sail"], "penalty_code": ""})
                            if b["stage"] == "LEG2_RUN" and not b.get("m2_ok"): b["m2_ok"] = True; zone_rows.append({"sail_number": b["sail"], "penalty_code": ""})
                            b["stage"] = {"LEG1_BEAT": "LEG1_TOP", "LEG1_TOP": "LEG1_ROUND", "LEG1_ROUND": "LEG2_RUN", "LEG2_RUN": "LEG2_BOT", "LEG2_BOT": "LEG2_ROUND", "LEG2_ROUND": "LEG3_FINISH"}.get(b["stage"], b["stage"])
                    _sep_turn = 0.0
                    for _o in boats:
                        if elapsed > 30.0 and not b["fin"] and _o["cid"] != b["cid"] and _dist_brg(b["lat"], b["lon"], _o["lat"], _o["lon"])[0] < 2.2:
                            _sep_turn = 8.0 if _adiff(_dist_brg(b["lat"], b["lon"], _o["lat"], _o["lon"])[1], dcog) <= 0 else -8.0
                            break
                    dcog = (dcog + _sep_turn) % 360.0
                    max_t = 18.0 * dt if b["stage"] in ("LEG1_BEAT", "LEG3_FINISH") else 14.0 * dt
                    turn = max(-max_t, min(max_t, _adiff(dcog, b["hdg"]))); b["hdg"] = (b["hdg"] + turn + 360.0) % 360.0
                    twa_s = _adiff(b["hdg"], wd); twa = abs(twa_s); ws_eff = min(26.0, max(2.0, ws)); v_hull = 2.43 * math.sqrt(2.31); sa_disp = 3.3 / ((35.0 + 42.0) / 1000.0) ** (2.0 / 3.0); loc_gust = 1.0 + 0.14 * math.sin((b["lat"] - float(m["sp"]["lat"])) * 18000.0 + elapsed * 0.23) * math.cos((b["lon"] - float(m["sp"]["lon"])) * 14000.0 - elapsed * 0.19)
                    _bs_cls = getattr(wsh, "BoatState", None)
                    if _bs_cls is None:
                        import types as _types
                        _bs_cls = lambda bid, bc, px, py, vx, vy, tk: _types.SimpleNamespace(boat_id=bid, boat_class=bc, x=px, y=py, vx=vx, vy=vy, tack=tk)
                    try:
                        _fstates = [_bs_cls(x["cid"], "optimist", (x["lon"] - float(m["sp"]["lon"])) * 62000.0, (x["lat"] - float(m["sp"]["lat"])) * 111132.0, x["sog"] * 0.5144 * math.sin(math.radians(x["hdg"])), x["sog"] * 0.5144 * math.cos(math.radians(x["hdg"])), x["tack"]) for x in boats]
                        _me = next(fs for fs in _fstates if fs.boat_id == b["cid"])
                        _sh_map = wsh.evaluate_wind_shadow(boats, twd_deg=wd, tws_kts=ws_eff); _eta = float((_sh_map.get(b["cid"]) or {}).get("eta_shadow", 1.0)); _bw = 0.0
                    except Exception:
                        _eta, _bw = 1.0, 0.0
                    base_v = sm.bilinear_polar_speed(ws_eff * loc_gust, max(35.0, min(175.0, twa + _bw * 0.4)), _pol["tws_grid"], _pol["twa_grid"], _pol["speed_matrix"]) * 1.05 * b["skill"] * max(0.55, _eta)
                    tv = -0.45 if b["sail_mode"] == "BACKING" else ((0.25 if b["sail_mode"] == "IRONS" else 0.55) if (b["sail_mode"] == "IRONS" or (twa < 28.0 and not b["fin"])) else (base_v * 0.38 if b["sail_mode"] == "EASED" else base_v * (0.82 if twa < 50.0 else (1.02 if twa < 115.0 else 0.90)) * max(0.68, 1.0 - abs(turn) * float((b.get("advice") or {}).get("tack_loss_k", 0.025)))))
                    b["sog"] += ((1.2 if b["fin"] else tv) - b["sog"]) * (0.16 if tv > b["sog"] else 0.24); lw_deg = round(max(0.8, min(9.5, (9.5 * abs(b.get("heel_cur", 8.0))) / max(1.6, abs(b["sog"]) ** 2))) if twa < 95.0 else 0.9, 1)
                    cog = (b["hdg"] + math.copysign(lw_deg, b["tack"])) % 360.0
                    b["lat"], b["lon"] = _move_ll(b["lat"], b["lon"], cog if b["sog"] >= 0 else (b["hdg"] + 180.0) % 360.0, abs(b["sog"]) * 0.5144 * dt)
                    if not b["fin"] and b["stage"] == "LEG3_FINISH" and b.get("m1_ok") and b.get("m2_ok") and _intersect(prev, (b["lat"], b["lon"]), (float(m["frc"]["lat"]), float(m["frc"]["lon"])), (float(m["fpin"]["lat"]), float(m["fpin"]["lon"]))):
                        b["fin"], b["stage"] = True, "FINISHED"; pcode_fin = "OCS" if b.get("ocs") else ("" if (b.get("m1_ok") and b.get("m2_ok")) else "NSC")
                        fin_rows.append({"row_order": len(fin_rows) + 1, "sail_number": b["sail"], "penalty_code": pcode_fin, "finish_time": time.strftime("%H:%M:%S")})
                        if first_fin_t is None: first_fin_t = elapsed
                        if len(fin_rows) == len(boats): all_fin_t = elapsed
                    b["heel_cur"] = calc_dynamic_heel(ws, twa, b.get("weight_kg", 35.0), b["tack"], b.get("heel_cur", 8.0), gust_d, shift_d)
                    if elapsed >= 20.0 and not b["fin"]:
                        b["sog_log"].append(abs(b["sog"]))
                        b["heel_log"].append(abs(calc_dynamic_heel(ws, twa, b.get("weight_kg", 35.0), b["tack"], b.get("heel_cur", 8.0), gust_d, shift_d)))
                    wx, wy = ws * math.cos(math.radians(twa_s)) + max(0.0, b["sog"]), ws * math.sin(math.radians(twa_s))
                    pkt = {"type": "TELEMETRY", "race": r_num, "stage": b["stage"], "sail_mode": b["sail_mode"], "sail_number": b["sail"], "helm_name": b["helm"], "boat_class": _load_sim_cfg()["boat_class"], "lat": round(b["lat"], 6), "lon": round(b["lon"], 6), "sog": round(b["sog"], 2), "bs": round(b["sog"], 2), "cog": round(cog, 1), "hdg": round(b["hdg"], 1), "aws": round(math.hypot(wx, wy), 2), "awa": round(math.degrees(math.atan2(wy, wx)), 1), "tws": round(ws, 1), "twa": round(twa_s, 1), "twd": round(wd, 1), "vmg": round(b["sog"] * math.cos(math.radians(twa)), 2), "heel": round(calc_dynamic_heel(ws, twa, b.get("weight_kg", 35.0), b["tack"], b.get("heel_cur", 8.0), gust_d, shift_d), 1), "rudder": round(turn, 1), "leeway_deg": lw_deg, "polar_pct": round(min(105.0, abs(b["sog"]) / max(0.5, base_v) * 100.0), 1), "hr_bpm": int(max(96, min(202, round(102 + (ws * 0.5144) * (1.0 + abs(b.get("heel_cur", 8.0)) / 18.0) * (35.0 / max(20.0, float(b.get("weight_kg", 35.0)))) * 2.1 + abs(turn) * 0.85)))), "battery": 98}
                    if b["cid"] == "OPTI_101" and int(elapsed * 2) % 2 == 0: fai.log_opti101_row(pkt)
                    try:
                        if sockets.get(b['cid']) is None:
                            sockets[b['cid']] = await websockets.connect(f"{WS_BASE}/{b['cid']}", ping_interval=None)
                        await asyncio.wait_for(sockets[b['cid']].send(json.dumps(pkt, ensure_ascii=False)), timeout=1.0)
                    except Exception:
                        try:
                            sockets[b["cid"]] = await websockets.connect(f"{WS_BASE}/{b['cid']}", ping_interval=None)
                        except Exception:
                            pass
                await asyncio.sleep(dt)

            _post(f"/api/races/{race_id}/protocols/START", {"rows": [{"row_order": idx + 1, "sail_number": bt["sail"], "penalty_code": "OCS" if bt.get("ocs") else ""} for idx, bt in enumerate(boats)]})
            _post(f"/api/races/{race_id}/protocols/ZONE", {"rows": zone_rows}); _post(f"/api/races/{race_id}/protocols/FINISH", {"rows": fin_rows})
            c_log = get_db()
            for bt in boats:
                avg_s = round(statistics.mean(bt["sog_log"]), 2) if bt["sog_log"] else 3.8
                _ah = round(statistics.mean(bt["heel_log"]), 1) if bt.get("heel_log") else 10.0
                _ph = build_full_telemetry_row(bt["sail"], _load_sim_cfg()["boat_class"], avg_s, _ah, tws_kts=ws_base, gust_pct=float(m.get("_gust_pct", 15.0)), shift_deg=float(m.get("_shift_deg", 6.5)))
                safe_insert(c_log, "coach_telemetry_logs", {"race_num": r_num, "sail_number": bt["sail"], "coach_id": bt["coach_id"], "athlete_name": bt["helm"], "avg_sog": avg_s, "max_sog": _ph["max_sog"], "avg_vmg": round(max(0.0, (float(round(avg_s) * float(locals().get("_eta", 1.0))) * math.cos(math.radians(max(5.0, abs(float(locals().get("twa", 44.0))) - min(12.0, 12.0 * abs(float(locals().get("avg_heel", 10.0))) / max(1.0, float(round(avg_s) ** 2))))) + float(locals().get("current_vmg_kts", 0.0)))), 2), 2), "avg_heel": _ah, "heel_std": round(statistics.pstdev(bt["heel_log"]), 2) if len(bt.get("heel_log", [])) > 1 else 1.2, "avg_rudder": round(max(1.2, min(9.5, 1.6 + 0.11 * _ah + 0.18 * (statistics.pstdev(bt["heel_log"]) if len(bt.get("heel_log", [])) > 1 else 1.2))), 1), "tacks_count": _ph["tacks_count"], "avg_tack_loss_m": float(_ph.get("avg_tack_loss_m", 1.6)), "avg_hr": _ph["avg_hr"], "max_hr": _ph["max_hr"], "avg_power_w": _ph["avg_power_w"], "stamina_end_pct": _ph["stamina_end_pct"], "pumping_count": _ph["pumping_count"], "sail_camber_pct": _ph["sail_camber_pct"], "sail_twist_deg": _ph["sail_twist_deg"], "compact_track_json": json.dumps([round(float((bt.get("heel_log") or [10.0])[min(len(bt.get("heel_log") or [10.0]) - 1, int(i * len(bt.get("heel_log") or [10.0]) / 25))]), 1) for i in range(25)])})
            c_log.commit(); c_log.close()
            _br = _update_fleet_brain(boats, m, wd)
            _bdeg, _bgain, _bfrac = _compute_line_bias(m, wd)
            cle.record_post_race_learning(_load_sim_cfg()["coach"], r_num, boats, _bdeg, _bgain, _bfrac)
            for _f in fleet:
                if _f["cid"] in _br:
                    _f["advice"] = _br[_f["cid"]]
                    _f["frac"] = _br[_f["cid"]]["start_frac"]
        _rep_p = os.path.join(SIM_DIR, f'regatta_{rid}_summary.json')
        _safe_jdump(_rep_p, {'regatta_id': rid, 'races_completed': 5, 'status': 'CLOSED', 'closed_at': time.strftime('%Y-%m-%d %H:%M:%S')}, indent=2)
        _post('/api/race/command', {'action': 'CLOSE_REGATTA', 'value': {'regatta_id': rid, 'races': 5}})
        for ws_c in sockets.values():
            try: await ws_c.close()
            except Exception: pass

if __name__ == "__main__":
    asyncio.run(run_simulation())

