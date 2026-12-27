import os, json, sys, asyncio, importlib.util

SIM_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION")
CFG_PATH = os.path.join(SIM_DIR, "active_profile.json")

def get_active_profile():
    if len(sys.argv) > 1 and sys.argv[1]:
        return sys.argv[1]
    if os.path.exists(CFG_PATH):
        try:
            return (sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else json.load(open(CFG_PATH, encoding="utf-8")).get("active", "Simulation_1"))
        except Exception:
            pass
    return "Simulation_1"

if __name__ == "__main__":
    prof = get_active_profile()
    target = os.path.join(SIM_DIR, f"{prof}.py")
    if not os.path.exists(target):
        target = os.path.join(SIM_DIR, "ORIGINAL.py")
    if not os.path.exists(target):
        raise FileNotFoundError(f"Simulation profile not found: {target}")
    spec = importlib.util.spec_from_file_location("active_sim", target)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    asyncio.run(mod.run_simulation())

try:
    from physics_telemetry_loop import auto_enrich_recent_rows as _parus_auto_enrich
    _parus_auto_enrich('parus.db', 20)
except Exception:
    pass
