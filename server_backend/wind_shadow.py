import math
from dataclasses import dataclass
from typing import Any, Iterable

CLASS_RIG_SCALE = {
    "оптимист": (2.31, 0.72),
    "кадет": (3.22, 0.85),
    "луч-мини": (4.00, 0.90),
    "луч-радиал": (4.23, 0.96),
    "луч": (4.23, 1.00),
    "ilca": (4.23, 1.00),
    "420": (4.20, 1.08),
    "4720": (4.20, 1.08),
    "470": (4.70, 1.24),
}

@dataclass
class ShadowBoat:
    cid: str = ""
    lat: float = 0.0
    lon: float = 0.0
    hdg: float = 0.0
    sog_kts: float = 0.0
    boat_class: str = "Оптимист"

def _get(obj: Any, *keys: str, default: Any = 0.0) -> Any:
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] is not None:
                return obj[k]
        return default
    for k in keys:
        if hasattr(obj, k) and getattr(obj, k) is not None:
            return getattr(obj, k)
    return default

def apparent_wind_from_deg(twd_deg: float, tws_kts: float, hdg_deg: float, sog_kts: float) -> tuple[float, float]:
    twd = math.radians(float(twd_deg))
    hdg = math.radians(float(hdg_deg))
    wx = -float(tws_kts) * math.sin(twd)
    wy = -float(tws_kts) * math.cos(twd)
    bx = float(sog_kts) * math.sin(hdg)
    by = float(sog_kts) * math.cos(hdg)
    ax, ay = wx - bx, wy - by
    aws = math.hypot(ax, ay)
    awd_from = (math.degrees(math.atan2(-ax, -ay)) + 360.0) % 360.0
    return round(awd_from, 1), round(aws, 2)

def evaluate_wind_shadow(boats: Iterable[Any], twd_deg: float = 0.0, tws_kts: float = 10.0) -> dict[str, dict]:
    raw = list(boats or [])
    if not raw:
        return {}
    items = [
        ShadowBoat(
            cid=str(_get(b, "cid", "client_id", "id", "sail", "sail_number", default=f"b{i}")),
            lat=float(_get(b, "lat", default=0.0)),
            lon=float(_get(b, "lon", default=0.0)),
            hdg=float(_get(b, "hdg", "cog", "heading", default=0.0)),
            sog_kts=float(_get(b, "sog_kts", "sog", default=0.0)),
            boat_class=str(_get(b, "boat_class", default="Оптимист")),
        )
        for i, b in enumerate(raw)
    ]
    lat0 = sum(b.lat for b in items) / len(items)
    cos_lat = max(0.2, math.cos(math.radians(lat0)))
    tan_half = math.tan(math.radians(14.0))
    xy = {b.cid: ((b.lon - items[0].lon) * 111320.0 * cos_lat, (b.lat - items[0].lat) * 111132.0) for b in items}
    out: dict[str, dict] = {}
    for target in items:
        tx, ty = xy[target.cid]
        eta = 1.0
        for src in items:
            if src.cid == target.cid:
                continue
            loa, rig_amp = CLASS_RIG_SCALE.get(src.boat_class.strip().lower(), (2.31, 0.72))
            awd_from, _ = apparent_wind_from_deg(twd_deg, tws_kts, src.hdg, src.sog_kts)
            twa = abs(((src.hdg - float(twd_deg) + 540.0) % 360.0) - 180.0)
            cone_len_m = (7.0 + 2.0 * min(1.0, max(0.0, (twa - 45.0) / 135.0))) * loa
            down_rad = math.radians((awd_from + 180.0) % 360.0)
            ux, uy = math.sin(down_rad), math.cos(down_rad)
            sx, sy = xy[src.cid]
            dx, dy = tx - sx, ty - sy
            along = dx * ux + dy * uy
            if along <= 0.4 * loa or along > cone_len_m:
                continue
            cross = abs(dx * (-uy) + dy * ux)
            half_w = max(0.6 * loa, along * tan_half)
            if cross > half_w:
                continue
            decay = math.exp(-along / (0.55 * cone_len_m))
            lat_fade = math.exp(-0.5 * (cross / (0.52 * half_w)) ** 2)
            eta *= (1.0 - min(0.32, 0.24 * rig_amp * decay * lat_fade))
        eta = round(max(0.65, eta), 3)
        out[target.cid] = {"eta_shadow": eta, "factor": eta, "tws_eff": round(float(tws_kts) * eta, 2)}
    return out
