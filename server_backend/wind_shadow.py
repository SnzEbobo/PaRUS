import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

@dataclass(frozen=True)
class BoatClassParams:
    name: str; hull_length_m: float; mast_height_m: float; sail_area_m2: float
    w0_factor: float; tau_upwind_bl: float; tau_downwind_bl: float
    max_len_upwind_bl: float; max_len_downwind_bl: float
    spread_upwind: float; spread_downwind: float
    deficit_upwind: float; deficit_downwind: float; max_backwind_deg: float

CLASS_LIBRARY: Dict[str, BoatClassParams] = {
    "optimist": BoatClassParams("Optimist", 2.30, 2.35, 3.50, 0.38, 3.2, 5.0, 7.0, 11.0, 0.15, 0.22, 0.37, 0.45, 7.5),
    "420": BoatClassParams("420", 4.20, 6.26, 10.25, 0.36, 3.6, 5.6, 8.0, 12.0, 0.14, 0.21, 0.40, 0.48, 9.0),
    "2.4mr": BoatClassParams("2.4mR", 4.15, 5.15, 7.50, 0.34, 3.4, 5.2, 7.5, 11.5, 0.13, 0.20, 0.39, 0.46, 8.5),
    "49er": BoatClassParams("49er", 4.99, 8.50, 21.20, 0.35, 4.2, 6.5, 9.5, 14.0, 0.13, 0.19, 0.43, 0.52, 10.5),
}

@dataclass
class BoatState:
    boat_id: str; boat_class: str; x: float; y: float; vx: float; vy: float; tack: int

def evaluate_wind_shadow(target: BoatState, fleet: List[BoatState], true_wind_vec: Tuple[float, float], combine_mode: str = "rss") -> Tuple[Tuple[float, float], float, float]:
    wt_x, wt_y = true_wind_vec
    wt_speed = math.hypot(wt_x, wt_y)
    if wt_speed < 1e-6: return (0.0, 0.0), 1.0, 0.0
    tp = CLASS_LIBRARY.get(target.boat_class.lower(), CLASS_LIBRARY["optimist"])
    deficits, eta_prod, defl_rad = [], 1.0, 0.0
    for o in fleet:
        if o.boat_id == target.boat_id: continue
        p = CLASS_LIBRARY.get(o.boat_class.lower(), CLASS_LIBRARY["optimist"])
        va_x, va_y = wt_x - o.vx, wt_y - o.vy
        va_s = math.hypot(va_x, va_y)
        if va_s < 1e-6: continue
        ew_x, ew_y = va_x / va_s, va_y / va_s
        rx, ry = target.x - o.x, target.y - o.y
        d, ys = rx * ew_x + ry * ew_y, -rx * ew_y + ry * ew_x
        bs = math.hypot(o.vx, o.vy)
        dm = 0.5 * (max(-1.0, min(1.0, (o.vx * wt_x + o.vy * wt_y) / (bs * wt_speed))) + 1.0) if bs > 1e-3 else 0.5
        sc = 0.5 * (p.hull_length_m + math.sqrt(p.sail_area_m2))
        if d <= 0.0 or d > sc * (p.max_len_upwind_bl * (1.0 - dm) + p.max_len_downwind_bl * dm): continue
        sigma = p.w0_factor * math.sqrt(p.sail_area_m2) + (p.spread_upwind * (1.0 - dm) + p.spread_downwind * dm) * d
        if abs(ys) > 3.0 * sigma: continue
        tau = sc * (p.tau_upwind_bl * (1.0 - dm) + p.tau_downwind_bl * dm)
        ho = min(1.0, p.mast_height_m / tp.mast_height_m)
        df = ho * (p.deficit_upwind * (1.0 - dm) + p.deficit_downwind * dm) * math.exp(-d / tau) * math.exp(-(ys * ys) / (2.0 * sigma * sigma))
        deficits.append(df); eta_prod *= max(0.05, 1.0 - df)
        ls = -1.0 if o.tack >= 0 else 1.0
        defl_rad += math.radians(p.max_backwind_deg) * (1.0 - dm) * ho * math.exp(-d / (0.75 * tau)) * math.exp(-((ys - ls * 0.45 * sigma) ** 2) / (2.0 * sigma * sigma)) * ls
    if not deficits: return (wt_x, wt_y), 1.0, 0.0
    eta = (1.0 - min(0.65, math.sqrt(sum(v * v for v in deficits)))) if combine_mode == "rss" else max(0.35, eta_prod)
    dr = max(math.radians(-15.0), min(math.radians(15.0), defl_rad))
    c, s = math.cos(dr), math.sin(dr)
    return (wt_x * eta * c - wt_y * eta * s, wt_x * eta * s + wt_y * eta * c), eta, math.degrees(dr)
