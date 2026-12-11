with open("sim_boat.py", "r", encoding="utf-8") as f:
    s = f.read()

idx = s.find('if all(b["finished"]')
if idx > 0:
    tail = '''            if all(b["finished"] for b in boats) or dt > 240.0:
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
        f.write(s[:idx].rstrip() + "\n\n" + tail)

print("SIM_BOAT_FIXED_OK")