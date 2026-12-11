import json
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
    """
    Проверка Правила верёвочки (ППГ 2025-2028, Определение 'Проходить дистанцию'):
    1. Пересечение стартовой линии со стороны предстарта на сторону дистанции.
    2. Огибание каждого знака из sequence с предписанной стороны (PORT / STBD).
    3. Пересечение финишной линии со стороны дистанции.
    """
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
    passed_marks = list()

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
                        passed_marks.append(mkey)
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
    rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()
    conn.close()
    seen = set()
    dups = list()
    for r in rows:
        key = (r["protocol_type"], r["sail_number"])
        if key in seen:
            dups.append(r["sail_number"])
        seen.add(key)
    return {"valid": len(dups) == 0, "duplicates": dups}

def calculate_class_standings(regatta_id: int, class_id: int) -> dict:
    conn = get_db()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
    cls = conn.execute("SELECT * FROM regatta_classes WHERE id = ?", (class_id,)).fetchone()
    entries = conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? ORDER BY id ASC", (regatta_id, class_id)).fetchall()
    races = conn.execute("SELECT * FROM races WHERE regatta_id = ? AND included = 1 ORDER BY race_order ASC", (regatta_id,)).fetchall()

    n_boats = len(entries)
    dnf_pts = float(n_boats + 1)
    discard_after_1 = int(reg["discard_after_1"] or 4) if reg else 4
    discard_after_2 = int(reg["discard_after_2"] or 8) if reg else 8
    num_races = len(races)
    num_discards = 2 if num_races >= discard_after_2 else (1 if num_races >= discard_after_1 else 0)

    race_protos = dict()
    for rc in races:
        rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (rc["id"],)).fetchall()
        by_type = {"FINISH": list(), "START": list(), "ZONE": list(), "PROTEST": list()}
        for r in rows:
            by_type.setdefault(r["protocol_type"], list()).append(dict(r))
        race_protos[rc["id"]] = by_type
    conn.close()

    standings = list()
    for ent in entries:
        sail = (ent["sail_number"] or "").upper()
        race_scores = list()
        race_cells = list()

        for rc in races:
            protos = race_protos[rc["id"]]
            pen_code = ""
            non_discardable = False

            for ptype in ("PROTEST", "START", "ZONE"):
                for pr in protos.get(ptype, list()):
                    if (pr["sail_number"] or "").upper() == sail and pr.get("penalty_code"):
                        pen_code = pr["penalty_code"].upper()
                        if pen_code == "DNE":
                            non_discardable = True

            fin_pos = None
            for idx, fr in enumerate(protos.get("FINISH", list()), start=1):
                if (fr["sail_number"] or "").upper() == sail:
                    fin_pos = idx
                    if fr.get("penalty_code") and not pen_code:
                        pen_code = fr["penalty_code"].upper()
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

        # Выбросы по ППГ А2.1 и Пр. 90.3(b) (DNE не выбрасывается)
        discard_indices = set()
        if num_discards > 0 and race_scores:
            eligible = [(i, sc["pts"]) for i, sc in enumerate(race_scores) if not sc["non_discardable"]]
            eligible.sort(key=lambda x: (-x[1], x[0]))
            for i, _ in eligible[:num_discards]:
                discard_indices.add(i)
                race_cells[i]["discarded"] = True

        total_pts = sum(sc["pts"] for sc in race_scores)
        net_pts = sum(sc["pts"] for i, sc in enumerate(race_scores) if i not in discard_indices)

        # Ключ тай-брейка по ППГ А8.1 и А8.2
        kept_sorted = sorted(sc["pts"] for i, sc in enumerate(race_scores) if i not in discard_indices)
        reverse_all = [sc["pts"] for sc in reversed(race_scores)]

        standings.append({
            "entry_id": ent["id"],
            "sail_number": sail,
            "helm_name": ent["helm_name"],
            "city": ent["city"],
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
        "regatta": dict(reg) if reg else dict(),
        "class_info": dict(cls) if cls else dict(),
        "races": [dict(r) for r in races],
        "standings": standings,
    }

def export_standings_csv(data: dict, encoding: str = "utf-8-sig") -> bytes:
    import io, csv
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    races = data.get("races") or list()
    w.writerow(["Место", "Парус", "Рулевой", "Город"] + [r["name"] for r in races] + ["Всего", "Чистые"])
    for r in data.get("standings") or list():
        w.writerow([r["place"], r["sail_number"], r["helm_name"], r["city"]] + r["race_cells"] + [r["total_points"], r["net_points"]])
    return buf.getvalue().encode(encoding, errors="replace")

def export_standings_html(data: dict) -> str:
    races = data.get("races") or list()
    rows_html = ""
    for r in data.get("standings") or list():
        cells = "".join(f"<td>{c}</td>" for c in r["race_cells"])
        rows_html += f"<tr><td>{r['place']}</td><td><b>{r['sail_number']}</b></td><td>{r['helm_name']}</td><td>{r['city'] or ''}</td>{cells}<td>{r['total_points']}</td><td><b>{r['net_points']}</b></td></tr>"
    ths = "".join(f"<th>{r['name']}</th>" for r in races)
    return f"<!doctype html><html><head><meta charset='utf-8'><title>Протокол ППГ-25</title><style>body{{font-family:Arial;padding:20px}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #333;padding:6px;text-align:center}}</style></head><body><h2>Официальные результаты (ППГ 2025-2028)</h2><table><thead><tr><th>Место</th><th>Парус</th><th>Рулевой</th><th>Город</th>{ths}<th>Всего</th><th>Чистые</th></tr></thead><tbody>{rows_html}</tbody></table></body></html>"

def export_standings_docx(data: dict) -> bytes:
    import io
    from docx import Document
    doc = Document()
    doc.add_heading("Официальный протокол соревнований (ППГ 2025–2028)", level=1)
    races = data.get("races") or list()
    headers = ["Место", "Парус", "Рулевой", "Город"] + [r["name"] for r in races] + ["Всего", "Чистые"]
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = "Table Grid"
    for i, h in enumerate(headers):
        tbl.rows[0].cells[i].text = h
    for r in data.get("standings") or list():
        row_cells = tbl.add_row().cells
        vals = [str(r["place"]), r["sail_number"], r["helm_name"], r["city"] or ""] + r["race_cells"] + [str(r["total_points"]), str(r["net_points"])]
        for i, v in enumerate(vals):
            row_cells[i].text = v
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()

def export_sailingraces_lists(regatta_id: int) -> dict:
    conn = get_db()
    entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"entries": entries, "count": len(entries)}

def generate_crew_swap_table(num_boats: int, num_races: int) -> list:
    if num_boats <= 0:
        return list()
    table = list()
    for r in range(num_races):
        row = [((b + r) % num_boats) + 1 for b in range(num_boats)]
        table.append({"race": r + 1, "assignments": row})
    return table

def distribute_fleets_snake(entries: list, num_fleets: int = 2) -> list:
    if num_fleets <= 1:
        return entries
    names = ["Жёлтый", "Синий", "Красный", "Зелёный"]
    res = list()
    for idx, item in enumerate(entries):
        cycle = idx // num_fleets
        rem = idx % num_fleets
        f_idx = rem if (cycle % 2 == 0) else (num_fleets - 1 - rem)
        copy_item = dict(item)
        copy_item["fleet"] = names[f_idx] if f_idx < len(names) else f"Флот {f_idx + 1}"
        res.append(copy_item)
    return res
