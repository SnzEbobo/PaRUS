import json
import math
import time
from typing import Optional
from fastapi import APIRouter, HTTPException
from database import get_db

router = APIRouter()


def init_team_match_tables() -> None:
    conn = get_db()
    c = conn.cursor()
    c.execute(
        "CREATE TABLE IF NOT EXISTS match_flights ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "regatta_id INTEGER NOT NULL, "
        "flight_no INTEGER DEFAULT 1, "
        "hull_qr TEXT NOT NULL, "
        "hull_no TEXT DEFAULT '', "
        "boat_class TEXT DEFAULT '470', "
        "team_code TEXT DEFAULT '', "
        "crew_names TEXT DEFAULT '', "
        "inspection_status TEXT DEFAULT 'OK', "
        "inspection_note TEXT DEFAULT '', "
        "checklist_json TEXT DEFAULT '{}', "
        "umpire_id TEXT DEFAULT '', "
        "updated_at REAL DEFAULT 0)"
    )
    c.execute(
        "CREATE TABLE IF NOT EXISTS mark_replace_history ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "regatta_id INTEGER NOT NULL, "
        "mark_code TEXT NOT NULL, "
        "old_lat REAL, old_lon REAL, "
        "new_lat REAL, new_lon REAL, "
        "drift_m REAL DEFAULT 0.0, "
        "ts_epoch REAL DEFAULT 0, "
        "note TEXT DEFAULT '')"
    )
    c.execute(
        "CREATE TABLE IF NOT EXISTS team_race_results ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "regatta_id INTEGER NOT NULL, "
        "format_code TEXT DEFAULT '4x4', "
        "team_a TEXT DEFAULT 'A', "
        "team_b TEXT DEFAULT 'B', "
        "finish_order_json TEXT DEFAULT '[]', "
        "score_a INTEGER DEFAULT 0, "
        "score_b INTEGER DEFAULT 0, "
        "winner TEXT DEFAULT '', "
        "locked INTEGER DEFAULT 0, "
        "created_at REAL DEFAULT 0)"
    )
    conn.commit()
    conn.close()


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return round(2.0 * r * math.asin(min(1.0, math.sqrt(a))), 1)


def score_appendix_d(format_code: str, finish_teams: list[str], team_a: str = "A", team_b: str = "B") -> dict:
    fmt = "3x3" if str(format_code).strip() == "3x3" else "4x4"
    per_team = 3 if fmt == "3x3" else 4
    total_boats = per_team * 2
    total_sum = total_boats * (total_boats + 1) // 2
    win_cap = (total_sum // 2) - 1 if total_sum % 2 == 0 else total_sum // 2

    pos_a, pos_b = [], []
    for idx, t in enumerate(finish_teams[:total_boats], start=1):
        if t == team_a and len(pos_a) < per_team:
            pos_a.append(idx)
        elif t == team_b and len(pos_b) < per_team:
            pos_b.append(idx)

    rem = [p for p in range(1, total_boats + 1) if p not in set(pos_a + pos_b)]
    proj_a = pos_a + rem[: max(0, per_team - len(pos_a))]
    proj_b = pos_b + rem[max(0, per_team - len(pos_a)) : max(0, per_team - len(pos_a)) + max(0, per_team - len(pos_b))]
    best_possible_a = sum(proj_a)
    worst_rem = list(reversed(rem))
    worst_a = sum(pos_a + worst_rem[: max(0, per_team - len(pos_a))])

    sum_a, sum_b = sum(proj_a), sum(proj_b)
    if sum_a < sum_b:
        winner = team_a
    elif sum_b < sum_a:
        winner = team_b
    else:
        winner = team_b if 1 in proj_a else team_a

    irreversible = (worst_a <= win_cap) or (best_possible_a > win_cap)
    return {
        "format": fmt,
        "total_sum": total_sum,
        "win_threshold": win_cap,
        "positions": {team_a: proj_a, team_b: proj_b},
        "scores": {team_a: sum_a, team_b: sum_b},
        "winner": winner,
        "tie_break_first_place_loses": sum_a == sum_b,
        "mathematically_irreversible": irreversible,
    }


@router.post("/api/v5/team_race/live_finish/{regatta_id}")
async def team_race_live_finish(regatta_id: int, payload: dict):
    init_team_match_tables()
    fmt = str(payload.get("format") or "4x4")
    team_a = str(payload.get("team_a") or "A")
    team_b = str(payload.get("team_b") or "B")
    order = [str(x) for x in (payload.get("finish_teams") or [])]
    res = score_appendix_d(fmt, order, team_a, team_b)
    if payload.get("save"):
        conn = get_db()
        conn.execute(
            "INSERT INTO team_race_results (regatta_id, format_code, team_a, team_b, finish_order_json, score_a, score_b, winner, locked, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (regatta_id, fmt, team_a, team_b, json.dumps(order, ensure_ascii=False), res["scores"][team_a], res["scores"][team_b], res["winner"], int(bool(res["mathematically_irreversible"])), time.time()),
        )
        conn.commit()
        conn.close()
    return {"ok": True, "regatta_id": regatta_id, **res}


@router.post("/api/v5/match/validate_format")
async def validate_match_format(payload: dict):
    crews = max(2, int(payload.get("crews") or 40))
    rounds = max(1, int(payload.get("rounds") or 2))
    zones = max(1, int(payload.get("zones") or 2))
    matches_per_zone_day = max(1, int(payload.get("matches_per_zone_day") or 24))
    crew_size = max(1, int(payload.get("crew_size") or 3))
    max_days = float(payload.get("max_days") or 5.0)

    rr_one = crews * (crews - 1) // 2
    rr_total = rr_one * rounds
    daily_cap = zones * matches_per_zone_day
    est_days = round(rr_total / daily_cap, 2)
    blocked = est_days > max_days

    groups = 4 if crews >= 24 else 2
    g_size = math.ceil(crews / groups)
    group_rr_one = groups * (g_size * (g_size - 1) // 2)
    return {
        "ok": True,
        "blocked": blocked,
        "crews": crews,
        "athletes_total": crews * crew_size,
        "rounds": rounds,
        "matches_one_round": rr_one,
        "matches_total": rr_total,
        "daily_capacity": daily_cap,
        "estimated_days": est_days,
        "recommended_format": {
            "groups": groups,
            "crews_per_group": g_size,
            "matches_one_round_grouped": group_rr_one,
            "advance_per_group": 2,
            "playoff": "QF -> SF -> Final",
            "estimated_days_grouped": round((group_rr_one + 12) / daily_cap, 2),
        },
        "mixed_fleet_course_rule": {
            "470": {"mark_code": "M1_470", "spinnaker": True, "trapeze": True, "leg_scale": 1.0},
            "LUCH": {"mark_code": "M1_LUCH", "spinnaker": False, "trapeze": False, "leg_scale": 0.62},
        },
    }


@router.post("/api/v5/match/qr_checkin/{regatta_id}")
async def qr_hull_checkin(regatta_id: int, payload: dict):
    init_team_match_tables()
    hull_qr = str(payload.get("hull_qr") or "").strip()
    if not hull_qr:
        raise HTTPException(status_code=400, detail="Отсутствует hull_qr")
    status = str(payload.get("inspection_status") or "OK").upper()
    if status not in ("OK", "CRACK", "TORN_SHEET", "BROKEN_GEAR"):
        status = "BROKEN_GEAR"
    checklist = payload.get("checklist") or {
        "spinnaker_halyard": True,
        "trapeze_wires": True,
        "sheets_blocks": True,
        "hull_dry": True,
    }
    now_t = time.time()
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO match_flights (regatta_id, flight_no, hull_qr, hull_no, boat_class, team_code, crew_names, inspection_status, inspection_note, checklist_json, umpire_id, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            regatta_id,
            int(payload.get("flight_no") or 1),
            hull_qr,
            str(payload.get("hull_no") or hull_qr),
            str(payload.get("boat_class") or "470"),
            str(payload.get("team_code") or ""),
            str(payload.get("crew_names") or ""),
            status,
            str(payload.get("inspection_note") or ""),
            json.dumps(checklist, ensure_ascii=False),
            str(payload.get("umpire_id") or ""),
            now_t,
        ),
    )
    fid = int(cur.lastrowid)
    conn.commit()
    conn.close()
    return {"ok": True, "flight_record_id": fid, "hull_qr": hull_qr, "inspection_status": status, "updated_at": now_t}


@router.post("/api/v5/match/umpire_handoff/{regatta_id}/{flight_record_id}")
async def umpire_handoff(regatta_id: int, flight_record_id: int, payload: dict):
    init_team_match_tables()
    next_ump = str(payload.get("next_umpire_id") or "").strip()
    if not next_ump:
        raise HTTPException(status_code=400, detail="Не указан next_umpire_id")
    conn = get_db()
    conn.execute(
        "UPDATE match_flights SET umpire_id = ?, updated_at = ? WHERE id = ? AND regatta_id = ?",
        (next_ump, time.time(), flight_record_id, regatta_id),
    )
    conn.commit()
    conn.close()
    return {"ok": True, "regatta_id": regatta_id, "flight_record_id": flight_record_id, "umpire_id": next_ump}


@router.post("/api/v5/course/check_drift/{regatta_id}")
async def check_buoy_drift(regatta_id: int, payload: dict):
    init_team_match_tables()
    mark_code = str(payload.get("mark_code") or "mark_1")
    cur_lat = float(payload["lat"])
    cur_lon = float(payload["lon"])
    threshold_m = float(payload.get("threshold_m") or 15.0)
    conn = get_db()
    st = conn.execute("SELECT marks_json FROM regatta_state WHERE id = 1").fetchone()
    ref_marks = json.loads((st[0] if st and st[0] else "{}"))
    ref = ref_marks.get(mark_code) or {"lat": cur_lat, "lon": cur_lon}
    ref_lat, ref_lon = float(ref["lat"]), float(ref["lon"])
    drift_m = _haversine_m(ref_lat, ref_lon, cur_lat, cur_lon)
    brg = (math.degrees(math.atan2(
        (cur_lon - ref_lon) * math.cos(math.radians(ref_lat)),
        cur_lat - ref_lat,
    )) + 360.0) % 360.0
    alert = drift_m > threshold_m
    if payload.get("log_replace") or alert:
        conn.execute(
            "INSERT INTO mark_replace_history (regatta_id, mark_code, old_lat, old_lon, new_lat, new_lon, drift_m, ts_epoch, note) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (regatta_id, mark_code, ref_lat, ref_lon, cur_lat, cur_lon, drift_m, time.time(), str(payload.get("note") or ("DRIFT_ALERT" if alert else "CHECK"))),
        )
    conn.commit()
    conn.close()
    return {"ok": True, "mark_code": mark_code, "drift_m": drift_m, "drift_bearing_deg": round(brg, 1), "alert_over_15m": alert}


@router.post("/api/v5/pk/rrs62_card/{regatta_id}")
async def build_rrs62_redress_card(regatta_id: int, payload: Optional[dict] = None):
    init_team_match_tables()
    body = payload or {}
    hull_qr = str(body.get("hull_qr") or "").strip()
    conn = get_db()
    marks = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM mark_replace_history WHERE regatta_id = ? ORDER BY id DESC LIMIT 5",
            (regatta_id,),
        ).fetchall()
    ]
    if hull_qr:
        gear = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM match_flights WHERE regatta_id = ? AND hull_qr = ? AND inspection_status != 'OK' ORDER BY id DESC LIMIT 5",
                (regatta_id, hull_qr),
            ).fetchall()
        ]
    else:
        gear = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM match_flights WHERE regatta_id = ? AND inspection_status != 'OK' ORDER BY id DESC LIMIT 5",
                (regatta_id,),
            ).fetchall()
        ]
    conn.close()
    return {
        "ok": True,
        "rule": "RRS 62 / ППГ-25 Пр. 61.4 (Исправление результата)",
        "regatta_id": regatta_id,
        "mark_replace_events": marks,
        "changeover_damage_events": gear,
    }


def init_measurer_queue_table() -> None:
    conn = get_db()
    conn.execute(
        'CREATE TABLE IF NOT EXISTS measurer_queue ('
        'id INTEGER PRIMARY KEY AUTOINCREMENT, '
        'regatta_id INTEGER NOT NULL, '
        'ticket_no TEXT NOT NULL, '
        'stream_code TEXT NOT NULL, '
        'slot_time TEXT NOT NULL, '
        'boat_class TEXT NOT NULL, '
        'sail_number TEXT NOT NULL, '
        'helm_name TEXT DEFAULT "", '
        'coach_id TEXT DEFAULT "", '
        'suit_type TEXT DEFAULT "STD", '
        'declaration_id TEXT DEFAULT "", '
        'class_flag_note TEXT DEFAULT "", '
        'status TEXT DEFAULT "WAITING", '
        'created_at REAL DEFAULT 0)'
    )
    conn.commit()
    conn.close()


def _stream_for_class(boat_class: str) -> tuple[str, str]:
    c = (boat_class or '').strip().lower()
    if c in ('оптимист', 'кадет'):
        return 'A', '08:30'
    if c in ('луч-мини', 'луч-радиал', 'луч', 'ilca'):
        return 'B', '09:30'
    return 'C', '10:50'


@router.post('/api/v5/registration/apply/{regatta_id}')
async def register_with_declaration_and_queue(regatta_id: int, payload: dict):
    init_measurer_queue_table()
    boat_class = str(payload.get('boat_class') or 'Оптимист').strip()
    sail = str(payload.get('sail_number') or '').strip().upper()
    if not sail:
        raise HTTPException(status_code=400, detail='Не указан sail_number')
    stream, base_hhmm = _stream_for_class(boat_class)
    conn = get_db()
    cnt = conn.execute('SELECT COUNT(*) FROM measurer_queue WHERE regatta_id=? AND stream_code=?', (regatta_id, stream)).fetchone()[0]
    h0, m0 = map(int, base_hhmm.split(':'))
    total_min = h0 * 60 + m0 + int(cnt) * 6
    slot_time = f'{total_min // 60:02d}:{total_min % 60:02d}'
    ticket_no = f'{stream}-{int(cnt) + 1:02d}'
    decl_id = f'DECL-{regatta_id}-{ticket_no}'
    flag_note = 'CLASS_CHECK_420_VS_4720' if boat_class == '4720' else ''
    suit = 'DRY_H3' if str(payload.get('suit_type') or '').upper() == 'DRY_H3' else 'STD'
    conn.execute(
        'INSERT INTO measurer_queue (regatta_id, ticket_no, stream_code, slot_time, boat_class, sail_number, helm_name, coach_id, suit_type, declaration_id, class_flag_note, status, created_at) '
        'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (regatta_id, ticket_no, stream, slot_time, boat_class, sail, str(payload.get('helm_name') or ''), str(payload.get('coach_id') or 'Ebobo'), suit, decl_id, flag_note, 'WAITING', time.time()),
    )
    conn.commit()
    conn.close()
    return {
        'ok': True,
        'ticket_no': ticket_no,
        'stream': stream,
        'slot_time': slot_time,
        'declaration': {
            'declaration_id': decl_id,
            'rule': 'ППГ-25 Пр. 78 / Прил. H',
            'boat_class': boat_class,
            'sail_number': sail,
            'suit_type': suit,
            'clothing_limit_kg': 10.0 if suit == 'DRY_H3' else 8.0,
            'class_flag_note': flag_note,
        },
    }


@router.get('/api/v5/measurer/queue/{regatta_id}')
async def get_measurer_queue(regatta_id: int, stream: str = 'ALL'):
    init_measurer_queue_table()
    conn = get_db()
    if stream.upper() in ('A', 'B', 'C'):
        rows = [dict(r) for r in conn.execute('SELECT * FROM measurer_queue WHERE regatta_id=? AND stream_code=? ORDER BY id', (regatta_id, stream.upper())).fetchall()]
    else:
        rows = [dict(r) for r in conn.execute('SELECT * FROM measurer_queue WHERE regatta_id=? ORDER BY stream_code, id', (regatta_id,)).fetchall()]
    conn.close()
    return {'ok': True, 'regatta_id': regatta_id, 'count': len(rows), 'queue': rows}


@router.post('/api/v5/measurer/queue/{regatta_id}/call_next')
async def call_next_measurer_ticket(regatta_id: int, payload: Optional[dict] = None):
    init_measurer_queue_table()
    stream = str((payload or {}).get('stream') or 'A').upper()
    conn = get_db()
    nxt = conn.execute('SELECT * FROM measurer_queue WHERE regatta_id=? AND stream_code=? AND status="WAITING" ORDER BY id LIMIT 1', (regatta_id, stream)).fetchone()
    if not nxt:
        conn.close()
        return {'ok': True, 'called': None}
    conn.execute('UPDATE measurer_queue SET status="CALLED" WHERE id=?', (int(nxt['id']),))
    conn.commit()
    conn.close()
    d = dict(nxt)
    d['status'] = 'CALLED'
    return {'ok': True, 'called': d}

@router.get("/match_race/pairing_sheet/{regatta_id}")
async def api_match_race_pairing_sheet(regatta_id: int, flight_no: int = 1):
    from fastapi.responses import HTMLResponse
    from v5_trener_docs import _cached_json_load
    g = _cached_json_load("rules_base/match_racing_guide_v1.json", {})
    kit = g.get("gear_and_repair_kit") or {}
    mins = int(kit.get("flight_timer_minutes") or 27)
    conn = get_db()
    rows = conn.execute("SELECT sail_display, noc_code, helm_name_ru, helm_name_en FROM regatta_entries_v2 WHERE regatta_id=? ORDER BY sail_display", (regatta_id,)).fetchall()
    conn.close()
    pairs = []
    for i in range(0, len(rows) - 1, 2):
        y, b = rows[i], rows[i + 1]
        pairs.append(f"<tr><td>{i // 2 + 1}</td><td><b>{y['sail_display']}</b> {y['helm_name_ru']} / {y['helm_name_en'] or y['helm_name_ru']}</td><td><b>{b['sail_display']}</b> {b['helm_name_ru']} / {b['helm_name_en'] or b['helm_name_ru']}</td></tr>")
    items = ", ".join(kit.get("required_items") or [])
    rep = ", ".join(kit.get("rotation_repair_kit") or [])
    html = f"<!doctype html><html><head><meta charset='utf-8'><title>Pairing Sheet #{regatta_id}</title></head><body><h2>Таблица пар / Pairing Sheet — Flight #{flight_no} (Таймер / Timer: {mins}:00)</h2><p><b>Чек-лист / Required gear:</b> {items}<br><b>Ремкомплект / Breakdown kit (помощь боцмана в гонке запрещена / no bosun help during race):</b> {rep}</p><table border='1' cellpadding='5'><tr><th>Матч / Match</th><th>Жёлтый / Yellow (Y-Flag)</th><th>Синий / Blue</th></tr>{''.join(pairs)}</table></body></html>"
    return HTMLResponse(content=html)

@router.post("/match_race/rotation_swap/{regatta_id}")
async def api_match_race_rotation_swap(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS steward_rotation_swaps (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER, boat_code TEXT, from_team TEXT, to_team TEXT, safety_kit_ok INTEGER, bosun_rule_ack INTEGER, ts REAL)")
    conn.execute("INSERT INTO steward_rotation_swaps (regatta_id, boat_code, from_team, to_team, safety_kit_ok, bosun_rule_ack, ts) VALUES (?, ?, ?, ?, ?, ?, ?)", (regatta_id, str(payload.get("boat_code") or ""), str(payload.get("from_team") or ""), str(payload.get("to_team") or ""), int(bool(payload.get("safety_kit_ok", True))), 1, time.time()))
    conn.commit()
    conn.close()
    return {"ok": True, "bosun_help_during_race_allowed": False, "notice": "Помощь боцмана во время гонки запрещена — используйте бортовой ремкомплект"}
