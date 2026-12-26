import math, time
from typing import Dict, List

def enrich_sample(sample: Dict, wind_cfg: Dict, boat_class: str = "Оптимист", sea_state: str = "normal") -> Dict:
    sog = float(sample.get("sog") or 0.0)
    stw = float(sample.get("stw") or sog)
    hdg = float(sample.get("hdg") or 0.0)
    cog = float(sample.get("cog") or hdg)
    heel = float(sample.get("heel") or 0.0)
    rudder = float(sample.get("rudder") or 0.0)
    twd = float(sample.get("twd") or wind_cfg.get("wind_dir_deg") or 0.0)
    tws = float(sample.get("tws") or wind_cfg.get("wind_speed_kts") or 12.0)
    twa = float(sample.get("twa") or ((hdg - twd + 540.0) % 360.0 - 180.0))
    rad = math.radians(abs(twa))
    aws = round(math.hypot(tws + stw * math.cos(rad), stw * math.sin(rad)), 2)
    awa = round(math.degrees(math.atan2(tws * math.sin(rad), stw + tws * math.cos(rad))), 1)
    if twa < 0:
        awa = -awa
    vmg = round(sog * math.cos(rad), 2)
    leeway = round(float(sample.get("leeway") or (max(0.0, abs(heel) * 0.22) if abs(twa) < 70 else 0.0)), 2)
    pitch = round(float(sample.get("pitch") or (1.8 if sea_state == "wavy" else 0.6)), 2)
    rm_nm = round(max(1.0, (18.0 + 38.0) * 9.81 * 0.42 * math.sin(math.radians(max(1.0, abs(heel))))), 1)
    return {
        "sog": round(sog, 2), "stw": round(stw, 2), "cog": round(cog, 1), "hdg": round(hdg, 1), "vmg": vmg,
        "twd": round(twd, 1), "tws": round(tws, 2), "twa": round(twa, 1), "awa": awa, "aws": aws,
        "gust_pct": float(wind_cfg.get("gust_pct") or 0.0), "shift_deg": float(wind_cfg.get("shift_deg") or 0.0),
        "heel": round(heel, 1), "pitch": pitch, "leeway": leeway, "rudder": round(rudder, 1),
        "rm_nm": rm_nm, "hr_bpm": int(sample.get("hr_bpm") or 0), "sea_state": sea_state, "boat_class": boat_class,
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
