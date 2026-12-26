import json, time
from datetime import datetime
from fastapi import APIRouter, HTTPException
from database import get_db, _generate_unique_pins, new_uuid, now_ms

router = APIRouter(prefix="/api/v5", tags=["PaRUS v5.0"])

def _calc_age(birth_str: str) -> str:
    if not birth_str: return "-"
    for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%Y"):
        try:
            dt = datetime.strptime(birth_str.strip(), fmt)
            now = datetime.now()
            yrs = now.year - dt.year - ((now.month, now.day) < (dt.month, dt.day) if fmt != "%Y" else 0)
            return f"{yrs} лет" if 0 <= yrs < 120 else "-"
        except Exception: pass
    return "-"

@router.post("/auth/verify_pin")
async def v5_verify_pin(payload: dict):
    raw_pin = str(payload.get("pin") or "").strip().upper()
    clean_pin = raw_pin.replace("-", "").replace(" ", "")
    if not clean_pin: raise HTTPException(status_code=400, detail="Введите PIN или мандат XX-XXXX")
    conn = get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
    if clean_pin == str(st["master_pin"] or "9999"):
        conn.close()
        return {"status": "ok", "level": 3, "auth_type": "MASTER_ADMIN", "role": "admin", "user": {"full_name": "Системный администратор", "judge_category": "ROOT"}}
    ap = conn.execute("SELECT * FROM access_pins WHERE pin_code = ?", (clean_pin,)).fetchone()
    if ap:
        ap_d = dict(ap)
        if not ap_d["is_active"]:
            conn.close(); raise HTTPException(status_code=403, detail="Паспорт приостановлен администратором (ВЫКЛ)")
        if ap_d["valid_to"] and ap_d["valid_to"] < today:
            conn.close(); raise HTTPException(status_code=403, detail=f"Срок действия паспорта истёк ({ap_d['valid_to']})")
        conn.execute("UPDATE access_pins SET last_active_ts = ? WHERE id = ?", (time.time(), ap_d["id"]))
        conn.commit()
        active_reg = None
        if ap_d["active_regatta_id"]:
            r = conn.execute("SELECT * FROM regattas WHERE id = ?", (ap_d["active_regatta_id"],)).fetchone()
            if r: active_reg = dict(r)
        busy_cals = {r["calendar_event_id"] for r in conn.execute("SELECT calendar_event_id FROM regattas WHERE calendar_event_id > 0").fetchall()}
        cal = [dict(r) for r in conn.execute("SELECT * FROM vfps_calendar WHERE date_end >= ? ORDER BY date_start ASC", (today,)).fetchall() if r["id"] not in busy_cals]
        conn.close()
        return {"status": "ok", "level": 2, "auth_type": "PASSPORT", "user": ap_d, "role": ap_d["role"], "active_regatta": active_reg, "calendar": cal}
    pins = json.loads(st["pins_json"] or "{}")
    reg_id = int(st["active_regatta_id"] or 1)
    role_code = clean_pin[-4:] if len(clean_pin) == 6 else clean_pin
    if len(clean_pin) == 6 and (not clean_pin[:2].isdigit() or int(clean_pin[:2]) != reg_id):
        conn.close(); raise HTTPException(status_code=403, detail=f"Мандат от другой регаты (#{int(clean_pin[:2])}), активна #{reg_id}")
    matched_role = next((rk for rk, code in pins.items() if str(code) == role_code), None)
    if matched_role:
        reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (reg_id,)).fetchone()
        conn.close()
        return {"status": "ok", "level": 1, "auth_type": "MANDATE", "role": matched_role, "mandate": f"{reg_id:02d}-{role_code}", "active_regatta": dict(reg) if reg else None}
    conn.close()
    raise HTTPException(status_code=401, detail="Неверный паспорт (4 цифры) или мандат регаты (XX-XXXX)")

@router.get("/slesarka/pins")
async def v5_list_pins():
    conn = get_db()
    now = time.time()
    rows = []
    for r in conn.execute("SELECT * FROM access_pins ORDER BY id ASC").fetchall():
        d = dict(r)
        d["age_text"] = _calc_age(d.get("birth_date") or "")
        d["is_online_now"] = bool(d["is_active"] and (now - float(d["last_active_ts"] or 0)) < 180.0)
        rows.append(d)
    st = conn.execute("SELECT pins_json, pins_date, active_regatta_id, master_pin FROM regatta_state WHERE id = 1").fetchone()
    rid = int(st["active_regatta_id"] or 1)
    raw_s = json.loads(st["pins_json"] or "{}")
    mandates = {k: f"{rid:02d}-{v}" for k, v in raw_s.items()}
    conn.close()
    return {"personal_pins": rows, "session_pins": raw_s, "mandates": mandates, "pins_date": st["pins_date"], "active_regatta_id": rid, "master_pin": st["master_pin"] or "9999"}

@router.post("/slesarka/pins")
async def v5_create_pin(payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO access_pins (role, full_name, judge_category, birth_date, city, pin_code, valid_from, valid_to, is_active) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)", (str(payload.get("role") or "chief_judge"), str(payload.get("full_name") or "").strip(), str(payload.get("judge_category") or "СС1К").strip(), str(payload.get("birth_date") or ""), str(payload.get("city") or ""), str(payload.get("pin_code") or "").strip(), str(payload.get("valid_from") or datetime.now().strftime("%Y-%m-%d")), str(payload.get("valid_to") or "2028-12-31")))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@router.patch("/slesarka/pins/{pin_id}/toggle")
async def v5_toggle_pin(pin_id: int):
    conn = get_db()
    row = conn.execute("SELECT is_active FROM access_pins WHERE id = ?", (pin_id,)).fetchone()
    if row:
        conn.execute("UPDATE access_pins SET is_active = ? WHERE id = ?", (0 if row["is_active"] else 1, pin_id))
        conn.commit()
    conn.close()
    return {"status": "ok"}

@router.post("/slesarka/kick/{pin_id}")
async def v5_kick_pin(pin_id: int):
    conn = get_db()
    conn.execute("UPDATE access_pins SET last_active_ts = 0 WHERE id = ?", (pin_id,))
    conn.commit()
    conn.close()
    return {"status": "ok"}
@router.post("/judge/create_regatta")
async def v5_create_regatta(payload: dict):
    pin_id = int(payload.get("pin_id") or 0)
    cal_id = int(payload.get("calendar_id") or 0)
    conn = get_db()
    ap = conn.execute("SELECT * FROM access_pins WHERE id = ?", (pin_id,)).fetchone()
    cj_name = ap["full_name"] if ap else str(payload.get("chief_judge_name") or "Главный судья")
    cj_pin = ap["pin_code"] if ap else ""
    name = str(payload.get("name") or "").strip()
    place = str(payload.get("place") or "оз. Синара, г. Снежинск").strip()
    dates = datetime.now().strftime("%d.%m.%Y")
    if cal_id > 0:
        ev = conn.execute("SELECT * FROM vfps_calendar WHERE id = ?", (cal_id,)).fetchone()
        if ev:
            name = ev["title"]
            place = ev["place"] or place
            dates = f"{ev['date_start']} — {ev['date_end']}"
    if not name: name = f"Регата ({dates})"
    cur = conn.cursor()
    cur.execute("INSERT INTO regattas (sync_uuid, updated_at_ms, name, place, dates, chief_judge_name, owner_pin_id, chief_judge_pin, calendar_event_id, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (new_uuid(), now_ms(), name, place, dates, cj_name, pin_id, cj_pin, cal_id, time.time()))
    rid = cur.lastrowid
    for cname in ("Оптимист", "Луч"):
        cur.execute("INSERT INTO regatta_classes (sync_uuid, updated_at_ms, regatta_id, name, boat_spec_key) VALUES (?, ?, ?, ?, ?)", (new_uuid(), now_ms(), rid, cname, cname))
    cur.execute("INSERT INTO races (sync_uuid, updated_at_ms, regatta_id, name, race_order, included, race_date, start_date) VALUES (?, ?, ?, 'Гонка 1', 1, 1, ?, ?)", (new_uuid(), now_ms(), rid, datetime.now().strftime("%d-%m-%Y"), datetime.now().strftime("%d-%m-%Y")))
    new_pins = _generate_unique_pins()
    conn.execute("UPDATE regatta_state SET is_running = 1, active_regatta_id = ?, pins_json = ? WHERE id = 1", (rid, json.dumps(new_pins)))
    if pin_id > 0: conn.execute("UPDATE access_pins SET active_regatta_id = ? WHERE id = ?", (rid, pin_id))
    conn.commit()
    conn.close()
    return {"status": "ok", "regatta_id": rid, "chief_judge_name": cj_name, "pins": new_pins}

@router.post("/judge/regenerate_pins/{regatta_id}")
async def v5_regen_regatta_pins(regatta_id: int):
    new_pins = _generate_unique_pins()
    conn = get_db()
    conn.execute("UPDATE regatta_state SET active_regatta_id = ?, pins_json = ? WHERE id = 1", (regatta_id, json.dumps(new_pins)))
    conn.commit()
    conn.close()
    return {"status": "ok", "pins": new_pins}

@router.get("/notices/{regatta_id}")
async def v5_get_notices(regatta_id: int):
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM official_notices WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"notices": rows}

@router.post("/notices/{regatta_id}")
async def v5_add_notice(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO official_notices (regatta_id, title, body_text, author_role, created_at) VALUES (?, ?, ?, ?, ?)", (regatta_id, str(payload.get("title") or "Объявление ГК"), str(payload.get("body_text") or ""), str(payload.get("author_role") or "Организатор"), datetime.now().strftime("%d.%m %H:%M")))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@router.get("/coach/students")
async def v5_get_students(coach_pin: str = ""):
    conn = get_db()
    q = "SELECT * FROM coach_students WHERE coach_pin = ? ORDER BY id DESC" if coach_pin else "SELECT * FROM coach_students ORDER BY id DESC"
    rows = [dict(r) for r in (conn.execute(q, (coach_pin,)).fetchall() if coach_pin else conn.execute(q).fetchall())]
    conn.close()
    return {"students": rows}

@router.post("/coach/students")
async def v5_add_student(payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO coach_students (coach_pin, full_name, birth_date, sail_number, boat_class, rank_title, vfps_id) VALUES (?, ?, ?, ?, ?, ?, ?)", (str(payload.get("coach_pin") or "0002"), str(payload.get("full_name") or "").strip(), str(payload.get("birth_date") or ""), str(payload.get("sail_number") or "").upper(), str(payload.get("boat_class") or "Оптимист"), str(payload.get("rank_title") or "б/р"), str(payload.get("vfps_id") or "")))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@router.post("/coach/training")
async def v5_log_training(payload: dict):
    sid = int(payload.get("student_id") or 0)
    dist = float(payload.get("distance_km") or 0.0)
    mins = int(payload.get("duration_min") or 0)
    conn = get_db()
    conn.execute("INSERT INTO training_logs (coach_pin, session_date, student_id, attended, distance_km, duration_min, tacks_count, task_note) VALUES (?, ?, ?, 1, ?, ?, ?, ?)", (str(payload.get("coach_pin") or "0002"), datetime.now().strftime("%Y-%m-%d"), sid, dist, mins, int(payload.get("tacks_count") or 0), str(payload.get("task_note") or "")))
    if sid > 0: conn.execute("UPDATE coach_students SET total_hours = total_hours + ?, total_km = total_km + ? WHERE id = ?", (round(mins / 60.0, 2), dist, sid))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@router.get("/locker/search")
async def v5_locker_search(q: str = ""):
    term = f"%{q.strip()}%"
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT e.*, r.name as regatta_name, c.name as class_name FROM entries e LEFT JOIN regattas r ON e.regatta_id = r.id LEFT JOIN regatta_classes c ON e.class_id = c.id WHERE e.sail_number LIKE ? OR e.helm_name LIKE ? OR e.vfps_id LIKE ? ORDER BY e.id DESC LIMIT 30", (term, term, term)).fetchall()]
    conn.close()
    return {"results": rows}

@router.get("/slesarka/alerts")
async def v5_get_alerts():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM alert_rules ORDER BY rowid ASC").fetchall()]
    conn.close()
    return {"rules": rows}

@router.patch("/slesarka/alerts/{code}")
async def v5_patch_alert(code: str, payload: dict):
    conn = get_db()
    if "enabled" in payload: conn.execute("UPDATE alert_rules SET enabled = ? WHERE code = ?", (int(bool(payload["enabled"])), code))
    if "threshold_val" in payload: conn.execute("UPDATE alert_rules SET threshold_val = ? WHERE code = ?", (float(payload["threshold_val"]), code))
    if "template_text" in payload: conn.execute("UPDATE alert_rules SET template_text = ? WHERE code = ?", (str(payload["template_text"]), code))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@router.get("/slesarka/db/{table_name}")
async def v5_inspect_table(table_name: str):
    allowed = {"regattas", "entries", "races", "race_protocols", "access_pins", "protest_forms", "measurements", "alert_rules", "vfps_calendar", "official_notices"}
    if table_name not in allowed: raise HTTPException(status_code=400, detail="Таблица недоступна")
    conn = get_db()
    rows = [dict(r) for r in conn.execute(f"SELECT * FROM {table_name} ORDER BY rowid DESC LIMIT 40").fetchall()]
    conn.close()
    return {"rows": rows}
@router.post("/slesarka/backup")
async def v5_make_backup():
    from database import create_emergency_backup
    create_emergency_backup()
    return {"status": "ok"}

@router.get("/pk/full/{regatta_id}")
async def v5_pk_full(regatta_id: int):
    conn = get_db()
    reg = conn.execute("SELECT protest_deadline, name FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
    protests = [dict(r) for r in conn.execute("SELECT * FROM protest_forms WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    r42 = [dict(r) for r in conn.execute("SELECT * FROM rule42_flags WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"deadline": reg["protest_deadline"] if reg else "", "regatta_name": reg["name"] if reg else "", "protests": protests, "rule42": r42}
@router.post("/pk/deadline/{regatta_id}")
async def v5_pk_deadline(regatta_id: int, payload: dict):
    dl = str(payload.get("deadline") or "").strip()
    conn = get_db()
    conn.execute("UPDATE regattas SET protest_deadline = ? WHERE id = ?", (dl, regatta_id))
    conn.execute("INSERT INTO official_notices (regatta_id, title, body_text, author_role, created_at) VALUES (?, ?, ?, 'Протестовый комитет', ?)", (regatta_id, "Окончание протестового времени (Пр. 61.3)", f"Приём протестов и требований RDG закрывается в {dl}", datetime.now().strftime("%d.%m %H:%M")))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/pk/protests/{regatta_id}")
async def v5_pk_save_protest(regatta_id: int, payload: dict):
    conn = get_db()
    pid = int(payload.get("id") or 0)
    now_s = datetime.now().strftime("%d.%m %H:%M")
    if pid > 0:
        conn.execute("UPDATE protest_forms SET race_name=?, case_type=?, protestor_sail=?, protestee_sail=?, hail_info=?, witnesses=?, rule_cited=?, incident_desc=?, facts_found=?, hearing_time=?, decision=? WHERE id=?", (str(payload.get("race_name") or "Гонка 1"), str(payload.get("case_type") or "Протест яхты"), str(payload.get("protestor_sail") or "").upper(), str(payload.get("protestee_sail") or "").upper(), str(payload.get("hail_info") or ""), str(payload.get("witnesses") or ""), str(payload.get("rule_cited") or ""), str(payload.get("incident_desc") or ""), str(payload.get("facts_found") or ""), str(payload.get("hearing_time") or ""), str(payload.get("decision") or ""), pid))
    else:
        conn.execute("INSERT INTO protest_forms (sync_uuid, updated_at_ms, regatta_id, race_name, case_type, protestor_sail, protestee_sail, hail_info, witnesses, rule_cited, incident_desc, facts_found, hearing_time, decision, submitted_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (new_uuid(), now_ms(), regatta_id, str(payload.get("race_name") or "Гонка 1"), str(payload.get("case_type") or "Протест яхты"), str(payload.get("protestor_sail") or "").upper(), str(payload.get("protestee_sail") or "").upper(), str(payload.get("hail_info") or ""), str(payload.get("witnesses") or ""), str(payload.get("rule_cited") or ""), str(payload.get("incident_desc") or ""), str(payload.get("facts_found") or ""), str(payload.get("hearing_time") or ""), str(payload.get("decision") or "На рассмотрении ПК"), now_s, time.time()))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/pk/rule42/{regatta_id}")
async def v5_pk_add_rule42(regatta_id: int, payload: dict):
    sail = str(payload.get("sail_number") or "").strip().upper()
    conn = get_db()
    cnt = conn.execute("SELECT COUNT(*) as c FROM rule42_flags WHERE regatta_id = ? AND sail_number = ?", (regatta_id, sail)).fetchone()["c"] + 1
    act = "1-й жёлтый: оправка 720°" if cnt == 1 else ("2-й жёлтый: DSQ в гонке!" if cnt == 2 else "3-й жёлтый: DNE в серии!")
    conn.execute("INSERT INTO rule42_flags (regatta_id, race_name, sail_number, flag_num, action_taken, judge_name, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (regatta_id, str(payload.get("race_name") or "Гонка 1"), sail, cnt, act, str(payload.get("judge_name") or "Ампайр ПК"), datetime.now().strftime("%d.%m %H:%M")))
    conn.commit(); conn.close()
    return {"status": "ok", "flag_num": cnt, "action_taken": act}

@router.get("/slesarka/settings")
async def v5_get_settings():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM system_settings ORDER BY rowid ASC").fetchall()]
    todos = [dict(r) for r in conn.execute("SELECT * FROM admin_todo ORDER BY id DESC").fetchall()]
    conn.close()
    return {"settings": rows, "todos": todos}
@router.patch("/slesarka/settings/{key}")
async def v5_patch_setting(key: str, payload: dict):
    conn = get_db()
    conn.execute("UPDATE system_settings SET val = ? WHERE key = ?", (str(payload.get("val") or ""), key))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/slesarka/todo")
async def v5_add_todo(payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO admin_todo (text, status, created_at) VALUES (?, 'OPEN', ?)", (str(payload.get("text") or "").strip(), datetime.now().strftime("%d.%m %H:%M")))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.patch("/slesarka/db/{table_name}/{row_id}")
async def v5_edit_db_cell(table_name: str, row_id: int, payload: dict):
    allowed = {"regattas", "entries", "races", "race_protocols", "access_pins", "protest_forms", "measurements", "alert_rules"}
    col = str(payload.get("col") or "").strip()
    if table_name not in allowed or not col.isidentifier(): raise HTTPException(status_code=400, detail="Недопустимое поле")
    conn = get_db()
    conn.execute(f"UPDATE {table_name} SET {col} = ? WHERE rowid = ?", (payload.get("val"), row_id))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.get("/slesarka/backups")
async def v5_list_backups():
    import os, glob
    bdir = os.path.join(os.path.dirname(__file__), "backups")
    files = sorted(glob.glob(os.path.join(bdir, "*.db")), reverse=True) if os.path.exists(bdir) else []
    return {"backups": [{"name": os.path.basename(f), "size_kb": round(os.path.getsize(f)/1024, 1)} for f in files[:20]]}
@router.post("/slesarka/backups/restore")
async def v5_restore_backup(payload: dict):
    import os, shutil
    fn = os.path.basename(str(payload.get("name") or ""))
    bpath = os.path.join(os.path.dirname(__file__), "backups", fn)
    dpath = os.path.join(os.path.dirname(__file__), "parus.db")
    if not fn or not os.path.exists(bpath): raise HTTPException(status_code=404, detail="Бэкап не найден")
    shutil.copy2(bpath, dpath)
    return {"status": "ok"}

@router.get("/gk/signals/{regatta_id}")
async def v5_get_signals(regatta_id: int):
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM signal_logs WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"signals": rows}
@router.post("/gk/signals/{regatta_id}")
async def v5_add_signal(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO signal_logs (regatta_id, race_num, flag_code, sound_info, wind_info, coords, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (regatta_id, int(payload.get("race_num") or 1), str(payload.get("flag_code") or "AP"), str(payload.get("sound_info") or "1 звук"), str(payload.get("wind_info") or ""), str(payload.get("coords") or ""), datetime.now().strftime("%H:%M:%S")))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/measurer/sync_entry/{regatta_id}")
async def v5_sync_measurer_entry(regatta_id: int, payload: dict):
    sail = str(payload.get("sail_number") or "").strip().upper()
    ok = 1 if str(payload.get("status") or "PASSED") == "PASSED" else 0
    note = str(payload.get("notes") or "")
    conn = get_db()
    conn.execute("UPDATE entries SET measured_ok = ?, measurement_notes = ? WHERE regatta_id = ? AND UPPER(sail_number) = ?", (ok, note, regatta_id, sail))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.get("/shore/board/{regatta_id}")
async def v5_shore_board(regatta_id: int):
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT id, sail_number, helm_name, shore_state, measured_ok FROM entries WHERE regatta_id = ? ORDER BY sail_number ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"entries": rows}
@router.post("/shore/state/{regatta_id}")
async def v5_set_shore_state(regatta_id: int, payload: dict):
    st = str(payload.get("shore_state") or "ASHORE")
    eid = int(payload.get("entry_id") or 0)
    conn = get_db()
    if eid > 0: conn.execute("UPDATE entries SET shore_state = ? WHERE id = ?", (st, eid))
    else: conn.execute("UPDATE entries SET shore_state = ? WHERE regatta_id = ?", (st, regatta_id))
    conn.commit(); conn.close()
    return {"status": "ok"}

@router.get("/measurer/full/{regatta_id}")
async def v5_measurer_full(regatta_id: int):
    conn = get_db()
    meas = [dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    reps = [dict(r) for r in conn.execute("SELECT * FROM equipment_replacements WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    ents = [dict(r) for r in conn.execute("SELECT e.sail_number, e.helm_name, c.name as boat_class FROM entries e LEFT JOIN regatta_classes c ON e.class_id = c.id WHERE e.regatta_id = ?", (regatta_id,)).fetchall()]
    conn.close()
    return {"measurements": meas, "replacements": reps, "entries": ents}
@router.post("/measurer/save/{regatta_id}")
async def v5_measurer_save(regatta_id: int, payload: dict):
    sail = str(payload.get("sail_number") or "").strip().upper()
    st = str(payload.get("status") or "PASSED")
    notes = str(payload.get("notes") or "")
    conn = get_db()
    conn.execute("INSERT INTO measurements (sync_uuid, updated_at_ms, regatta_id, sail_number, boat_class, cert_number, measurer_name, measurer_stamp, stage_type, hull_ok, rig_ok, sails_ok, safety_ok, electronics_ok, clothing_weight_kg, status, notes, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (new_uuid(), now_ms(), regatta_id, sail, str(payload.get("boat_class") or "Оптимист"), str(payload.get("cert_number") or ""), str(payload.get("measurer_name") or "Меритель ВФПС"), str(payload.get("measurer_stamp") or ""), str(payload.get("stage_type") or "Первичный (берег)"), int(bool(payload.get("hull_ok", 1))), int(bool(payload.get("rig_ok", 1))), int(bool(payload.get("sails_ok", 1))), int(bool(payload.get("safety_ok", 1))), int(bool(payload.get("electronics_ok", 1))), float(payload.get("clothing_weight_kg") or 0.0), st, notes, time.time()))
    conn.execute("UPDATE entries SET measured_ok = ?, status = ?, measurement_notes = ? WHERE regatta_id = ? AND UPPER(sail_number) = ?", (1 if st == "PASSED" else 0, "APPROVED" if st == "PASSED" else "HOLD_MEAS", notes, regatta_id, sail))
    if st == "FAILED":
        conn.execute("INSERT INTO protest_forms (sync_uuid, updated_at_ms, regatta_id, race_name, case_type, protestor_sail, protestee_sail, hail_info, rule_cited, incident_desc, decision, submitted_at, created_at) VALUES (?, ?, ?, 'Контрольный обмер', 'Протест ПК / МК', 'МЕРИТЕЛЬ', ?, 'Не требовалось', ?, ?, 'На рассмотрении ПК', ?, ?)", (new_uuid(), now_ms(), regatta_id, sail, f"Пр. 78 ({payload.get('boat_class','')})", notes, datetime.now().strftime("%d.%m %H:%M"), time.time()))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/measurer/replacements/{regatta_id}")
async def v5_add_replacement(regatta_id: int, payload: dict):
    conn = get_db()
    conn.execute("INSERT INTO equipment_replacements (regatta_id, sail_number, boat_class, item_type, reason_text, status, created_at) VALUES (?, ?, ?, ?, ?, 'PENDING', ?)", (regatta_id, str(payload.get("sail_number") or "").strip().upper(), str(payload.get("boat_class") or ""), str(payload.get("item_type") or "Грот"), str(payload.get("reason_text") or ""), datetime.now().strftime("%d.%m %H:%M")))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.patch("/measurer/replacements/{rep_id}")
async def v5_decide_replacement(rep_id: int, payload: dict):
    st = str(payload.get("status") or "APPROVED")
    stamp = str(payload.get("new_stamp") or "").strip()
    conn = get_db()
    row = conn.execute("SELECT * FROM equipment_replacements WHERE id = ?", (rep_id,)).fetchone()
    if row:
        conn.execute("UPDATE equipment_replacements SET status = ?, new_stamp = ? WHERE id = ?", (st, stamp, rep_id))
        if st == "APPROVED": conn.execute("INSERT INTO official_notices (regatta_id, title, body_text, author_role, created_at) VALUES (?, ?, ?, 'Мерительный комитет', ?)", (row["regatta_id"], "Разрешение на замену оборудования (Меритель)", f"Парус {row['sail_number']}: разрешена замена ({row['item_type']}), новый штамп №{stamp}", datetime.now().strftime("%d.%m %H:%M")))
    conn.commit(); conn.close()
    return {"status": "ok"}

@router.patch("/secretary/regatta/{regatta_id}")
async def v5_sec_patch_regatta(regatta_id: int, payload: dict):
    allowed = {"name", "ekp_number", "place", "dates", "chief_judge_name", "chief_secretary_name", "discard_after_1", "discard_after_2"}
    upd = {k: v for k, v in payload.items() if k in allowed}
    if upd:
        conn = get_db()
        conn.execute("UPDATE regattas SET " + ", ".join(f"{k}=?" for k in upd) + " WHERE id=?", tuple(list(upd.values()) + [regatta_id]))
        conn.commit(); conn.close()
    return {"status": "ok"}
@router.post("/secretary/entries/{regatta_id}")
async def v5_sec_add_entry(regatta_id: int, payload: dict):
    import v5_compliance as vc
    mchk = vc.check_mandate_fields(payload)
    st_v = "APPROVED" if mchk["approved_allowed"] else "PENDING"
    note_v = "; ".join(mchk["missing"] + ([mchk["age_check"]["note"]] if mchk["age_check"]["code"] == "UNDER_12_SELECTION" else []))
    conn = get_db()
    conn.execute("INSERT INTO entries (sync_uuid, updated_at_ms, regatta_id, class_id, sail_number, helm_name, birth_date, birth_year, helm_gender, rank_title, vfps_id, coach_name, club_name, region_rf, city, fleet, insurance_info, rusada_ok, mandate_note, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (new_uuid(), now_ms(), regatta_id, int(payload.get("class_id") or 1), str(payload.get("sail_number") or "").strip().upper(), str(payload.get("helm_name") or "").strip(), str(payload.get("birth_date") or "").strip(), str(payload.get("birth_year") or payload.get("birth_date") or "").strip(), str(payload.get("helm_gender") or "М"), str(payload.get("rank_title") or "б/р"), str(payload.get("vfps_id") or ""), str(payload.get("coach_name") or "").strip(), str(payload.get("club_name") or "").strip(), str(payload.get("region_rf") or "").strip(), str(payload.get("region_rf") or "").strip(), str(payload.get("fleet") or "Общий"), str(payload.get("insurance_info") or ""), str(payload.get("rusada_ok") or ""), note_v, st_v))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.patch("/secretary/races/{race_id}/medal")
async def v5_sec_toggle_medal(race_id: int, payload: dict):
    conn = get_db()
    conn.execute("UPDATE races SET is_medal_race = ? WHERE id = ?", (int(bool(payload.get("is_medal_race"))), race_id))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.get("/secretary/team_standings/{regatta_id}/{class_id}")
async def v5_sec_team_standings(regatta_id: int, class_id: int):
    from scoring_engine import calculate_class_standings
    data = calculate_class_standings(regatta_id, class_id)
    teams = {}
    for r in data.get("standings") or []:
        tname = (r.get("region_rf") or r.get("club_name") or "Личный зачёт").strip() or "Личный зачёт"
        teams.setdefault(tname, []).append(r)
    board = []
    for tname, members in teams.items():
        top2 = members[:2]
        pts = round(sum(m["net_points"] for m in top2), 2)
        board.append({"team": tname, "count": len(members), "best_sails": ", ".join(f"{m['sail_number']} ({m['place']}м)" for m in top2), "points": pts})
    board.sort(key=lambda x: (-x["count"] if x["count"] < 2 else 0, x["points"]))
    for i, b in enumerate(board, 1): b["place"] = i
    return {"teams": board}

@router.post("/pk/apply_verdict/{race_id}")
async def v5_pk_apply_verdict(race_id: int, payload: dict):
    sail = str(payload.get("sail_number") or "").strip().upper()
    pen = str(payload.get("penalty_code") or "").strip().upper()
    note = str(payload.get("note") or "")
    if not sail: return {"status": "skip"}
    conn = get_db()
    conn.execute("DELETE FROM race_protocols WHERE race_id = ? AND protocol_type = 'PROTEST' AND UPPER(sail_number) = ?", (race_id, sail))
    if pen and pen != "DISMISSED":
        cnt = conn.execute("SELECT COUNT(*) as c FROM race_protocols WHERE race_id = ? AND protocol_type = 'PROTEST'", (race_id,)).fetchone()["c"] + 1
        conn.execute("INSERT INTO race_protocols (race_id, protocol_type, row_order, sail_number, penalty_code, note) VALUES (?, 'PROTEST', ?, ?, ?, ?)", (race_id, cnt, sail, pen, note))
    conn.commit(); conn.close()
    return {"status": "ok"}
@router.get("/finish/mobile_taps")
async def v5_get_mobile_finish_taps():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM judge_logs WHERE event = 'FINISH_TAP' OR note LIKE '%:%' ORDER BY id DESC LIMIT 40").fetchall()]
    conn.close()
    return {"taps": rows}
@router.get("/docs/mandate_report/{regatta_id}")
async def v5_doc_mandate(regatta_id: int):
    conn = get_db()
    reg = dict(conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone() or {})
    ents = [dict(r) for r in conn.execute("SELECT e.*, c.name as class_name FROM entries e LEFT JOIN regatta_classes c ON e.class_id = c.id WHERE e.regatta_id = ? ORDER BY c.id, e.sail_number", (regatta_id,)).fetchall()]
    conn.close()
    regions = sorted({(e.get("region_rf") or e.get("city") or "").strip() for e in ents if (e.get("region_rf") or e.get("city"))})
    return {"regatta": reg, "entries": ents, "regions_count": len(regions), "regions": regions}
@router.get("/docs/judges_cert/{regatta_id}")
async def v5_doc_judges_cert(regatta_id: int):
    conn = get_db()
    reg = dict(conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone() or {})
    judges = [dict(r) for r in conn.execute("SELECT * FROM access_pins WHERE role != 'coach' ORDER BY id ASC").fetchall()]
    conn.close()
    return {"regatta": reg, "judges": judges}

@router.get("/steward/swaps/{regatta_id}")
async def v5_steward_swaps(regatta_id: int, boats_count: int = 5):
    conn = get_db()
    luch_cls = conn.execute("SELECT id FROM regatta_classes WHERE regatta_id = ? AND LOWER(name) LIKE '%луч%'", (regatta_id,)).fetchone()
    cid = luch_cls["id"] if luch_cls else 2
    ents = [dict(r) for r in conn.execute("SELECT id, sail_number, helm_name FROM entries WHERE regatta_id = ? AND class_id = ? ORDER BY id ASC", (regatta_id, cid)).fetchall()]
    conn.close()
    n = len(ents)
    if n == 0: return {"heats": [], "boats_count": boats_count}
    heats = []
    per_round = max(1, (n + boats_count - 1) // boats_count)
    for rnd in (1, 2):
        for h in range(per_round):
            assigns = []
            for b_idx in range(boats_count):
                e_idx = (h * boats_count + b_idx + (rnd - 1) * 2) % n
                assigns.append({"boat_num": b_idx + 1, "sail_number": ents[e_idx]["sail_number"], "helm_name": ents[e_idx]["helm_name"]})
            heats.append({"stage": f"Круг {rnd} · Заезд {h + 1}", "assignments": assigns})
    heats.append({"stage": "Финал B (Утешительный · 7–11 места)", "assignments": [{"boat_num": i + 1, "sail_number": ents[min(n - 1, 6 + i)]["sail_number"], "helm_name": ents[min(n - 1, 6 + i)]["helm_name"]} for i in range(min(boats_count, max(0, n - 6)))]})
    heats.append({"stage": "Финал A (Золотой · 1–6 места)", "assignments": [{"boat_num": i + 1, "sail_number": ents[i]["sail_number"], "helm_name": ents[i]["helm_name"]} for i in range(min(boats_count, n))]})
    return {"heats": heats, "boats_count": boats_count, "total_crews": n}
@router.post("/regattas/archive_close/{regatta_id}")
async def v5_archive_close_regatta(regatta_id: int):
    import os, re
    from scoring_engine import calculate_class_standings, export_standings_csv, export_standings_html, export_standings_docx
    conn = get_db()
    reg = dict(conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone() or {"name": f"Regatta_{regatta_id}"})
    classes = [dict(r) for r in conn.execute("SELECT * FROM regatta_classes WHERE regatta_id = ?", (regatta_id,)).fetchall()]
    signals = [dict(r) for r in conn.execute("SELECT * FROM signal_logs WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    protests = [dict(r) for r in conn.execute("SELECT * FROM protest_forms WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    meas = [dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    safe_name = re.sub(r"[^0-9A-Za-zА-Яа-яЁё_-]+", "_", reg.get("name") or f"Regatta_{regatta_id}").strip("_")
    out_dir = os.path.join(os.path.dirname(__file__), "regatta_archives", safe_name)
    os.makedirs(out_dir, exist_ok=True)
    saved_files = []
    for c in classes:
        st = calculate_class_standings(regatta_id, c["id"])
        cname = re.sub(r"[^0-9A-Za-zА-Яа-яЁё_-]+", "_", c["name"])
        for ext, blob in [("html", export_standings_html(st).encode("utf-8")), ("csv", export_standings_csv(st)), ("docx", export_standings_docx(st))]:
            fn = f"Протокол_{cname}.{ext}"
            with open(os.path.join(out_dir, fn), "wb") as f: f.write(blob)
            saved_files.append(fn)
    summary_txt = f"ИТОГОВЫЙ ПАКЕТ ДОКУМЕНТОВ РЕГАТЫ: {reg.get('name')}\nГл. судья: {reg.get('chief_judge_name')}\nСигналов ГК: {len(signals)} | Дел ПК: {len(protests)} | Актов МК: {len(meas)}\n"
    with open(os.path.join(out_dir, "00_Итоговый_отчет_регаты.txt"), "w", encoding="utf-8") as f: f.write(summary_txt)
    saved_files.append("00_Итоговый_отчет_регаты.txt")
    return {"status": "ok", "archive_folder": out_dir, "files": saved_files}
