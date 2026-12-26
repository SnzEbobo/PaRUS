import os
import json
import sqlite3
import urllib.request
import database
from scoring_engine import (
    calculate_class_standings,
    calc_rdg_average,
    break_tie_windsurfing_b9,
    calc_orc_corrected_time_v2,
    eval_orc_measurement_protest,
    validate_class_measurement,
)
from v5_rules_export_ext import audit_all_34_rules

BASE_URL = "http://localhost:8000"

def api(path, method="GET", payload=None):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(BASE_URL + path, data=data, method=method)
    if payload is not None:
        req.add_header("Content-Type", "application/json; charset=utf-8")
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))

print("=== ЭТАП 1: АУДИТ ВСЕХ 34 НОРМАТИВНЫХ ДОКУМЕНТОВ RULES_BASE ===")
docs_34 = audit_all_34_rules()
assert len(docs_34) == 34, f"Ожидалось 34 документа, найдено {len(docs_34)}"
errors = tuple(d for d in docs_34 if d.get("status") != "VERIFIED")
assert not errors, f"Ошибки в документах: {errors}"
print(f"[OK] Все {len(docs_34)}/34 нормативных документов ВФПС / WS / ORC / Минспорта верифицированы!")

print("\n=== ЭТАП 2: АУДИТ ОБМЕРА ПО ПРАВИЛАМ КЛАССОВ (DN, ORC 2026, WINGFOIL, ПРИЛ. H) ===")
dn_ok = validate_class_measurement("Буер DN", {"hull_length_mm": 3650, "hull_weight_kg": 22.5, "plank_length_mm": 2410, "sail_luff_mm": 4200, "sail_color": "Белый"})
dn_bad = validate_class_measurement("Буер DN", {"hull_length_mm": 3800, "hull_weight_kg": 19.5, "sail_color": "Красный"})
assert dn_ok["ok"] is True and dn_bad["ok"] is False and len(dn_bad["violations"]) == 3

wf_bad = validate_class_measurement("WingFoil", {"helmet_ok": False, "impact_vest_ok": True})
assert wf_bad["ok"] is False

orc_08 = eval_orc_measurement_protest(520.0, 519.6, 10.0)
orc_20 = eval_orc_measurement_protest(520.0, 519.0, 10.0)
orc_32 = eval_orc_measurement_protest(520.0, 518.3, 10.0)
orc_50 = eval_orc_measurement_protest(520.0, 517.2, 10.0)
assert orc_08["code"] == "VALID"
assert orc_20["code"] == "RESCORE_ONLY"
assert orc_32["code"] == "PEN_50_DNF"
assert orc_50["code"] == "DSQ_ALL"

cloth_bad = validate_class_measurement("Лазер", {"clothing_weight_kg": 9.2, "max_clothing_kg": 8.0})
assert cloth_bad["ok"] is False
print("[OK] Обмер DN (допуски мм/кг/цвет), WingFoil (Прил.WF), ORC 2026 (п.305.2) и одежда Прил.H — 100% точность!")

print("\n=== ЭТАП 3: КОМПЛЕКСНЫЙ СУДЕЙСКИЙ СЦЕНАРИЙ ППГ-25 + ВЫГРУЗКА ПАКЕТА ДОКУМЕНТОВ ===")
reg_res = api("/api/v5/judge/create_regatta", "POST", {
    "name": "Чемпионат России ВФПС 2026 (Полный аудит ППГ-25 и Обмера)",
    "dates": "15-20.09.2026",
    "location": "г. Снежинск, оз. Синара",
    "organizer": "ВФПС / ФПС Челябинской области",
    "chief_judge": "Иванов И.И. (ССВК)",
    "discard_after": 4,
    "classes": ["470 (Олимпийский)", "Буер DN", "ORC Крейсеры", "WingFoil"]
})
rid = reg_res["regatta_id"]

conn = sqlite3.connect(database.DB_PATH)
c_rows = conn.execute("SELECT id, name FROM regatta_classes WHERE regatta_id = ?", (rid,)).fetchall()
cid_main = c_rows[0][0]

sailors = (
    ("RUS 101", "470 (Олимпийский)", "Петров А.С.", 2001, "МС", "Челябинская обл.", "Сидоров В.П."),
    ("RUS 102", "470 (Олимпийский)", "Смирнов Д.К.", 2002, "КМС", "Свердловская обл.", "Козлов Н.А."),
    ("RUS 103", "470 (Олимпийский)", "Волков М.И.", 2000, "МС", "Москва", "Орлов Е.С."),
    ("RUS 104", "470 (Олимпийский)", "Лебедев П.О.", 2003, "1 разряд", "Санкт-Петербург", "Морозов А.В."),
    ("RUS 105", "470 (Олимпийский)", "Соколов И.Н.", 1999, "МСМК", "Краснодарский край", "Павлов Р.Д."),
    ("RUS 106", "470 (Олимпийский)", "Новиков Г.Т.", 2004, "КМС", "Московская обл.", "Фёдоров К.Л."),
    ("RUS 107", "470 (Олимпийский)", "Кузнецов В.Е.", 2001, "1 разряд", "Самарская обл.", "Николаев С.М."),
    ("RUS 108", "470 (Олимпийский)", "Попов А.Ю.", 2002, "КМС", "Ростовская обл.", "Захаров Д.В."),
)
entry_ids = {}
for sn, btype, helm, byear, rank, reg_rf, coach in sailors:
    er = api(f"/api/v5/secretary/entries/{rid}", "POST", {
        "class_id": cid_main, "country": "RUS", "sail_number": sn, "boat_type": btype,
        "helm_name": helm, "helm_birth_year": byear, "helm_rank": rank,
        "region_rf": reg_rf, "coach_name": coach, "status": "ДОПУЩЕН"
    })
    entry_ids[sn] = (er.get("entry_id") or er.get("id"))

api(f"/api/v5/course/marks/{rid}", "POST", {
    "marks": (
        {"mark_code": "Старт/Финиш", "mark_shape": "Судно ГК + веха", "mark_color": "Оранжевый", "mark_size": "2.5м", "notes": "Линия по Пр.26"},
        {"mark_code": "Знак 1", "mark_shape": "Пирамида", "mark_color": "Жёлтый", "mark_size": "2.0м", "notes": "Наветренный (Зона 3xLOA)"},
        {"mark_code": "Знак 2S/2P", "mark_shape": "Цилиндр", "mark_color": "Красный", "mark_size": "1.8м", "notes": "Ворота подветренные"}
    ),
    "courses": (
        {"class_group": "470 (Олимпийский)", "course_code": "L2", "mark_sequence": "Старт - 1 - 2S/2P - 1 - 2P - Финиш"},
        {"class_group": "WingFoil", "course_code": "WF-S", "mark_sequence": "Старт - 1 - 2 - 3 - Финиш (Зона 20м)"}
    )
})
api(f"/api/v5/docs/directive/{rid}", "POST", {
    "title": "Распоряжение ГК №1 (Пр. 90.2(c))",
    "content": "В связи с усилением ветра до 16 узлов в гонках 3-5 применяется подготовительный сигнал Чёрный флаг (Пр. 30.4)."
})

# Акты обмера ТК (DN, ORC, WingFoil, Прил. H) и замена матчасти
api(f"/api/v5/measurer/save/{rid}", "POST", {"sail_number": "RUS 101", "boat_class": "470", "cert_number": "RUS-470-881", "measurer_name": "Белов С.А. (МК)", "clothing_weight_kg": 7.4, "status": "ДОПУЩЕН", "notes": "Соответствует правилам класса и Прил. H"})
api(f"/api/v5/measurer/save/{rid}", "POST", {"sail_number": "RUS 88", "boat_class": "Буер DN", "cert_number": "DN-RUS-088", "measurer_name": "Белов С.А. (МК)", "clothing_weight_kg": 7.8, "status": "ОТКЛОНЁН", "notes": "; ".join(dn_bad["violations"])})
api(f"/api/v5/measurer/save/{rid}", "POST", {"sail_number": "RUS 702", "boat_class": "ORC Крейсеры", "cert_number": "ORC-2026-702", "measurer_name": "Белов С.А. (МК)", "clothing_weight_kg": 6.5, "status": "ПРОТЕСТ ТК", "notes": "; ".join(validate_class_measurement("ORC", {"cert_aph": 520.0, "measured_aph": 518.3})["violations"])})
api(f"/api/v5/measurer/replacements/{rid}", "POST", {"sail_number": "RUS 104", "boat_class": "470", "item_type": "Спинакер", "reason_text": "Разрыв полотнища на волне в Гонке 2", "new_stamp": "М-2026-09", "status": "РАЗРЕШЕНО ТК"})

# 5 гонок под всеми подготовительными флагами: P (29.1), I (30.1), Z (30.2), U (30.3), BFD (30.4 -> DNE)
conn = sqlite3.connect(database.DB_PATH)
race_specs = (
    ("Гонка 1", "P", {"RUS 101": (1, ""), "RUS 102": (2, ""), "RUS 103": (3, "DSQ"), "RUS 104": (4, "ARB"), "RUS 105": (5, ""), "RUS 106": (6, ""), "RUS 107": (7, "RDG"), "RUS 108": (8, "")}),
    ("Гонка 2", "I", {"RUS 102": (1, ""), "RUS 101": (2, ""), "RUS 105": (3, ""), "RUS 104": (4, ""), "RUS 106": (None, "OCS"), "RUS 103": (5, ""), "RUS 107": (6, ""), "RUS 108": (None, "RET")}),
    ("Гонка 3", "Z", {"RUS 101": (1, "ZFP"), "RUS 103": (2, ""), "RUS 102": (3, ""), "RUS 105": (4, "ZFP"), "RUS 104": (5, ""), "RUS 106": (6, ""), "RUS 107": (7, ""), "RUS 108": (8, "SCP")}),
    ("Гонка 4", "U", {"RUS 105": (1, "ZFP2"), "RUS 101": (2, ""), "RUS 102": (3, ""), "RUS 103": (4, ""), "RUS 104": (None, "UFD"), "RUS 106": (5, ""), "RUS 107": (6, ""), "RUS 108": (7, "")}),
    ("Гонка 5", "BLACK", {"RUS 101": (1, ""), "RUS 102": (2, ""), "RUS 103": (3, ""), "RUS 105": (4, ""), "RUS 106": (5, ""), "RUS 107": (6, ""), "RUS 108": (None, "BFD"), "RUS 104": (None, "DGM")}),
)
for idx_r, (rname_i, pflag, res_map) in enumerate(race_specs, start=1):
    cur = conn.execute("INSERT INTO races (regatta_id, name, race_order, included, prep_flag, race_status) VALUES (?,?,?,1,?,'ОФИЦИАЛЬНО')", (rid, rname_i, idx_r, pflag))
    race_id = cur.lastrowid
    for row_o, (sn, (pos, pcode)) in enumerate(res_map.items(), start=1):
        conn.execute("INSERT INTO race_protocols (race_id, protocol_type, row_order, entry_id, country, sail_number, class_code, finish_time_str, elapsed_sec, penalty_code, note) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (race_id, "FINISH", row_o, entry_ids[sn], "RUS", sn, "470", f"12:{20+row_o}:00" if pos else "", 1800 + row_o * 15 if pos else 0, pcode, f"Подг. флаг {pflag}"))
conn.commit()
conn.close()
# Проверка контроля Чёрного флага при повторном старте (Пр. 30.4 -> DNE)
bfd_chk = api(f"/api/v5/start/check_bfd/{rid}", "POST", {"race_id": race_id, "started_sails": ("RUS 108",)})
assert "RUS 108" in bfd_chk.get("dne_violators", ()), f"Ожидался DNE по Пр.30.4, получено {bfd_chk}"

# Протесты, Арбитраж Прил. T, RDG, DGM и Пр. 42
api(f"/api/v5/pk/protests/{rid}", "POST", {"race_name": "Гонка 1", "case_type": "ПРОТЕСТ", "protestor_sail": "RUS 101", "protestee_sail": "RUS 103", "rule_cited": "Пр. 10, Пр. 14", "facts_found": "Яхта левого галса RUS 103 не уступила дорогу правому галсу RUS 101", "decision": "УДОВЛЕТВОРИТЬ", "penalty_applied": "DSQ"})
api(f"/api/v5/pk/protests/{rid}", "POST", {"race_name": "Гонка 1", "case_type": "АРБИТРАЖ Прил. T", "protestor_sail": "RUS 102", "protestee_sail": "RUS 104", "rule_cited": "Пр. 18.2 (Зона 3xLOA)", "facts_found": "RUS 104 признала нарушение при огибании знака 1 до слушания", "decision": "АРБИТРАЖ 30%", "penalty_applied": "ARB"})
api(f"/api/v5/pk/protests/{rid}", "POST", {"race_name": "Гонка 1", "case_type": "ТРЕБОВАНИЕ RDG", "protestor_sail": "RUS 107", "protestee_sail": "ГК", "rule_cited": "Пр. 61.4(b)(2), Прил. A9(a)", "facts_found": "Помощь перевернувшемуся экипажу без своей вины", "decision": "ИСПРАВИТЬ РЕЗУЛЬТАТ", "penalty_applied": "RDG"})
api(f"/api/v5/pk/protests/{rid}", "POST", {"race_name": "Гонка 5", "case_type": "ПРОТЕСТ ПК (Пр. 69)", "protestor_sail": "ПК", "protestee_sail": "RUS 104", "rule_cited": "Пр. 69.1(a)", "facts_found": "Неспортивное поведение на берегу после финиша", "decision": "НЕИСКЛЮЧАЕМАЯ ДИСКВАЛИФИКАЦИЯ", "penalty_applied": "DGM"})
api(f"/api/v5/pk/rule42/{rid}", "POST", {"race_name": "Гонка 2", "sail_number": "RUS 105", "flag_num": 1, "action_taken": "Двойной свисток (720° выполнена)", "judge_name": "Орлов П.В. (Ампайр)"})

# Расчёт очков и выгрузка полного пакета документов
st = calculate_class_standings(rid, cid_main)
print("Таблица очков 470 (Лидеры):")
for row in st.get("rows", ())[:4]:
    print(f"  Место {row.get('rank')}: {row.get('sail_number')} ({row.get('helm_name')}) -> Нетто={row.get('net_points')} (Всего={row.get('total_points')})")

exp = api(f"/api/v5/regattas/export_all_folder/{rid}", "POST")
print(f"\n[ALL TESTS PASSED!] Выгружено файлов: {exp['files_count']}, проверено норм. документов: {exp['rules_verified']}/34")
print("Папка выгрузки:", exp["export_folder"])
print("Список файлов:", sorted(os.listdir(exp["export_folder"])))