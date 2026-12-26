from fastapi import APIRouter, HTTPException
import sailing_math_engine as sm

math_router = APIRouter(prefix="/api/v5/math", tags=["SailingMath"])

@math_router.post("/true_wind")
async def api_true_wind(p: dict):
    return sm.calc_true_wind_calibrated(
        float(p.get("aws_kts", 10.0)), float(p.get("awa_deg", 35.0)),
        float(p.get("stw_kts", 5.5)), float(p.get("hdg_deg", 0.0)),
        roll_deg=float(p.get("roll_deg", 0.0)), pitch_deg=float(p.get("pitch_deg", 0.0)),
        roll_rate_dps=float(p.get("roll_rate_dps", 0.0)), pitch_rate_dps=float(p.get("pitch_rate_dps", 0.0)),
        mast_height_m=float(p.get("mast_height_m", 6.5)), leeway_k=float(p.get("leeway_k", 10.0)),
        upwash_deg=float(p.get("upwash_deg", 0.0)), sog_kts=p.get("sog_kts"), cog_deg=p.get("cog_deg"),
    )

@math_router.post("/polar_vpp")
async def api_polar_vpp(p: dict):
    pol = sm.build_polar_from_logs(p.get("samples") or (), float(p.get("percentile", 92.0)))
    v_target = sm.bilinear_polar_speed(float(p.get("tws", 10.0)), float(p.get("twa", 45.0)), pol["tws_grid"], pol["twa_grid"], pol["speed_matrix"])
    return {"ok": True, "target_speed_kts": round(v_target, 2), "polar": pol}

@math_router.post("/maneuver_loss")
async def api_maneuver_loss(p: dict):
    return sm.calc_maneuver_loss(p.get("track_points") or (), float(p.get("wind_dir_deg", 0.0)))

@math_router.post("/routing")
async def api_routing(p: dict):
    for req_k in ("start_lat", "start_lon", "finish_lat", "finish_lon"):
        if req_k not in p:
            raise HTTPException(status_code=400, detail=f"??????????? ???? {req_k}")
    pol = sm.build_polar_from_logs(p.get("samples") or ())
    return sm.isochrone_weather_routing(
        float(p["start_lat"]), float(p["start_lon"]), float(p["finish_lat"]), float(p["finish_lon"]),
        pol["tws_grid"], pol["twa_grid"], pol["speed_matrix"],
        dt_hours=float(p.get("dt_hours", 0.5)), max_steps=int(p.get("max_steps", 48)),
    )

@math_router.post("/efir_tactics")
async def api_efir_tactics(p: dict):
    boats = p.get("boats") or ()
    if "mark_lat" not in p or "mark_lon" not in p:
        raise HTTPException(status_code=400, detail="??????????? ?????????? ?????")
    mlat, mlon, twd = float(p["mark_lat"]), float(p["mark_lon"]), float(p.get("twd_deg", 0.0))
    leg = str(p.get("leg_type", "UPWIND"))
    ladder = sm.compute_distance_ladder(boats, mlat, mlon, twd, leg)
    laylines = [
        {"sail_number": b.get("sail_number"), **sm.compute_laylines_and_intersection(
            float(b["lat"]), float(b["lon"]), float(b.get("hdg_deg", 0.0)), float(b.get("sog_kts", 5.0)),
            mlat, mlon, twd, float(p.get("opt_twa_deg", 42.0)), leg
        )}
        for b in boats
    ]
    return {"ok": True, "ladder": ladder, "laylines": laylines}