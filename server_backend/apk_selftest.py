import os, json, time, asyncio, urllib.request, websockets

ROOT = r"C:\PaRUS_Clean"
MOB = os.path.join(ROOT, "mobile_flutter")
GH_MOB = os.path.join(ROOT, ".github", "mobile_flutter")
REPORT = []

def log(line):
    print(line)
    REPORT.append(line)

log(f"=== APK SELFTEST {time.strftime('%d.%m.%Y %H:%M:%S')} ===")

dart_files = (
    r"lib\main.dart",
    r"lib\services\telemetry_service.dart",
    r"lib\ui\racer_screen.dart",
    r"lib\ui\judge_coach_screen.dart",
    r"lib\widgets\sailing_instruments.dart",
)
for rel in dart_files:
    p1, p2 = os.path.join(MOB, rel), os.path.join(GH_MOB, rel)
    ok1, ok2 = os.path.exists(p1), os.path.exists(p2)
    same = ok1 and ok2 and open(p1, "rb").read() == open(p2, "rb").read()
    log(f"SYNC {rel}: local={ok1} gh={ok2} identical={same}")

http_checks = (
    "/api/tracks",
    "/api/race/state",
    "/api/v5/trener_docs/mobile_summary",
    "/api/v5/trener_docs/debrief_journal?coach=Ebobo",
    "/api/v5/trener_docs/roster?coach=Ebobo",
)
for ep in http_checks:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000" + ep, timeout=4) as r:
            log(f"HTTP {r.status} {ep} ({len(r.read())} B)")
    except Exception as e:
        log(f"HTTP_ERR {ep}: {e}")

async def probe_11th_boat():
    cid = "RUS_111_BOAT"
    pkt = {
        "type": "TELEMETRY",
        "sail_number": "RUS 111",
        "helm_name": "Тест-АПК-111",
        "boat_class": "Оптимист",
        "coach_name": "Ebobo",
        "birth_year": "2015",
        "rank_title": "1 юн.",
        "region_rf": "Челябинская обл.",
        "insurance_info": "Полис-2026",
        "rusada_ok": "OK",
        "session_mode": "RACE",
        "lat": 56.08885,
        "lon": 60.73025,
        "sog": 3.9,
        "bs": 3.9,
        "cog": 44.0,
        "hdg": 44.0,
        "tws": 12.0,
        "twa": 44.0,
        "twd": 0.0,
        "vmg": 2.8,
        "heel": 10.5,
        "rudder": 2.2,
        "battery": 95,
    }
    try:
        async with websockets.connect(f"ws://127.0.0.1:8000/ws/racer/{cid}", ping_interval=None) as ws:
            await ws.send(json.dumps(pkt, ensure_ascii=False))
            await asyncio.sleep(0.5)
        st = json.loads(urllib.request.urlopen("http://127.0.0.1:8000" + "/api/race/state", timeout=4).read().decode("utf-8"))
        boats = st.get("boats") or {}
        log(f"WS_11TH_BOAT: present={cid in boats} total_boats={len(boats)}")
    except Exception as e:
        log(f"WS_11TH_BOAT_ERR: {e}")

asyncio.run(probe_11th_boat())
os.makedirs("logs", exist_ok=True)
dst = os.path.join("logs", "APK_SELFTEST_REPORT.txt")
open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(REPORT))
print("REPORT_SAVED:", dst)
