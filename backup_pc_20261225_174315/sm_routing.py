import math
from sm_wind_polar import bilinear_polar_speed

def _spherical_step(lat_deg: float, lon_deg: float, brg_deg: float, dist_nm: float) -> tuple:
    R_nm = 3440.065
    ang_dist = dist_nm / R_nm
    lat1, lon1, brg = math.radians(lat_deg), math.radians(lon_deg), math.radians(brg_deg)
    lat2 = math.asin(math.sin(lat1) * math.cos(ang_dist) + math.cos(lat1) * math.sin(ang_dist) * math.cos(brg))
    lon2 = lon1 + math.atan2(math.sin(brg) * math.sin(ang_dist) * math.cos(lat1), math.cos(ang_dist) - math.sin(lat1) * math.sin(lat2))
    return math.degrees(lat2), (math.degrees(lon2) + 540.0) % 360.0 - 180.0

def _spherical_dist_brg(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple:
    R_nm = 3440.065
    p1, p2, dp, dl = math.radians(lat1), math.radians(lat2), math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl * 0.5) ** 2)
    dist_nm = 2.0 * R_nm * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return dist_nm, (math.degrees(math.atan2(y, x)) + 360.0) % 360.0

def isochrone_weather_routing(
    start_lat: float, start_lon: float, finish_lat: float, finish_lon: float,
    tws_grid: list, twa_grid: list, speed_matrix: list,
    wind_field_fn=None, is_navigable_fn=None,
    dt_hours: float = 0.5, max_steps: int = 72, angle_step_deg: int = 5,
    num_sectors: int = 72, tack_penalty_sec: float = 45.0, gybe_penalty_sec: float = 35.0,
) -> dict:
    tot_nm, base_brg = _spherical_dist_brg(start_lat, start_lon, finish_lat, finish_lon)
    if tot_nm < 0.05:
        return {"ok": True, "total_gc_dist_nm": 0.0, "eta_hours": 0.0, "total_maneuvers": 0, "route": []}
    nodes = [(start_lat, start_lon, -1, 0, base_brg, 0.0, 0.0, 0.0, 0)]
    front = [0]
    best_idx, best_t = -1, 1e9
    for step in range(1, max_steps + 1):
        cands = []
        for pi in front:
            plat, plon, _, _, prev_hdg, _, prev_twa, prev_t, prev_man = nodes[pi]
            rem_nm, brg_f = _spherical_dist_brg(plat, plon, finish_lat, finish_lon)
            twd, tws, cdir, ckts = wind_field_fn(plat, plon, prev_t) if wind_field_fn else ((base_brg + 25.0) % 360.0, 12.0, 0.0, 0.0)
            for delta in range(-135, 136, angle_step_deg):
                hdg = (brg_f + delta + 360.0) % 360.0
                twa = ((twd - hdg + 540.0) % 360.0) - 180.0
                if abs(twa) < float(twa_grid[0]):
                    continue
                pen_hrs, m_inc = 0.0, 0
                if step > 1 and (prev_twa * twa < 0.0):
                    is_tack = (abs(prev_twa) + abs(twa)) * 0.5 < 90.0
                    pen_hrs = (tack_penalty_sec if is_tack else gybe_penalty_sec) / 3600.0
                    m_inc = 1
                eff_dt = dt_hours - pen_hrs
                if eff_dt <= 0.02:
                    continue
                vb = bilinear_polar_speed(tws, abs(twa), tws_grid, twa_grid, speed_matrix)
                vn = vb * math.cos(math.radians(hdg)) + ckts * math.cos(math.radians(cdir))
                ve = vb * math.sin(math.radians(hdg)) + ckts * math.sin(math.radians(cdir))
                sog = math.hypot(vn, ve)
                if sog < 0.1:
                    continue
                cog = (math.degrees(math.atan2(ve, vn)) + 360.0) % 360.0
                step_nm = sog * eff_dt
                brg_diff = abs(((cog - brg_f + 540.0) % 360.0) - 180.0)
                if step_nm >= rem_nm and brg_diff <= 15.0:
                    if is_navigable_fn and not is_navigable_fn(plat, plon, finish_lat, finish_lon):
                        continue
                    arr_t = prev_t + pen_hrs + (rem_nm / sog)
                    ni = len(nodes)
                    nodes.append((finish_lat, finish_lon, pi, step, hdg, tws, twa, arr_t, prev_man + m_inc))
                    if arr_t < best_t:
                        best_t, best_idx = arr_t, ni
                    continue
                nlat, nlon = _spherical_step(plat, plon, cog, step_nm)
                if is_navigable_fn and not is_navigable_fn(plat, plon, nlat, nlon):
                    continue
                nrem, b_from_f = _spherical_dist_brg(finish_lat, finish_lon, nlat, nlon)
                cands.append((tot_nm - nrem, b_from_f, nlat, nlon, pi, step, hdg, tws, twa, prev_t + dt_hours, prev_man + m_inc))
        if best_idx != -1 or not cands:
            break
        sec_best = {}
        sec_w = 360.0 / float(num_sectors)
        for cd in cands:
            sid = int(cd[1] // sec_w) % num_sectors
            if sid not in sec_best or cd[0] > sec_best[sid][0]:
                sec_best[sid] = cd
        front = []
        for cd in sec_best.values():
            front.append(len(nodes))
            nodes.append((cd[2], cd[3], cd[4], cd[5], cd[6], cd[7], cd[8], cd[9], cd[10]))
    if best_idx == -1 and front:
        best_idx = min(front, key=lambda idx: _spherical_dist_brg(nodes[idx][0], nodes[idx][1], finish_lat, finish_lon)[0])
        best_t = nodes[best_idx][7]
    route, ci = [], best_idx
    tot_man = nodes[best_idx][8] if best_idx != -1 else 0
    while ci != -1:
        la, lo, pi, st_n, hd, tw, ta, tm, mn = nodes[ci]
        route.append({"step": st_n, "time_hrs": round(tm, 2), "lat": round(la, 6), "lon": round(lo, 6), "heading_deg": round(hd, 1), "tws_kts": round(tw, 1), "twa_deg": round(ta, 1), "maneuvers": mn})
        ci = pi
    route.reverse()
    return {"ok": True, "reached_finish": best_idx != -1 and nodes[best_idx][0] == finish_lat and nodes[best_idx][1] == finish_lon, "total_gc_dist_nm": round(tot_nm, 2), "eta_hours": round(best_t, 2), "total_maneuvers": tot_man, "waypoints_count": len(route), "route": route}