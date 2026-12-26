from pathlib import Path
import json, os
from datetime import datetime

RULES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base", "ioda_northsails_optimist_2026.json")

def load_ioda_rules() -> dict:
    d = {"min_races_valid_series": 3}
    if os.path.exists(RULES_PATH):
        try:
            d["min_races_valid_series"] = int((json.loads(Path(RULES_PATH).read_text(encoding="utf-8")).get("ioda_handbook_2024") or {}).get("min_races_valid_series") or 3)
        except Exception:
            pass
    return d

def _extract_birth_year(entry: dict):
    digs = "".join(ch for ch in str(entry.get("birth_year") or entry.get("birth_date") or "") if ch.isdigit())
    if len(digs) == 4:
        return int(digs)
    if len(digs) == 8:
        for fmt in ("%Y%m%d", "%d%m%Y"):
            try:
                dt = datetime.strptime(digs, fmt)
                if 1930 <= dt.year <= 2030:
                    return dt.year
            except ValueError:
                pass
    return None

def check_ioda_optimist_age(entry: dict, ref_year: int = None) -> dict:
    cls = str(entry.get("boat_class") or entry.get("class_name") or "Оптимист").strip().lower()
    if "оптим" not in cls and "opt" not in cls:
        return {"ok": True, "code": "NOT_OPTIMIST", "note": ""}
    yr, by = ref_year or datetime.now().year, _extract_birth_year(entry)
    if by is None:
        return {"ok": False, "code": "NO_BIRTH_YEAR", "note": "Не указан год рождения (IODA 2024)"}
    age = yr - by
    if age > 15:
        return {"ok": False, "code": "OVER_AGE_15", "note": f"Возраст на 31.12.{yr}: {age} лет (> 15, IODA 2024)"}
    if age < 12:
        return {"ok": True, "code": "UNDER_12_SELECTION", "note": f"До 12 лет ({age}): требуется подтверждённый отбор IODA 2024"}
    return {"ok": True, "code": "AGE_OK", "note": f"Возраст ОК ({age} лет)"}

def check_mandate_fields(entry: dict) -> dict:
    miss = []
    if not _extract_birth_year(entry): miss.append("дата/год рождения")
    if not str(entry.get("rank_title") or "").strip(): miss.append("разряд")
    if not (str(entry.get("club_name") or "").strip() or str(entry.get("region_rf") or "").strip() or str(entry.get("city") or "").strip()): miss.append("клуб/субъект РФ")
    if not str(entry.get("insurance_info") or entry.get("insurance_ok") or "").strip(): miss.append("страховка")
    if not str(entry.get("vfps_id") or entry.get("rusada_ok") or "").strip(): miss.append("лицензия ВФПС/РУСАДА")
    age = check_ioda_optimist_age(entry)
    if not age["ok"] and age["code"] == "OVER_AGE_15": miss.append(age["note"])
    return {"approved_allowed": len(miss) == 0, "missing": miss, "age_check": age}

def evaluate_series_validity(completed_races_count: int) -> dict:
    min_r = load_ioda_rules()["min_races_valid_series"]
    ok = int(completed_races_count) >= min_r
    return {"valid": ok, "min_races": min_r, "completed": int(completed_races_count), "banner": "" if ok else f"Предварительные результаты (серия не состоялась: менее {min_r} гонок по IODA 2024)"}
