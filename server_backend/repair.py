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
                rid = get_or_create_race(race_num)
                api("/api/races/" + str(rid) + "/protocols/FINISH", "POST", {"rows": finish_order})
                if zone_order:
                    api("/api/races/" + str(rid) + "/protocols/ZONE", "POST", {"rows": zone_order})
                if start_penalties:
                    api("/api/races/" + str(rid) + "/protocols/START", "POST", {"rows": start_penalties})
                print(f"Протоколы Гонки #{race_num} сохранены в Офис регаты! Пауза 20 сек...")
                if race_num < len(RACE_DAY_PLAN):
                    await asyncio.sleep(20.0)
                break

            await asyncio.sleep(0.7)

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
        f.write(src[:cut] + clean_end)

print("SIM_BOAT_READY_TO_RUN")