import json
import math
from typing import Dict, List, Sequence

LEGACY_NULL_COLS = (
    "max_sog",
    "tacks_count",
    "avg_hr",
    "max_hr",
    "avg_power_w",
    "stamina_end_pct",
    "pumping_count",
    "sail_camber_pct",
    "sail_twist_deg",
)


def classify_row_era(row: Dict) -> str:
    if all(row.get(col) is None for col in LEGACY_NULL_COLS):
        return "legacy_partial"
    return "full_computed"


def bin_average_track(values: Sequence[float], bins: int = 25) -> List[float]:
    arr = [float(v) for v in values if v is not None]
    if not arr:
        return []
    n = len(arr)
    out = []
    for i in range(bins):
        lo = (i * n) // bins
        hi = ((i + 1) * n) // bins
        chunk = arr[lo:hi] if hi > lo else [arr[min(lo, n - 1)]]
        out.append(round(sum(chunk) / len(chunk), 1))
    return out


def awa_corrected_for_heel(awa_meas_deg: float, heel_deg: float) -> float:
    sign = -1.0 if awa_meas_deg < 0 else 1.0
    a = abs(float(awa_meas_deg))
    cos_h = max(0.25, math.cos(math.radians(abs(float(heel_deg)))))
    if abs(a - 90.0) < 0.05:
        return sign * 90.0
    corr = math.degrees(math.atan(math.tan(math.radians(a)) / cos_h))
    if a > 90.0 and corr < 0:
        corr += 180.0
    return round(sign * corr, 2)


def leeway_and_stw(v_meas_kts: float, heel_deg: float, k_factor: float = 12.0) -> Dict[str, float]:
    v = max(0.35, float(v_meas_kts))
    lam = max(-18.0, min(18.0, (float(k_factor) * float(heel_deg)) / (v * v)))
    rad = math.radians(lam)
    stw = v / max(0.5, math.cos(rad))
    return {"leeway_deg": round(lam, 2), "stw_kts": round(stw, 3), "v_lat_kts": round(stw * math.sin(rad), 3)}


def solve_true_wind(aws_kts: float, awa_deg: float, stw_kts: float, downwind_factor: float = 0.88) -> Dict[str, float]:
    a_abs = abs(float(awa_deg))
    a_rad = math.radians(a_abs)
    tws_sq = max(0.0, aws_kts * aws_kts + stw_kts * stw_kts - 2.0 * aws_kts * stw_kts * math.cos(a_rad))
    tws = math.sqrt(tws_sq)
    if tws < 0.05 or stw_kts < 0.05:
        twa = a_abs
    else:
        cos_val = max(-1.0, min(1.0, (stw_kts * stw_kts + tws_sq - aws_kts * aws_kts) / (2.0 * stw_kts * tws)))
        twa = 180.0 - math.degrees(math.acos(cos_val))
    if twa > 110.0:
        tws *= float(downwind_factor)
    return {"tws_kts": round(tws, 2), "twa_deg": round(-twa if awa_deg < 0 else twa, 2)}


def vmg_and_vmc(stw_kts: float, twa_deg: float, leeway_deg: float, sog_kts: float, cog_deg: float, btw_deg: float) -> Dict[str, float]:
    vmg = stw_kts * math.cos(math.radians(abs(twa_deg) - abs(leeway_deg)))
    vmc = sog_kts * math.cos(math.radians(btw_deg - cog_deg))
    return {"vmg_kts": round(vmg, 3), "vmc_kts": round(vmc, 3)}


def diagnose_symptoms(stw_pct: float, twa_delta_deg: float, vmg_pct: float, vmc_pct: float) -> str:
    if stw_pct > 100.0 and vmg_pct < 98.0 and twa_delta_deg > 1.5:
        return "Техника рулевого: слишком полно (footing) — скорость растёт, но проекция VMG падает"
    if twa_delta_deg < -1.5 and stw_pct < 97.0 and vmg_pct < 97.0:
        return "Техника рулевого: перекручивание вверх (pinching) — срыв потока и рост дрейфа"
    if stw_pct < 97.0 and abs(twa_delta_deg) <= 1.5:
        return "Лодка / настройка парусов: недобор BSP% на обоих галсах — сверить штаг, ванты и прогиб мачты"
    if vmg_pct >= 98.0 and vmc_pct < 95.0:
        return "Тактика / течение: VMG по воде в норме, но падает VMC к знаку — проверить снос течением и лейлайн"
    return "Ход вдоль касательной поляры в рабочем коридоре"
