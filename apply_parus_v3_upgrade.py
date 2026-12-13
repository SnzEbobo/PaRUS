import os
import shutil

ROOT = r"C:\parus"
SRV = os.path.join(ROOT, "server_backend")
MOB = os.path.join(ROOT, "mobile_flutter", "lib")

def write_file(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content.strip() + "\n")
    print("UPDATED:", path)

# ==============================================================================
# 1. DATABASE.PY (WAL, Daily PINs, Offline-First Sync UUID/Outbox, Auto-Backup)
# ==============================================================================
DATABASE_PY = r'''import os, json, time, uuid, shutil, sqlite3, random
from datetime import datetime
from typing import Any, Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "parus.db")
BACKUP_DIR = os.path.join(BASE_DIR, "backups")
os.makedirs(BACKUP_DIR, exist_ok=True)

DEFAULT_BOAT_CLASSES = {
    "Оптимист": {"code": "OPT", "loa": 2.31, "beam": 1.13, "weight": 35.0, "sail": 3.30, "optimal_twa": 45.0, "target_kmh": 7.4, "py": 1642},
    "Кадет": {"code": "CAD", "loa": 3.22, "beam": 1.27, "weight": 54.0, "sail": 5.20, "optimal_twa": 43.0, "target_kmh": 8.9, "py": 1430},
    "Луч": {"code": "LCH", "loa": 4.00, "beam": 1.37, "weight": 60.0, "sail": 7.06, "optimal_twa": 42.0, "target_kmh": 10.2, "py": 1100},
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

def new_uuid() -> str:
    return str(uuid.uuid4())

def now_ms() -> int:
    return int(time.time() * 1000)

def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=30000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

def create_emergency_backup():
    try:
        if os.path.exists(DB_PATH):
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dst = os.path.join(BACKUP_DIR, f"parus_{stamp}.db")
            src_conn = sqlite3.connect(DB_PATH, timeout=15.0)
            dst_conn = sqlite3.connect(dst)
            src_conn.backup(dst_conn)
            dst_conn.close()
            src_conn.close()
            files = sorted([os.path.join(BACKUP_DIR, f) for f in os.listdir(BACKUP_DIR) if f.endswith(".db")])
            while len(files) > 50:
                os.remove(files.pop(0))
    except Exception:
        pass

def _generate_unique_pins() -> Dict[str, str]:
    pool = random.sample(range(1000, 9999), 9)
    keys = ["racer", "coach", "chief_judge", "course_setter", "start_judge", "finish_judge", "umpire", "measurer", "shore_judge"]
    return {k: f"{pool[i]:04d}" for i, k in enumerate(keys)}

def ensure_daily_pins(conn=None) -> Dict[str, str]:
    own_conn = conn is None
    if own_conn:
        conn = get_db()
    today = datetime.now().strftime("%Y-%m-%d")
    st = conn.execute("SELECT pins_json, pins_date FROM regatta_state WHERE id = 1").fetchone()
    pins = json.loads((st["pins_json"] if st else "{}") or "{}")
    pdate = (st["pins_date"] if st else "") or ""
    if pdate != today or not pins or "racer" not in pins:
        pins = _generate_unique_pins()
        conn.execute("UPDATE regatta_state SET pins_json = ?, pins_date = ? WHERE id = 1", (json.dumps(pins), today))
        if own_conn:
            conn.commit()
    if own_conn:
        conn.close()
    return pins

def enqueue_sync(conn, entity_table: str, sync_uuid: str, action: str, payload: dict):
    conn.execute(
        "INSERT INTO sync_outbox (sync_uuid, entity_table, action, payload_json, created_at_ms, synced) VALUES (?, ?, ?, ?, ?, 0)",
        (sync_uuid, entity_table, action, json.dumps(payload, ensure_ascii=False), now_ms())
    )

def _add_col_if_missing(conn, table: str, col_def: str):
    col_name = col_def.split()[0]
    cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if col_name not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_def}")

def init_db():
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
        boat_name TEXT DEFAULT '',
        boat_type TEXT DEFAULT '',
        helm_name TEXT DEFAULT '',
        helm_birth_year TEXT DEFAULT '',
        helm_gender TEXT DEFAULT 'М',
        helm_rank TEXT DEFAULT 'б/р',
        vfps_id TEXT DEFAULT '',
        city TEXT DEFAULT '',
        team TEXT DEFAULT '',
        coach TEXT DEFAULT '',
        fleet TEXT DEFAULT '',
        handicap REAL DEFAULT 1.0,
        status TEXT DEFAULT 'APPROVED',
        source_device_id TEXT DEFAULT '',
        shore_state TEXT DEFAULT 'ASHORE',
        measured_ok INTEGER DEFAULT 1,
        measurement_notes TEXT DEFAULT '',
        overall_note TEXT DEFAULT ''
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
        race_date TEXT DEFAULT ''
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS race_protocols (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        race_id INTEGER NOT NULL,
        protocol_type TEXT NOT NULL,
        row_order INTEGER DEFAULT 1,
        sail_number TEXT DEFAULT '',
        penalty_code TEXT DEFAULT '',
        finish_time TEXT DEFAULT '',
        elapsed_sec REAL DEFAULT 0.0,
        note TEXT DEFAULT ''
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',
        updated_at_ms INTEGER DEFAULT 0,
        regatta_id INTEGER,
        sail_number TEXT,
        boat_class TEXT,
        cert_number TEXT,measurer_name TEXT,
measurer_stamp TEXT,
clothing_weight_kg REAL DEFAULT 0.0,
status TEXT DEFAULT 'PASSED',
notes TEXT,
updated_at REAL
)""")
c.execute("""CREATE TABLE IF NOT EXISTS protests (
id INTEGER PRIMARY KEY AUTOINCREMENT,
sync_uuid TEXT DEFAULT '',
updated_at_ms INTEGER DEFAULT 0,
regatta_id INTEGER,
race_number INTEGER DEFAULT 1,
protestor_sail TEXT DEFAULT '',
protestee_sail TEXT DEFAULT '',
rule_cited TEXT DEFAULT '',
decision TEXT DEFAULT 'На рассмотрении',
created_at REAL DEFAULT 0
)""")
c.execute("""CREATE TABLE IF NOT EXISTS boat_classes_catalog (
name TEXT PRIMARY KEY,
spec_json TEXT NOT NULL
)""")
c.execute("""CREATE TABLE IF NOT EXISTS live_telemetry (
client_id TEXT PRIMARY KEY,
role TEXT DEFAULT 'racer',
sail_number TEXT DEFAULT '',
helm_name TEXT DEFAULT '',
vfps_id TEXT DEFAULT '',
city TEXT DEFAULT '',
coach TEXT DEFAULT '',
boat_class TEXT DEFAULT 'Оптимист',
battery INTEGER DEFAULT 100,
last_seen REAL DEFAULT 0,
auto_ocs_flag TEXT DEFAULT '',
boundary_violation INTEGER DEFAULT 0,
active_penalty_turns INTEGER DEFAULT 0,
telemetry_json TEXT DEFAULT '{}'
)""")
c.execute("""CREATE TABLE IF NOT EXISTS live_trail_history (
id INTEGER PRIMARY KEY AUTOINCREMENT,
client_id TEXT,
lat REAL,
lon REAL,
sog REAL DEFAULT 0,
ts REAL
)""")
c.execute("""CREATE TABLE IF NOT EXISTS judge_logs (
id INTEGER PRIMARY KEY AUTOINCREMENT,
sync_uuid TEXT DEFAULT '',
created_at REAL NOT NULL,
role TEXT NOT NULL,
race_number INTEGER DEFAULT 1,
sail_number TEXT DEFAULT '',
event TEXT DEFAULT '',
lat REAL DEFAULT 0,
lon REAL DEFAULT 0,
note TEXT DEFAULT '',
payload_json TEXT DEFAULT '{}'
)""")
c.execute("""CREATE TABLE IF NOT EXISTS sync_outbox (
id INTEGER PRIMARY KEY AUTOINCREMENT,
sync_uuid TEXT NOT NULL,
entity_table TEXT NOT NULL,
action TEXT NOT NULL,
payload_json TEXT NOT NULL,
created_at_ms INTEGER NOT NULL,
synced INTEGER DEFAULT 0
)""")
# Мягкая миграция колонок для существующих БД
_add_col_if_missing(conn, "regatta_state", "pins_date TEXT DEFAULT ''")
_add_col_if_missing(conn, "regatta_state", "mirror_url TEXT DEFAULT ''")
_add_col_if_missing(conn, "regatta_state", "node_id TEXT DEFAULT ''")
_add_col_if_missing(conn, "entries", "sync_uuid TEXT DEFAULT ''")
_add_col_if_missing(conn, "entries", "updated_at_ms INTEGER DEFAULT 0")
_add_col_if_missing(conn, "entries", "fleet TEXT DEFAULT ''")
_add_col_if_missing(conn, "entries", "handicap REAL DEFAULT 1.0")
_add_col_if_missing(conn, "entries", "source_device_id TEXT DEFAULT ''")
_add_col_if_missing(conn, "races", "prep_flag TEXT DEFAULT 'P'")
_add_col_if_missing(conn, "races", "weather_info TEXT DEFAULT ''")
_add_col_if_missing(conn, "races", "comment_text TEXT DEFAULT ''")
_add_col_if_missing(conn, "races", "race_status TEXT DEFAULT 'Официальная'")
_add_col_if_missing(conn, "races", "race_date TEXT DEFAULT ''")
_add_col_if_missing(conn, "race_protocols", "finish_time TEXT DEFAULT ''")
_add_col_if_missing(conn, "live_telemetry", "vfps_id TEXT DEFAULT ''")
_add_col_if_missing(conn, "live_telemetry", "city TEXT DEFAULT ''")
_add_col_if_missing(conn, "live_telemetry", "coach TEXT DEFAULT ''")
_add_col_if_missing(conn, "judge_logs", "event TEXT DEFAULT ''")
_add_col_if_missing(conn, "judge_logs", "lat REAL DEFAULT 0")
_add_col_if_missing(conn, "judge_logs", "lon REAL DEFAULT 0")
_add_col_if_missing(conn, "judge_logs", "note TEXT DEFAULT ''")
for cname, spec in DEFAULT_BOAT_CLASSES.items():
c.execute("INSERT OR IGNORE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)", (cname, json.dumps(spec, ensure_ascii=False)))
dmarks = json.dumps({
"rc_boat": {"lat": 56.0885, "lon": 60.7320, "name": "Судно ГК", "round": "STBD"},
"start_pin": {"lat": 56.0885, "lon": 60.7285, "name": "Старт (Красный)", "round": "PORT"},
"mark_1": {"lat": 56.0955, "lon": 60.7302, "name": "Знак 1", "round": "PORT"},
"mark_2": {"lat": 56.0875, "lon": 60.7302, "name": "Знак 2", "round": "PORT"},
"finish_pin": {"lat": 56.0885, "lon": 60.7275, "name": "Финиш (Синий)", "round": "PORT"}
}, ensure_ascii=False)
today = datetime.now().strftime("%Y-%m-%d")
c.execute(
"INSERT OR IGNORE INTO regatta_state (id, pins_json, pins_date, node_id, marks_json, routes_json) VALUES (1, ?, ?, ?, ?, ?)",
(json.dumps(_generate_unique_pins()), today, new_uuid(), dmarks, json.dumps({"ALL": ["mark_1", "mark_2", "finish"]}))
)
ensure_daily_pins(conn)
if not c.execute("SELECT id FROM regattas LIMIT 1").fetchone():
c.execute(
"INSERT INTO regattas (id, sync_uuid, updated_at_ms, name, place, dates, regatta_type, chief_judge_name, chief_secretary_name, created_at) VALUES (1, ?, ?, ?, ?, ?, 'SPORT', ?, ?, ?)",
(new_uuid(), now_ms(), "Открытая регата Кубок оз. Синара", "оз. Синара, г. Снежинск", datetime.now().strftime("%d.%m.%Y"), "Председатель ГК", "Главный секретарь", time.time())
)
c.execute(
"INSERT INTO regatta_classes (id, sync_uuid, updated_at_ms, regatta_id, name, short_codes, boat_spec_key, scoring_system, sub_1, sub_2) VALUES (1, ?, ?, 1, 'Оптимист', 'ОПТ;OPT;О', 'Оптимист', 'LINEAR', 'Девушки', 'Младшие')",
(new_uuid(), now_ms())
)
c.execute(
"INSERT INTO races (id, sync_uuid, updated_at_ms, regatta_id, name, race_order, included, race_date) VALUES (1, ?, ?, 1, 'Гонка 1', 1, 1, ?)",
(new_uuid(), now_ms(), datetime.now().strftime("%d.%m.%Y"))
)
conn.commit()
conn.close()
create_emergency_backup()
def get_boat_classes():
conn = get_db()
rows = conn.execute("SELECT name, spec_json FROM boat_classes_catalog ORDER BY name ASC").fetchall()
conn.close()
return {r["name"]: json.loads(r["spec_json"]) for r in rows}
def upsert_boat_class(name, spec):
conn = get_db()
conn.execute("INSERT OR REPLACE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)", (name.strip(), json.dumps(spec, ensure_ascii=False)))
conn.commit()
conn.close()
create_emergency_backup()
'''
write_file(os.path.join(SRV, "database.py"), DATABASE_PY)


SCORING_ENGINE.PY (ППГ 2025-2028 + SailingRaces Error Validator + Approved-Only)




SCORING_ENGINE_PY = r'''import json
import math
from database import get_db
PENALTY_CODES_INFO = {
"OCS": "Не стартовала: за линией старта / нарушение Пр. 30.1 (N+1)",
"ZFP": "Штраф 20% по Пр. 30.2 (округление до 0.1 по Пр. 44.3c)",
"UFD": "Дисквалификация без рассмотрения по Пр. 30.3 (N+1)",
"BFD": "Дисквалификация по Пр. 30.4 чёрный флаг (N+1)",
"SCP": "Наказание штрафными очками по Пр. 44.3 (20% или указанное)",
"NSC": "Не прошла дистанцию по Правилу верёвочки ППГ-25 (N+1)",
"DNF": "Не финишировала (N+1)",
"DNS": "Не стартовала (N+1)",
"DNC": "Не прибыла в район старта (N+1)",
"RET": "Вышла из гонки (N+1)",
"DSQ": "Дисквалификация (N+1)",
"DNE": "Неисключаемая дисквалификация по Пр. 2 / 69 (N+1, не выбрасывается)",
"RDG": "Исправленный результат по Пр. 61.4 / А9",
"DPI": "Наказание по усмотрению протестового комитета",
}
def round_half_up_tenth(val: float) -> float:
return math.floor(val * 10.0 + 0.5) / 10.0
def check_string_rule(track_points: list, marks: dict, sequence: list) -> dict:
if not track_points or len(track_points) < 2:
return {"valid": False, "code": "DNS", "reason": "Нет трека прохождения"}
rc = marks.get("rc_boat")
sp = marks.get("start_pin")
frc = marks.get("finish_rc") or rc
fpin = marks.get("finish_pin") or sp
if not rc or not sp:
return {"valid": True, "code": "", "reason": "Стартовая линия не задана"}
def side_of_line(lat, lon, a_lat, a_lon, b_lat, b_lon):
return (b_lon - a_lon) * (lat - a_lat) - (b_lat - a_lat) * (lon - a_lon)
started = False
finished = False
seq_idx = 0
m1 = marks.get("mark_1")
course_sign = side_of_line(m1["lat"], m1["lon"], sp["lat"], sp["lon"], rc["lat"], rc["lon"]) if m1 else 1.0
for i in range(1, len(track_points)):
p0, p1 = track_points[i - 1], track_points[i]
lat0, lon0 = float(p0["lat"]), float(p0["lon"])
lat1, lon1 = float(p1["lat"]), float(p1["lon"])
if not started:
s0 = side_of_line(lat0, lon0, sp["lat"], sp["lon"], rc["lat"], rc["lon"])
s1 = side_of_line(lat1, lon1, sp["lat"], sp["lon"], rc["lat"], rc["lon"])
if (s0 * course_sign) <= 0 and (s1 * course_sign) > 0:
started = True
continue
if seq_idx < len(sequence):
mkey = sequence[seq_idx]
mk = marks.get(mkey)
if mk:
dist = math.hypot((lat1 - mk["lat"]) * 111132.0, (lon1 - mk["lon"]) * 111320.0 * math.cos(math.radians(mk["lat"])))
if dist <= 35.0:
round_side = (mk.get("round") or "PORT").upper()
v_boat_x, v_boat_y = lon1 - lon0, lat1 - lat0
v_mark_x, v_mark_y = mk["lon"] - lon1, mk["lat"] - lat1
cross = v_boat_x * v_mark_y - v_boat_y * v_mark_x
ok_side = (cross > 0) if round_side == "PORT" else (cross < 0)
if ok_side:
seq_idx += 1
if started and seq_idx >= len(sequence) and frc and fpin:
f0 = side_of_line(lat0, lon0, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"])
f1 = side_of_line(lat1, lon1, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"])
if (f0 * f1) <= 0:
finished = True
break
if not started:
return {"valid": False, "code": "OCS", "reason": "Не зафиксирован правильный старт"}
if seq_idx < len(sequence):
return {"valid": False, "code": "NSC", "reason": f"Нарушено Правило верёвочки: пройдено {seq_idx} из {len(sequence)} знаков"}
if not finished:
return {"valid": False, "code": "DNF", "reason": "Не пересечена линия финиша"}
return {"valid": True, "code": "", "reason": "Дистанция пройдена чисто по Правилу верёвочки"}
def validate_race_protocols(race_id: int) -> dict:
conn = get_db()
rc = conn.execute("SELECT * FROM races WHERE id = ?", (race_id,)).fetchone()
if not rc:
conn.close()
return {"valid": True, "errors": [], "duplicates": []}
reg_id = rc["regatta_id"]
approved = {
(r["sail_number"] or "").strip().upper()
for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'APPROVED'", (reg_id,)).fetchall()
}
pending = {
(r["sail_number"] or "").strip().upper()
for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'PENDING'", (reg_id,)).fetchall()
}
rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()
conn.close()
errors = []
dups = []
seen = set()
by_type = {"ZONE": set(), "START": set(), "FINISH": set(), "PROTEST": set()}
for r in rows:
ptype = (r["protocol_type"] or "").upper()
sail = (r["sail_number"] or "").strip().upper()
if not sail:
continue
if (ptype, sail) in seen:
dups.append(sail)
errors.append(f"Дубль паруса {sail} в протоколе {ptype}")
seen.add((ptype, sail))
by_type.setdefault(ptype, set()).add(sail)
if sail in pending and sail not in approved:
errors.append(f"Яхта {sail} подала заявку с воды, но ещё не подтверждена секретарём в Участниках!")
elif approved and sail not in approved:
errors.append(f"Парус {sail} из протокола {ptype} отсутствует в стартовом листе регаты!")
if by_type["START"]:
for sail in sorted(by_type["FINISH"] - by_type["START"]):
errors.append(f"SailingRaces контроль: {sail} есть в Финишном протоколе, но отсутствует в Стартовом!")
return {"valid": len(errors) == 0, "errors": errors, "duplicates": dups}
def calculate_class_standings(regatta_id: int, class_id: int) -> dict:
conn = get_db()
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
cls = conn.execute("SELECT * FROM regatta_classes WHERE id = ?", (class_id,)).fetchone()
# В официальные результаты попадают ТОЛЬКО участники, подтверждённые секретарём (status = 'APPROVED')
entries = conn.execute(
"SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC",
(regatta_id, class_id)
).fetchall()
races = conn.execute(
"SELECT * FROM races WHERE regatta_id = ? AND included = 1 ORDER BY race_order ASC",
(regatta_id,)
).fetchall()
n_boats = len(entries)
dnf_pts = float(n_boats + 1)
discard_after_1 = int(dict(reg).get("discard_after_1") or 4) if reg else 4
discard_after_2 = int(dict(reg).get("discard_after_2") or 8) if reg else 8
num_races = len(races)
num_discards = 2 if num_races >= discard_after_2 else (1 if num_races >= discard_after_1 else 0)
race_protos = {}
for rc in races:
rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (rc["id"],)).fetchall()
by_type = {"FINISH": [], "START": [], "ZONE": [], "PROTEST": []}
for r in rows:
by_type.setdefault(r["protocol_type"], []).append(dict(r))
race_protos[rc["id"]] = by_type
conn.close()
standings = []
for ent in entries:
sail = (ent["sail_number"] or "").strip().upper()
race_scores = []
race_cells = []
for rc in races:
protos = race_protos[rc["id"]]
pen_code = ""
non_discardable = False
for ptype in ("PROTEST", "START", "ZONE"):
for pr in protos.get(ptype, []):
if (pr["sail_number"] or "").strip().upper() == sail and pr.get("penalty_code"):
pen_code = pr["penalty_code"].strip().upper()
if pen_code == "DNE":
non_discardable = True
fin_pos = None
for idx, fr in enumerate(protos.get("FINISH", []), start=1):
if (fr["sail_number"] or "").strip().upper() == sail:
fin_pos = idx
if fr.get("penalty_code") and not pen_code:
pen_code = fr["penalty_code"].strip().upper()
if pen_code == "DNE":
non_discardable = True
break
if pen_code in ("OCS", "UFD", "BFD", "NSC", "DNF", "DNS", "DNC", "RET", "DSQ", "DNE"):
pts = dnf_pts
elif pen_code in ("ZFP", "SCP"):
base = float(fin_pos) if fin_pos is not None else dnf_pts
add_20 = round_half_up_tenth(0.2 * dnf_pts)
pts = min(dnf_pts, base + add_20)
elif fin_pos is not None:
pts = float(fin_pos)
else:
pts = dnf_pts
pen_code = "DNC"
race_scores.append({"pts": pts, "non_discardable": non_discardable, "code": pen_code})
lbl = f"{pts:g}" + (f" {pen_code}" if pen_code else "")
race_cells.append({"label": lbl, "pts": pts, "discarded": False, "non_discardable": non_discardable})
discard_indices = set()
if num_discards > 0 and race_scores:
eligible = [(i, sc["pts"]) for i, sc in enumerate(race_scores) if not sc["non_discardable"]]
eligible.sort(key=lambda x: (-x[1], x[0]))
for i, _ in eligible[:num_discards]:
discard_indices.add(i)
race_cells[i]["discarded"] = True
total_pts = sum(sc["pts"] for sc in race_scores)
net_pts = sum(sc["pts"] for i, sc in enumerate(race_scores) if i not in discard_indices)
kept_sorted = sorted(sc["pts"] for i, sc in enumerate(race_scores) if i not in discard_indices)
reverse_all = [sc["pts"] for sc in reversed(race_scores)]
standings.append({
"entry_id": ent["id"],
"sail_number": sail,
"helm_name": ent["helm_name"],
"city": dict(ent).get("city") or "",
"fleet": dict(ent).get("fleet") or "",
"race_cells": [f"({c['label']})" if c["discarded"] else c["label"] for c in race_cells],
"total_points": round(total_pts, 2),
"net_points": round(net_pts, 2),
"tie_key": (round(net_pts, 2), kept_sorted, reverse_all),
})
standings.sort(key=lambda x: x["tie_key"])
for idx, row in enumerate(standings, start=1):
row["place"] = idx
row.pop("tie_key", None)
return {
"regatta": dict(reg) if reg else {},
"class_info": dict(cls) if cls else {},
"races": [dict(r) for r in races],
"standings": standings,
}
def export_standings_csv(data: dict, encoding: str = "utf-8-sig") -> bytes:
import io, csv
buf = io.StringIO()
w = csv.writer(buf, delimiter=";")
races = data.get("races") or []
w.writerow(["Место", "Парус", "Рулевой", "Город"] + [r["name"] for r in races] + ["Всего", "Чистые"])
for r in data.get("standings") or []:
w.writerow([r["place"], r["sail_number"], r["helm_name"], r["city"]] + r["race_cells"] + [r["total_points"], r["net_points"]])
return buf.getvalue().encode(encoding, errors="replace")
def export_standings_html(data: dict) -> str:
races = data.get("races") or []
reg = data.get("regatta") or {}
cls = data.get("class_info") or {}
rows_html = ""
for r in data.get("standings") or []:
cells = "".join(f"{c}" for c in r["race_cells"])
rows_html += f"{r['place']}{r['sail_number']}{r['helm_name']}{r['city'] or ''}{cells}{r['total_points']}{r['net_points']}"
ths = "".join(f"{r['name']}" for r in races)
return f"Протокол ППГ-25body{{font-family:Arial;padding:24px}}table{{border-collapse:collapse;width:100%;margin-top:12px}}th,td{{border:1px solid #333;padding:6px;text-align:center}}{reg.get('name', 'Официальный протокол')} — Класс {cls.get('name', '')}{reg.get('place', '')} · {reg.get('dates', '')}МестоПарусРулевойГород{ths}ВсегоЧистые{rows_html}Председатель ГК: {reg.get('chief_judge_name', '')}     Главный секретарь: {reg.get('chief_secretary_name', '')}"
def export_standings_docx(data: dict) -> bytes:
import io
from docx import Document
doc = Document()
reg = data.get("regatta") or {}
cls = data.get("class_info") or {}
doc.add_heading(f"{reg.get('name', 'Официальный протокол')} — Класс {cls.get('name', '')}", level=1)
doc.add_paragraph(f"Место: {reg.get('place', '')} | Даты: {reg.get('dates', '')} | Правила: ППГ 2025–2028")
races = data.get("races") or []
headers = ["Место", "Парус", "Рулевой", "Город"] + [r["name"] for r in races] + ["Всего", "Чистые"]
tbl = doc.add_table(rows=1, cols=len(headers))
tbl.style = "Table Grid"
for i, h in enumerate(headers):
tbl.rows[0].cells[i].text = h
for r in data.get("standings") or []:
row_cells = tbl.add_row().cells
vals = [str(r["place"]), r["sail_number"], r["helm_name"], r["city"] or ""] + r["race_cells"] + [str(r["total_points"]), str(r["net_points"])]
for i, v in enumerate(vals):
row_cells[i].text = v
doc.add_paragraph(f"\nПредседатель ГК: {reg.get('chief_judge_name', '')}          Главный секретарь: {reg.get('chief_secretary_name', '')}")
out = io.BytesIO()
doc.save(out)
return out.getvalue()
def generate_crew_swap_table(num_boats: int, num_races: int) -> list:
if num_boats <= 0:
return []
table = []
for r in range(num_races):
row = [((b + r) % num_boats) + 1 for b in range(num_boats)]
table.append({"race": r + 1, "assignments": row})
return table
def distribute_fleets_snake(entries: list, num_fleets: int = 2) -> list:
if num_fleets <= 1:
return entries
names = ["Жёлтый", "Синий", "Красный", "Зелёный"]
res = []
for idx, item in enumerate(entries):
cycle = idx // num_fleets
rem = idx % num_fleets
f_idx = rem if (cycle % 2 == 0) else (num_fleets - 1 - rem)
copy_item = dict(item)
copy_item["fleet"] = names[f_idx] if f_idx < len(names) else f"Флот {f_idx + 1}"
res.append(copy_item)
return res
'''
write_file(os.path.join(SRV, "scoring_engine.py"), SCORING_ENGINE_PY)




SERVER.PY (All Missing Office Endpoints + Pending Entries + Sync + Batch)



SERVER_PY = r'''import os
import gzip
import json
import math
import time
import socket
import asyncio
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException, Query
from fastapi.responses import FileResponse, Response, HTMLResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from database import (
BASE_DIR, get_db, init_db, create_emergency_backup,
ensure_daily_pins, enqueue_sync, new_uuid, now_ms,
get_boat_classes, upsert_boat_class
)
from scoring_engine import (
PENALTY_CODES_INFO, check_string_rule, validate_race_protocols, calculate_class_standings,
export_standings_csv, export_standings_html, export_standings_docx,
generate_crew_swap_table, distribute_fleets_snake
)
TRACKS_DIR = os.path.join(BASE_DIR, "saved_tracks")
os.makedirs(TRACKS_DIR, exist_ok=True)
init_db()
app = FastAPI(title="PaRUS Regatta & Telemetry Platform v3.0")
app.add_middleware(CORSMiddleware, allow_origins=[""], allow_credentials=True, allow_methods=[""], allow_headers=["*"])
def get_local_lan_ip() -> str:
try:
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.connect(("8.8.8.8", 80))
ip = s.getsockname()[0]
s.close()
return ip
except Exception:
return "127.0.0.1"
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
def init(self) -> None:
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
async def broadcast_all(self, msg: dict) -> None:
for role in list(self.channels.keys()):
await self.send_to_role(role, msg)
manager = ConnectionManager()
def register_incoming_racer_request(conn, regatta_id: int, data: dict, client_id: str):
"""Создаёт или обновляет предварительную заявку (PENDING) при входе гонщика по PIN-коду,
не перезаписывая уже подтверждённую секретарём карточку (APPROVED)."""
sail = str(data.get("sail_number") or "").strip().upper()
if not sail:
return
bclass = str(data.get("boat_class") or "Оптимист").strip()
helm = str(data.get("helm_name") or "").strip()
vfps = str(data.get("vfps_id") or "").strip()
city = str(data.get("city") or "").strip()
coach = str(data.get("coach") or "").strip()
existing = conn.execute(
"SELECT id, status FROM entries WHERE regatta_id = ? AND UPPER(sail_number) = ?",
(regatta_id, sail)
).fetchone()
if existing:
if existing["status"] == "PENDING":
conn.execute(
"UPDATE entries SET helm_name = COALESCE(NULLIF(?, ''), helm_name), vfps_id = COALESCE(NULLIF(?, ''), vfps_id), city = COALESCE(NULLIF(?, ''), city), coach = COALESCE(NULLIF(?, ''), coach), boat_type = ?, updated_at_ms = ? WHERE id = ?",
(helm, vfps, city, coach, bclass, now_ms(), existing["id"])
)
return
cls_row = conn.execute(
"SELECT id FROM regatta_classes WHERE regatta_id = ? AND LOWER(name) = LOWER(?)",
(regatta_id, bclass)
).fetchone()
if not cls_row:
cls_row = conn.execute("SELECT id FROM regatta_classes WHERE regatta_id = ? ORDER BY id ASC LIMIT 1", (regatta_id,)).fetchone()
class_id = cls_row["id"] if cls_row else 1
suuid = new_uuid()
conn.execute(
"""INSERT INTO entries
(sync_uuid, updated_at_ms, regatta_id, class_id, country, sail_number, boat_type, helm_name, vfps_id, city, coach, status, source_device_id)
VALUES (?, ?, ?, ?, 'RUS', ?, ?, ?, ?, ?, ?, 'PENDING', ?)""",
(suuid, now_ms(), regatta_id, class_id, sail, bclass, helm, vfps, city, coach, client_id)
)
enqueue_sync(conn, "entries", suuid, "UPSERT", {"regatta_id": regatta_id, "sail_number": sail, "status": "PENDING"})
def build_full_state() -> Dict[str, Any]:
conn = get_db()
pins = ensure_daily_pins(conn)
st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
reg_id = st["active_regatta_id"]
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (reg_id,)).fetchone()
t_rows = conn.execute("SELECT * FROM live_telemetry ORDER BY sail_number ASC").fetchall()
trails_map: Dict[str, list] = {}
h_rows = conn.execute("SELECT client_id, lat, lon FROM live_trail_history ORDER BY id ASC").fetchall()
for hr in h_rows:
trails_map.setdefault(hr["client_id"], []).append([hr["lat"], hr["lon"]])
fleet_rows = conn.execute(
"SELECT sail_number, fleet, status FROM entries WHERE regatta_id = ?", (reg_id,)
).fetchall()
sail_fleet_map = {(r["sail_number"] or "").upper(): (r["fleet"] or "Общий") for r in fleet_rows}
pending_count = sum(1 for r in fleet_rows if r["status"] == "PENDING")
conn.commit()
conn.close()
now = time.time()
boats, judges = {}, {}
for r in t_rows:
telem = json.loads(r["telemetry_json"] or "{}")
age = now - (r["last_seen"] or 0)
sail_up = (r["sail_number"] or r["client_id"]).upper()
item = {
"client_id": r["client_id"],
"role": r["role"],
"sail_number": sail_up,
"helm_name": r["helm_name"] or "Спортсмен",
"boat_class": r["boat_class"] or "Оптимист",
"fleet": sail_fleet_map.get(sail_up, "Общий"),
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
"pending_entries_count": pending_count,
"regatta_meta": dict(reg) if reg else {},
"race": {
"is_running": bool(st["is_running"]),
"active_regatta_id": reg_id,
"race_number": st["race_number"],
"status": st["race_status"],
"start_timestamp": st["start_timestamp"],
"prep_duration_sec": st["prep_duration_sec"],
"prep_flag": st["prep_flag"],
"wind_dir_deg": st["wind_dir_deg"],
"wind_speed_kts": st["wind_speed_kts"],
"wind_mode": st["wind_mode"],
"pins": pins,
"marks": json.loads(st["marks_json"] or "{}"),
"boundary": json.loads(st["boundary_json"] or "[]"),
},
"boats": boats,
"judges": judges,
"trails": trails_map,
}
async def broadcast_loop() -> None:
while True:
await asyncio.sleep(0.65)
if manager.dirty and any(manager.channels.values()):
manager.dirty = False
try:
await manager.broadcast_all(build_full_state())
except Exception:
pass
async def backup_and_sync_loop() -> None:
last_backup = 0.0
while True:
await asyncio.sleep(10.0)
now = time.time()
if now - last_backup >= 300.0:
last_backup = now
create_emergency_backup()
# Фоновая отправка sync_outbox при наличии mirror_url
try:
conn = get_db()
st = conn.execute("SELECT mirror_url, node_id FROM regatta_state WHERE id = 1").fetchone()
mirror = (st["mirror_url"] or "").strip() if st else ""
if mirror:
batch = conn.execute("SELECT * FROM sync_outbox WHERE synced = 0 ORDER BY id ASC LIMIT 100").fetchall()
if batch:
payload = json.dumps({
"node_id": st["node_id"],
"items": [dict(b) for b in batch]
}).encode("utf-8")
req = urllib.request.Request(
mirror.rstrip("/") + "/api/sync/push",
data=payload,
headers={"Content-Type": "application/json"},
method="POST"
)
with urllib.request.urlopen(req, timeout=4) as resp:
if resp.status == 200:
ids = [b["id"] for b in batch]
conn.execute("UPDATE sync_outbox SET synced = 1 WHERE id IN (" + ",".join("?" * len(ids)) + ")", ids)
conn.commit()
conn.close()
except Exception:
pass
@app.on_event("startup")
async def on_startup() -> None:
asyncio.create_task(broadcast_loop())
asyncio.create_task(backup_and_sync_loop())
@app.get("/")
async def serve_index():
return FileResponse(os.path.join(BASE_DIR, "index.html"))
@app.get("/style.css")
async def serve_css():
return FileResponse(os.path.join(BASE_DIR, "style.css"))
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

-------------------- АВТОРИЗАЦИЯ И ЖИЗНЕННЫЙ ЦИКЛ РЕГАТЫ --------------------

@app.post("/api/auth/pin")
async def api_auth_pin(payload: dict):
pin = str(payload.get("pin") or "").strip()
conn = get_db()
pins = ensure_daily_pins(conn)
st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (st["active_regatta_id"],)).fetchone()
matched = None
for rk, code in pins.items():
if str(code) == pin:
matched = rk
break
if not matched:
conn.close()
raise HTTPException(status_code=401, detail="Неверный суточный PIN-код")
if matched == "racer" and payload.get("sail_number"):
register_incoming_racer_request(conn, st["active_regatta_id"], payload, str(payload.get("client_id") or "PIN_LOGIN"))
conn.commit()
conn.close()
manager.dirty = True
full = build_full_state()
return {
"status": "ok",
"role": matched,
"is_running": bool(st["is_running"]),
"regatta_name": reg["name"] if reg else "PaRUS",
"race": full["race"]
}
@app.post("/api/regatta/start")
async def api_start_regatta(payload: Optional[dict] = None):
reg_id = int((payload or {}).get("regatta_id") or 1)
conn = get_db()
pins = ensure_daily_pins(conn)
conn.execute("UPDATE regatta_state SET is_running = 1, active_regatta_id = ? WHERE id = 1", (reg_id,))
conn.commit()
conn.close()
manager.dirty = True
return {"status": "started", "pins": pins, "lan_ip": get_local_lan_ip(), "port": 8000}
@app.post("/api/regatta/stop")
async def api_stop_regatta():
conn = get_db()
conn.execute("UPDATE regatta_state SET is_running = 0, race_status = 'FINISHED' WHERE id = 1")
conn.commit()
conn.close()
create_emergency_backup()
manager.dirty = True
return {"status": "stopped"}

-------------------- ОФИС РЕГАТЫ: РЕГАТЫ, КЛАССЫ, ЗАЯВКИ --------------------

@app.get("/api/all_regattas")
async def api_all_regattas():
conn = get_db()
rows = [dict(r) for r in conn.execute("SELECT id, name, place, dates FROM regattas ORDER BY id DESC").fetchall()]
st = conn.execute("SELECT mirror_url FROM regatta_state WHERE id = 1").fetchone()
conn.close()
return {"regattas": rows, "mirror_url": (st["mirror_url"] if st else "") or ""}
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
st = conn.execute("SELECT mirror_url FROM regatta_state WHERE id = 1").fetchone()
conn.close()
return {
"regatta": dict(reg),
"classes": classes,
"entries": entries,
"races": races,
"mirror_url": (st["mirror_url"] if st else "") or ""
}
@app.post("/api/regattas")
async def api_create_regatta(payload: dict):
conn = get_db()
cur = conn.cursor()
suuid = new_uuid()
cur.execute(
"INSERT INTO regattas (sync_uuid, updated_at_ms, name, place, dates, created_at) VALUES (?, ?, ?, ?, ?, ?)",
(suuid, now_ms(), payload.get("name") or "Новая регата", "оз. Синара", datetime.now().strftime("%d.%m.%Y"), time.time())
)
rid = cur.lastrowid
cur.execute("INSERT INTO regatta_classes (sync_uuid, updated_at_ms, regatta_id, name, short_codes, boat_spec_key) VALUES (?, ?, ?, 'Оптимист', 'ОПТ;OPT', 'Оптимист')", (new_uuid(), now_ms(), rid))
cur.execute("INSERT INTO races (sync_uuid, updated_at_ms, regatta_id, name, race_order, included, race_date) VALUES (?, ?, ?, 'Гонка 1', 1, 1, ?)", (new_uuid(), now_ms(), rid, datetime.now().strftime("%d.%m.%Y")))
conn.execute("UPDATE regatta_state SET active_regatta_id = ? WHERE id = 1", (rid,))
enqueue_sync(conn, "regattas", suuid, "UPSERT", {"id": rid, "name": payload.get("name")})
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok", "regatta_id": rid}
@app.patch("/api/regattas/{regatta_id}")
async def api_update_regatta(regatta_id: int, payload: dict):
allowed = {"name", "place", "dates", "chief_judge_name", "chief_secretary_name", "finish_multi_rule", "discard_after_1", "discard_after_2"}
updates = {k: v for k, v in payload.items() if k in allowed}
conn = get_db()
if updates:
updates["updated_at_ms"] = now_ms()
conn.execute("UPDATE regattas SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?", tuple(list(updates.values()) + [regatta_id]))
if "mirror_url" in payload:
conn.execute("UPDATE regatta_state SET mirror_url = ? WHERE id = 1", (str(payload["mirror_url"] or "").strip(),))
conn.commit()
conn.close()
return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/classes")
async def api_add_class(regatta_id: int, payload: dict):
conn = get_db()
conn.execute("INSERT INTO regatta_classes (sync_uuid, updated_at_ms, regatta_id, name, boat_spec_key) VALUES (?, ?, ?, ?, ?)", (new_uuid(), now_ms(), regatta_id, payload.get("name"), payload.get("name")))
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
@app.post("/api/regattas/{regatta_id}/entries/extended")
async def api_add_or_approve_entry(regatta_id: int, payload: dict):
"""Окончательное подтверждение секретарём (PENDING -> APPROVED) или ручное добавление участника."""
conn = get_db()
entry_id = payload.get("entry_id")
sail = str(payload.get("sail_number") or "").strip().upper()
if not sail:
conn.close()
raise HTTPException(status_code=400, detail="Не указан номер на парусе")
class_id = int(payload.get("class_id") or 1)
country = str(payload.get("country") or "RUS").strip().upper()
yacht_name = str(payload.get("yacht_name") or "").strip()
helm_name = str(payload.get("helm_name") or "").strip()
birth_year = str(payload.get("birth_year") or "").strip()
rank_title = str(payload.get("rank_title") or "б/р").strip()
vfps_id = str(payload.get("vfps_id") or "").strip()
city = str(payload.get("city") or "").strip()
coach_name = str(payload.get("coach_name") or "").strip()
handicap = float(payload.get("handicap") or 1.0)
if not entry_id:
row = conn.execute("SELECT id FROM entries WHERE regatta_id = ? AND UPPER(sail_number) = ?", (regatta_id, sail)).fetchone()
if row:
entry_id = row["id"]
if entry_id:
conn.execute(
"""UPDATE entries SET
class_id = ?, country = ?, sail_number = ?, boat_name = ?, helm_name = ?,
helm_birth_year = ?, helm_rank = ?, vfps_id = ?, city = ?, coach = ?,
handicap = ?, status = 'APPROVED', updated_at_ms = ?
WHERE id = ?""",
(class_id, country, sail, yacht_name, helm_name, birth_year, rank_title, vfps_id, city, coach_name, handicap, now_ms(), int(entry_id))
)
else:
suuid = new_uuid()
conn.execute(
"""INSERT INTO entries
(sync_uuid, updated_at_ms, regatta_id, class_id, country, sail_number, boat_name, helm_name, helm_birth_year, helm_rank, vfps_id, city, coach, handicap, status)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'APPROVED')""",
(suuid, now_ms(), regatta_id, class_id, country, sail, yacht_name, helm_name, birth_year, rank_title, vfps_id, city, coach_name, handicap)
)
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/entries")
async def api_add_entry_compat(regatta_id: int, payload: dict):
return await api_add_or_approve_entry(regatta_id, payload)
@app.delete("/api/entries/{entry_id}")
async def api_del_entry(entry_id: int):
conn = get_db()
conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok"}
@app.post("/api/regattas/{regatta_id}/distribute_fleets")
async def api_distribute_fleets(regatta_id: int, payload: dict):
num_fleets = int(payload.get("num_fleets") or 2)
conn = get_db()
entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND status = 'APPROVED' ORDER BY id ASC", (regatta_id,)).fetchall()]
distributed = distribute_fleets_snake(entries, num_fleets)
for item in distributed:
conn.execute("UPDATE entries SET fleet = ?, updated_at_ms = ? WHERE id = ?", (item.get("fleet", ""), now_ms(), item["id"]))
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok", "count": len(distributed)}
@app.get("/api/regattas/{regatta_id}/swap_table")
async def api_swap_table(regatta_id: int, num_races: int = Query(6)):
conn = get_db()
cnt = conn.execute("SELECT COUNT(*) as c FROM entries WHERE regatta_id = ? AND status = 'APPROVED'", (regatta_id,)).fetchone()["c"]
conn.close()
return {"swaps": generate_crew_swap_table(cnt, num_races)}

-------------------- ГОНКИ И 4 ПРОТОКОЛА --------------------

@app.post("/api/regattas/{regatta_id}/races")
async def api_add_race(regatta_id: int):
conn = get_db()
cnt = conn.execute("SELECT COUNT(*) as c FROM races WHERE regatta_id = ?", (regatta_id,)).fetchone()["c"]
conn.execute(
"INSERT INTO races (sync_uuid, updated_at_ms, regatta_id, name, race_order, included, race_date) VALUES (?, ?, ?, ?, ?, 1, ?)",
(new_uuid(), now_ms(), regatta_id, f"Гонка {cnt + 1}", cnt + 1, datetime.now().strftime("%d.%m.%Y"))
)
conn.commit()
conn.close()
return {"status": "ok"}
@app.patch("/api/races/{race_id}/meta")
async def api_update_race_meta(race_id: int, payload: dict):
allowed = {"included", "prep_flag", "weather_info", "comment_text", "race_status", "is_medal_race"}
updates = {k: v for k, v in payload.items() if k in allowed}
if updates:
updates["updated_at_ms"] = now_ms()
conn = get_db()
conn.execute("UPDATE races SET " + ", ".join(f"{k} = ?" for k in updates) + " WHERE id = ?", tuple(list(updates.values()) + [race_id]))
conn.commit()
conn.close()
return {"status": "ok"}
@app.get("/api/races/{race_id}/protocols")
async def api_get_protocols(race_id: int):
conn = get_db()
rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()
conn.close()
grouped = {"ZONE": [], "START": [], "FINISH": [], "PROTEST": []}
for r in rows:
grouped.setdefault(r["protocol_type"], []).append(dict(r))
return {"protocols": grouped}
@app.get("/api/races/{race_id}/errors")
async def api_get_race_errors(race_id: int):
return validate_race_protocols(race_id)
@app.post("/api/races/{race_id}/protocols/{protocol_type}")
async def api_save_protocol(race_id: int, protocol_type: str, payload: dict):
ptype = protocol_type.upper()
conn = get_db()
conn.execute("DELETE FROM race_protocols WHERE race_id = ? AND protocol_type = ?", (race_id, ptype))
for idx, r in enumerate(payload.get("rows") or [], start=1):
sail = (r.get("sail_number") or "").strip().upper()
pen = (r.get("penalty_code") or "").strip().upper()
ftime = str(r.get("finish_time") or "")
conn.execute(
"INSERT INTO race_protocols (sync_uuid, updated_at_ms, race_id, protocol_type, row_order, sail_number, penalty_code, finish_time) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
(new_uuid(), now_ms(), race_id, ptype, idx, sail, pen, ftime)
)
conn.commit()
conn.close()
return {"status": "ok"}
@app.get("/api/regattas/{regatta_id}/standings/{class_id}")
async def api_standings(regatta_id: int, class_id: int):
return calculate_class_standings(regatta_id, class_id)
@app.get("/api/regattas/{regatta_id}/export/{class_id}")
async def api_export(regatta_id: int, class_id: int, fmt: str = Query("csv_utf8")):
data = calculate_class_standings(regatta_id, class_id)
if fmt == "html":
return HTMLResponse(content=export_standings_html(data))
if fmt == "docx":
return Response(
content=export_standings_docx(data),
media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
headers={"Content-Disposition": f"attachment; filename=Protocol_{class_id}.docx"}
)
return Response(
content=export_standings_csv(data, "utf-8-sig"),
media_type="text/csv",
headers={"Content-Disposition": f"attachment; filename=Protocol_{class_id}.csv"}
)

-------------------- МЕРИТЕЛЬНЫЕ ДЕКЛАРАЦИИ И ПРОТЕСТЫ --------------------

@app.get("/api/regattas/{regatta_id}/measurements")
async def api_get_measurements(regatta_id: int):
conn = get_db()
rows = [dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
conn.close()
return {"measurements": rows}
@app.post("/api/regattas/{regatta_id}/measurements")
async def api_save_measurement(regatta_id: int, payload: dict):
conn = get_db()
conn.execute(
"""INSERT INTO measurements
(sync_uuid, updated_at_ms, regatta_id, sail_number, boat_class, measurer_stamp, clothing_weight_kg, status, updated_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
new_uuid(), now_ms(), regatta_id,
str(payload.get("sail_number") or "").upper(),
str(payload.get("boat_class") or "Оптимист"),
str(payload.get("measurer_stamp") or ""),
float(payload.get("clothing_weight_kg") or 0.0),
str(payload.get("status") or "PASSED"),
time.time()
)
)
conn.commit()
conn.close()
return {"status": "ok"}
@app.get("/api/regattas/{regatta_id}/protests")
async def api_get_protests(regatta_id: int):
conn = get_db()
rows = [dict(r) for r in conn.execute("SELECT * FROM protests WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
conn.close()
return {"protests": rows}
@app.post("/api/regattas/{regatta_id}/protests")
async def api_save_protest(regatta_id: int, payload: dict):
conn = get_db()
conn.execute(
"""INSERT INTO protests
(sync_uuid, updated_at_ms, regatta_id, protestor_sail, protestee_sail, rule_cited, decision, created_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
(
new_uuid(), now_ms(), regatta_id,
str(payload.get("protestor_sail") or "").upper(),
str(payload.get("protestee_sail") or "").upper(),
str(payload.get("rule_cited") or ""),
str(payload.get("decision") or "На рассмотрении"),
time.time()
)
)
conn.commit()
conn.close()
return {"status": "ok"}

-------------------- РАСПРЕДЕЛЁННАЯ СИНХРОНИЗАЦИЯ (OFFLINE-FIRST) --------------------

@app.get("/api/sync/export_bundle/{regatta_id}")
async def api_export_sync_bundle(regatta_id: int):
conn = get_db()
bundle = {
"exported_at_ms": now_ms(),
"regatta": dict(conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone() or {}),
"classes": [dict(r) for r in conn.execute("SELECT * FROM regatta_classes WHERE regatta_id = ?", (regatta_id,)).fetchall()],
"entries": [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ?", (regatta_id,)).fetchall()],
"races": [dict(r) for r in conn.execute("SELECT * FROM races WHERE regatta_id = ?", (regatta_id,)).fetchall()],
}
conn.close()
return Response(
content=json.dumps(bundle, ensure_ascii=False, indent=2),
media_type="application/json",
headers={"Content-Disposition": f"attachment; filename=PaRUS_SyncBundle_{regatta_id}.json"}
)
@app.post("/api/sync/push")
async def api_sync_push(payload: dict):
items = payload.get("items") or []
conn = get_db()
for it in items:
conn.execute(
"INSERT OR IGNORE INTO sync_outbox (sync_uuid, entity_table, action, payload_json, created_at_ms, synced) VALUES (?, ?, ?, ?, ?, 1)",
(it.get("sync_uuid") or new_uuid(), it.get("entity_table") or "", it.get("action") or "", it.get("payload_json") or "{}", it.get("created_at_ms") or now_ms())
)
conn.commit()
conn.close()
return {"status": "ok", "accepted": len(items)}
@app.post("/api/telemetry/batch")
async def api_telemetry_batch(payload: dict):
"""Приём накопленного оффлайн-хвоста точек со смартфона после обрыва связи."""
client_id = str(payload.get("client_id") or "BOAT")
sail = str(payload.get("sail_number") or client_id).upper()
points = payload.get("points") or []
conn = get_db()
for pt in points:
lat = float(pt.get("lat") or 0.0)
lon = float(pt.get("lon") or 0.0)
sog = float(pt.get("sog") or 0.0)
ts = float(pt.get("ts") or time.time() * 1000) / 1000.0
if lat != 0.0 and lon != 0.0:
conn.execute("INSERT INTO live_trail_history (client_id, lat, lon, sog, ts) VALUES (?, ?, ?, ?, ?)", (client_id, lat, lon, sog, ts))
conn.execute("DELETE FROM live_trail_history WHERE client_id = ? AND id NOT IN (SELECT id FROM live_trail_history WHERE client_id = ? ORDER BY id DESC LIMIT 400)", (client_id, client_id))
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok", "sail": sail, "merged_points": len(points)}

-------------------- УПРАВЛЕНИЕ ГОНКОЙ И WEBSOCKET --------------------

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
marks.setdefault(k, {"name": k, "round": "PORT"}).update({"lat": float(cmd.value["lat"]), "lon": float(cmd.value["lon"])})
conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
elif cmd.action == "SET_BOUNDARY" and cmd.value is not None:
conn.execute("UPDATE regatta_state SET boundary_json = ? WHERE id = 1", (json.dumps(cmd.value.get("points") or []),))
elif cmd.action == "SET_WIND" and cmd.value:
conn.execute("UPDATE regatta_state SET wind_mode = ?, wind_dir_deg = ?, wind_speed_kts = ? WHERE id = 1", (cmd.value.get("mode", "AUTO"), float(cmd.value.get("dir", 180)), float(cmd.value.get("speed", 8.5))))
elif cmd.action == "START_TIMER":
sec = int((cmd.value or {}).get("seconds", 300))
flag = str((cmd.value or {}).get("prep_flag", "P")).upper()
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = ''")
conn.execute("UPDATE regatta_state SET race_status = 'STARTING', start_timestamp = ?, prep_duration_sec = ?, prep_flag = ? WHERE id = 1", (now + sec, sec, flag))
elif cmd.action == "GENERAL_RECALL":
conn.execute("UPDATE regatta_state SET race_status = 'GENERAL_RECALL', start_timestamp = 0 WHERE id = 1")
elif cmd.action == "CLEAR_OCS" and cmd.value:
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = '' WHERE client_id = ?", (cmd.value.get("boat_id", ""),))
elif cmd.action == "REQUEST_ALL_TRACKS":
await manager.send_to_role("racer", {"type": "CMD", "command": "UPLOAD_AND_STOP"})
elif cmd.action == "UMPIRE_DECISION" and cmd.value:
sail = str(cmd.value.get("sail_number") or "").upper()
turns = int(cmd.value.get("turns") or 0)
if sail:
conn.execute("UPDATE live_telemetry SET active_penalty_turns = ? WHERE sail_number = ?", (turns, sail))
ev = {"sail_number": sail, "flag": cmd.value.get("flag") or "RED_1", "turns": turns, "rule": cmd.value.get("rule") or "ППГ", "note": cmd.value.get("note") or "", "ts": now}
await manager.broadcast_all({"type": "UMPIRE_EVENT", "event": ev})
elif cmd.action == "RESET_RACE":
conn.execute("DELETE FROM live_trail_history")
conn.execute("UPDATE regatta_state SET race_status = 'PREPARATION', start_timestamp = 0 WHERE id = 1")
conn.execute("UPDATE live_telemetry SET auto_ocs_flag = '', active_penalty_turns = 0")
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
pts = []
if text.startswith("["):
pts = json.loads(text)
elif text.startswith("{"):
pts = json.loads(text).get("points") or []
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
@app.post("/api/judge/log")
async def api_judge_log(payload: dict):
conn = get_db()
sail = str(payload.get("sail_number") or "").upper()
ev = str(payload.get("event") or "LOG")
if ev == "PENALTY_TAKEN" and sail:
conn.execute("UPDATE live_telemetry SET active_penalty_turns = 0 WHERE sail_number = ?", (sail,))
conn.execute(
"INSERT INTO judge_logs (sync_uuid, created_at, role, race_number, sail_number, event, lat, lon, note, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
(
new_uuid(), time.time(),
str(payload.get("role") or "judge"),
int(payload.get("race_number") or 1),
sail, ev,
float(payload.get("lat") or 0.0),
float(payload.get("lon") or 0.0),
str(payload.get("note") or ""),
json.dumps(payload, ensure_ascii=False)
)
)
conn.commit()
conn.close()
manager.dirty = True
return {"status": "ok"}
@app.websocket("/ws/{role}/{client_id}")
async def ws_endpoint(ws: WebSocket, role: str, client_id: str):
await manager.connect(ws, role, client_id)
await ws.send_json(build_full_state())
try:
while True:
data = await ws.receive_json()
if data.get("type") == "TELEMETRY":
conn = get_db()
st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
lat, lon = float(data.get("lat") or 0.0), float(data.get("lon") or 0.0)
sog = float(data.get("sog") or 0.0)
prev = conn.execute("SELECT auto_ocs_flag, active_penalty_turns FROM live_telemetry WHERE client_id = ?", (client_id,)).fetchone()
ocs_flag = prev["auto_ocs_flag"] if prev else ""
pen_turns = int(prev["active_penalty_turns"] or 0) if prev else 0
rc, pin, m1 = marks.get("rc_boat"), marks.get("start_pin"), marks.get("mark_1")
if role == "racer" and rc and pin and m1 and st["start_timestamp"] > 0 and not ocs_flag:
rem = float(st["start_timestamp"]) - time.time()
if -1.5 <= rem <= 2.5 and signed_dist_to_line_m(lat, lon, rc["lat"], rc["lon"], pin["lat"], pin["lon"], m1["lat"], m1["lon"]) > 0.3:
ocs_flag = "OCS"
sail = (data.get("sail_number") or client_id).strip().upper()
helm = data.get("helm_name") or "Спортсмен"
bclass = data.get("boat_class") or "Оптимист"
if role == "racer" and st["is_running"]:
register_incoming_racer_request(conn, st["active_regatta_id"], data, client_id)
conn.execute(
"""INSERT OR REPLACE INTO live_telemetry
(client_id, role, sail_number, helm_name, vfps_id, city, coach, boat_class, battery, last_seen, auto_ocs_flag, active_penalty_turns, telemetry_json)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
(
client_id, role, sail, helm,
data.get("vfps_id") or "", data.get("city") or "", data.get("coach") or "",
bclass, int(data.get("battery") or 100), time.time(), ocs_flag, pen_turns,
json.dumps(data, ensure_ascii=False)
)
)
if lat != 0.0 and lon != 0.0:
conn.execute("INSERT INTO live_trail_history (client_id, lat, lon, sog, ts) VALUES (?, ?, ?, ?, ?)", (client_id, lat, lon, sog, time.time()))
conn.execute("DELETE FROM live_trail_history WHERE client_id = ? AND id NOT IN (SELECT id FROM live_trail_history WHERE client_id = ? ORDER BY id DESC LIMIT 300)", (client_id, client_id))
conn.commit()
conn.close()
manager.dirty = True
elif data.get("type") == "PING_MARK":
k = data.get("key")
if k:
conn = get_db()
st = conn.execute("SELECT marks_json FROM regatta_state WHERE id = 1").fetchone()
marks = json.loads(st["marks_json"] or "{}")
marks.setdefault(k, {"name": data.get("name") or k, "round": "PORT"}).update({"lat": float(data["lat"]), "lon": float(data["lon"])})
conn.execute("UPDATE regatta_state SET marks_json = ? WHERE id = 1", (json.dumps(marks, ensure_ascii=False),))
conn.commit()
conn.close()
manager.dirty = True
except WebSocketDisconnect:
manager.disconnect(role, client_id)
if name == "main":
import uvicorn
uvicorn.run(app, host="0.0.0.0", port=8000)
'''
write_file(os.path.join(SRV, "server.py"), SERVER_PY)

==============================================================================


4. INDEX.HTML (Clean UTF-8, Fixed HUD, Fleet Tree Visibility, Pending Badge)


==============================================================================

INDEX_HTML = r'''




PaRUS v3.0 — Телеметрия, Трансляция SailGP и Офис Регаты
PaRUS 3.0
Флот: 0


▶ Запустить Регату

Гонщик: ----
Все PIN



Ветер:

АВТО
РУЧНОЙ

°
уз
 ESP/ГК
05:00

Флаг P
Флаг I
Флаг Z
Флаг U
Black Flag

5м
3м
Отзыв
Сброс


Эфир / SailGP
Дистанция и ППГ
Регата (Офис) 0
Разбор (Replay)






Камера, Фон и Хромакей

3D Наклон
Следить за лидером



Тактическая вода (#0a2540)
Спутник + Вода
Тёмная карта (OSM)
Хромакей (#00FF00)



Дистанции и Флоты (Фильтр карты)
Снятие галочки скрывает флот только с карты; судейский контроль старта и знаков работает в фоне для всех.

Слои AR-графики (LiveLine)
 Границы BOUNDARY
 Сетка ветра
 Лейнлайны и старт
 Зоны 3×LOA (Пр. 18)
 Подсветка ППГ
 Шлейфы треков
 Выноски над лодками
 Виджеты эфира (HUD)
Цепочка дистанций и Флот

Цепочка от лидера

Метры (м)
Корпуса (LOA)
Секунды (с)



Собрать треки
Разбудить

Ожидание телеметрии яхт...

Конструктор дистанции (Клик по карте)

+ Знак
- Знак
Граница зоны
 Раздельное финишное судно ГК
Нажмите кнопку знака и кликните точку на воде

Последовательность огибания:




Контроль старта (OCS / UFD / BFD)
Нарушений линии старта нет.


Инспектор ППГ 2025–2028 и Пульт Ампайра

Яхта А...
Яхта Б...

Выберите две яхты для анализа правил 10, 11/12/17 и зоны 3×LOA (Пр. 18).



Красный (1 оборот)
Красный (2 оборота)
Жёлтый (Пр. 42)
Зелёно-белый (Нет наруш.)
Синий флаг




Выдать в эфир


Офис регаты и Секретариат
Полноэкранный модуль управления регатой, подтверждения заявок с воды, 4 протоколами гонки и экспортом в MS Word / CSV.
Открыть Офис Регаты

Архив треков гоночного дня
Обновить

Нажмите Обновить...
Загрузить выбранные треки


RACE 1 · PREP
15.7 км/ч · 180°





Старт

1x
2x
5x
10x


00:00:00
X


Суточные коды доступа к регате (действуют до 00:00)
X



Офис регаты и Судейский движок (ППГ 2025–2028)

+ Новая регата
Закрыть



1. Параметры и Классы
2. Участники и Заявки
3. Гонки и 4 Протокола
4. Результаты и Печать
5. Справочники / Синхронизация







'''
write_file(os.path.join(SRV, "index.html"), INDEX_HTML)

==============================================================================


5. APP.JS (Full Office 5 Tabs + Pending Entries Funnel + Dynamic 3xLOA + Fleet Tree)




APP_JS = r'''const WS_PROTO = location.protocol === "https:" ? "wss:" : "ws:";
const CLIENT_ID = "DIRECTOR_" + Math.floor(1000 + Math.random() * 9000);
let ws = null;
let lastState = null;
let activeTab = "live";
let pickMarkKey = null;
let drawingBoundary = false;
let tempBoundaryPoints = [];
let followLeader = false;
let is3DPitch = false;
let replayTimer = null;
let replayIdx = 0;
let replayPlaying = false;
let replayTracks = [];
let activeRegattaId = 1;
let activeOfficeSubTab = "params";
let selectedClassId = null;
let selectedRaceId = null;
let selectedProtocolType = "FINISH";
let editingEntryId = null;
// Карта видимости флотов (по умолчанию все видимы на карте; скрытие не влияет на судейский контроль)
const fleetVisibility = {};
const BOAT_LOA_MAP = {
"Оптимист": 2.31, "Кадет": 3.22, "Луч": 4.00, "420": 4.20,
"ILCA 4": 4.23, "ILCA 6": 4.23, "ILCA 7": 4.23, "29er": 4.40,
"Финн": 4.50, "470": 4.70, "Микро": 5.50, "SB20": 6.15,
"MX700": 6.93, "Open 800": 8.00
};
function mk(tag, cls, txt, css) {
const el = document.createElement(tag);
if (cls) el.className = cls;
if (txt !== undefined && txt !== null) el.textContent = String(txt);
if (css) el.style.cssText = css;
return el;
}
const map = L.map("map").setView([56.0910, 60.7302], 15);
document.getElementById("map").style.background = "#0a2540";
const satUrl = ["arcgisonline.com", "ArcGIS", "rest", "services", "World_Imagery", "MapServer", "tile", "{z}", "{y}", "{x}"].join("/");
const tileSat = L.tileLayer(satUrl, { maxZoom: 19 });
const osmUrl = ["openstreetmap.org", "{z}", "{x}", "{y}.png"].join("/");
const tileOsm = L.tileLayer(osmUrl, { maxZoom: 19 });
const boatTrails = {};
const arLayerGroup = L.layerGroup().addTo(map);
const replayLayerGroup = L.layerGroup().addTo(map);
map.on("click", function (e) {
const lat = Number(e.latlng.lat.toFixed(6));
const lon = Number(e.latlng.lng.toFixed(6));
if (drawingBoundary) {
tempBoundaryPoints.push([lat, lon]);
setPickStatus("Точек границы: " + tempBoundaryPoints.length);
redrawAllLayers();
return;
}
if (pickMarkKey) {
sendRaceCmd("UPDATE_MARK", { key: pickMarkKey, lat: lat, lon: lon });
setPickStatus("Знак " + pickMarkKey + " установлен: " + lat + ", " + lon);
pickMarkKey = null;
renderMarkButtons();
}
});
function setPickStatus(txt) {
const el = document.getElementById("pick-status");
if (el) el.textContent = txt;
}
function connectWS() {
ws = new WebSocket(WS_PROTO + "//" + location.host + "/ws/judge/" + CLIENT_ID);
ws.onopen = function () {
const dot = document.getElementById("ws-dot");
if (dot) dot.classList.add("online");
};
ws.onclose = function () {
const dot = document.getElementById("ws-dot");
if (dot) dot.classList.remove("online");
setTimeout(connectWS, 2000);
};
ws.onmessage = function (ev) {
try {
const msg = JSON.parse(ev.data);
if (msg.type === "STATE_UPDATE") {
lastState = msg;
if (msg.race && msg.race.active_regatta_id) {
activeRegattaId = msg.race.active_regatta_id;
}
recordTrails(msg.boats || {}, msg.trails || {});
syncTopbar(msg);
renderFleetVisibilityTree();
syncRrsSelectors();
renderFleetAndHud();
renderMarkButtons();
renderOcsAlerts();
updateRrsAnalysis();
redrawAllLayers();
} else if (msg.type === "UMPIRE_EVENT" && msg.event) {
pushBroadcastCard(
"РЕШЕНИЕ АМПАЙРА · " + (msg.event.sail_number || ""),
(msg.event.flag || "") + " (" + (msg.event.rule || "ППГ") + ") " + (msg.event.note || ""),
"penalty"
);
}
} catch (err) {
console.error("WS parse error", err);
}
};
}
function pushBroadcastCard(title, body, kind) {
const box = document.getElementById("broadcast-cards");
if (!box) return;
const card = mk("div", "bcast-card" + (kind === "velocity" ? " velocity" : ""));
card.appendChild(mk("div", "bcast-title", title));
card.appendChild(mk("div", "bcast-body", body));
box.appendChild(card);
setTimeout(function () {
if (card.parentNode) card.parentNode.removeChild(card);
}, 9000);
}
function recordTrails(boats, serverTrails) {
if (serverTrails && typeof serverTrails === "object") {
Object.entries(serverTrails).forEach(function (pair) {
const cid = pair[0], pts = pair[1];
if (Array.isArray(pts) && pts.length) {
boatTrails[cid] = pts.slice();
}
});
}
Object.values(boats).forEach(function (b) {
const t = b.telemetry || {};
if (!t.lat || !t.lon) return;
if (!boatTrails[b.client_id]) boatTrails[b.client_id] = [];
const arr = boatTrails[b.client_id];
const last = arr.length ? arr[arr.length - 1] : null;
if (!last || Math.abs(last[0] - t.lat) > 1e-6 || Math.abs(last[1] - t.lon) > 1e-6) {
arr.push([t.lat, t.lon]);
if (arr.length > 300) arr.shift();
}
});
}
function syncTopbar(st) {
const race = st.race || {};
const boats = Object.values(st.boats || {});
const fc = document.getElementById("fleet-count");
if (fc) fc.textContent = "Флот: " + boats.length;
const pBadge = document.getElementById("pending-badge");
const pCnt = Number(st.pending_entries_count || 0);
if (pBadge) {
if (pCnt > 0) {
pBadge.textContent = "+" + pCnt;
pBadge.classList.remove("hidden");
} else {
pBadge.classList.add("hidden");
}
}
const btnLife = document.getElementById("btn-regatta-toggle");
const pinsStrip = document.getElementById("pins-strip");
if (btnLife) {
if (race.is_running) {
btnLife.textContent = "⏹ Завершить Регату";
btnLife.className = "btn btn-danger btn-regatta-live";
if (pinsStrip) pinsStrip.classList.remove("hidden");
const pr = document.getElementById("pin-racer");
if (pr) pr.textContent = (race.pins && race.pins.racer) || "----";
} else {
btnLife.textContent = "▶ Запустить Регату";
btnLife.className = "btn btn-start-regatta";
if (pinsStrip) pinsStrip.classList.add("hidden");
}
}
const wDir = document.getElementById("wind-dir");
const wSpd = document.getElementById("wind-spd");
const wMode = document.getElementById("wind-mode");
if (wDir && document.activeElement !== wDir) wDir.value = Math.round(race.wind_dir_deg || 180);
if (wSpd && document.activeElement !== wSpd) wSpd.value = Number(race.wind_speed_kts || 8.5).toFixed(1);
if (wMode && document.activeElement !== wMode) wMode.value = race.wind_mode || "AUTO";
const hudRace = document.getElementById("hud-race-info");
if (hudRace) hudRace.textContent = "RACE " + (race.race_number || 1) + " · " + (race.status || "PREP");
const hudWind = document.getElementById("hud-wind-info");
if (hudWind) {
const kmh = ((race.wind_speed_kts || 0) * 1.852).toFixed(1);
hudWind.textContent = kmh + " км/ч · " + Math.round(race.wind_dir_deg || 180) + "°";
}
}
setInterval(function () {
const el = document.getElementById("race-timer");
if (!el || !lastState || !lastState.race) return;
const ts = Number(lastState.race.start_timestamp || 0);
if (!ts) {
el.textContent = "05:00";
el.style.color = "#e2e8f0";
return;
}
const diff = Math.round(ts - Date.now() / 1000);
const abs = Math.abs(diff);
const mm = String(Math.floor(abs / 60)).padStart(2, "0");
const ss = String(abs % 60).padStart(2, "0");
if (diff > 0) {
el.textContent = "-" + mm + ":" + ss;
el.style.color = diff <= 60 ? "#f59e0b" : "#38bdf8";
} else {
el.textContent = "+" + mm + ":" + ss;
el.style.color = "#10b981";
}
}, 250);
async function apiJson(url, opts) {
const options = opts || {};
const res = await fetch(url, {
headers: { "Content-Type": "application/json" },
method: options.method || "GET",
body: options.body
});
if (!res.ok) throw new Error(await res.text());
return res.json();
}
async function toggleRegattaLifecycle() {
const running = lastState && lastState.race && lastState.race.is_running;
if (running) {
if (!confirm("Остановить активную регату?")) return;
await apiJson("/api/regatta/stop", { method: "POST" });
} else {
const res = await apiJson("/api/regatta/start", {
method: "POST",
body: JSON.stringify({ regatta_id: activeRegattaId })
});
openPinsModal(res);
}
}
function openPinsModal(overrideData) {
const modal = document.getElementById("pins-modal");
const body = document.getElementById("pins-modal-body");
if (!modal || !body) return;
body.innerHTML = "";
const pins = (overrideData && overrideData.pins) || (lastState && lastState.race && lastState.race.pins) || {};
const ip = (overrideData && overrideData.lan_ip) || (lastState && lastState.lan_ip) || location.hostname;
const port = location.port || "8000";
const labels = {
racer: "Спортсмены (Яхты)", coach: "Тренер команды",
chief_judge: "Главный судья (ГК)", course_setter: "Установщик дистанции",
start_judge: "Стартовое судно ГК", finish_judge: "Финишное судно ГК",
umpire: "Ампайры (Вода)", measurer: "Меритель (Обмер)",
shore_judge: "Береговой судья"
};
body.appendChild(mk("p", "", "Адрес сервера в Wi-Fi / LAN: http://" + ip + ":" + port, "margin-bottom:10px;color:#38bdf8;font-weight:700;"));
const grid = mk("div", "pin-grid");
Object.entries(labels).forEach(function (pair) {
const card = mk("div", "pin-card");
card.appendChild(mk("span", "", pair[1]));
card.appendChild(mk("span", "pin-code-val", pins[pair[0]] || "----"));
grid.appendChild(card);
});
body.appendChild(grid);
modal.classList.remove("hidden");
}
function closePinsModal() {
const m = document.getElementById("pins-modal");
if (m) m.classList.add("hidden");
}
async function sendRaceCmd(action, value) {
await apiJson("/api/race/command", {
method: "POST",
body: JSON.stringify({ action: action, value: value || null })
});
}
function startRaceTimer(seconds) {
const flagEl = document.getElementById("prep-flag");
sendRaceCmd("START_TIMER", { seconds: seconds, prep_flag: flagEl ? flagEl.value : "P" });
}
function updateWind() {
const mode = document.getElementById("wind-mode").value || "AUTO";
const dir = Number(document.getElementById("wind-dir").value || 180);
const speed = Number(document.getElementById("wind-spd").value || 8.5);
const sensor_override = Boolean(document.getElementById("wind-sensor-ovr").checked);
sendRaceCmd("SET_WIND", { mode: mode, dir: dir, speed: speed, sensor_override: sensor_override });
}