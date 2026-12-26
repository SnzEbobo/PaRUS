import os, py_compile, socket, subprocess, time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PYTHON_EXE = os.path.join(BASE_DIR, "venv", "Scripts", "python.exe")

def is_port_open(port=8000):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0

def free_port_8000():
    cmd = 'Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }'
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def files_valid():
    for fn in ("database.py", "scoring_engine.py", "server.py", "sim_boat.py"):
        try:
            py_compile.compile(os.path.join(BASE_DIR, fn), doraise=True)
        except Exception as e:
            print(f"[SUPERVISOR] Ожидание исправления синтаксиса в {fn}: {e}")
            return False
    return True

def main():
    free_port_8000()
    time.sleep(0.5)
    srv_proc = None
    sim_proc = None

    try:
        while True:
            if not files_valid():
                time.sleep(3.0)
                continue

            if srv_proc is None or srv_proc.poll() is not None:
                free_port_8000()
                time.sleep(0.5)
                print("[SUPERVISOR] Запуск server.py (--reload)...")
                srv_proc = subprocess.Popen([PYTHON_EXE, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--reload"])
                for _ in range(15):
                    if is_port_open(8000):
                        break
                    time.sleep(0.4)

            if is_port_open(8000) and (sim_proc is None or sim_proc.poll() is not None):
                print("[SUPERVISOR] Сервер готов -> Запуск sim_boat.py...")
                sim_proc = subprocess.Popen([PYTHON_EXE, "sim_boat.py"])

            time.sleep(2.5)
    except KeyboardInterrupt:
        if sim_proc: sim_proc.terminate()
        if srv_proc: srv_proc.terminate()

if __name__ == "__main__":
    main()
