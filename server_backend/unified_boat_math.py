import math
from typing import Optional

CLASS_LOA_M = {
    "оптимист": 2.31,
    "optimist": 2.31,
    "кадет": 3.22,
    "луч-мини": 4.00,
    "луч-радиал": 4.23,
    "луч": 4.23,
    "ilca": 4.23,
    "ilca 4": 4.23,
    "420": 4.20,
    "4720": 4.20,
    "470": 4.70,
    "29er": 4.40,
    "49er": 4.99,
    "финн": 4.50,
    "микро": 5.50,
    "sb20": 6.15,
    "mx700": 6.93,
}

def _wrap180(deg: float) -> float:
    return ((float(deg) + 540.0) % 360.0) - 180.0

def hull_speed_kts(boat_class: str) -> float:
    loa = CLASS_LOA_M.get(str(boat_class or "оптимист").strip().lower(), 2.31)
    return round(2.43 * math.sqrt(loa), 2)

def base_polar_kts(boat_class: str, tws_kts: float, abs_twa: float) -> float:
    vh = hull_speed_kts(boat_class)
    w_fac = min(1.18, max(0.28, float(tws_kts) / 11.5))
    a = abs(float(abs_twa))
    if a < 32.0:
        ang = 0.22
    elif a <= 52.0:
        ang = 0.78 + 0.14 * ((a - 32.0) / 20.0)
    elif a <= 115.0:
        ang = 0.92 + 0.12 * math.sin(math.pi * (a - 52.0) / 63.0)
    else:
        ang = 0.88 - 0.10 * ((a - 115.0) / 65.0)
    return round(vh * w_fac * ang, 2)

def classify_point_of_sail(twa_signed: float) -> str:
    a = abs(float(twa_signed))
    tack = "прав" if twa_signed >= 0 else "лев"
    if a < 30.0:
        return "Левентик"
    if a < 62.0:
        return f"Бейдевинд ({tack})"
    if a < 112.0:
        return f"Галфвинд ({tack})"
    if a < 158.0:
        return f"Бакштаг ({tack})"
    return f"Фордевинд ({tack})"

def detect_maneuver(prev_twa: Optional[float], cur_twa: float, sog_kts: float) -> str:
    if prev_twa is None:
        return "HOLD"
    p, c = float(prev_twa), float(cur_twa)
    if (p < 0 <= c) or (p > 0 >= c):
        avg_a = (abs(p) + abs(c)) * 0.5
        if avg_a < 95.0:
            return "TACK" if sog_kts >= 0.8 else "STALLED_TACK"
        return "GYBE"
    if abs(c) < 25.0 and sog_kts < 1.0:
        return "IN_IRONS"
    return "HOLD"

def evaluate_boat_step(boat_class: str, mode: str, state: dict, prev_state: Optional[dict] = None) -> dict:
    tws = float(state.get("tws") or 10.0)
    twd = float(state.get("twd") or 0.0)
    hdg = float(state.get("hdg") or 0.0)
    eta = float(state.get("eta_shadow") or 1.0)
    twa = _wrap180(hdg - twd)
    model_sog = round(base_polar_kts(boat_class, tws * eta, abs(twa)), 2)
    prev_scale = float((prev_state or {}).get("polar_scale") or 1.0)
    prev_twa = (prev_state or {}).get("twa")
    if str(mode).upper() == "SIM":
        eff_sog = round(model_sog * prev_scale, 2)
        scale = prev_scale
    else:
        obs_sog = float(state.get("sog") or 0.0)
        eff_sog = round(obs_sog, 2)
        if model_sog > 0.4 and obs_sog > 0.3:
            ratio = max(0.55, min(1.45, obs_sog / model_sog))
            scale = round(prev_scale + 0.22 * (ratio - prev_scale), 3)
        else:
            scale = prev_scale
    vmg = round(eff_sog * math.cos(math.radians(abs(twa))), 2)
    return {
        "mode": str(mode).upper(),
        "boat_class": boat_class,
        "twa": round(twa, 1),
        "model_sog": model_sog,
        "sog": eff_sog,
        "vmg": vmg,
        "polar_scale": scale,
        "course_pattern": classify_point_of_sail(twa),
        "maneuver": detect_maneuver(prev_twa, twa, eff_sog),
    }
