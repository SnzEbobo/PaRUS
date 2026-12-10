import asyncio, json, math, time, urllib.request, websockets
B = "http://127.0.0.1:8000"
def post(u, d):
    urllib.request.urlopen(urllib.request.Request(B+u, json.dumps(d).encode(), {"Content-Type":"application/json"}))

M = {
    "rc_boat": {"lat": 56.0950, "lon": 60.7428, "name": "RC Boat"},
    "start_pin": {"lat": 56.0950, "lon": 60.7402, "name": "Start Pin"},
    "mark_1": {"lat": 56.0990, "lon": 60.7415, "name": "Mark 1"},
    "mark_2": {"lat": 56.0940, "lon": 60.7415, "name": "Mark 2"},
    "finish_rc": {"lat": 56.0972, "lon": 60.7426, "name": "Finish RC"},
    "finish_pin": {"lat": 56.0972, "lon": 60.7404, "name": "Finish Pin"}
}

async def run():
    post("/api/race/command", {"action": "RESET_RACE"})
    post("/api/course/config", {"split_rc": True})
    for k, v in M.items(): post("/api/race/command", {"action": "UPDATE_MARK", "value": {"key": k, "lat": v["lat"], "lon": v["lon"]}})
    post("/api/race/command", {"action": "SET_WIND", "value": {"mode": "MANUAL", "dir": 0, "speed": 8.5}})
    post("/api/race/command", {"action": "START_TIMER", "value": {"seconds": 15}})
    t0 = time.time()
    bs = [
        {"id": "RUS_101", "sail": "RUS 101", "lat": 56.0944, "lon": 60.7408, "spd": 4.2, "tack": 1, "stage": 0},
        {"id": "RUS_205", "sail": "RUS 205", "lat": 56.0945, "lon": 60.7416, "spd": 4.5, "tack": -1, "stage": 0},
        {"id": "RUS_312", "sail": "RUS 312", "lat": 56.0943, "lon": 60.7423, "spd": 3.9, "tack": 1, "stage": 0}
    ]
    wss = [await websockets.connect("ws://127.0.0.1:8000/ws/racer/" + b["id"]) for b in bs]
    waypoints = [
        (56.0990, 60.7417, "lavionk"),
        (56.0992, 60.7415, "round1"),
        (56.0990, 60.7413, "round1"),
        (56.0940, 60.7413, "downwind"),
        (56.0938, 60.7415, "round2"),
        (56.0940, 60.7417, "round2"),
        (56.0972, 60.7415, "lavionk")
    ]
    while True:
        dt = time.time() - t0
        for i, b in enumerate(bs):
            if dt < 15:
                cog = 90 if i%2==0 else 270; sog = 2.2
            else:
                tlat, tlon, mode = waypoints[b["stage"]]
                dl = tlat - b["lat"]; dn = (tlon - b["lon"]) * math.cos(math.radians(b["lat"]))
                dist = math.hypot(dl*111132, dn*111132)
                brg = (math.degrees(math.atan2(dn, dl)) + 360) % 360
                if mode == "lavionk" and dist > 35:
                    if int(dt) % 14 == 0: b["tack"] *= -1
                    cog = (42 * b["tack"] + 360) % 360
                else: cog = brg
                sog = b["spd"]
                if dist < 14 and b["stage"] < len(waypoints) - 1: b["stage"] += 1
            r = math.radians(cog); m = sog * 0.5144
            b["lat"] += (m * math.cos(r)) / 111132
            b["lon"] += (m * math.sin(r)) / (111132 * math.cos(math.radians(b["lat"])))
            await wss[i].send(json.dumps({"type": "TELEMETRY", "sail_number": b["sail"], "boat_class": "Optimist Carter", "lat": b["lat"], "lon": b["lon"], "sog": sog, "cog": cog, "heel": 12*b["tack"], "rudder": 3*b["tack"], "battery": 98}))
        await asyncio.sleep(1)

asyncio.run(run())

