import json, math, time
from pathlib import Path
from typing import Dict

SKILL_PATH = Path("rules_base/athlete_skill_state_v1.json")
DEFAULT_SKILLS = {
    "hike_efficiency": 0.72,
    "tack_precision": 0.70,
    "gust_trim": 0.68,
    "wind_phase_iq": 0.66,
    "fatigue_resistance": 0.70,
    "history": [],
}

def load_skills() -> Dict:
    if SKILL_PATH.is_file():
        return json.loads(SKILL_PATH.read_text(encoding="utf-8-sig"))
    return {}

def get_athlete_skills(sail_number: str) -> Dict:
    db = load_skills()
    return dict(db.get(sail_number) or DEFAULT_SKILLS)

def compute_physics_race_fields(
    sail_number: str,
    crew_mass_kg: float,
    hull_mass_kg: float,
    sail_area_m2: float,
    tws_kts: float,
    gust_pct: float,
    shift_deg: float,
    avg_sog: float,
    avg_heel: float,
    water_state: str = "normal",
    race_minutes: float = 35.0,
) -> Dict:
    sk = get_athlete_skills(sail_number)
    total_mass = max(40.0, hull_mass_kg + crew_mass_kg)
    tws_ms = tws_kts * 0.5144
    peak_tws_ms = tws_ms * (1.0 + max(0.0, gust_pct) / 100.0)
    q_dyn = 0.5 * 1.225 * (peak_tws_ms ** 2)
    heel_rad = math.radians(max(2.0, abs(avg_heel)))
    aero_moment_nm = q_dyn * sail_area_m2 * 1.85 * math.cos(heel_rad)
    righting_cap_nm = (hull_mass_kg * 0.28 + crew_mass_kg * 0.72) * 9.81
    load_ratio = min(1.6, aero_moment_nm / max(40.0, righting_cap_nm))

    light_depower = max(0.0, load_ratio - 0.85) * (1.15 - 0.35 * sk["gust_trim"])
    wave_draft = 1.4 if water_state == "wavy" else (-0.6 if water_state == "smooth" else 0.0)
    sail_camber_pct = round(max(6.5, min(14.0, 11.2 - 3.2 * light_depower + wave_draft)), 1)
    sail_twist_deg = round(max(6.0, min(22.0, 8.5 + 8.5 * light_depower + (2.0 if water_state == "wavy" else 0.0))), 1)

    gust_gain = 1.0 + 0.42 * (gust_pct / 100.0) * (0.7 + 0.3 * sk["gust_trim"])
    heel_penalty = max(0.84, 1.0 - max(0.0, abs(avg_heel) - 12.0) * 0.015)
    max_sog = round(max(avg_sog, avg_sog * gust_gain * heel_penalty), 2)

    wave_tack_factor = 0.82 if water_state == "wavy" else 1.0
    tacks_count = max(4, int(round((race_minutes / 3.2) * (0.75 + abs(shift_deg) / 14.0) * wave_tack_factor)))

    avg_power_w = round(max(18.0, min(260.0, crew_mass_kg * (1.15 + 1.55 * load_ratio) * (1.12 - 0.18 * sk["hike_efficiency"]))), 1)
    w_per_kg = avg_power_w / max(18.0, crew_mass_kg)
    avg_hr = int(round(max(105, min(192, 98 + 22.0 * w_per_kg + 0.45 * tacks_count))))
    max_hr = int(round(min(204, avg_hr + 12 + 0.28 * gust_pct + (6 if water_state == "wavy" else 0))))

    drain = (race_minutes * 0.58 * max(0.6, w_per_kg / 2.2) + tacks_count * 0.85) * (1.22 - 0.38 * sk["fatigue_resistance"])
    stamina_end_pct = round(max(18.0, min(98.0, 100.0 - drain)), 1)
    pumping_count = int(round(max(0.0, (stamina_end_pct / 100.0) * (tacks_count * 0.6 + (4.0 if water_state == "wavy" else 1.0)) * (1.1 - 0.5 * sk["gust_trim"]))))

    return {
        "max_sog": max_sog,
        "tacks_count": tacks_count,
        "avg_hr": avg_hr,
        "max_hr": max_hr,
        "avg_power_w": avg_power_w,
        "stamina_end_pct": stamina_end_pct,
        "pumping_count": pumping_count,
        "sail_camber_pct": sail_camber_pct,
        "sail_twist_deg": sail_twist_deg,
    }

def apply_debrief_feedback(sail_number: str, debrief: Dict) -> Dict:
    db = load_skills()
    cur = dict(db.get(sail_number) or DEFAULT_SKILLS)
    hist = list(cur.get("history") or [])
    risks = debrief.get("risks") or []
    deltas = {}
    for r in risks:
        m = str(r.get("metric") or "")
        if m == "rudder":
            cur["tack_precision"] = round(min(1.0, cur["tack_precision"] + 0.015), 3)
            deltas["tack_precision"] = "+0.015 (из дебрифа rudder)"
        elif m == "wind_shadow" or m == "shift_deg":
            cur["wind_phase_iq"] = round(min(1.0, cur["wind_phase_iq"] + 0.015), 3)
            deltas["wind_phase_iq"] = f"+0.015 (из дебрифа {m})"
        elif m == "SOG vs STW":
            cur["gust_trim"] = round(min(1.0, cur["gust_trim"] + 0.012), 3)
            deltas["gust_trim"] = "+0.012 (из дебрифа SOG/STW)"
    if not risks:
        cur["hike_efficiency"] = round(min(1.0, cur["hike_efficiency"] + 0.01), 3)
        cur["fatigue_resistance"] = round(min(1.0, cur["fatigue_resistance"] + 0.01), 3)
        deltas["hike_efficiency"] = "+0.010 (чистый проход)"
    hist.append({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "deltas": deltas})
    cur["history"] = hist[-30:]
    db[sail_number] = cur
    SKILL_PATH.parent.mkdir(parents=True, exist_ok=True)
    SKILL_PATH.write_text(json.dumps(db, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return cur
