import math
from sm_wind_polar import *
from sm_track_kalman import *
from sm_routing import *

def compute_laylines_and_intersection(
    boat_lat: float, boat_lon: float, hdg_deg: float, sog_kts: float,
    mark_lat: float, mark_lon: float, twd_deg: float,
    opt_twa_deg: float = 42.0, leg_type: str = "UPWIND"
) -> dict:
    m_lat, m_lon = 111132.0, 111320.0 * math.cos(math.radians(mark_lat))
    bx, by = (boat_lon - mark_lon) * m_lon, (boat_lat - mark_lat) * m_lat
    if leg_type.upper() == "DOWNWIND":
        base_brg = twd_deg % 360.0
        spread = abs(180.0 - float(opt_twa_deg))
    else:
        base_brg = (twd_deg + 180.0) % 360.0
        spread = abs(float(opt_twa_deg))
    brg_stbd = (base_brg - spread + 360.0) % 360.0
    brg_port = (base_brg + spread + 360.0) % 360.0

    def _hit(r_brg):
        dxb, dyb = math.sin(math.radians(hdg_deg)), math.cos(math.radians(hdg_deg))
        dxr, dyr = math.sin(math.radians(r_brg)), math.cos(math.radians(r_brg))
        det = dxb * dyr - dyb * dxr
        if abs(det) < 1e-5:
            return None
        tb, tr = (-bx * dyr + by * dxr) / det, (-bx * dyb + by * dxb) / det
        if tb >= 0.0 and tr >= 0.0:
            ix, iy = bx + tb * dxb, by + tb * dyb
            return {
                "lat": round(mark_lat + iy / m_lat, 7),
                "lon": round(mark_lon + ix / m_lon, 7),
                "dist_to_layline_m": round(tb, 1),
                "time_to_layline_sec": round(tb / max(0.2, sog_kts * 0.514444), 1),
            }
        return None

    return {
        "leg_type": leg_type.upper(),
        "stbd_layline_brg": round(brg_stbd, 1),
        "port_layline_brg": round(brg_port, 1),
        "hit_stbd": _hit(brg_stbd),
        "hit_port": _hit(brg_port),
    }
def compute_distance_ladder(boats: list, mark_lat: float, mark_lon: float, twd_deg: float, leg_type: str = "UPWIND") -> list:
    m_lat, m_lon = 111132.0, 111320.0 * math.cos(math.radians(mark_lat))
    sgn = 1.0 if leg_type.upper() == "UPWIND" else -1.0
    un, ue = sgn * math.cos(math.radians(twd_deg)), sgn * math.sin(math.radians(twd_deg))
    ranked = [{"sail_number": b.get("sail_number"), "helm_name": b.get("helm_name", ""), "dtg_wind_m": round(-(((float(b["lon"]) - mark_lon) * m_lon) * ue + ((float(b["lat"]) - mark_lat) * m_lat) * un), 1)} for b in boats]
    ranked.sort(key=lambda r: r["dtg_wind_m"])
    lead = ranked[0]["dtg_wind_m"] if ranked else 0.0
    for idx, r in enumerate(ranked, start=1):
        r["ladder_rank"] = idx
        r["gap_to_leader_m"] = round(r["dtg_wind_m"] - lead, 1)
    return ranked

def _norm_pts(pts: list) -> tuple:
    n = len(pts)
    cx, cy = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    sc = math.sqrt(2.0) / max(1e-9, sum(math.hypot(p[0] - cx, p[1] - cy) for p in pts) / n)
    return [((p[0] - cx) * sc, (p[1] - cy) * sc) for p in pts], [[sc, 0.0, -sc * cx], [0.0, sc, -sc * cy], [0.0, 0.0, 1.0]], [[1.0 / sc, 0.0, cx], [0.0, 1.0 / sc, cy], [0.0, 0.0, 1.0]]

def _mm3(A: list, B: list) -> list:
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]

def _gauss(M: list, rhs: list) -> list:
    n, A, b = len(rhs), [r[:] for r in M], rhs[:]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(A[r][i]))
        A[i], A[piv], b[i], b[piv] = A[piv], A[i], b[piv], b[i]
        if abs(A[i][i]) < 1e-14:
            continue
        for r in range(i + 1, n):
            f = A[r][i] / A[i][i]
            for c in range(i, n):
                A[r][c] -= f * A[i][c]
            b[r] -= f * b[i]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (b[i] - sum(A[i][c] * x[c] for c in range(i + 1, n))) / (A[i][i] if abs(A[i][i]) > 1e-14 else 1e-14)
    return x

def compute_ar_homography_dlt(gps_points: list, pixel_points: list) -> dict:
    n = len(gps_points)
    lat0, lon0 = sum(float(p[0]) for p in gps_points) / n, sum(float(p[1]) for p in gps_points) / n
    m_lat, m_lon = 111132.0, 111320.0 * math.cos(math.radians(lat0))
    w_xy = [((float(lo) - lon0) * m_lon, (float(la) - lat0) * m_lat) for la, lo in gps_points]
    p_uv = [(float(u), float(v)) for u, v in pixel_points]
    n_xy, Tw, _ = _norm_pts(w_xy)
    n_uv, _, Tpi = _norm_pts(p_uv)
    ATA = [[0.0] * 9 for _ in range(9)]
    for (x, y), (u, v) in zip(n_xy, n_uv):
        for row in ([0.0, 0.0, 0.0, -x, -y, -1.0, v * x, v * y, v], [x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y, -u]):
            for r in range(9):
                for c in range(9):
                    ATA[r][c] += row[r] * row[c]
    M_reg = [[ATA[i][j] + (1e-11 if i == j else 0.0) for j in range(9)] for i in range(9)]
    v_ev = [1.0 / 3.0] * 9
    for _ in range(40):
        w_ev = _gauss(M_reg, v_ev)
        nrm = max(1e-14, math.sqrt(sum(val * val for val in w_ev)))
        v_ev = [val / nrm for val in w_ev]
    H = _mm3(_mm3(Tpi, [[v_ev[0], v_ev[1], v_ev[2]], [v_ev[3], v_ev[4], v_ev[5]], [v_ev[6], v_ev[7], v_ev[8]]]), Tw)
    sc = H[2][2] if abs(H[2][2]) > 1e-12 else 1.0
    H = [[H[i][j] / sc for j in range(3)] for i in range(3)]
    errs = [round(math.hypot((H[0][0]*x+H[0][1]*y+H[0][2])/(H[2][0]*x+H[2][1]*y+H[2][2]) - ug, (H[1][0]*x+H[1][1]*y+H[1][2])/(H[2][0]*x+H[2][1]*y+H[2][2]) - vg), 2) for (x, y), (ug, vg) in zip(w_xy, p_uv)]
    return {"H": H, "origin": (lat0, lon0, m_lat, m_lon), "points_used": n, "rmse_px": round(math.sqrt(sum(e*e for e in errs) / n), 2), "point_errors_px": errs}

def project_gps_to_ar_pixel(ar_calib: dict, lat: float, lon: float):
    H = ar_calib["H"]
    lat0, lon0, m_lat, m_lon = ar_calib["origin"]
    x, y = (float(lon) - lon0) * m_lon, (float(lat) - lat0) * m_lat
    w = H[2][0] * x + H[2][1] * y + H[2][2]
    if w <= 1e-6:
        return None
    return {"u": round((H[0][0] * x + H[0][1] * y + H[0][2]) / w, 1), "v": round((H[1][0] * x + H[1][1] * y + H[1][2]) / w, 1)}
def calc_full_boat_metrics(lat, lon, sog, cog, mark_lat, mark_lon, aws=None, awa=None, bs=None, hdg=None, heel=0.0, leeway_k=10.0):
    rad, deg = math.radians, math.degrees
    bs_v = float(bs if bs is not None else sog)
    hdg_v = float(hdg if hdg is not None else cog)
    if aws is not None and awa is not None:
        ar = rad(float(awa))
        tws = math.sqrt(max(0.0, float(aws)**2 + float(sog)**2 - 2*float(aws)*float(sog)*math.cos(ar)))
        twa_r = math.atan2(float(aws)*math.sin(ar), float(aws)*math.cos(ar) - float(sog))
        twa = deg(twa_r)
        twd = (hdg_v + twa) % 360.0
    else:
        tws, twa, twd = 12.0, ((cog + 180.0) % 360.0) - 180.0, 0.0
        twa_r = rad(twa)
    sx, sy = float(sog)*math.sin(rad(cog)), float(sog)*math.cos(rad(cog))
    bx, by = bs_v*math.sin(rad(hdg_v)), bs_v*math.cos(rad(hdg_v))
    dx, dy = sx - bx, sy - by
    drift = math.hypot(dx, dy)
    set_deg = deg(math.atan2(dx, dy)) % 360.0
    leeway = (leeway_k * float(heel)) / (bs_v**2) if bs_v > 0.5 else 0.0
    dlat = float(mark_lat) - float(lat)
    dlon = (float(mark_lon) - float(lon)) * math.cos(rad((float(lat) + float(mark_lat)) / 2.0))
    dist_nm = 60.0 * math.hypot(dlat, dlon)
    brg = deg(math.atan2(dlon, dlat)) % 360.0
    vmg = float(sog) * math.cos(twa_r)
    vmc = float(sog) * math.cos(rad(float(cog) - brg))
    sin_dc = max(-1.0, min(1.0, (drift * math.sin(rad(set_deg - brg))) / max(0.1, bs_v)))
    cts = (brg - deg(math.asin(sin_dc))) % 360.0
    return {'tws': round(tws, 2), 'twa': round(twa, 1), 'twd': round(twd, 1), 'drift': round(drift, 2), 'set': round(set_deg, 1), 'leeway': round(leeway, 2), 'dist_nm': round(dist_nm, 3), 'brg': round(brg, 1), 'vmg': round(vmg, 2), 'vmc': round(vmc, 2), 'cts': round(cts, 1)}

class StreamKalman1D:
    def __init__(self, dt=1.0, q=0.15, r=0.8):
        self.dt, self.q, self.r = dt, q, r
        self.x0, self.x1 = None, 0.0
        self.p00, self.p01, self.p10, self.p11 = 10.0, 0.0, 0.0, 10.0

    def step(self, z, q_mult=1.0):
        if z is None:
            if self.x0 is not None:
                self.x0 += self.x1 * self.dt
            return self.x0
        if self.x0 is None:
            self.x0 = float(z)
            return self.x0
        dt, q, r = self.dt, self.q * q_mult, self.r
        x0_p = self.x0 + self.x1 * dt
        p00_p = self.p00 + dt * (self.p10 + self.p01) + dt * dt * self.p11 + 0.25 * (dt ** 4) * q
        p01_p = self.p01 + dt * self.p11 + 0.5 * (dt ** 3) * q
        p10_p = self.p10 + dt * self.p11 + 0.5 * (dt ** 3) * q
        p11_p = self.p11 + (dt ** 2) * q
        s = p00_p + r
        k0, k1 = p00_p / s, p10_p / s
        y = float(z) - x0_p
        self.x0 = x0_p + k0 * y
        self.x1 = self.x1 + k1 * y
        self.p00, self.p01 = (1.0 - k0) * p00_p, (1.0 - k0) * p01_p
        self.p10, self.p11 = p10_p - k1 * p00_p, p11_p - k1 * p01_p
        return self.x0

BOAT_FILTERS = {}
MAST_HEIGHTS = {"Оптимист": 2.35, "Кадет": 3.85, "Луч": 4.95, "420": 5.30, "49er": 7.20, "Микро": 6.40}

def process_boat_telemetry_pipeline(boat_id, boat_class, lat, lon, sog, cog, mark_lat, mark_lon,
                                    aws=None, awa_deg=None, bs=None, hdg=None, heel=0.0, sea_state="CHOP"):
    st = BOAT_FILTERS.get(boat_id)
    if not st:
        bs_q, bs_r = (0.015, 0.35) if sea_state == "CHOP" else (0.03, 0.05)
        w_q, w_r = (0.25, 0.95) if sea_state == "CHOP" else (0.08, 0.40)
        st = {
            "bs": StreamKalman1D(1.0, bs_q, bs_r),
            "u": StreamKalman1D(1.0, w_q, w_r),
            "v": StreamKalman1D(1.0, w_q, w_r),
            "hdg_s": StreamKalman1D(1.0, 0.50, 1.50),
            "hdg_c": StreamKalman1D(1.0, 0.50, 1.50),
            "last_hdg": None,
            "last_heel": float(heel or 0.0),
        }
        BOAT_FILTERS[boat_id] = st

    raw_hdg = float(hdg if hdg is not None else cog)
    # 1. Adaptive Reset: при угловой скорости поворота > 8 град/с (оверштаг/фордевинд) умножаем Q ветра на 10
    turn_rate = 0.0
    if st["last_hdg"] is not None:
        turn_rate = abs(((raw_hdg - st["last_hdg"] + 540.0) % 360.0) - 180.0)
    st["last_hdg"] = raw_hdg
    q_mult = 10.0 if turn_rate > 8.0 else 1.0

    # 2. Сглаживаем первичные датчики (BS и HDG через sin/cos) ДО расчёта ветра и VMG
    bs_kf = st["bs"].step(float(bs if bs is not None else sog))
    hr = math.radians(raw_hdg)
    hs = st["hdg_s"].step(math.sin(hr))
    hc = st["hdg_c"].step(math.cos(hr))
    hdg_kf = (math.degrees(math.atan2(hs, hc)) + 360.0) % 360.0

    # 3. Компенсация качки мачты (Delta_V = omega_heel * H_mast) + векторное сглаживание ветра (U, V)
    omega_rad = math.radians(float(heel or 0.0) - st["last_heel"])
    st["last_heel"] = float(heel or 0.0)
    h_mast = MAST_HEIGHTS.get(boat_class, 4.5)
    v_mast_ms = omega_rad * h_mast
    v_mast_kts = v_mast_ms / 0.5144

    if aws is not None and awa_deg is not None:
        ar = math.radians(float(awa_deg))
        u_raw = float(aws) * math.cos(ar)
        v_raw = float(aws) * math.sin(ar) - v_mast_kts
        u_kf = st["u"].step(u_raw, q_mult=q_mult)
        v_kf = st["v"].step(v_raw, q_mult=q_mult)
        aws_kf = math.hypot(u_kf, v_kf)
        awa_kf = math.degrees(math.atan2(v_kf, u_kf))
        m = calc_full_boat_metrics(lat, lon, sog, cog, mark_lat, mark_lon, aws=aws_kf, awa=awa_kf, bs=bs_kf, hdg=hdg_kf, heel=heel)
        m["aws_kf"] = round(aws_kf, 2)
        m["awa_kf"] = round(awa_kf, 1)
    else:
        m = calc_full_boat_metrics(lat, lon, sog, cog, mark_lat, mark_lon, bs=bs_kf, hdg=hdg_kf, heel=heel)

    m["bs_kf"] = round(bs_kf, 2)
    m["hdg_kf"] = round(hdg_kf, 1)
    m["maneuver_reset"] = (q_mult > 1.0)
    return m

def calc_tactical_layline_matrix(lat, lon, mark_lat, mark_lon, twd_deg, opt_twa_deg, bs_kts, drift_kts, set_deg, cur_tack='STBD'):
    rad, deg = math.radians, math.degrees
    xm = (float(mark_lon) - float(lon)) * 111320.0 * math.cos(rad((float(lat) + float(mark_lat)) / 2.0))
    ym = (float(mark_lat) - float(lat)) * 111132.0
    hdg_stbd = (float(twd_deg) - float(opt_twa_deg) + 360.0) % 360.0
    hdg_port = (float(twd_deg) + float(opt_twa_deg)) % 360.0
    bs_ms, dr_ms = float(bs_kts) * 0.5144, float(drift_kts) * 0.5144
    dx_c, dy_c = dr_ms * math.sin(rad(set_deg)), dr_ms * math.cos(rad(set_deg))
    vgx_s, vgy_s = bs_ms * math.sin(rad(hdg_stbd)) + dx_c, bs_ms * math.cos(rad(hdg_stbd)) + dy_c
    vgx_p, vgy_p = bs_ms * math.sin(rad(hdg_port)) + dx_c, bs_ms * math.cos(rad(hdg_port)) + dy_c
    cog_s = (deg(math.atan2(vgx_s, vgy_s)) + 360.0) % 360.0
    cog_p = (deg(math.atan2(vgx_p, vgy_p)) + 360.0) % 360.0
    theta_ground = round(abs(((cog_p - cog_s + 540.0) % 360.0) - 180.0), 1)
    vgx1, vgy1 = (vgx_s, vgy_s) if cur_tack == 'STBD' else (vgx_p, vgy_p)
    vgx2, vgy2 = (vgx_p, vgy_p) if cur_tack == 'STBD' else (vgx_s, vgy_s)
    det = vgx1 * vgy2 - vgy1 * vgx2
    if abs(det) < 1e-6:
        return {'overstood': False, 't1_sec': 0.0, 't2_sec': 0.0, 'theta_ground': theta_ground}
    t1 = (xm * vgy2 - ym * vgx2) / det
    t2 = (ym * vgx1 - xm * vgy1) / det
    pt_lat = float(lat) + (vgy1 * max(0.0, t1)) / 111132.0
    pt_lon = float(lon) + (vgx1 * max(0.0, t1)) / (111320.0 * math.cos(rad(lat)))
    brg_m = (deg(math.atan2(xm, ym)) + 360.0) % 360.0
    diff_s = abs(((cog_s - brg_m + 540.0) % 360.0) - 180.0)
    diff_p = abs(((cog_p - brg_m + 540.0) % 360.0) - 180.0)
    favored = 'STBD' if diff_s <= diff_p else 'PORT'
    return {'t1_sec': round(t1, 1), 't2_sec': round(t2, 1), 'overstood': (t1 <= 0.0 or t2 <= 0.0), 'tack_lat': round(pt_lat, 6), 'tack_lon': round(pt_lon, 6), 'theta_ground': theta_ground, 'favored_tack': favored, 'd_water_m': round(bs_ms * max(0.0, t1), 1)}


def solve_current_laylines(boat_lat, boat_lon, mark_lat, mark_lon, twd, twa_opt, bs_target, drift, set_dir):
    rad, deg = math.radians, math.degrees
    ym = (float(mark_lat) - float(boat_lat)) * 60.0
    xm = (float(mark_lon) - float(boat_lon)) * 60.0 * math.cos(rad((float(boat_lat) + float(mark_lat)) / 2.0))
    hdg1 = (float(twd) - float(twa_opt)) % 360.0
    hdg2 = (float(twd) + float(twa_opt)) % 360.0
    cx = float(drift) * math.sin(rad(set_dir))
    cy = float(drift) * math.cos(rad(set_dir))
    vg1_x = float(bs_target) * math.sin(rad(hdg1)) + cx
    vg1_y = float(bs_target) * math.cos(rad(hdg1)) + cy
    vg2_x = float(bs_target) * math.sin(rad(hdg2)) + cx
    vg2_y = float(bs_target) * math.cos(rad(hdg2)) + cy
    det = vg1_x * vg2_y - vg1_y * vg2_x
    if abs(det) < 1e-6:
        return {'error': 'Parallel tacks'}
    t1 = (xm * vg2_y - ym * vg2_x) / det
    t2 = (ym * vg1_x - xm * vg1_y) / det
    cog1 = deg(math.atan2(vg1_x, vg1_y)) % 360.0
    cog2 = deg(math.atan2(vg2_x, vg2_y)) % 360.0
    sog1 = math.hypot(vg1_x, vg1_y)
    sog2 = math.hypot(vg2_x, vg2_y)
    return {'COG_stbd': round(cog1, 1), 'SOG_stbd': round(sog1, 2), 'COG_port': round(cog2, 1), 'SOG_port': round(sog2, 2), 'time_leg1_min': round(t1 * 60.0, 1), 'time_leg2_min': round(t2 * 60.0, 1), 'total_time_min': round((t1 + t2) * 60.0, 1), 'overstood': bool(t1 <= 0 or t2 <= 0)}

def calc_dual_winds(sog, cog, bs, hdg, aws, awa_deg):
    rad, deg = math.radians, math.degrees
    ar = rad(float(awa_deg))
    aws_f = float(aws)
    tws_g = math.sqrt(max(0.0, aws_f**2 + float(sog)**2 - 2*aws_f*float(sog)*math.cos(ar)))
    twa_g = deg(math.atan2(aws_f*math.sin(ar), aws_f*math.cos(ar) - float(sog)))
    twd_g = (float(cog) + twa_g) % 360.0
    tws_w = math.sqrt(max(0.0, aws_f**2 + float(bs)**2 - 2*aws_f*float(bs)*math.cos(ar)))
    twa_w = deg(math.atan2(aws_f*math.sin(ar), aws_f*math.cos(ar) - float(bs)))
    twd_w = (float(hdg) + twa_w) % 360.0
    return {'tws_g': round(tws_g, 2), 'twd_g': round(twd_g, 1), 'twa_g': round(twa_g, 1), 'tws_w': round(tws_w, 2), 'twd_w': round(twd_w, 1), 'twa_w': round(twa_w, 1)}


import rules_class_specs as rcs
def get_rules_class_spec(boat_class):
    return rcs.get_class_spec(boat_class)


import rules_class_specs as rcs
def get_rules_class_spec(boat_class):
    return rcs.get_class_spec(boat_class)


import rules_class_specs as rcs
def get_rules_class_spec(boat_class):
    return rcs.get_class_spec(boat_class)


import rules_class_specs as rcs
def get_rules_class_spec(boat_class):
    return rcs.get_class_spec(boat_class)

