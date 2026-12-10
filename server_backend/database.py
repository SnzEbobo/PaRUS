import os
import json
import time
import shutil
import sqlite3
import random
from datetime import datetime
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "parus.db")
TMP_BACKUP_PATH = os.path.join(BASE_DIR, "parus_autosave.tmp")

DEFAULT_BOAT_CLASSES: Dict[str, Dict[str, Any]] = {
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


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def create_emergency_backup() -> None:
    try:
        if os.path.exists(DB_PATH):
            shutil.copy2(DB_PATH, TMP_BACKUP_PATH)
    except Exception:
        pass


def _generate_unique_pins() -> Dict[str, str]:
    pool = random.sample(range(1000, 9999), 8)
    return {
        "racer": f"{pool[0]:04d}",
        "chief_judge": f"{pool[1]:04d}",
        "course_setter": f"{pool[2]:04d}",
        "start_judge": f"{pool[3]:04d}",
        "finish_judge": f"{pool[4]:04d}",
        "umpire": f"{pool[5]:04d}",
        "measurer": f"{pool[6]:04d}",
        "shore_judge": f"{pool[7]:04d}",
    }


def init_db() -> None:
    conn = get_db()
    c = conn.cursor()

    # 1. Глобальное состояние активной регаты и телеметрии
    c.execute("""
        CREATE TABLE IF NOT EXISTS regatta_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            is_running INTEGER DEFAULT 0,
            active_regatta_id INTEGER DEFAULT 1,
            race_number INTEGER DEFAULT 1,
            race_status TEXT DEFAULT 'PREPARATION',
            start_timestamp REAL DEFAULT 0,
            prep_duration_sec INTEGER DEFAULT 300,
            prep_flag TEXT DEFAULT 'P',
            wind_dir_deg REAL DEFAULT 0.0,
            wind_speed_kts REAL DEFAULT 8.0,
            wind_mode TEXT DEFAULT 'AUTO',
            wind_sensor_override INTEGER DEFAULT 0,
            pins_json TEXT DEFAULT '{}',
            marks_json TEXT DEFAULT '{}',
            boundary_json TEXT DEFAULT '[]',
            routes_json TEXT DEFAULT '{}',
            umpire_events_json TEXT DEFAULT '[]'
        )
    """)

    # 2. Соревнования (Спортивная, Крейсерская, Кубок класса)
    c.execute("""
        CREATE TABLE IF NOT EXISTS regattas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            place TEXT DEFAULT 'оз. Синара, г. Снежинск',
            dates TEXT DEFAULT '',
            regatta_type TEXT DEFAULT 'SPORT',
            lang TEXT DEFAULT 'RU',
            chief_judge_name TEXT DEFAULT '',
            chief_secretary_name TEXT DEFAULT '',
            et_calc_prec INTEGER DEFAULT 4,
            et_out_prec INTEGER DEFAULT 4,
            ct_calc_prec INTEGER DEFAULT 4,
            ct_out_prec INTEGER DEFAULT 3,
            pts_out_prec INTEGER DEFAULT 2,
            finish_multi_rule TEXT DEFAULT 'FIRST',
            allow_multi_rdga INTEGER DEFAULT 1,
            cup_formula TEXT DEFAULT 'MUL',
            cup_sub_mode TEXT DEFAULT 'OVERALL',
            unique_key_mode TEXT DEFAULT 'NAME_YEAR',
            created_at REAL DEFAULT 0
        )
    """)

    # 3. Классы / Зачетные группы внутри регаты
    c.execute("""
        CREATE TABLE IF NOT EXISTS regatta_classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regatta_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            short_codes TEXT DEFAULT '',
            boat_spec_key TEXT DEFAULT 'Оптимист',
            scoring_system TEXT DEFAULT 'LINEAR',
            bonus_first INTEGER DEFAULT 0,
            handicap_formula TEXT DEFAULT 'NONE',
            is_summary_group INTEGER DEFAULT 0,
            is_board_class INTEGER DEFAULT 0,
            has_crew_swap INTEGER DEFAULT 0,
            fleet_mode TEXT DEFAULT 'NONE',
            fleet_separate_starts INTEGER DEFAULT 0,
            sub_1 TEXT DEFAULT '',
            sub_2 TEXT DEFAULT '',
            sub_3 TEXT DEFAULT '',
            sub_4 TEXT DEFAULT '',
            discards_json TEXT DEFAULT '[0,0,0,0,1,1,1,1,2,2,2,2]',
            custom_scoring_json TEXT DEFAULT '{}',
            sort_order INTEGER DEFAULT 1,
            FOREIGN KEY (regatta_id) REFERENCES regattas(id) ON DELETE CASCADE
        )
    """)

    # 4. Участники / Заявки регаты (Спортсмены и Крейсерские яхты)
    c.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regatta_id INTEGER NOT NULL,
            class_id INTEGER NOT NULL,
            country TEXT DEFAULT 'RUS',
            sail_number TEXT NOT NULL,
            boat_name TEXT DEFAULT '',
            boat_type TEXT DEFAULT '',
            helm_name TEXT DEFAULT '',
            helm_birth_year TEXT DEFAULT '',
            helm_gender TEXT DEFAULT 'М',
            helm_rank TEXT DEFAULT '',
            vfps_id TEXT DEFAULT '',
            crew_json TEXT DEFAULT '[]',
            city TEXT DEFAULT '',
            team TEXT DEFAULT '',
            coach TEXT DEFAULT '',
            fleet_color TEXT DEFAULT '',
            status TEXT DEFAULT 'APPROVED',
            shore_state TEXT DEFAULT 'ASHORE',
            measured_ok INTEGER DEFAULT 1,
            measurement_notes TEXT DEFAULT '',
            handicap_json TEXT DEFAULT '{}',
            manual_override_json TEXT DEFAULT '{}',
            overall_note TEXT DEFAULT '',
            FOREIGN KEY (regatta_id) REFERENCES regattas(id) ON DELETE CASCADE,
            FOREIGN KEY (class_id) REFERENCES regatta_classes(id) ON DELETE CASCADE
        )
    """)

    # 5. Гонки (и Этапы для Кубка класса)
    c.execute("""
        CREATE TABLE IF NOT EXISTS races (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            regatta_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            race_order INTEGER DEFAULT 1,
            included INTEGER DEFAULT 1,
            non_discardable INTEGER DEFAULT 0,
            is_medal_race INTEGER DEFAULT 0,
            medal_tiebreak INTEGER DEFAULT 1,
            is_qualification INTEGER DEFAULT 0,
            wind_info TEXT DEFAULT '',
            start_date TEXT DEFAULT '',
            class_params_json TEXT DEFAULT '{}',
            cup_stage_json TEXT DEFAULT '{}',
            FOREIGN KEY (regatta_id) REFERENCES regattas(id) ON DELETE CASCADE
        )
    """)

    # 6. Протоколы гонки (ZONE, START, FINISH, PROTEST)
    c.execute("""
        CREATE TABLE IF NOT EXISTS race_protocols (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            race_id INTEGER NOT NULL,
            protocol_type TEXT NOT NULL,
            row_order INTEGER DEFAULT 1,
            entry_id INTEGER,
            country TEXT DEFAULT 'RUS',
            sail_number TEXT DEFAULT '',
            class_code TEXT DEFAULT '',
            finish_time_str TEXT DEFAULT '',
            elapsed_sec REAL DEFAULT 0.0,
            laps INTEGER DEFAULT 1,
            penalty_code TEXT DEFAULT '',
            penalty_value TEXT DEFAULT '',
            rdg_shift INTEGER DEFAULT 0,
            note TEXT DEFAULT '',
            FOREIGN KEY (race_id) REFERENCES races(id) ON DELETE CASCADE
        )
    """)

    # 7. Справочник яхтсменов (аналог sailors.list + ID ВФПС)
    c.execute("""
        CREATE TABLE IF NOT EXISTS sailors_catalog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vfps_id TEXT DEFAULT '',
            full_name TEXT NOT NULL,
            birth_year TEXT DEFAULT '',
            gender TEXT DEFAULT 'М',
            sport_rank TEXT DEFAULT '',
            city TEXT DEFAULT '',
            team TEXT DEFAULT '',
            coach TEXT DEFAULT '',
            default_sail TEXT DEFAULT '',
            default_class TEXT DEFAULT 'Оптимист',
            locked INTEGER DEFAULT 0
        )
    """)

    # 8. Справочник крейсерских яхт и обмеров (аналог offshore.list + ORC / RS-2000)
    c.execute("""
Используйте код с осторожностью.
CREATE TABLE IF NOT EXISTS yachts_catalog (
id INTEGER PRIMARY KEY AUTOINCREMENT,
country TEXT DEFAULT 'RUS',
sail_number TEXT NOT NULL,
boat_name TEXT NOT NULL,
boat_type TEXT DEFAULT '',
city TEXT DEFAULT '',
team TEXT DEFAULT '',
captain_name TEXT DEFAULT '',
handicap_json TEXT DEFAULT '{}',
locked INTEGER DEFAULT 0
)
""")
# 9. Справочник классов и полярных характеристик
c.execute("""
CREATE TABLE IF NOT EXISTS boat_classes_catalog (
name TEXT PRIMARY KEY,
spec_json TEXT NOT NULL
)
""")
# 10. Живая телеметрия яхт и судейских катеров
c.execute("""
CREATE TABLE IF NOT EXISTS live_telemetry (
client_id TEXT PRIMARY KEY,
role TEXT DEFAULT 'racer',
sail_number TEXT DEFAULT '',
helm_name TEXT DEFAULT '',
boat_class TEXT DEFAULT 'Оптимист',
battery INTEGER DEFAULT 100,
last_seen REAL DEFAULT 0,
track_uploaded INTEGER DEFAULT 0,
auto_ocs_flag TEXT DEFAULT '',
boundary_violation INTEGER DEFAULT 0,
active_penalty_turns INTEGER DEFAULT 0,
telemetry_json TEXT DEFAULT '{}'
)
""")
# 11. Голосовые / текстовые заметки финишного судьи и чек-листы обмера
c.execute("""
CREATE TABLE IF NOT EXISTS judge_logs (
id INTEGER PRIMARY KEY AUTOINCREMENT,
created_at REAL NOT NULL,
role TEXT NOT NULL,
race_number INTEGER DEFAULT 1,
sail_number TEXT DEFAULT '',
payload_json TEXT NOT NULL
)
""")
for cname, spec in DEFAULT_BOAT_CLASSES.items():
c.execute(
"INSERT OR IGNORE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)",
(cname, json.dumps(spec, ensure_ascii=False)),
)
default_marks = json.dumps({
"rc_boat": {"lat": 56.0885, "lon": 60.7320, "name": "Судно ГК", "round": "STBD"},
"start_pin": {"lat": 56.0885, "lon": 60.7285, "name": "Старт (Красный)", "round": "PORT"},
"mark_1": {"lat": 56.0955, "lon": 60.7302, "name": "Знак 1", "round": "PORT"},
"mark_2": {"lat": 56.0875, "lon": 60.7302, "name": "Знак 2", "round": "PORT"},
"finish_pin": {"lat": 56.0885, "lon": 60.7275, "name": "Финиш (Синий)", "round": "PORT"},
}, ensure_ascii=False)
default_pins = json.dumps(_generate_unique_pins(), ensure_ascii=False)
c.execute(
"INSERT OR IGNORE INTO regatta_state (id, pins_json, marks_json, routes_json) VALUES (1, ?, ?, ?)",
(default_pins, default_marks, json.dumps({"ALL": ["mark_1", "mark_2", "finish"]})),
)
row_reg = c.execute("SELECT id FROM regattas LIMIT 1").fetchone()
if not row_reg:
now = time.time()
c.execute(
"""INSERT INTO regattas (id, name, place, dates, regatta_type, chief_judge_name, chief_secretary_name, created_at)
VALUES (1, ?, ?, ?, 'SPORT', ?, ?, ?)""",
(
"Открытая регата «Кубок оз. Синара»",
"оз. Синара, г. Снежинск",
datetime.now().strftime("%d.%m.%Y"),
"Председатель ГК",
"Главный секретарь",
now,
),
)
c.execute(
"""INSERT INTO regatta_classes (id, regatta_id, name, short_codes, boat_spec_key, scoring_system, sub_1, sub_2)
VALUES (1, 1, 'Оптимист', 'ОПТ;OPT;О', 'Оптимист', 'LINEAR', 'Девушки', 'Младшие')"""
)
c.execute(
"""INSERT INTO races (id, regatta_id, name, race_order, included, start_date)
VALUES (1, 1, 'Гонка 1', 1, 1, ?)""",
(datetime.now().strftime("%d-%m-%Y"),),
)
conn.commit()
conn.close()
create_emergency_backup()
def get_boat_classes() -> Dict[str, Dict[str, Any]]:
conn = get_db()
rows = conn.execute("SELECT name, spec_json FROM boat_classes_catalog ORDER BY name ASC").fetchall()
conn.close()
res = {}
for r in rows:
try:
res[r["name"]] = json.loads(r["spec_json"])
except Exception:
pass
return res
def upsert_boat_class(name: str, spec: Dict[str, Any]) -> None:
conn = get_db()
conn.execute(
"INSERT OR REPLACE INTO boat_classes_catalog (name, spec_json) VALUES (?, ?)",
(name.strip(), json.dumps(spec, ensure_ascii=False)),
)
conn.commit()
conn.close()
create_emergency_backup()
