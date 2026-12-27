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

def diagnose_row_symptoms(row: Dict) -> Dict:
    era = classify_row_era(row)
    findings = []
    avg_sog = row.get("avg_sog")
    avg_vmg = row.get("avg_vmg")
    avg_heel = row.get("avg_heel")
    heel_std = row.get("heel_std")
    avg_rudder = row.get("avg_rudder")
    avg_tack_loss_m = row.get("avg_tack_loss_m")
    if avg_sog and avg_vmg is not None:
        vmg_ratio = float(avg_vmg) / float(avg_sog)
        if vmg_ratio < 0.65:
            findings.append(["technique_or_current", f"low_vmg_ratio={vmg_ratio:.3f}"])
    if avg_heel and heel_std is not None and (float(heel_std) / max(1.0, abs(float(avg_heel)))) > 0.25:
        findings.append(["trim_or_gust", f"unstable_heel_cv={float(heel_std) / abs(float(avg_heel)):.2f}"])
    if avg_rudder is not None and abs(float(avg_rudder)) > 6.0:
        findings.append(["boat_balance", f"heavy_helm_deg={float(avg_rudder):.1f}"])
    if avg_tack_loss_m is not None and float(avg_tack_loss_m) > 3.0:
        findings.append(["maneuver_technique", f"high_tack_loss_m={float(avg_tack_loss_m):.1f}"])
    if era == "full_computed":
        if row.get("stamina_end_pct") is not None and float(row["stamina_end_pct"]) < 45.0:
            findings.append(["model_estimated_fatigue", f"stamina_end_pct={row['stamina_end_pct']}"])
        if row.get("sail_twist_deg") is not None and float(row["sail_twist_deg"]) > 15.0:
            findings.append(["model_estimated_depower", f"sail_twist_deg={row['sail_twist_deg']}"])
    return {
        "schema_era": era,
        "computed_cols_source": "none_legacy_null" if era == "legacy_partial" else "model_estimated",
        "findings": findings,
    }

def build_engineering_debrief_payload(rows: List[Dict]) -> Dict:
    tagged = [{**r, "_diag": diagnose_row_symptoms(r)} for r in rows]
    full_rows = [r for r in tagged if r["_diag"]["schema_era"] == "full_computed"]
    legacy_rows = [r for r in tagged if r["_diag"]["schema_era"] == "legacy_partial"]
    return {
        "counts": {"total": len(tagged), "full_computed": len(full_rows), "legacy_partial": len(legacy_rows)},
        "core_kinematics_rows": len(tagged),
        "physics_model_rows": len(full_rows),
        "debrief_rows": [{"id": r.get("id"), "race_num": r.get("race_num"), **r["_diag"]} for r in tagged],
    }
