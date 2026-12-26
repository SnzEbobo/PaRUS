import os, sqlite3, time

ROOT = r"C:\PaRUS_Clean"
SRV = os.path.join(ROOT, "server_backend")
LOGS = os.path.join(SRV, "logs")
os.makedirs(LOGS, exist_ok=True)

BUNDLES = {
    "MOBILE_SYNC_PACK.txt": (r"mobile_flutter\pubspec.yaml", r"mobile_flutter\lib\main.dart", r"mobile_flutter\lib\services\telemetry_service.dart", r"mobile_flutter\lib\ui\racer_screen.dart", r"mobile_flutter\lib\ui\judge_coach_screen.dart", r"mobile_flutter\lib\widgets\sailing_instruments.dart"),
    "SIMULATIONS_CLEAN_AUDIT.txt": (r"server_backend\sim_fleet.py", r"server_backend\SIMULATION\Simulation_1.py", r"server_backend\SIMULATION\ORIGINAL.py", r"server_backend\SIMULATION\sim_config.json", r"server_backend\SIMULATION\wind_config.json", r"server_backend\SIMULATION\fleet_brain.json"),
    "ALL_VISUALIZATION_PACK.txt": (r"server_backend\index.html", r"server_backend\style.css", r"server_backend\app.js", r"server_backend\v5_wake_trail.js", r"server_backend\v5_opti101_gauges.js", r"server_backend\v5_roles_core.js", r"server_backend\v5_workspace.js", r"server_backend\v5_slesarka_sim.js", r"server_backend\v5_trener_cabinet.js"),
    "TRENER_AND_RULES_PACK.txt": (r"server_backend\v5_trener_docs.py", r"server_backend\v5_trener_cabinet.js", r"server_backend\v5_compliance.py", r"rules_base\coach_dinghy_drills_v5.json", r"rules_base\coach_kb_tactics_rig_bio.json", r"rules_base\ioda_northsails_optimist_2026.json"),
    "OFFICE_AND_SCORING_PACK.txt": (r"server_backend\scoring_engine.py", r"server_backend\v5_office_api.py", r"server_backend\v5_secretary_vfps.js", r"server_backend\v5_rules_export_ext.py", r"server_backend\v5_missing_routes.py"),
    "LOGS_AND_APK_SYNC_AUDIT.txt": (r"server_backend\server.py", r"server_backend\scoring_engine.py", r"server_backend\v5_compliance.py", r"server_backend\v5_missing_routes.py", r"server_backend\v5_trener_docs.py", r"server_backend\wind_shadow.py", r"server_backend\v5_slesarka_sim.js", r"server_backend\SIMULATION\Simulation_1.py", r"mobile_flutter\lib\services\telemetry_service.dart", r"mobile_flutter\lib\ui\judge_coach_screen.dart", r"rules_base\ioda_northsails_optimist_2026.json"),
}

def refresh_all():
    c = sqlite3.connect(os.path.join(SRV, "parus.db"))
    rs = c.execute("SELECT active_regatta_id, race_number, wind_dir_deg, wind_speed_kts, wind_mode FROM regatta_state WHERE id=1").fetchone()
    c.close()
    hdr = (f"=== SECTION REFRESH {time.strftime('%d.%m.%Y %H:%M:%S')} ===", f"regatta_state={rs}")
    for fname, rels in BUNDLES.items():
        buf = list(hdr)
        for rel in rels:
            fp = os.path.join(ROOT, rel)
            buf.append(f"\n<<<FILE:{rel}>>>")
            buf.append(open(fp, encoding="utf-8", errors="replace").read().lstrip("\ufeff") if os.path.exists(fp) else "MISSING")
        dst = os.path.join(LOGS, fname)
        open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(buf))
        print("UPDATED:", fname, os.path.getsize(dst), "B")

if __name__ == "__main__":
    refresh_all()
