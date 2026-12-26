import re
import time
import uuid
from typing import List
from fastapi import APIRouter, HTTPException, Query
from database import get_db

router = APIRouter(prefix="/api/v5/stage12", tags=["Stage12 MultiArea"])

BN_VARIANTS = [
    "Б/Н", "Б/Н Синий", "Б/Н Красный", "Б/Н Зелёный",
    "Б/Н Жёлтый", "Б/Н Белый", "Б/Н Оранжевый", "Б/Н Чёрный",
    "Б/Н Полоса-1", "Б/Н Полоса-2", "Б/Н Квадрат",
]

def normalize_vfps_id(raw: str) -> str:
    return re.sub(r"\s+", "", str(raw or "")).upper()

def format_sail_display(noc_code: str, sail_digits: str, bn_variant: str = "", disambig_tag: str = "") -> str:
    noc = (noc_code or "RUS").strip().upper()
    dig = (sail_digits or "").strip().upper()
    if dig == "Б/Н" or not dig:
        return f"{noc} {(bn_variant or 'Б/Н').strip()}".strip()
    suf = f"-{disambig_tag.strip().upper()}" if disambig_tag and disambig_tag.strip() else ""
    return f"{noc} {dig}{suf}"

def init_stage12_tables() -> None:
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS course_areas (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, area_code TEXT NOT NULL, title_ru TEXT NOT NULL, title_en TEXT NOT NULL, classes_csv TEXT DEFAULT '', race_number INTEGER DEFAULT 1, race_status TEXT DEFAULT 'PREPARATION', prep_flag TEXT DEFAULT 'P', start_timestamp REAL DEFAULT 0, wind_dir_deg REAL DEFAULT 0, wind_speed_kts REAL DEFAULT 12.0, marks_json TEXT DEFAULT '{}', UNIQUE(regatta_id, area_code))")
    conn.execute("CREATE TABLE IF NOT EXISTS regatta_entries_v2 (entry_uid TEXT PRIMARY KEY, regatta_id INTEGER NOT NULL, class_code TEXT NOT NULL, noc_code TEXT NOT NULL DEFAULT 'RUS', sail_digits TEXT NOT NULL, bn_variant TEXT DEFAULT '', disambig_tag TEXT DEFAULT '', sail_display TEXT NOT NULL, vfps_id TEXT DEFAULT '', helm_name_ru TEXT NOT NULL, helm_name_en TEXT DEFAULT '', coach_id TEXT DEFAULT '', fleet_stage TEXT DEFAULT 'QUALIFYING', fleet_name TEXT DEFAULT '', status TEXT DEFAULT 'PENDING', conflict_note TEXT DEFAULT '', track_storage_mode TEXT DEFAULT 'EDGE_DEVICE_ONLY', updated_at REAL DEFAULT 0)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_entries_v2_sail ON regatta_entries_v2(regatta_id, class_code, noc_code, sail_digits, bn_variant, disambig_tag)")
    conn.commit()
    conn.close()
def _recompute_conflicts(conn, regatta_id: int) -> int:
    rows = conn.execute("SELECT entry_uid, class_code, noc_code, sail_digits, bn_variant, disambig_tag, status FROM regatta_entries_v2 WHERE regatta_id = ? ORDER BY updated_at ASC, entry_uid ASC", (regatta_id,)).fetchall()
    seen, conflicts = {}, 0
    for r in rows:
        key = (str(r["class_code"]).upper(), str(r["noc_code"]).upper(), str(r["sail_digits"]).upper(), str(r["bn_variant"] or "").upper(), str(r["disambig_tag"] or "").upper())
        if key in seen:
            conflicts += 1
            note = f"Дубль номера с {seen[key]} — укажите свободный номер (Прил. G2) или другой вариант Б/Н"
            conn.execute("UPDATE regatta_entries_v2 SET status = 'CONFLICT_SAIL', conflict_note = ? WHERE entry_uid = ?", (note, r["entry_uid"]))
        else:
            seen[key] = r["entry_uid"]
            if r["status"] == "CONFLICT_SAIL":
                conn.execute("UPDATE regatta_entries_v2 SET status = 'PENDING', conflict_note = '' WHERE entry_uid = ?", (r["entry_uid"],))
    return conflicts

@router.get("/bn_variants")
async def api_bn_variants():
    return {"ok": True, "variants": BN_VARIANTS}

@router.post("/course_areas/seed_default/{regatta_id}")
async def api_seed_default_areas(regatta_id: int):
    init_stage12_tables()
    defaults = [
        ("ALPHA", "Дистанция 1 (Оптимист)", "Course Area Alpha (Optimist)", "OPT"),
        ("BRAVO", "Дистанция 2 (Кадет, Луч-Мини, Луч-Радиал, ILCA 7)", "Course Area Bravo (Cadet, Luch, ILCA 7)", "CAD,LMIN,LRAD,IL7"),
        ("CHARLIE", "Дистанция 3 (470, 49er, 29er)", "Course Area Charlie (470, 49er, 29er)", "470,49R,29E"),
    ]
    conn = get_db()
    for code, ru, en, cls_csv in defaults:
        conn.execute("INSERT OR IGNORE INTO course_areas (regatta_id, area_code, title_ru, title_en, classes_csv) VALUES (?, ?, ?, ?, ?)", (regatta_id, code, ru, en, cls_csv))
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM course_areas WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"ok": True, "regatta_id": regatta_id, "areas": rows}

@router.get("/course_areas/{regatta_id}")
async def api_get_areas(regatta_id: int):
    init_stage12_tables()
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM course_areas WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"ok": True, "areas": rows}
@router.post("/entries/{regatta_id}")
async def api_upsert_entry_v2(regatta_id: int, payload: dict):
    init_stage12_tables()
    uid = str(payload.get("entry_uid") or f"ENT-{uuid.uuid4().hex[:10].upper()}").strip()
    cls_code = str(payload.get("class_code") or "OPT").strip().upper()
    noc = str(payload.get("noc_code") or "RUS").strip().upper()[:3]
    dig = str(payload.get("sail_digits") or "Б/Н").strip().upper()
    bn_var = str(payload.get("bn_variant") or ("Б/Н" if dig == "Б/Н" else "")).strip()
    if dig == "Б/Н" and bn_var not in BN_VARIANTS:
        bn_var = "Б/Н"
    disambig = str(payload.get("disambig_tag") or "").strip().upper()
    vfps_id = normalize_vfps_id(payload.get("vfps_id") or "")
    coach_id = str(payload.get("coach_id") or "").strip()
    storage_mode = "SERVER_ADMIN_VAULT" if coach_id.lower() == "ebobo" else "EDGE_DEVICE_ONLY"
    display = format_sail_display(noc, dig, bn_var, disambig)
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO regatta_entries_v2 (entry_uid, regatta_id, class_code, noc_code, sail_digits, bn_variant, disambig_tag, sail_display, vfps_id, helm_name_ru, helm_name_en, coach_id, fleet_stage, fleet_name, status, conflict_note, track_storage_mode, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?)", (uid, regatta_id, cls_code, noc, dig, bn_var, disambig, display, vfps_id, str(payload.get("helm_name_ru") or "").strip(), str(payload.get("helm_name_en") or "").strip(), coach_id, str(payload.get("fleet_stage") or "QUALIFYING").strip().upper(), str(payload.get("fleet_name") or "").strip(), str(payload.get("status") or "PENDING").strip().upper(), storage_mode, time.time()))
    conflicts = _recompute_conflicts(conn, regatta_id)
    cur = dict(conn.execute("SELECT * FROM regatta_entries_v2 WHERE entry_uid = ?", (uid,)).fetchone())
    conn.commit()
    conn.close()
    return {"ok": True, "entry": cur, "total_conflicts": conflicts}

@router.get("/entries/{regatta_id}")
async def api_list_entries_v2(regatta_id: int, class_code: str = Query(""), only_conflicts: bool = Query(False), sort_by: str = Query("sail_display")):
    init_stage12_tables()
    allowed = {"sail_display", "noc_code", "vfps_id", "helm_name_ru", "fleet_name", "status"}
    col = sort_by if sort_by in allowed else "sail_display"
    conn = get_db()
    q, params = "SELECT * FROM regatta_entries_v2 WHERE regatta_id = ?", [regatta_id]
    if class_code:
        q += " AND UPPER(class_code) = ?"
        params.append(class_code.strip().upper())
    if only_conflicts:
        q += " AND status = 'CONFLICT_SAIL'"
    rows = [dict(r) for r in conn.execute(f"{q} ORDER BY {col} ASC", tuple(params)).fetchall()]
    conn.close()
    return {"ok": True, "count": len(rows), "entries": rows}

@router.post("/fleets/assign_snake/{regatta_id}")
async def api_assign_fleets_snake(regatta_id: int, payload: dict):
    init_stage12_tables()
    cls_code = str(payload.get("class_code") or "OPT").strip().upper()
    stage = str(payload.get("stage") or "QUALIFYING").strip().upper()
    names = [str(x).strip() for x in (payload.get("fleet_names") or ["Золотой", "Серебряный", "Бронзовый"]) if str(x).strip()]
    if len(names) < 2:
        raise HTTPException(status_code=400, detail="Укажите минимум 2 названия флотов")
    k, conn = len(names), get_db()
    rows = conn.execute("SELECT entry_uid FROM regatta_entries_v2 WHERE regatta_id = ? AND UPPER(class_code) = ? AND status != 'CONFLICT_SAIL' ORDER BY updated_at ASC, entry_uid ASC", (regatta_id, cls_code)).fetchall()
    for idx, r in enumerate(rows):
        cycle, rem = idx // k, idx % k
        conn.execute("UPDATE regatta_entries_v2 SET fleet_stage = ?, fleet_name = ? WHERE entry_uid = ?", (stage, names[rem if (cycle % 2 == 0) else (k - 1 - rem)], r["entry_uid"]))
    conn.commit()
    conn.close()
    return {"ok": True, "regatta_id": regatta_id, "class_code": cls_code, "stage": stage, "fleets": names, "assigned": len(rows)}

@router.get("/ebobo_vault")
async def api_ebobo_admin_only_vault(master_pin: str = Query("")):
    conn = get_db()
    st = conn.execute("SELECT master_pin FROM regatta_state WHERE id = 1").fetchone()
    if str(master_pin or "").strip() != str((st["master_pin"] if st else "") or "9999").strip():
        conn.close()
        raise HTTPException(status_code=403, detail="Эталонные данные Ebobo доступны только администратору")
    rows = [dict(r) for r in conn.execute("SELECT * FROM coach_telemetry_logs WHERE LOWER(coach_id) = 'ebobo' ORDER BY id DESC LIMIT 100").fetchall()]
    conn.close()
    return {"ok": True, "visibility": "ADMIN_ONLY", "count": len(rows), "logs": rows}

@router.post("/course_areas/{regatta_id}")
async def api_add_course_area(regatta_id: int, payload: dict):
    init_stage12_tables()
    code = re.sub(r"[^A-Z0-9_-]+", "", str(payload.get("area_code") or "DELTA").upper()) or "AREA"
    ru = str(payload.get("title_ru") or f"Дистанция {code}").strip()
    en = str(payload.get("title_en") or f"Course Area {code}").strip()
    cls_csv = str(payload.get("classes_csv") or "").strip().upper()
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO course_areas (regatta_id, area_code, title_ru, title_en, classes_csv) VALUES (?, ?, ?, ?, ?)", (regatta_id, code, ru, en, cls_csv))
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM course_areas WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"ok": True, "areas": rows}

@router.delete("/course_areas/{regatta_id}/{area_code}")
async def api_del_course_area(regatta_id: int, area_code: str):
    init_stage12_tables()
    conn = get_db()
    conn.execute("DELETE FROM course_areas WHERE regatta_id = ? AND UPPER(area_code) = ?", (regatta_id, area_code.strip().upper()))
    conn.commit()
    rows = [dict(r) for r in conn.execute("SELECT * FROM course_areas WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"ok": True, "areas": rows}

def ensure_foreign_cols() -> None:
    conn = get_db()
    for col in ("ws_id TEXT DEFAULT ''", "passport_no TEXT DEFAULT ''", "insurance_ok TEXT DEFAULT ''", "team_contact_en TEXT DEFAULT ''", "foreign_clearance INTEGER DEFAULT 0"):
        try:
            conn.execute(f"ALTER TABLE regatta_entries_v2 ADD COLUMN {col}")
        except Exception:
            pass
    conn.execute("CREATE TABLE IF NOT EXISTS slesarka_audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT DEFAULT 'secretary', action TEXT NOT NULL, detail TEXT DEFAULT '', ts_epoch REAL DEFAULT 0)")
    conn.commit()
    conn.close()

@router.patch("/entries/{regatta_id}/{entry_uid}/foreign")
async def api_patch_foreign_and_audit(regatta_id: int, entry_uid: str, payload: dict):
    init_stage12_tables()
    ensure_foreign_cols()
    allowed = {"ws_id", "passport_no", "insurance_ok", "team_contact_en", "foreign_clearance", "status"}
    upd = {k: v for k, v in (payload or {}).items() if k in allowed}
    conn = get_db()
    if upd:
        conn.execute("UPDATE regatta_entries_v2 SET " + ", ".join(f"{k}=?" for k in upd) + ", updated_at=? WHERE regatta_id=? AND entry_uid=?", tuple(list(upd.values()) + [time.time(), regatta_id, entry_uid]))
        conn.execute("INSERT INTO slesarka_audit_log (actor, action, detail, ts_epoch) VALUES (?, ?, ?, ?)", (str(payload.get("actor") or "secretary"), "ENTRY_V2_EDIT", f"{entry_uid}: {upd}"[:200], time.time()))
        conn.commit()
    row = conn.execute("SELECT * FROM regatta_entries_v2 WHERE entry_uid=?", (entry_uid,)).fetchone()
    conn.close()
    return {"ok": bool(row), "entry": dict(row) if row else None}

def ensure_match_race_cols() -> None:
    conn = get_db()
    for col in ("ws_rank_4m INTEGER DEFAULT 0", "home_distance_km REAL DEFAULT 0", "crew_count INTEGER DEFAULT 3", "weigh_in_total_kg REAL DEFAULT 0", "division TEXT DEFAULT 'OPEN'"):
        try:
            conn.execute(f"ALTER TABLE regatta_entries_v2 ADD COLUMN {col}")
        except Exception:
            pass
    conn.commit()
    conn.close()

@router.patch("/entries/{regatta_id}/{entry_uid}/match_race")
async def api_patch_match_race_entry(regatta_id: int, entry_uid: str, payload: dict):
    init_stage12_tables()
    ensure_foreign_cols()
    ensure_match_race_cols()
    from v5_trener_docs import _cached_json_load
    guide = _cached_json_load("rules_base/match_racing_guide_v1.json", {})
    lim = guide.get("crew_weight_limits") or {"open_per_sailor_kg": 87.5, "women_per_sailor_kg": 68.0}
    div = str(payload.get("division") or "OPEN").strip().upper()
    crew_n = max(1, int(payload.get("crew_count") or 3))
    wt = float(payload.get("weigh_in_total_kg") or 0.0)
    max_wt = round(crew_n * float(lim["women_per_sailor_kg"] if div == "WOMEN" else lim["open_per_sailor_kg"]), 2)
    status = "HOLD_WEIGHT" if (wt > 0 and wt > max_wt) else str(payload.get("status") or "APPROVED").strip().upper()
    note = f"Перевес экипажа: {wt} кг > лимита {max_wt} кг ({div})" if status == "HOLD_WEIGHT" else ""
    conn = get_db()
    conn.execute("UPDATE regatta_entries_v2 SET ws_rank_4m=?, home_distance_km=?, crew_count=?, weigh_in_total_kg=?, division=?, status=?, conflict_note=?, updated_at=? WHERE regatta_id=? AND entry_uid=?", (int(payload.get("ws_rank_4m") or 0), float(payload.get("home_distance_km") or 0.0), crew_n, wt, div, status, note, time.time(), regatta_id, entry_uid))
    conn.execute("INSERT INTO slesarka_audit_log (actor, action, detail, ts_epoch) VALUES (?, ?, ?, ?)", (str(payload.get("actor") or "secretary"), "MATCH_RACE_WEIGH_IN", f"{entry_uid}: {wt}/{max_wt}kg -> {status}", time.time()))
    conn.commit()
    row = conn.execute("SELECT * FROM regatta_entries_v2 WHERE entry_uid=?", (entry_uid,)).fetchone()
    conn.close()
    return {"ok": bool(row), "max_weight_kg": max_wt, "entry": dict(row) if row else None}

@router.get("/match_race/validate_grade/{regatta_id}")
async def api_validate_match_race_grade(regatta_id: int, target_grade: int = Query(3), division: str = Query("OPEN"), host_noc: str = Query("RUS"), is_national_championship: bool = Query(False)):
    init_stage12_tables()
    ensure_match_race_cols()
    from v5_trener_docs import _cached_json_load
    guide = _cached_json_load("rules_base/match_racing_guide_v1.json", {})
    g_cfg = (guide.get("grades") or {}).get(str(target_grade)) or {}
    pts_tbl = guide.get("skipper_points_table") or []
    def rank_pts(rk: int) -> int:
        for band in pts_tbl:
            if rk > 0 and int(band["min_rank"]) <= rk <= int(band["max_rank"]):
                return int(band["points"])
        return 0
    conn = get_db()
    rows = conn.execute("SELECT entry_uid, noc_code, ws_rank_4m, home_distance_km, status FROM regatta_entries_v2 WHERE regatta_id=?", (regatta_id,)).fetchall()
    conn.close()
    top12 = sorted([rank_pts(int(r["ws_rank_4m"] or 0)) for r in rows], reverse=True)[:12]
    total_pts = sum(top12)
    need_pts = int(g_cfg.get("women_points_top12" if division.upper() == "WOMEN" else "open_points_top12") or 0)
    diverse = sum(1 for r in rows if str(r["noc_code"] or "").upper() != host_noc.upper() or float(r["home_distance_km"] or 0.0) > float(g_cfg.get("min_distance_km") or 500))
    ratio = round(diverse / len(rows), 3) if rows else 0.0
    waived = bool(is_national_championship and g_cfg.get("national_championship_waiver"))
    issues = []
    if len(rows) < int(g_cfg.get("min_teams") or 0):
        issues.append(f"Команд {len(rows)} < минимума {g_cfg.get('min_teams')}")
    if total_pts < need_pts:
        issues.append(f"Сумма очков топ-12 шкиперов {total_pts} < порога {need_pts}")
    if float(g_cfg.get("diversity_ratio") or 0.0) > 0 and not waived and ratio < float(g_cfg["diversity_ratio"]):
        issues.append(f"Доля иностранных / >500 км команд {ratio:.0%} < 30%")
    return {"ok": True, "grade": target_grade, "compliant": len(issues) == 0, "teams": len(rows), "top12_points": total_pts, "required_points": need_pts, "diversity_ratio": ratio, "waived_national": waived, "issues": issues}
