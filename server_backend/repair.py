with open("sim_boat.py", "r", encoding="utf-8") as f:
    src = f.read()

# Находим начало блока while True: и полностью заменяем хвост с гарантированно ровными отступами
cut = src.find("        while True:")
if cut > 0:
    clean_tail = '''        while True:
            dt = time.time() - t0
            rem = 35.0 - dt

            for i, b in enumerate(boats):
                if b["finished"]:
                    cog = 90
                    sog = 1.5
                elif rem > 8.0:
                    if int(dt) % 9 == 0:
                        b["tack"] *= -1
                    cog = 80 if b["tack"] > 0 else 280
                    if b["lat"] > 56.0882:
                        cog = 180
                    elif b["lat"] < 56.0873:
                        cog = 0
                    if b["push_line"] and rem < 20.0 and b["lat"] < 56.0887:
                        cog = 0
                    sog = 4.8 + random.uniform(-0.3, 0.4)
                elif rem > 0.0:
                    cog = 0
                    sog = b["spd"] * 0.9
                else:
                    tlat, tlon, mode = waypoints[b["stage"]]
                    dl = tlat - b["lat"]
                    dn = (tlon - b["lon"]) * math.cos(math.radians(b["lat"]))
                    dist = math.hypot(dl * 111132.0, dn * 111132.0)
                    brg = (math.degrees(math.atan2(dn, dl)) + 360.0) % 360.0
                    if mode == "upwind" and dist > 65.0:
                        if int(dt) % 13 == 0:
                            b["tack"] *= -1
                        cog = (38.0 * b["tack"] + 360.0) % 360.0
                    elif mode == "downwind" and dist > 65.0:
                        if int(dt) % 15 == 0:
                            b["tack"] *= -1
                        cog = (180.0 + 20.0 * b["tack"]) % 360.0
                    else:
                        cog = brg
                    sog = b["spd"] + random.uniform(-0.25, 0.35)

                    if b["stage"] >= 1 and not b["zone1_logged"]:
                        b["zone1_logged"] = True
                        zone_order.append({"sail_number": b["sail"], "penalty_code": ""})

                    if dist < 14.0:
                        if b["stage"] < len(waypoints) - 1:
                            b["stage"] += 1
                        else:
                            b["finished"] = True
                            finish_order.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})
                            print(f"Финиш Гонки #{race_num}: {b['sail']} (место {len(finish_order)}) {b['rule30_pen']}")

                if 0.0 < rem <= 20.0 and b["lat"] > 56.0885 and not b["rule30_pen"]:
                    if cur_flag == "Z":
                        b["rule30_pen"] = "ZFP"
                    elif cur_flag == "U":
                        b["rule30_pen"] = "UFD"
                    elif cur_flag == "BLACK":
                        b["rule30_pen"] = "BFD"
                    if b["rule30_pen"]:
                        start_penalties.append({"sail_number": b["sail"], "penalty_code": b["rule30_pen"]})

                rad = math.radians(cog)
                ms = sog * 0.5144
                b["lat"] += (ms * math.cos(rad)) / 111132.0
                b["lon"] += (ms * math.sin(rad)) / (111320.0 * math.cos(math.radians(b["lat"])))

                payload = json.dumps({
                    "type": "TELEMETRY",
                    "sail_number": b["sail"],
                    "helm_name": b["helm"],
                    "boat_class": "Оптимист",
                    "lat": round(b["lat"], 6),
                    "lon": round(b["lon"], 6),
                    "sog": round(sog, 2),
                    "cog": round(cog, 1),
                    "heel": round(12.0 * b["tack"], 1),
                    "rudder": round(3.0 * b["tack"], 1),
                    "battery": 98
                })
                try:
                    await wss[i].send(payload)
                except Exception:
                    wss[i] = await connect_boat(b["id"])
                    await wss[i].send(payload)

            if all(b["finished"] for b in boats) or dt > 240.0:
                for b in boats:
                    if not b["finished"]:
                        finish_order.append({"sail_number": b["sail"], "penalty_code": "DNF"})
                rid = get_or_create_race(race_num)
                api("/api/races/" + str(rid) + "/protocols/FINISH", "POST", {"rows": finish_order})
                if zone_order:
                    api("/api/races/" + str(rid) + "/protocols/ZONE", "POST", {"rows": zone_order})
                if start_penalties:
                    api("/api/races/" + str(rid) + "/protocols/START", "POST", {"rows": start_penalties})
                print(f"Протоколы Гонки #{race_num} сохранены в Офис регаты! Пауза 25 сек...")
                if race_num < len(RACE_DAY_PLAN):
                    await asyncio.sleep(25.0)
                break

            await asyncio.sleep(0.75)

    print("=== ГОНОЧНЫЙ ДЕНЬ ИЗ 5 ГОНОК ЗАВЕРШЁН! ===")
    await asyncio.sleep(10.0)

async def main():
    while True:
        try:
            await run_day()
        except Exception as e:
            print("Перезапуск симуляции:", e)
            await asyncio.sleep(3.0)

asyncio.run(main())
'''
    with open("sim_boat.py", "w", encoding="utf-8") as f:
        f.write(src[:cut] + clean_tail)

print("SIM_CLEAN_REBUILT_OK")