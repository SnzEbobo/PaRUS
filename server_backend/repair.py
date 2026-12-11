with open("sim_boat.py", "r", encoding="utf-8") as f:
    src = f.read()

cut = src.find("                try:\n                    await wss[i].send(payload)")
if cut > 0:
    clean_end = '''                try:
                    await wss[i].send(payload)
                except Exception:
                    wss[i] = await connect_boat(b["id"])
                    await wss[i].send(payload)

            if all(b["finished"] for b in boats) or dt > 220.0:
                for b in boats:
                    if not b["finished"]:
                        finish_order.append({"sail_number": b["sail"], "penalty_code": "DNF"})
                rid = get_race_id(reg_id, race_num)
                api(f"/api/races/{rid}/protocols/FINISH", "POST", {"rows": finish_order})
                if zone_order:
                    api(f"/api/races/{rid}/protocols/ZONE", "POST", {"rows": zone_order})
                if start_penalties:
                    api(f"/api/races/{rid}/protocols/START", "POST", {"rows": start_penalties})
                print(f"Гонка #{race_num}/10 завершена! Протоколы записаны. Пауза 15 сек...")
                await asyncio.sleep(15.0)
                break

            await asyncio.sleep(0.7)

    api("/api/regatta/stop", "POST")
    print(f"=== СЕРИЯ #{series_num} (10 ГОНОК) ЗАВЕРШЕНА! Треки очищены, создаём новую регату... ===")

async def main():
    series_num = 1
    while True:
        try:
            await run_series(series_num)
            series_num += 1
        except Exception as e:
            print("Перезапуск симуляции:", e)
            await asyncio.sleep(3.0)

asyncio.run(main())
'''
    with open("sim_boat.py", "w", encoding="utf-8") as f:
        f.write(src[:cut] + clean_end)

print("SIM_BOAT_LINE_215_FIXED_OK")