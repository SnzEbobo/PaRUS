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

KTS_TO_MS = 0.5144
DEFAULT_RACE_SECONDS = 2100.0

def cohort_key(row: Dict) -> tuple:
    return (row.get("race_num"), row.get("water_state") or "unknown")

def percentile_rank(value, peer_values: List[float]):
    if value is None or not peer_values:
        return None
    v_f = float(value)
    below = sum(1 for v in peer_values if v < v_f)
    equal = sum(1 for v in peer_values if v == v_f)
    return round(100.0 * (below + 0.5 * equal) / len(peer_values), 1)

def median_or_none(values: List[float]):
    if not values:
        return None
    ordered = sorted(values)
    mid = len(ordered) // 2
    if len(ordered) % 2 == 1:
        return float(ordered[mid])
    return 0.5 * (ordered[mid - 1] + ordered[mid])

def diagnose_cohort_row(row: Dict, fleet_rows: List[Dict], race_minutes: float = 35.0) -> Dict:
    era = classify_row_era(row)
    key = cohort_key(row)
    peers = [r for r in fleet_rows if cohort_key(r) == key]
    race_seconds = race_minutes * 60.0 if race_minutes > 0 else DEFAULT_RACE_SECONDS
    peer_vmg = [float(r["avg_vmg"]) for r in peers if r.get("avg_vmg") is not None]
    peer_tack_loss = [float(r["avg_tack_loss_m"]) for r in peers if r.get("avg_tack_loss_m") is not None]
    peer_tacks = [float(r["tacks_count"]) for r in peers if classify_row_era(r) == "full_computed" and r.get("tacks_count") is not None]
    vmg_pct = percentile_rank(row.get("avg_vmg"), peer_vmg)
    raw_tack_pct = percentile_rank(row.get("avg_tack_loss_m"), peer_tack_loss)
    tack_clean_pct = None if raw_tack_pct is None else round(100.0 - raw_tack_pct, 1)
    vmg_ref = median_or_none(peer_vmg)
    vmg_delta_m = round((float(row["avg_vmg"]) - vmg_ref) * KTS_TO_MS * race_seconds, 1) if (row.get("avg_vmg") is not None and vmg_ref is not None) else None
    tack_loss_ref = median_or_none(peer_tack_loss)
    tacks_used = row.get("tacks_count") if era == "full_computed" else median_or_none(peer_tacks)
    tack_loss_source = "row_tacks_count" if (era == "full_computed" and row.get("tacks_count") is not None) else "fleet_median_tacks"
    tack_delta_m = round((tack_loss_ref - float(row["avg_tack_loss_m"])) * float(tacks_used), 1) if (row.get("avg_tack_loss_m") is not None and tack_loss_ref is not None and tacks_used is not None) else None
    findings = []
    if vmg_pct is not None and vmg_pct < 25.0:
        findings.append(["fleet_vmg_lag", f"p={vmg_pct}, delta_m={vmg_delta_m}"])
    if tack_clean_pct is not None and tack_clean_pct < 25.0:
        findings.append(["fleet_tack_loss_lag", f"p={tack_clean_pct}, delta_m={tack_delta_m}"])
    if era == "full_computed" and row.get("sail_twist_deg") is not None and float(row["sail_twist_deg"]) > 15.0:
        findings.append(["model_estimated_high_twist", f"sail_twist_deg={row['sail_twist_deg']}"])
    return {
        "schema_era": era,
        "cohort": {"race_num": key[0], "water_state": key[1], "cohort_n": len(peers)},
        "fleet_percentiles": {"avg_vmg_pct": vmg_pct, "tack_clean_pct": tack_clean_pct},
        "distance_impact_m": {"vmg_vs_median_m": vmg_delta_m, "tack_vs_median_m": tack_delta_m, "tack_loss_source": tack_loss_source},
        "computed_cols_source": "none_legacy_null" if era == "legacy_partial" else "model_estimated",
        "findings": findings,
    }


import hashlib
import sqlite3
from pathlib import Path

PHYSICS_MODEL_VERSION = "v5.2_hiking_arms"
VENUE_TYPES = ("inland_lake", "reservoir", "coastal_tidal")

def short_canon_hash(obj) -> str:
    raw = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]

def compute_model_hashes(class_key: str = "optimist") -> Dict[str, str]:
    cs_p = Path("rules_base/class_specs_v5.json")
    cs = json.loads(cs_p.read_text(encoding="utf-8-sig")) if cs_p.is_file() else {}
    pair = {"class": (cs.get("classes") or {}).get(class_key, {}), "hiking": cs.get("hiking_arm_profiles") or {}}
    sk_p = Path("rules_base/athlete_skill_state_v1.json")
    sk = json.loads(sk_p.read_text(encoding="utf-8-sig")) if sk_p.is_file() else {}
    return {"physics_model_version": PHYSICS_MODEL_VERSION, "spec_hash": short_canon_hash(pair), "skill_state_hash": short_canon_hash(sk)}

def detect_penalty_turns(hdg_series: Sequence[float]) -> Dict[str, int]:
    if len(hdg_series) < 3:
        return {"penalty_turns": 0, "turns_360": 0, "turns_720": 0}
    acc, t360, t720 = 0.0, 0, 0
    for a, b in zip(hdg_series, hdg_series[1:]):
        diff = ((float(b) - float(a) + 540.0) % 360.0) - 180.0
        if acc != 0.0 and (diff * acc < -15.0):
            acc = 0.0
        acc += diff
        mag = abs(acc)
        if 640.0 <= mag <= 800.0:
            t720 += 1
            acc = 0.0
        elif 310.0 <= mag <= 420.0:
            t360 += 1
            acc = 0.0
    return {"penalty_turns": t360 + 2 * t720, "turns_360": t360, "turns_720": t720}

def tack_break_even_shift_deg(avg_tack_loss_m: float, leg_length_m: float = 400.0) -> float:
    ratio = max(0.0, min(0.99, float(avg_tack_loss_m) / max(10.0, float(leg_length_m))))
    return round(math.degrees(math.asin(ratio)), 2)

def compute_dq_score(row: Dict) -> float:
    score = 1.0
    sog = row.get("avg_sog")
    vmg = row.get("avg_vmg")
    heel = row.get("avg_heel")
    rud = row.get("avg_rudder")
    if sog is None or float(sog) <= 0.0:
        score -= 0.45
    elif vmg is not None and float(vmg) > float(sog) * 1.02:
        score -= 0.35
    if heel is not None and abs(float(heel)) > 45.0:
        score -= 0.25
    if rud is not None and abs(float(rud)) > 35.0:
        score -= 0.20
    if row.get("compact_track_json") in (None, "", "[]"):
        score -= 0.15
    return round(max(0.0, min(1.0, score)), 3)

def upsert_telemetry_meta(db_path: str, log_id: int, meta: Dict) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE IF NOT EXISTS coach_telemetry_meta (log_id INTEGER PRIMARY KEY, physics_model_version TEXT, spec_hash TEXT, skill_state_hash TEXT, venue_type TEXT, dq_score REAL, meta_json TEXT)")
    conn.execute(
        "INSERT OR REPLACE INTO coach_telemetry_meta (log_id, physics_model_version, spec_hash, skill_state_hash, venue_type, dq_score, meta_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (int(log_id), str(meta.get("physics_model_version") or PHYSICS_MODEL_VERSION), str(meta.get("spec_hash") or ""), str(meta.get("skill_state_hash") or ""), str(meta.get("venue_type") or "inland_lake"), float(meta.get("dq_score") or 0.0), json.dumps(meta, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()
