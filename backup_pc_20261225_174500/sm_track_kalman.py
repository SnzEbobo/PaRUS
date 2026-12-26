import math

def calc_maneuver_loss(track_points: list, wind_dir_deg: float) -> dict:
    pts = sorted(track_points, key=lambda x: float(x["t"]))
    if len(pts) < 4:
        return {"ok": False, "error": "Недостаточно точек в окне [-60с, +60с]"}
    lat0, lon0 = float(pts[0]["lat"]), float(pts[0]["lon"])
    m_lat, m_lon = 111132.0, 111320.0 * math.cos(math.radians(lat0))
    u_n, u_e = math.cos(math.radians(wind_dir_deg)), math.sin(math.radians(wind_dir_deg))
    def _xy(p): return ((float(p["lon"]) - lon0) * m_lon, (float(p["lat"]) - lat0) * m_lat)
    def _at(tt):
        for i in range(len(pts) - 1):
            t1, t2 = float(pts[i]["t"]), float(pts[i + 1]["t"])
            if t1 <= tt <= t2:
                f = (tt - t1) / max(1e-6, t2 - t1)
                x1, y1 = _xy(pts[i]); x2, y2 = _xy(pts[i + 1])
                return (x1 + (x2 - x1) * f, y1 + (y2 - y1) * f)
        return _xy(pts[0] if tt < float(pts[0]["t"]) else pts[-1])
    pm60, pm15, pp60 = _at(-60.0), _at(-15.0), _at(60.0)
    vmg_pre = ((pm15[0] - pm60[0]) * u_e + (pm15[1] - pm60[1]) * u_n) / 45.0
    if abs(vmg_pre) < 0.15:
        return {"ok": False, "error": "Слишком малый VMG до маневра"}
    sgn = 1.0 if vmg_pre >= 0 else -1.0
    v_abs = abs(vmg_pre)
    d_ideal = v_abs * 75.0
    d_actual = sgn * ((pp60[0] - pm15[0]) * u_e + (pp60[1] - pm15[1]) * u_n)
    loss_m = d_ideal - d_actual
    return {
        "ok": True, "maneuver_type": "TACK (Оверштаг)" if sgn > 0 else "GYBE (Фордевинд)",
        "vmg_pre_kts": round(v_abs * 1.94384, 2), "d_ideal_m": round(d_ideal, 1),
        "d_actual_m": round(d_actual, 1), "loss_meters": round(loss_m, 1), "loss_seconds": round(loss_m / v_abs, 1),
    }

class MarineKalmanFilter2D:
    def __init__(self, lat0: float, lon0: float, process_noise: float = 0.8, meas_noise_m: float = 3.5):
        self.lat0, self.lon0 = float(lat0), float(lon0)
        self.m_lat, self.m_lon = 111132.0, 111320.0 * math.cos(math.radians(self.lat0))
        self.x = [0.0, 0.0, 0.0, 0.0]
        self.p = [[25.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
        self.q, self.r = float(process_noise), float(meas_noise_m) ** 2
        self.last_t = None

    def update(self, t_sec: float, lat: float, lon: float, sog_kts: float = None, cog_deg: float = None) -> dict:
        mx, my = (float(lon) - self.lon0) * self.m_lon, (float(lat) - self.lat0) * self.m_lat
        if self.last_t is None:
            vx = (sog_kts * 0.514444 * math.sin(math.radians(cog_deg))) if (sog_kts is not None and cog_deg is not None) else 0.0
            vy = (sog_kts * 0.514444 * math.cos(math.radians(cog_deg))) if (sog_kts is not None and cog_deg is not None) else 0.0
            self.x = [mx, my, vx, vy]
            self.last_t = float(t_sec)
        else:
            dt = max(0.05, float(t_sec) - self.last_t)
            self.last_t = float(t_sec)
            self.x = [self.x[0] + dt * self.x[2], self.x[1] + dt * self.x[3], self.x[2], self.x[3]]
            F = [[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]]
            FP = [[sum(F[i][k] * self.p[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
            self.p = [[sum(FP[i][k] * F[j][k] for k in range(4)) + (self.q * dt if i == j else 0.0) for j in range(4)] for i in range(4)]
            s00, s01, s10, s11 = self.p[0][0] + self.r, self.p[0][1], self.p[1][0], self.p[1][1] + self.r
            det = max(1e-9, s00 * s11 - s01 * s10)
            inv = [[s11 / det, -s01 / det], [-s10 / det, s00 / det]]
            K = [[self.p[i][0] * inv[0][j] + self.p[i][1] * inv[1][j] for j in range(2)] for i in range(4)]
            yx, yy = mx - self.x[0], my - self.x[1]
            for i in range(4):
                self.x[i] += K[i][0] * yx + K[i][1] * yy
            IKH = [[(1.0 if i == j else 0.0) - (K[i][0] if j == 0 else (K[i][1] if j == 1 else 0.0)) for j in range(4)] for i in range(4)]
            self.p = [[sum(IKH[i][k] * self.p[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
        f_lat, f_lon = self.lat0 + self.x[1] / self.m_lat, self.lon0 + self.x[0] / self.m_lon
        sog_f = math.hypot(self.x[2], self.x[3]) * 1.94384
        cog_f = (math.degrees(math.atan2(self.x[2], self.x[3])) + 360.0) % 360.0
        return {"lat": round(f_lat, 7), "lon": round(f_lon, 7), "sog_kts": round(sog_f, 2), "cog_deg": round(cog_f, 1)}

def geodetic_distance_and_bearing(lat1: float, lon1: float, lat2: float, lon2: float, mode: str = "WGS84") -> dict:
    if mode.upper() == "MERCATOR":
        m_lat, m_lon = 111132.0, 111320.0 * math.cos(math.radians((lat1 + lat2) * 0.5))
        dy, dx = (lat2 - lat1) * m_lat, (lon2 - lon1) * m_lon
        dist_m, brg = math.hypot(dx, dy), (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0
    else:
        p1, p2, dp, dl = math.radians(lat1), math.radians(lat2), math.radians(lat2 - lat1), math.radians(lon2 - lon1)
        a = math.sin(dp * 0.5) ** 2 + math.cos(p1) * math.cos(p2) * (math.sin(dl * 0.5) ** 2)
        dist_m = 2.0 * 6371008.8 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
        brg = (math.degrees(math.atan2(math.sin(dl) * math.cos(p2), math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl))) + 360.0) % 360.0
    return {"distance_m": round(dist_m, 2), "distance_nm": round(dist_m / 1852.0, 4), "bearing_deg": round(brg, 1)}