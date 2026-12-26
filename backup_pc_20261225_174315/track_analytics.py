import math
from database import DEFAULT_BOAT_CLASSES

def _hav_m(lat1, lon1, lat2, lon2):
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))

def _brg_deg(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360.0) % 360.0

def _ang_diff(a, b):
    return ((a - b + 540.0) % 360.0) - 180.0

def enrich_points(raw_pts: list) -> list:
    pts = []
    for i, p in enumerate(raw_pts or []):
        lat, lon = float(p.get("lat") or 0.0), float(p.get("lon") or 0.0)
        if lat == 0.0 or lon == 0.0: continue
        ts = float(p.get("ts") or i)
        if ts > 1e11: ts /= 1000.0
        sog = float(p.get("sog") or p.get("sog_kts") or 0.0)
        cog = float(p.get("cog") or p.get("cog_deg") or 0.0)
        heel = float(p.get("heel") or 0.0)
        if pts:
            prev = pts[-1]
            dt = max(0.2, ts - prev["ts"])
            dist = _hav_m(prev["lat"], prev["lon"], lat, lon)
            if dist > 0.2:
                if sog <= 0.01: sog = (dist / dt) / 0.5144
                if cog == 0.0: cog = _brg_deg(prev["lat"], prev["lon"], lat, lon)
        pts.append({"idx": len(pts), "lat": lat, "lon": lon, "ts": ts, "sog": sog, "cog": cog, "heel": heel})
    return pts

def detect_maneuvers(pts: list, wind_dir: float, loa_m: float) -> dict:
    tacks, gybes, capsizes = [], [], []
    n = len(pts)
    for p in pts:
        if abs(p["heel"]) >= 75.0 and (not capsizes or p["ts"] - capsizes[-1]["ts"] > 20.0):
            capsizes.append({"type": "CAPSIZE", "idx": p["idx"], "lat": p["lat"], "lon": p["lon"], "ts": p["ts"]})
    i = 2
    while i < n - 3:
        p_before, p_after = pts[i - 2], pts[i + 2]
        d1 = _ang_diff(p_before["cog"], wind_dir)
        d2 = _ang_diff(p_after["cog"], wind_dir)
        turn = abs(_ang_diff(p_after["cog"], p_before["cog"]))
        is_tack = (turn >= 50.0 and abs(d1) < 95.0 and abs(d2) < 95.0 and (d1 * d2) < 0)
        l1 = _ang_diff(p_before["cog"], (wind_dir + 180.0) % 360.0)
        l2 = _ang_diff(p_after["cog"], (wind_dir + 180.0) % 360.0)
        is_gybe = (not is_tack and turn >= 55.0 and abs(l1) < 95.0 and abs(l2) < 95.0 and (l1 * l2) < 0)
        if is_tack or is_gybe:
            v_entry = max(0.5, sum(x["sog"] for x in pts[max(0, i - 3):i]) / min(3, i))
            win = pts[max(0, i - 1):min(n, i + 4)]
            v_min = min(x["sog"] for x in win)
            loss_pct = round(max(0.0, (v_entry - v_min) / v_entry * 100.0), 1)
            rec_sec = 0.0
            for k in range(i + 1, min(n, i + 25)):
                if pts[k]["sog"] >= v_entry * 0.92:
                    rec_sec = round(pts[k]["ts"] - pts[i]["ts"], 1)
                    break
            if rec_sec == 0.0: rec_sec = round(pts[min(n - 1, i + 10)]["ts"] - pts[i]["ts"], 1)
            lost_m = max(0.0, (v_entry - (v_entry + v_min) / 2.0) * 0.5144 * min(rec_sec, 12.0))
            lost_loa = round(lost_m / max(1.0, loa_m), 1)
            good = (loss_pct <= 22.0 and rec_sec <= 7.0)
            note = "Чистый манёвр" if good else (f"Потеря скорости {loss_pct}%, разгон {rec_sec}с (-{lost_loa} LOA)")
            ev = {"type": "TACK" if is_tack else "GYBE", "idx": pts[i]["idx"], "lat": pts[i]["lat"], "lon": pts[i]["lon"], "ts": pts[i]["ts"], "v_entry": round(v_entry, 2), "v_min": round(v_min, 2), "loss_pct": loss_pct, "recovery_sec": rec_sec, "lost_loa": lost_loa, "good": good, "note": note}
            (tacks if is_tack else gybes).append(ev)
            i += 5
        else:
            i += 1
    return {"tacks": tacks, "gybes": gybes, "capsizes": capsizes}

def analyze_track_session(raw_pts: list, boat_class: str = "Оптимист", wind_dir: float = 0.0, trim_start: int = 0, trim_end: int = 100) -> dict:
    pts = enrich_points(raw_pts)
    if len(pts) < 4:
        return {"ok": False, "error": "Недостаточно точек GPS для анализа"}
    n_all = len(pts)
    i0 = max(0, min(n_all - 2, int(n_all * max(0, trim_start) / 100.0)))
    i1 = max(i0 + 2, min(n_all, int(n_all * min(100, trim_end) / 100.0)))
    pts = pts[i0:i1]
    spec = DEFAULT_BOAT_CLASSES.get(boat_class) or {"loa": 2.31, "optimal_twa": 45.0, "target_kmh": 7.4}
    loa_m = float(spec.get("loa") or 2.31)
    man = detect_maneuvers(pts, wind_dir, loa_m)
    tot_dist_m, port_sec, stbd_sec, port_spd, stbd_spd, port_vmg, stbd_vmg = 0.0, 0.0, 0.0, [], [], [], []
    up_sec, dn_sec, up_dist, dn_dist, up_spd, dn_spd = 0.0, 0.0, 0.0, 0.0, [], []
    polar_bins = {}
    for i in range(1, len(pts)):
        p0, p1 = pts[i - 1], pts[i]
        dt = max(0.2, min(10.0, p1["ts"] - p0["ts"]))
        d = _hav_m(p0["lat"], p0["lon"], p1["lat"], p1["lon"])
        tot_dist_m += d
        rel = _ang_diff(p1["cog"], wind_dir)
        twa = abs(rel)
        vmg = p1["sog"] * math.cos(math.radians(twa))
        b_key = int(round(twa / 10.0) * 10)
        polar_bins.setdefault(b_key, []).append(p1["sog"])
        if rel >= 0:
            port_sec += dt; port_spd.append(p1["sog"]); port_vmg.append(abs(vmg))
        else:
            stbd_sec += dt; stbd_spd.append(p1["sog"]); stbd_vmg.append(abs(vmg))
        if twa <= 90.0:
            up_sec += dt; up_dist += d; up_spd.append(p1["sog"])
        else:
            dn_sec += dt; dn_dist += d; dn_spd.append(p1["sog"])
    avg_fn = lambda arr: round(sum(arr) / len(arr), 2) if arr else 0.0
    tot_sec = max(1.0, pts[-1]["ts"] - pts[0]["ts"])
    sogs = [p["sog"] for p in pts]
    heels = [abs(p["heel"]) for p in pts]
    polar = [{"twa": k, "avg_kts": avg_fn(v), "max_kts": round(max(v), 2)} for k, v in sorted(polar_bins.items()) if k >= 20]
    bad_tacks = [t for t in man["tacks"] if not t["good"]]
    tot_lost_loa = round(sum(t["lost_loa"] for t in man["tacks"]), 1)
    coach_cards = []
    if bad_tacks:
        worst = max(bad_tacks, key=lambda x: x["lost_loa"])
        coach_cards.append({"title": f"{len(bad_tacks)} из {len(man['tacks'])} оверштагов с потерей хода (-{tot_lost_loa} LOA)", "detail": worst["note"], "lat": worst["lat"], "lon": worst["lon"], "drill": "Упражнение: плавная перекладка руля без перетормаживания"})
    rec_tacks = max(2, int(up_dist / 300.0) + 2)
    if len(man["tacks"]) > rec_tacks:
        coach_cards.append({"title": f"Лишние повороты на лавировке: {len(man['tacks'])} вместо {rec_tacks}", "detail": "Правило: 2 поворота + 1 на каждые 300 м лавировки", "lat": pts[len(pts)//2]["lat"], "lon": pts[len(pts)//2]["lon"], "drill": "Держите длинный галс до захода ветра"})
    p_vmg, s_vmg = avg_fn(port_vmg), avg_fn(stbd_vmg)
    if abs(p_vmg - s_vmg) >= 0.25:
        faster = "Левый галс" if p_vmg > s_vmg else "Правый галс"
        coach_cards.append({"title": f"{faster} эффективнее по VMG ({max(p_vmg, s_vmg)} vs {min(p_vmg, s_vmg)} уз)", "detail": "Проверьте симметрию набивки оттяжки гика и положение рулевого", "lat": pts[0]["lat"], "lon": pts[0]["lon"], "drill": "Сравнение скорости на галсах"})
    if not coach_cards:
        coach_cards.append({"title": "Отличная техника прохождения дистанции!", "detail": f"Потери на поворотах минимальны (-{tot_lost_loa} LOA)", "lat": pts[0]["lat"], "lon": pts[0]["lon"], "drill": "Поддерживайте стабильный крен и VMG"})
    return {"ok": True, "boat_class": boat_class, "loa_m": loa_m, "total_points": n_all, "points": pts, "summary": {"duration_sec": round(tot_sec), "distance_m": round(tot_dist_m), "avg_kts": avg_fn(sogs), "max_kts": round(max(sogs), 2), "avg_heel": avg_fn(heels), "max_heel": round(max(heels), 1), "tacks": len(man["tacks"]), "gybes": len(man["gybes"]), "capsizes": len(man["capsizes"]), "lost_loa": tot_lost_loa}, "maneuvers": man, "tacks_compare": {"port_pct": round(port_sec / max(1.0, port_sec + stbd_sec) * 100), "stbd_pct": round(stbd_sec / max(1.0, port_sec + stbd_sec) * 100), "port_kts": avg_fn(port_spd), "stbd_kts": avg_fn(stbd_spd), "port_vmg": p_vmg, "stbd_vmg": s_vmg}, "legs_compare": {"upwind_sec": round(up_sec), "downwind_sec": round(dn_sec), "upwind_m": round(up_dist), "downwind_m": round(dn_dist), "upwind_kts": avg_fn(up_spd), "downwind_kts": avg_fn(dn_spd)}, "polar": polar, "coach_cards": coach_cards}
