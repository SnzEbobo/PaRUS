import os, sys, fcntl
ALLOWED_SIMS = ('Simulation_1', 'Sim_10', 'ORIGINAL')
_lock_fp = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'SIMULATION', 'sim_single.lock'), 'w')
try:
    fcntl.flock(_lock_fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
except Exception:
    sys.exit(0)
_stop_flag = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'SIMULATION', 'stop.flag')
if os.path.exists(_stop_flag):
    sys.exit(0)
from physics_telemetry_loop import build_full_telemetry_row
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

