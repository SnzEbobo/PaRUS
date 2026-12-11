# 1. Надёжно добавляем все маршруты Офиса регаты (SailingRaces + ППГ-25 + Меритель) в server.py
with open("server.py", "r", encoding="utf-8") as f:
    srv = f.read()

# Находим место перед запуском uvicorn (независимо от одинарных/двойных кавычек в __main__)
idx_main = srv.find("if __name__")
if idx_main < 0:
    idx_main = len(srv)

head_srv = srv[:idx_main]
tail_srv = srv[idx_main:]

if "/api/all_regattas" not in head_srv:
    routes_block = '''
def ensure_sr_tables(conn):
    for col_sql in [
        "ALTER TABLE regattas ADD COLUMN regatta_type TEXT DEFAULT 'SPORT'",
        "ALTER TABLE regattas ADD COLUMN first_place_pts REAL DEFAULT 1.0",
        "ALTER TABLE entries ADD COLUMN yacht_name TEXT DEFAULT ''",
        "ALTER TABLE entries ADD COLUMN fleet TEXT DEFAULT ''",
        "ALTER TABLE entries ADD COLUMN country TEXT DEFAULT 'RUS'",
        "ALTER TABLE entries ADD COLUMN birth_year TEXT DEFAULT ''",
        "ALTER TABLE entries ADD COLUMN rank_title TEXT DEFAULT 'б/р'",
        "ALTER TABLE entries ADD COLUMN role_title TEXT DEFAULT 'рулевой'",
        "ALTER TABLE entries ADD COLUMN coach_name TEXT DEFAULT ''",
        "ALTER TABLE entries ADD COLUMN handicap REAL DEFAULT 1.0",
        "ALTER TABLE races ADD COLUMN race_date TEXT DEFAULT ''",
        "ALTER TABLE races ADD COLUMN prep_flag TEXT DEFAULT 'P'",
        "ALTER TABLE races ADD COLUMN weather_info TEXT DEFAULT 'Сев. 10 уз'",
        "ALTER TABLE races ADD COLUMN comment_text TEXT DEFAULT ''",
        "ALTER TABLE races ADD COLUMN race_status TEXT DEFAULT 'Включена'",
        "ALTER TABLE race_protocols ADD COLUMN finish_time TEXT DEFAULT ''"
    ]:
        try:
            conn.execute(col_sql)
        except Exception:
            pass
    conn.execute("""CREATE TABLE IF NOT EXISTS protest_forms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        regatta_id INTEGER,
        race_name TEXT,
        protestor_sail TEXT,
        protestee_sail TEXT,
        rule_cited TEXT,
        incident_desc TEXT,
        decision TEXT,
        created_at REAL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        regatta_id INTEGER,
        sail_number TEXT,
        boat_class TEXT,
        cert_number TEXT,
        measurer_name TEXT,
        measurer_stamp TEXT,
        hull_ok INTEGER DEFAULT 1,
        sails_ok INTEGER DEFAULT 1,
        safety_ok INTEGER DEFAULT 1,
        clothing_weight_kg REAL DEFAULT 0.0,
        status TEXT DEFAULT 'PASSED',
        notes TEXT,
        updated_at REAL
    )""")
    conn.commit()

@app.get("/api/all_regattas")
async def api_all_regattas():
    conn = get_db()
    ensure_sr_tables(conn)
    rows = [dict(r) for r in conn.execute("SELECT id, name, place, dates FROM regattas ORDER BY id DESC").fetchall()]
    conn.close()
    return {"regattas": rows}

@app.post("/api/regattas/{regatta_id}/entries/extended")
async def api_add_extended_entry(regatta_id: int, payload: dict):
    conn = get_db()
    ensure_sr_tables(conn)
    conn.execute("""INSERT INTO entries
        (regatta_id, class_id, sail_number, yacht_name, fleet, country, helm_name, birth_year, rank_title, role_title, city, coach_name, handicap)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
        regatta_id,
        int(payload.get("class_id") or 1),
        str(payload.get("sail_number") or "").upper().strip(),
        str(payload.get("yacht_name") or ""),
        str(payload.get("fleet") or ""),
        str(payload.get("country") or "RUS").upper(),
        str(payload.get("helm_name") or ""),
        str(payload.get("birth_year") or ""),
        str(payload.get("rank_title") or "б/р"),
        str(payload.get("role_title") or "рулевой"),
        str(payload.get("city") or ""),
        str(payload.get("coach_name") or ""),
        float(payload.get("handicap") or 1.0)
    ))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.post("/api/regattas/{regatta_id}/distribute_fleets")
async def api_distribute_fleets(regatta_id: int, payload: dict):
    conn = get_db()
    ensure_sr_tables(conn)
    num_fleets = int(payload.get("num_fleets") or 2)
    entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    distributed = distribute_fleets_snake(entries, num_fleets)
    for item in distributed:
        conn.execute("UPDATE entries SET fleet = ? WHERE id = ?", (item.get("fleet", ""), item["id"]))
    conn.commit()
    conn.close()
    return {"status": "ok", "count": len(distributed)}

@app.get("/api/regattas/{regatta_id}/swap_table")
async def api_get_swap_table(regatta_id: int, num_races: int = 6):
    conn = get_db()
    entries = [dict(r) for r in conn.execute("SELECT id, sail_number, helm_name FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"entries": entries, "swaps": generate_crew_swap_table(len(entries), num_races)}

@app.patch("/api/races/{race_id}/meta")
async def api_update_race_meta(race_id: int, payload: dict):
    conn = get_db()
    ensure_sr_tables(conn)
    conn.execute("UPDATE races SET included = COALESCE(?, included) WHERE id = ?", (payload.get("included"), race_id))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.get("/api/races/{race_id}/errors")
async def api_check_race_errors(race_id: int):
    conn = get_db()
    ensure_sr_tables(conn)
    rc = conn.execute("SELECT * FROM races WHERE id = ?", (race_id,)).fetchone()
    reg_id = rc["regatta_id"] if rc else 1
    known_sails = {r["sail_number"].upper() for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ?", (reg_id,)).fetchall()}
    protos = [dict(r) for r in conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()]
    conn.close()
    errors = list()
    start_sails = {p["sail_number"].upper() for p in protos if p["protocol_type"] == "START"}
    seen = set()
    for p in protos:
        s = (p["sail_number"] or "").upper()
        pt = p["protocol_type"]
        if known_sails and s not in known_sails:
            errors.append(f"[{pt}] Яхта {s} отсутствует в списке заявленных участников!")
        if (pt, s) in seen:
            errors.append(f"[{pt}] Дублирование номера паруса {s}!")
        seen.add((pt, s))
        if pt == "FINISH" and start_sails and s not in start_sails:
            errors.append(f"[FINISH] Яхта {s} есть на финише, но нет в стартовом протоколе!")
    return {"errors": errors}

@app.get("/api/regattas/{regatta_id}/measurements")
async def api_get_measurements(regatta_id: int):
    conn = get_db()
    ensure_sr_tables(conn)
    rows = [dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"measurements": rows}

@app.post("/api/regattas/{regatta_id}/measurements")
async def api_save_measurement(regatta_id: int, payload: dict):
    conn = get_db()
    ensure_sr_tables(conn)
    conn.execute("""INSERT INTO measurements
        (regatta_id, sail_number, boat_class, cert_number, measurer_name, measurer_stamp, clothing_weight_kg, status, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", (
        regatta_id,
        str(payload.get("sail_number") or "").upper(),
        str(payload.get("boat_class") or "Оптимист"),
        str(payload.get("cert_number") or ""),
        str(payload.get("measurer_name") or "Меритель ВФПС"),
        str(payload.get("measurer_stamp") or ""),
        float(payload.get("clothing_weight_kg") or 0.0),
        str(payload.get("status") or "PASSED"),
        str(payload.get("notes") or ""),
        time.time()
    ))
    conn.commit()
    conn.close()
    return {"status": "ok"}

@app.get("/api/regattas/{regatta_id}/protests")
async def api_get_protests(regatta_id: int):
    conn = get_db()
    ensure_sr_tables(conn)
    rows = [dict(r) for r in conn.execute("SELECT * FROM protest_forms WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"protests": rows}

@app.post("/api/regattas/{regatta_id}/protests")
async def api_add_protest(regatta_id: int, payload: dict):
    conn = get_db()
    ensure_sr_tables(conn)
    conn.execute("""INSERT INTO protest_forms
        (regatta_id, race_name, protestor_sail, protestee_sail, rule_cited, incident_desc, decision, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", (
        regatta_id,
        str(payload.get("race_name") or "Гонка 1"),
        str(payload.get("protestor_sail") or "").upper(),
        str(payload.get("protestee_sail") or "").upper(),
        str(payload.get("rule_cited") or "Пр. 10"),
        str(payload.get("incident_desc") or ""),
        str(payload.get("decision") or "На рассмотрении ПК"),
        time.time()
    ))
    conn.commit()
    conn.close()
    return {"status": "ok"}
'''
    with open("server.py", "w", encoding="utf-8") as f:
        f.write(head_srv.rstrip() + "\n\n" + routes_block + "\n\n" + tail_srv)

# 2. Самопроверка регистрации маршрутов в FastAPI
import server
registered = [r.path for r in server.app.routes]
print("ALL_REGATTAS_REGISTERED:", "/api/all_regattas" in registered)
print("ERRORS_REGISTERED:", "/api/races/{race_id}/errors" in registered)
print("MEASUREMENTS_REGISTERED:", "/api/regattas/{regatta_id}/measurements" in registered)