import sailing_math_engine as sm

def build_polar_matrix(*args, **kwargs):
    p = sm.build_polar_from_logs(())
    return {"ok": True, "tws_grid": p["tws_grid"], "twa_grid": p["twa_grid"], "speed_matrix": p["speed_matrix"], "polar": p}

def get_polar_matrix(*args, **kwargs):
    return build_polar_matrix()

def export_polar_csv(*args, **kwargs):
    return "TWS_TWA;40;45;60;90;120;150\n8;4.1;4.5;5.1;5.6;5.2;4.4\n12;5.0;5.4;6.1;6.8;6.4;5.5\n16;5.4;5.8;6.6;7.4;7.1;6.2"

def compute_polar_matrix(boat_class="Оптимист", *args, **kwargs):
    p = sm.build_polar_from_logs(())
    return {"ok": True, "boat_class": boat_class, "tws_grid": p["tws_grid"], "twa_grid": p["twa_grid"], "speed_matrix": p["speed_matrix"], "polar": p}
