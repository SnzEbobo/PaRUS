_JSON_MTIME_CACHE = {}

def _cached_json_load(path, default=None):
    import copy as _cp, json as _j, os as _o
    sp = str(path)
    try:
        mt = _o.path.getmtime(sp)
    except OSError:
        return _cp.deepcopy({} if default is None else default)
    hit = _JSON_MTIME_CACHE.get(sp)
    if hit is not None and hit[0] == mt:
        return _cp.deepcopy(hit[1])
    try:
        with open(sp, encoding="utf-8") as _fh:
            data = _j.load(_fh)
    except Exception:
        return _cp.deepcopy({} if default is None else default)
    _JSON_MTIME_CACHE[sp] = (mt, data)
    return _cp.deepcopy(data)


def _atomic_json_dump(path, obj, indent=2):
    import json as _j, os as _o
    _o.makedirs(_o.path.dirname(_o.path.abspath(path)), exist_ok=True)
    _tmp = str(path) + '.tmp'
    with open(_tmp, 'w', encoding='utf-8') as _f:
        _j.dump(obj, _f, ensure_ascii=False, indent=indent)
    _o.replace(_tmp, path)
    _JSON_MTIME_CACHE.pop(str(path), None)

import os, json, time, re
def _sail_sort_key(a):
    m = re.search(r'(\d+)', str(a.get('sail_number', '')))
    return (int(m.group(1)) if m else 99999, str(a.get('sail_number', '')))
from fastapi import APIRouter
from database import get_db

router = APIRouter()
TRENER_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "trener_Docs"))
DEFAULT_COACH = {"nick": "Ebobo", "city": "Далекий", "team": "Неутомимые", "region": "УРФО"}
OPTI_WEIGHTS = [round(20.0 + 30.0 * i / 9.0, 1) for i in range(10)]


def _brain_lookup(brain: dict, b_cls: str, sail: str) -> dict:
    digits = ''.join(ch for ch in str(sail or '') if ch.isdigit())
    cl = str(b_cls or '').lower()
    pref = 'OPTI_' if 'оптим' in cl else ('LUCH_' if 'луч' in cl else ('ILCA_' if 'ilca' in cl else ('470_' if '470' in cl else ('420_' if ('420' in cl or '4720' in cl) else 'BOAT_'))))
    for k in (pref + digits, 'OPTI_' + digits, str(sail or '').upper()):
        if k in brain and isinstance(brain[k], dict):
            return brain[k]
    for v in brain.values():
        if isinstance(v, dict) and str(v.get('sail') or '').upper() == str(sail or '').upper():
            return v
    return {}

def _coach_dir(nick: str) -> str:
    safe = "".join(c for c in (nick or "Ebobo") if c.isalnum() or c in ("_", "-")) or "Ebobo"
    d = os.path.join(TRENER_ROOT, safe)
    os.makedirs(os.path.join(d, "tracks"), exist_ok=True)
    return d

def ensure_ebobo_roster():
    d = _coach_dir("Ebobo")
    rp = os.path.join(d, "roster.json")
    if os.path.exists(rp):
        return _cached_json_load(rp, {})
    roster = [{"sail_number": f"RUS {101+i}", "full_name": f"Гонщик-{101+i}", "group": "ГНП-1" if i < 5 else "УТГ-1", "age": 9 + (i % 6), "weight_kg": OPTI_WEIGHTS[i], "boat_class": "Оптимист", "city": "Далекий", "team": "Неутомимые", "region": "УРФО"} for i in range(10)]
    _atomic_json_dump(rp, {"coach": DEFAULT_COACH, "athletes": roster}, indent=2)
    return {"coach": DEFAULT_COACH, "athletes": roster}

@router.get("/api/v5/trener_docs/roster")
async def get_trener_roster(coach: str = "Ebobo"):
    ensure_ebobo_roster()
    rp = os.path.join(_coach_dir(coach), "roster.json")
    if not os.path.exists(rp):
        _atomic_json_dump(rp, {"coach": {"nick": coach, "city": "", "team": "", "region": ""}, "athletes": []}, indent=2)
    conn = get_db()
    logs = [dict(x) for x in conn.execute("SELECT sail_number, avg_sog, avg_heel FROM coach_telemetry_logs").fetchall()]
    fins = [dict(x) for x in conn.execute("SELECT sail_number, row_order, penalty_code FROM race_protocols WHERE protocol_type='FINISH'").fetchall()]
    conn.close()
    smap = {}
    for a in _cached_json_load(rp, {}).get("athletes", []):
        sl = a["sail_number"]
        fl = [f["row_order"] for f in fins if f["sail_number"] == sl and not f["penalty_code"]]
        lg = [x for x in logs if x["sail_number"] == sl]
        smap[sl] = f"Гонок: {len(fl)} | Лучшее место: {min(fl) if fl else '-'} | Ср. место: {round(sum(fl)/len(fl),1) if fl else '-'} | Ср. SOG: {round(sum(x['avg_sog'] for x in lg)/len(lg),2) if lg else '-'} уз | Ср. крен: {round(sum(x['avg_heel'] for x in lg)/len(lg),1) if lg else '-'}°"
    try:
        import sim_tactics_ai as _stai
        _raw_m = _stai.load_mastery()
    except Exception:
        _raw_m = {}
    skills_map = {}
    for _a in _cached_json_load(rp, {}).get("athletes", []):
        _sl = str(_a.get("sail_number") or "").upper()
        _dig = "".join(ch for ch in _sl if ch.isdigit())
        _rec = _raw_m.get("OPTI_" + _dig) or _raw_m.get(_sl) or {"races": 0, "tactics": 0.25, "speed": 0.25, "start": 0.25, "boat_handling": 0.25}
        skills_map[_sl] = _rec
    return {"ok": True, "dir": _coach_dir(coach), "stats_map": smap, "skills_map": skills_map, **_cached_json_load(rp, {})}

@router.post("/api/v5/trener_docs/athlete")
async def upsert_trener_athlete(payload: dict):
    coach = str(payload.get("coach") or "Ebobo")
    rp = os.path.join(_coach_dir(coach), "roster.json")
    data = _cached_json_load(rp, {}) if os.path.exists(rp) else {"coach": {"nick": coach}, "athletes": []}
    sail = str(payload.get("sail_number") or "").strip().upper()
    row = {
        "sail_number": sail,
        "full_name": payload.get("full_name") or sail,
        "group": payload.get("group") or "ГНП-1",
        "age": int(payload.get("age") or 11),
        "weight_kg": float(payload.get("weight_kg") or 34.0),
        "boat_class": payload.get("boat_class") or "Оптимист",
        "hull_no": str(payload.get("hull_no") or "").strip(),
        "sail_set": str(payload.get("sail_set") or "Оптимист").strip(),
        "mast_rake_cm": float(payload.get("mast_rake_cm") or 279.0),
        "sprit_tension": str(payload.get("sprit_tension") or "Норма").strip(),
        "rig_notes": str(payload.get("rig_notes") or "").strip(),
        "city": payload.get("city") or "Далекий",
        "team": payload.get("team") or "Неутомимые",
        "region": payload.get("region") or "УРФО",
    }
    data["athletes"] = sorted([a for a in data["athletes"] if a.get("sail_number") != sail] + [row], key=_sail_sort_key)
    _atomic_json_dump(rp, data, indent=2)
    return {"ok": True, "athlete": row}

@router.get("/api/v5/trener_docs/compare")
async def compare_trener_tracks(coach: str = "Ebobo", sails: str = "RUS 101"):
    wanted = [s.strip().upper() for s in sails.split(",") if s.strip()]
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM coach_telemetry_logs ORDER BY id DESC LIMIT 200").fetchall() if str(r["sail_number"]).upper() in wanted]
    conn.close()
    summary = []
    for s in wanted:
        sub = [r for r in rows if str(r["sail_number"]).upper() == s]
        avg_h = round(sum(float(x["avg_heel"] or 0) for x in sub) / max(1, len(sub)), 1)
        avg_v = round(sum(float(x["avg_sog"] or 0) for x in sub) / max(1, len(sub)), 2)
        tip = "[WB-2 Бетвейт] Средний крен выше 14.5° — на порывах +15% раньше выходить в откренивание и травить гика-шкот. [NU-1 North U] Выходить на новый галс на 2–3° полнее." if avg_h > 14.5 else "[WB-1 Уокер] Крен в рабочем коридоре 8–12° — поворачивать на заходе (Header), тянуть отход (Lift). [DP-1 Перри] Контроль связанности до зоны 6.93 м (3×LOA)."
        summary.append({"sail_number": s, "races": len(sub), "avg_sog_kts": avg_v, "avg_heel_deg": avg_h, "advice": tip, "phases": {"start_60s": f"Старт и 60 с: SOG {avg_v} уз", "upwind": f"Лавировка: крен {avg_h}° (цель 8–12°)", "rounding_3loa": "Огибания 3×LOA (6.93 м) и спуск"}, "heel_series": (json.loads(sub[0].get("compact_track_json") or "[]") if sub else []), "logs": sub[:5]})
    return {"ok": True, "coach": coach, "selected": wanted, "comparison": summary}

@router.post("/api/v5/trener_docs/plan")
async def save_trener_plan(payload: dict):
    coach = str(payload.get("coach") or "Ebobo")
    focus_mode = str(payload.get("mode") or "auto")
    sails = [str(x).strip().upper() for x in (payload.get("sails") or ["RUS 101"]) if str(x).strip()]
    d = os.path.join(_coach_dir(coach), "plans")
    os.makedirs(d, exist_ok=True)
    rp = os.path.join(_coach_dir(coach), "roster.json")
    roster = {a["sail_number"]: a for a in _cached_json_load(rp, {}).get("athletes", [])} if os.path.exists(rp) else {}
    kb_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base", "coach_kb_tactics_rig_bio.json")
    kb = _cached_json_load(kb_p, {}) if os.path.exists(kb_p) else {}
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT sail_number, avg_sog, avg_vmg, avg_heel, heel_std, avg_tack_loss_m FROM coach_telemetry_logs").fetchall() if str(r["sail_number"]).upper() in sails]
    conn.close()
    per_boat = []
    for sl in sails:
        sub = [r for r in rows if str(r["sail_number"]).upper() == sl]
        ath = roster.get(sl, {})
        wt = float(ath.get("weight_kg") or 35.0)
        ah = round(sum(float(x["avg_heel"] or 0) for x in sub) / max(1, len(sub)), 1)
        hs = round(sum(float(x["heel_std"] or 0) for x in sub) / max(1, len(sub)), 2)
        av = round(sum(float(x["avg_vmg"] or 0) for x in sub) / max(1, len(sub)), 2)
        task = ("Откренивание + сброс шкотом на порывах +15%" if (focus_mode == "gusts" or (focus_mode == "auto" and (ah > 13.0 or wt < 29.0))) else ("Серия 12 оверштагов: выход на +2-3° полнее" if focus_mode == "tacks" else "Контроль VMG, повороты строго на заходе (Header)"))
        per_boat.append(f"{sl} ({wt} кг, {ath.get('group', 'ГНП-1')}): VMG {av} уз · крен {ah}° (±{hs}°) → {task}")
    c_w = get_db(); wr = c_w.execute("SELECT wind_speed_kts FROM regatta_state WHERE id=1").fetchone(); c_w.close()
    tws_live = float(wr[0] if wr and wr[0] else 11.5)
    w_band = "< 8 уз" if tws_live < 8 else ("8–13 уз" if tws_live <= 13 else "> 13 уз")
    mat = kb.get("weight_wind_matrix") or []
    avg_wt = sum(float((roster.get(sl) or {}).get("weight_kg") or 34.0) for sl in sails) / max(1, len(sails))
    wt_band = "20–28 кг" if avg_wt <= 28.5 else ("29–38 кг" if avg_wt <= 38.5 else "39–50 кг")
    rig = dict(next((m for m in mat if m.get("wind") == w_band and m.get("weight_band") == wt_band), {"wind": w_band, "weight_band": wt_band}))
    rig["tws_live"] = round(tws_live, 1)
    ns_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base", "ioda_northsails_optimist_2026.json")
    if os.path.exists(ns_p):
        rig["north_sails_2026"] = _cached_json_load(ns_p, {}).get("north_sails_2026", {})
    plan = {"created_at": time.strftime("%d.%m.%Y %H:%M"), "coach": coach, "mode": focus_mode, "sails": sails, "rig": rig, "per_boat": per_boat}
    fn = f"plan_{int(time.time())}.json"
    _atomic_json_dump(os.path.join(d, fn), plan, indent=2)
    return {"ok": True, "file": fn, "plan": plan}

@router.get("/api/v5/trener_docs/kb_search")
async def search_trener_kb(q: str = "", category: str = "all"):
    kb_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base", "coach_discovered_kb.json")
    raw = _cached_json_load(kb_p, {}).get("items", []) if os.path.exists(kb_p) else []
    noise = ("logs\\", "regatta_archives\\", "Results_All_Regata\\", "_archive_trash\\")
    ql = q.strip().lower()
    items = []
    for it in raw:
        src = str(it.get("source") or "")
        if any(n in src for n in noise):
            continue
        cat = "docs_pdf" if src.startswith("Documents\\") else ("sailing_races" if src.startswith("SailingRaces\\") else "specs")
        if category != "all" and cat != category:
            continue
        blob = (src + " " + " ".join(it.get("headings") or [])).lower()
        if ql and ql not in blob:
            continue
        items.append({"source": src, "cat": cat, "size_kb": round(int(it.get("size_b") or 0) / 1024, 1), "headings": it.get("headings") or []})
    return {"ok": True, "total": len(items), "items": items[:40]}

@router.get("/api/v5/trener_docs/rules_base")
async def list_trener_rules_base(q: str = ""):
    rb = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base")
    ql = q.strip().lower()
    items = []
    for fn in sorted(os.listdir(rb)) if os.path.isdir(rb) else []:
        if not fn.endswith(".json"):
            continue
        fp = os.path.join(rb, fn)
        try:
            d = _cached_json_load(fp, {})
            title = (d.get("doc_title") or d.get("title") or d.get("name") or fn) if isinstance(d, dict) else fn
            keys = ", ".join(list(d.keys())[:6]) if isinstance(d, dict) else f"list[{len(d)}]"
        except Exception:
            title, keys = fn, ""
        if ql and ql not in (fn + " " + str(title) + " " + keys).lower():
            continue
        items.append({"file": fn, "title": str(title)[:115], "keys": keys, "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return {"ok": True, "count": len(items), "items": items}

@router.get("/api/v5/trener_docs/plans")
async def list_trener_plans(coach: str = "Ebobo"):
    d = os.path.join(_coach_dir(coach), "plans")
    os.makedirs(d, exist_ok=True)
    items = []
    for fn in sorted((f for f in os.listdir(d) if f.endswith(".json")), reverse=True)[:25]:
        try:
            items.append({"file": fn, "plan": _cached_json_load(os.path.join(d, fn), {})})
        except Exception:
            pass
    return {"ok": True, "plans": items}

@router.get("/api/v5/trener_docs/mobile_summary")
async def mobile_coach_summary():
    base = os.path.dirname(os.path.abspath(__file__))
    bp = os.path.join(base, "SIMULATION", "fleet_brain.json")
    ns_p = os.path.join(base, "..", "rules_base", "ioda_northsails_optimist_2026.json")
    brain = _cached_json_load(bp, {}) if os.path.exists(bp) else {}
    ns = _cached_json_load(ns_p, {}).get("north_sails_2026", {}) if os.path.exists(ns_p) else {}
    cw = get_db(); wr = cw.execute("SELECT wind_speed_kts, wind_dir_deg FROM regatta_state WHERE id=1").fetchone(); cw.close()
    tws = float(wr[0] if wr and wr[0] else 12.0)
    band = "light_flat" if tws < 8 else ("medium_flat" if tws <= 13 else "strong_flat")
    tie_k = "light" if tws < 8 else ("medium" if tws <= 13 else "strong")
    return {"ok": True, "tws": round(tws, 1), "rake_cm": (ns.get("mast_rake_cm") or {}).get(band, 279), "sail_ties_mm": (ns.get("sail_ties_mm_top_down") or {}).get(tie_k, "0-2-2-2-3-3-2-1"), "brain": list(brain.values())[:6]}

@router.get("/api/v5/trener_docs/debrief_journal")
async def get_debrief_journal(coach: str = "Ebobo", boat_class: str = ""):
    d = _coach_dir(coach)
    jp = os.path.join(d, "debrief_journal.json")
    hist = _cached_json_load(jp, []) if os.path.exists(jp) else []
    bp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION", "fleet_brain.json")
    brain = _cached_json_load(bp, {}) if os.path.exists(bp) else {}
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT race_num, sail_number, athlete_name, avg_sog, avg_vmg, avg_heel, heel_std, avg_rudder, avg_tack_loss_m FROM coach_telemetry_logs WHERE LOWER(coach_id)=LOWER(?) ORDER BY race_num ASC, sail_number ASC", (coach,)).fetchall()]
    conn.close()
    c_ent = get_db()
    cls_map = {str(r[0]).upper(): str(r[1] or "Оптимист") for r in c_ent.execute("SELECT e.sail_number, COALESCE(c.name, 'Оптимист') FROM entries e LEFT JOIN regatta_classes c ON e.class_id = c.id").fetchall()}
    c_ent.close()
    by_sail = {}
    for r in rows:
        by_sail.setdefault(str(r["sail_number"]).upper(), []).append(r)
    import coach_learning_engine as cle
    lmap = (cle.load_learning_state(coach).get('boats') or {})
    trends = []
    for sl in sorted(by_sail.keys(), key=lambda x: _sail_sort_key({"sail_number": x})):
        b_cls = cls_map.get(sl, "Оптимист")
        if boat_class and boat_class != "ALL" and b_cls.lower() != boat_class.strip().lower():
            continue
        seq = by_sail[sl]
        first, last = seq[0], seq[-1]
        dvmg = round(float(last["avg_vmg"] or 0) - float(first["avg_vmg"] or 0), 2)
        dheel = round(abs(float(last["avg_heel"] or 0) - 10.5) - abs(float(first["avg_heel"] or 0) - 10.5), 2)
        b = _brain_lookup(brain, b_cls, sl)
        bdeg, bm, opt_twa = b.get("bias_deg", 0.0), b.get("bias_m", 0.0), b.get("opt_twa", 45.0)
        end_lbl = "Старт. буй" if float(bm or 0) < 0 else "Судно ГК"
        smart = f"Перекос линии (Bias): {bdeg}° ({bm} м) · Выгоднее: {end_lbl}. Опт. угол лавировки {opt_twa}°. Крен {last['avg_heel']}° (руль {last['avg_rudder']}°)."
        verdict = "РОСТ ЭФФЕКТИВНОСТИ" if (dvmg > 0 or dheel < 0) else ("СТАБИЛЬНО" if dvmg == 0 else "НУЖНА КОРРЕКЦИЯ")
        _lr = lmap.get(sl) or {}
        trends.append({"sail_number": sl, "boat_class": b_cls, "level": int(_lr.get("level") or 1), "xp": int(_lr.get("xp") or 0), "plan_file": str(_lr.get("active_plan_file") or "auto"), "athlete": last["athlete_name"], "races": len(seq), "vmg_first": first["avg_vmg"], "vmg_last": last["avg_vmg"], "delta_vmg": dvmg, "heel_last": last["avg_heel"], "verdict": verdict, "smart_interpretation": smart})
    return {"ok": True, "coach": coach, "journal_file": jp, "entries_count": len(hist), "saved_entries": hist[-15:], "trends": trends}

@router.post("/api/v5/trener_docs/debrief_journal")
async def record_debrief_snapshot(payload: dict):
    coach = str(payload.get("coach") or "Ebobo")
    note = str(payload.get("note") or "Контрольная фиксация после гонки").strip()
    cur = await get_debrief_journal(coach)
    jp = cur["journal_file"]
    hist = _cached_json_load(jp, []) if os.path.exists(jp) else []
    snap = {"ts": time.strftime("%d.%m.%Y %H:%M"), "note": note, "trends": cur["trends"]}
    hist.append(snap)
    _atomic_json_dump(jp, hist, indent=2)
    return {"ok": True, "entries_count": len(hist), "snapshot": snap}

@router.get("/api/v5/trener_docs/athlete_evolution")
async def get_athlete_evolution(coach: str = "Ebobo", sail: str = "RUS 101", date_from: str = "", date_to: str = ""):
    from datetime import datetime
    sl = sail.strip().upper()
    d = _coach_dir(coach)
    jp = os.path.join(d, "debrief_journal.json")
    hist = _cached_json_load(jp, []) if os.path.exists(jp) else []

    def _in_range(ts_str: str) -> bool:
        if not date_from and not date_to:
            return True
        raw = (ts_str or "").strip().split(" ")[0]
        iso = ""
        for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
            try:
                iso = datetime.strptime(raw, fmt).strftime("%Y-%m-%d")
                break
            except Exception:
                pass
        if not iso:
            return True
        if date_from and iso < date_from:
            return False
        if date_to and iso > date_to:
            return False
        return True

    points = []
    for snap in hist:
        ts_s = str(snap.get("ts") or "")
        if not _in_range(ts_s):
            continue
        match = next((t for t in (snap.get("trends") or []) if str(t.get("sail_number") or "").upper() == sl), None)
        if match:
            points.append({
                "ts": ts_s,
                "note": snap.get("note") or "",
                "races": int(match.get("races") or 0),
                "vmg": float(match.get("vmg_last") or 0.0),
                "delta_vmg": float(match.get("delta_vmg") or 0.0),
                "heel": float(match.get("heel_last") or 0.0),
                "verdict": match.get("verdict") or "",
                "smart": match.get("smart_interpretation") or "",
            })

    if not points:
        conn = get_db()
        rows = [dict(r) for r in conn.execute("SELECT race_num, avg_vmg, avg_heel, heel_std, avg_rudder FROM coach_telemetry_logs WHERE UPPER(sail_number)=? ORDER BY id ASC", (sl,)).fetchall()]
        conn.close()
        for r in rows[-20:]:
            points.append({
                "ts": f"Гонка #{r['race_num']}",
                "note": "Телеметрия заезда",
                "races": int(r["race_num"] or 0),
                "vmg": float(r["avg_vmg"] or 0.0),
                "delta_vmg": 0.0,
                "heel": float(r["avg_heel"] or 0.0),
                "verdict": "НОРМА" if 8.0 <= float(r["avg_heel"] or 0.0) <= 12.5 else "КОРРЕКЦИЯ КРЕНА",
                "smart": f"Крен {r['avg_heel']}° (±{r['heel_std']}°) · руль {r['avg_rudder']}°",
            })

    dvmg_tot = round(points[-1]["vmg"] - points[0]["vmg"], 2) if len(points) >= 2 else 0.0
    dheel_tot = round(points[-1]["heel"] - points[0]["heel"], 1) if len(points) >= 2 else 0.0
    c_res = get_db()
    fin_rows = c_res.execute("SELECT race_id, row_order, penalty_code FROM race_protocols WHERE protocol_type='FINISH' AND UPPER(sail_number)=? ORDER BY id DESC LIMIT 12", (sl,)).fetchall()
    c_res.close()
    off_res = [f"Гн#{r[0]}: {r[2] or (str(r[1]) + ' м')}" for r in fin_rows]
    return {"ok": True, "coach": coach, "sail_number": sl, "date_from": date_from, "date_to": date_to, "count": len(points), "delta_vmg_period": dvmg_tot, "delta_heel_period": dheel_tot, "official_results": off_res, "points": points}

@router.post("/api/v5/trener_docs/athlete_level")
async def update_athlete_level(payload: dict):
    coach = str(payload.get("coach") or "Ebobo")
    sail = str(payload.get("sail_number") or "RUS 101").strip().upper()
    op = str(payload.get("op") or "up").strip().lower()
    fp = os.path.join(_coach_dir(coach), "learning_state.json")
    st = _cached_json_load(fp, {}) if os.path.exists(fp) else {"coach": coach, "boats": {}}
    bmap = st.setdefault("boats", {})
    rec = bmap.get(sail) or {"sail": sail, "athlete": sail, "xp": 0, "level": 1, "races": 0, "skill_bonus": 0.0, "opt_twa": 45.0, "heel_trim": 1.0, "start_frac": 0.5, "active_plan_mode": "auto", "active_plan_file": "auto"}
    if op == "reset":
        rec["level"], rec["xp"], rec["skill_bonus"] = 1, 0, 0.0
    else:
        lvl = min(10, int(rec.get("level") or 1) + 1)
        rec["level"] = lvl
        rec["xp"] = max(int(rec.get("xp") or 0), (lvl - 1) * 100)
        rec["skill_bonus"] = round(min(0.18, 0.012 * (lvl - 1)), 4)
    bmap[sail] = rec
    _atomic_json_dump(fp, st, indent=2)
    return {"ok": True, "sail_number": sail, "level": rec["level"], "xp": rec["xp"], "skill_bonus": rec["skill_bonus"]}
