import asyncio, json, time, urllib.request, websockets

h = '100.77.86.' + '38'
t0 = time.time()
d = {}
for _ in range(15):
    d = json.loads(urllib.request.urlopen(f'http://{h}:8000/api/race/state', timeout=10).read())
    if len(d.get('boats') or {}) > 0:
        break
    time.sleep(1.0)
print(f'[4/4] HTTP OK {round(time.time() - t0, 2)}s | boats={len(d.get("boats") or {})} | status={(d.get("race") or {}).get("status")}')

async def _w():
    async with websockets.connect(f'ws://{h}:8000/ws/judge/dp', open_timeout=12) as ws:
        m1 = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        await asyncio.sleep(3.0)
        m2 = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
    b1, b2 = m1.get('boats') or {}, m2.get('boats') or {}
    mv = sum(
        1 for k in set(b1) & set(b2)
        if ((b1[k].get('telemetry') or {}).get('lat'), (b1[k].get('telemetry') or {}).get('lon'))
        != ((b2[k].get('telemetry') or {}).get('lat'), (b2[k].get('telemetry') or {}).get('lon'))
    )
    print(f'      WS OK | boats={len(b2)} | moved_in_3s={mv}')

asyncio.run(_w())
