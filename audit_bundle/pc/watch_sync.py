import json, os, re, time, urllib.request
PC = "http://127.0.0.1:8000"
NF = r"C:\PaRUS_Clean\mobile_flutter\lib\services\node_failover.dart"
def phone_url():
    m = re.search(r'primaryHost = "([^"]+)"', open(NF, encoding="utf-8").read())
    return f"https://{m.group(1)}" if m else "http://127.0.0.1:8001"
def get_state(base):
    with urllib.request.urlopen(f"{base}/api/race/state", timeout=4) as r:
        return json.loads(r.read().decode("utf-8"))
def post_json(base, path, body):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(f"{base}{path}", data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=4): pass
last = None
while True:
    try:
        ph = phone_url()
        sp = get_state(ph).get("race") or {}
        sc = get_state(PC).get("race") or {}
        kp = (sp.get("wind_speed_kts"), sp.get("wind_dir_deg"), sp.get("race_status"))
        kc = (sc.get("wind_speed_kts"), sc.get("wind_dir_deg"), sc.get("race_status"))
        if kp != kc:
            src, dst, k = (sp, PC, kp) if kp != last else (sc, ph, kc)
            post_json(dst, "/api/race/command", {"wind_speed_kts": src.get("wind_speed_kts"), "wind_dir_deg": src.get("wind_dir_deg"), "race_status": src.get("race_status")})
            last = k
            print("SYNCED ->", dst, k, flush=True)
    except Exception as e:
        print("WAIT:", e, flush=True)
    time.sleep(5)
