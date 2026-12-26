
def describe_beaufort(kts: float) -> str:
    import json as _j, os as _o
    val = max(0.0, float(kts or 0.0))
    for cand in (_o.path.join("rules_base", "marine_glossary_ru_en.json"), _o.path.join("..", "rules_base", "marine_glossary_ru_en.json")):
        if _o.path.isfile(cand):
            rows = ((_j.loads(open(cand, encoding="utf-8").read()).get("scales") or {}).get("beaufort")) or []
            for row in rows:
                if float(row["min_kts"]) <= val <= float(row["max_kts"]):
                    return f"{row['b']} б. Бофорта / {row['en']} / {row['ru']}"
    return f"{val:.1f} уз"

import json
import time
import uuid
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse
from database import get_db

router = APIRouter(prefix="/api/v5/stage34", tags=["Stage34 Zones Pull Bilingual"])

def init_stage34_tables() -> None:
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS area_signals (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, area_code TEXT NOT NULL, race_number INTEGER DEFAULT 1, flag_code TEXT NOT NULL, sound_info TEXT DEFAULT '', wind_dir_deg REAL DEFAULT 0, wind_speed_kts REAL DEFAULT 12.0, created_at TEXT DEFAULT '')")
    conn.execute("CREATE TABLE IF NOT EXISTS area_race_closures (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, area_code TEXT NOT NULL, class_code TEXT NOT NULL, fleet_stage TEXT NOT NULL, fleet_name TEXT NOT NULL, race_number INTEGER NOT NULL, signed_by TEXT DEFAULT '', shortened_by_gk INTEGER DEFAULT 0, closed_at REAL DEFAULT 0, UNIQUE(regatta_id, area_code, class_code, fleet_stage, fleet_name, race_number))")
    conn.execute("CREATE TABLE IF NOT EXISTS track_pull_requests (req_id TEXT PRIMARY KEY, regatta_id INTEGER NOT NULL, area_code TEXT NOT NULL, entry_uid TEXT NOT NULL, t_from REAL NOT NULL, t_to REAL NOT NULL, reason TEXT DEFAULT 'PROTEST', status TEXT DEFAULT 'QUEUED', points_json TEXT DEFAULT '[]', created_at REAL DEFAULT 0)")
    conn.execute("CREATE TABLE IF NOT EXISTS regatta_doc_flags (regatta_id INTEGER PRIMARY KEY, nor_ru_en INTEGER DEFAULT 1, si_ru_en INTEGER DEFAULT 1, judges_cert_ok INTEGER DEFAULT 1, chief_signed INTEGER DEFAULT 0, secretary_signed INTEGER DEFAULT 0)")
    conn.commit()
    conn.close()

@router.post("/area/{regatta_id}/{area_code}/signal")
async def api_area_signal(regatta_id: int, area_code: str, payload: dict):
    init_stage34_tables()
    ac = area_code.strip().upper()
    flag = str(payload.get("flag_code") or "AP").strip().upper()
    rnum = int(payload.get("race_number") or 1)
    wd = float(payload.get("wind_dir_deg") or 0.0)
    ws = float(payload.get("wind_speed_kts") or 12.0)
    ts_txt = time.strftime("%H:%M:%S")
    conn = get_db()
    conn.execute("UPDATE course_areas SET race_number = ?, prep_flag = ?, race_status = ?, wind_dir_deg = ?, wind_speed_kts = ? WHERE regatta_id = ? AND UPPER(area_code) = ?", (rnum, flag, str(payload.get("race_status") or flag), wd, ws, regatta_id, ac))
    conn.execute("INSERT INTO area_signals (regatta_id, area_code, race_number, flag_code, sound_info, wind_dir_deg, wind_speed_kts, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, ac, rnum, flag, str(payload.get("sound_info") or ""), wd, ws, ts_txt))
    conn.commit()
    conn.close()
    return {"ok": True, "area_code": ac, "flag_code": flag, "race_number": rnum, "wind_speed_kts": ws, "beaufort": describe_beaufort(ws), "created_at": ts_txt}
@router.post("/races/sign_close/{regatta_id}")
async def api_sign_close_area_race(regatta_id: int, payload: dict):
    init_stage34_tables()
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO area_race_closures (regatta_id, area_code, class_code, fleet_stage, fleet_name, race_number, signed_by, shortened_by_gk, closed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (regatta_id, str(payload.get("area_code") or "ALPHA").upper(), str(payload.get("class_code") or "OPT").upper(), str(payload.get("fleet_stage") or "QUALIFYING").upper(), str(payload.get("fleet_name") or "Золотой"), int(payload.get("race_number") or 1), str(payload.get("signed_by") or "PRO"), int(bool(payload.get("shortened_by_gk"))), time.time()))
    conn.commit()
    conn.close()
    return {"ok": True}

@router.get("/qualifying_gate/{regatta_id}")
async def api_qualifying_gate(regatta_id: int, class_code: str = Query("OPT"), required_races: int = Query(10)):
    init_stage34_tables()
    conn = get_db()
    rows = conn.execute("SELECT fleet_name, COUNT(*) as cnt, MAX(shortened_by_gk) as short_ok FROM area_race_closures WHERE regatta_id = ? AND UPPER(class_code) = ? AND fleet_stage = 'QUALIFYING' GROUP BY fleet_name", (regatta_id, class_code.strip().upper())).fetchall()
    conn.close()
    fleets = {r["fleet_name"]: {"signed_races": int(r["cnt"]), "shortened_by_gk": bool(r["short_ok"])} for r in rows}
    ready = bool(fleets) and all(v["signed_races"] >= required_races or v["shortened_by_gk"] for v in fleets.values())
    return {"ok": True, "class_code": class_code.upper(), "required_races": required_races, "final_stage_unlocked": ready, "fleets": fleets}

@router.post("/pull_window/{regatta_id}")
async def api_request_pull_window(regatta_id: int, payload: dict):
    init_stage34_tables()
    rid_req = f"PULL-{uuid.uuid4().hex[:8].upper()}"
    t1, t2 = float(payload.get("t_from") or 0.0), float(payload.get("t_to") or 0.0)
    if t2 <= t1:
        raise HTTPException(status_code=400, detail="t_to должно быть больше t_from")
    conn = get_db()
    conn.execute("INSERT INTO track_pull_requests (req_id, regatta_id, area_code, entry_uid, t_from, t_to, reason, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'QUEUED', ?)", (rid_req, regatta_id, str(payload.get("area_code") or "ALPHA").upper(), str(payload.get("entry_uid") or "").strip(), t1, t2, str(payload.get("reason") or "PROTEST").upper(), time.time()))
    conn.commit()
    conn.close()
    return {"ok": True, "req_id": rid_req, "status": "QUEUED", "cmd": {"type": "PULL_WINDOW", "req_id": rid_req, "t_from": t1, "t_to": t2}}

@router.post("/pull_window/{req_id}/upload")
async def api_upload_pull_window(req_id: str, payload: dict):
    init_stage34_tables()
    pts = payload.get("points") or []
    conn = get_db()
    conn.execute("UPDATE track_pull_requests SET status = 'RECEIVED', points_json = ? WHERE req_id = ?", (json.dumps(pts, ensure_ascii=False), req_id))
    conn.commit()
    conn.close()
    return {"ok": True, "req_id": req_id, "points_count": len(pts)}
@router.get("/docs_completeness/{regatta_id}")
async def api_docs_completeness(regatta_id: int):
    init_stage34_tables()
    conn = get_db()
    conflicts = conn.execute("SELECT COUNT(*) FROM regatta_entries_v2 WHERE regatta_id = ? AND status = 'CONFLICT_SAIL'", (regatta_id,)).fetchone()[0]
    missing_id = conn.execute("SELECT COUNT(*) FROM regatta_entries_v2 WHERE regatta_id = ? AND TRIM(COALESCE(vfps_id,'')) = '' AND UPPER(noc_code) = 'RUS'", (regatta_id,)).fetchone()[0]
    open_pk = conn.execute("SELECT COUNT(*) FROM protest_forms WHERE regatta_id = ? AND decision LIKE '%рассмотрении%'", (regatta_id,)).fetchone()[0]
    areas = conn.execute("SELECT COUNT(*) FROM course_areas WHERE regatta_id = ?", (regatta_id,)).fetchone()[0]
    flags = conn.execute("SELECT * FROM regatta_doc_flags WHERE regatta_id = ?", (regatta_id,)).fetchone()
    conn.close()
    blockers = []
    if conflicts > 0:
        blockers.append(f"Конфликты номеров парусов: {conflicts}")
    if missing_id > 0:
        blockers.append(f"Участники RUS без ID ВФПС: {missing_id}")
    if open_pk > 0:
        blockers.append(f"Незакрытые дела ПК: {open_pk}")
    if areas < 1:
        blockers.append("Не заведены дистанции course_areas")
    return {"ok": True, "ready_for_print": len(blockers) == 0, "blockers": blockers, "flags": dict(flags) if flags else {"nor_ru_en": 1, "si_ru_en": 1, "judges_cert_ok": 1}}

@router.get("/bilingual_entry_list/{regatta_id}", response_class=HTMLResponse)
async def api_bilingual_entry_list(regatta_id: int):
    init_stage34_tables()
    conn = get_db()
    rows = conn.execute("SELECT class_code, noc_code, sail_display, vfps_id, helm_name_ru, helm_name_en, fleet_stage, fleet_name, status FROM regatta_entries_v2 WHERE regatta_id = ? ORDER BY class_code, fleet_name, sail_display", (regatta_id,)).fetchall()
    conn.close()
    trs = "".join(f"<tr><td>{r['class_code']}</td><td>{r['noc_code']}</td><td><b>{r['sail_display']}</b></td><td>{r['vfps_id'] or '-'}</td><td>{r['helm_name_ru']} / {r['helm_name_en'] or r['helm_name_ru']}</td><td>{r['fleet_stage']} · {r['fleet_name'] or '-'}</td><td>{r['status']}</td></tr>" for r in rows)
    return f"<!doctype html><html lang='ru'><head><meta charset='utf-8'><title>Entry List RU/EN #{regatta_id}</title><style>body{{font-family:Arial,sans-serif;font-size:11px;margin:12mm}}table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #334155;padding:4px 6px;text-align:left}}</style></head><body><h2>Список участников / Official Entry List — Регата / Regatta #{regatta_id}</h2><table><tr><th>Класс / Class</th><th>Страна / NOC</th><th>Парус / Sail</th><th>ID ВФПС / WS ID</th><th>Спортсмен / Helm (RU / EN)</th><th>Этап и флот / Stage & Fleet</th><th>Статус / Status</th></tr>{trs}</table></body></html>"
@router.get("/docs_completeness/{regatta_id}")
async def api_docs_completeness(regatta_id: int):
    init_stage34_tables()
    conn = get_db()
    conflicts = conn.execute("SELECT COUNT(*) FROM regatta_entries_v2 WHERE regatta_id = ? AND status = 'CONFLICT_SAIL'", (regatta_id,)).fetchone()[0]
    missing_id = conn.execute("SELECT COUNT(*) FROM regatta_entries_v2 WHERE regatta_id = ? AND TRIM(COALESCE(vfps_id,'')) = '' AND UPPER(noc_code) = 'RUS'", (regatta_id,)).fetchone()[0]
    open_pk = conn.execute("SELECT COUNT(*) FROM protest_forms WHERE regatta_id = ? AND decision LIKE '%рассмотрении%'", (regatta_id,)).fetchone()[0]
    areas = conn.execute("SELECT COUNT(*) FROM course_areas WHERE regatta_id = ?", (regatta_id,)).fetchone()[0]
    flags = conn.execute("SELECT * FROM regatta_doc_flags WHERE regatta_id = ?", (regatta_id,)).fetchone()
    conn.close()
    blockers = []
    if conflicts > 0:
        blockers.append(f"Конфликты номеров парусов: {conflicts}")
    if missing_id > 0:
        blockers.append(f"Участники RUS без ID ВФПС: {missing_id}")
    if open_pk > 0:
        blockers.append(f"Незакрытые дела ПК: {open_pk}")
    if areas < 1:
        blockers.append("Не заведены дистанции course_areas")
    return {"ok": True, "ready_for_print": len(blockers) == 0, "blockers": blockers, "flags": dict(flags) if flags else {"nor_ru_en": 1, "si_ru_en": 1, "judges_cert_ok": 1}}

@router.get("/bilingual_entry_list/{regatta_id}", response_class=HTMLResponse)
async def api_bilingual_entry_list(regatta_id: int):
    init_stage34_tables()
    conn = get_db()
    rows = conn.execute("SELECT class_code, noc_code, sail_display, vfps_id, helm_name_ru, helm_name_en, fleet_stage, fleet_name, status FROM regatta_entries_v2 WHERE regatta_id = ? ORDER BY class_code, fleet_name, sail_display", (regatta_id,)).fetchall()
    conn.close()
    trs = "".join(f"<tr><td>{r['class_code']}</td><td>{r['noc_code']}</td><td><b>{r['sail_display']}</b></td><td>{r['vfps_id'] or '-'}</td><td>{r['helm_name_ru']} / {r['helm_name_en'] or r['helm_name_ru']}</td><td>{r['fleet_stage']} · {r['fleet_name'] or '-'}</td><td>{r['status']}</td></tr>" for r in rows)
    return f"<!doctype html><html lang='ru'><head><meta charset='utf-8'><title>Entry List RU/EN #{regatta_id}</title><style>body{{font-family:Arial,sans-serif;font-size:11px;margin:12mm}}table{{width:100%;border-collapse:collapse}}th,td{{border:1px solid #334155;padding:4px 6px;text-align:left}}</style></head><body><h2>Список участников / Official Entry List — Регата / Regatta #{regatta_id}</h2><table><tr><th>Класс / Class</th><th>Страна / NOC</th><th>Парус / Sail</th><th>ID ВФПС / WS ID</th><th>Спортсмен / Helm (RU / EN)</th><th>Этап и флот / Stage & Fleet</th><th>Статус / Status</th></tr>{trs}</table></body></html>"

@router.post("/area_brigade/{regatta_id}")
async def api_save_area_brigade(regatta_id: int, payload: dict):
    init_stage34_tables()
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS area_brigades (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, area_code TEXT NOT NULL, role_key TEXT NOT NULL, full_name TEXT NOT NULL, category TEXT DEFAULT 'СС1К', UNIQUE(regatta_id, area_code, role_key))")
    conn.execute("INSERT OR REPLACE INTO area_brigades (regatta_id, area_code, role_key, full_name, category) VALUES (?, ?, ?, ?, ?)", (regatta_id, str(payload.get("area_code") or "ALPHA").upper(), str(payload.get("role_key") or "PRO").upper(), str(payload.get("full_name") or "").strip(), str(payload.get("category") or "СС1К").strip()))
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM area_brigades WHERE regatta_id=? ORDER BY area_code, role_key", (regatta_id,)).fetchall()]
    conn.close()
    return {"ok": True, "brigades": rows}

@router.get("/bilingual_protest/{regatta_id}", response_class=HTMLResponse)
async def api_bilingual_protest(regatta_id: int):
    conn = get_db()
    rows = conn.execute("SELECT id, race_name, protestor_sail, protestee_sail, rule_cited, decision FROM protest_forms WHERE regatta_id=? ORDER BY id DESC", (regatta_id,)).fetchall()
    conn.close()
    trs = "".join(f"<tr><td>#{r['id']}</td><td>{r['race_name']}</td><td>{r['protestor_sail']} vs {r['protestee_sail']}</td><td>{r['rule_cited']}</td><td>{r['decision']}</td></tr>" for r in rows)
    return f"<!doctype html><html><head><meta charset='utf-8'><title>Hearing Requests RU/EN</title></head><body><h2>Протесты и решения ПК / Hearing Requests & Decisions #{regatta_id}</h2><table border='1' cellpadding='5'><tr><th>№ / Case</th><th>Гонка / Race</th><th>Стороны / Parties</th><th>Правило / Rule</th><th>Решение / Decision</th></tr>{trs}</table></body></html>"

@router.get("/bilingual_meas/{regatta_id}", response_class=HTMLResponse)
async def api_bilingual_meas(regatta_id: int):
    conn = get_db()
    rows = conn.execute("SELECT sail_number, boat_class, cert_number, measurer_stamp, status FROM measurements WHERE regatta_id=? ORDER BY id DESC", (regatta_id,)).fetchall()
    conn.close()
    trs = "".join(f"<tr><td>{r['sail_number']}</td><td>{r['boat_class']}</td><td>{r['cert_number']}</td><td>{r['measurer_stamp']}</td><td>{r['status']}</td></tr>" for r in rows)
    return f"<!doctype html><html><head><meta charset='utf-8'><title>Equipment Inspection RU/EN</title></head><body><h2>Положение (NoR) · ГИ (SI) · Контрольный обмер / Equipment Inspection #{regatta_id}</h2><table border='1' cellpadding='5'><tr><th>Парус / Sail</th><th>Класс / Class</th><th>Сертификат / Cert</th><th>Штамп / Stamp</th><th>Статус / Status</th></tr>{trs}</table></body></html>"

def init_protest_meta_table() -> None:
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS protest_intake_meta (protest_id INTEGER PRIMARY KEY, regatta_id INTEGER NOT NULL, case_type TEXT DEFAULT 'PROTEST', rdg_basis TEXT DEFAULT '', hail_ok INTEGER DEFAULT 1, received_at TEXT DEFAULT '', received_by_initials TEXT DEFAULT '', within_time_limit INTEGER DEFAULT 1, copy_delivered_to_protestee INTEGER DEFAULT 0, copy_delivered_at TEXT DEFAULT '', witnesses_json TEXT DEFAULT '[]', facts_found TEXT DEFAULT '', rules_applied TEXT DEFAULT '')")
    conn.commit()
    conn.close()

@router.post("/protest_intake/{regatta_id}/{protest_id}")
async def api_protest_intake_meta(regatta_id: int, protest_id: int, payload: dict):
    init_protest_meta_table()
    ctype = str(payload.get("case_type") or "PROTEST").strip().upper()
    rdg_basis = str(payload.get("rdg_basis") or "").strip().upper()
    if ctype == "RDG" and rdg_basis == "PC_DECISION_MERITS":
        raise HTTPException(status_code=400, detail="Нельзя требовать RDG из-за несогласия с решением ПК по существу; допустима только процедурная ошибка ПК")
    now_s = time.strftime("%Y-%m-%d %H:%M:%S")
    deliv = int(bool(payload.get("copy_delivered_to_protestee")))
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO protest_intake_meta (protest_id, regatta_id, case_type, rdg_basis, hail_ok, received_at, received_by_initials, within_time_limit, copy_delivered_to_protestee, copy_delivered_at, witnesses_json, facts_found, rules_applied) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (protest_id, regatta_id, ctype, rdg_basis, int(bool(payload.get("hail_ok", True))), str(payload.get("received_at") or now_s), str(payload.get("received_by_initials") or "PC").strip()[:8], int(bool(payload.get("within_time_limit", True))), deliv, now_s if deliv else "", json.dumps(payload.get("witnesses") or [], ensure_ascii=False), str(payload.get("facts_found") or ""), str(payload.get("rules_applied") or "")))
    conn.commit()
    conn.close()
    return {"ok": True, "protest_id": protest_id, "received_at": now_s, "copy_delivered": bool(deliv)}

@router.get("/bilingual_protest_full/{regatta_id}", response_class=HTMLResponse)
async def api_bilingual_protest_full(regatta_id: int):
    init_protest_meta_table()
    conn = get_db()
    rows = conn.execute("SELECT p.id, p.race_name, p.protestor_sail, p.protestee_sail, p.rule_cited, p.decision, m.hail_ok, m.received_at, m.received_by_initials, m.copy_delivered_to_protestee, m.witnesses_json, m.facts_found, m.rules_applied FROM protest_forms p LEFT JOIN protest_intake_meta m ON m.protest_id = p.id WHERE p.regatta_id=? ORDER BY p.id DESC", (regatta_id,)).fetchall()
    conn.close()
    trs = []
    for r in rows:
        wlist = json.loads(r["witnesses_json"] or "[]")
        wtxt = ", ".join(f"{w.get('name','')}{' [PC Member Witness]' if w.get('pc_member_witness') else ''}" for w in wlist) or "-"
        stamp = f"{r['received_at'] or '-'} ({r['received_by_initials'] or 'PC'})"
        trs.append(f"<tr><td>#{r['id']} · {r['race_name']}</td><td>{r['protestor_sail']} vs {r['protestee_sail']}</td><td>{'ДА/YES' if r['hail_ok'] else 'НЕТ/NO'}</td><td>{stamp}</td><td>{'ДА/YES' if r['copy_delivered_to_protestee'] else 'НЕТ/NO'}</td><td>{wtxt}</td><td>{r['facts_found'] or '-'}</td><td>{r['rules_applied'] or r['rule_cited'] or '-'}</td><td>{r['decision'] or '-'}</td></tr>")
    return f"<!doctype html><html><head><meta charset='utf-8'><title>PC Full RU/EN #{regatta_id}</title></head><body><h2>Дела ПК (полная форма) / Protest Committee Full Log #{regatta_id}</h2><table border='1' cellpadding='4'><tr><th>Дело / Case</th><th>Стороны / Parties</th><th>Окрик / Hail</th><th>Приём / Received</th><th>Копия / Copy</th><th>Свидетели / Witnesses</th><th>Установленные факты / Facts Found</th><th>Применённые правила / Rules Applied</th><th>Решение / Decision</th></tr>{''.join(trs)}</table></body></html>"
