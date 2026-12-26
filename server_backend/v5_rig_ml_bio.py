import json
import math
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RULES_DIR = BASE_DIR / "rules_base"
SIM_CFG = BASE_DIR / "SIMULATION" / "sim_config.json"
GAPS_FILE = BASE_DIR / "SIMULATION" / "kb_gaps.json"

KNOWN_DEFAULTS = {
    "оптимист": {
        "hull_mass_kg": 35.0,
        "crew_mass_kg": 34.0,
        "righting_arm_m": 0.62,
        "sail_area_m2": 3.3,
        "has_forestay": False,
        "guide_file": "ioda_northsails_optimist_2026.json",
    },
    "optimist": {
        "hull_mass_kg": 35.0,
        "crew_mass_kg": 34.0,
        "righting_arm_m": 0.62,
        "sail_area_m2": 3.3,
        "has_forestay": False,
        "guide_file": "ioda_northsails_optimist_2026.json",
    },
    "луч": {
        "hull_mass_kg": 59.0,
        "crew_mass_kg": 68.0,
        "righting_arm_m": 0.85,
        "sail_area_m2": 7.06,
        "has_forestay": False,
        "guide_file": "class_specs_v5.json",
    },
    "ilca 4": {
        "hull_mass_kg": 59.0,
        "crew_mass_kg": 55.0,
        "righting_arm_m": 0.82,
        "sail_area_m2": 4.7,
        "has_forestay": False,
        "guide_file": "class_specs_v5.json",
    },
    "кадет": {
        "hull_mass_kg": 54.0,
        "crew_mass_kg": 80.0,
        "righting_arm_m": 0.78,
        "sail_area_m2": 5.16,
        "has_forestay": True,
        "target_fs_kg": 95.0,
        "guide_file": "class_specs_v5.json",
    },
    "420": {
        "hull_mass_kg": 80.0,
        "crew_mass_kg": 115.0,
        "righting_arm_m": 1.15,
        "sail_area_m2": 10.25,
        "has_forestay": True,
        "target_fs_kg": 180.0,
        "guide_file": "ws_rule42_420_guide.json",
    },
    "49er": {
        "hull_mass_kg": 70.0,
        "crew_mass_kg": 150.0,
        "righting_arm_m": 1.65,
        "sail_area_m2": 21.2,
        "has_forestay": True,
        "target_fs_kg": 260.0,
        "guide_file": "ws_rule42_29er_guide.json",
    },
    "микро": {
        "hull_mass_kg": 450.0,
        "crew_mass_kg": 225.0,
        "righting_arm_m": 1.25,
        "sail_area_m2": 18.5,
        "has_forestay": True,
        "target_fs_kg": 320.0,
        "guide_file": "class_specs_v5.json",
    },
}


class CrewFatigueTracker:
    def __init__(self, max_hr: float = 195.0):
        self.max_hr = max_hr

    def evaluate(self, avg_hr: float, tack_count: int) -> dict:
        hr_pct = round(min(100.0, max(45.0, (avg_hr / max(120.0, self.max_hr)) * 100.0)), 1)
        stamina = round(max(15.0, 100.0 - tack_count * 3.8 - max(0.0, hr_pct - 72.0) * 0.9), 1)
        tacks_avail = max(1, int(stamina // 12))
        advice = "Темп устойчив" if stamina >= 60 else "Снизить частоту поворотов, копить ход"
        return {
            "stamina_pct": stamina,
            "hr_pct": hr_pct,
            "tacks_available": tacks_avail,
            "advice": advice,
        }



def _load_rig_physics_table() -> dict:
    try:
        from sync_kb_class_specs import sync_class_specs_from_kb
        sync_class_specs_from_kb()
    except Exception:
        pass
    sp = RULES_DIR / "class_specs_v5.json"
    if sp.is_file():
        try:
            data = json.loads(sp.read_text(encoding="utf-8-sig"))
            tbl = data.get("rig_physics_defaults")
            if isinstance(tbl, dict) and tbl:
                return tbl
        except Exception:
            pass
    return KNOWN_DEFAULTS

def _active_boat_class(boat_class: str = "") -> str:
    if boat_class and str(boat_class).strip():
        return str(boat_class).strip()
    if SIM_CFG.is_file():
        try:
            cfg = json.loads(SIM_CFG.read_text(encoding="utf-8-sig"))
            if cfg.get("boat_class"):
                return str(cfg["boat_class"]).strip()
        except Exception:
            pass
    return "Оптимист"


def resolve_class_physics_and_gaps(boat_class: str = "", crew_weight_kg: float = 0.0) -> tuple:
    cls_name = _active_boat_class(boat_class)
    low = cls_name.lower()
    spec = {}
    gaps = []

    try:
        import rules_class_specs as rcs
        raw = rcs.get_class_spec(cls_name)
        if isinstance(raw, dict):
            spec.update(raw)
    except Exception:
        pass

    base = _load_rig_physics_table().get(low)
    if base:
        for k, v in base.items():
            spec.setdefault(k, v)

    required = (
        ("hull_mass_kg", "масса корпуса (искать: правила класса World Sailing / ВФПС)"),
        ("crew_mass_kg", "расчётная масса экипажа (искать: весовые вилки tuning guide класса)"),
        ("righting_arm_m", "плечо откренивания (искать: ширина корпуса и наличие трапеции/откренивания в правилах класса)"),
        ("sail_area_m2", "площадь парусности (искать: обмерный лист / сертификат паруса класса)"),
    )
    for key, label in required:
        if spec.get(key) is None:
            gaps.append(f"Класс «{cls_name}»: отсутствует параметр {label} ({key})")

    guide = spec.get("guide_file")
    if guide and not (RULES_DIR / guide).is_file():
        gaps.append(f"Класс «{cls_name}»: не найден файл руководства rules_base/{guide}")
    elif not guide:
        matched = list(RULES_DIR.glob(f"*{low[:4]}*.json")) if RULES_DIR.is_dir() else []
        if not matched:
            gaps.append(f"Класс «{cls_name}»: нет руководства по настройке — искать «{cls_name} Tuning Guide» (North Sails / OneSails / ассоциация класса) и добавить JSON в rules_base/")

    if crew_weight_kg and crew_weight_kg > 0:
        spec["crew_mass_kg"] = float(crew_weight_kg)

    try:
        GAPS_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = GAPS_FILE.with_suffix(".json.tmp")
        tmp.write_text(
            json.dumps({"boat_class": cls_name, "gaps": gaps, "has_gaps": bool(gaps)}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(GAPS_FILE)
    except Exception:
        pass

    if 'match' in low:
        gaps.extend(check_match_racing_kb_gaps())
    return cls_name, spec, gaps


def compute_rig_and_ml_insights(
    tws: float,
    sog: float,
    tack_count: int,
    boat_class: str = "",
    crew_weight_kg: float = 0.0,
    avg_hr: float = 148.0,
):
    cls_name, spec, gaps = resolve_class_physics_and_gaps(boat_class, crew_weight_kg)
    preset_name = "Light (<9 kt)" if tws < 9 else ("Medium (9-15 kt)" if tws < 15 else "Heavy (>15 kt)")

    hull_kg = float(spec.get("hull_mass_kg") or 35.0)
    crew_kg = float(spec.get("crew_mass_kg") or 34.0)
    arm_m = float(spec.get("righting_arm_m") or 0.62)
    sail_m2 = float(spec.get("sail_area_m2") or 3.3)
    has_forestay = bool(spec.get("has_forestay", False))

    # Максимальный восстанавливающий момент (кг·м): экипаж на плече + вклад формы корпуса
    rm_max_kgm = max(12.0, crew_kg * arm_m + hull_kg * (arm_m * 0.38))
    tws_ms = max(0.5, float(tws) * 0.5144)
    # Аэродинамический кренящий момент (кг·м) с поправкой на площадь парусов класса
    heeling_kgm = (0.5 * 1.225 * (tws_ms ** 2) * sail_m2 * 1.15 * 1.35) / 9.81
    rm_kgm = round(min(rm_max_kgm, max(2.0, heeling_kgm)), 1)
    broach_risk_pct = round(min(98.0, (heeling_kgm / rm_max_kgm) * 100.0), 1)

    if has_forestay:
        base_fs = float(spec.get("target_fs_kg") or (sail_m2 * 18.0))
        target_fs = round(base_fs * (0.75 if tws < 9 else (1.0 if tws < 15 else 1.25)), 0)
        actual_fs = round(target_fs + base_fs * 0.05 * math.sin(tws), 0)
        delta_fs = round(actual_fs - target_fs, 0)
    else:
        actual_fs = 0.0
        delta_fs = 0.0

    if gaps:
        rig_status = f"Пробел в БЗ для «{cls_name}» ({len(gaps)} шт.) — см. Слесарку"
    elif not has_forestay:
        rig_status = f"{cls_name}: без штага (наклон мачты/шпринт, {preset_name})"
    elif broach_risk_pct >= 88.0:
        rig_status = f"{cls_name}: высокая нагрузка / риск брочинга"
    else:
        rig_status = f"{cls_name}: норма ({preset_name})"

    tracker = CrewFatigueTracker()
    return {
        "boat_class": cls_name,
        "kb_gaps": gaps,
        "rig": {
            "rm_kgm": rm_kgm,
            "rm_max_kgm": round(rm_max_kgm, 1),
            "broach_risk_pct": broach_risk_pct,
            "forestay_kg": actual_fs,
            "delta_fs_kg": delta_fs,
            "status": rig_status,
        },
        "ml_vmg": {
            "opt_twa": 45.0 if "оптим" in cls_name.lower() or "optim" in cls_name.lower() else 43.0,
            "opt_heel": 10.5 if "оптим" in cls_name.lower() or "optim" in cls_name.lower() else 12.0,
            "opt_forestay_kg": actual_fs,
            "pred_vmg_gain": round(max(0.02, 0.14 - broach_risk_pct * 0.0008), 2),
            "top_shap": "1. Крен (0.42) · 2. TWA (0.35) · 3. Оттяжка/Шпринт (0.23)",
        },
        "crew_bio": tracker.evaluate(avg_hr, tack_count),
    }


def check_match_racing_kb_gaps() -> list:
    out = []
    if not (RULES_DIR / "match_racing_guide_v1.json").is_file():
        out.append("Не найден rules_base/match_racing_guide_v1.json")
    if RULES_DIR.is_dir() and not list(RULES_DIR.glob("*call*book*.json")):
        out.append("Дисциплина Match Racing: отсутствует актуальный World Sailing Match Racing Call Book (добавить JSON в rules_base/)")
    return out



def check_protest_kb_gaps() -> list:
    out = []
    if not (RULES_DIR / "protest_prep_guide_v1.json").is_file():
        out.append("Не найден rules_base/protest_prep_guide_v1.json")
    if RULES_DIR.is_dir() and not list(RULES_DIR.glob("*Kniga_sluchaev_WS*.json")):
        out.append("Отсутствует kb_teory_Kniga_sluchaev_WS_2021-2024.json в rules_base/")
    return out



def adjust_twa_for_sea_state(base_twa: float, sea_state: str = "normal") -> float:
    deltas = {"smooth": -1.5, "normal": 0.0, "wavy": 2.5}
    return round(float(base_twa) + deltas.get(str(sea_state or "normal").lower(), 0.0), 1)

def check_upwind_trim_kb_gaps() -> list:
    return [] if (RULES_DIR / "upwind_trim_guide_v1.json").is_file() else ["Не найден rules_base/upwind_trim_guide_v1.json"]


def check_downwind_1v1_kb_gaps() -> list:
    return [] if (RULES_DIR / 'downwind_1v1_guide_v1.json').is_file() else ['Не найден rules_base/downwind_1v1_guide_v1.json']

def check_upwind_1v1_kb_gaps() -> list:
    return [] if (RULES_DIR / 'upwind_1v1_guide_v1.json').is_file() else ['Не найден rules_base/upwind_1v1_guide_v1.json']

def check_match_playbook_kb_gaps() -> list:
    return [] if (RULES_DIR / 'match_playbook_4ed_v1.json').is_file() else ['Не найден rules_base/match_playbook_4ed_v1.json']
