import asyncio,json,math,random,websockets
async def boat(bid,sail,lat,lon,tack):
    async with websockets.connect(f'ws://127.0.0.1:8000/ws/racer/{bid}') as ws:
        t=0
        while True:
            if t%25==0: tack=-tack
            kmh=random.uniform(3.5,6.8)
            sog=round(kmh/1.852,1)
            hdg=(360+tack*42)%360
            spd_ms=kmh/3.6
            lat+=(spd_ms*math.cos(math.radians(hdg)))/111132.0
            lon+=(spd_ms*math.sin(math.radians(hdg)))/(111320.0*math.cos(math.radians(lat)))
            if lat>56.0876: lat=56.0868
            await ws.send(json.dumps({'type':'TELEMETRY','sail_number':sail,'battery':95,'lat':round(lat,6),'lon':round(lon,6),'sog':sog,'cog':hdg,'heel':round(tack*random.uniform(8,15),1),'rudder':round(random.uniform(-4,4),1)}))
            t+=1; await asyncio.sleep(1)
async def main():
    await asyncio.gather(boat('RUS_101','RUS 101',56.0870,60.7292,1),boat('RUS_205','RUS 205',56.0872,60.7302,-1),boat('RUS_312','RUS 312',56.0868,60.7312,1))
asyncio.run(main())

