import os as _os, sys as _sys
_ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
if _ROOT not in _sys.path:
    _sys.path.insert(0, _ROOT)
import os, json, time, random, asyncio, urllib.request, websockets
from database import get_db, new_uuid, now_ms, safe_insert

BASE_HTTP, WS_BASE = "http://127.0.0.1:8000", "ws://127.0.0.1:8000/ws/racer"
MARKS = {
    "rc_boat": {"lat": 56.0890, "lon": 60.7310, "name": "Судно ГК", "round": "PORT"},
    "start_pin": {"lat": 56.0890, "lon": 60.7294, "name": "Старт. буй", "round": "PORT"},
    "mark_1": {"lat": 56.0912, "lon": 60.7302, "name": "Знак 1 (Верх)", "round": "PORT"},
    "mark_2": {"lat": 56.0894, "lon": 60.7302, "name": "Знак 2 (Ворота)", "round": "PORT"},
    "finish_rc": {"lat": 56.0908, "lon": 60.7312, "name": "Финиш ГК", "round": "PORT"},
    "finish_pin": {"lat": 56.0908, "lon": 60.7296, "name": "Финиш буй", "round": "PORT"},
}

def _post(path, payload):
    req = urllib.request.Request(BASE_HTTP + path, json.dumps(payload, ensure_ascii=False).encode("utf-8"), {"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r: return json.loads(r.read().decode("utf-8"))

def setup_december_regatta():
    conn = get_db()
    if os.environ.get("PARUS_SIM_RESET_DB") == "1":
        for t in ("race_protocols", "races", "entries", "regatta_classes", "regattas", "live_telemetry", "live_trail_history"):
            conn.execute(f"DELETE FROM {t}")
    else:
        for t in ("live_telemetry", "live_trail_history"):
            conn.execute(f"DELETE FROM {t}")
    conn.execute("UPDATE regatta_state SET marks_json=?, wind_dir_deg=0, wind_speed_kts=9.5, prep_flag='I', prep_duration_sec=30 WHERE id=1", (json.dumps(MARKS, ensure_ascii=False),))
    conn.commit(); conn.close()
    rid = int(_post("/api/v5/judge/create_regatta", {"pin_id": 1, "name": "Декабрьская регата (ORIGINAL)"})["regatta_id"])
    conn = get_db()
    conn.execute("DELETE FROM regatta_classes WHERE regatta_id=?", (rid,))
    cid = safe_insert(conn, "regatta_classes", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "name": "Луч", "boat_spec_key": "Луч"})
    crews = [(f"RUS {101+i}", f"Лучист-{i+1}") for i in range(10)]
    for s, h in crews:
        safe_insert(conn, "entries", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "class_id": cid, "sail_number": s, "helm_name": h, "coach_name": "Смирнов А.В.", "club_name": "СШОР Парус", "status": "APPROVED"})
    conn.commit(); conn.close()
    return rid, crews

async def run_simulation():
    await asyncio.sleep(1.0)
    rid, crews = setup_december_regatta()
    wpts = [(56.0888, 60.7302), (56.0890, 60.7302), (56.0913, 60.7300), (56.0913, 60.7304), (56.0893, 60.7304), (56.0893, 60.7300), (56.0909, 60.7303)]
    sockets = {f"Luch_{i+1}": await websockets.connect(f"{WS_BASE}/Luch_{i+1}") for i in range(len(crews))}
    for r_idx in range(1, 11):
        conn = get_db()
        race_id = safe_insert(conn, "races", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "name": f"Гонка #{r_idx}", "race_order": r_idx, "included": 1, "prep_flag": "I"})
        conn.execute("UPDATE regatta_state SET race_number=?, prep_flag='I' WHERE id=1", (r_idx,))
        conn.commit(); conn.close()
        _post("/api/race/command", {"action": "START_TIMER", "value": {"seconds": 30, "prep_flag": "I"}})
        speeds = [1.0 + random.uniform(-0.1, 0.15) for _ in crews]
        _wp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wind_config.json')
        _wc = json.load(open(_wp, encoding='utf-8')) if os.path.exists(_wp) else {'wind_dir_deg': 0.0, 'wind_speed_kts': 12.0}
        for step in range(1, 26):
            for idx, (s, h) in enumerate(crews):
                prog = min(1.0, (step / 25.0) * speeds[idx])
                sf = prog * (len(wpts) - 1); si = min(len(wpts) - 2, int(sf)); fr = sf - si
                lat = wpts[si][0] + (wpts[si+1][0] - wpts[si][0]) * fr
                lon = wpts[si][1] + (wpts[si+1][1] - wpts[si][1]) * fr + (idx - 4.5) * 0.00004
                await sockets[f"Luch_{idx+1}"].send(json.dumps({"type": "TELEMETRY", "sail_number": s, "helm_name": h, "boat_class": "Луч", "lat": lat, "lon": lon, "sog": round(max(2.0, float(_wc.get('wind_speed_kts', 12.0)) * 0.45 * speeds[idx]), 2), "cog": 0 if si<2 else 180, "battery": 98}))
            await asyncio.sleep(0.25)
        fin = [{"row_order": p+1, "sail_number": crews[i][0], "finish_time": time.strftime("%H:%M:%S")} for p, i in enumerate(sorted(range(len(crews)), key=lambda x: -speeds[x]))]
        _post(f"/api/races/{race_id}/protocols/FINISH", {"rows": fin})
        import coach_learning_engine as cle
        cle.record_post_race_learning("Ebobo", r_idx, [{"cid": f"OPTI_{101+i}", "sail": crews[i][0], "helm": crews[i][1], "coach_name": "Ebobo", "boat_class": "Луч", "sog_log": [round(4.6 * speeds[i], 2)], "heel_log": [10.5]} for i in range(len(crews))], 0.0, 0.0, 0.5)
        await asyncio.sleep(2.0)
    while True: await asyncio.sleep(10)

if __name__ == "__main__":
    asyncio.run(run_simulation())
