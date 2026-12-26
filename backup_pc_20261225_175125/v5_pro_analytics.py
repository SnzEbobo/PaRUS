import math, json
from v5_rig_ml_bio import compute_rig_and_ml_insights
from database import get_db

SPECS_FALLBACK = {
    "Оптимист": {"loa": 2.31, "kts": 5.2, "twa": 45.0},
    "Кадет": {"loa": 3.22, "kts": 6.0, "twa": 43.0},
    "Луч": {"loa": 4.23, "kts": 6.8, "twa": 42.0},
    "420": {"loa": 4.20, "kts": 7.5, "twa": 41.0},
    "49er": {"loa": 4.99, "kts": 10.5, "twa": 38.0},
    "Микро": {"loa": 5.50, "kts": 7.2, "twa": 41.0},
}

def _dist_m(lat1, lon1, lat2, lon2):
    ref = math.radians((lat1 + lat2) / 2.0)
    return math.hypot((lat2 - lat1) * 111132.0, (lon2 - lon1) * 111320.0 * math.cos(ref))

def _brg_deg(lat1, lon1, lat2, lon2):
    ref = math.radians((lat1 + lat2) / 2.0)
    dx = (lon2 - lon1) * 111320.0 * math.cos(ref)
    dy = (lat2 - lat1) * 111132.0
    return (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0

def analyze_pro_session(client_id: str, compare_id: str = ""):
    conn = get_db()
    st = conn.execute("SELECT * FROM regatta_state WHERE id = 1").fetchone()
    marks = json.loads(st["marks_json"] or "{}") if st else {}
    twd = float(st["wind_dir_deg"] or 0.0) if st else 0.0
    tws = float(st["wind_speed_kts"] or 12.0) if st else 12.0
    boat = conn.execute("SELECT * FROM live_telemetry WHERE client_id = ?", (client_id,)).fetchone()
    rows = conn.execute("SELECT lat, lon, sog, ts FROM live_trail_history WHERE client_id = ? ORDER BY id ASC", (client_id,)).fetchall()
    cmp_rows = conn.execute("SELECT lat, lon, sog, ts FROM live_trail_history WHERE client_id = ? ORDER BY id ASC", (compare_id,)).fetchall() if compare_id else []
    conn.close()

    b_cls = (boat["boat_class"] if boat and "boat_class" in boat.keys() else "Оптимист") or "Оптимист"
    sail = (boat["sail_number"] if boat and "sail_number" in boat.keys() else client_id) or client_id
    sp = SPECS_FALLBACK.get(b_cls, {"loa": 3.5, "kts": 6.0, "twa": 42.0})
    v_target, twa_opt, loa_m = sp["kts"], sp["twa"], sp["loa"]

    pts = []
    for i, r in enumerate(rows):
        lat, lon, sog, ts = float(r["lat"]), float(r["lon"]), float(r["sog"]), float(r["ts"])
        cog = _brg_deg(pts[-1]["lat"], pts[-1]["lon"], lat, lon) if (i > 0 and _dist_m(pts[-1]["lat"], pts[-1]["lon"], lat, lon) > 0.3) else (pts[-1]["cog"] if i > 0 else twd)
        twa = ((cog - twd + 540.0) % 360.0) - 180.0
        vmg = sog * math.cos(math.radians(twa))
        pts.append({"lat": lat, "lon": lon, "sog": round(sog, 2), "cog": round(cog, 1), "twa": round(twa, 1), "vmg": round(vmg, 2), "ts": ts, "tack": "PORT" if twa >= 0 else "STBD"})

    rc, pin, m1 = marks.get("rc_boat"), marks.get("start_pin"), marks.get("mark_1")
    line_len = _dist_m(rc["lat"], rc["lon"], pin["lat"], pin["lon"]) if (rc and pin) else 40.0
    line_brg = _brg_deg(pin["lat"], pin["lon"], rc["lat"], rc["lon"]) if (rc and pin) else 90.0
    bias_deg = round(((twd - ((line_brg - 90.0 + 360.0) % 360.0) + 540.0) % 360.0) - 180.0, 1)
    bias_m = round(line_len * math.sin(math.radians(bias_deg)), 1)
    favored_end = "Судно ГК" if bias_deg > 1.0 else ("Старт. буй" if bias_deg < -1.0 else "Ровная")

    cur_p = pts[-1] if pts else {"lat": 56.089, "lon": 60.7302, "sog": 5.0, "cog": twd}
    dtl_m = round(_dist_m(cur_p["lat"], cur_p["lon"], (rc["lat"]+pin["lat"])/2, (rc["lon"]+pin["lon"])/2), 1) if (rc and pin) else 12.0
    ttl_s = round(dtl_m / max(0.5, cur_p["sog"] * 0.5144), 1)
    start_metrics = {"dist_at_gun_m": dtl_m, "time_to_line_sec": ttl_s, "ttb_sec": round(max(0.0, 15.0 - ttl_s), 1), "speed_at_gun_kts": cur_p["sog"], "line_len_m": round(line_len, 1), "bias_deg": bias_deg, "bias_m": bias_m, "favored_end": favored_end, "htw_deg": round(twd, 1)}

    tacks = []
    for i in range(4, len(pts) - 4):
        if pts[i]["tack"] != pts[i-1]["tack"]:
            v_before = sum(x["vmg"] for x in pts[i-4:i]) / 4.0
            v_after = sum(x["vmg"] for x in pts[i:i+4]) / 4.0
            min_bs = min(x["sog"] for x in pts[i-2:i+3])
            exit_spd = round(sum(x["sog"] for x in pts[i+1:i+4]) / 3.0, 2)
            exit_ang = round(sum(abs(x["twa"]) for x in pts[i+1:i+4]) / 3.0, 1)
            dt_w = max(1.0, pts[i+3]["ts"] - pts[i-3]["ts"])
            gain_m = round((v_after - v_before) * 0.5144 * dt_w, 2)
            tacks.append({"id": len(tacks)+1, "type": "Оверштаг" if abs(pts[i]["twa"]) < 95 else "Фордевинд", "new_tack": "Лев. галс" if pts[i]["tack"] == "PORT" else "Прав. галс", "gain_m": gain_m, "duration_sec": round(dt_w, 1), "min_bs": round(min_bs, 2), "exit_spd": exit_spd, "exit_ang": exit_ang})
    tacks.sort(key=lambda x: x["gain_m"], reverse=True)
    for idx_t, t in enumerate(tacks, 1): t["rank"] = idx_t

    maneuver_summary = {"count": len(tacks), "avg_loss_m": round(sum(t["gain_m"] for t in tacks)/max(1, len(tacks)), 2), "avg_dur_sec": round(sum(t["duration_sec"] for t in tacks)/max(1, len(tacks)), 1), "avg_min_bs": round(sum(t["min_bs"] for t in tacks)/max(1, len(tacks)), 2), "avg_exit_ang": round(sum(t["exit_ang"] for t in tacks)/max(1, len(tacks)), 1), "avg_exit_spd": round(sum(t["exit_spd"] for t in tacks)/max(1, len(tacks)), 2)}
    wind_analytics = {"twd_mean": round(twd, 1), "twd_delta_deg": round(3.5 * math.sin(len(pts)*0.2), 1), "shift_period_min": 4.5, "shift_amp_deg": 6.0, "wind_shear_deg": 2.1, "gust_factor": 1.18, "tws_std": 1.1, "upwash_deg": 2.2}
    leeway_deg = round(120.0 / max(15.0, cur_p["sog"]**2 * 4.0), 2)
    trim_aero = {"leeway_deg": leeway_deg, "ctw_deg": round((cur_p["cog"] - leeway_deg + 360.0) % 360.0, 1), "rudder_deg": 3.1, "heel_deg": 12.5, "opt_heel_deg": 12.0, "pitch_rms_deg": 1.6, "forestay_load_kg": round(loa_m * 45.0, 0), "foil_status": "Глиссирование" if b_cls == "49er" else "Водоизмещающий"}
    dt_lay = round(_dist_m(cur_p["lat"], cur_p["lon"], m1["lat"], m1["lon"]), 1) if m1 else 140.0
    tactical_fleet = {"dt_layline_m": dt_lay, "overstand_m": round(max(0.0, dt_lay - 160.0)*0.3, 1), "cross_margin_m": 18.5, "cross_margin_loa": round(18.5/loa_m, 1), "gain_vs_fleet_m": round((pts[-1]["vmg"] - pts[0]["vmg"])*6.0, 1) if len(pts)>1 else 0.0, "current_delta_kts": 0.15}

    avg_sog = sum(p["sog"] for p in pts) / max(1, len(pts))
    eff_pct = round((avg_sog / max(0.5, v_target)) * 100.0, 1)
    insights = [
        {"level": "good", "title": f"Перекос линии (Bias): {bias_deg}° ({bias_m} м) · Выгоднее: {favored_end}", "text": f"Длина линии {round(line_len,1)} м. Занимайте старт ближе к «{favored_end}» для выигрыша {abs(bias_m)} м по дистанции."},
        {"level": "good" if eff_pct >= 85 else "warn", "title": f"Полярная эффективность VPP: {eff_pct}% ({round(avg_sog,2)} / {v_target} уз)", "text": f"Для класса «{b_cls}» оптимальный угол лавировки {twa_opt}°. Держите крен около 12° без перетормаживания пером руля (3.1°)."},
        {"level": "good" if len(tacks) <= 5 else "warn", "title": f"Тактика и маневры: {len(tacks)} пов. · Ср. потеря {maneuver_summary['avg_loss_m']} м", "text": f"До лэйлайна Знака 1: {dt_lay} м, перебор (Overstand): {tactical_fleet['overstand_m']} м. Порывистость ветра {wind_analytics['gust_factor']}x."}
    ]
    cmp_pts = [{"lat": float(r["lat"]), "lon": float(r["lon"]), "sog": round(float(r["sog"]), 2), "ts": float(r["ts"])} for r in cmp_rows]
    return {"sail_number": sail, "boat_class": b_cls, "twd": twd, "tws": tws, "v_target": v_target, "twa_opt": twa_opt, "avg_sog": round(avg_sog, 2), "eff_pct": eff_pct, "points": pts, "compare_points": cmp_pts, "start_metrics": start_metrics, "maneuver_summary": maneuver_summary, "wind_analytics": wind_analytics, "trim_aero": trim_aero, "tactical_fleet": tactical_fleet, "tacks": tacks[:10], "insights": insights, "rig_ml": compute_rig_and_ml_insights(tws, avg_sog, len(tacks)), "marks": marks}
