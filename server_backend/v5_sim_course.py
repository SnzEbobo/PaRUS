import os, sqlite3

DB_PATH = os.path.join(os.path.dirname(__file__), 'parus_regatta.db')

DEFAULT_SINARA_MARKS = (
    dict(id='START_RC', name='ГСС (Старт)', lat=56.0885, lon=60.7380, mtype='start_rc'),
    dict(id='START_PIN', name='Пин (Старт)', lat=56.0885, lon=60.7415, mtype='start_pin'),
    dict(id='MARK_1', name='Знак 1 (Наветренный)', lat=56.0955, lon=60.7400, mtype='windward'),
    dict(id='MARK_2', name='Знак 2 (Оттяжной)', lat=56.0948, lon=60.7455, mtype='offset'),
    dict(id='MARK_3', name='Знак 3 (Подветренный)', lat=56.0892, lon=60.7430, mtype='leeward'),
    dict(id='FINISH_PIN', name='Финиш буй', lat=56.0880, lon=60.7425, mtype='finish')
)

def load_live_course_marks(race_id=None):
    if not os.path.exists(DB_PATH):
        return list(DEFAULT_SINARA_MARKS)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    tbls = set(r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall())
    target_tbl = 'marks' if 'marks' in tbls else ('course_marks' if 'course_marks' in tbls else '')
    if not target_tbl:
        conn.close()
        return list(DEFAULT_SINARA_MARKS)
    cols = list(c[1] for c in cur.execute('PRAGMA table_info(' + target_tbl + ')').fetchall())
    rows = cur.execute('SELECT * FROM ' + target_tbl).fetchall()
    conn.close()
    res = list()
    for idx, r in enumerate(rows):
        row_d = dict(zip(cols, r))
        lat = row_d.get('lat') or row_d.get('latitude')
        lon = row_d.get('lon') or row_d.get('lng') or row_d.get('longitude')
        if lat is None or lon is None:
            continue
        mname = str(row_d.get('name') or row_d.get('mark_name') or ('Mark_' + str(idx + 1)))
        mtype = str(row_d.get('mark_type') or row_d.get('type') or 'rounding')
        res.append(dict(id=str(row_d.get('id', idx + 1)), name=mname, lat=float(lat), lon=float(lon), mtype=mtype))
    return res if len(res) >= 2 else list(DEFAULT_SINARA_MARKS)

def get_waypoints_tuples(race_id=None):
    marks = load_live_course_marks(race_id)
    return list((m.get('lat'), m.get('lon'), m.get('name')) for m in marks)
