import json
import time
from datetime import datetime
from pathlib import Path
import database

GEO_MAP = {
    'RC': 'rc_boat',
    'SP': 'start_pin',
    'M1': 'mark_1',
    'M2': 'mark_2',
    'FRC': 'finish_rc',
    'FPIN': 'finish_pin',
}

def replace_course_mark(payload):
    code = str(payload.get('mark_code') or 'M2').strip().upper()
    color = str(payload.get('mark_color') or 'Зелёный').strip()
    shape = str(payload.get('mark_shape') or 'Конус').strip()
    size = str(payload.get('mark_size') or 'Средний 1.2м').strip()
    rounding = str(payload.get('rounding_side') or 'STARBOARD').strip().upper()
    note = str(payload.get('notes') or 'Замена знака на воде').strip()
    lat = float(payload.get('lat') or 0.0)
    lon = float(payload.get('lon') or 0.0)
    geo_key = GEO_MAP.get(code, code.lower())
    ts = int(time.time())
    iso = datetime.now().isoformat(timespec='seconds')

    conn = database.get_db()
    reg = conn.execute('SELECT id FROM regattas ORDER BY id DESC LIMIT 1').fetchone()
    rid = int(reg[0]) if reg else 1
    old_row = conn.execute(
        'SELECT mark_color, mark_shape, mark_size, rounding_side FROM regatta_course_marks WHERE regatta_id=? AND mark_code=?',
        (rid, code),
    ).fetchone()
    old_c, old_sh, old_sz, old_rd = old_row if old_row else ('', '', '', '')
    st_row = conn.execute('SELECT marks_json FROM regatta_state WHERE id = 1').fetchone()
    marks = json.loads(st_row[0]) if (st_row and st_row[0]) else {}
    old_geo = marks.get(geo_key) or {}

    conn.execute(
        'INSERT INTO mark_replace_history '
        '(regatta_id, mark_code, replaced_at, replaced_iso, old_color, old_shape, old_size, old_rounding, '
        'old_lat, old_lon, new_color, new_shape, new_size, new_rounding, new_lat, new_lon, notes) '
        'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
        (rid, code, ts, iso, old_c, old_sh, old_sz, old_rd, old_geo.get('lat'), old_geo.get('lon'),
         color, shape, size, rounding, lat, lon, note),
    )
    cur = conn.execute(
        'UPDATE regatta_course_marks SET mark_color=?, mark_size=?, mark_shape=?, rounding_side=?, notes=? '
        'WHERE regatta_id=? AND mark_code=?',
        (color, size, shape, rounding, note, rid, code),
    )
    if cur.rowcount == 0:
        conn.execute(
            'INSERT INTO regatta_course_marks '
            '(regatta_id, mark_code, mark_color, mark_size, mark_shape, rounding_side, notes) '
            'VALUES (?, ?, ?, ?, ?, ?, ?)',
            (rid, code, color, size, shape, rounding, note),
        )
    marks[geo_key] = {'lat': lat, 'lon': lon, 'label': f'{code} ({color}, {shape})', 'rounding_side': rounding}
    conn.execute('UPDATE regatta_state SET marks_json = ? WHERE id = 1', (json.dumps(marks, ensure_ascii=False),))
    conn.commit()
    conn.close()
    side_ru = 'правым бортом' if rounding == 'STARBOARD' else 'левым бортом'
    msg = f'[{iso}] RRS 34 | Знак {code}: {color}, {shape} ({size}), огибание {side_ru}. GPS: {lat:.6f}, {lon:.6f}. {note}'
    tg_dir = Path.home() / 'parus_docs_vault' / '06_telegram_pack'
    if tg_dir.is_dir():
        packs = sorted(tg_dir.glob('regatta_*_telegram.txt'))
        if packs:
            with open(packs[-1], 'a', encoding='utf-8') as fh:
                fh.write('\n' + msg + '\n')
    return {'ok': True, 'replaced_iso': iso, 'message': msg}
