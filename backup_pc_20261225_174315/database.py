import os
import json
import time
import uuid
import sqlite3
import random
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "parus.db")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

DEFAULT_BOAT_CLASSES = {
    "Оптимист": {"code": "OPT", "loa": 2.31, "beam": 1.13, "weight": 35.0, "sail": 3.30, "optimal_twa": 45.0, "target_kmh": 7.4, "py": 1642},
    "Кадет": {"code": "CAD", "loa": 3.22, "beam": 1.27, "weight": 54.0, "sail": 5.20, "optimal_twa": 43.0, "target_kmh": 8.9, "py": 1430},
    "Луч": {"code": "LCH", "loa": 4.23, "beam": 1.37, "weight": 60.0, "sail": 7.06, "optimal_twa": 42.0, "target_kmh": 10.2, "py": 1100},
    "420": {"code": "420", "loa": 4.20, "beam": 1.64, "weight": 80.0, "sail": 10.20, "optimal_twa": 41.0, "target_kmh": 11.1, "py": 1105},
    "ILCA 4": {"code": "IL4", "loa": 4.23, "beam": 1.39, "weight": 58.0, "sail": 4.70, "optimal_twa": 43.0, "target_kmh": 9.6, "py": 1208},
    "ILCA 6": {"code": "IL6", "loa": 4.23, "beam": 1.39, "weight": 58.0, "sail": 5.76, "optimal_twa": 42.0, "target_kmh": 10.1, "py": 1150},
    "ILCA 7": {"code": "IL7", "loa": 4.23, "beam": 1.39, "weight": 59.0, "sail": 7.06, "optimal_twa": 42.0, "target_kmh": 10.6, "py": 1101},
    "29er": {"code": "29E", "loa": 4.40, "beam": 1.70, "weight": 90.0, "sail": 12.50, "optimal_twa": 40.0, "target_kmh": 13.0, "py": 903},
    "Финн": {"code": "FIN", "loa": 4.50, "beam": 1.49, "weight": 110.0, "sail": 10.60, "optimal_twa": 42.0, "target_kmh": 11.0, "py": 1049},
    "470": {"code": "470", "loa": 4.70, "beam": 1.72, "weight": 120.0, "sail": 12.70, "optimal_twa": 40.0, "target_kmh": 11.8, "py": 973},
    "Микро": {"code": "MIC", "loa": 5.50, "beam": 2.45, "weight": 540.0, "sail": 18.50, "optimal_twa": 41.0, "target_kmh": 11.5, "py": 1080},
    "SB20": {"code": "SB2", "loa": 6.15, "beam": 2.15, "weight": 635.0, "sail": 27.00, "optimal_twa": 38.0, "target_kmh": 13.5, "py": 910},
    "MX700": {"code": "MX7", "loa": 6.93, "beam": 2.28, "weight": 815.0, "sail": 21.00, "optimal_twa": 38.0, "target_kmh": 14.2, "py": 890},
    "Open 800": {"code": "OP8", "loa": 8.00, "beam": 2.50, "weight": 1070.0, "sail": 37.00, "optimal_twa": 39.0, "target_kmh": 15.0, "py": 845},
}


def now_ms() -> int:
    return int(time.time() * 1000)


def new_uuid() -> str:
    return str(uuid.uuid4())


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA cache_size=-64000;")
    conn.execute("PRAGMA temp_store=MEMORY;")
    conn.execute("PRAGMA mmap_size=268435456;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def create_emergency_backup(rotate_keep: int = 40) -> None:
    try:
        if not os.path.exists(DB_PATH):
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dst = os.path.join(BACKUP_DIR, f"parus_{stamp}.db")
        src_conn = get_db()
        dst_conn = sqlite3.connect(dst)
        src_conn.backup(dst_conn)
        dst_conn.close()
        src_conn.close()
        files = sorted(
            [os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR) if f.endswith(".db")],
            key=os.path.getmtime,
        )
        for old_f in files[:-rotate_keep]:
            try:
                os.remove(old_f)
            except Exception:
                pass
    except Exception:
        pass


def _generate_unique_pins() -> dict:
    pool = random.sample(range(1000, 9999), 9)
    keys = [
        "racer", "coach", "chief_judge", "course_setter",
        "start_judge", "finish_judge", "umpire", "measurer", "shore_judge"
    ]
    return {k: f"{pool[i]:04d}" for i, k in enumerate(keys)}


def get_or_rotate_daily_pins(conn: sqlite3.Connection, force_new: bool = False) -> dict:
    today_str = datetime.now().strftime("%Y-%m-%d")
    row = conn.execute("SELECT pins_json, pins_date FROM regatta_state WHERE id = 1").fetchone()
    if row and not force_new:
        saved_date = row["pins_date"] or ""
        pins = json.loads(row["pins_json"] or "{}")
        if saved_date == today_str and len(pins) >= 8:
            return pins
    new_pins = _generate_unique_pins()
    conn.execute(
        "UPDATE regatta_state SET pins_json = ?, pins_date = ? WHERE id = 1",
        (json.dumps(new_pins, ensure_ascii=False), today_str),
    )
    conn.commit()
    return new_pins


def enqueue_sync(conn: sqlite3.Connection, table_name: str, record_uuid: str, op: str, payload: dict) -> None:
    conn.execute(
        "INSERT INTO sync_outbox (event_uuid, table_name, record_uuid, op, payload_json, created_at_ms, synced) VALUES (?, ?, ?, ?, ?, ?, 0)",
        (new_uuid(), table_name, record_uuid, op, json.dumps(payload, ensure_ascii=False), now_ms()),
    )


def _ensure_column(conn: sqlite3.Connection, table: str, col_def: str) -> None:
    col_name = col_def.split()[0]
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if col_name not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")


def init_db() -> None:
    conn = get_db()
    c = conn.cursor()

    c.execute("""CREATE TABLE IF NOT EXISTS regatta_state (
        id INTEGER PRIMARY KEY,
        is_running INTEGER DEFAULT 0,
        active_regatta_id INTEGER DEFAULT 1,
        race_number INTEGER DEFAULT 1,
        race_status TEXT DEFAULT 'PREPARATION',
        start_timestamp REAL DEFAULT 0,
        prep_duration_sec INTEGER DEFAULT 300,
        prep_flag TEXT DEFAULT 'P',
        wind_dir_deg REAL DEFAULT 180,
        wind_speed_kts REAL DEFAULT 8.5,
        wind_mode TEXT DEFAULT 'AUTO',
        wind_sensor_override INTEGER DEFAULT 0,
        pins_json TEXT DEFAULT '{}',
        pins_date TEXT DEFAULT '',
        mirror_url TEXT DEFAULT '',
        node_id TEXT DEFAULT '',
        marks_json TEXT DEFAULT '{}',
        boundary_json TEXT DEFAULT '[]',
        routes_json TEXT DEFAULT '{}',
        umpire_events_json TEXT DEFAULT '[]'
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS regattas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        name TEXT NOT NULL,
        place TEXT DEFAULT '',
        dates TEXT DEFAULT '',
        regatta_type TEXT DEFAULT 'SPORT',
        lang TEXT DEFAULT 'RU',
        chief_judge_name TEXT DEFAULT '',
        chief_secretary_name TEXT DEFAULT '',
        discard_after_1 INTEGER DEFAULT 4,
        discard_after_2 INTEGER DEFAULT 8,
        finish_multi_rule TEXT DEFAULT 'FIRST',
        created_at REAL DEFAULT 0
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS regatta_classes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        short_codes TEXT DEFAULT '',
        boat_spec_key TEXT DEFAULT 'Оптимист',
        scoring_system TEXT DEFAULT 'LINEAR',
        bonus_first INTEGER DEFAULT 0,
        sub_1 TEXT DEFAULT '',
        sub_2 TEXT DEFAULT '',
        sort_order INTEGER DEFAULT 1
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER NOT NULL,
        class_id INTEGER NOT NULL,
        country TEXT DEFAULT 'RUS',
        sail_number TEXT NOT NULL,
        yacht_name TEXT DEFAULT '',
        helm_name TEXT DEFAULT '',
        birth_year TEXT DEFAULT '',
        helm_gender TEXT DEFAULT 'М',
        rank_title TEXT DEFAULT 'б/р',
        role_title TEXT DEFAULT 'рулевой',
        vfps_id TEXT DEFAULT '',
        city TEXT DEFAULT '',
        coach_name TEXT DEFAULT '',
        fleet TEXT DEFAULT 'Общий',
        handicap REAL DEFAULT 1.0,
        status TEXT DEFAULT 'APPROVED',
        client_id TEXT DEFAULT '',
        shore_state TEXT DEFAULT 'ASHORE',
        measured_ok INTEGER DEFAULT 1,
        measurement_notes TEXT DEFAULT ''
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS races (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        race_order INTEGER DEFAULT 1,
        included INTEGER DEFAULT 1,
        non_discardable INTEGER DEFAULT 0,
        is_medal_race INTEGER DEFAULT 0,
        prep_flag TEXT DEFAULT 'P',
        weather_info TEXT DEFAULT '',
        comment_text TEXT DEFAULT '',
        race_status TEXT DEFAULT 'Официальная',
        race_date TEXT DEFAULT '',
        start_date TEXT DEFAULT ''
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS race_protocols (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        race_id INTEGER NOT NULL,
        protocol_type TEXT NOT NULL,
        row_order INTEGER DEFAULT 1,
        sail_number TEXT DEFAULT '',
        finish_time TEXT DEFAULT '',
        penalty_code TEXT DEFAULT '',
        locked INTEGER DEFAULT 0,
        note TEXT DEFAULT ''
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS protest_forms (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER NOT NULL,
        race_name TEXT DEFAULT 'Гонка 1',
        protestor_sail TEXT DEFAULT '',
        protestee_sail TEXT DEFAULT '',
        rule_cited TEXT DEFAULT '',
        incident_desc TEXT DEFAULT '',
        decision TEXT DEFAULT 'На рассмотрении ПК',
        created_at REAL DEFAULT 0
    )""")

    c.execute("""CREATE TABLE IF NOT EXISTS measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT, sync_uuid TEXT DEFAULT "", updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER NOT NULL, sail_number TEXT DEFAULT "", boat_class TEXT DEFAULT "Оптимист",
        cert_number TEXT DEFAULT "", measurer_name TEXT DEFAULT "Меритель ВФПС", measurer_stamp TEXT DEFAULT "",
        hull_ok INTEGER DEFAULT 1, sails_ok INTEGER DEFAULT 1, safety_ok INTEGER DEFAULT 1,
        clothing_weight_kg REAL DEFAULT 0.0, status TEXT DEFAULT "PASSED", notes TEXT DEFAULT "", updated_at REAL DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS live_telemetry (
        client_id TEXT PRIMARY KEY, role TEXT DEFAULT "racer", sail_number TEXT DEFAULT "", helm_name TEXT DEFAULT "",
        boat_class TEXT DEFAULT "Оптимист", vfps_id TEXT DEFAULT "", city TEXT DEFAULT "", coach_name TEXT DEFAULT "",
        battery INTEGER DEFAULT 100, last_seen REAL DEFAULT 0, auto_ocs_flag TEXT DEFAULT "",
        boundary_violation INTEGER DEFAULT 0, active_penalty_turns INTEGER DEFAULT 0, telemetry_json TEXT DEFAULT "{}"
    )""")
    c.execute("CREATE TABLE IF NOT EXISTS live_trail_history (id INTEGER PRIMARY KEY AUTOINCREMENT, client_id TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL, sog REAL DEFAULT 0.0, ts REAL NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS judge_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, sync_uuid TEXT DEFAULT '', role TEXT DEFAULT '', race_number INTEGER DEFAULT 1, sail_number TEXT DEFAULT '', event TEXT DEFAULT '', lat REAL DEFAULT 0.0, lon REAL DEFAULT 0.0, note TEXT DEFAULT '', ts REAL DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS sync_outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, event_uuid TEXT UNIQUE, table_name TEXT NOT NULL, record_uuid TEXT NOT NULL, op TEXT NOT NULL, payload_json TEXT NOT NULL, created_at_ms INTEGER NOT NULL, synced INTEGER DEFAULT 0)")
    c.execute("CREATE TABLE IF NOT EXISTS boat_classes_catalog (name TEXT PRIMARY KEY, spec_json TEXT NOT NULL)")
    c.execute("""CREATE TABLE IF NOT EXISTS access_pins (
        id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL DEFAULT "chief_judge",
        full_name TEXT NOT NULL, birth_date TEXT DEFAULT "", city TEXT DEFAULT "",
        pin_code TEXT UNIQUE NOT NULL, valid_from TEXT DEFAULT "", valid_to TEXT DEFAULT "",
        is_active INTEGER DEFAULT 1, last_active_ts REAL DEFAULT 0, active_regatta_id INTEGER DEFAULT 0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS vfps_calendar (
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, place TEXT DEFAULT "",
        date_start TEXT DEFAULT "", date_end TEXT DEFAULT "", classes_info TEXT DEFAULT "",
        rank_level TEXT DEFAULT "Всероссийские", organizer TEXT DEFAULT "ВФПС"
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS coach_students (
        id INTEGER PRIMARY KEY AUTOINCREMENT, coach_pin TEXT NOT NULL, full_name TEXT NOT NULL,
        birth_date TEXT DEFAULT "", sail_number TEXT DEFAULT "", boat_class TEXT DEFAULT "Оптимист",
        rank_title TEXT DEFAULT "б/р", vfps_id TEXT DEFAULT "", total_hours REAL DEFAULT 0.0, total_km REAL DEFAULT 0.0
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS training_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT, coach_pin TEXT NOT NULL, session_date TEXT DEFAULT "",
        student_id INTEGER NOT NULL, attended INTEGER DEFAULT 1, distance_km REAL DEFAULT 0.0,
        duration_min INTEGER DEFAULT 0, tacks_count INTEGER DEFAULT 0, task_note TEXT DEFAULT ""
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS official_notices (
        id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, title TEXT NOT NULL,
        body_text TEXT DEFAULT "", author_role TEXT DEFAULT "Организатор", created_at TEXT DEFAULT ""
    )""")
    _ensure_column(conn, "regattas", "owner_pin_id INTEGER DEFAULT 0")
    _ensure_column(conn, "regattas", "chief_judge_pin TEXT DEFAULT ''")
    _ensure_column(conn, "regattas", "calendar_event_id INTEGER DEFAULT 0")
    _ensure_column(conn, "regattas", "protest_deadline TEXT DEFAULT ''")
    _ensure_column(conn, "access_pins", "judge_category TEXT DEFAULT 'СС1К'")
    _ensure_column(conn, "access_pins", "session_token TEXT DEFAULT ''")
    _ensure_column(conn, "regatta_state", "master_pin TEXT DEFAULT '9999'")
    _ensure_column(conn, "regattas", "ekp_number TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "birth_date TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "club_name TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "region_rf TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "insurance_info TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "rusada_ok TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "mandate_note TEXT DEFAULT ''")
    _ensure_column(conn, "entries", "division TEXT DEFAULT ''")
    _ensure_column(conn, "protest_forms", "case_type TEXT DEFAULT 'Протест яхты'")
    _ensure_column(conn, "protest_forms", "hail_info TEXT DEFAULT 'Окрик + Красный флаг'")
    _ensure_column(conn, "protest_forms", "witnesses TEXT DEFAULT ''")
    _ensure_column(conn, "protest_forms", "facts_found TEXT DEFAULT ''")
    _ensure_column(conn, "protest_forms", "hearing_time TEXT DEFAULT ''")
    _ensure_column(conn, "protest_forms", "submitted_at TEXT DEFAULT ''")
    c.execute("CREATE TABLE IF NOT EXISTS rule42_flags (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, race_name TEXT DEFAULT 'Гонка 1', sail_number TEXT NOT NULL, flag_num INTEGER DEFAULT 1, action_taken TEXT DEFAULT 'Оправка 720°', judge_name TEXT DEFAULT '', created_at TEXT DEFAULT '')")
    c.execute("UPDATE regatta_state SET master_pin = '9999' WHERE id = 1 AND (master_pin IS NULL OR master_pin = '')")
    c.execute("UPDATE access_pins SET judge_category = 'ССВК' WHERE pin_code = '0001' AND (judge_category IS NULL OR judge_category = '')")
    c.execute("CREATE TABLE IF NOT EXISTS alert_rules (code TEXT PRIMARY KEY, category TEXT, title TEXT, threshold_val REAL, unit TEXT, severity TEXT, enabled INTEGER DEFAULT 1, template_text TEXT)")
    if not c.execute("SELECT code FROM alert_rules LIMIT 1").fetchone():
        r_list = [
            ("CAPSIZE", "Безопасность", "Оверкиль яхты (крен > порога)", 75.0, "град", "CRITICAL", 1, "🚨 ОВЕРКИЛЬ: яхта {sail} ({cls}) — направить катер спасения!"),
            ("NO_WAY", "Безопасность", "Дрейф без хода в гонке", 0.8, "уз", "CRITICAL", 1, "⚠️ ДРЕЙФ: яхта {sail} скорость < {val} уз (проверить поломку/самочувствие)"),
            ("SIGNAL_LOST", "Безопасность", "Потеря связи с яхтой на воде", 45.0, "сек", "CRITICAL", 1, "📡 ПОТЕРЯ СВЯЗИ: {sail} не отвечает > {val} сек (АКБ {bat}%)"),
            ("BOUNDARY_BREACH", "Безопасность", "Выход за границу акватории", 0.0, "м", "CRITICAL", 1, "🚧 ГРАНИЦА: яхта {sail} покинула зону гонок (Boundary)!"),
            ("ASHORE_MISMATCH", "Безопасность", "Невозврат на берег после флага N", 30.0, "мин", "WARN", 1, "🏖 БЕРЕГ: яхта {sail} числится на воде > {val} мин после закрытия"),
            ("GENERAL_RECALL_HINT", "Старт / ППГ", "Массовый фальстарт (Пр. 29.2)", 15.0, "%", "WARN", 1, "🚩 ОБЩИЙ ОТЗЫВ (1-й заменитель): за линией > {val}% флота!"),
            ("OCS_UNRESOLVED", "Старт / ППГ", "Неоправдавшийся фальстарт (Пр. 29.1)", 60.0, "сек", "WARN", 1, "🚩 ФЛАГ X: {sail} не вернулась за линию старта (код OCS)"),
            ("UFD_BFD_VIOLATION", "Старт / ППГ", "Треугольник старта U / BLACK (Пр. 30)", 60.0, "сек", "CRITICAL", 1, "⬛ ПР. 30.3/30.4: {sail} в треугольнике старта (UFD/BFD)"),
            ("MARK_ZONE_CONFLICT", "Дистанция", "Сближение в зоне знака 3×LOA (Пр. 18)", 1.2, "LOA", "INFO", 1, "🔄 ЗОНА 3 LOA: плотное расхождение у знака ({sail})"),
            ("NSC_ALERT", "Дистанция", "Нарушение Правила верёвочки (Пр. 28)", 45.0, "м", "WARN", 1, "🧵 ПР. 28 (NSC): {sail} прошла мимо знака > {val} м"),
            ("RRS_41_COACH", "Дистанция", "Катер тренера рядом с гонкой (Пр. 41)", 50.0, "м", "WARN", 1, "🚤 ПР. 41: катер обеспечения ближе {val} м к гоняющейся яхте"),
            ("TIME_LIMIT_WARNING", "Финиш", "Истечение Контрольного времени (Пр. 35)", 5.0, "мин", "WARN", 1, "⏳ КВФ: до закрытия финиша (TLE) осталось {val} мин!"),
            ("PROTO_MISMATCH", "Секретариат", "Несоответствие протоколов / обмера", 0.0, "шт", "INFO", 1, "📋 СЕКРЕТАРЬ: есть расхождения в протоколах или допуске МК"),
            ("PROTEST_TIME_LIMIT", "ПК", "Окончание протестового времени (Пр. 61.3)", 10.0, "мин", "INFO", 1, "⚖️ ПК: до конца приёма протестов осталось {val} мин"),
        ]
        c.executemany("INSERT INTO alert_rules VALUES (?, ?, ?, ?, ?, ?, ?, ?)", r_list)
    c.execute("CREATE TABLE IF NOT EXISTS system_settings (key TEXT PRIMARY KEY, val TEXT, label TEXT, unit TEXT)")
    if not c.execute("SELECT key FROM system_settings LIMIT 1").fetchone():
        s_defs = [
            ("mark_zone_loa", "3.0", "Коэффициент тактической зоны знака (Пр. 18)", "LOA"),
            ("mark_round_tol_m", "45", "Допуск огибания знака (Правило верёвочки)", "м"),
            ("ocs_grace_sec", "60", "Время на оправдание фальстарта OCS (Пр. 29.1)", "сек"),
            ("trail_flush_sec", "2.5", "Интервал сброса телеметрии TRAIL_BUFFER в БД", "сек"),
            ("wake_length_loa", "25", "Длина кильватерного шлейфа за яхтой в эфире", "LOA"),
            ("hud_layout_json", "{}", "Серверный профиль координат плашек Эфира", "json"),
        ]
        c.executemany("INSERT INTO system_settings VALUES (?, ?, ?, ?)", s_defs)
    c.execute("CREATE TABLE IF NOT EXISTS admin_todo (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, status TEXT DEFAULT 'OPEN', created_at TEXT DEFAULT '')")
    if not c.execute("SELECT id FROM admin_todo LIMIT 1").fetchone():
        c.execute("INSERT INTO admin_todo (text, status, created_at) VALUES ('Аппаратный PiP-поток видеоповерхности для окна Слесарка-ЭФИР', 'OPEN', '2026-12-13')")
    c.execute("CREATE TABLE IF NOT EXISTS signal_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, race_num INTEGER DEFAULT 1, flag_code TEXT NOT NULL, sound_info TEXT DEFAULT '', wind_info TEXT DEFAULT '', coords TEXT DEFAULT '', created_at TEXT DEFAULT '')")
    _ensure_column(conn, "measurements", "stage_type TEXT DEFAULT 'Первичный (берег)'")
    _ensure_column(conn, "measurements", "rig_ok INTEGER DEFAULT 1")
    _ensure_column(conn, "measurements", "electronics_ok INTEGER DEFAULT 1")
    c.execute("CREATE TABLE IF NOT EXISTS equipment_replacements (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, sail_number TEXT NOT NULL, boat_class TEXT DEFAULT '', item_type TEXT DEFAULT 'Грот', reason_text TEXT DEFAULT '', new_stamp TEXT DEFAULT '', status TEXT DEFAULT 'PENDING', created_at TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS regatta_course_marks (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, mark_code TEXT DEFAULT '', mark_color TEXT DEFAULT '?????????', mark_size TEXT DEFAULT '??????? 1.8?', mark_shape TEXT DEFAULT '???????', notes TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS regatta_class_courses (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, class_group TEXT DEFAULT '??? ??????', course_code TEXT DEFAULT 'LA2', mark_sequence TEXT DEFAULT '', updated_by TEXT DEFAULT '', updated_at TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS regatta_directives (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, directive_num TEXT DEFAULT '', title TEXT DEFAULT '', rule_ref TEXT DEFAULT '', body_text TEXT DEFAULT '', issued_by TEXT DEFAULT '', issued_at TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS regatta_uploaded_docs (id INTEGER PRIMARY KEY AUTOINCREMENT, regatta_id INTEGER NOT NULL, doc_type TEXT DEFAULT '??', file_name TEXT DEFAULT '', saved_path TEXT DEFAULT '', uploaded_at TEXT DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS coach_telemetry_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, coach_id TEXT DEFAULT 'Ebobo', race_num INTEGER DEFAULT 1, sail_number TEXT DEFAULT '', athlete_name TEXT DEFAULT '', avg_sog REAL DEFAULT 0.0, avg_vmg REAL DEFAULT 0.0, avg_heel REAL DEFAULT 0.0, heel_std REAL DEFAULT 0.0, avg_rudder REAL DEFAULT 0.0, avg_tack_loss_m REAL DEFAULT 0.0, compact_track_json TEXT DEFAULT '[]')")
    c.execute("INSERT OR IGNORE INTO regatta_state (id) VALUES (1)")
    conn.commit()
    get_or_rotate_daily_pins(conn, force_new=False)
    conn.close()
    create_emergency_backup()

def get_boat_classes() -> dict:
    conn = get_db()
    rows = conn.execute("SELECT name, spec_json FROM boat_classes_catalog ORDER BY name ASC").fetchall()
    conn.close()
    return {r["name"]: json.loads(r["spec_json"]) for r in rows}

def upsert_boat_class(name: str, spec: dict) -> None:
    conn = get_db()
    conn.execute("INSERT OR REPLACE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)", (name.strip(), json.dumps(spec, ensure_ascii=False)))
    conn.commit()
    conn.close()
    create_emergency_backup()



def safe_insert(conn, table: str, data: dict) -> int:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    filt = {k: v for k, v in data.items() if k in cols}
    if not filt:
        return 0
    ks = ", ".join(filt.keys())
    qs = ", ".join(["?"] * len(filt))
    cur = conn.cursor()
    cur.execute(f"INSERT INTO {table} ({ks}) VALUES ({qs})", tuple(filt.values()))
    return cur.lastrowid

def ensure_perf_indexes():
    c = get_db()
    for sql in (
        "CREATE INDEX IF NOT EXISTS idx_proto_type_sail ON race_protocols(protocol_type, sail_number)",
        "CREATE INDEX IF NOT EXISTS idx_proto_race ON race_protocols(race_id, protocol_type)",
        "CREATE INDEX IF NOT EXISTS idx_coach_logs_sail ON coach_telemetry_logs(sail_number, race_num)",
        "CREATE INDEX IF NOT EXISTS idx_entries_sail ON entries(sail_number)",
    ):
        try:
            c.execute(sql)
        except Exception:
            pass
    c.commit()
    c.close()
