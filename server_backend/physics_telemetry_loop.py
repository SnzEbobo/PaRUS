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
    sail_area_override: float = None,
) -> Dict:
    sk = get_athlete_skills(sail_number)
    total_mass = max(40.0, hull_mass_kg + crew_mass_kg)
    tws_ms = tws_kts * 0.5144
    peak_tws_ms = tws_ms * (1.0 + max(0.0, gust_pct) / 100.0)
    aws_est_ms = peak_tws_ms * 1.18
    q_dyn = 0.5 * 1.225 * (aws_est_ms ** 2)
    heel_rad = math.radians(max(2.0, abs(avg_heel)))
    aero_moment_nm = q_dyn * 1.25 * sail_area_m2 * 1.85 * math.cos(heel_rad)
    righting_cap_nm = (hull_mass_kg * 0.28 + crew_mass_kg * 0.72) * (0.70 if crew_mass_kg <= 55.0 else 1.05) * 9.81
    _raw_lr = aero_moment_nm / max(40.0, righting_cap_nm)
    load_ratio = _raw_lr if _raw_lr <= 1.4 else (1.4 + math.log1p(_raw_lr - 1.4))

    light_depower = max(0.0, load_ratio - 0.85) * (0.85 + 0.35 * sk["gust_trim"])
    wave_draft = 1.4 if water_state == "wavy" else (-0.6 if water_state == "smooth" else 0.0)
    sail_camber_pct = round(max(6.5, min(14.0, 11.2 - 3.2 * light_depower + wave_draft)), 1)
    sail_twist_deg = round(max(6.0, min(22.0, 8.5 + 8.5 * light_depower + (2.0 if water_state == "wavy" else 0.0))), 1)

    gust_gain = 1.0 + 0.42 * (gust_pct / 100.0) * (0.7 + 0.3 * sk["gust_trim"])
    wind_scale = max(0.85, min(1.25, (max(2.0, tws_kts) / 12.0) ** 0.35))
    max_sog = round(max(avg_sog, avg_sog * gust_gain * wind_scale), 2)

    wave_tack_factor = 0.82 if water_state == "wavy" else 1.0
    tacks_count = max(4, int(round((race_minutes / 3.2) * (0.75 + abs(shift_deg) / 14.0) * wave_tack_factor)))

    avg_power_w = round(max(18.0, min(260.0, crew_mass_kg * (0.62 + 0.48 * load_ratio) * (1.12 - 0.18 * sk["hike_efficiency"]))), 1)
    w_per_kg = avg_power_w / max(18.0, crew_mass_kg)
    avg_hr = int(round(max(105, min(192, 98 + 22.0 * w_per_kg + 0.45 * tacks_count))))
    max_hr = int(round(min(204, avg_hr + 12 + 0.28 * gust_pct + (6 if water_state == "wavy" else 0))))

    drain = (race_minutes * 0.58 * max(0.6, w_per_kg / 2.2) + tacks_count * 0.85) * (1.22 - 0.38 * sk["fatigue_resistance"])
    stamina_end_pct = round(max(18.0, min(98.0, 100.0 - drain)), 1)
    pumping_count = int(round(max(0.0, (stamina_end_pct / 100.0) * (tacks_count * 0.6 + (4.0 if water_state == "wavy" else 1.0)) * (1.1 - 0.5 * sk["gust_trim"]))))

    _wave_m = 0.55 if water_state == "wavy" else (-0.2 if water_state == "smooth" else 0.0)
    _tack_loss = round(max(0.8, 3.1 - 1.45 * sk["tack_precision"] + 0.04 * abs(shift_deg) + _wave_m), 2)
    return {
        "max_sog": max_sog,
        "avg_tack_loss_m": _tack_loss,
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

PROFILES_10 = {
    "RUS 101": {"age": 10, "height_cm": 138, "weight_kg": 20.0, "trait": "осторожный"},
    "RUS 102": {"age": 10, "height_cm": 141, "weight_kg": 23.3, "trait": "ровный"},
    "RUS 103": {"age": 11, "height_cm": 145, "weight_kg": 26.7, "trait": "азартный"},
    "RUS 104": {"age": 11, "height_cm": 148, "weight_kg": 30.0, "trait": "тактик"},
    "RUS 105": {"age": 12, "height_cm": 152, "weight_kg": 33.3, "trait": "скоростной"},
    "RUS 106": {"age": 12, "height_cm": 155, "weight_kg": 36.7, "trait": "выносливый"},
    "RUS 107": {"age": 13, "height_cm": 159, "weight_kg": 40.0, "trait": "агрессивный"},
    "RUS 108": {"age": 13, "height_cm": 162, "weight_kg": 43.3, "trait": "расчётливый"},
    "RUS 109": {"age": 14, "height_cm": 166, "weight_kg": 46.7, "trait": "стабильный"},
    "RUS 110": {"age": 14, "height_cm": 170, "weight_kg": 50.0, "trait": "силовой"},
}

def sanity_check_race_row(rd: Dict, calc: Dict) -> list:
    warns = []
    sog = float(rd.get("avg_sog") or 0.0)
    vmg = float(rd.get("avg_vmg") or 0.0)
    if vmg > sog * 1.02:
        warns.append(f"Аномалия: avg_vmg ({vmg}) > avg_sog ({sog})")
    if float(calc.get("max_sog") or 0.0) < sog:
        warns.append("Аномалия: max_sog ниже avg_sog")
    if not (90 <= int(calc.get("avg_hr") or 0) <= 205):
        warns.append("Аномалия пульса avg_hr вне 90–205 уд/мин")
    return warns

def filter_skill_history(sail_number: str, bucket: str = "day") -> Dict:
    cur = get_athlete_skills(sail_number)
    hist = list(cur.get("history") or [])
    grouped = {}
    for ev in hist:
        ts = str(ev.get("ts") or "")
        key = ts[:13] if bucket == "hour" else (ts[:7] if bucket == "month" else ts[:10])
        grouped.setdefault(key or "unknown", []).append(ev)
    return {"sail_number": sail_number, "profile": PROFILES_10.get(sail_number, {}), "skills": cur, "bucket": bucket, "periods": grouped}

def auto_enrich_recent_rows(db_path: str = "parus.db", limit: int = 20) -> int:
    import sqlite3
    from race_full_pack_analyzer import enrich_sample, run_engineering_debrief
    wp = Path("SIMULATION/wind_config.json")
    wind_cfg = json.loads(wp.read_text(encoding="utf-8-sig")) if wp.is_file() else {"wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "gust_pct": 15.0, "shift_deg": 6.5}
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM coach_telemetry_logs WHERE max_sog IS NULL OR sail_camber_pct IS NULL ORDER BY id DESC LIMIT ?",
        (int(limit),),
    ).fetchall()
    done = 0
    for r in rows:
        rd = dict(r)
        sail = str(rd.get("sail_number") or "RUS 101").strip()
        prof = PROFILES_10.get(sail) or {"weight_kg": 35.0}
        enr = enrich_sample(rd, wind_cfg, "Оптимист", "normal")
        deb = run_engineering_debrief([enr], "Оптимист")
        calc = compute_physics_race_fields(
            sail_number=sail,
            crew_mass_kg=float(prof["weight_kg"]),
            hull_mass_kg=35.0,
            sail_area_m2=3.5,
            tws_kts=float(wind_cfg.get("wind_speed_kts") or 12.0),
            gust_pct=float(wind_cfg.get("gust_pct") or 15.0),
            shift_deg=float(wind_cfg.get("shift_deg") or 6.5),
            avg_sog=float(rd.get("avg_sog") or 4.0),
            avg_heel=float(rd.get("avg_heel") or 10.0),
            water_state=str(deb.get("water_state") or "normal"),
        )
        sets = ", ".join(f"{k}=?" for k in calc)
        conn.execute(f"UPDATE coach_telemetry_logs SET {sets} WHERE id=?", tuple(list(calc.values()) + [rd["id"]]))
        apply_debrief_feedback(sail, deb)
        done += 1
    conn.commit()
    conn.close()
    return done

def _lookup_class_phys(boat_class: str) -> Dict:
    sp = Path("rules_base/class_specs_v5.json")
    tbl = {}
    if sp.is_file():
        tbl = (json.loads(sp.read_text(encoding="utf-8-sig")) or {}).get("rig_physics_defaults") or {}
    key = str(boat_class or "оптимист").strip().lower()
    row = tbl.get(key)
    if not row:
        row = next((v for k, v in tbl.items() if k in key or key in k), {})
    return {
        "hull_mass_kg": float(row.get("hull_mass_kg") or 35.0),
        "sail_area_m2": float(row.get("sail_area_m2") or 3.5),
    }

def build_full_telemetry_row(
    sail_number: str,
    boat_class: str,
    avg_sog: float,
    avg_heel: float,
    tws_kts: float = 12.0,
    gust_pct: float = 15.0,
    shift_deg: float = 6.5,
    water_state: str = "normal",
    race_minutes: float = 35.0,
    sail_area_override: float = None,
) -> Dict:
    prof = PROFILES_10.get(str(sail_number).strip()) or {"weight_kg": 35.0}
    cphys = resolve_class_spec(boat_class)
    lo_m, hi_m = float(cphys["crew_mass_range_kg"][0]), float(cphys["crew_mass_range_kg"][1])
    eff_crew = float(prof["weight_kg"]) * cphys["crew_count"]
    eff_crew = max(lo_m, min(hi_m, eff_crew))
    fields = compute_physics_race_fields(
        sail_number=str(sail_number).strip(),
        crew_mass_kg=eff_crew,
        hull_mass_kg=cphys["hull_mass_kg"],
        sail_area_m2=float(sail_area_override if sail_area_override is not None else (LUCH_MINI_SAIL_BY_NUMBER.get(str(sail_number).strip().upper()) if cphys.get("class_id") == "luch_mini" else cphys["sail_area_m2"])),
        tws_kts=float(tws_kts),
        gust_pct=float(gust_pct),
        shift_deg=float(shift_deg),
        avg_sog=float(avg_sog),
        avg_heel=float(avg_heel),
        water_state=water_state,
        race_minutes=float(race_minutes),
    )
    fields["boat_class"] = str(boat_class or "Оптимист").strip()
    return fields


CLASS_ALIASES = {
    "оптимист": "optimist", "optimist": "optimist", "zoom 8": "zoom8", "zoom8": "zoom8",
    "кадет": "cadet", "cadet": "cadet", "луч мини": "luch_mini", "луч радиал": "luch_radial",
    "луч стандарт": "luch_standard", "луч": "luch_standard", "ilca 4": "ilca_4",
    "ilca 6": "ilca_6", "ilca 7": "ilca_7", "финн": "finn", "finn": "finn",
    "420": "int_420", "470": "int_470", "29er": "skiff_29er", "49er": "skiff_49er",
    "49erfx": "skiff_49erfx", "nacra 17": "nacra_17",
}
TRAPEZE_CLASSES = {"int_420", "int_470", "skiff_29er", "skiff_49er", "skiff_49erfx", "nacra_17"}

def resolve_class_spec(boat_class: str) -> Dict:
    sp = Path("rules_base/class_specs_v5.json")
    data = json.loads(sp.read_text(encoding="utf-8-sig")) if sp.is_file() else {}
    classes = data.get("classes") or {}
    raw = str(boat_class or "optimist").strip().lower()
    cid = raw if raw in classes else CLASS_ALIASES.get(raw, "optimist")
    row = dict(classes.get(cid) or {})
    beam = float(row.get("beam_m") or 1.12)
    arm_m = round(beam * 0.55 + (0.45 if cid in TRAPEZE_CLASSES else 0.08), 2)
    return {
        "class_id": cid,
        "crew_count": int(row.get("crew_count") or 1),
        "hull_mass_kg": float(row.get("hull_mass_kg") or 35.0),
        "sail_area_m2": float(row.get("sail_area_m2") or 3.5),
        "downwind_extra_m2": float(row.get("downwind_extra_m2") or 0.0),
        "beam_m": beam,
        "righting_arm_m": arm_m,
        "crew_mass_range_kg": row.get("crew_mass_range_kg") or [20.0, 50.0],
    }


LUCH_MINI_SAIL_BY_NUMBER = {
    "RUS 101": 4.7, "RUS 102": 4.7, "RUS 103": 4.7, "RUS 104": 4.7, "RUS 105": 4.7,
    "RUS 106": 5.2, "RUS 107": 5.2, "RUS 108": 5.2, "RUS 109": 5.2, "RUS 110": 5.2,
}
def record_post_race_debrief_snapshot(row_id: int, row: dict) -> dict:
    from sailing_physics_v2 import classify_row_era, compute_dq_with_flags, upsert_telemetry_meta
    score, flags = compute_dq_with_flags(row)
    era = classify_row_era(row)
    snap = {
        "trigger": "race_finish_insert",
        "schema_era": era,
        "dq_score": score,
        "dq_flags": flags,
        "vmg_to_sog": round(float(row["avg_vmg"]) / float(row["avg_sog"]), 3)
        if row.get("avg_sog") and row.get("avg_vmg") is not None else None,
    }
    try:
        upsert_telemetry_meta(int(row_id), snap)
    except Exception:
        pass
    return snap
