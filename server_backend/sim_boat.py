import asyncio
import websockets
import json

async def run():
    uri = "ws://localhost:8000/ws/racer/RUS-1045"
    async with websockets.connect(uri) as ws:
        lat, lon = 56.0830, 60.7480
        for i in range(40):
            lat += 0.00008
            lon += 0.00012 if i < 20 else -0.00012
            msg = {
                "type": "telemetry",
                "payload": {
                    "lat": lat, "lon": lon,
                    "sog": 4.3, "cog": 45 if i < 20 else 315,
                    "heel": 6, "rudder": -2
                }
            }
            await ws.send(json.dumps(msg))
            print(f"Отправлено {i+1}/40")
            await asyncio.sleep(0.5)

asyncio.run(run())
