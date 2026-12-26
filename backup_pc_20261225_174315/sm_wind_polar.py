import math

def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))

def _percentile(vals: list, q: float) -> float:
    s = sorted(float(v) for v in vals)
    if not s:
        return 0.0
    if len(s) == 1:
        return s[0]
    k = (len(s) - 1) * (q / 100.0)
    f = int(math.floor(k))
    c = min(len(s) - 1, f + 1)
    return s[f] + (s[c] - s[f]) * (k - f)

def _natural_cubic_spline_eval(xs: list, ys: list, x_eval: float) -> float:
    n = len(xs) - 1
    if n < 1:
        return float(ys[0]) if ys else 0.0
    h = [xs[i + 1] - xs[i] for i in range(n)]
    alpha = [0.0] * (n + 1)
    for i in range(1, n):
        alpha[i] = (3.0 / h[i]) * (ys[i + 1] - ys[i]) - (3.0 / h[i - 1]) * (ys[i] - ys[i - 1])
    l, mu, z = [1.0] + [0.0] * n, [0.0] * (n + 1), [0.0] * (n + 1)
    for i in range(1, n):
        l[i] = 2.0 * (xs[i + 1] - xs[i - 1]) - h[i - 1] * mu[i - 1]
        mu[i] = h[i] / l[i]
        z[i] = (alpha[i] - h[i - 1] * z[i - 1]) / l[i]
    l[n] = 1.0
    c, b, d = [0.0] * (n + 1), [0.0] * n, [0.0] * n
    for j in range(n - 1, -1, -1):
        c[j] = z[j] - mu[j] * c[j + 1]
        b[j] = (ys[j + 1] - ys[j]) / h[j] - h[j] * (c[j + 1] + 2.0 * c[j]) / 3.0
        d[j] = (c[j + 1] - c[j]) / (3.0 * h[j])
    idx = next((i for i in range(n) if xs[i] <= x_eval <= xs[i + 1]), 0)
    dx = x_eval - xs[idx]
    return ys[idx] + b[idx] * dx + c[idx] * (dx ** 2) + d[idx] * (dx ** 3)

def calc_true_wind_calibrated(
    aws_kts: float, awa_deg: float, stw_kts: float, hdg_deg: float,
    roll_deg: float = 0.0, pitch_deg: float = 0.0,
    roll_rate_dps: float = 0.0, pitch_rate_dps: float = 0.0,
    mast_height_m: float = 6.5, leeway_k: float = 10.0, upwash_deg: float = 0.0,
    sog_kts: float = None, cog_deg: float = None,
) -> dict:
    awa_rad = math.radians(awa_deg)
    u = -aws_kts * math.cos(awa_rad) - (-math.radians(pitch_rate_dps) * mast_height_m * 1.94384)
    v = -aws_kts * math.sin(awa_rad) - (math.radians(roll_rate_dps) * mast_height_m * 1.94384)
    phi, theta = math.radians(roll_deg), math.radians(pitch_deg)
    u_lvl = u * math.cos(theta) + (v * math.sin(phi)) * math.sin(theta)
    v_lvl = v * math.cos(phi)
    aws_lvl = math.hypot(u_lvl, v_lvl)
    awa_lvl_deg = math.degrees(math.atan2(-v_lvl, -u_lvl))
    sign_awa = 1.0 if awa_lvl_deg >= 0 else -1.0
    awa_clean_deg = awa_lvl_deg - sign_awa * upwash_deg
    leeway_deg = _clamp((leeway_k * roll_deg) / (max(0.2, float(stw_kts)) ** 2), -15.0, 15.0)
    eff_awa_rad = math.radians(abs(awa_clean_deg) - abs(leeway_deg) * (1.0 if (awa_clean_deg * leeway_deg) >= 0 else -1.0))
    tws_kts = math.sqrt(max(0.0, aws_lvl ** 2 + stw_kts ** 2 - 2.0 * aws_lvl * stw_kts * math.cos(eff_awa_rad)))
    twa_abs = 0.0 if tws_kts < 1e-4 else math.degrees(math.acos(_clamp((aws_lvl * math.cos(eff_awa_rad) - stw_kts) / tws_kts, -1.0, 1.0)))
    twa_deg = sign_awa * twa_abs
    twd_water_deg = (hdg_deg + twa_deg + 360.0) % 360.0
    tws_gnd, twd_gnd, current_kts, current_dir = tws_kts, twd_water_deg, 0.0, 0.0
    if sog_kts is not None and cog_deg is not None:
        tw_rad, cg_rad = math.radians(hdg_deg + leeway_deg), math.radians(cog_deg)
        cur_n = sog_kts * math.cos(cg_rad) - stw_kts * math.cos(tw_rad)
        cur_e = sog_kts * math.sin(cg_rad) - stw_kts * math.sin(tw_rad)
        current_kts = math.hypot(cur_n, cur_e)
        current_dir = (math.degrees(math.atan2(cur_e, cur_n)) + 360.0) % 360.0
        wind_g_n = -tws_kts * math.cos(math.radians(twd_water_deg)) + cur_n
        wind_g_e = -tws_kts * math.sin(math.radians(twd_water_deg)) + cur_e
        tws_gnd = math.hypot(wind_g_n, wind_g_e)
        twd_gnd = (math.degrees(math.atan2(-wind_g_e, -wind_g_n)) + 360.0) % 360.0
    return {
        "aws_cal_kts": round(aws_lvl, 2), "awa_cal_deg": round(awa_clean_deg, 1),
        "leeway_deg": round(leeway_deg, 2), "tws_kts": round(tws_kts, 2),
        "twa_deg": round(twa_deg, 1), "twd_deg": round(twd_water_deg, 1),
        "tws_ground_kts": round(tws_gnd, 2), "twd_ground_deg": round(twd_gnd, 1),
        "current_kts": round(current_kts, 2), "current_dir_deg": round(current_dir, 1),
    }

def bilinear_polar_speed(tws: float, twa_deg: float, tws_grid: list, twa_grid: list, speed_matrix: list) -> float:
    twa = _clamp(abs(float(twa_deg)), float(twa_grid[0]), float(twa_grid[-1]))
    w = _clamp(float(tws), float(tws_grid[0]), float(tws_grid[-1]))
    j1 = next((j for j in range(len(tws_grid) - 1) if tws_grid[j] <= w <= tws_grid[j + 1]), 0)
    j2 = min(j1 + 1, len(tws_grid) - 1)
    i1 = next((i for i in range(len(twa_grid) - 1) if twa_grid[i] <= twa <= twa_grid[i + 1]), 0)
    i2 = min(i1 + 1, len(twa_grid) - 1)
    w1, w2 = float(tws_grid[j1]), float(tws_grid[j2])
    a1, a2 = float(twa_grid[i1]), float(twa_grid[i2])
    fw = (w - w1) / (w2 - w1) if abs(w2 - w1) > 1e-6 else 0.0
    fa = (twa - a1) / (a2 - a1) if abs(a2 - a1) > 1e-6 else 0.0
    v11, v12 = float(speed_matrix[i1][j1]), float(speed_matrix[i2][j1])
    v21, v22 = float(speed_matrix[i1][j2]), float(speed_matrix[i2][j2])
    return (1.0 - fw) * ((1.0 - fa) * v11 + fa * v12) + fw * ((1.0 - fa) * v21 + fa * v22)

def build_polar_from_logs(samples: list, percentile: float = 92.0) -> dict:
    tws_bins = [4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0, 20.0]
    twa_bins = [35.0, 42.0, 52.0, 60.0, 75.0, 90.0, 110.0, 135.0, 150.0, 175.0]
    cols = []
    for w in tws_bins:
        raw_col = []
        for a in twa_bins:
            pts = [float(s["stw"]) for s in samples if abs(float(s.get("tws", 0)) - w) <= 1.2 and abs(abs(float(s.get("twa", 0))) - a) <= 4.0 and float(s.get("stw", 0)) > 0.5]
            raw_col.append(_percentile(pts, percentile) if pts else round(min(w * 0.68, 2.2 * math.sqrt(w) * (0.55 + 0.45 * math.sin(math.radians(a)))), 2))
        cols.append([round(max(0.5, _natural_cubic_spline_eval(twa_bins, raw_col, ang)), 2) for ang in twa_bins])
    speed_matrix = [[cols[j][i] for j in range(len(tws_bins))] for i in range(len(twa_bins))]
    return {"tws_grid": tws_bins, "twa_grid": twa_bins, "speed_matrix": speed_matrix, "percentile": percentile}