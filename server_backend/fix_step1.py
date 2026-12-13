import os
import py_compile

DATABASE_PY = '''import os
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
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sync_uuid TEXT DEFAULT '',updated_at_ms INTEGER DEFAULT 0,
regatta_id INTEGER NOT NULL,
sail_number TEXT DEFAULT '',
boat_class TEXT DEFAULT 'Оптимист',
cert_number TEXT DEFAULT '',
measurer_name TEXT DEFAULT 'Меритель ВФПС',
measurer_stamp TEXT DEFAULT '',
hull_ok INTEGER DEFAULT 1,
sails_ok INTEGER DEFAULT 1,
safety_ok INTEGER DEFAULT 1,
clothing_weight_kg REAL DEFAULT 0.0,
status TEXT DEFAULT 'PASSED',
notes TEXT DEFAULT '',
updated_at REAL DEFAULT 0
)""")
c.execute("""CREATE TABLE IF NOT EXISTS live_telemetry (
client_id TEXT PRIMARY KEY,
role TEXT DEFAULT 'racer',
sail_number TEXT DEFAULT '',
helm_name TEXT DEFAULT '',
boat_class TEXT DEFAULT 'Оптимист',
vfps_id TEXT DEFAULT '',
city TEXT DEFAULT '',
coach_name TEXT DEFAULT '',
battery INTEGER DEFAULT 100,
last_seen REAL DEFAULT 0,
auto_ocs_flag TEXT DEFAULT '',
boundary_violation INTEGER DEFAULT 0,
active_penalty_turns INTEGER DEFAULT 0,
telemetry_json TEXT DEFAULT '{}'
)""")
c.execute("""CREATE TABLE IF NOT EXISTS live_trail_history (
id INTEGER PRIMARY KEY AUTOINCREMENT,
client_id TEXT NOT NULL,
lat REAL NOT NULL,
lon REAL NOT NULL,
sog REAL DEFAULT 0.0,
ts REAL NOT NULL
)""")
c.execute("""CREATE TABLE IF NOT EXISTS judge_logs (
id INTEGER PRIMARY KEY AUTOINCREMENT,
sync_uuid TEXT DEFAULT '',
role TEXT DEFAULT '',
race_number INTEGER DEFAULT 1,
sail_number TEXT DEFAULT '',
event TEXT DEFAULT '',
lat REAL DEFAULT 0.0,
lon REAL DEFAULT 0.0,
note TEXT DEFAULT '',
ts REAL DEFAULT 0
)""")
c.execute("""CREATE TABLE IF NOT EXISTS sync_outbox (
id INTEGER PRIMARY KEY AUTOINCREMENT,
event_uuid TEXT UNIQUE,
table_name TEXT NOT NULL,
record_uuid TEXT NOT NULL,
op TEXT NOT NULL,
payload_json TEXT NOT NULL,
created_at_ms INTEGER NOT NULL,
synced INTEGER DEFAULT 0
)""")
c.execute("CREATE TABLE IF NOT EXISTS boat_classes_catalog (name TEXT PRIMARY KEY, spec_json TEXT NOT NULL)")
_ensure_column(conn, "regatta_state", "pins_date TEXT DEFAULT ''")
_ensure_column(conn, "regatta_state", "mirror_url TEXT DEFAULT ''")
_ensure_column(conn, "regatta_state", "node_id TEXT DEFAULT ''")
_ensure_column(conn, "entries", "sync_uuid TEXT DEFAULT ''")
_ensure_column(conn, "entries", "updated_at_ms INTEGER DEFAULT 0")
_ensure_column(conn, "entries", "yacht_name TEXT DEFAULT ''")
_ensure_column(conn, "entries", "birth_year TEXT DEFAULT ''")
_ensure_column(conn, "entries", "rank_title TEXT DEFAULT 'б/р'")
_ensure_column(conn, "entries", "role_title TEXT DEFAULT 'рулевой'")
_ensure_column(conn, "entries", "coach_name TEXT DEFAULT ''")
_ensure_column(conn, "entries", "fleet TEXT DEFAULT 'Общий'")
_ensure_column(conn, "entries", "handicap REAL DEFAULT 1.0")
_ensure_column(conn, "entries", "client_id TEXT DEFAULT ''")
_ensure_column(conn, "races", "prep_flag TEXT DEFAULT 'P'")
_ensure_column(conn, "races", "weather_info TEXT DEFAULT ''")
_ensure_column(conn, "races", "comment_text TEXT DEFAULT ''")
_ensure_column(conn, "races", "race_status TEXT DEFAULT 'Официальная'")
_ensure_column(conn, "races", "race_date TEXT DEFAULT ''")
_ensure_column(conn, "races", "start_date TEXT DEFAULT ''")
_ensure_column(conn, "race_protocols", "finish_time TEXT DEFAULT ''")
_ensure_column(conn, "race_protocols", "locked INTEGER DEFAULT 0")
_ensure_column(conn, "live_telemetry", "vfps_id TEXT DEFAULT ''")
_ensure_column(conn, "live_telemetry", "city TEXT DEFAULT ''")
_ensure_column(conn, "live_telemetry", "coach_name TEXT DEFAULT ''")
_ensure_column(conn, "live_trail_history", "sog REAL DEFAULT 0.0")
for cname, spec in DEFAULT_BOAT_CLASSES.items():
c.execute(
"INSERT OR IGNORE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)",
(cname, json.dumps(spec, ensure_ascii=False)),
)
dmarks = json.dumps({
"rc_boat": {"lat": 56.0885, "lon": 60.7320, "name": "Судно ГК", "round": "STBD"},
"start_pin": {"lat": 56.0885, "lon": 60.7285, "name": "Старт (Красный)", "round": "PORT"},
"mark_1": {"lat": 56.0955, "lon": 60.7302, "name": "Знак 1", "round": "PORT"},
"mark_2": {"lat": 56.0875, "lon": 60.7302, "name": "Знак 2", "round": "PORT"},
"finish_pin": {"lat": 56.0885, "lon": 60.7275, "name": "Финиш (Синий)", "round": "PORT"},
}, ensure_ascii=False)
today_str = datetime.now().strftime("%Y-%m-%d")
c.execute(
"INSERT OR IGNORE INTO regatta_state (id, pins_json, pins_date, node_id, marks_json, routes_json) VALUES (1, ?, ?, ?, ?, ?)",
(json.dumps(_generate_unique_pins()), today_str, new_uuid(), dmarks, json.dumps({"ALL": ["mark_1", "mark_2", "finish"]})),
)
c.execute("UPDATE regatta_state SET node_id = ? WHERE id = 1 AND (node_id IS NULL OR node_id = '')", (new_uuid(),))
if not c.execute("SELECT id FROM regattas LIMIT 1").fetchone():
c.execute(
"INSERT INTO regattas (id, sync_uuid, updated_at_ms, name, place, dates, chief_judge_name, chief_secretary_name, created_at) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)",
(new_uuid(), now_ms(), "Открытая регата Кубок оз. Синара", "оз. Синара, г. Снежинск", datetime.now().strftime("%d.%m.%Y"), "Председатель ГК", "Главный секретарь", time.time()),
)
c.execute(
"INSERT INTO regatta_classes (id, sync_uuid, updated_at_ms, regatta_id, name, short_codes, boat_spec_key, scoring_system, sub_1, sub_2) VALUES (1, ?, ?, 1, 'Оптимист', 'ОПТ;OPT;О', 'Оптимист', 'LINEAR', 'Девушки', 'Младшие')",
(new_uuid(), now_ms()),
)
c.execute(
"INSERT INTO races (id, sync_uuid, updated_at_ms, regatta_id, name, race_order, included, race_date, start_date) VALUES (1, ?, ?, 1, 'Гонка 1', 1, 1, ?, ?)",
(new_uuid(), now_ms(), datetime.now().strftime("%d-%m-%Y"), datetime.now().strftime("%d-%m-%Y")),
)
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
'''
SCORING_ENGINE_PY = '''import io
import csv
import math
import html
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
clean_seq = [m for m in sequence if m != "finish"]
started = False
finished = False
seq_idx = 0
m1 = marks.get("mark_1")
course_sign = side_of_line(m1["lat"], m1["lon"], sp["lat"], sp["lon"], rc["lat"], rc["lon"]) if m1 else 1.0
mark_sweep = 0.0
prev_bearing = None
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
if seq_idx < len(clean_seq):
mkey = clean_seq[seq_idx]
mk = marks.get(mkey)
if mk:
dx = (lon1 - mk["lon"]) * 111320.0 * math.cos(math.radians(mk["lat"]))
dy = (lat1 - mk["lat"]) * 111132.0
dist = math.hypot(dx, dy)
if dist <= 45.0:
cur_brg = math.atan2(dy, dx)
if prev_bearing is not None:
delta = (cur_brg - prev_bearing + math.pi) % (2.0 * math.pi) - math.pi
mark_sweep += delta
prev_bearing = cur_brg
round_side = (mk.get("round") or "PORT").upper()
# PORT = против часовой (+sweep > 1.8 рад), STBD = по часовой (-sweep < -1.8 рад)
ok_sweep = (mark_sweep >= 1.8) if round_side == "PORT" else (mark_sweep <= -1.8)
if ok_sweep:
seq_idx += 1
mark_sweep = 0.0
prev_bearing = None
else:
mark_sweep = 0.0
prev_bearing = None
if started and seq_idx >= len(clean_seq) and frc and fpin:
f0 = side_of_line(lat0, lon0, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"])
f1 = side_of_line(lat1, lon1, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"])
if (f0 * f1) <= 0:
finished = True
break
if not started:
return {"valid": False, "code": "OCS", "reason": "Не зафиксирован правильный старт"}
if seq_idx < len(clean_seq):
return {"valid": False, "code": "NSC", "reason": f"Нарушено Правило верёвочки: пройдено {seq_idx} из {len(clean_seq)} знаков"}
if not finished:
return {"valid": False, "code": "DNF", "reason": "Не пересечена линия финиша"}
return {"valid": True, "code": "", "reason": "Дистанция пройдена чисто по Правилу верёвочки"}
def validate_race_protocols(race_id: int) -> dict:
conn = get_db()
rc = conn.execute("SELECT regatta_id FROM races WHERE id = ?", (race_id,)).fetchone()
if not rc:
conn.close()
return {"valid": True, "errors": []}
reg_id = rc["regatta_id"]
approved_sails = {
(r["sail_number"] or "").strip().upper()
for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'APPROVED'", (reg_id,)).fetchall()
}
pending_sails = {
(r["sail_number"] or "").strip().upper()
for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'PENDING'", (reg_id,)).fetchall()
}
rows = [dict(r) for r in conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()]
conn.close()
errors = []
seen = set()
by_type = {"ZONE": set(), "START": set(), "FINISH": set(), "PROTEST": set()}
for r in rows:
ptype = (r["protocol_type"] or "").upper()
sail = (r["sail_number"] or "").strip().upper()
if not sail:
continue
if (ptype, sail) in seen:
errors.append(f"Дубль паруса {sail} в протоколе {ptype}")
seen.add((ptype, sail))
by_type.setdefault(ptype, set()).add(sail)
if sail in pending_sails:
errors.append(f"Парус {sail} находится в заявках с воды (не подтверждён секретарём в Участниках)")
elif approved_sails and sail not in approved_sails:
errors.append(f"Парус {sail} в протоколе {ptype} отсутствует в списке заявленных участников")
if by_type["START"]:
for sail in sorted(by_type["FINISH"] - by_type["START"]):
errors.append(f"Парус {sail} есть в Финишном протоколе, но отсутствует в Стартовом")
return {"valid": len(errors) == 0, "errors": errors}
def calculate_class_standings(regatta_id: int, class_id: int) -> dict:
conn = get_db()
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
cls = conn.execute("SELECT * FROM regatta_classes WHERE id = ?", (class_id,)).fetchone()
entries = conn.execute(
"SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC",
(regatta_id, class_id),
).fetchall()
races = conn.execute(
"SELECT * FROM races WHERE regatta_id = ? AND included = 1 ORDER BY race_order ASC",
(regatta_id,),
).fetchall()
class_sails = {(e["sail_number"] or "").strip().upper() for e in entries}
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
# Считаем позицию финиша строго среди лодок текущего класса
class_finishes = [
fr for fr in protos.get("FINISH", [])
if (fr["sail_number"] or "").strip().upper() in class_sails
]
fin_pos = None
for idx, fr in enumerate(class_finishes, start=1):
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
buf = io.StringIO()
w = csv.writer(buf, delimiter=";")
races = data.get("races") or []
w.writerow(["Место", "Парус", "Рулевой", "Город"] + [r["name"] for r in races] + ["Всего", "Чистые"])
for r in data.get("standings") or []:
w.writerow([r["place"], r["sail_number"], r["helm_name"], r["city"]] + r["race_cells"] + [r["total_points"], r["net_points"]])
return buf.getvalue().encode(encoding, errors="replace")
def export_standings_html(data: dict) -> str:
reg = data.get("regatta") or {}
cls = data.get("class_info") or {}
races = data.get("races") or []
rows_html = ""
for r in data.get("standings") or []:
cells = "".join(f"{html.escape(str(c))}" for c in r["race_cells"])
rows_html += (
f"{r['place']}{html.escape(str(r['sail_number']))}"
f"{html.escape(str(r['helm_name']))}"
f"{html.escape(str(r['city'] or ''))}{cells}"
f"{r['total_points']}{r['net_points']}"
)
ths = "".join(f"{html.escape(str(r['name']))}" for r in races)
title = html.escape(f"{reg.get('name', 'Регата')} — Класс: {cls.get('name', '')}")
return (
"Протокол ППГ-25"
"body{font-family:Arial,sans-serif;padding:24px;color:#111}h2{margin-bottom:4px}"
".meta{color:#444;margin-bottom:16px;font-size:13px}table{border-collapse:collapse;width:100%;font-size:13px}"
"th,td{border:1px solid #333;padding:6px 8px;text-align:center}th{background:#f1f5f9}"
f"Официальные результаты (ППГ 2025–2028){title}"
f"МестоПарусРулевойГород{ths}ВсегоЧистые"
f"{rows_html}"
)
def export_standings_docx(data: dict) -> bytes:
from docx import Document
doc = Document()
reg = data.get("regatta") or {}
cls = data.get("class_info") or {}
doc.add_heading(f"Официальный протокол соревнований — {cls.get('name', '')}", level=1)
if reg.get("name"):
doc.add_paragraph(f"{reg.get('name')} | {reg.get('place', '')} | {reg.get('dates', '')}")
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
row_cells[i].text = str(v)
out = io.BytesIO()
doc.save(out)
return out.getvalue()
def export_sailingraces_lists(regatta_id: int) -> dict:
conn = get_db()
entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
conn.close()
return {"entries": entries}
def generate_crew_swap_table(num_boats: int, num_races: int) -> list:
if num_boats <= 0:
return []
return [{"race": r + 1, "assignments": [((b + r) % num_boats) + 1 for b in range(num_boats)]} for r in range(num_races)]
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
with open("database.py", "w", encoding="utf-8") as f:
 f.write(DATABASE_PY)
with open("scoring_engine.py", "w", encoding="utf-8") as f:
 f.write(SCORING_ENGINE_PY)
for fn in ("database.py", "scoring_engine.py"):
 py_compile.compile(fn, doraise=True)
print(f"[OK] {fn} скомпилирован без ошибок.")