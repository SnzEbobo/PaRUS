import json
import os

RULES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "rules_base"))
SPECS_JSON = os.path.join(RULES_DIR, "class_specs_v5.json")

DEFAULT_SPECS = {
    "Оптимист": {
        "code": "OPT",
        "loa_m": 2.31,
        "beam_m": 1.13,
        "sail_area_m2": 3.5,
        "mast_h_m": 2.35,
        "crew_cnt": 1,
        "twa_up": 45.0,
        "twa_dn": 155.0,
        "base_kts": 4.6,
        "max_wind_kts": 22.0,
        "zone_3loa_m": 6.93,
        "wake_m": 3.47,
        "rule_ref": "ВФПС / IODA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "Кадет": {
        "code": "CAD",
        "loa_m": 3.22,
        "beam_m": 1.38,
        "sail_area_m2": 5.16,
        "mast_h_m": 3.85,
        "crew_cnt": 2,
        "twa_up": 43.0,
        "twa_dn": 152.0,
        "base_kts": 5.4,
        "max_wind_kts": 24.0,
        "zone_3loa_m": 9.66,
        "wake_m": 4.83,
        "rule_ref": "ВФПС / ICCA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "Луч": {
        "code": "LCH",
        "loa_m": 4.23,
        "beam_m": 1.37,
        "sail_area_m2": 7.06,
        "mast_h_m": 4.95,
        "crew_cnt": 1,
        "twa_up": 42.0,
        "twa_dn": 150.0,
        "base_kts": 6.1,
        "max_wind_kts": 25.0,
        "zone_3loa_m": 12.69,
        "wake_m": 6.35,
        "rule_ref": "ВФПС / ILCA / ППГ-25 Пр.18",
        "source_doc": "vfps_class_recognition.json"
    },
    "420": {
        "code": "420",
        "loa_m": 4.2,
        "beam_m": 1.63,
        "sail_area_m2": 10.25,
        "mast_h_m": 5.3,
        "crew_cnt": 2,
        "twa_up": 41.0,
        "twa_dn": 148.0,
        "base_kts": 6.6,
        "max_wind_kts": 25.0,
        "zone_3loa_m": 12.6,
        "wake_m": 6.3,
        "rule_ref": "ВФПС / Int.420 / Пр.42 WS",
        "source_doc": "ws_rule42_420_guide.json"
    },
    "49er": {
        "code": "49R",
        "loa_m": 4.99,
        "beam_m": 2.9,
        "sail_area_m2": 21.2,
        "mast_h_m": 7.2,
        "crew_cnt": 2,
        "twa_up": 38.0,
        "twa_dn": 142.0,
        "base_kts": 9.5,
        "max_wind_kts": 26.0,
        "zone_3loa_m": 14.97,
        "wake_m": 7.49,
        "rule_ref": "World Sailing / 49er / Пр.42",
        "source_doc": "ws_rule42_29er_guide.json"
    },
    "Микро": {
        "code": "MIC",
        "loa_m": 5.5,
        "beam_m": 2.45,
        "sail_area_m2": 18.5,
        "mast_h_m": 6.4,
        "crew_cnt": 3,
        "twa_up": 41.0,
        "twa_dn": 150.0,
        "base_kts": 6.9,
        "max_wind_kts": 28.0,
        "zone_3loa_m": 16.5,
        "wake_m": 8.25,
        "rule_ref": "ВФПС / IMCCA / ORC Club",
        "source_doc": "orc_ims_2026_rules.json"
    },
    "optimist": {
        "label": "Optimist (IODA)",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 35.0,
        "weight_basis": "min_hull_mass",
        "loa_m": 2.36,
        "beam_m": 1.12,
        "sail_area_m2": 3.5,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            20.0,
            50.0
        ]
    },
    "zoom8": {
        "label": "Zoom 8",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 44.0,
        "weight_basis": "nominal_hull_mass",
        "loa_m": 2.65,
        "beam_m": 1.45,
        "sail_area_m2": 4.9,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            35.0,
            65.0
        ]
    },
    "cadet": {
        "label": "International Cadet",
        "region_scope": "ru_and_international",
        "crew_count": 2,
        "hull_mass_kg": 54.0,
        "weight_basis": "min_hull_mass_rule_D_10_1",
        "loa_m": 3.22,
        "beam_m": 1.27,
        "sail_area_m2": 5.16,
        "mainsail_m2": 3.9,
        "jib_m2": 1.26,
        "downwind_extra_m2": 4.25,
        "crew_mass_range_kg": [
            60.0,
            105.0
        ]
    },
    "luch_mini": {
        "label": "Луч Мини",
        "region_scope": "ru_national",
        "crew_count": 1,
        "hull_mass_kg": 60.0,
        "weight_basis": "nominal_hull_mass",
        "loa_m": 4.2,
        "beam_m": 1.37,
        "sail_area_m2": 5.2,
        "sail_area_variants_m2": [
            4.7,
            5.2
        ],
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            38.0,
            58.0
        ]
    },
    "luch_radial": {
        "label": "Луч Радиал",
        "region_scope": "ru_national",
        "crew_count": 1,
        "hull_mass_kg": 60.0,
        "weight_basis": "nominal_hull_mass",
        "loa_m": 4.2,
        "beam_m": 1.37,
        "sail_area_m2": 5.76,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            55.0,
            75.0
        ]
    },
    "luch_standard": {
        "label": "Луч Стандарт",
        "region_scope": "ru_national",
        "crew_count": 1,
        "hull_mass_kg": 60.0,
        "weight_basis": "nominal_hull_mass",
        "loa_m": 4.2,
        "beam_m": 1.37,
        "sail_area_m2": 7.06,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            72.0,
            95.0
        ]
    },
    "ilca_4": {
        "label": "ILCA 4",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 59.0,
        "weight_basis": "shared_ilca_hull_nominal",
        "loa_m": 4.2,
        "beam_m": 1.39,
        "sail_area_m2": 4.7,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            35.0,
            65.0
        ]
    },
    "ilca_6": {
        "label": "ILCA 6",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 59.0,
        "weight_basis": "shared_ilca_hull_nominal",
        "loa_m": 4.2,
        "beam_m": 1.39,
        "sail_area_m2": 5.76,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            55.0,
            75.0
        ]
    },
    "ilca_7": {
        "label": "ILCA 7",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 59.0,
        "weight_basis": "shared_ilca_hull_nominal",
        "loa_m": 4.2,
        "beam_m": 1.39,
        "sail_area_m2": 7.06,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            75.0,
            95.0
        ]
    },
    "finn": {
        "label": "International Finn",
        "region_scope": "ru_and_international",
        "crew_count": 1,
        "hull_mass_kg": 116.0,
        "weight_basis": "min_hull_and_centreboard_dry",
        "loa_m": 4.5,
        "beam_m": 1.51,
        "sail_area_m2": 10.0,
        "downwind_extra_m2": 0.0,
        "crew_mass_range_kg": [
            85.0,
            110.0
        ]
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
    if not os.path.exists(SPECS_JSON):
        with open(SPECS_JSON, "w", encoding="utf-8") as f:
            json.dump(specs, f, ensure_ascii=False, indent=2)
    _SPECS_CACHE = specs
    return specs

def get_class_spec(boat_class: str) -> dict:
    specs = load_all_class_specs()
    return specs.get(boat_class) or specs["Оптимист"]
