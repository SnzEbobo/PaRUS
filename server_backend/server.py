import os
import io
import csv
import gzip
import json
import math
import time
import socket
import asyncio
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException, Query
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import (
    BASE_DIR,
    get_db,
    init_db,
    create_emergency_backup,
    _generate_unique_pins,
    get_boat_classes,
    upsert_boat_class,
)
from scoring_engine import (
    PENALTY_CODES_INFO,
    validate_race_protocols,
    calculate_class_standings,
    export_standings_csv,
    export_standings_html,
    export_standings_docx,
    export_sailingraces_lists,
    generate_crew_swap_table,
    distribute_fleets_snake,
    parse_hms_to_seconds,
)

TRACKS_DIR = os.path.join(BASE_DIR, "saved_tracks")
AUDIO_DIR = os.path.join(BASE_DIR, "judge_audio")
os.makedirs(TRACKS_DIR, exist_ok=True)
os.makedirs(AUDIO_DIR, exist_ok=True)

init_db()

app = FastAPI(title="PaRUS Regatta & Telemetry Platform v3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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
        intersect = ((yi > lat) != (yj > lat)) and (
            lon < (xj - xi) * (lat - yi) / ((yj - yi) if abs(yj - yi) > 1e-12 else 1e-12) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside


def signed_dist_to_line_m(
    boat_lat: float,
    boat_lon: float,
    a_lat: float,
    a_lon: float,
    b_lat: float,
    b_lon: float,
    course_side_lat: float,
    course_side_lon: float,
) -> float:
    ref = math.radians((a_lat + b_lat) / 2.0)
    m_lat = 111132.0
    m_lon = 111320.0 * math.cos(ref)
    bx, by = (boat_lon - b_lon) * m_lon, (boat_lat - b_lat) * m_lat
    ax, ay = (a_lon - b_lon) * m_lon, (a_lat - b_lat) * m_lat
    cx, cy = (course_side_lon - b_lon) * m_lon, (course_side_lat - b_lat) * m_lat
    line_len = math.hypot(ax, ay)
    if line_len < 0.5:
        return 0.0
    cb = (ax * by - ay * bx) / line_len
    cc = (ax * cy - ay * cx) / line_len
    return abs(cb) if (cb * cc) > 0 else -abs(cb)


class ConnectionManager:
    def __init__(self) -> None:
        self.channels: Dict[str, Dict[str, WebSocket]] = {}
        self.dirty: bool = True

    async def connect(self, ws: WebSocket, role: str, client_id: str) -> None:
        await ws.accept()
        self.channels.setdefault(role, {})[client_id] = ws
        self.dirty = True

    def disconnect(self, role: str, client_id: str) -> None:
        if role in self.channels:
            self.channels[role].pop(client_id, None)
        self.dirty = True

    async def send_to_role(self, role: str, msg: dict) -> None:
        dead = []
        for cid, ws in list(self.channels.get(role, {}).items()):
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(role, cid)

    async def send_to_client(self, role: str, client_id: str, msg: dict) -> None:
        ws = self.channels.get(role, {}).get(client_id)
        if ws:
            try:
                await ws.send_json(msg)
            except Exception:
                self.disconnect(role, client_id)

    async def broadcast_all(self, msg: dict) -> None:
        for role in list(self.channels.keys()):
            await self.send_to_role(role, msg)


manager = ConnectionManager()


def build_full_state() -> Dict[str, Any]:
    conn = get_db()
    st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (st["active_regatta_id"],)).fetchone()
    t_rows = conn.execute("SELECT * FROM live_telemetry ORDER BY sail_number ASC").fetchall()
    conn.close()

    now = time.time()
    boats: Dict[str, Any] = {}
    judges: Dict[str, Any] = {}
    for r in t_rows:
        telem = json.loads(r["telemetry_json"] or "{}")
        age = now - (r["last_seen"] or 0)
        conn_st = "ONLINE" if age < 10 else ("WEAK" if age < 45 else "OFFLINE")
        item = {
            "client_id": r["client_id"],
            "boat_id": r["client_id"],
            "role": r["role"],
            "sail_number": r["sail_number"] or r["client_id"],
            "helm_name": r["helm_name"] or "Спортсмен",
            "boat_class": r["boat_class"] or "Оптимист",
            "battery": r["battery"],
            "connection_status": conn_st,
            "track_uploaded": bool(r["track_uploaded"]),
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
            "is_running": bool(st["is_running"]),
            "active_regatta_id": st["active_regatta_id"],
            "race_number": st["race_number"],
            "status": st["race_status"],
            "start_timestamp": st["start_timestamp"],
            "prep_duration_sec": st["prep_duration_sec"],
            "prep_flag": st["prep_flag"],
            "wind_dir_deg": st["wind_dir_deg"],
            "wind_speed_kts": st["wind_speed_kts"],
            "wind_mode": st["wind_mode"],
            "wind_sensor_override": bool(st["wind_sensor_override"]),
            "pins": json.loads(st["pins_json"] or "{}"),
            "marks": json.loads(st["marks_json"] or "{}"),
            "boundary": json.loads(st["boundary_json"] or "[]"),
            "routes": json.loads(st["routes_json"] or "{}"),
            "umpire_events": json.loads(st["umpire_events_json"] or "[]")[-20:],
        },
        "boats": boats,
        "judges": judges,
    }


async def broadcast_loop() -> None:
    """Широковещательная рассылка телеметрии батчами ~1.5 Гц для поддержки 50+ яхт."""
    while True:
        await asyncio.sleep(0.65)
        if manager.dirty and any(manager.channels.values()):
            manager.dirty = False
            try:
                state = build_full_state()
                await manager.broadcast_all(state)
            except Exception:
                pass


@app.on_event("startup")
async def on_startup() -> None:
    asyncio.create_task(broadcast_loop())


# === СТАТИЧЕСКИЕ ФАЙЛЫ ВЕБ-ПУЛЬТА ===
@app.get("/")
async def serve_index():
    return FileResponse(os.path.join(BASE_DIR, "index.html"))


@app.get("/style.css")
async def serve_css():
    return FileResponse(os.path.join(BASE_DIR, "style.css"))


@app.get("/app.js")
async def serve_js():
    return FileResponse(os.path.join(BASE_DIR, "app.js"))


@app.get("/favicon.ico")
async def serve_favicon():
    return Response(status_code=204)


@app.get("/api/state")
async def api_get_state():
    return build_full_state()


@app.get("/api/classes")
async def api_get_classes():
    return get_boat_classes()


@app.post("/api/classes")
async def api_add_class(payload: dict):
    name = (payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Не указано название класса")
    upsert_boat_class(name, payload)
    return {"status": "ok", "classes": get_boat_classes()}


# === ЖИЗНЕННЫЙ ЦИКЛ РЕГАТЫ И PIN-ДОСТУП ===
@app.post("/api/regatta/start")
async def api_start_regatta(payload: Optional[dict] = None):
    pins = _generate_unique_pins()
    reg_id = int((payload or {}).get("regatta_id") or 1)
    conn = get_db()
    conn.execute(
        "UPDATE regatta_state SET is_running = 1, active_regatta_id = ?, pins_json = ? WHERE id = 1",
        (reg_id, json.dumps(pins, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()
    create_emergency_backup()
    manager.dirty = True
    return {"status": "started", "pins": pins, "lan_ip": get_local_lan_ip(), "port": 8000}


@app.post("/api/regatta/stop")
async def api_stop_regatta():
    conn = get_db()
    conn.execute("UPDATE regatta_state SET is_running = 0, race_status = 'FINISHED' WHERE id = 1")
    conn.commit()
    conn.close()
    create_emergency_backup()
    await manager.broadcast_all({"type": "CMD", "command": "REGATTA_STOPPED"})
    manager.dirty = True
    return {"status": "stopped"}


@app.post("/api/auth/pin")
async def api_auth_pin(payload: dict):
    pin = str(payload.get("pin") or "").strip()
    conn = get_db()
    st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (st["active_regatta_id"],)).fetchone()
    conn.close()

    pins: Dict[str, str] = json.loads(st["pins_json"] or "{}")
    matched_role = None
    for role_key, role_pin in pins.items():
        if str(role_pin) == pin:
            matched_role = role_key
            break

    if not matched_role:
        raise HTTPException(status_code=403, detail="Неверный PIN-код регаты или роли")

    return {
        "status": "ok",
        "role": matched_role,
        "is_running": bool(st["is_running"]),"regatta_id": st["active_regatta_id"],
"regatta_name": reg["name"] if reg else "PaRUS Regatta",
"lan_ip": get_local_lan_ip(),
"port": 8000,
"race": {
"race_number": st["race_number"],
"prep_duration_sec": st["prep_duration_sec"],
"prep_flag": st["prep_flag"],
"marks": json.loads(st["marks_json"] or "{}"),
"boundary": json.loads(st["boundary_json"] or "[]"),
},
}

=== УПРАВЛЕНИЕ РЕГАТАМИ, КЛАССАМИ, УЧАСТНИКАМИ И ПРОТОКОЛАМИ (ОФИС РЕГАТЫ) ===

@app.get("/api/regattas")
async def api_list_regattas():
conn = get_db()
rows = conn.execute("SELECT * FROM regattas ORDER BY id DESC").fetchall()
conn.close()
return {"regattas": [dict(r) for r in rows]}
@app.post("/api/regattas")
async def api_create_regatta(payload: dict):
conn = get_db()
cur = conn.cursor()
cur.execute(
"""INSERT INTO regattas (name, place, dates, regatta_type, lang, chief_judge_name, chief_secretary_name, cup_formula, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
payload.get("name") or "Новая регата",
payload.get("place") or "оз. Синара",
payload.get("dates") or datetime.now().strftime("%d.%m.%Y"),
payload.get("regatta_type") or "SPORT",
payload.get("lang") or "RU",
payload.get("chief_judge_name") or "",
payload.get("chief_secretary_name") or "",
payload.get("cup_formula") or "MUL",
time.time(),
),
)
rid = cur.lastrowid
cur.execute(
"INSERT INTO regatta_classes (regatta_id, name, short_codes, boat_spec_key) VALUES (?, ?, ?, ?)",
(rid, payload.get("default_class") or "Оптимист", "ОПТ;OPT", payload.get("default_class") or "Оптимист"),
)
cur.execute(
"INSERT INTO races (regatta_id, name, race_order, included, start_date) VALUES (?, 'Гонка 1', 1, 1, ?)",
(rid, datetime.now().strftime("%d-%m-%Y")),
)
conn.execute("UPDATE regatta_state SET active_regatta_id = ? WHERE id = 1", (rid,))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok", "regatta_id": rid}
@app.patch("/api/regattas/{regatta_id}")
async def api_update_regatta(regatta_id: int, payload: dict):
allowed = {
"name", "place", "dates", "regatta_type", "lang", "chief_judge_name",
"chief_secretary_name", "et_calc_prec", "et_out_prec", "ct_calc_prec",
"ct_out_prec", "pts_out_prec", "finish_multi_rule", "allow_multi_rdga",
"cup_formula", "cup_sub_mode", "unique_key_mode",
}
updates = {k: v for k, v in payload.items() if k in allowed}
if updates:
conn = get_db()
sql = "UPDATE regattas SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?"
conn.execute(sql, tuple(list(updates.values()) + [regatta_id]))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok"}
@app.get("/api/regattas/{regatta_id}/full")
async def api_regatta_full(regatta_id: int):
conn = get_db()
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
if not reg:
conn.close()
raise HTTPException(status_code=404, detail="Регата не найдена")
classes = [dict(r) for r in conn.execute("SELECT * FROM regatta_classes WHERE regatta_id = ? ORDER BY sort_order ASC, id ASC", (regatta_id,)).fetchall()]
entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
races = [dict(r) for r in conn.execute("SELECT * FROM races WHERE regatta_id = ? ORDER BY race_order ASC, id ASC", (regatta_id,)).fetchall()]
conn.close()
return {"regatta": dict(reg), "classes": classes, "entries": entries, "races": races, "penalty_codes": PENALTY_CODES_INFO}
@app.post("/api/regattas/{regatta_id}/classes")
async def api_add_regatta_class(regatta_id: int, payload: dict):
conn = get_db()
cur = conn.cursor()
cur.execute(
"""INSERT INTO regatta_classes (
regatta_id, name, short_codes, boat_spec_key, scoring_system, bonus_first,
handicap_formula, is_summary_group, is_board_class, has_crew_swap,
fleet_mode, sub_1, sub_2, sub_3, sub_4, discards_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
regatta_id,
payload.get("name") or "Новый класс",
payload.get("short_codes") or "",
payload.get("boat_spec_key") or payload.get("name") or "Оптимист",
payload.get("scoring_system") or "LINEAR",
int(bool(payload.get("bonus_first"))),
payload.get("handicap_formula") or "NONE",
int(bool(payload.get("is_summary_group"))),
int(bool(payload.get("is_board_class"))),
int(bool(payload.get("has_crew_swap"))),
payload.get("fleet_mode") or "NONE",
payload.get("sub_1") or "",
payload.get("sub_2") or "",
payload.get("sub_3") or "",
payload.get("sub_4") or "",
json.dumps(payload.get("discards") or [0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2]),
),
)
cid = cur.lastrowid
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok", "class_id": cid}
@app.delete("/api/classes/{class_id}")
async def api_delete_class(class_id: int):
conn = get_db()
conn.execute("DELETE FROM regatta_classes WHERE id = ?", (class_id,))
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/entries")
async def api_add_entry(regatta_id: int, payload: dict):
conn = get_db()
cur = conn.cursor()
cls_id = payload.get("class_id")
if not cls_id:
row = conn.execute("SELECT id FROM regatta_classes WHERE regatta_id = ? LIMIT 1", (regatta_id,)).fetchone()
cls_id = row["id"] if row else 1
sail_num = (payload.get("sail_number") or "").strip().upper()
cur.execute(
"""INSERT INTO entries (
regatta_id, class_id, country, sail_number, boat_name, boat_type,
helm_name, helm_birth_year, helm_gender, helm_rank, vfps_id,
crew_json, city, team, coach, status, handicap_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
regatta_id,
int(cls_id),
(payload.get("country") or "RUS").upper(),
sail_num,
payload.get("boat_name") or "",
payload.get("boat_type") or "",
payload.get("helm_name") or "",
str(payload.get("helm_birth_year") or ""),
payload.get("helm_gender") or "М",
payload.get("helm_rank") or "",
str(payload.get("vfps_id") or ""),
json.dumps(payload.get("crew") or [], ensure_ascii=False),
payload.get("city") or "",
payload.get("team") or "",
payload.get("coach") or "",
payload.get("status") or "APPROVED",
json.dumps(payload.get("handicap") or {}, ensure_ascii=False),
),
)
eid = cur.lastrowid
# Автопополнение справочника яхтсменов
if payload.get("helm_name"):
ex = conn.execute("SELECT id FROM sailors_catalog WHERE full_name = ?", (payload["helm_name"],)).fetchone()
if not ex:
cur.execute(
"""INSERT INTO sailors_catalog (vfps_id, full_name, birth_year, gender, sport_rank, city, team, coach, default_sail)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
str(payload.get("vfps_id") or ""),
payload["helm_name"],
str(payload.get("helm_birth_year") or ""),
payload.get("helm_gender") or "М",
payload.get("helm_rank") or "",
payload.get("city") or "",
payload.get("team") or "",
payload.get("coach") or "",
sail_num,
),
)
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok", "entry_id": eid}
@app.patch("/api/entries/{entry_id}")
async def api_update_entry(entry_id: int, payload: dict):
allowed = {
"country", "sail_number", "boat_name", "boat_type", "helm_name", "helm_birth_year",
"helm_gender", "helm_rank", "vfps_id", "city", "team", "coach", "fleet_color",
"status", "shore_state", "measured_ok", "measurement_notes", "overall_note",
}
updates = {k: v for k, v in payload.items() if k in allowed}
if "handicap" in payload:
updates["handicap_json"] = json.dumps(payload["handicap"], ensure_ascii=False)
if "manual_override" in payload:
updates["manual_override_json"] = json.dumps(payload["manual_override"], ensure_ascii=False)
if updates:
conn = get_db()
sql = "UPDATE entries SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?"
conn.execute(sql, tuple(list(updates.values()) + [entry_id]))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok"}
@app.delete("/api/entries/{entry_id}")
async def api_delete_entry(entry_id: int):
conn = get_db()
conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}

=== ГОНКИ И 4 ТИПА ПРОТОКОЛОВ ===

@app.post("/api/regattas/{regatta_id}/races")
async def api_add_race(regatta_id: int, payload: dict):
conn = get_db()
cnt = conn.execute("SELECT COUNT(*) as c FROM races WHERE regatta_id = ?", (regatta_id,)).fetchone()["c"]
cur = conn.cursor()
cur.execute(
"""INSERT INTO races (regatta_id, name, race_order, included, non_discardable, is_medal_race, wind_info, start_date, class_params_json, cup_stage_json)
VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?)""",
(
regatta_id,
payload.get("name") or f"Гонка {cnt + 1}",
cnt + 1,
int(bool(payload.get("non_discardable"))),
int(bool(payload.get("is_medal_race"))),
payload.get("wind_info") or "",
payload.get("start_date") or datetime.now().strftime("%d-%m-%Y"),
json.dumps(payload.get("class_params") or {}, ensure_ascii=False),
json.dumps(payload.get("cup_stage") or {}, ensure_ascii=False),
),
)
rid = cur.lastrowid
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok", "race_id": rid}
@app.patch("/api/races/{race_id}")
async def api_update_race(race_id: int, payload: dict):
allowed = {"name", "race_order", "included", "non_discardable", "is_medal_race", "medal_tiebreak", "wind_info", "start_date"}
updates = {k: v for k, v in payload.items() if k in allowed}
if "class_params" in payload:
updates["class_params_json"] = json.dumps(payload["class_params"], ensure_ascii=False)
if "cup_stage" in payload:
updates["cup_stage_json"] = json.dumps(payload["cup_stage"], ensure_ascii=False)
if updates:
conn = get_db()
sql = "UPDATE races SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?"
conn.execute(sql, tuple(list(updates.values()) + [race_id]))
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}
@app.delete("/api/races/{race_id}")
async def api_delete_race(race_id: int):
conn = get_db()
conn.execute("DELETE FROM races WHERE id = ?", (race_id,))
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}
@app.get("/api/races/{race_id}/protocols")
async def api_get_protocols(race_id: int):
conn = get_db()
race = conn.execute("SELECT * FROM races WHERE id = ?", (race_id,)).fetchone()
if not race:
conn.close()
raise HTTPException(status_code=404, detail="Гонка не найдена")
rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC, id ASC", (race_id,)).fetchall()
conn.close()
grouped = {"ZONE": [], "START": [], "FINISH": [], "PROTEST": []}
for r in rows:
grouped.setdefault(r["protocol_type"], []).append(dict(r))
errors = validate_race_protocols(race["regatta_id"], race_id)
return {"race": dict(race), "protocols": grouped, "errors": errors}
@app.post("/api/races/{race_id}/protocols/{protocol_type}")
async def api_save_protocol(race_id: int, protocol_type: str, payload: dict):
ptype = protocol_type.upper()
if ptype not in ("ZONE", "START", "FINISH", "PROTEST"):
raise HTTPException(status_code=400, detail="Неверный тип протокола")
rows: List[Dict[str, Any]] = payload.get("rows") or []
conn = get_db()
conn.execute("DELETE FROM race_protocols WHERE race_id = ? AND protocol_type = ?", (race_id, ptype))
for idx, r in enumerate(rows, start=1):
sn = (r.get("sail_number") or "").strip().upper()
if not sn and not r.get("entry_id"):
continue
conn.execute(
"""INSERT INTO race_protocols (
race_id, protocol_type, row_order, entry_id, country, sail_number,
class_code, finish_time_str, elapsed_sec, laps, penalty_code, penalty_value, rdg_shift, note
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
race_id,
ptype,
idx,
r.get("entry_id"),
(r.get("country") or "RUS").upper(),
sn,
r.get("class_code") or "",
r.get("finish_time_str") or "",
float(r.get("elapsed_sec") or 0.0),
int(r.get("laps") or 1),
(r.get("penalty_code") or "").strip().upper(),
str(r.get("penalty_value") or "").strip(),
int(bool(r.get("rdg_shift"))),
r.get("note") or "",
),
)
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}

=== ПОДСЧЕТ РЕЗУЛЬТАТОВ, ПЕРЕСАДКИ, ФЛОТЫ И ЭКСПОРТ ===

@app.get("/api/regattas/{regatta_id}/standings/{class_id}")
async def api_get_standings(regatta_id: int, class_id: int, sub: Optional[str] = None):
return calculate_class_standings(regatta_id, class_id, sub_filter=sub)
@app.post("/api/regattas/{regatta_id}/classes/{class_id}/crew_swap")
async def api_crew_swap(regatta_id: int, class_id: int, payload: dict):
num_races = int(payload.get("num_races") or 6)
conn = get_db()
entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC", (regatta_id, class_id)).fetchall()]
conn.close()
return {"schedule": generate_crew_swap_table(entries, num_races)}
@app.post("/api/regattas/{regatta_id}/classes/{class_id}/fleets_snake")
async def api_fleets_snake(regatta_id: int, class_id: int, payload: dict):
num_fleets = int(payload.get("num_fleets") or 2)
conn = get_db()
entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC", (regatta_id, class_id)).fetchall()]
assign = distribute_fleets_snake(entries, num_fleets)
for eid, color in assign.items():
conn.execute("UPDATE entries SET fleet_color = ? WHERE id = ?", (color, eid))
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok", "assignments": assign}
@app.get("/api/regattas/{regatta_id}/export/{class_id}")
async def api_export_protocol(
regatta_id: int,
class_id: int,
fmt: str = Query("csv_utf8"),
sub: Optional[str] = None,
):
data = calculate_class_standings(regatta_id, class_id, sub_filter=sub)
if "error" in data:
raise HTTPException(status_code=404, detail=data["error"])
if fmt == "csv_win1251":
raw = export_standings_csv(data, encoding="cp1251")
return Response(content=raw, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=Protocol_SR_{class_id}.csv"})
if fmt == "html":
html = export_standings_html(data)
return HTMLResponse(content=html)
if fmt == "docx":
doc_bytes = export_standings_docx(data)
return Response(
content=doc_bytes,
media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
headers={"Content-Disposition": f"attachment; filename=Protocol_PaRUS_{class_id}.docx"},
)
raw = export_standings_csv(data, encoding="utf-8-sig")
return Response(content=raw, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename=Protocol_PaRUS_{class_id}.csv"})
@app.get("/api/sailingraces/lists")
async def api_export_sr_lists():
s_bytes, y_bytes = export_sailingraces_lists()
return {
"sailors_list_b64": s_bytes.decode("cp1251", errors="replace"),
"offshore_list_b64": y_bytes.decode("cp1251", errors="replace"),
}
@app.post("/api/regattas/{regatta_id}/import_entries")
async def api_import_entries(regatta_id: int, class_id: int = Form(...), file: UploadFile = File(...)):
raw = await file.read()
text = None
for enc in ("utf-8-sig", "cp1251", "utf-8"):
try:
text = raw.decode(enc)
break
except Exception:
continue
if not text:
raise HTTPException(status_code=400, detail="Не удалось декодировать файл")
delim = ";" if ";" in text.splitlines()[0] else ","
reader = csv.DictReader(io.StringIO(text), delimiter=delim)
conn = get_db()
added = 0
for row in reader:
norm = {str(k or "").strip().lower(): str(v or "").strip() for k, v in row.items()}
sail = norm.get("sailnumber") or norm.get("парус") or norm.get("sail") or norm.get("номер паруса") or ""
helm = norm.get("helm") or norm.get("рулевой") or norm.get("фио") or norm.get("name") or ""
boat_name = norm.get("boatname") or norm.get("название яхты") or norm.get("яхта") or ""
if not sail and not helm and not boat_name:
continue
hcap = {}
for hk in ("roundmain", "rounda", "roundb", "loopa", "loopb", "upwinda", "upwindb", "downwinda", "downwindb", "olympa", "olympb", "orc_tot", "orc_tod", "pn", "tmf"):
if hk in norm and norm[hk]:
hcap[hk] = norm[hk]
conn.execute(
"""INSERT INTO entries (regatta_id, class_id, country, sail_number, boat_name, helm_name, helm_birth_year, helm_rank, vfps_id, city, team, coach, status, handicap_json)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'APPROVED', ?)""",
(
regatta_id,
class_id,
(norm.get("country") or norm.get("страна") or "RUS").upper(),
sail.upper(),
boat_name,
helm,
norm.get("birth") or norm.get("год р.") or norm.get("год рождения") or "",
norm.get("rank") or norm.get("разряд") or "",
norm.get("vfps_id") or norm.get("id вфпс") or "",
norm.get("city") or norm.get("город") or "",
norm.get("team") or norm.get("команда") or "",
norm.get("coach") or norm.get("тренер") or "",
json.dumps(hcap, ensure_ascii=False),
),
)
added += 1
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok", "imported": added}
@app.get("/api/catalogs")
async def api_get_catalogs():
conn = get_db()
sailors = [dict(r) for r in conn.execute("SELECT * FROM sailors_catalog ORDER BY full_name ASC").fetchall()]
yachts = [dict(r) for r in conn.execute("SELECT * FROM yachts_catalog ORDER BY sail_number ASC").fetchall()]
conn.close()
return {"sailors": sailors, "yachts": yachts}

=== УПРАВЛЕНИЕ ГОНКОЙ НА ВОДЕ, ДИСТАНЦИЕЙ, BOUNDARY, АМПАЙРАМИ И ОБМЕРОМ ===

class RaceCommand(BaseModel):
action: str
value: Optional[dict] = None
@app.post("/api/race/command")
async def api_race_command(cmd: RaceCommand):
conn = get_db()
st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
now = time.time()
if cmd.action == "UPDATE_MARK" and cmd.value:
k = cmd.value.get("key")
if k:
if k not in marks:
marks[k] = {"lat": float(cmd.value["lat"]), "lon": float(cmd.value["lon"]), "name": cmd.value.get("name", k), "round": cmd.value.get("round", "PORT")}
else:
marks[k]["lat"] = float(cmd.value["lat"])
marks[k]["lon"] = float(cmd.value["lon"])
if "round" in cmd.value:
marks[k]["round"] = cmd.value["round"]
if "name" in cmd.value:
marks[k]["name"] = cmd.value["name"]
conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
elif cmd.action == "SET_BOUNDARY" and cmd.value is not None:
pts = cmd.value.get("points") or []
conn.execute("UPDATE regatta_state SET boundary_json = ? WHERE id = 1", (json.dumps(pts),))
elif cmd.action == "SET_WIND" and cmd.value:
conn.execute(
"UPDATE regatta_state SET wind_mode = ?, wind_dir_deg = ?, wind_speed_kts = ?, wind_sensor_override = ? WHERE id = 1",
(
cmd.value.get("mode", st["wind_mode"]),
float(cmd.value.get("dir", st["wind_dir_deg"])),
float(cmd.value.get("speed", st["wind_speed_kts"])),
int(bool(cmd.value.get("sensor_override", st["wind_sensor_override"]))),
),
)
elif cmd.action == "START_TIMER":
sec = int((cmd.value or {}).get("seconds", 300))
flag = str((cmd.value or {}).get("prep_flag", st["prep_flag"] or "P")).upper()
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = ''")
conn.execute(
"UPDATE regatta_state SET race_status = 'STARTING', start_timestamp = ?, prep_duration_sec = ?, prep_flag = ? WHERE id = 1",
(now + sec, sec, flag),
)
await manager.broadcast_all({"type": "CMD", "command": "START_SIGNAL", "seconds": sec, "prep_flag": flag})
elif cmd.action == "GENERAL_RECALL":
conn.execute("UPDATE regatta_state SET race_status = 'GENERAL_RECALL', start_timestamp = 0 WHERE id = 1")
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = ''")
await manager.broadcast_all({"type": "CMD", "command": "GENERAL_RECALL"})
elif cmd.action == "CLEAR_OCS" and cmd.value:
bid = cmd.value.get("boat_id")
if bid:
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = '' WHERE client_id = ?", (bid,))
elif cmd.action == "UMPIRE_DECISION" and cmd.value:
events = json.loads(st["umpire_events_json"] or "[]")
ev = {
"ts": now,
"sail_number": cmd.value.get("sail_number", ""),
"flag": cmd.value.get("flag", "GREEN_WHITE"),
"turns": int(cmd.value.get("turns") or 0),
"rule": cmd.value.get("rule", ""),
"note": cmd.value.get("note", ""),
"lat": cmd.value.get("lat"),
"lon": cmd.value.get("lon"),
}
events.append(ev)
conn.execute("UPDATE regatta_state SET umpire_events_json = ? WHERE id = 1", (json.dumps(events[-50:], ensure_ascii=False),))
if ev["sail_number"]:
conn.execute(
"UPDATE live_telemetry SET active_penalty_turns = ? WHERE sail_number = ?",
(ev["turns"], ev["sail_number"]),
)
await manager.broadcast_all({"type": "UMPIRE_EVENT", "event": ev})
elif cmd.action == "RESET_RACE":
conn.execute("UPDATE regatta_state SET race_status = 'PREPARATION', start_timestamp = 0 WHERE id = 1")
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = '', boundary_violation = 0, active_penalty_turns = 0")
elif cmd.action == "REQUEST_ALL_TRACKS":
await manager.send_to_role("racer", {"type": "CMD", "command": "UPLOAD_AND_STOP"})
elif cmd.action == "REQUEST_BOAT_TRACK" and cmd.value:
await manager.send_to_client("racer", cmd.value.get("boat_id", ""), {"type": "CMD", "command": "UPLOAD_AND_STOP"})
elif cmd.action == "WAKE_ALL_BOATS":
await manager.send_to_role("racer", {"type": "CMD", "command": "WAKE_UP"})
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok"}
@app.post("/api/course/config")
async def api_course_config(cfg: dict):
conn = get_db()
st = conn.execute("SELECT marks_json FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
if "add_mark" in cfg:
n = len([k for k in marks if k.startswith("mark_")]) + 1
marks[f"mark_{n}"] = {"lat": 56.0915 + n * 0.001, "lon": 60.7302, "name": f"Знак {n}", "round": "PORT"}
if "del_mark" in cfg and cfg["del_mark"] in marks:
del marks[cfg["del_mark"]]
if "split_rc" in cfg:
if cfg["split_rc"] and "finish_rc" not in marks:
marks["finish_rc"] = {"lat": 56.0885, "lon": 60.7330, "name": "Финиш ГК", "round": "STBD"}
elif not cfg["split_rc"] and "finish_rc" in marks:
del marks["finish_rc"]
conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok"}
@app.post("/api/course/routes")
async def api_save_routes(payload: dict):
conn = get_db()
conn.execute("UPDATE regatta_state SET routes_json = ? WHERE id = 1", (json.dumps(payload, ensure_ascii=False),))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "ok"}

=== ФИНИШНЫЙ СУДЬЯ (ГОЛОС/ТЕКСТ), МЕРИТЕЛЬ, БЕРЕГОВОЙ СУДЬЯ И ЗАГРУЗКА ТРЕКОВ ===

@app.post("/api/judge/log")
async def api_add_judge_log(payload: dict):
conn = get_db()
conn.execute(
"INSERT INTO judge_logs (created_at, role, race_number, sail_number, payload_json) VALUES (?, ?, ?, ?, ?)",
(
time.time(),
payload.get("role") or "judge",
int(payload.get("race_number") or 1),
(payload.get("sail_number") or "").upper(),
json.dumps(payload, ensure_ascii=False),
),
)
if payload.get("role") == "shore_judge" and payload.get("sail_number"):
conn.execute(
"UPDATE entries SET shore_state = ? WHERE sail_number = ?",
(payload.get("shore_state", "ON_WATER"), payload["sail_number"].upper()),
)
if payload.get("role") == "measurer" and payload.get("sail_number"):
conn.execute(
"UPDATE entries SET measured_ok = ?, measurement_notes = ? WHERE sail_number = ?",
(int(bool(payload.get("measured_ok", True))), payload.get("notes", ""), payload["sail_number"].upper()),
)
conn.commit()
conn.close()
create_emergency_backup()
return {"status": "ok"}
@app.get("/api/judge/logs")
async def api_get_judge_logs(role: Optional[str] = None):
conn = get_db()
if role:
rows = conn.execute("SELECT * FROM judge_logs WHERE role = ? ORDER BY id DESC LIMIT 100", (role,)).fetchall()
else:
rows = conn.execute("SELECT * FROM judge_logs ORDER BY id DESC LIMIT 100").fetchall()
conn.close()
return {"logs": [dict(r) for r in rows]}
@app.post("/api/judge/finish_audio")
async def api_upload_finish_audio(
sail_transcript: str = Form(""),
race_number: int = Form(1),
audio: Optional[UploadFile] = File(None),
):
saved_audio = ""
if audio and audio.filename:
raw = await audio.read()
fname = f"finish_r{race_number}{datetime.now().strftime('%H%M%S')}{os.path.basename(audio.filename)}"
with open(os.path.join(AUDIO_DIR, fname), "wb") as f:
f.write(raw)
saved_audio = fname
conn = get_db()
conn.execute(
"INSERT INTO judge_logs (created_at, role, race_number, sail_number, payload_json) VALUES (?, 'finish_judge', ?, '', ?)",
(time.time(), race_number, json.dumps({"transcript": sail_transcript, "audio_file": saved_audio, "ts_str": datetime.now().strftime("%H:%M:%S")}, ensure_ascii=False)),
)
conn.commit()
conn.close()
return {"status": "ok", "audio_file": saved_audio}
@app.post("/upload_track/{boat_id}")
async def api_upload_track(boat_id: str, file: UploadFile = File(...)):
raw = await file.read()
if file.filename and file.filename.endswith(".gz"):
raw = gzip.decompress(raw)
txt = raw.decode("utf-8", errors="ignore")
safe_id = "".join(c for c in boat_id if c.isalnum() or c in ("-", ""))
out = os.path.join(TRACKS_DIR, f"{safe_id}{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
lines = [l.strip() for l in txt.splitlines() if l.strip()]
pts = [json.loads(l) for l in lines if l.startswith("{")] if len(lines) > 1 else []
with open(out, "w", encoding="utf-8") as f:
if pts:
json.dump({"boat_id": boat_id, "points": pts}, f, ensure_ascii=False)
else:
f.write(txt)
conn = get_db()
conn.execute("UPDATE live_telemetry SET track_uploaded = 1 WHERE client_id = ?", (boat_id,))
conn.commit()
conn.close()
manager.dirty = True
return {"status": "saved", "file": os.path.basename(out)}
@app.get("/api/tracks")
async def api_list_tracks():
return {"tracks": sorted([f for f in os.listdir(TRACKS_DIR) if f.endswith(".json")], reverse=True)}
@app.get("/api/tracks/{fn}")
async def api_get_track(fn: str):
return FileResponse(os.path.join(TRACKS_DIR, os.path.basename(fn)))

=== WEBSOCKET ШЛЮЗ ТЕЛЕМЕТРИИ (ЯХТЫ И СУДЕЙСКИЕ КАТЕРА) ===

@app.websocket("/ws/{role}/{client_id}")
async def ws_endpoint(ws: WebSocket, role: str, client_id: str):
await manager.connect(ws, role, client_id)
await ws.send_json(build_full_state())
try:
while True:
data = await ws.receive_json()
msg_type = data.get("type")
now = time.time()
if msg_type == "TELEMETRY":
conn = get_db()
st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
boundary = json.loads(st["boundary_json"] or "[]")
lat = float(data.get("lat") or 0.0)
lon = float(data.get("lon") or 0.0)
sail_num = (data.get("sail_number") or client_id).upper()
helm_name = data.get("helm_name") or "Спортсмен"
b_class = data.get("boat_class") or "Оптимист"
bat = int(data.get("battery") or 100)
prev = conn.execute("SELECT auto_ocs_flag FROM live_telemetry WHERE client_id = ?", (client_id,)).fetchone()
ocs_flag = prev["auto_ocs_flag"] if prev else ""
bnd_viol = 0
if role == "racer" and lat and lon:
if boundary and not point_in_polygon(lat, lon, boundary):
bnd_viol = 1
# Автодетектор фальстартов OCS / UFD / BFD по ППГ Пр. 30
rc = marks.get("rc_boat")
pin = marks.get("start_pin")
m1 = marks.get("mark_1")
start_ts = float(st["start_timestamp"] or 0.0)
if rc and pin and m1 and start_ts > 0 and not ocs_flag:
rem = start_ts - now
flag = (st["prep_flag"] or "P").upper()
# Правило 30.3 (U / Black Flag) действует в последнюю минуту; P/I/Z — в момент старта
window = 60.0 if flag in ("U", "BLACK", "BFD", "UFD") else 2.5
if -1.5 <= rem <= window:
dist_line = signed_dist_to_line_m(
lat, lon, rc["lat"], rc["lon"], pin["lat"], pin["lon"], m1["lat"], m1["lon"]
)
if dist_line > 0.3:
ocs_flag = "BFD" if flag in ("BLACK", "BFD") else ("UFD" if flag in ("U", "UFD") else "OCS")
conn.execute(
"""INSERT INTO live_telemetry (
client_id, role, sail_number, helm_name, boat_class, battery,
last_seen, auto_ocs_flag, boundary_violation, telemetry_json
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(client_id) DO UPDATE SET
role=excluded.role,
sail_number=excluded.sail_number,
helm_name=excluded.helm_name,
boat_class=excluded.boat_class,
battery=excluded.battery,
last_seen=excluded.last_seen,
auto_ocs_flag=excluded.auto_ocs_flag,
boundary_violation=excluded.boundary_violation,
telemetry_json=excluded.telemetry_json
""",
(client_id, role, sail_num, helm_name, b_class, bat, now, ocs_flag, bnd_viol, json.dumps(data, ensure_ascii=False)),
)
conn.commit()
conn.close()
manager.dirty = True
elif msg_type == "PING_MARK":
k = data.get("key")
lat = float(data.get("lat") or 0.0)
lon = float(data.get("lon") or 0.0)
if k and lat and lon:
conn = get_db()
st = conn.execute("SELECT marks_json FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
if k not in marks:
marks[k] = {"lat": lat, "lon": lon, "name": data.get("name", k), "round": "PORT"}
else:
marks[k]["lat"] = lat
marks[k]["lon"] = lon
conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
except WebSocketDisconnect:
manager.disconnect(role, client_id)
except Exception:
manager.disconnect(role, client_id)
if name == "main":
import uvicorn
uvicorn.run(app, host="0.0.0.0", port=8000)
