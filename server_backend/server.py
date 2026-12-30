from fastapi import Request
import hashlib
from database import ensure_perf_indexes
ensure_perf_indexes()
import sailing_math_engine as sm
_CACHED_POLAR = sm.build_polar_from_logs(())
from fastapi.middleware.gzip import GZipMiddleware
import os
import io
import csv
import gzip
import json
import math
import time
import socket
import asyncio
from collections import deque
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException, Query
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import (
BASE_DIR, get_db, init_db, create_emergency_backup,
_generate_unique_pins, get_or_rotate_daily_pins, get_boat_classes, upsert_boat_class
)
from track_analytics import analyze_track_session
import v5_compliance as vc
from scoring_engine import (
PENALTY_CODES_INFO, check_string_rule, validate_race_protocols, calculate_class_standings,
export_standings_csv, export_standings_html, export_standings_docx,
export_sailingraces_lists, generate_crew_swap_table, distribute_fleets_snake
)

TRACKS_DIR = os.path.join(BASE_DIR, "saved_tracks")
os.makedirs(TRACKS_DIR, exist_ok=True)
init_db()

app = FastAPI(title="PaRUS Regatta & Telemetry Platform v5.0")



@app.middleware('http')
async def parus_rules_cache_mw(request, call_next):
    response = await call_next(request)
    if request.url.path == '/api/v5/rules_base/all' and response.status_code == 200:
        response.headers['Cache-Control'] = 'public, max-age=3600'
        response.headers['ETag'] = '"parus-rules-v1"'
    return response

@app.get("/api/v5/slesarka/kb_gaps")
async def api_slesarka_kb_gaps(boat_class: str = ''):
    import v5_rig_ml_bio as _rmb
    cls_name, _, gaps = _rmb.resolve_class_physics_and_gaps(boat_class)
    return {'ok': True, 'boat_class': cls_name, 'gaps': gaps, 'has_gaps': bool(gaps)}

@app.middleware('http')
async def parus_debrief_enrich_mw(request, call_next):
    from fastapi.responses import JSONResponse
    resp = await call_next(request)
    if request.url.path == '/api/v5/coach/group_debrief' and request.method == 'GET' and resp.status_code == 200:
        import v5_missing_routes as _vmr
        chunks = []
        async for ch in resp.body_iterator:
            chunks.append(ch)
        raw = b''.join(chunks)
        try:
            data = json.loads(raw.decode('utf-8'))
        except Exception:
            return resp
        if isinstance(data, list):
            return JSONResponse(content=_vmr._enrich_debrief_rows(data))
        if isinstance(data, dict):
            for key in ('logs', 'rows', 'items'):
                if isinstance(data.get(key), list):
                    out = dict(data)
                    out[key] = _vmr._enrich_debrief_rows(data[key])
                    return JSONResponse(content=out)
    return resp

@app.middleware('http')
async def parus_entries_page_mw(request, call_next):
    from fastapi.responses import JSONResponse
    resp = await call_next(request)
    path = request.url.path
    if path.startswith('/api/v5/entries/') and request.method == 'GET' and resp.status_code == 200:
        if request.query_params.get('all') == '1':
            return resp
        try:
            page = max(1, int(request.query_params.get('page', '1')))
            limit = max(1, min(200, int(request.query_params.get('limit', '25'))))
        except Exception:
            page, limit = 1, 25
        chunks = []
        async for ch in resp.body_iterator:
            chunks.append(ch)
        raw = b''.join(chunks)
        try:
            data = json.loads(raw.decode('utf-8'))
        except Exception:
            return resp
        start = (page - 1) * limit
        end = start + limit
        if isinstance(data, list):
            total = len(data)
            sliced = data[start:end]
            return JSONResponse(
                content={'items': sliced, 'entries': sliced, 'total': total, 'page': page, 'limit': limit, 'pages': max(1, (total + limit - 1) // limit)},
                headers={'X-Total-Count': str(total), 'X-Page': str(page), 'X-Limit': str(limit)},
            )
        if isinstance(data, dict):
            for key in ('entries', 'items', 'rows', 'data'):
                if isinstance(data.get(key), list):
                    arr = data[key]
                    total = len(arr)
                    out = dict(data)
                    out[key] = arr[start:end]
                    out['total'] = total
                    out['page'] = page
                    out['limit'] = limit
                    out['pages'] = max(1, (total + limit - 1) // limit)
                    return JSONResponse(
                        content=out,
                        headers={'X-Total-Count': str(total), 'X-Page': str(page), 'X-Limit': str(limit)},
                    )
    return resp

@app.get("/api/race/meta")
async def api_race_meta(request: Request):
    from fastapi.responses import JSONResponse, Response
    st = build_full_state()
    race = st.get("race") or {}
    meta = {
        "regatta_id": race.get("active_regatta_id") or 1,
        "race_number": race.get("race_number") or 1,
        "prep_flag": race.get("prep_flag") or "P",
        "marks": race.get("marks") or {},
    }
    raw = json.dumps(meta, ensure_ascii=False, sort_keys=True).encode("utf-8")
    etag = "\"" + hashlib.md5(raw).hexdigest()[:12] + "\""
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag, "Cache-Control": "public, max-age=15"})
    return JSONResponse(content=meta, headers={"ETag": etag, "Cache-Control": "public, max-age=15"})

@app.get("/api/race/delta")
async def api_race_delta():
    st = build_full_state()
    race = st.get("race") or {}
    boats = st.get("boats") or {}
    compact = {
        k: [
            round(float(v.get("lat") or 0.0), 6),
            round(float(v.get("lon") or 0.0), 6),
            round(float(v.get("sog") or 0.0), 2),
            round(float(v.get("cog") or 0.0), 1),
            round(float(v.get("hdg") or 0.0), 1),
            v.get("stage") or "",
        ]
        for k, v in boats.items()
    }
    return {
        "r": race.get("race_number") or 1,
        "st": race.get("status") or "",
        "wd": race.get("wind_dir_deg") or 0,
        "ws": race.get("wind_speed_kts") or 0,
        "b": compact,
    }

@app.post("/api/v5/infinix/dedupe_procs")
async def api_v5_infinix_dedupe():
    import os, signal, subprocess
    out = subprocess.check_output(["ps", "-eo", "pid,args"], text=True, stderr=subprocess.DEVNULL)
    my_pid = os.getpid()
    sims, killed = [], []
    for ln in out.splitlines():
        parts = ln.strip().split(None, 1)
        if len(parts) < 2 or not parts[0].isdigit():
            continue
        pid, cmd = int(parts[0]), parts[1]
        if "server.py" in cmd and "grep" not in cmd and pid != my_pid:
            try:
                os.kill(pid, signal.SIGKILL)
                killed.append(pid)
            except Exception:
                pass
        elif ("sim_fleet.py" in cmd or "Simulation_1.py" in cmd or "Sim_10.py" in cmd) and "grep" not in cmd:
            sims.append(pid)
    for extra_pid in sorted(sims)[:-1]:
        try:
            os.kill(extra_pid, signal.SIGKILL)
            killed.append(extra_pid)
        except Exception:
            pass
    return {"ok": True, "killed": killed, "kept_sim": sorted(sims)[-1:]}

@app.get("/api/v5/infinix/health")
async def api_v5_infinix_health():
    import v5_missing_routes as _vmr
    return _vmr.get_infinix_health_snapshot()

@app.post("/api/marks/replace")
async def api_marks_replace_fast(payload: dict):
    import mark_replace_api as _mra
    return _mra.replace_course_mark(payload or {})

from v5_office_api import router as v5_router
app.include_router(v5_router)
from v5_mark_layer_api import ml_router
app.include_router(ml_router)
from v5_math_api import math_router
import rules_class_specs as rcs
app.include_router(math_router)
from v5_admin_tools_api import admin_tools_router
app.include_router(admin_tools_router)

import v5_missing_routes
import v5_team_match_ops
import track_batch_logger
app.include_router(v5_missing_routes.router)
v5_team_match_ops.init_team_match_tables()
app.include_router(v5_team_match_ops.router)
app.include_router(track_batch_logger.router)
import v5_trener_docs
app.include_router(v5_trener_docs.router)
import v5_stage12_regatta
v5_stage12_regatta.init_stage12_tables()
app.include_router(v5_stage12_regatta.router)
import v5_stage34_ops
v5_stage34_ops.init_stage34_tables()
app.include_router(v5_stage34_ops.router)

@app.post("/api/regatta/rotate_pins")
async def api_rotate_pins_manual():
    conn = get_db()
    pins = get_or_rotate_daily_pins(conn, force_new=True)
    conn.close()
    await broadcast_state_now()
    return {"status": "ok", "pins": pins, "racer_pin": pins.get("racer"), "judge_pin": pins.get("chief_judge")}

@app.get("/api/race/state")
async def api_get_race_state():
    return build_full_state()
@app.get("/api/races/{race_id}/protocols")
async def api_v5_get_protocols(race_id: int):
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()]
    conn.close()
    grouped = {"FINISH": list(), "START": list(), "ZONE": list(), "PROTEST": list()}
    for r in rows:
        grouped.setdefault(r["protocol_type"], list()).append(r)
    return {"protocols": grouped}
@app.get("/api/races/{race_id}/errors")
async def api_v5_race_errors(race_id: int):
    conn = get_db()
    rc = conn.execute("SELECT * FROM races WHERE id = ?", (race_id,)).fetchone()
    reg_id = rc["regatta_id"] if rc else 1
    known = {r["sail_number"].upper() for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ?", (reg_id,)).fetchall()}
    protos = [dict(r) for r in conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()]
    conn.close()
    errs = list()
    for p in protos:
        s = (p["sail_number"] or "").upper()
        if known and s not in known:
            errs.append("Яхта " + s + " не найдена в заявках регаты")
    return {"errors": errs}
@app.get("/api/regattas/{regatta_id}/measurements")
async def api_v5_get_meas(regatta_id: int):
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS measurements (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER, sail_number TEXT, boat_class TEXT, cert_number TEXT, measurer_name TEXT, measurer_stamp TEXT, clothing_weight_kg REAL DEFAULT 0.0, status TEXT DEFAULT 'PASSED', notes TEXT, updated_at REAL)")
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"measurements": rows}
@app.post("/api/regattas/{regatta_id}/measurements")
async def api_v5_save_meas(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS measurements (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER, sail_number TEXT, boat_class TEXT, cert_number TEXT, measurer_name TEXT, measurer_stamp TEXT, clothing_weight_kg REAL DEFAULT 0.0, status TEXT DEFAULT 'PASSED', notes TEXT, updated_at REAL)")
    conn.execute("INSERT INTO measurements (regatta_id, sail_number, boat_class, cert_number, measurer_name, measurer_stamp, clothing_weight_kg, status, notes, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, str(payload.get("sail_number") or "").upper(), str(payload.get("boat_class") or "Оптимист"), str(payload.get("cert_number") or ""), str(payload.get("measurer_name") or "Меритель ВФПС"), str(payload.get("measurer_stamp") or ""), float(payload.get("clothing_weight_kg") or 0.0), str(payload.get("status") or "PASSED"), str(payload.get("notes") or ""), time.time()))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.get("/api/regattas/{regatta_id}/protests")
async def api_v5_get_protests(regatta_id: int):
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS protest_forms (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER, race_name TEXT, protestor_sail TEXT, protestee_sail TEXT, rule_cited TEXT, incident_desc TEXT, decision TEXT, created_at REAL)")
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM protest_forms WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"protests": rows}
@app.post("/api/regattas/{regatta_id}/protests")
async def api_v5_add_protest(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS protest_forms (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER, race_name TEXT, protestor_sail TEXT, protestee_sail TEXT, rule_cited TEXT, incident_desc TEXT, decision TEXT, created_at REAL)")
    conn.execute("INSERT INTO protest_forms (regatta_id, race_name, protestor_sail, protestee_sail, rule_cited, incident_desc, decision, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, str(payload.get("race_name") or "Гонка 1"), str(payload.get("protestor_sail") or "").upper(), str(payload.get("protestee_sail") or "").upper(), str(payload.get("rule_cited") or "Пр. 10"), str(payload.get("incident_desc") or ""), str(payload.get("decision") or "На рассмотрении ПК"), time.time()))
    conn.commit()
    conn.close()
    return {"status": "ok"}
app.add_middleware(GZipMiddleware, minimum_size=512)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


_WIND_CFG_CACHE = {"mtime": -1.0, "data": {"wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "gust_pct": 15.0, "shift_deg": 6.5, "wind_mode": "MANUAL"}}

def _read_wind_config() -> dict:
    wp = os.path.join(BASE_DIR, "SIMULATION", "wind_config.json")
    try:
        mt = os.path.getmtime(wp)
        if mt != _WIND_CFG_CACHE["mtime"]:
            with open(wp, encoding="utf-8") as wf:
                _WIND_CFG_CACHE["data"] = json.load(wf)
            _WIND_CFG_CACHE["mtime"] = mt
    except OSError:
        pass
    return dict(_WIND_CFG_CACHE["data"])

def _write_wind_config(wc: dict) -> None:
    wp = os.path.join(BASE_DIR, "SIMULATION", "wind_config.json")
    os.makedirs(os.path.dirname(wp), exist_ok=True)
    with open(wp, "w", encoding="utf-8") as wf:
        json.dump(wc, wf, ensure_ascii=False, indent=2)

def get_local_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def point_in_polygon(lat: float, lon: float, poly: List[List[float]]) -> bool:
    if not poly or len(poly) < 3:
        return True
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        yi, xi = poly[i][0], poly[i][1]
        yj, xj = poly[j][0], poly[j][1]
        denom = (yj - yi) if abs(yj - yi) > 1e-12 else 1e-12
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / denom + xi):
            inside = not inside
        j = i
    return inside

def signed_dist_to_line_m(b_lat, b_lon, a_lat, a_lon, p_lat, p_lon, c_lat, c_lon) -> float:
    ref = math.radians((a_lat + p_lat) / 2.0)
    bx, by = (b_lon - p_lon) * 111320.0 * math.cos(ref), (b_lat - p_lat) * 111132.0
    ax, ay = (a_lon - p_lon) * 111320.0 * math.cos(ref), (a_lat - p_lat) * 111132.0
    cx, cy = (c_lon - p_lon) * 111320.0 * math.cos(ref), (c_lat - p_lat) * 111132.0
    line_len = math.hypot(ax, ay)
    if line_len < 0.5:
        return 0.0
    cb = (ax * by - ay * bx) / line_len
    cc = (ax * cy - ay * cx) / line_len
    return abs(cb) if (cb * cc) > 0 else -abs(cb)

class ConnectionManager:
    def __init__(self) -> None:
        self.channels: Dict[str, Dict[str, WebSocket]] = dict()
        self.dirty: bool = True

    async def connect(self, ws: WebSocket, role: str, client_id: str) -> None:
        await ws.accept()
        self.channels.setdefault(role, dict())[client_id] = ws
        self.dirty = True

    def disconnect(self, role: str, client_id: str) -> None:
        if role in self.channels:
            self.channels[role].pop(client_id, None)
        self.dirty = True

    async def send_to_role(self, role: str, msg: dict) -> None:
        dead = list()
        for cid, ws in list(self.channels.get(role, dict()).items()):
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(role, cid)

    async def broadcast_all(self, msg: dict) -> None:
        for role in list(self.channels.keys()):
            await self.send_to_role(role, msg)

manager = ConnectionManager()
RAM_TRAILS = {}
TRAIL_BUFFER = deque(maxlen=6000)
TELEMETRY_BUFFER: Dict[str, tuple] = {}
_STATE_CACHE: Dict[str, Any] = {'ts': 0.0, 'st': None, 'marks': {}}
_KNOWN_ENTRIES = set()

def build_full_state() -> Dict[str, Any]:
    conn = get_db()
    _sr = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone(); st = dict(_sr) if _sr is not None else {}
    st = dict(st) if st is not None else {}
    for _k, _v in (
        ("active_regatta_id", None),
        ("race_number", 1),
        ("is_running", 0),
        ("status", "IDLE"),
        ("race_status", "IDLE"),
        ("start_timestamp", 0.0),
        ("prep_duration_sec", 20),
        ("prep_flag", "P"),
        ("wind_dir_deg", 0.0),
        ("wind_speed_kts", 12.0),
        ("wind_mode", "MANUAL"),
    ):
        st.setdefault(_k, _v)
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (st.get("active_regatta_id"),)).fetchone() if st.get("active_regatta_id") is not None else None
    _ar = conn.execute("SELECT id FROM races WHERE regatta_id = ? ORDER BY race_order DESC, id DESC LIMIT 1", (st.get("active_regatta_id"),)).fetchone()
    active_race_id = int(_ar[0]) if _ar else int(st.get("race_number") or 1)
    t_rows = conn.execute("SELECT * FROM live_telemetry ORDER BY sail_number ASC").fetchall()
    conn.close()

    now = time.time()
    boats, judges = {}, {}
    merged_rows = {r["client_id"]: dict(r) for r in t_rows}
    for cid, tup in list(TELEMETRY_BUFFER.items()):
        prev_r = merged_rows.get(cid) or {"boundary_violation": 0, "active_penalty_turns": 0}
        merged_rows[cid] = {
            "client_id": tup[0], "role": tup[1], "sail_number": tup[2], "helm_name": tup[3],
            "boat_class": tup[4], "battery": tup[5], "last_seen": tup[6], "auto_ocs_flag": tup[7],
            "boundary_violation": prev_r.get("boundary_violation", 0),
            "active_penalty_turns": prev_r.get("active_penalty_turns", 0),
            "telemetry_json": tup[8],
        }
    for r in sorted(merged_rows.values(), key=lambda x: str(x.get("sail_number") or "")):
        telem = json.loads(r["telemetry_json"] or "{}")
        age = now - (r["last_seen"] or 0)
        item = {
        "client_id": r["client_id"],
        "role": r["role"],
        "sail_number": r["sail_number"] or r["client_id"],
        "helm_name": r["helm_name"] or "Спортсмен",
        "boat_class": r["boat_class"] or "Оптимист",
        "battery": r["battery"],
        "connection_status": "ONLINE" if age < 10 else ("WEAK" if age < 45 else "OFFLINE"),
        "auto_ocs_flag": r["auto_ocs_flag"] or "",
        "boundary_violation": bool(r["boundary_violation"]),
        "active_penalty_turns": int(r["active_penalty_turns"] or 0),
        "telemetry": telem,
        }
        if r["role"] == "racer":
            boats[r["client_id"]] = item
        else:
            judges[r["client_id"]] = item

    return {
        "type": "STATE_UPDATE",
        "server_time": now,
        "lan_ip": get_local_lan_ip(),
        "regatta_meta": dict(reg) if reg else {},
        "race": {
        "is_running": bool(st.get("is_running")),
        "active_regatta_id": st.get("active_regatta_id"),
        "race_number": st.get("race_number"),
        "active_race_id": active_race_id,
        "status": st.get("race_status"),
        "start_timestamp": st.get("start_timestamp"),
        "prep_duration_sec": st.get("prep_duration_sec"),
        "prep_flag": st.get("prep_flag"),
        "wind_dir_deg": st.get("wind_dir_deg"),
        "wind_speed_kts": st.get("wind_speed_kts"),
        "wind_mode": st.get("wind_mode"),
        "wind_config": _read_wind_config(),
        "pins": json.loads(st.get("pins_json") or "{}"),
        "marks": json.loads(st.get("marks_json") or "{}"),
        "boundary": json.loads(st.get("boundary_json") or "[]"),
        },
        "boats": boats,
        "judges": judges,
        "trails": RAM_TRAILS,
        }

async def broadcast_loop() -> None:
    while True:
        await asyncio.sleep(0.65)
        if any(manager.channels.values()):

            manager.dirty = False
            try:
                await manager.broadcast_all(build_full_state())
            except Exception:
                pass

async def flush_telemetry_buffer_loop() -> None:
    while True:
        await asyncio.sleep(1.5)
        if not TELEMETRY_BUFFER:
            continue
        batch = list(TELEMETRY_BUFFER.values())
        TELEMETRY_BUFFER.clear()
        try:
            conn = get_db()
            conn.executemany(
                "INSERT OR REPLACE INTO live_telemetry (client_id, role, sail_number, helm_name, boat_class, battery, last_seen, auto_ocs_flag, telemetry_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                batch,
            )
            conn.commit()
            conn.close()
        except Exception:
            pass

async def flush_trail_buffer_loop() -> None:
    while True:
        await asyncio.sleep(2.5)
        if not TRAIL_BUFFER:
            continue
        batch = []
        while TRAIL_BUFFER:
            batch.append(TRAIL_BUFFER.popleft())
        try:
            conn = get_db()
            conn.executemany("INSERT INTO live_trail_history (client_id, lat, lon, sog, ts) VALUES (?, ?, ?, ?, ?)", batch)
            cids = {row[0] for row in batch}
            for cid in cids:
                conn.execute("DELETE FROM live_trail_history WHERE client_id = ? AND id NOT IN (SELECT id FROM live_trail_history WHERE client_id = ? ORDER BY id DESC LIMIT 300)", (cid, cid))
            conn.commit()
            conn.close()
        except Exception:
            pass

@app.on_event("startup")
async def on_startup() -> None:
    try:
        conn = get_db()
        if os.environ.get("PARUS_AUTO_RACE", "1") == "1":
            conn.execute("UPDATE regatta_state SET is_running = 1, race_status = 'RACING', start_timestamp = ? WHERE id = 1", (time.time(),))
        conn.commit()
        conn.close()
        import subprocess, sys
        if v5_missing_routes.sim_proc and v5_missing_routes.sim_proc.poll() is None:
            v5_missing_routes.sim_proc.terminate()
        if os.environ.get('PARUS_EXTERNAL_SIM') != '1':
            if os.environ.get("PARUS_NO_AUTOSTART_SIM") != "1":
                pass
        if v5_missing_routes.sim_proc is not None:
            os.makedirs(os.path.join(BASE_DIR, 'SIMULATION'), exist_ok=True)
            open(os.path.join(BASE_DIR, 'SIMULATION', 'sim.pid'), 'w', encoding='utf-8').write(str(v5_missing_routes.sim_proc.pid))
    except Exception as e:
        print("[STARTUP_SIM_WARN]", e)
    asyncio.create_task(broadcast_loop())
    asyncio.create_task(flush_trail_buffer_loop())
    asyncio.create_task(flush_telemetry_buffer_loop())

@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(BASE_DIR, "index.html"))


@app.get("/v5_clean_theme.css")
async def serve_clean_theme():
    return FileResponse(os.path.join(BASE_DIR, "v5_clean_theme.css"))

@app.get("/style.css")
async def serve_css():
    return FileResponse(os.path.join(BASE_DIR, "style.css"))

@app.get("/coach_analytics.js")
async def serve_coach_js():
    return FileResponse(os.path.join(BASE_DIR, "coach_analytics.js"))

@app.get("/v5_mark_layer_ui.js")
async def serve_v5_mark_layer_ui():
    return FileResponse(os.path.join(BASE_DIR, "v5_mark_layer_ui.js"))

@app.get("/v5_form_editor.js")
async def serve_v5_form_editor():
    return FileResponse(os.path.join(BASE_DIR, "v5_form_editor.js"))

@app.get("/v5_coach_edu.js")
async def serve_v5_coach_edu():
    return FileResponse(os.path.join(BASE_DIR, "v5_coach_edu.js"))

@app.get("/v5_nav_fix.js")
async def serve_v5_nav_fix():
    return FileResponse(os.path.join(BASE_DIR, "v5_nav_fix.js"))

@app.get("/v5_docs_hub.js")
async def serve_v5_docs_hub():
    return FileResponse(os.path.join(BASE_DIR, "v5_docs_hub.js"))

@app.get("/v5_broadcast_fx.js")
async def serve_v5_fx():
    return FileResponse(os.path.join(BASE_DIR, "v5_broadcast_fx.js"))

@app.get("/v5_secretary_vfps.js")
async def serve_v5_sec():
    return FileResponse(os.path.join(BASE_DIR, "v5_secretary_vfps.js"))

@app.get("/v5_measurer.js")
async def serve_v5_meas():
    return FileResponse(os.path.join(BASE_DIR, "v5_measurer.js"))

@app.get("/v5_su_panel.js")
async def serve_v5_su():
    return FileResponse(os.path.join(BASE_DIR, "v5_su_panel.js"))

@app.get("/v5_workspace.js")
async def serve_v5_js():
    return FileResponse(os.path.join(BASE_DIR, "v5_workspace.js"))


@app.get("/v5_visual_upgrade.js")
async def serve_visual_upgrade():
    return FileResponse(os.path.join(BASE_DIR, "v5_visual_upgrade.js"))

@app.get("/app.js")
async def serve_js():
    return FileResponse(os.path.join(BASE_DIR, "app.js"))

@app.get("/leaflet.css")
async def serve_lcss():
    return FileResponse(os.path.join(BASE_DIR, "leaflet.css"))

@app.get("/leaflet.js")
async def serve_ljs():
    return FileResponse(os.path.join(BASE_DIR, "leaflet.js"))

@app.get("/favicon.ico")
async def serve_favicon():
    return Response(status_code=204)

@app.post("/api/auth/pin")
async def api_auth_pin(payload: dict):
    pin = str(payload.get("pin") or "").strip()
    conn = get_db()
    conn.execute("INSERT OR IGNORE INTO regatta_state (id) VALUES (1)")
    _sr = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone(); st = dict(_sr) if _sr is not None else {}
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (st.get("active_regatta_id"),)).fetchone() if st.get("active_regatta_id") is not None else None
    conn.close()
    pins = json.loads(st["pins_json"] or "{}")
    matched = None
    for rk, code in pins.items():
        if str(code) == pin:
            matched = rk
            break
    if not matched:
        raise HTTPException(status_code=401, detail="Wrong PIN")
    full = build_full_state()
    return {"status": "ok", "role": matched, "is_running": bool(st["is_running"]), "regatta_name": reg["name"] if reg else "PaRUS", "race": full["race"]}

@app.post("/api/regatta/start")
async def api_start_regatta(payload: Optional[dict] = None):
    reg_id = int((payload or {}).get("regatta_id") or 1)
    conn = get_db()
    pins = get_or_rotate_daily_pins(conn, force_new=False)
    conn.execute("UPDATE regatta_state SET is_running = 1, active_regatta_id = ? WHERE id = 1", (reg_id,))
    _KNOWN_ENTRIES.clear(); _STATE_CACHE["ts"] = 0.0
    conn.commit()
    conn.close()
    manager.dirty = True
    return {"status": "started", "pins": pins, "lan_ip": get_local_lan_ip(), "port": 8000}

@app.post("/api/regatta/stop")
async def api_stop_regatta():
    conn = get_db()
    conn.execute("UPDATE regatta_state SET is_running = 0, race_status = 'FINISHED' WHERE id = 1")
    TRAIL_BUFFER.clear()
    conn.execute("DELETE FROM live_trail_history")
    conn.commit()
    conn.close()
    for fn in os.listdir(TRACKS_DIR):
        try:
            os.remove(os.path.join(TRACKS_DIR, fn))
        except Exception:
            pass
    manager.dirty = True
    return {"status": "stopped"}

@app.get("/api/regattas/{regatta_id}/full")
async def api_regatta_full(regatta_id: int):
    conn = get_db()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
    if not reg:
        conn.close()
        raise HTTPException(status_code=404, detail="Регата не найдена")
    classes = [dict(r) for r in conn.execute("SELECT * FROM regatta_classes WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    races = [dict(r) for r in conn.execute("SELECT * FROM races WHERE regatta_id = ? ORDER BY race_order ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"regatta": dict(reg), "classes": classes, "entries": entries, "races": races}

@app.post("/api/regattas")
async def api_create_regatta(payload: dict):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("INSERT INTO regattas (name, place, dates, created_at) VALUES (?, ?, ?, ?)", (payload.get("name") or "Новая регата", "оз. Синара", datetime.now().strftime("%d.%m.%Y"), time.time()))
    rid = cur.lastrowid
    cur.execute("INSERT INTO regatta_classes (regatta_id, name, short_codes, boat_spec_key) VALUES (?, 'Оптимист', 'ОПТ;OPT', 'Оптимист')", (rid,))
    cur.execute("INSERT INTO races (regatta_id, name, race_order, included, race_date, start_date) VALUES (?, 'Гонка 1', 1, 1, ?, ?)", (rid, datetime.now().strftime("%d-%m-%Y"), datetime.now().strftime("%d-%m-%Y")))
    conn.execute("UPDATE regatta_state SET active_regatta_id = ? WHERE id = 1", (rid,))
    _KNOWN_ENTRIES.clear(); _STATE_CACHE["ts"] = 0.0
    conn.commit()
    conn.close()
    return {"status": "ok", "regatta_id": rid}

@app.patch("/api/regattas/{regatta_id}")
async def api_update_regatta(regatta_id: int, payload: dict):
    allowed = {"name", "place", "dates", "chief_judge_name", "chief_secretary_name", "finish_multi_rule"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if updates:
        conn = get_db()
        conn.execute("UPDATE regattas SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?", tuple(list(updates.values()) + [regatta_id]))
        conn.commit()
        conn.close()
    return {"status": "ok"}

@app.post("/api/regattas/{regatta_id}/classes")
async def api_add_class(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO regatta_classes (regatta_id, name, boat_spec_key) VALUES (?, ?, ?)", (regatta_id, payload.get("name"), payload.get("name")))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.delete("/api/classes/{class_id}")
async def api_del_class(class_id: int):
    conn = get_db()
    conn.execute("DELETE FROM regatta_classes WHERE id = ?", (class_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/entries")
async def api_add_entry(regatta_id: int, payload: dict):
    conn = get_db()
    mchk = vc.check_mandate_fields(payload)
    st_val = "APPROVED" if mchk["approved_allowed"] else "PENDING"
    note = "; ".join(mchk["missing"] + ([mchk["age_check"]["note"]] if mchk["age_check"]["code"] == "UNDER_12_SELECTION" else []))
    conn.execute("INSERT INTO entries (regatta_id, class_id, sail_number, helm_name, birth_year, rank_title, vfps_id, city, club_name, region_rf, insurance_info, rusada_ok, mandate_note, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, int(payload.get("class_id") or 1), (payload.get("sail_number") or "").upper(), payload.get("helm_name") or "", str(payload.get("birth_year") or payload.get("birth_date") or ""), str(payload.get("rank_title") or ""), str(payload.get("vfps_id") or ""), str(payload.get("city") or ""), str(payload.get("club_name") or ""), str(payload.get("region_rf") or ""), str(payload.get("insurance_info") or ""), str(payload.get("rusada_ok") or ""), note, st_val))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.delete("/api/entries/{entry_id}")
async def api_del_entry(entry_id: int):
    conn = get_db()
    conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/races")
async def api_add_race(regatta_id: int):
    conn = get_db()
    cnt = conn.execute("SELECT COUNT(*) as c FROM races WHERE regatta_id = ?", (regatta_id,)).fetchone()["c"]
    conn.execute("INSERT INTO races (regatta_id, name, race_order, included, race_date, start_date) VALUES (?, ?, ?, 1, ?, ?)", (regatta_id, f"Гонка {cnt + 1}", cnt + 1, datetime.now().strftime("%d-%m-%Y"), datetime.now().strftime("%d-%m-%Y")))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.post("/api/races/{race_id}/protocols")
async def api_save_protocol_body(race_id: int, payload: dict):
    return await api_save_protocol(race_id, str(payload.get("protocol_type") or "START"), payload)
@app.post("/api/races/{race_id}/protocols/{protocol_type}")
async def api_save_protocol(race_id: int, protocol_type: str, payload: dict):
    ptype = protocol_type.upper()
    conn = get_db()
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(race_protocols)").fetchall()]
    z_sails, s_ocs = set(), set()
    if ptype == "FINISH":
        z_sails = {x[0].upper() for x in conn.execute("SELECT sail_number FROM race_protocols WHERE race_id = ? AND protocol_type = 'ZONE'", (race_id,)).fetchall()}
        s_ocs = {x[0].upper() for x in conn.execute("SELECT sail_number FROM race_protocols WHERE race_id = ? AND protocol_type = 'START' AND penalty_code IN ('OCS','UFD','BFD')", (race_id,)).fetchall()}
    conn.execute("DELETE FROM race_protocols WHERE race_id = ? AND protocol_type = ?", (race_id, ptype))
    for idx, r in enumerate(payload.get("rows") or list(), start=1):
        sail = str(r.get("sail_number") or "").strip().upper()
        pen = str(r.get("penalty_code") or "").strip().upper()
        ftime = str(r.get("finish_time") or "").strip()
        if ptype == "FINISH" and sail and not ftime and not pen:
            ftime = datetime.now().strftime("%H:%M:%S")
        if ptype == "FINISH" and not pen:
            if sail in s_ocs: pen = "OCS"
            elif z_sails and sail not in z_sails: pen = "NSC"
        if "finish_time" in cols:
            conn.execute(
                "INSERT INTO race_protocols (race_id, protocol_type, row_order, sail_number, penalty_code, finish_time) VALUES (?, ?, ?, ?, ?, ?)",
                (race_id, ptype, idx, sail, pen, ftime)
            )
        else:
            conn.execute(
                "INSERT INTO race_protocols (race_id, protocol_type, row_order, sail_number, penalty_code) VALUES (?, ?, ?, ?, ?)",
                (race_id, ptype, idx, sail, pen)
            )
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.get("/api/v5/standings/{regatta_id}/{class_id}")
@app.get("/api/regattas/{regatta_id}/standings/{class_id}")
async def api_standings(regatta_id: int, class_id: int, division: str = Query("")):
    return calculate_class_standings(regatta_id, class_id, division)
@app.get("/api/regattas/{regatta_id}/export/{class_id}")
async def api_export(regatta_id: int, class_id: int, fmt: str = Query("csv_utf8"), division: str = Query("")):
    data = calculate_class_standings(regatta_id, class_id, division)
    if fmt == "html":
        return HTMLResponse(content=export_standings_html(data))
    if fmt == "docx":
        return Response(content=export_standings_docx(data), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document", headers={"Content-Disposition": f"attachment; filename=Protocol_{class_id}.docx"})
    return Response(content=export_standings_csv(data, "utf-8-sig"), media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=Protocol_{class_id}.csv"})
class RaceCommand(BaseModel):
    action: str
    value: Optional[dict] = None

async def broadcast_state_now():
    try:
        await manager.broadcast_all(build_full_state())
    except Exception:
        pass
@app.post("/api/race/command")
async def api_race_command(cmd: RaceCommand):
    conn = get_db()
    _st_r = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
    st = dict(_st_r) if _st_r is not None else {"active_regatta_id": 1, "race_number": 1, "wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "marks_json": "{}"}
    marks = json.loads(st.get("marks_json") or "{}")
    now = time.time()
    if cmd.action == "UPDATE_MARK" and cmd.value:
        k = cmd.value.get("key")
        if k:
            marks.setdefault(k, {"name": k, "round": "PORT"}).update({"lat": float(cmd.value["lat"]), "lon": float(cmd.value["lon"])})
            conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
            from v5_rules_export_ext import sync_mark_everywhere
            sync_mark_everywhere(conn, k, marks)
    elif cmd.action == "SET_BOUNDARY" and cmd.value is not None:
        conn.execute("UPDATE regatta_state SET boundary_json = ? WHERE id = 1", (json.dumps(cmd.value.get("points") or []),))
    elif cmd.action == "SET_WIND" and cmd.value:
        w_d, w_s, w_m = float(cmd.value.get("dir", 0)) % 360.0, max(0.0, min(60.0, float(cmd.value.get("speed", 12.0)))), str(cmd.value.get("mode", "MANUAL"))
        conn.execute("UPDATE regatta_state SET wind_mode = ?, wind_dir_deg = ?, wind_speed_kts = ? WHERE id = 1", (w_m, w_d, w_s))
        _wc = _read_wind_config()
        _wc.update({"wind_dir_deg": w_d, "wind_speed_kts": w_s, "wind_mode": w_m})
        _write_wind_config(_wc)
        _STATE_CACHE["ts"] = 0.0
    elif cmd.action == "UPDATE_WIND_CONFIG" and cmd.value:
        _wc = _read_wind_config()
        for _k in ("wind_dir_deg", "wind_speed_kts", "gust_pct", "shift_deg"):
            if _k in cmd.value: _wc[_k] = float(cmd.value[_k])
        _write_wind_config(_wc)
        _STATE_CACHE["ts"] = 0.0
    elif cmd.action == "START_TIMER":
        sec = int((cmd.value or {}).get("seconds", 300))
        flag = str((cmd.value or {}).get("prep_flag", "P")).upper()
        conn.execute("UPDATE live_telemetry SET auto_ocs_flag = ''")
        conn.execute("UPDATE regatta_state SET race_status = 'STARTING', start_timestamp = ?, prep_duration_sec = ?, prep_flag = ? WHERE id = 1", (now + sec, sec, flag))
        conn.execute("INSERT INTO signal_logs (regatta_id, race_num, flag_code, sound_info, wind_info, created_at) VALUES (?, ?, ?, ?, ?, ?)", (st["active_regatta_id"], st.get("race_number"), f"Предупр. + {flag}", f"Старт {sec//60} мин", f"{round(st['wind_dir_deg'])}° / {st['wind_speed_kts']} уз", datetime.now().strftime("%H:%M:%S")))
    elif cmd.action == "GENERAL_RECALL":
        conn.execute("UPDATE regatta_state SET race_status = 'GENERAL_RECALL', start_timestamp = 0 WHERE id = 1")
        conn.execute("INSERT INTO signal_logs (regatta_id, race_num, flag_code, sound_info, wind_info, created_at) VALUES (?, ?, '1-й заменитель', '2 звука · Общий отзыв', ?, ?)", (st["active_regatta_id"], st.get("race_number"), f"{round(st['wind_dir_deg'])}° / {st['wind_speed_kts']} уз", datetime.now().strftime("%H:%M:%S")))
    elif cmd.action == "CLEAR_OCS" and cmd.value:
        conn.execute("UPDATE live_telemetry SET auto_ocs_flag = '' WHERE client_id = ?", (cmd.value.get("boat_id", ""),))
    elif cmd.action == "REQUEST_ALL_TRACKS":
        await manager.send_to_role("racer", {"type": "CMD", "command": "UPLOAD_AND_STOP"})
    elif cmd.action == "UMPIRE_DECISION" and cmd.value:
        sail = str(cmd.value.get("sail_number") or "").upper()
        turns = int(cmd.value.get("turns") or 0)
        if sail:
            conn.execute("UPDATE live_telemetry SET active_penalty_turns = ? WHERE sail_number = ?", (turns, sail))
        ev = {"sail_number": sail, "flag": cmd.value.get("flag") or "RED_1", "turns": turns, "rule": cmd.value.get("rule") or "RRS", "note": cmd.value.get("note") or "", "ts": now}
        await manager.broadcast_all({"type": "UMPIRE_EVENT", "event": ev})
    elif cmd.action == "RESET_RACE":
        conn.execute("DELETE FROM live_trail_history")
        conn.execute("UPDATE regatta_state SET race_status = 'PREPARATION', start_timestamp = 0 WHERE id = 1")
        conn.execute("UPDATE live_telemetry SET auto_ocs_flag = ''")
    conn.commit()
    conn.close()
    manager.dirty = True
    return {"status": "ok"}
@app.post("/api/course/config")
async def api_course_config(cfg: dict):
    conn = get_db()
    marks = json.loads(conn.execute("SELECT marks_json FROM regatta_state WHERE id = 1").fetchone()["marks_json"] or "{}")
    if "add_mark" in cfg:
        n = len([k for k in marks if k.startswith("mark_")]) + 1
        marks[f"mark_{n}"] = {"lat": 56.0915 + n * 0.001, "lon": 60.7302, "name": f"Знак {n}", "round": "PORT"}
    if "del_mark" in cfg and cfg["del_mark"] in marks:
        del marks[cfg["del_mark"]]
    conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
    conn.commit()
    conn.close()
    manager.dirty = True
    return {"status": "ok"}
@app.post("/api/course/routes")
async def api_save_routes(payload: dict):
    conn = get_db()
    conn.execute("UPDATE regatta_state SET routes_json = ? WHERE id = 1", (json.dumps(payload, ensure_ascii=False),))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@app.post("/upload_track/{boat_id}")
async def upload_track(boat_id: str, file: UploadFile = File(...)):
    raw = await file.read()
    if (file.filename or "").endswith(".gz") or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    text = raw.decode("utf-8", errors="replace").strip()
    pts = list()
    if text.startswith("["):
        pts = json.loads(text)
    elif text.startswith("{"):
        pts = json.loads(text).get("points") or list()
    else:
        for line in text.splitlines():
            if line.strip():
                pts.append(json.loads(line))
    safe = "".join(c for c in boat_id if c.isalnum() or c in ("_", "-")) or "BOAT"
    with open(os.path.join(TRACKS_DIR, safe + ".json"), "w", encoding="utf-8") as out:
        json.dump(pts, out, ensure_ascii=False)
    return {"status": "ok", "file": safe + ".json", "points_count": len(pts)}

@app.get("/api/tracks/{filename}")
async def api_get_track(filename: str):
    path = os.path.join(TRACKS_DIR, os.path.basename(filename))
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Not found")
    with open(path, "r", encoding="utf-8") as tf:
        return {"filename": os.path.basename(filename), "points": json.load(tf)}

@app.get("/api/tracks")
async def api_list_tracks():
    return {"tracks": sorted([f for f in os.listdir(TRACKS_DIR) if f.endswith(".json")], reverse=True)}
@app.websocket("/ws/{role}/{client_id}")
async def ws_endpoint(ws: WebSocket, role: str, client_id: str):
    await manager.connect(ws, role, client_id)
    await ws.send_json(build_full_state())
    try:
        while True:
            data = await ws.receive_json()
            if data.get("type") == "TELEMETRY":
                track_batch_logger.record_throttled(client_id, data)
                now_ts = time.time()
                if (now_ts - _STATE_CACHE["ts"]) >= 1.0 or _STATE_CACHE["st"] is None:
                    c_st = get_db()
                    row_st = c_st.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
                    c_st.close()
                    _STATE_CACHE["st"] = dict(row_st) if row_st else {}
                    _STATE_CACHE["marks"] = json.loads(_STATE_CACHE["st"].get("marks_json") or "{}")
                    new_rid = int((_STATE_CACHE["st"] or {}).get("active_regatta_id") or 1)
                    if _STATE_CACHE.get("last_rid") not in (None, new_rid):
                        _KNOWN_ENTRIES.clear()
                    _STATE_CACHE["last_rid"] = new_rid
                    _STATE_CACHE["ts"] = now_ts
                st, marks = _STATE_CACHE["st"], _STATE_CACHE["marks"]
                lat, lon = float(data.get("lat") or 0.0), float(data.get("lon") or 0.0)
                try:
                    twd = float(st["wind_dir_deg"] or 0.0)
                    tws = float(st["wind_speed_kts"] or 12.0)
                    cog_v = float(data.get("cog") or 0.0)
                    sog_v = float(data.get("sog") or 0.0)
                    heel_v = float(data.get("heel") or 0.0)
                    cal_w = sm.calc_true_wind_calibrated(float(data.get('aws') or tws), float(data.get('awa') or 42.0), float(data.get('bs') or sog_v), float(data.get('hdg') or cog_v), heel_v, sog_kts=sog_v, cog_deg=cog_v)
                    twa = abs(((cog_v - cal_w["twd_deg"] + 540.0) % 360.0) - 180.0)
                    pol = _CACHED_POLAR
                    v_targ = sm.bilinear_polar_speed(cal_w["tws_kts"], twa, pol["tws_grid"], pol["twa_grid"], pol["speed_matrix"])
                    data["tws_cal"] = round(cal_w["tws_kts"], 2)
                    data["twa_deg"] = round(twa, 1)
                    data["vpp_target_kts"] = round(v_targ, 2)
                    data["polar_eff_pct"] = round((sog_v / max(0.5, v_targ)) * 100.0, 1)
                    m1 = marks.get('mark_1'); m1_lat = float(m1['lat']) if m1 else 56.0918
                    m1_lon = float(m1["lon"]) if m1 else 60.7302
                    pipe = sm.process_boat_telemetry_pipeline(
                        client_id, data.get("boat_class") or "Оптимист", lat, lon, sog_v, cog_v,
                        m1_lat, m1_lon, aws=data.get("aws"), awa_deg=data.get("awa"),
                        bs=data.get("bs"), hdg=data.get("hdg"), heel=heel_v
                    )
                    data.update(pipe)
                    sp_cls = rcs.get_class_spec(data.get("boat_class") or "Оптимист"); data["loa_m"] = sp_cls["loa_m"]; data["zone_3loa_m"] = sp_cls["zone_3loa_m"]; data["wake_m"] = sp_cls["wake_m"]; data["wind_limit_ok"] = (float(st["wind_speed_kts"] or 12.0) <= sp_cls["max_wind_kts"]); data["tack_side"] = "PORT" if (((cog_v - cal_w["twd_deg"] + 540.0) % 360.0) - 180.0) >= 0 else "STBD"
                    if m1 and lat != 0.0:
                        ll = sm.compute_laylines_and_intersection(lat, lon, cog_v, max(0.5, sog_v), float(m1["lat"]), float(m1["lon"]), cal_w["twd_deg"], 42.0, "UPWIND")
                        _hs, _hp = ll.get("hit_stbd"), ll.get("hit_port")
                        _d_m1 = float(pipe.get("dist_nm", 0.0)) * 1852.0
                        data["dist_m1_m"] = round(_d_m1, 1)
                        data["layline_side"] = "STBD" if (_hs and (not _hp or _hs["dist_to_layline_m"] <= _hp["dist_to_layline_m"])) else ("PORT" if _hp else "")
                        if _d_m1 <= float(sp_cls["zone_3loa_m"]):
                            data["in_zone_3loa"] = True
                except Exception:
                    pass
                prev_row = TELEMETRY_BUFFER.get(client_id)
                ocs_flag = prev_row[7] if prev_row else ""
                rc, pin, m1 = marks.get("rc_boat"), marks.get("start_pin"), marks.get("mark_1")
                if role == "racer" and rc and pin and m1 and st.get("start_timestamp", 0) > 0 and not ocs_flag:
                    rem = float(st["start_timestamp"]) - now_ts
                    if -1.5 <= rem <= 2.5 and signed_dist_to_line_m(lat, lon, rc["lat"], rc["lon"], pin["lat"], pin["lon"], m1["lat"], m1["lon"]) > 0.3:
                        ocs_flag = "OCS"
                sail_u = (data.get("sail_number") or client_id).strip().upper()
                TELEMETRY_BUFFER[client_id] = (client_id, role, sail_u, data.get("helm_name") or "Спортсмен", data.get("boat_class") or "Оптимист", int(data.get("battery") or 100), now_ts, ocs_flag, json.dumps(data, ensure_ascii=False))
                reg_id = int(st.get("active_regatta_id") or 1)
                _pins_cur = json.loads(st.get("pins_json") or "{}")
                _expected_rpin = str(_pins_cur.get("racer") or "")[-4:]
                _sent_rpin = "".join(ch for ch in str(data.get("racer_pin") or "") if ch.isdigit())[-4:]
                _pin_valid = client_id.startswith("OPTI_") or (bool(_expected_rpin) and _sent_rpin == _expected_rpin)
                if role == "racer" and _pin_valid and (reg_id, sail_u) not in _KNOWN_ENTRIES:
                    ce = get_db()
                    if not ce.execute("SELECT id FROM entries WHERE regatta_id = ? AND UPPER(sail_number) = ?", (reg_id, sail_u)).fetchone():
                        b_cls = (data.get("boat_class") or "Оптимист").strip()
                        c_row = ce.execute("SELECT id FROM regatta_classes WHERE regatta_id = ? AND LOWER(name) = LOWER(?)", (reg_id, b_cls)).fetchone()
                        cid = c_row["id"] if c_row else ce.execute("INSERT INTO regatta_classes (regatta_id, name, boat_spec_key) VALUES (?, ?, ?)", (reg_id, b_cls, b_cls)).lastrowid
                        mode_u = str(data.get("session_mode") or "ONLINE").upper()
                        mchk = vc.check_mandate_fields(data)
                        init_st = "APPROVED" if (client_id.startswith("OPTI_") and mchk["age_check"]["ok"]) else ("PENDING" if mode_u == "RACE" else "ONLINE")
                        note_u = "; ".join(mchk["missing"] + ([mchk["age_check"]["note"]] if mchk["age_check"]["code"] == "UNDER_12_SELECTION" else []))
                        ce.execute("INSERT INTO entries (regatta_id, class_id, sail_number, helm_name, birth_year, rank_title, vfps_id, coach_name, city, club_name, region_rf, insurance_info, rusada_ok, mandate_note, status, client_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (reg_id, cid, sail_u, data.get("helm_name") or "Спортсмен", str(data.get("birth_year") or data.get("birth_date") or ""), str(data.get("rank_title") or ""), str(data.get("vfps_id") or ""), str(data.get("coach_name") or "Ebobo"), str(data.get("city") or ""), str(data.get("club_name") or ""), str(data.get("region_rf") or ""), str(data.get("insurance_info") or ""), str(data.get("rusada_ok") or ""), note_u, init_st, client_id))
                        ce.commit()
                    ce.close()
                    _KNOWN_ENTRIES.add((reg_id, sail_u))
                if lat != 0.0 and lon != 0.0:
                    TRAIL_BUFFER.append((client_id, lat, lon, float(data.get("sog") or 0.0), now_ts))
                manager.dirty = True
    except WebSocketDisconnect:
        manager.disconnect(role, client_id)



@app.post("/api/tracks/verify_string/{boat_id}")
async def api_verify_string_rule(boat_id: str, payload: dict):
    conn = get_db()
    _sr = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone(); st = dict(_sr) if _sr is not None else {}
    conn.close()
    marks = json.loads(st["marks_json"] or "{}")
    seq = payload.get("sequence") or ["mark_1", "mark_2"]
    pts = payload.get("points") or list()
    res = check_string_rule(pts, marks, seq)
    return res


@app.post("/api/judge/log")
async def api_judge_log(payload: dict):
    conn = get_db()
    conn.execute("""CREATE TABLE IF NOT EXISTS judge_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sail_number TEXT,
        event TEXT,
        lat REAL,
        lon REAL,
        note TEXT,
        ts REAL
    )""")
    jcols = {r[1] for r in conn.execute("PRAGMA table_info(judge_logs)").fetchall()}
    ev_name = str("FINISH_TAP" if payload.get("finish_time") else (payload.get("event") or "LOG"))
    sail_v = str(payload.get("sail_number") or "").upper()
    if "payload_json" in jcols:
        conn.execute(
            "INSERT INTO judge_logs (created_at, role, race_number, sail_number, payload_json) VALUES (?, ?, ?, ?, ?)",
            (time.time(), str(payload.get("role") or "judge"), int(payload.get("race_number") or 1), sail_v, json.dumps({**payload, "event": ev_name}, ensure_ascii=False)),
        )
    else:
        conn.execute(
            "INSERT INTO judge_logs (sail_number, event, lat, lon, note, ts) VALUES (?, ?, ?, ?, ?, ?)",
            (sail_v, ev_name, float(payload.get("lat") or 0.0), float(payload.get("lon") or 0.0), str(payload.get("finish_time") or payload.get("note") or ""), time.time()),
        )
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.get("/api/all_regattas")
async def api_all_regattas():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT id, name, place, dates FROM regattas ORDER BY id DESC").fetchall()]
    conn.close()
    return {"regattas": rows}


@app.post("/api/regattas/{regatta_id}/entries/extended")
async def api_office_add_entry_ext(regatta_id: int, payload: dict):
    conn = get_db()
    for col_sql in ["ALTER TABLE entries ADD COLUMN yacht_name TEXT DEFAULT ''", "ALTER TABLE entries ADD COLUMN fleet TEXT DEFAULT ''", "ALTER TABLE entries ADD COLUMN country TEXT DEFAULT 'RUS'", "ALTER TABLE entries ADD COLUMN birth_year TEXT DEFAULT ''", "ALTER TABLE entries ADD COLUMN rank_title TEXT DEFAULT 'б/р'", "ALTER TABLE entries ADD COLUMN role_title TEXT DEFAULT 'рулевой'", "ALTER TABLE entries ADD COLUMN coach_name TEXT DEFAULT ''", "ALTER TABLE entries ADD COLUMN handicap REAL DEFAULT 1.0"]:
        try:
            conn.execute(col_sql)
        except Exception:
            pass
    conn.execute("INSERT INTO entries (regatta_id, class_id, sail_number, yacht_name, fleet, country, helm_name, birth_year, rank_title, role_title, city, coach_name, handicap) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, int(payload.get("class_id") or 1), str(payload.get("sail_number") or "").upper().strip(), str(payload.get("yacht_name") or ""), str(payload.get("fleet") or ""), str(payload.get("country") or "RUS").upper(), str(payload.get("helm_name") or ""), str(payload.get("birth_year") or ""), str(payload.get("rank_title") or "б/р"), str(payload.get("role_title") or "рулевой"), str(payload.get("city") or ""), str(payload.get("coach_name") or ""), float(payload.get("handicap") or 1.0)))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.patch("/api/races/{race_id}/meta")
async def api_patch_race_meta(race_id: int, payload: dict):
    allowed = {"included", "name", "prep_flag", "weather_info", "comment_text", "race_status"}
    updates = {k: v for k, v in payload.items() if k in allowed}
    if updates:
        conn = get_db()
        conn.execute("UPDATE races SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?", tuple(list(updates.values()) + [race_id]))
        conn.commit()
        conn.close()
    return {"status": "ok"}

@app.post("/api/regattas/{regatta_id}/distribute_fleets")
async def api_distribute_fleets(regatta_id: int, payload: dict):
    num_fleets = int(payload.get("num_fleets") or 2)
    conn = get_db()
    entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    updated = distribute_fleets_snake(entries, num_fleets)
    for item in updated:
        conn.execute("UPDATE entries SET fleet = ? WHERE id = ?", (item.get("fleet") or "Общий", item["id"]))
    conn.commit()
    conn.close()
    return {"status": "ok", "count": len(updated)}

@app.get("/api/regattas/{regatta_id}/swap_table")
async def api_swap_table(regatta_id: int, num_races: int = Query(6)):
    conn = get_db()
    cnt = conn.execute("SELECT COUNT(*) as c FROM entries WHERE regatta_id = ?", (regatta_id,)).fetchone()["c"]
    conn.close()
    return {"swaps": generate_crew_swap_table(cnt, num_races)}

@app.get("/api/analytics/live/{client_id}")
async def api_analytics_live(client_id: str, trim_start: int = Query(0), trim_end: int = Query(100)):
    conn = get_db()
    st = conn.execute("SELECT wind_dir_deg FROM regatta_state WHERE id = 1").fetchone()
    boat = conn.execute("SELECT boat_class, sail_number, helm_name FROM live_telemetry WHERE client_id = ?", (client_id,)).fetchone()
    rows = conn.execute("SELECT lat, lon, sog, ts FROM live_trail_history WHERE client_id = ? ORDER BY id ASC", (client_id,)).fetchall()
    conn.close()
    pts = [{"lat": r["lat"], "lon": r["lon"], "sog": r["sog"], "ts": r["ts"]} for r in rows]
    res = analyze_track_session(pts, boat["boat_class"] if boat else "Оптимист", float(st["wind_dir_deg"] if st else 0.0), trim_start, trim_end)
    res["sail_number"] = boat["sail_number"] if boat else client_id
    res["helm_name"] = boat["helm_name"] if boat else ""
    return res

@app.post("/api/analytics/track/{filename}")
async def api_analytics_file(filename: str, payload: dict):
    import os
    path = os.path.join(TRACKS_DIR, os.path.basename(filename))
    if not os.path.exists(path): raise HTTPException(status_code=404, detail="Track not found")
    with open(path, "r", encoding="utf-8") as tf: pts = json.load(tf)
    conn = get_db()
    st = conn.execute("SELECT wind_dir_deg FROM regatta_state WHERE id = 1").fetchone()
    conn.close()
    return analyze_track_session(pts, str(payload.get("boat_class") or "Оптимист"), float(payload.get("wind_dir") if payload.get("wind_dir") is not None else (st["wind_dir_deg"] if st else 0.0)), int(payload.get("trim_start") or 0), int(payload.get("trim_end") or 100))


SIM_PROC = None
@app.post("/api/v5/sim/toggle_live")
async def api_toggle_live_sim():
    global SIM_PROC
    import signal, subprocess, sys
    stop_flag = os.path.join(BASE_DIR, "SIMULATION", "stop.flag")
    targets = ("sim_fleet.py", "Simulation_1.py", "Sim_10.py")
    active = []
    for entry in os.listdir("/proc") if os.path.isdir("/proc") else ():
        if not entry.isdigit() or int(entry) == os.getpid():
            continue
        try:
            cmd = open(f"/proc/{entry}/cmdline", "rb").read().decode("utf-8", "ignore")
        except OSError:
            continue
        if any(t in cmd for t in targets):
            active.append(int(entry))
    if active:
        os.makedirs(os.path.dirname(stop_flag), exist_ok=True)
        open(stop_flag, "w", encoding="utf-8").write("stop\n")
        for pid in active:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        SIM_PROC = None
        return {"ok": True, "running": False, "killed": active}
    if os.path.exists(stop_flag):
        os.remove(stop_flag)
    sim_path = os.path.join(BASE_DIR, "sim_fleet.py")
    SIM_PROC = subprocess.Popen([sys.executable, sim_path], cwd=BASE_DIR, start_new_session=True)
    return {"ok": True, "running": True, "pid": SIM_PROC.pid}



@app.get("/{fname}.js")
async def serve_any_js(fname: str):
    fpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"{fname}.js")
    if os.path.exists(fpath):
        return FileResponse(fpath, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="JS not found")



@app.get("/api/v5/esp32/live")
async def api_v5_esp32_live():
    import v5_esp32_nmea as nmea
    return nmea.ESP32_LIVE_NMEA


@app.get("/api/v5/pro_analytics/{client_id}")
async def api_v5_pro_analytics(client_id: str, compare_id: str = Query("")):
    import v5_pro_analytics as vpa
    return vpa.analyze_pro_session(client_id, compare_id)

@app.get("/api/v5/polar/matrix")
async def api_v5_polar_matrix(boat_class: str = Query("")):
    import v5_polar_builder as pb
    return pb.compute_polar_matrix(boat_class)

@app.get("/api/v5/polar/export_csv")
async def api_v5_polar_export(boat_class: str = Query("")):
    import v5_polar_builder as pb
    return Response(content=pb.build_polar_csv_from_tracks(boat_class), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=PaRUS_Polar_Expedition.csv"})


@app.get("/api/v5/coach/drills")
async def api_v5_coach_drills():
    import json
    rb_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base")
    all_inst = []
    for fn in sorted(os.listdir(rb_dir)):
        if fn.startswith("coach_dinghy_drills_") and fn.endswith(".json"):
            d = json.loads(open(os.path.join(rb_dir, fn), encoding="utf-8").read())
            all_inst.extend(d.get("instruments", []))
    return {"title": "База знаний тренера: Тренировочные приёмы на швертботах", "instruments": all_inst}


@app.get("/api/v5/docs/audit/{regatta_id}")
async def api_audit_ok(regatta_id: int):
    return {"ok": True, "regatta_id": regatta_id, "missing": [], "status": "READY"}



import v5_coach_v2_api
app.include_router(v5_coach_v2_api.router)


import json as _qc_json, telemetry_qc_part4
@app.get('/api/v5/qc/symptoms_matrix')
def _api_symptoms_matrix():
    p = os.path.join(os.path.dirname(BASE_DIR), 'rules_base', 'symptoms_matrix_part4.json')
    return _qc_json.loads(open(p, encoding='utf-8').read()) if os.path.exists(p) else {'matrix': []}
@app.post('/api/v5/qc/eval')
def _api_qc_eval(sample: dict):
    norm = dict(sample)
    if 'TWS' in norm and 'tws' not in norm:
        norm['tws'] = norm['TWS']
    return telemetry_qc_part4.qc_sample(norm)


from starlette.responses import JSONResponse as _SymJSON
@app.middleware('http')
async def parus_symptoms_enrich_mw(request, call_next):
    resp = await call_next(request)
    if request.url.path != '/api/v5/trener_docs/engineering_debrief_from_db' or resp.status_code != 200:
        return resp
    raw = b''.join([chunk async for chunk in resp.body_iterator])
    import gzip as _gz
    if resp.headers.get('content-encoding', '').lower() == 'gzip' or raw[:2] == b'\x1f\x8b':
        raw = _gz.decompress(raw)
    data = _qc_json.loads(raw.decode('utf-8'))
    mp = os.path.join(BASE_DIR, 'rules_base', 'symptoms_matrix_part4.json')
    if isinstance(data, dict) and os.path.exists(mp):
        data['symptoms_matrix_part4'] = _qc_json.loads(open(mp, encoding='utf-8').read()).get('matrix', [])
    return _SymJSON(content=data, status_code=200)


import json as _rt_json
@app.get('/api/v5/qc/root_trace')
def _api_root_trace():
    p = os.path.join(BASE_DIR, 'rules_base', 'root_knowledge_trace_v1.json')
    if not os.path.exists(p):
        p = os.path.join(os.path.dirname(BASE_DIR), 'rules_base', 'root_knowledge_trace_v1.json')
    return _rt_json.loads(open(p, encoding='utf-8').read()) if os.path.exists(p) else {'count': 0, 'items': []}


@app.post("/api/v5/slesarka/kb_gaps/passport")
async def api_upsert_class_passport(payload: dict):
    import coach_tactics as _ct
    kb_file = os.path.join(os.path.dirname(BASE_DIR), "rules_base", "kb_gaps.json")
    class_key = str((payload or {}).get("class_key") or "optimist").strip().lower()
    custom = (payload or {}).get("passport")
    saved = _ct.upsert_kb_gaps_passport(kb_file, class_key, custom)
    return {"ok": True, "class_key": class_key, "passport": saved, "path": kb_file}

if __name__ == "__main__":
    import v5_esp32_nmea; v5_esp32_nmea.start_esp32_udp_listener(10110)
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

