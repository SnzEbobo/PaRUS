import os, sys, subprocess
BASE_DIR = os.path.dirname(__file__)
SIM_STATUS = {"running": False, "race_num": 0, "phase": "IDLE", "log": []}
_PROC = None

def start_background_regatta(races_count=10):
    global _PROC
    if _PROC and _PROC.poll() is None:
        return {"ok": True, "status": "already_running", "state": SIM_STATUS}
    SIM_STATUS["running"] = True
    SIM_STATUS["phase"] = "RACING"
    _PROC = subprocess.Popen([sys.executable, os.path.join(BASE_DIR, "sim_fleet.py")], cwd=BASE_DIR)
    return {"ok": True, "status": "started", "races_count": races_count}

def build_rotation_schedule(races_count=10):
    return []
