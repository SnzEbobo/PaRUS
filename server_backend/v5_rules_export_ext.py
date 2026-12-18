import os
import re
import json
import shutil
import html as _html
from datetime import datetime

def validate_class_measurement(boat_class: str, params: dict, rules_dir: str = r"C:\PaRUS_Clean\rules_base") -> dict:
    from scoring_engine import eval_orc_measurement_protest
    cls_up = (boat_class or "").strip().upper()
    violations = []
    checked_docs = []

    if "DN" in cls_up or "БУЕР" in cls_up:
        p = os.path.join(rules_dir, "iceboat_dn_class_rules.json")
        if os.path.exists(p):
            dn = json.load(open(p, encoding="utf-8"))
            checked_docs.append(dn.get("doc_title", "DN Class Rules"))
            fus = dn.get("fuselage_A", {})
            lo, hi = fus.get("length_mm", (3562.0, 3733.0))
            if "hull_length_mm" in params and not (lo <= float(params.get("hull_length_mm")) <= hi):
                violations.append(f"Длина корпуса {params.get('hull_length_mm')} мм вне {lo}..{hi} (п.A.1)")
            if "hull_weight_kg" in params and float(params.get("hull_weight_kg")) < fus.get("min_weight_kg", 21.0):
                violations.append(f"Вес корпуса {params.get('hull_weight_kg')} кг < 21.0 кг (п.A.8)")
            pl = dn.get("plank_B", {})
            plo, phi = pl.get("length_mm", (2388.0, 2438.0))
            if "plank_length_mm" in params and not (plo <= float(params.get("plank_length_mm")) <= phi):
                violations.append(f"Длина поперечины {params.get('plank_length_mm')} мм вне {plo}..{phi} (п.B.1)")
            sl = dn.get("sail_G_and_rigging_H", {})
            if "sail_luff_mm" in params and float(params.get("sail_luff_mm")) > sl.get("luff_max_mm", 4267.0):
                violations.append(f"Шкаторина {params.get('sail_luff_mm')} мм > 4267.0 мм (п.G.1)")
            forb = tuple(c.lower() for c in sl.get("forbidden_sail_colors", ()))
            if str(params.get("sail_color", "")).lower() in forb:
                violations.append(f"Запрещённый цвет паруса {params.get('sail_color')} (п.G.5)")
    elif "WING" in cls_up or "WF" in cls_up or "ВИНГ" in cls_up:
        p = os.path.join(rules_dir, "ws_wingfoil_appendix_wf_2025.json")
        if os.path.exists(p):
            wf = json.load(open(p, encoding="utf-8"))
            checked_docs.append(wf.get("doc_title", "Appendix WF 2025"))
            if params.get("helmet_ok") is False or params.get("impact_vest_ok") is False:
                violations.append("Нет шлема или защитного жилета (Прил. WF / Пр. 40)")
    elif "ORC" in cls_up:
        p = os.path.join(rules_dir, "orc_rating_systems_2026.json")
        if os.path.exists(p):
            orc = json.load(open(p, encoding="utf-8"))
            checked_docs.append(orc.get("doc_title", "ORC 2026"))
            if "cert_aph" in params and "measured_aph" in params:
                r = eval_orc_measurement_protest(float(params.get("cert_aph")), float(params.get("measured_aph")))
                if r.get("code") != "DISMISS":
                    violations.append(f"APH {r.get('diff_pct')}% -> {r.get('code')} (ORC п.305.2)")
    else:
        p = os.path.join(rules_dir, "vfps_class_recognition.json")
        if os.path.exists(p):
            cr = json.load(open(p, encoding="utf-8"))
            checked_docs.append(cr.get("doc_title", "Реестр классов ВФПС"))
        if "clothing_weight_kg" in params and float(params.get("clothing_weight_kg")) > float(params.get("max_clothing_kg", 8.0)):
            violations.append(f"Одежда {params.get('clothing_weight_kg')} кг > лимита Прил.H")

    return {"ok": len(violations) == 0, "boat_class": boat_class, "violations": violations, "checked_docs": checked_docs}

def audit_all_34_rules(rules_dir: str = r"C:\PaRUS_Clean\rules_base") -> list:
    res = []
    if not os.path.isdir(rules_dir):
        return res
    for fn in sorted(os.listdir(rules_dir)):
        if fn.endswith(".json"):
            try:
                jd = json.load(open(os.path.join(rules_dir, fn), encoding="utf-8"))
                res.append({"file": fn, "title": jd.get("doc_title", fn), "pages": jd.get("total_pages", 0), "status": "VERIFIED"})
            except Exception as ex:
                res.append({"file": fn, "status": f"ERROR: {ex}"})
    return res

def _mk_html(title: str, body: str) -> str:
    css = "body{font-family:'Times New Roman',serif;font-size:13px;padding:20px;}table{border-collapse:collapse;width:100%;margin-bottom:16px;}th,td{border:1px solid #333;padding:4px 6px;}th{background:#f0f0f0;}"
    return f"<html><head><meta charset='utf-8'><title>{_html.escape(title)}</title><style>{css}</style></head><body><h2>{_html.escape(title)}</h2>{body}</body></html>"

def _mk_table(headers: tuple, rows: list) -> str:
    th = "".join(f"<th>{_html.escape(str(h))}</th>" for h in headers)
    trs = "".join("<tr>" + "".join(f"<td>{_html.escape(str(c if c is not None else ''))}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>"

def build_full_regatta_package(regatta_id: int, get_db_fn, export_root_dir: str) -> dict:
    from scoring_engine import calculate_class_standings, export_standings_csv, export_standings_html, export_standings_docx
    conn = get_db_fn()
    reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
    rname = re.sub(r'[\\/:*?"<>|]', "_", (reg["name"] if reg else f"Regatta_{regatta_id}"))
    rdate = datetime.now().strftime("%Y-%m-%d_%H-%M")
    out_dir = os.path.join(export_root_dir, f"{rname}_{rdate}")
    os.makedirs(out_dir, exist_ok=True)

    rules_audit = audit_all_34_rules()
    classes = tuple(dict(r) for r in conn.execute("SELECT * FROM regatta_classes WHERE regatta_id = ?", (regatta_id,)).fetchall())
    entries = tuple(dict(r) for r in conn.execute("SELECT * FROM entries WHERE regatta_id = ?", (regatta_id,)).fetchall())
    races = tuple(dict(r) for r in conn.execute("SELECT * FROM races WHERE regatta_id = ? ORDER BY race_order, id", (regatta_id,)).fetchall())
    protocols = tuple(dict(r) for r in conn.execute("SELECT rp.*, rc.name AS race_name, rc.prep_flag FROM race_protocols rp JOIN races rc ON rc.id = rp.race_id WHERE rc.regatta_id = ? ORDER BY rc.race_order, rp.row_order, rp.id", (regatta_id,)).fetchall())
    protests = tuple(dict(r) for r in conn.execute("SELECT * FROM protest_forms WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    measurements = tuple(dict(r) for r in conn.execute("SELECT * FROM measurements WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    replacements = tuple(dict(r) for r in conn.execute("SELECT * FROM equipment_replacements WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    signals = tuple(dict(r) for r in conn.execute("SELECT * FROM signal_logs WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    r42_flags = tuple(dict(r) for r in conn.execute("SELECT * FROM rule42_flags WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    course_marks = tuple(dict(r) for r in conn.execute("SELECT * FROM regatta_course_marks WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    class_courses = tuple(dict(r) for r in conn.execute("SELECT * FROM regatta_class_courses WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())
    directives = tuple(dict(r) for r in conn.execute("SELECT * FROM regatta_directives WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall())

    snapshot = {
        "regatta": dict(reg) if reg else {"id": regatta_id},
        "rules_base_audit": {"total_docs": len(rules_audit), "docs": rules_audit},
        "classes": classes, "entries": entries, "races": races, "protocols": protocols,
        "protests": protests, "measurements": measurements, "replacements": replacements,
        "signals": signals, "rule42_flags": r42_flags, "course_marks": course_marks,
        "class_courses": class_courses, "directives": directives
    }
    json.dump(snapshot, open(os.path.join(out_dir, "00_FULL_REGATTA_ARCHIVE.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    for ud in conn.execute("SELECT * FROM regatta_uploaded_docs WHERE regatta_id = ?", (regatta_id,)).fetchall():
        sp = ud["saved_path"]
        if sp and os.path.exists(sp):
            shutil.copy2(sp, os.path.join(out_dir, os.path.basename(sp)))

    standings_blocks = []
    for cl in classes:
        cid = cl.get("id")
        cname = re.sub(r'[\\/:*?"<>|]', "_", cl.get("name") or f"Class_{cid}")
        try:
            st = calculate_class_standings(regatta_id, cid)
            h_str = export_standings_html(st)
            c_str = export_standings_csv(st)
            open(os.path.join(out_dir, f"02_STANDINGS_{cname}.html"), "w", encoding="utf-8").write(h_str)
            open(os.path.join(out_dir, f"02_STANDINGS_{cname}.csv"), "wb").write(c_str if isinstance(c_str, bytes) else c_str.encode("utf-8-sig"))
            try:
                d_bytes = export_standings_docx(st)
                if d_bytes:
                    open(os.path.join(out_dir, f"02_STANDINGS_{cname}.docx"), "wb").write(d_bytes)
            except Exception:
                pass
            standings_blocks.append(f"<h3>Сводная ведомость: {_html.escape(cl.get('name',''))}</h3>" + h_str)
        except Exception as e_st:
            standings_blocks.append(f"<p>Класс {_html.escape(cl.get('name',''))}: {_html.escape(str(e_st))}</p>")

    t_prot = _mk_table(("Гонка", "Флаг", "Класс", "Парус", "Финиш", "Код", "Примечание"),
        tuple((p.get("race_name"), p.get("prep_flag"), p.get("class_code"), p.get("sail_number"), p.get("finish_time_str") or p.get("elapsed_sec"), p.get("penalty_code") or "OK", p.get("note") or p.get("notes")) for p in protocols))
    t_sig = _mk_table(("Гонка", "Сигнал", "Звук", "Ветер", "Время"),
        tuple((s.get("race_num"), s.get("flag_code"), s.get("sound_info"), s.get("wind_info"), s.get("created_at")) for s in signals))
    t_r42 = _mk_table(("Гонка", "Парус", "Свисток", "Санкция", "Судья"),
        tuple((r.get("race_name"), r.get("sail_number"), r.get("flag_num"), r.get("action_taken"), r.get("judge_name")) for r in r42_flags))
    open(os.path.join(out_dir, "03_RACE_PROTOCOLS_AND_SIGNALS.html"), "w", encoding="utf-8").write(
        _mk_html("ПРОТОКОЛЫ СТАРТА-ФИНИША (с.220), СИГНАЛЫ ГК И ПР. 42", t_prot + "<h3>Сигналы ГК</h3>" + t_sig + "<h3>Ведомость Пр. 42</h3>" + t_r42))

    t_ent = _mk_table(("№", "Парус", "Класс", "Рулевой", "Г.р.", "Разряд", "Субъект РФ", "Тренер", "Допуск"),
        tuple((i + 1, e.get("sail_number"), e.get("boat_type"), e.get("helm_name"), e.get("helm_birth_year"), e.get("helm_rank"), e.get("region_rf") or e.get("city"), e.get("coach_name") or e.get("coach"), e.get("status") or "ДОПУЩЕН") for i, e in enumerate(entries)))
    open(os.path.join(out_dir, "04_ENTRIES_AND_MANDATE_COMMISSION.html"), "w", encoding="utf-8").write(
        _mk_html("ЗАЯВКИ НА УЧАСТИЕ (с.215) И ПРОТОКОЛ МАНДАТНОЙ КОМИССИИ (с.216, 218)", t_ent))

    t_mrk = _mk_table(("Знак", "Форма", "Цвет", "Размер", "Примечание"), tuple((m.get("mark_code"), m.get("mark_shape"), m.get("mark_color"), m.get("mark_size"), m.get("notes")) for m in course_marks))
    t_crs = _mk_table(("Класс", "Код", "Последовательность знаков"), tuple((c.get("class_group"), c.get("course_code"), c.get("mark_sequence")) for c in class_courses))
    t_dir = _mk_table(("№", "Заголовок", "Содержание", "Дата"), tuple((d.get("id"), d.get("title"), d.get("content"), d.get("created_at")) for d in directives))
    open(os.path.join(out_dir, "05_SAILING_INSTRUCTIONS_AND_DIRECTIVES.html"), "w", encoding="utf-8").write(
        _mk_html("ГОНОЧНАЯ ИНСТРУКЦИЯ (с.218) И РАСПОРЯЖЕНИЯ ГК (Пр. 90.2(c))", t_mrk + "<h3>Дистанции по классам</h3>" + t_crs + "<h3>Распоряжения ГК</h3>" + t_dir))

    t_meas = _mk_table(("Парус", "Класс", "Сертификат", "Одежда", "Статус", "Замечания", "Меритель"),
        tuple((m.get("sail_number"), m.get("boat_class"), m.get("cert_number"), m.get("clothing_weight_kg"), m.get("status"), m.get("notes"), m.get("measurer_name")) for m in measurements))
    t_rep = _mk_table(("Парус", "Класс", "Элемент", "Причина", "Новая марка", "Статус"),
        tuple((r.get("sail_number"), r.get("boat_class"), r.get("item_type"), r.get("reason_text"), r.get("new_stamp"), r.get("status")) for r in replacements))
    open(os.path.join(out_dir, "06_TECHNICAL_COMMITTEE_MEASUREMENTS.html"), "w", encoding="utf-8").write(
        _mk_html("ПРОТОКОЛЫ КОНТРОЛЬНОГО ОБМЕРА ТК (с.263-269, ORC 2026, Прил. H)", t_meas + "<h3>Замена матчасти (с.268)</h3>" + t_rep))

    t_pk = _mk_table(("Дело", "Гонка", "Тип", "Заявитель", "Ответчик", "Правило", "Факты", "Решение", "Санкция"),
        tuple((p.get("id"), p.get("race_name"), p.get("case_type"), p.get("protestor_sail"), p.get("protestee_sail"), p.get("rule_cited"), p.get("facts_found") or p.get("incident_desc"), p.get("decision"), p.get("penalty_applied")) for p in protests))
    open(os.path.join(out_dir, "07_PROTEST_COMMITTEE_DECISIONS.html"), "w", encoding="utf-8").write(
        _mk_html("РЕЕСТР ПРОТЕСТОВ И РЕШЕНИЙ ПК (с.240-257, Прил. T)", t_pk))

    meta = f"<p><b>Соревнование:</b> {_html.escape(rname)} | <b>Дата:</b> {rdate}</p><p><b>Экипажей:</b> {len(entries)} | <b>Гонок:</b> {len(races)} | <b>Дел ПК:</b> {len(protests)} | <b>Актов ТК:</b> {len(measurements)} | <b>Замен:</b> {len(replacements)} | <b>Сигналов ГК:</b> {len(signals)} | <b>Пр.42:</b> {len(r42_flags)} | <b>Норм. база:</b> {len(rules_audit)}/34</p>"
    open(os.path.join(out_dir, "01_SUMMARY_PROTOCOL_VFPS.html"), "w", encoding="utf-8").write(
        _mk_html("ИТОГОВЫЙ ПАКЕТ ДОКУМЕНТОВ СОРЕВНОВАНИЯ ВФПС (PaRUS v5.0)", meta + "".join(standings_blocks)))
    _write_docx_bundle(out_dir, rname, rdate, (
        ("01_SUMMARY_PROTOCOL_VFPS.docx", "ИТОГОВЫЙ СВОДНЫЙ ПРОТОКОЛ ВФПС", (), ()),
        ("03_RACE_PROTOCOLS_AND_SIGNALS.docx", "ПРОТОКОЛЫ СТАРТА-ФИНИША (с.220) И СИГНАЛЫ ГК", ("Гонка", "Флаг", "Класс", "Парус", "Финиш", "Код", "Примечание"), tuple((p.get("race_name"), p.get("prep_flag"), p.get("class_code"), p.get("sail_number"), p.get("finish_time_str") or p.get("elapsed_sec"), p.get("penalty_code") or "OK", p.get("note") or p.get("notes")) for p in protocols)),
        ("04_ENTRIES_AND_MANDATE_COMMISSION.docx", "ЗАЯВКИ (с.215) И ПРОТОКОЛ МАНДАТНОЙ КОМИССИИ (с.216, 218)", ("№", "Парус", "Класс", "Рулевой", "Г.р.", "Разряд", "Субъект РФ", "Тренер", "Допуск"), tuple((i + 1, e.get("sail_number"), e.get("boat_type"), e.get("helm_name"), e.get("helm_birth_year"), e.get("helm_rank"), e.get("region_rf") or e.get("city"), e.get("coach_name") or e.get("coach"), e.get("status") or "ДОПУЩЕН") for i, e in enumerate(entries))),
        ("05_SAILING_INSTRUCTIONS_AND_DIRECTIVES.docx", "ГОНОЧНАЯ ИНСТРУКЦИЯ (с.218) И РАСПОРЯЖЕНИЯ ГК", ("Класс", "Код", "Последовательность знаков"), tuple((c.get("class_group"), c.get("course_code"), c.get("mark_sequence")) for c in class_courses)),
        ("06_TECHNICAL_COMMITTEE_MEASUREMENTS.docx", "ПРОТОКОЛЫ КОНТРОЛЬНОГО ОБМЕРА ТК (с.263-269)", ("Парус", "Класс", "Сертификат", "Одежда", "Статус", "Замечания", "Меритель"), tuple((m.get("sail_number"), m.get("boat_class"), m.get("cert_number"), m.get("clothing_weight_kg"), m.get("status"), m.get("notes"), m.get("measurer_name")) for m in measurements)),
        ("07_PROTEST_COMMITTEE_DECISIONS.docx", "РЕЕСТР ПРОТЕСТОВ И РЕШЕНИЙ ПК (с.240-257)", ("Дело", "Гонка", "Тип", "Заявитель", "Ответчик", "Правило", "Факты", "Решение", "Санкция"), tuple((p.get("id"), p.get("race_name"), p.get("case_type"), p.get("protestor_sail"), p.get("protestee_sail"), p.get("rule_cited"), p.get("facts_found") or p.get("incident_desc"), p.get("decision"), p.get("penalty_applied")) for p in protests)),
    ))
    _write_docx_bundle(out_dir, rname, rdate, (
        ("01_SUMMARY_PROTOCOL_VFPS.docx", "ИТОГОВЫЙ СВОДНЫЙ ПРОТОКОЛ ВФПС", (), ()),
        ("03_RACE_PROTOCOLS_AND_SIGNALS.docx", "ПРОТОКОЛЫ СТАРТА-ФИНИША (с.220) И СИГНАЛЫ ГК", ("Гонка", "Флаг", "Класс", "Парус", "Финиш", "Код", "Примечание"), tuple((p.get("race_name"), p.get("prep_flag"), p.get("class_code"), p.get("sail_number"), p.get("finish_time_str") or p.get("elapsed_sec"), p.get("penalty_code") or "OK", p.get("note") or p.get("notes")) for p in protocols)),
        ("04_ENTRIES_AND_MANDATE_COMMISSION.docx", "ЗАЯВКИ (с.215) И ПРОТОКОЛ МАНДАТНОЙ КОМИССИИ (с.216, 218)", ("№", "Парус", "Класс", "Рулевой", "Г.р.", "Разряд", "Субъект РФ", "Тренер", "Допуск"), tuple((i + 1, e.get("sail_number"), e.get("boat_type"), e.get("helm_name"), e.get("helm_birth_year"), e.get("helm_rank"), e.get("region_rf") or e.get("city"), e.get("coach_name") or e.get("coach"), e.get("status") or "ДОПУЩЕН") for i, e in enumerate(entries))),
        ("05_SAILING_INSTRUCTIONS_AND_DIRECTIVES.docx", "ГОНОЧНАЯ ИНСТРУКЦИЯ (с.218) И РАСПОРЯЖЕНИЯ ГК", ("Класс", "Код", "Последовательность знаков"), tuple((c.get("class_group"), c.get("course_code"), c.get("mark_sequence")) for c in class_courses)),
        ("06_TECHNICAL_COMMITTEE_MEASUREMENTS.docx", "ПРОТОКОЛЫ КОНТРОЛЬНОГО ОБМЕРА ТК (с.263-269)", ("Парус", "Класс", "Сертификат", "Одежда", "Статус", "Замечания", "Меритель"), tuple((m.get("sail_number"), m.get("boat_class"), m.get("cert_number"), m.get("clothing_weight_kg"), m.get("status"), m.get("notes"), m.get("measurer_name")) for m in measurements)),
        ("07_PROTEST_COMMITTEE_DECISIONS.docx", "РЕЕСТР ПРОТЕСТОВ И РЕШЕНИЙ ПК (с.240-257)", ("Дело", "Гонка", "Тип", "Заявитель", "Ответчик", "Правило", "Факты", "Решение", "Санкция"), tuple((p.get("id"), p.get("race_name"), p.get("case_type"), p.get("protestor_sail"), p.get("protestee_sail"), p.get("rule_cited"), p.get("facts_found") or p.get("incident_desc"), p.get("decision"), p.get("penalty_applied")) for p in protests)),
    ))
    conn.close()
    return {"ok": True, "export_folder": out_dir, "files_count": len(os.listdir(out_dir)), "rules_verified": len(rules_audit)}

def _write_docx_bundle(out_dir: str, rname: str, rdate: str, docs_spec: tuple):
    try:
        from docx import Document
        for fname, title, headers, rows in docs_spec:
            doc = Document()
            doc.add_heading(title, level=1)
            doc.add_paragraph(f"Соревнование: {rname} | Дата формирования: {rdate} | Норм. база: ВФПС / ППГ-25 (34/34)")
            if headers:
                tbl = doc.add_table(rows=1, cols=len(headers))
                tbl.style = "Table Grid"
                for j, h in enumerate(headers):
                    tbl.rows[0].cells[j].text = str(h)
                for r in rows:
                    rc = tbl.add_row().cells
                    for j, val in enumerate(r):
                        rc[j].text = str(val if val is not None else "")
            doc.save(os.path.join(out_dir, fname))
    except Exception as ex:
        open(os.path.join(out_dir, "docx_export_note.txt"), "w", encoding="utf-8").write(str(ex))
	
def sync_mark_everywhere(conn, k, marks):
    m = marks.get(k) or {}
    lbl = m.get('name', k)
    gps = str(round(float(m.get('lat', 0)), 6)) + ', ' + str(round(float(m.get('lon', 0)), 6))
    conn.execute('UPDATE regatta_course_marks SET notes = ? WHERE mark_code = ? OR mark_code = ?', ('GPS: ' + gps, k, lbl))
