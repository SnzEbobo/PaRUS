import json
import os

RULES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "rules_base"))
SPECS_JSON = os.path.join(RULES_DIR, "class_specs_v5.json")

DEFAULT_SPECS = {
    "Оптимист": {
        "code": "OPT", "loa_m": 2.31, "beam_m": 1.13, "sail_area_m2": 3.50, "mast_h_m": 2.35,
        "crew_cnt": 1, "twa_up": 45.0, "twa_dn": 155.0, "base_kts": 4.6, "max_wind_kts": 22.0,
        "zone_3loa_m": 6.93, "wake_m": 3.47, "rule_ref": "ВФПС / IODA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "Кадет": {
        "code": "CAD", "loa_m": 3.22, "beam_m": 1.38, "sail_area_m2": 5.16, "mast_h_m": 3.85,
        "crew_cnt": 2, "twa_up": 43.0, "twa_dn": 152.0, "base_kts": 5.4, "max_wind_kts": 24.0,
        "zone_3loa_m": 9.66, "wake_m": 4.83, "rule_ref": "ВФПС / ICCA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "Луч": {
        "code": "LCH", "loa_m": 4.23, "beam_m": 1.37, "sail_area_m2": 7.06, "mast_h_m": 4.95,
        "crew_cnt": 1, "twa_up": 42.0, "twa_dn": 150.0, "base_kts": 6.1, "max_wind_kts": 25.0,
        "zone_3loa_m": 12.69, "wake_m": 6.35, "rule_ref": "ВФПС / ILCA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "420": {
        "code": "420", "loa_m": 4.20, "beam_m": 1.63, "sail_area_m2": 10.25, "mast_h_m": 5.30,
        "crew_cnt": 2, "twa_up": 41.0, "twa_dn": 148.0, "base_kts": 6.6, "max_wind_kts": 25.0,
        "zone_3loa_m": 12.60, "wake_m": 6.30, "rule_ref": "ВФПС / Int.420 / Пр.42 WS",
        "source_doc": "ws_rule42_420_guide.json"
    },
    "49er": {
        "code": "49R", "loa_m": 4.99, "beam_m": 2.90, "sail_area_m2": 21.20, "mast_h_m": 7.20,
        "crew_cnt": 2, "twa_up": 38.0, "twa_dn": 142.0, "base_kts": 9.5, "max_wind_kts": 26.0,
        "zone_3loa_m": 14.97, "wake_m": 7.49, "rule_ref": "World Sailing / 49er / Пр.42",
        "source_doc": "ws_rule42_29er_guide.json"
    },
    "Микро": {
        "code": "MIC", "loa_m": 5.50, "beam_m": 2.45, "sail_area_m2": 18.50, "mast_h_m": 6.40,
        "crew_cnt": 3, "twa_up": 41.0, "twa_dn": 150.0, "base_kts": 6.9, "max_wind_kts": 28.0,
        "zone_3loa_m": 16.50, "wake_m": 8.25, "rule_ref": "ВФПС / IMCCA / ORC Club",
        "source_doc": "orc_ims_2026_rules.json"
    }
}

_SPECS_CACHE = None

def load_all_class_specs(force_reload: bool = False) -> dict:
    global _SPECS_CACHE
    if _SPECS_CACHE is not None and not force_reload:
        return _SPECS_CACHE
    specs = {k: dict(v) for k, v in DEFAULT_SPECS.items()}
    if os.path.isdir(RULES_DIR):
        for info in specs.values():
            info["doc_verified"] = os.path.exists(os.path.join(RULES_DIR, info["source_doc"]))
    os.makedirs(RULES_DIR, exist_ok=True)
    with open(SPECS_JSON, "w", encoding="utf-8") as f:
        json.dump(specs, f, ensure_ascii=False, indent=2)
    _SPECS_CACHE = specs
    return specs

def get_class_spec(boat_class: str) -> dict:
    specs = load_all_class_specs()
    return specs.get(boat_class) or specs["Оптимист"]
