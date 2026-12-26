import json
import re
from pathlib import Path
import database

RULES_DIR = Path("..") / "rules_base"
SKIP_DIRS = {"venv", "backups", "node_modules", "__pycache__", ".git", "logs"}
REQUIRED_DOCS = {
    "mandate_protocol": ("Протокол мандатной комиссии ВФПС", "entries"),
    "judges_certificate": ("Справка о составе судейской коллегии ВФПС", "access_pins"),
    "start_protocol": ("Стартовый протокол (OCS/UFD/BFD)", "race_protocols"),
    "zone_protocol": ("Протокол прохождения зоны 3 LOA (Пр. 18)", "race_protocols"),
    "finish_protocol": ("Финишный протокол", "race_protocols"),
    "standings_vfps_2row": ("Сводный протокол результатов ВФПС (2-строчный)", "race_protocols"),
    "protest_form_rrs": ("Бланк протеста / заявления на исправление (ППГ Пр. 61 / RRS 60-61)", "protest_forms"),
    "pk_hearing_decision": ("Протокол слушания и решения ПК (Прил. M)", "protest_forms"),
    "rule42_log": ("Журнал наказаний по Правилу 42 (Прил. P)", "protest_forms"),
    "measurer_report": ("Лист контрольного обмера и допуск МК", "measurements"),
    "equipment_replacement": ("Заявка на замену/ремонт оборудования (Пр. 78)", "measurements"),
    "gk_signals_log": ("Журнал сигналов и погоды Гоночного комитета", "regatta_state"),
    "course_marks_sheet": ("Схема дистанции и ведомость буёв/знаков", "regatta_course_marks"),
    "directives_notice": ("Официальные извещения и директивы ГК", "regatta_directives"),
}

conn = database.get_db()
tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
marks_cnt = conn.execute("SELECT COUNT(*) FROM regatta_course_marks").fetchone()[0] if "regatta_course_marks" in tables else 0
conn.close()

kb_files = sorted(p.name for p in RULES_DIR.glob("*.json")) if RULES_DIR.is_dir() else []
btn_re = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.I | re.S)
doc_buttons = []
doc_keywords = ("бланк", "протокол", "справк", "печать", "отчёт", "отчет", "протест", "декларац", "директив", "архив", "экспорт", "скачать")

for ext in ("*.html", "*.js"):
    for f in sorted(Path(".").rglob(ext)):
        if set(f.parts) & SKIP_DIRS:
            continue
        txt = f.read_text(encoding="utf-8-sig", errors="replace")
        for m in btn_re.finditer(txt):
            label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()
            low = (label + " " + m.group(1)).lower()
            if any(k in low for k in doc_keywords):
                has_action = ("onclick=" in low) or ("id=" in low)
                doc_buttons.append({"file": str(f), "label": label[:55], "has_action": has_action})

missing_tables = []
for code, (title, tbl) in REQUIRED_DOCS.items():
    if tbl not in tables:
        missing_tables.append({"doc": code, "title": title, "missing_table": tbl})

unwired = [b for b in doc_buttons if not b["has_action"]]
report = {
    "doc_buttons_total": len(doc_buttons),
    "doc_buttons_without_handler": unwired,
    "missing_tables": missing_tables,
    "course_marks_in_db": marks_cnt,
    "rules_base_json_count": len(kb_files),
    "rules_base_files": kb_files,
}

Path("logs").mkdir(exist_ok=True)
out = Path("logs") / "docs_coverage_report.json"
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"DOC BUTTONS: {len(doc_buttons)} | WITHOUT HANDLER: {len(unwired)}")
print(f"MISSING DB TABLES: {len(missing_tables)}")
for mt in missing_tables:
    print("  MISSING TABLE:", mt["missing_table"], "for", mt["title"])
print(f"COURSE MARKS IN DB: {marks_cnt}")
print(f"RULES_BASE JSON FILES ({len(kb_files)}):", ", ".join(kb_files) if kb_files else "NONE")
print(f"REPORT SAVED: {out}")
