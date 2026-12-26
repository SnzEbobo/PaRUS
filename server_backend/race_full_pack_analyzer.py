import math, time
from typing import Dict, List

def enrich_sample(sample: Dict, wind_cfg: Dict, boat_class: str = "Оптимист", sea_state: str = "normal") -> Dict:
    sog = float(sample.get("sog") if sample.get("sog") is not None else (sample.get("avg_sog") or 0.0))
    stw = float(sample.get("stw") or sog)
    hdg = float(sample.get("hdg") or 0.0)
    cog = float(sample.get("cog") or hdg)
    heel = float(sample.get("heel") if sample.get("heel") is not None else (sample.get("avg_heel") or 0.0))
    rudder = float(sample.get("rudder") if sample.get("rudder") is not None else (sample.get("avg_rudder") or 0.0))
    twd = float(sample.get("twd") or wind_cfg.get("wind_dir_deg") or 0.0)
    tws = float(sample.get("tws") or wind_cfg.get("wind_speed_kts") or 12.0)
    twa = float(sample.get("twa") or ((hdg - twd + 540.0) % 360.0 - 180.0))
    rad = math.radians(abs(twa))
    aws = round(math.hypot(tws + stw * math.cos(rad), stw * math.sin(rad)), 2)
    awa = round(math.degrees(math.atan2(tws * math.sin(rad), stw + tws * math.cos(rad))), 1)
    if twa < 0:
        awa = -awa
    vmg = round(float(sample["avg_vmg"]) if sample.get("avg_vmg") is not None else (sog * math.cos(rad)), 2)
    leeway = round(float(sample.get("leeway") or (max(0.0, abs(heel) * 0.22) if abs(twa) < 70 else 0.0)), 2)
    pitch = round(float(sample.get("pitch") or (1.8 if sea_state == "wavy" else 0.6)), 2)
    rm_nm = round(max(1.0, (18.0 + 38.0) * 9.81 * 0.42 * math.sin(math.radians(max(1.0, abs(heel))))), 1)
    return {
        "sog": round(sog, 2), "stw": round(stw, 2), "cog": round(cog, 1), "hdg": round(hdg, 1), "vmg": vmg,
        "twd": round(twd, 1), "tws": round(tws, 2), "twa": round(twa, 1), "awa": awa, "aws": aws,
        "gust_pct": float(wind_cfg.get("gust_pct") or 0.0), "shift_deg": float(wind_cfg.get("shift_deg") or 0.0),
        "heel": round(heel, 1), "pitch": pitch, "leeway": leeway, "rudder": round(rudder, 1),
        "rm_nm": rm_nm, "hr_bpm": int(sample.get("hr_bpm") or sample.get("avg_hr") or 0), "sea_state": sea_state, "boat_class": boat_class,
    }

def build_athlete_training_plan(samples: List[Dict]) -> Dict:
    if not samples:
        return {"samples": 0, "focus": ["Нет точек гонки для разбора"]}
    avg_heel = sum(abs(x["heel"]) for x in samples) / len(samples)
    max_rud = max(abs(x["rudder"]) for x in samples)
    avg_leeway = sum(x["leeway"] for x in samples) / len(samples)
    max_tws = max(x["tws"] for x in samples)
    focus = []
    if avg_heel > 12.0:
        focus.append(f"Средний крен {avg_heel:.1f}° выше коридора 8–12°: отрабатывать откренивание и сброс каретки/оттяжки (upwind_trim_guide_v1)")
    elif avg_heel < 8.0:
        focus.append(f"Недокрен {avg_heel:.1f}° (< 8°): догрузить подветренный борт для уменьшения смоченной поверхности (Эльвстрем)")
    if max_rud > 12.0:
        focus.append(f"Пиковый угол руля {max_rud:.1f}°: переносить поворот на работу весом корпуса (downwind_1v1 / upwind_1v1)")
    if avg_leeway > 3.0:
        focus.append(f"Повышенный дрейф {avg_leeway:.1f}°: проверить положение шверта и не пережимать угол (Мархай)")
    if max_tws >= 15.0:
        focus.append(f"Порывы до {max_tws:.1f} уз (>= 15 уз): сначала Trim Response под расширенный AWA, затем плавное приведение (heavy_puff_guide_v1)")
    if not focus:
        focus.append("Баланс крена, руля и дрейфа в рабочем коридоре — усложнить упражнение дуэлью 1×1")
    return {"samples": len(samples), "avg_heel": round(avg_heel, 1), "max_rudder": round(max_rud, 1), "avg_leeway": round(avg_leeway, 2), "focus": focus, "ts": time.strftime("%Y-%m-%d %H:%M:%S")}

import json, math, time
from pathlib import Path
from typing import Dict, List

REG_PATH = Path("rules_base/Rules_Base_race_analyzer_Full.json")

def classify_water_state(pitch_series: List[float]) -> str:
    if len(pitch_series) < 2:
        return "normal"
    mean = sum(pitch_series) / len(pitch_series)
    sd = math.sqrt(sum((x - mean) ** 2 for x in pitch_series) / len(pitch_series))
    if sd < 0.8:
        return "smooth"
    if sd <= 2.0:
        return "normal"
    return "wavy"

def quarantine_and_filter(samples: List[Dict]) -> Dict:
    clean, shadow_cnt, impeller_faults = [], 0, 0
    for i, s in enumerate(samples):
        stw = float(s.get("stw") or s.get("sog") or 0.0)
        sog = float(s.get("sog") or 0.0)
        if sog > 1.5 and stw < sog * 0.72:
            impeller_faults += 1
            continue
        if int(s.get("wind_shadow") or 0) == 1:
            shadow_cnt += 1
            continue
        clean.append(s)
    total = max(1, len(samples))
    return {"clean": clean, "shadow_pct": round(100.0 * shadow_cnt / total, 1), "impeller_faults": impeller_faults}

def run_engineering_debrief(samples: List[Dict], boat_class: str = "Оптимист") -> Dict:
    q = quarantine_and_filter(samples)
    pts = q["clean"]
    if not pts:
        return {"ok": False, "quarantine": q, "verdict": "Все точки отбракованы карантином датчиков или тенью"}
    water = classify_water_state([float(x.get("pitch") or 0.0) for x in pts])
    avg_stw = sum(float(x.get("stw") or x.get("sog") or 0.0) for x in pts) / len(pts)
    avg_sog = sum(float(x.get("sog") or 0.0) for x in pts) / len(pts)
    avg_rud = sum(abs(float(x.get("rudder") or 0.0)) for x in pts) / len(pts)
    avg_heel = sum(abs(float(x.get("heel") or 0.0)) for x in pts) / len(pts)
    avg_shift = sum(float(x.get("shift_deg") or 0.0) for x in pts) / len(pts)
    strengths, risks = [], []
    if q["shadow_pct"] <= 5.0:
        strengths.append(f"wind_shadow: {q['shadow_pct']}% дистанции (норма <= 3–5%, чистый воздух)")
    else:
        risks.append({"metric": "wind_shadow", "bucket": "тактика", "note": f"{q['shadow_pct']}% времени в ветровой тени (> 5%) — выходить из плотного трафика"})
    if 2.0 <= avg_rud <= 4.0:
        strengths.append(f"rudder: рабочее приведение {avg_rud:.1f}° (оптимум 2–4°)")
    elif avg_rud > 6.0:
        risks.append({"metric": "rudder", "bucket": "лодка / техника", "note": f"Средний руль {avg_rud:.1f}° (> 6–8°): дисбаланс ЦП/крена или переруливание"})
    elif avg_rud < 0.5:
        risks.append({"metric": "rudder", "bucket": "лодка", "note": f"Руль {avg_rud:.1f}° («мёртвый» руль): растёт дрейф leeway, проверить центровку"})
    if avg_shift > 0:
        strengths.append(f"shift_deg: положительная фаза +{avg_shift:.1f}° (работа по заходам)")
    else:
        risks.append({"metric": "shift_deg", "bucket": "тактика", "note": f"Средний сдвиг {avg_shift:.1f}° <= 0: запаздывание с поворотом на заходах"})
    if abs(avg_sog - avg_stw) > 0.35:
        risks.append({"metric": "SOG vs STW", "bucket": "тактика", "note": f"Расхождение SOG {avg_sog:.2f} и STW {avg_stw:.2f} уз — учитывать полосу течения"})
    return {
        "ok": True, "ts": time.strftime("%Y-%m-%d %H:%M:%S"), "boat_class": boat_class,
        "water_state": water, "channels_count": 19,
        "quarantine": {"clean_points": len(pts), "shadow_pct": q["shadow_pct"], "impeller_faults": q["impeller_faults"]},
        "avg_heel": round(avg_heel, 1), "avg_rudder": round(avg_rud, 1),
        "strengths": strengths, "risks": risks,
        "calibration_scripts": ["1. Лаг SOG/STW (180°, k_STW)", "2. Компас HDG/COG, латентность GPS и leeway K", "3. Ветровой блок AWA/upwash/AWS >110°", "4. Нули heel/pitch/rudder и RM", "5. Валидация wind_shadow и water_state"],
    }
