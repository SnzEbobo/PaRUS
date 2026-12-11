import io
import csv
from typing import Any, Dict, List, Optional, Tuple
from database import get_db, get_boat_classes

PENALTY_CODES_INFO = {
    'DNC': 'Не прибыл в район старта',
    'DNS': 'Не стартовал',
    'OCS': 'Фальстарт',
    'ZFP': 'Штраф 20% по правилу 30.2',
    'UFD': 'Дисквалификация по правилу 30.3',
    'BFD': 'Дисквалификация под черным флагом',
    'SCP': 'Штраф за нарушение правил',
    'DNF': 'Не финишировал',
    'RET': 'Вышел из гонки',
    'DSQ': 'Дисквалификация',
    'DNE': 'Неисключаемая дисквалификация',
    'RDG': 'Исправление результата',
    'DPI': 'Штраф по усмотрению протестового комитета'
}

NON_FINISHING_CODES = {'DNC', 'DNS', 'OCS', 'UFD', 'BFD', 'DNF', 'RET', 'DSQ', 'DNE'}

def validate_race_protocols(regatta_id: int, race_id: int) -> List[str]:
    return list()

def calculate_class_standings(regatta_id: int, class_id: int, sub_filter: Optional[str] = None) -> Dict[str, Any]:
    conn = get_db()
    reg = conn.execute('SELECT * FROM regattas WHERE id = ?', (regatta_id,)).fetchone()
    cls = conn.execute('SELECT * FROM regatta_classes WHERE id = ?', (class_id,)).fetchone()
    entries = [dict(r) for r in conn.execute('SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = "APPROVED" ORDER BY id ASC', (regatta_id, class_id)).fetchall()]
    races = [dict(r) for r in conn.execute('SELECT * FROM races WHERE regatta_id = ? AND included = 1 ORDER BY race_order ASC, id ASC', (regatta_id,)).fetchall()]
    n_entries = len(entries)
    dnf_pts = float(n_entries + 1)
    race_results: Dict[int, Dict[str, Tuple[float, str]]] = dict()
    for rc in races:
        rid = rc['id']
        protos = [dict(r) for r in conn.execute('SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC, id ASC', (rid,)).fetchall()]
        fin_order = [p for p in protos if p['protocol_type'] == 'FINISH' and not p['penalty_code']]
        pen_map = {p['sail_number']: p['penalty_code'] for p in protos if p['penalty_code']}
        rmap: Dict[str, Tuple[float, str]] = dict()
        place = 1
        for p in fin_order:
            sn = p['sail_number']
            if sn not in pen_map:
                rmap[sn] = (float(place), str(place))
                place += 1
        for e in entries:
            sn = e['sail_number']
            if sn in pen_map:
                code = pen_map[sn]
                rmap[sn] = (dnf_pts, code)
            elif sn not in rmap:
                rmap[sn] = (dnf_pts, 'DNC')
        race_results[rid] = rmap
    conn.close()
    standings = list()
    for e in entries:
        sn = e['sail_number']
        pts_list = list()
        cells = list()
        for rc in races:
            pt, lbl = race_results.get(rc['id'], dict()).get(sn, (dnf_pts, 'DNC'))
            pts_list.append(pt)
            cells.append(lbl)
        total = sum(pts_list)
        drop = max(pts_list) if len(pts_list) >= 4 else 0.0
        net = total - drop
        standings.append({
            'entry_id': e['id'],
            'sail_number': sn,
            'helm_name': e['helm_name'],
            'city': e.get('city') or '',
            'team': e.get('team') or '',
            'race_cells': cells,
            'total_points': round(total, 2),
            'net_points': round(net, 2)
        })
    standings.sort(key=lambda x: x['net_points'])
    for idx, row in enumerate(standings, start=1):
        row['place'] = idx
    return {
        'regatta': dict(reg) if reg else dict(),
        'boat_class': dict(cls) if cls else dict(),
        'races': races,
        'standings': standings
    }

def export_standings_csv(data: Dict[str, Any], encoding: str = 'utf-8-sig') -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=';')
    races = data.get('races') or list()
    header = ['Место', 'Парус', 'Рулевой', 'Город'] + [r['name'] for r in races] + ['Всего', 'Чистые']
    w.writerow(header)
    for row in data.get('standings') or list():
        w.writerow([row['place'], row['sail_number'], row['helm_name'], row['city']] + row['race_cells'] + [row['total_points'], row['net_points']])
    return buf.getvalue().encode(encoding, errors='replace')

def export_standings_html(data: Dict[str, Any]) -> str:
    reg = data.get('regatta') or dict()
    cls = data.get('boat_class') or dict()
    rows = ''.join([f"<tr><td>{r['place']}</td><td>{r['sail_number']}</td><td>{r['helm_name']}</td><td>{r['net_points']}</td></tr>" for r in data.get('standings') or list()])
    return f"<html><head><meta charset='utf-8'></head><body><h2>{reg.get('name', 'Регата')} — {cls.get('name', '')}</h2><table border='1' cellpadding='6'><tr><th>Место</th><th>Парус</th><th>Рулевой</th><th>Очки</th></tr>{rows}</table></body></html>"

def export_standings_docx(data: Dict[str, Any]) -> bytes:
    return export_standings_html(data).encode('utf-8')

def export_sailingraces_lists() -> Tuple[bytes, bytes]:
    return b'', b''

def generate_crew_swap_table(entries: List[Dict[str, Any]], num_races: int = 6) -> List[Dict[str, Any]]:
    return list()

def distribute_fleets_snake(entries: List[Dict[str, Any]], num_fleets: int = 2) -> Dict[int, str]:
    colors = ['YELLOW', 'BLUE', 'RED', 'GREEN']
    res = dict()
    for i, e in enumerate(entries):
        res[e['id']] = colors[i % max(1, num_fleets)]
    return res
