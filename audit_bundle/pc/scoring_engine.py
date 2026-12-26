from v5_compliance import evaluate_series_validity
import io, csv, math, html
from database import get_db
PENALTY_CODES_INFO = {"OCS": "Фальстарт Пр. 30.1 (N+1)", "ZFP": "Штраф 20% Пр. 30.2", "UFD": "Дискв. Пр. 30.3 (N+1)", "BFD": "Чёрный флаг Пр. 30.4 (N+1)", "SCP": "Штраф 20% Пр. 44.3", "NSC": "Правило верёвочки Пр. 28 (N+1)", "TLE": "Контрольное время Пр. 35", "DNF": "Не финишировала (N+1)", "DNS": "Не стартовала (N+1)", "DNC": "Не прибыла (N+1)", "RET": "Вышла из гонки (N+1)", "DSQ": "Дисквалификация (N+1)", "DNE": "Неисключаемая дискв. (N+1)", "RDG": "Исправленный результат Пр. 62", "DPI": "Наказание ПК"}
BONUS_TABLE = [0.0, 3.0, 5.7, 8.0, 10.0, 11.7, 13.0]
def round_half_up_tenth(val: float) -> float: return math.floor(val * 10.0 + 0.5) / 10.0
def _place_pts(pos: int, system: str) -> float:
    if (system or "").upper() == "BONUS":
        return BONUS_TABLE[pos - 1] if 1 <= pos <= len(BONUS_TABLE) else float(pos + 6)
    return float(pos)
def check_string_rule(track_points: list, marks: dict, sequence: list) -> dict:
    if not track_points or len(track_points) < 2: return {"valid": False, "code": "DNS", "reason": "Нет трека"}
    rc, sp = marks.get("rc_boat"), marks.get("start_pin")
    frc, fpin = marks.get("finish_rc") or rc, marks.get("finish_pin") or sp
    if not rc or not sp: return {"valid": True, "code": "", "reason": "Линия не задана"}
    side = lambda lat, lon, a_lat, a_lon, b_lat, b_lon: (b_lon - a_lon) * (lat - a_lat) - (b_lat - a_lat) * (lon - a_lon)
    cseq = [m for m in sequence if m != "finish"]
    started, finished, sidx, m1 = False, False, 0, marks.get("mark_1")
    csign = side(m1["lat"], m1["lon"], sp["lat"], sp["lon"], rc["lat"], rc["lon"]) if m1 else 1.0
    sweep, pbrg = 0.0, None
    for i in range(1, len(track_points)):
        p0, p1 = track_points[i - 1], track_points[i]
        la0, lo0, la1, lo1 = float(p0["lat"]), float(p0["lon"]), float(p1["lat"]), float(p1["lon"])
        if not started:
            if (side(la0, lo0, sp["lat"], sp["lon"], rc["lat"], rc["lon"]) * csign) <= 0 and (side(la1, lo1, sp["lat"], sp["lon"], rc["lat"], rc["lon"]) * csign) > 0: started = True
            continue
        if sidx < len(cseq) and marks.get(cseq[sidx]):
            mk = marks[cseq[sidx]]
            dx, dy = (lo1 - mk["lon"]) * 111320.0 * math.cos(math.radians(mk["lat"])), (la1 - mk["lat"]) * 111132.0
            if math.hypot(dx, dy) <= 45.0:
                cb = math.atan2(dy, dx)
                if pbrg is not None: sweep += (cb - pbrg + math.pi) % (2.0 * math.pi) - math.pi
                pbrg = cb
                if (sweep >= 1.8) if (mk.get("round") or "PORT").upper() == "PORT" else (sweep <= -1.8): sidx += 1; sweep, pbrg = 0.0, None
            else: sweep, pbrg = 0.0, None
        if started and sidx >= len(cseq) and frc and fpin:
            if (side(la0, lo0, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"]) * side(la1, lo1, fpin["lat"], fpin["lon"], frc["lat"], frc["lon"])) <= 0: finished = True; break
    if not started: return {"valid": False, "code": "OCS", "reason": "Нет старта"}
    if sidx < len(cseq): return {"valid": False, "code": "NSC", "reason": f"Пройдено {sidx}/{len(cseq)} знаков"}
    if not finished: return {"valid": False, "code": "DNF", "reason": "Нет финиша"}
    return {"valid": True, "code": "", "reason": "Чисто"}
def validate_race_protocols(race_id: int) -> dict:
    conn = get_db()
    rc = conn.execute("SELECT regatta_id FROM races WHERE id = ?", (race_id,)).fetchone()
    if not rc: conn.close(); return {"valid": True, "errors": []}
    reg_id = rc["regatta_id"]
    appr = {(r["sail_number"] or "").strip().upper() for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'APPROVED'", (reg_id,)).fetchall()}
    pend = {(r["sail_number"] or "").strip().upper() for r in conn.execute("SELECT sail_number FROM entries WHERE regatta_id = ? AND status = 'PENDING'", (reg_id,)).fetchall()}
    rows = [dict(r) for r in conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (race_id,)).fetchall()]
    conn.close()
    errors, seen, by_t = [], set(), {"ZONE": set(), "START": set(), "FINISH": set(), "PROTEST": set()}
    for r in rows:
        pt, sail = (r["protocol_type"] or "").upper(), (r["sail_number"] or "").strip().upper()
        if not sail: continue
        if (pt, sail) in seen: errors.append(f"Дубль паруса {sail} в протоколе {pt}")
        seen.add((pt, sail)); by_t.setdefault(pt, set()).add(sail)
        if sail in pend: errors.append(f"Парус {sail} не подтверждён секретарём")
        elif appr and sail not in appr: errors.append(f"Парус {sail} отсутствует в заявках")
    if by_t["START"]:
        for s in sorted(by_t["FINISH"] - by_t["START"]): errors.append(f"Парус {s} есть на Финише, но нет на Старте")
    return {"valid": len(errors) == 0, "errors": errors}
def calculate_class_standings(regatta_id: int, class_id: int, division: str = "") -> dict:
    conn = get_db()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
    cls = conn.execute("SELECT * FROM regatta_classes WHERE id = ?", (class_id,)).fetchone()
    entries = conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC", (regatta_id, class_id)).fetchall()
    races = conn.execute("SELECT r.* FROM races r WHERE r.regatta_id = ? AND r.included = 1 AND EXISTS (SELECT 1 FROM race_protocols rp WHERE rp.race_id = r.id AND rp.protocol_type = 'FINISH') ORDER BY r.race_order ASC", (regatta_id,)).fetchall()
    csails = {(e["sail_number"] or "").strip().upper() for e in entries}
    sys_name = (dict(cls).get("scoring_system") or "LINEAR") if cls else "LINEAR"
    dnf_pts = float(len(entries) + 1) if sys_name != "BONUS" else float(len(entries) + 7)
    d1 = int(dict(reg).get("discard_after_1") or 4) if reg else 4
    d2 = int(dict(reg).get("discard_after_2") or 8) if reg else 8
    reg_races = [r for r in races if not dict(r).get("is_medal_race")]
    num_disc = 2 if len(reg_races) >= d2 else (1 if len(reg_races) >= d1 else 0)
    rprotos = {}
    for rc in races:
        rows = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC", (rc["id"],)).fetchall()
        bt = {"FINISH": [], "START": [], "ZONE": [], "PROTEST": []}
        for r in rows: bt.setdefault(r["protocol_type"], []).append(dict(r))
        rprotos[rc["id"]] = bt
    conn.close()
    standings = []
    for ent in entries:
        ed = dict(ent)
        sail = (ed["sail_number"] or "").strip().upper()
        scores, cells = [], []
        for r_idx, rc in enumerate(races):
            rc_d = dict(rc)
            is_medal = bool(rc_d.get("is_medal_race"))
            mult = 2.0 if is_medal else 1.0
            protos = rprotos[rc_d["id"]]
            pcode, ndisc, rdg_note = "", is_medal or bool(rc_d.get("non_discardable")), ""
            for pt in ("PROTEST", "START", "ZONE"):
                for pr in protos.get(pt, []):
                    if (pr["sail_number"] or "").strip().upper() == sail and pr.get("penalty_code"):
                        pcode = pr["penalty_code"].strip().upper(); rdg_note = pr.get("note") or ""
                        if pcode in ("DNE", "DGM"): ndisc = True
            cfin = [fr for fr in protos.get("FINISH", []) if (fr["sail_number"] or "").strip().upper() in csails]
            fpos = None
            for idx, fr in enumerate(cfin, start=1):
                if (fr["sail_number"] or "").strip().upper() == sail:
                    fpos = idx
                    if fr.get("penalty_code") and not pcode: pcode = fr["penalty_code"].strip().upper()
                    break
            if pcode in ("OCS", "UFD", "BFD", "NSC", "DNF", "DNS", "DNC", "RET", "DSQ", "DNE"): pts = dnf_pts * mult
            elif pcode == "TLE": pts = min(dnf_pts, float(len(cfin) + 2)) * mult
            elif pcode in ("ZFP", "SCP"): pts = min(dnf_pts, (_place_pts(fpos, sys_name) if fpos else dnf_pts) + round_half_up_tenth(0.2 * max(len(cfin), 1))) * mult
            elif pcode.startswith("RDG"):
                prev_clean = [s["pts"] for s in scores if s["clean"]]
                pts = round_half_up_tenth(sum(prev_clean) / len(prev_clean)) if prev_clean else (float(fpos) if fpos else dnf_pts)
            elif fpos is not None: pts = _place_pts(fpos, sys_name) * mult
            else: pts, pcode = dnf_pts * mult, "DNC"
            scores.append({"pts": pts, "ndisc": ndisc, "clean": (pcode == "" and fpos is not None), "is_medal": is_medal, "code": pcode, "fpos": fpos})
        for i, sc in enumerate(scores):
            if sc["code"] == "RDG(A)":
                all_c = [x["pts"] for j, x in enumerate(scores) if j != i and x["clean"]]
                if all_c: sc["pts"] = round_half_up_tenth(sum(all_c) / len(all_c))
            top_lbl = sc["code"].lower() if sc["code"] else (str(sc["fpos"]) if sc["fpos"] else "dnc")
            cells.append({"top": top_lbl, "pts": sc["pts"], "disc": False})
        dset = set()
        if num_disc > 0 and scores:
            elig = sorted([(i, sc["pts"]) for i, sc in enumerate(scores) if not sc["ndisc"]], key=lambda x: (-x[1], x[0]))
            for i, _ in elig[:num_disc]: dset.add(i); cells[i]["disc"] = True
        tot = sum(sc["pts"] for sc in scores)
        net = sum(sc["pts"] for i, sc in enumerate(scores) if i not in dset)
        kept = sorted(sc["pts"] for i, sc in enumerate(scores) if i not in dset)
        medal_pts = scores[-1]["pts"] if (scores and scores[-1]["is_medal"]) else 9999.0
        rev = [sc["pts"] for sc in reversed(scores)]
        standings.append({"entry_id": ed["id"], "sail_number": sail, "helm_name": ed["helm_name"], "birth_date": ed.get("birth_date") or ed.get("birth_year") or "", "rank_title": ed.get("rank_title") or "б/р", "coach_name": ed.get("coach_name") or "", "club_name": ed.get("club_name") or "", "region_rf": ed.get("region_rf") or ed.get("city") or "", "city": ed.get("city") or "", "division": ed.get("division") or "", "cells_2row": cells, "race_cells": [f"({c['top']} {c['pts']:.1f})" if c["disc"] else f"{c['top']} / {c['pts']:.1f}" for c in cells], "total_points": round(tot, 2), "net_points": round(net, 2), "tie_key": (round(net, 2), round(medal_pts, 2), kept, rev)})
    standings.sort(key=lambda x: x["tie_key"])
    if division and division != "ALL":
        standings = [r for r in standings if r.get("division") == division]
    for idx, row in enumerate(standings, start=1): row["place"] = idx; row.pop("tie_key", None)
    ser = evaluate_series_validity(len(races))
    return {"regatta": dict(reg) if reg else {}, "class_info": dict(cls) if cls else {}, "races": [dict(r) for r in races], "series_status": ser, "standings": standings}
def _fmt_pt(val: float) -> str:
    return f"{val:.1f}".replace(".", ",")
def export_standings_csv(data: dict, encoding: str = "utf-8-sig") -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    races = data.get("races") or []
    w.writerow(["№", "Парус №", "Участник (ФИО)", "ДатаР", "Рзр"] + [f"Гн{i+1} ({r['name']})" for i, r in enumerate(races)] + ["Очки", "Место", "Тренер/Команда", "Субъект РФ"])
    for idx, r in enumerate(data.get("standings") or [], start=1):
        tc = f"{r.get('coach_name','')} / {r.get('club_name','')}".strip(" /")
        w.writerow([idx, r["sail_number"], r["helm_name"], r.get("birth_date",""), r.get("rank_title","б/р")] + r["race_cells"] + [_fmt_pt(r["net_points"]), r["place"], tc, r.get("region_rf","")])
    return buf.getvalue().encode(encoding, errors="replace")
def export_standings_html(data: dict) -> str:
    _b = (data.get('series_status') or {}).get('banner') or ''
    _b_html = f"<div style='background:#fef3c7;color:#92400e;border:1px solid #f59e0b;padding:6px 10px;margin:6px 0;font-weight:bold;'>{_b}</div>" if _b else ''
    reg = data.get("regatta") or {}
    cls = data.get("class_info") or {}
    races = data.get("races") or []
    ekp = f"№ в ЕКП {html.escape(str(reg.get('ekp_number')))}" if reg.get("ekp_number") else ""
    ths = "".join(f"<th>Гн{i+1}<br><span style='font-weight:normal;font-size:10px'>Место<br>Очки</span></th>" for i, _ in enumerate(races))
    rows_h = ""
    for idx, r in enumerate(data.get("standings") or [], start=1):
        c2 = r.get("cells_2row") or []
        tds = "".join(f"<td>{html.escape('('+c['top']+')' if c['disc'] else str(c['top']))}<br><b>{html.escape('('+_fmt_pt(c['pts'])+')' if c['disc'] else _fmt_pt(c['pts']))}</b></td>" for c in c2)
        tc = f"<b>{html.escape(r.get('coach_name') or '')}</b><br><span style='font-size:10px'>{html.escape(r.get('club_name') or '')}</span>"
        rows_h += f"<tr><td>{idx}</td><td><b>{html.escape(str(r['sail_number']))}</b></td><td style='text-align:left'><b>{html.escape(str(r['helm_name']))}</b>" + (f"<br><span style='font-size:9px;color:#be185d'>{html.escape(r['division'])}</span>" if r.get('division') else '') + f"</td><td>{html.escape(str(r.get('birth_date') or ''))}</td><td>{html.escape(str(r.get('rank_title') or 'б/р'))}</td>{tds}<td><b>{_fmt_pt(r['net_points'])}</b></td><td><b>{r['place']}</b></td><td style='text-align:left'>{tc}</td><td style='text-align:left'>{html.escape(str(r.get('region_rf') or ''))}</td></tr>"
    cj = html.escape(reg.get("chief_judge_name") or "Главный судья")
    cs = html.escape(reg.get("chief_secretary_name") or "Главный секретарь")
    return ("<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'><title>Официальные результаты ВФПС</title><style>@page{size:landscape;margin:10mm}body{font-family:Arial,sans-serif;font-size:11px;color:#000}.hdr{text-align:center;margin-bottom:8px}.signs{display:flex;justify-content:space-between;margin:8px 0;font-weight:bold}table{border-collapse:collapse;width:100%}th,td{border:1px solid #000;padding:3px 5px;text-align:center;vertical-align:middle}th{background:#f3f4f6}</style></head><body>" + f"<div class='hdr'><b>{html.escape(reg.get('name','Соревнования'))}</b><br>{ekp}<br>{html.escape(reg.get('place',''))} · {html.escape(reg.get('dates',''))}<br><h3>Официальные результаты, класс «{html.escape(cls.get('name',''))}»</h3></div><div class='signs'><span>Главный секретарь ______________ / {cs} /</span><span>Главный судья ______________ / {cj} /</span></div>{_b_html}<table><thead><tr><th>№</th><th>Парус №</th><th>Участник (ФИО)</th><th>ДатаР</th><th>Рзр</th>{ths}<th>Очки</th><th>Место</th><th>Тренер/Команда</th><th>Субъект РФ</th></tr></thead><tbody>{rows_h}</tbody></table><p style='font-size:9px;margin-top:6px'>Для подсчёта результатов использована программа PaRUS v5.0 (стандарт ВФПС / SailingRaces)</p></body></html>")
def export_standings_docx(data: dict) -> bytes:
    _b = (data.get('series_status') or {}).get('banner') or ''
    from docx import Document
    from docx.enum.section import WD_ORIENT
    doc = Document()
    if _b: doc.add_paragraph(_b)
    sec = doc.sections[0]; sec.orientation = WD_ORIENT.LANDSCAPE; sec.page_width, sec.page_height = sec.page_height, sec.page_width
    reg, cls, races = data.get("regatta") or {}, data.get("class_info") or {}, data.get("races") or []
    doc.add_heading(f"{reg.get('name','Регата')} — Официальные результаты ({cls.get('name','')})", level=2)
    doc.add_paragraph(f"№ в ЕКП: {reg.get('ekp_number','')} | {reg.get('place','')} | {reg.get('dates','')}\nГлавный секретарь: {reg.get('chief_secretary_name','')}   |   Главный судья: {reg.get('chief_judge_name','')}")
    hdrs = ["№", "Парус №", "Участник (ФИО)", "ДатаР", "Рзр"] + [f"Гн{i+1}\nМесто/Очки" for i, _ in enumerate(races)] + ["Очки", "Место", "Тренер/Команда", "Субъект РФ"]
    tbl = doc.add_table(rows=1, cols=len(hdrs)); tbl.style = "Table Grid"
    for i, h in enumerate(hdrs): tbl.rows[0].cells[i].text = h
    for idx, r in enumerate(data.get("standings") or [], start=1):
        rc = tbl.add_row().cells
        c2 = [f"({c['top']})\n({_fmt_pt(c['pts'])})" if c["disc"] else f"{c['top']}\n{_fmt_pt(c['pts'])}" for c in (r.get("cells_2row") or [])]
        tc = f"{r.get('coach_name','')}\n{r.get('club_name','')}".strip()
        vals = [str(idx), r["sail_number"], r["helm_name"], r.get("birth_date",""), r.get("rank_title","б/р")] + c2 + [_fmt_pt(r["net_points"]), str(r["place"]), tc, r.get("region_rf","")]
        for i, v in enumerate(vals): rc[i].text = str(v)
    out = io.BytesIO(); doc.save(out); return out.getvalue()
def export_sailingraces_lists(regatta_id: int) -> dict:
    conn = get_db()
    entries = [dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ? ORDER BY id ASC", (regatta_id,)).fetchall()]
    conn.close()
    return {"entries": entries}
def generate_crew_swap_table(num_boats: int, num_races: int) -> list:
    return [] if num_boats <= 0 else [{"race": r + 1, "assignments": [((b + r) % num_boats) + 1 for b in range(num_boats)]} for r in range(num_races)]
def distribute_fleets_snake(entries: list, num_fleets: int = 2) -> list:
    if num_fleets <= 1: return entries
    names, res = ["Жёлтый", "Синий", "Красный", "Зелёный"], []
    for idx, item in enumerate(entries):
        cycle, rem = idx // num_fleets, idx % num_fleets
        f_idx = rem if (cycle % 2 == 0) else (num_fleets - 1 - rem)
        cp = dict(item); cp["fleet"] = names[f_idx] if f_idx < len(names) else f"Флот {f_idx + 1}"; res.append(cp)
    return res
def calc_py_corrected_sec(elapsed_sec: float, py_number: float) -> float:
    return float(elapsed_sec) if (not py_number or py_number <= 0) else round((float(elapsed_sec) * 1000.0) / float(py_number), 2)
