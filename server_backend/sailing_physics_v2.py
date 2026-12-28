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

def tack_break_even_shift_deg(avg_tack_loss_m: float, leg_length_m: float = 400.0, beat_angle_deg: float = 44.8) -> float:
    sin_b = max(0.35, math.sin(math.radians(float(beat_angle_deg))))
    ratio = max(0.0, min(0.99, float(avg_tack_loss_m) / (max(10.0, float(leg_length_m)) * sin_b)))
    return round(math.degrees(math.asin(ratio)), 2)

def compute_dq_score(row: Dict) -> float:
    return compute_dq_with_flags(row)[0]

def upsert_telemetry_meta(db_path: str, log_id: int, meta: Dict) -> None:
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE IF NOT EXISTS coach_telemetry_meta (log_id INTEGER PRIMARY KEY, physics_model_version TEXT, spec_hash TEXT, skill_state_hash TEXT, venue_type TEXT, dq_score REAL, meta_json TEXT)")
    conn.execute(
        "INSERT OR REPLACE INTO coach_telemetry_meta (log_id, physics_model_version, spec_hash, skill_state_hash, venue_type, dq_score, meta_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (int(log_id), str(meta.get("physics_model_version") or PHYSICS_MODEL_VERSION), str(meta.get("spec_hash") or ""), str(meta.get("skill_state_hash") or ""), str(meta.get("venue_type") or "inland_lake"), float(meta.get("dq_score") or 0.0), json.dumps(meta, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()

DRILL_RULES = {
    "fleet_vmg_lag": {
        "source_type": "measured", "priority": 1, "loss_metric": "vmg_vs_median_m",
        "conditions": "smooth или normal, wind_shadow = 0",
        "drill": "Парный ход с кроликом (2x3 мин со сменой лодок) + 2 мин остро / 2 мин полно",
        "duration_min": 12, "coach_focus": "Отделить скорость корпуса/паруса от угла и работы весом",
        "pass_criteria": "avg_vmg_pct >= 50 и vmg_vs_median_m >= 0.0",
    },
    "technique_or_current": {
        "source_type": "measured", "priority": 2, "loss_metric": "vmg_vs_median_m",
        "conditions": "любой режим воды, видимый береговой створ",
        "drill": "Лавировка 4 мин по колдунчикам со сверкой сноса по береговому створу",
        "duration_min": 10, "coach_focus": "Удержать оптимальную проекцию курса без зажима и уваливания",
        "pass_criteria": "avg_vmg / avg_sog >= 0.70",
    },
    "trim_or_gust": {
        "source_type": "measured", "priority": 2, "loss_metric": "vmg_vs_median_m",
        "conditions": "gust_pct >= 15%, чистый воздух",
        "drill": "Стакан воды: упреждение порыва шкотом и открениванием за 1-2 с до руля",
        "duration_min": 10, "coach_focus": "Переводить порыв в ускорение корпуса, а не в боковой навал",
        "pass_criteria": "heel_std / abs(avg_heel) <= 0.20",
    },
    "boat_balance": {
        "source_type": "measured", "priority": 2, "loss_metric": "vmg_vs_median_m",
        "conditions": "smooth или normal",
        "drill": "Два пальца на удлинителе: снятие лишнего приведения весом и гротом",
        "duration_min": 10, "coach_focus": "Убрать торможение пером руля на прямых участках",
        "pass_criteria": "2.0 <= abs(avg_rudder) <= 4.0 и dq_score >= 0.80",
    },
    "maneuver_technique": {
        "source_type": "measured", "priority": 1, "loss_metric": "tack_vs_median_m",
        "conditions": "normal, свободная вода без трафика",
        "drill": "Серия 8-10 оверштагов по свистку с паузой 30 с и контролем выхода",
        "duration_min": 12, "coach_focus": "Плавный перенос веса и быстрый возврат хода после смены галса",
        "pass_criteria": "avg_tack_loss_m <= 2.0 и tack_clean_pct >= 50",
    },
    "fleet_tack_loss_lag": {
        "source_type": "measured", "priority": 2, "loss_metric": "tack_vs_median_m",
        "conditions": "осциллирующий ветер",
        "drill": "Повороты только при подтверждённом заходе выше порога delta_theta_min",
        "duration_min": 15, "coach_focus": "Убрать лишние оверштаги на мелкой ряби курса",
        "pass_criteria": "tack_vs_median_m >= 0.0",
    },
    "wave_mode_drop": {
        "source_type": "measured", "priority": 2, "loss_metric": "vmg_vs_median_m",
        "conditions": "wavy (inland_lake или reservoir)",
        "drill": "Чередование 2 мин узкого угла и 2 мин полного хода через короткую волну",
        "duration_min": 12, "coach_focus": "Подобрать угол, исключающий остановку носа в гребне",
        "pass_criteria": "drop(avg_vmg_pct, smooth->wavy) <= 12",
    },
    "start_acceleration_lag": {
        "source_type": "measured", "priority": 1, "loss_metric": "start_penalty_m",
        "conditions": "стартовая линия, группа от 4 лодок",
        "drill": "4 учебных старта по 90 с с разгоном за 15-20 с до сигнала",
        "duration_min": 12, "coach_focus": "Чистый коридор с подветра и полная скорость на выстреле",
        "pass_criteria": "start_penalty_m >= -5.0",
    },
    "wind_shadow_exposure": {
        "source_type": "measured", "priority": 2, "loss_metric": "vmg_vs_median_m",
        "conditions": "плотная группа на лавировке",
        "drill": "Выход из ветровой тени за 15-20 с в чистый коридор",
        "duration_min": 12, "coach_focus": "Не задерживаться в возмущённом следе соперника",
        "pass_criteria": "wind_shadow_share_pct < 5.0",
    },
    "penalty_turn_loss": {
        "source_type": "measured", "priority": 1, "loss_metric": "penalty_loss_m",
        "conditions": "учебный знак в трафике",
        "drill": "Заход в зону 3 длин корпуса с запасом + 2 чистых оборота 360 град",
        "duration_min": 10, "coach_focus": "Соблюдение правил у знака и быстрое исполнение штрафа",
        "pass_criteria": "penalty_turns == 0 и penalty_loss_m == 0.0",
    },
    "mark_rounding_arc": {
        "source_type": "measured", "priority": 3, "loss_metric": "vmg_vs_median_m",
        "conditions": "верхний и нижний знаки",
        "drill": "4 огибания по дуге шире вход - плотнее выход с ранней настройкой оттяжки",
        "duration_min": 12, "coach_focus": "Сохранить инерцию на повороте и быстро разогнать новый курс",
        "pass_criteria": "recovery_to_95pct_s <= 20",
    },
    "sensor_dq_warning": {
        "source_type": "data_quality", "priority": 0, "loss_metric": None,
        "conditions": "берег и 2 мин спокойной воды",
        "drill": "Калибровка нуля rudder и heel, проверка креплений и трека GPS",
        "duration_min": 8, "coach_focus": "Исключить бракованный лог до тактических выводов",
        "pass_criteria": "dq_score >= 0.80",
    },
    "model_estimated_high_twist": {
        "source_type": "model_estimated", "priority": 4, "loss_metric": None,
        "conditions": "свежий ветер (load_ratio > 0.85)",
        "drill": "Сверка меток оттяжки гика и шкота грота на галсе 3 мин",
        "duration_min": 10, "coach_focus": "Подтвердить визуально степень открытия верхней шкаторины",
        "pass_criteria": "стабильный heel_std без падения avg_vmg_pct",
    },
    "model_estimated_depower": {
        "source_type": "model_estimated", "priority": 4, "loss_metric": None,
        "conditions": "переходный и свежий ветер",
        "drill": "Проверка уплощения паруса и откренивания по 3 мин на каждом галсе",
        "duration_min": 10, "coach_focus": "Сравнить баланс тяги и крена на правом и левом галсах",
        "pass_criteria": "abs(avg_heel_stbd - avg_heel_port) <= 1.5",
    },
    "model_estimated_fatigue": {
        "source_type": "model_estimated", "priority": 4, "loss_metric": None,
        "conditions": "серия 3 и более гонок в день",
        "drill": "Чек-лист воды, дыхания и посадки перед стартом 3-й гонки дня",
        "duration_min": 10, "coach_focus": "Удержать качество откренивания во второй половине дня",
        "pass_criteria": "delta heel_std (race_num=1 -> race_num>=3) <= 0.5",
    },
}

def attach_drills(findings, schema_era: str = "full_computed", distance_impact_m=None, max_items: int = 4):
    impacts = distance_impact_m or {}
    candidates, seen = [], set()
    for code, evidence in findings:
        if code in seen or code not in DRILL_RULES:
            continue
        rule = DRILL_RULES[code]
        if schema_era == "legacy_partial" and rule["source_type"] == "model_estimated":
            continue
        seen.add(code)
        loss_key = rule["loss_metric"]
        raw_delta = impacts.get(loss_key) if loss_key else None
        loss_mag = abs(float(raw_delta)) if raw_delta is not None and float(raw_delta) < 0 else 0.0
        candidates.append((rule["priority"], -loss_mag, {"code": code, "evidence": evidence, "estimated_loss_m": round(loss_mag, 1) if loss_key else None, **rule}))
    candidates.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in candidates[:max_items]]

DQ_PENALTIES = {
    "vmg_gt_sog": 0.45,
    "gps_gap": 0.30,
    "rudder_stuck": 0.25,
    "heel_spike": 0.25,
    "track_len_mismatch": 0.15,
}

def compute_dq_with_flags(row: Dict, raw_flags=None):
    flags = []
    extra = raw_flags or {}
    avg_sog = row.get("avg_sog")
    avg_vmg = row.get("avg_vmg")
    if avg_sog is not None and avg_vmg is not None and float(avg_vmg) > float(avg_sog) * 1.01:
        flags.append("vmg_gt_sog")
    if extra.get("gps_gap"):
        flags.append("gps_gap")
    if extra.get("rudder_stuck"):
        flags.append("rudder_stuck")
    avg_heel = row.get("avg_heel")
    heel_std = row.get("heel_std")
    if (avg_heel is not None and abs(float(avg_heel)) > 55.0) or (heel_std is not None and float(heel_std) == 0.0):
        flags.append("heel_spike")
    track = row.get("compact_track_json")
    if isinstance(track, str):
        try:
            track = json.loads(track)
        except Exception:
            track = None
    if not isinstance(track, list) or len(track) != 25 or any(v is None for v in track):
        flags.append("track_len_mismatch")
    penalty = sum(DQ_PENALTIES[f] for f in flags)
    return round(max(0.0, min(1.0, 1.0 - penalty)), 2), flags

def build_engineering_debrief_response(rows: List[Dict], specs: Dict, row_meta_by_id=None, race_minutes: float = 35.0) -> Dict:
    meta_map = row_meta_by_id or {}
    dq_cache = {}
    eligible_fleet = []
    for r in rows:
        extra = meta_map.get(r["id"], {})
        score, flags = compute_dq_with_flags(r, extra.get("raw_dq_flags"))
        dq_cache[r["id"]] = (score, flags)
        if score >= 0.80:
            eligible_fleet.append(r)

    classes = (specs or {}).get("classes") or {}
    arm_profiles = (specs or {}).get("hiking_arm_profiles") or {}
    items, full_count, legacy_count = [], 0, 0
    for r in rows:
        extra = meta_map.get(r["id"], {})
        score, flags = dq_cache[r["id"]]
        class_key = str(extra.get("class_key") or "optimist")
        cls_spec = classes.get(class_key) or {}
        spec_hash = short_canon_hash({"class": cls_spec, "arm_profile": arm_profiles})
        diag = diagnose_cohort_row(r, eligible_fleet, race_minutes=race_minutes)
        era = diag["schema_era"]
        if era == "full_computed":
            full_count += 1
        else:
            legacy_count += 1
        findings = list(diag["findings"])
        if score < 0.80:
            findings.insert(0, ["sensor_dq_warning", f"dq_score={score}, flags={','.join(flags)}"])
        distance_impact = {
            **diag["distance_impact_m"],
            "start_penalty_m": extra.get("start_penalty_m"),
            "penalty_loss_m": extra.get("penalty_loss_m"),
        }
        drills = attach_drills(findings=findings, schema_era=era, distance_impact_m=distance_impact, max_items=4)
        items.append({
            "id": r["id"],
            "race_num": r.get("race_num"),
            "sail_number": r.get("sail_number"),
            "coach_id": r.get("coach_id"),
            "athlete_name": r.get("athlete_name"),
            "ts": r.get("ts"),
            "meta": {
                "schema_era": era,
                "computed_cols_source": diag["computed_cols_source"],
                "physics_model_version": extra.get("physics_model_version") if era == "full_computed" else None,
                "spec_hash": spec_hash,
                "skill_state_hash": extra.get("skill_state_hash") if era == "full_computed" else None,
                "class_key": class_key,
                "venue_type": extra.get("venue_type", "inland_lake"),
                "season_bucket": extra.get("season_bucket", "winter_or_offseason"),
                "dq_score": score,
                "dq_flags": flags,
                "eligible_for_cohort": score >= 0.80,
            },
            "diagnosis": {
                "cohort": {"venue_type": extra.get("venue_type", "inland_lake"), **diag["cohort"]},
                "fleet_percentiles": diag["fleet_percentiles"],
                "distance_impact_m": distance_impact,
                "findings": [{"code": c, "evidence": ev} for c, ev in findings],
            },
            "drills": drills,
            **({"coach_notes": extra["coach_notes"]} if extra.get("coach_notes") is not None else {}),
        })
    return {
        "endpoint": "/api/v5/trener_docs/engineering_debrief_from_db",
        "contract_version": "debrief_v5.2",
        "counts": {"total": len(rows), "full_computed": full_count, "legacy_partial": legacy_count, "cohort_eligible": len(eligible_fleet)},
        "items": items,
    }
# PARUS_CLEAN_BALANCE_V1
import math

KTS_TO_MS = 0.5144
TACTICAL_KB_MAP = {
    "start": ("RRS 26, 27.1, 29.1, 30.1-30.4", "prestart_guide_v1.json", "ws_casebook_index_v1.json"),
    "shifts": ("RRS 10, 11", "meteo_wind_analytics_2026.json", "BASE_SAILING_MATH_1.json"),
    "laylines": ("RRS 18.2, 18.3", "upwind_1v1_guide_v1.json", "ws_casebook_index_v1.json"),
    "upwind_downwind": ("RRS 10, 11, 12, 17", "downwind_1v1_guide_v1.json", "elvstrom_technique_index_v1.json"),
    "marks_gates": ("RRS 18.1-18.4, 28", "ws_casebook_index_v1.json", "drill_rules_matrix_v1.json"),
    "finish": ("RRS 28, Definition Finish", "match_playbook_4ed_v1.json", "ws_casebook_index_v1.json"),
    "team_match": ("RRS Appendix C, Appendix D", "ws_team_racing_callbook_2025.json", "ws_match_racing_callbook_2025.json"),
}

def _to_float(val, default=0.0):
    if val is None or isinstance(val, bool):
        return float(default)
    try:
        num = float(val)
        return num if math.isfinite(num) else float(default)
    except (TypeError, ValueError):
        return float(default)

def _median(vals):
    clean = sorted(v for v in vals if math.isfinite(v))
    if not clean:
        return 0.0
    m = len(clean) // 2
    return clean[m] if len(clean) % 2 == 1 else 0.5 * (clean[m - 1] + clean[m])

def compute_break_even_shift(avg_tack_loss_m, leg_length_m=120.0, beat_angle_deg=44.8):
    loss = max(0.0, _to_float(avg_tack_loss_m, 1.6))
    leg = max(10.0, _to_float(leg_length_m, 120.0))
    sin_b = max(0.35, math.sin(math.radians(_to_float(beat_angle_deg, 44.8))))
    return round(math.degrees(math.asin(max(0.0, min(0.99, loss / (leg * sin_b))))), 2)

def detect_tactical_episodes(row, context=None, leg_length_m=120.0):
    ctx = context if isinstance(context, dict) else {}
    leg = max(10.0, _to_float(ctx.get("leg_length_m", leg_length_m), 120.0))
    beat = _to_float(ctx.get("beat_angle_deg", 44.8), 44.8)
    tack_loss = max(0.0, _to_float(row.get("avg_tack_loss_m"), 1.6))
    race_s = max(60.0, _to_float(ctx.get("race_seconds"), 2100.0))
    be_deg = compute_break_even_shift(tack_loss, leg, beat)
    eps = []
    def push(mod, dm, em, ev, drill):
        rrs, kb_doc, cb_doc = TACTICAL_KB_MAP[mod]
        eps.append({
            "module": mod,
            "polarity": "good" if dm >= 0.0 else "risk",
            "delta_m": round(dm, 2),
            "expected_delta_m": round(em, 2),
            "delta_kts_equiv": round(dm / (KTS_TO_MS * race_s), 3),
            "evidence": ev,
            "rrs_ref": rrs,
            "kb_doc": kb_doc,
            "casebook_doc": cb_doc,
            "drill_code": drill,
        })
    if ctx.get("start_penalty_m") is not None:
        sp = _to_float(ctx.get("start_penalty_m"), 0.0)
        push("start", sp, max(sp, -4.0), f"start_penalty_m={sp}", "start_acceleration_lag")
    if ctx.get("shift_deg") is not None:
        sh = abs(_to_float(ctx.get("shift_deg"), 0.0))
        gain = round(leg * math.sin(math.radians(beat)) * math.radians(sh) - tack_loss, 2)
        tacks = int(_to_float(row.get("tacks_count"), 0.0))
        rec_t = int(_to_float(ctx.get("recommended_tacks"), 10.0))
        if sh >= be_deg:
            push("shifts", max(0.0, gain), max(0.0, gain), f"|shift_deg|={sh}>={be_deg}", "fleet_tack_loss_lag")
        elif tacks > rec_t:
            pen = -round((tacks - rec_t) * tack_loss, 2)
            push("shifts", pen, pen, f"extra_tacks={tacks - rec_t}", "fleet_tack_loss_lag")
    for key, mod, drill, sgn in (("overstand_m", "laylines", "mark_rounding_arc", -1.0), ("gate_side_gain_m", "marks_gates", "mark_rounding_arc", 1.0), ("finish_bias_gain_m", "finish", "technique_or_current", 1.0), ("penalty_loss_m", "team_match", "penalty_turn_loss", -1.0)):
        if ctx.get(key) is not None:
            v = _to_float(ctx.get(key), 0.0)
            if sgn > 0.0 or v > 0.0:
                push(mod, sgn * v, sgn * v, f"{key}={v}", drill)
    if ctx.get("wind_shadow_sec") is not None and _to_float(ctx.get("wind_shadow_sec"), 0.0) > 15.0:
        ws = _to_float(ctx.get("wind_shadow_sec"), 0.0)
        loss = -round(ws * 0.22, 2)
        push("upwind_downwind", loss, round(loss * 0.6, 2), f"wind_shadow_sec={ws}", "wind_shadow_exposure")
    return eps

def compute_clean_balance_breakdown(row, fleet_rows, tactical_episodes, race_minutes=35.0):
    race_s = max(60.0, _to_float(race_minutes, 35.0) * 60.0)
    peers = [r for r in (fleet_rows or []) if isinstance(r, dict)]
    vmgs = [_to_float(r.get("avg_vmg")) for r in peers if r.get("avg_vmg") is not None]
    t_losses = [_to_float(r.get("avg_tack_loss_m")) for r in peers if r.get("avg_tack_loss_m") is not None]
    t_counts = [_to_float(r.get("tacks_count")) for r in peers if r.get("tacks_count") is not None]
    row_vmg = _to_float(row.get("avg_vmg"), 0.0)
    vmg_med = _median(vmgs) if vmgs else row_vmg
    tl_med = _median(t_losses) if t_losses else _to_float(row.get("avg_tack_loss_m"), 1.6)
    tacks_used = _to_float(row.get("tacks_count"), _median(t_counts) if t_counts else 10.0)
    total_m = (row_vmg - vmg_med) * KTS_TO_MS * race_s
    tactics_m = sum(_to_float(ep.get("delta_m"), 0.0) for ep in (tactical_episodes or []))
    tactics_exp_m = sum(_to_float(ep.get("expected_delta_m"), 0.0) for ep in (tactical_episodes or []))
    tack_m = (tl_med - _to_float(row.get("avg_tack_loss_m"), tl_med)) * tacks_used
    heel_cv = abs(_to_float(row.get("heel_std"), 0.0)) / max(1.0, abs(_to_float(row.get("avg_heel"), 0.0)))
    heel_m = -max(0.0, heel_cv - 0.20) * 120.0
    rudder = abs(_to_float(row.get("avg_rudder"), 3.0))
    rudder_m = -(max(0.0, rudder - 4.0) + max(0.0, 1.5 - rudder)) * 8.0
    tech_m = tack_m + heel_m + rudder_m
    hull_m = total_m - tech_m - tactics_m
    clean_m = hull_m + tech_m + tactics_m
    return {"replaces_metric": "athlete_xp", "clean_balance_m": round(clean_m, 2), "components_m": {"hull_m": round(hull_m, 2), "technique_m": round(tech_m, 2), "tactics_m": round(tactics_m, 2)}, "tactics_expected_m": round(tactics_exp_m, 2), "identity_check_err_m": round(clean_m - total_m, 9)}

CID_TO_SAIL = {f"OPTI_{100 + i}": f"RUS {100 + i}" for i in range(1, 11)}
SAIL_TO_CID = {v: k for k, v in CID_TO_SAIL.items()}

TACTICAL_KB_MAP = {
    "start": {"rrs_ref": "RRS 26, 27.1, 29.1, 30.1-30.4", "kb_doc": "prestart_guide_v1.json", "casebook_doc": "ws_casebook_index_v1.json", "model_choice": "ценить Bias линии к TWD и заходить в чистый коридор за 15-20 с до сигнала."},
    "shifts": {"rrs_ref": "RRS 10, 11", "kb_doc": "meteo_wind_analytics_2026.json", "casebook_doc": "BASE_SAILING_MATH_1.json", "model_choice": "оворачивать на заходе только при |shift_deg| > break_even_shift_deg."},
    "laylines": {"rrs_ref": "RRS 18.2, 18.3", "kb_doc": "upwind_1v1_guide_v1.json", "casebook_doc": "ws_casebook_index_v1.json", "model_choice": "е уходить за луч знака раньше подхода к зоне 3 LOA с запасом на заход ветра."},
    "upwind_downwind": {"rrs_ref": "RRS 10, 11, 12, 17", "kb_doc": "downwind_1v1_guide_v1.json", "casebook_doc": "elvstrom_technique_index_v1.json", "model_choice": "ыходить из конуса wind_shadow за 15-20 с в чистую полосу ветра."},
    "marks_gates": {"rrs_ref": "RRS 18.1-18.4, 28", "kb_doc": "ws_casebook_index_v1.json", "casebook_doc": "drill_rules_matrix_v1.json", "model_choice": "ыбирать буй ворот под следующий выгодный галс и входить по дуге шире-плотнее."},
    "finish": {"rrs_ref": "RRS 28, Definition Finish", "kb_doc": "match_playbook_4ed_v1.json", "casebook_doc": "ws_casebook_index_v1.json", "model_choice": "елиться в ближний по оси ветра и течения конец финишной линии."},
    "team_match": {"rrs_ref": "RRS Appendix C, Appendix D", "kb_doc": "ws_team_racing_callbook_2025.json", "casebook_doc": "ws_match_racing_callbook_2025.json", "model_choice": "онтролировать сумму мест команды (рил. D) и позицию между соперником и знаком."},
}

def compute_break_even_shift(avg_tack_loss_m: float, leg_length_m: float = 120.0, beat_angle_deg: float = 44.8) -> float:
    sin_b = max(0.35, math.sin(math.radians(float(beat_angle_deg))))
    ratio = max(0.0, min(0.99, float(avg_tack_loss_m) / (max(10.0, float(leg_length_m)) * sin_b)))
    return round(math.degrees(math.asin(ratio)), 2)

def detect_tactical_episodes(row: Dict, context=None, leg_length_m: float = 120.0) -> List[Dict]:
    ctx = context or {}
    tack_loss_m = float(row.get("avg_tack_loss_m") or 1.6)
    be_deg = compute_break_even_shift(tack_loss_m, leg_length_m=leg_length_m)
    episodes = []
    def _push(module, label, delta_m, expected_m, evidence, drill_code):
        kb = TACTICAL_KB_MAP[module]
        episodes.append({"module": module, "polarity": "good" if delta_m >= 0.0 else "risk", "label": label, "delta_m": round(float(delta_m), 2), "expected_delta_m": round(float(expected_m), 2), "delta_kts_equiv": round(float(delta_m) / (KTS_TO_MS * max(60.0, float(ctx.get("race_seconds", 2100.0)))), 3), "evidence": evidence, "rrs_ref": kb["rrs_ref"], "kb_doc": kb["kb_doc"], "casebook_doc": kb["casebook_doc"], "model_choice": kb["model_choice"], "drill_code": drill_code})
    if ctx.get("start_penalty_m") is not None:
        sp = float(ctx["start_penalty_m"])
        _push("start", "ыход со старта (первые 60 с)", sp, max(sp, -4.0), f"start_penalty_m={sp}", "start_acceleration_lag")
    if ctx.get("shift_deg") is not None:
        sh = float(ctx["shift_deg"])
        gain_m = round(leg_length_m * math.sin(math.radians(44.8)) * math.radians(abs(sh)) - tack_loss_m, 2)
        if abs(sh) >= be_deg:
            _push("shifts", "правданный поворот по заходу", max(0.0, gain_m), max(0.0, gain_m), f"|shift_deg|={abs(sh)} >= {be_deg}", "fleet_tack_loss_lag")
        elif row.get("tacks_count") and int(row["tacks_count"]) > int(ctx.get("recommended_tacks", 10)):
            extra = int(row["tacks_count"]) - int(ctx.get("recommended_tacks", 10))
            pen = -round(extra * tack_loss_m, 2)
            _push("shifts", "ишние повороты ниже порога окупаемости", pen, pen, f"extra_tacks={extra}, threshold={be_deg}", "fleet_tack_loss_lag")
    if ctx.get("overstand_m") is not None and float(ctx["overstand_m"]) > 0.0:
        ov = float(ctx["overstand_m"])
        _push("laylines", "ерелёт лейлайна у знака", -ov, -ov, f"overstand_m={ov}", "mark_rounding_arc")
    if ctx.get("wind_shadow_sec") is not None and float(ctx["wind_shadow_sec"]) > 15.0:
        ws_sec = float(ctx["wind_shadow_sec"])
        loss = -round(ws_sec * 0.22, 2)
        _push("upwind_downwind", "адержка в ветровой тени", loss, loss * 0.6, f"wind_shadow_sec={ws_sec}", "wind_shadow_exposure")
    if ctx.get("gate_side_gain_m") is not None:
        gg = float(ctx["gate_side_gain_m"])
        _push("marks_gates", "ыбор буя подветренных ворот", gg, gg, f"gate_side_gain_m={gg}", "mark_rounding_arc")
    if ctx.get("finish_bias_gain_m") is not None:
        fg = float(ctx["finish_bias_gain_m"])
        _push("finish", "ыбор выгодного конца финишной линии", fg, fg, f"finish_bias_gain_m={fg}", "technique_or_current")
    if ctx.get("penalty_loss_m") is not None and float(ctx["penalty_loss_m"]) > 0.0:
        pl = float(ctx["penalty_loss_m"])
        _push("team_match", "сполнение штрафа / расхождение по ", -pl, -pl, f"penalty_loss_m={pl}", "penalty_turn_loss")
    return episodes

def compute_clean_balance_breakdown(row: Dict, fleet_rows: List[Dict], tactical_episodes: List[Dict], race_minutes: float = 35.0) -> Dict:
    race_s = max(60.0, float(race_minutes) * 60.0)
    vmgs = [float(r["avg_vmg"]) for r in fleet_rows if r.get("avg_vmg") is not None]
    tack_losses = [float(r["avg_tack_loss_m"]) for r in fleet_rows if r.get("avg_tack_loss_m") is not None]
    tacks_known = [float(r["tacks_count"]) for r in fleet_rows if r.get("tacks_count") is not None]
    vmg_med = median_or_none(vmgs) or 0.0
    tack_loss_med = median_or_none(tack_losses) or 0.0
    tacks_used = float(row["tacks_count"]) if row.get("tacks_count") is not None else (median_or_none(tacks_known) or 10.0)
    total_delta_m = (float(row.get("avg_vmg") or 0.0) - vmg_med) * KTS_TO_MS * race_s
    tactics_m = sum(float(ep["delta_m"]) for ep in tactical_episodes)
    tactics_expected_m = sum(float(ep["expected_delta_m"]) for ep in tactical_episodes)
    tack_m = (tack_loss_med - float(row.get("avg_tack_loss_m", tack_loss_med))) * tacks_used
    avg_heel = abs(float(row.get("avg_heel") or 0.0))
    heel_std = float(row.get("heel_std") or 0.0)
    heel_m = -max(0.0, (heel_std / max(1.0, avg_heel)) - 0.20) * 120.0
    rudder = abs(float(row.get("avg_rudder") or 3.0))
    rudder_m = -(max(0.0, rudder - 4.0) + max(0.0, 1.5 - rudder)) * 8.0
    technique_m = tack_m + heel_m + rudder_m
    hull_m = total_delta_m - technique_m - tactics_m
    clean_balance_m = hull_m + technique_m + tactics_m
    return {
        "clean_balance_m": round(clean_balance_m, 2),
        "components_m": {"hull_m": round(hull_m, 2), "technique_m": round(technique_m, 2), "tactics_m": round(tactics_m, 2)},
        "technique_subcomponents_m": {"tack_m": round(tack_m, 2), "heel_stability_m": round(heel_m, 2), "rudder_balance_m": round(rudder_m, 2)},
        "tactics_expected_m": round(tactics_expected_m, 2),
        "identity_check_err_m": round(clean_balance_m - total_delta_m, 9),
    }

JUDGE_PENALTY_CODES = ("OCS", "ZFP", "UFD", "BFD", "NSC", "RRS42")

def extract_judge_tactical_context(db_path: str, sail_number: str, race_num=None) -> Dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    tbls = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    ctx = {"judge_codes": []}
    if "race_protocols" in tbls:
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(race_protocols)").fetchall()}
        blob_rows = conn.execute("SELECT * FROM race_protocols ORDER BY id DESC LIMIT 40").fetchall()
        sail_up = str(sail_number or "").strip().upper()
        for r in blob_rows:
            rd = dict(r)
            if race_num is not None and "race_num" in cols and rd.get("race_num") not in (None, race_num):
                continue
            txt = json.dumps(rd, ensure_ascii=False).upper()
            if sail_up and sail_up not in txt:
                continue
            for code in JUDGE_PENALTY_CODES:
                if code in txt and code not in ctx["judge_codes"]:
                    ctx["judge_codes"].append(code)
    conn.close()
    if any(c in ctx["judge_codes"] for c in ("OCS", "ZFP", "UFD", "BFD")):
        ctx["start_penalty_m"] = -18.0
    if any(c in ctx["judge_codes"] for c in ("NSC", "RRS42")):
        ctx["penalty_loss_m"] = 14.0
    return ctx

def evaluate_assigned_drills(rows: List[Dict], drills: List[Dict]) -> List[Dict]:
    if not rows or not drills:
        return []
    cur = rows[0]
    sog = float(cur.get("avg_sog") or 0.0)
    vmg = float(cur.get("avg_vmg") or 0.0)
    heel = abs(float(cur.get("avg_heel") or 0.0))
    heel_std = float(cur.get("heel_std") or 0.0)
    rud = abs(float(cur.get("avg_rudder") or 0.0))
    tack_loss = float(cur.get("avg_tack_loss_m") or 99.0)
    checks = {
        "technique_or_current": sog > 0.0 and (vmg / sog) >= 0.70,
        "trim_or_gust": heel > 0.0 and (heel_std / max(1.0, heel)) <= 0.20,
        "boat_balance": 2.0 <= rud <= 4.0 and compute_dq_with_flags(cur)[0] >= 0.80,
        "maneuver_technique": tack_loss <= 2.0,
        "penalty_turn_loss": not bool(cur.get("penalty_turns")),
    }
    out = []
    for d in drills:
        code = str(d.get("code") or "")
        ok = checks[code] if code in checks else (compute_dq_with_flags(cur)[0] >= 0.80)
        out.append({"code": code, "status": "PASSED" if ok else "RETRY", "pass_criteria": d.get("pass_criteria", "")})
    return out
