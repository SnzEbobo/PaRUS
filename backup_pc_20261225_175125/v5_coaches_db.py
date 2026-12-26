import json, sqlite3
from database import get_db

COACHES_ROSTER = {
    "coach_1": {
        "id": "coach_1",
        "name": "Соколов Алексей Викторович",
        "club": "СК «Вишневый берег» (Вишневогорск)",
        "boats": ["RUS 301","RUS 303","RUS 305","RUS 307","RUS 309","RUS 201","RUS 203","RUS 205","RUS 207","RUS 209","RUS 101","RUS 102","RUS 103","RUS 104","RUS 105"],
        "pro_optis": ["RUS 101", "RUS 102", "RUS 103"]
    },
    "coach_2": {
        "id": "coach_2",
        "name": "Морозова Елена Сергеевна",
        "club": "СК «Вишневый берег» (Вишневогорск)",
        "boats": ["RUS 302","RUS 304","RUS 306","RUS 308","RUS 310","RUS 202","RUS 204","RUS 206","RUS 208","RUS 210","RUS 106","RUS 107","RUS 108","RUS 109","RUS 110"],
        "pro_optis": ["RUS 106", "RUS 107", "RUS 108"]
    }
}

ATHLETE_NAMES = {
    "RUS 101": "Соколов Егор", "RUS 102": "Иванов Иван", "RUS 103": "Смирнова Анна",
    "RUS 104": "Орлов Лев", "RUS 105": "Волкова Дарья", "RUS 106": "Белов Артём",
    "RUS 107": "Козлова Мария", "RUS 108": "Новиков Марк", "RUS 109": "Зайцев Глеб", "RUS 110": "Попова Алиса"
}

def init_coaches_tables():
    conn = get_db()
    
    conn.execute("""CREATE TABLE IF NOT EXISTS coach_telemetry_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        race_num INTEGER,
        sail_number TEXT,
        coach_id TEXT,
        athlete_name TEXT,
        avg_sog REAL, max_sog REAL, avg_vmg REAL,
        avg_heel REAL, heel_std REAL, avg_rudder REAL,
        tacks_count INTEGER, avg_tack_loss_m REAL,
        avg_hr INTEGER, max_hr INTEGER, avg_power_w INTEGER, stamina_end_pct REAL,
        pumping_count INTEGER, sail_camber_pct REAL, sail_twist_deg REAL,
        compact_track_json TEXT,
        ts DATETIME DEFAULT CURRENT_TIMESTAMP
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS coach_race_docs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        regatta_id INTEGER,
        race_num INTEGER,
        coach_id TEXT,
        doc_title TEXT,
        standings_json TEXT,
        created_at REAL
    )""")
    conn.commit()
    conn.close()
