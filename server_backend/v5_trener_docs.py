from debrief_schemas_v52 import EngineeringDebriefResponse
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

@router.get("/api/v5/trener_docs/match_race_notebook_template")
async def api_match_race_notebook_template():
    g = _cached_json_load("rules_base/match_racing_guide_v1.json", {})
    secs = g.get("coach_notebook_sections") or []
    return {"ok": True, "sections": secs, "extra_section": {"key": "questions", "ru": "Вопросы тренеру и ампайру", "en": "Questions for Coach & Umpire"}}

@router.post("/api/v5/trener_docs/match_race_penalty_pull/{regatta_id}")
async def api_match_race_penalty_pull(regatta_id: int, payload: dict):
    import v5_stage34_ops as s34
    body = dict(payload or {})
    body["reason"] = "PENALTY_KILLING"
    return await s34.api_request_pull_window(regatta_id, body)

@router.get("/api/v5/trener_docs/protest_skipper_card")
async def api_protest_skipper_card(boat_class: str = "Оптимист", tws: float = 12.0):
    from unified_boat_math import CLASS_LOA_M, base_polar_kts
    guide = _cached_json_load("rules_base/protest_prep_guide_v1.json", {})
    loa = float(CLASS_LOA_M.get(boat_class.strip().lower(), 2.31))
    up_kts = float(base_polar_kts(boat_class, tws, 45.0))
    up_mps = round(up_kts * 0.5144, 2)
    table = {
        "boat_class": boat_class,
        "tws_kts": tws,
        "loa_m": loa,
        "speed_mps_by_tws": up_mps,
        "tack_duration_s": round(2.6 + loa * 0.75, 1),
        "gybe_duration_s": round(2.1 + loa * 0.65, 1),
        "tack_upwind_gain_m": round(up_mps * 2.2, 1),
        "accel_0_to_full_s": round(3.0 + loa * 0.9, 1),
        "penalty_circle_time_s": round(7.0 + loa * 2.4, 1),
        "penalty_circle_diameter_m": round(loa * 3.1, 1),
    }
    return {"ok": True, "boat_performance_table": table, "answer_discipline": guide.get("answer_discipline_3_steps") or [], "hearing_stages": guide.get("hearing_stages_appendix_m") or [], "overlap_checklist": ["Была ли связанность (overlap)?", "Дистанция между бортами в длинах корпуса (LOA)?", "Сколько секунд оставалось до контакта?"], "rrs_map": guide.get("legacy_to_rrs2025_map") or []}

@router.get("/api/v5/trener_docs/upwind_trim_card")
async def api_upwind_trim_card(boat_class: str = "Оптимист", tws: float = 10.0, sea_state: str = "normal"):
    g = _cached_json_load("rules_base/upwind_trim_guide_v1.json", {})
    mat = g.get("wind_and_sea_matrix") or {}
    states = mat.get("sea_states") or {}
    sea_key = sea_state.strip().lower() if sea_state.strip().lower() in states else "normal"
    adapt = g.get("class_adaptation_rule") or {}
    is_single = boat_class.strip().lower() in [x.lower() for x in (adapt.get("single_sail_no_backstay") or [])]
    controls = dict(g.get("control_hierarchy") or {})
    if is_single:
        controls["secondary"] = ["sprit_and_boom_vang"]
        controls["tertiary"] = ["cunningham", "outhaul"]
    return {
        "ok": True,
        "boat_class": boat_class,
        "single_sail_mode": is_single,
        "tws_kts": max(float(mat.get("tws_min_kts") or 6), min(float(mat.get("tws_max_kts") or 16), float(tws))),
        "sea_state": sea_key,
        "sea_profile": states.get(sea_key) or {},
        "puff_response": g.get("puff_response_sequence") or {},
        "control_hierarchy": controls,
        "scale_rules": g.get("scale_normalization_rules") or {},
        "quiz": g.get("quiz_questions") or [],
        "glossary_pairs": g.get("glossary_pairs") or [],
    }

@router.get("/api/v5/trener_docs/downwind_1v1_interpret")
async def api_downwind_1v1_interpret(
    coach: str = "Ebobo",
    boat_class: str = "Оптимист",
    gap_loa: float = 2.4,
    rudder_peak_deg: float = 8.0,
    attack_toward_middle: bool = True,
    hot_exit_trimmed: bool = True,
    tws: float = 10.0,
):
    g = _cached_json_load("rules_base/downwind_1v1_guide_v1.json", {})
    roster = (get_trener_roster(coach) or {}).get("athletes") or []
    win = g.get("distance_windows_loa") or {"luff_trap_max_loa": 1.0, "optimal_jibe_attack_min_loa": 2.0, "optimal_jibe_attack_max_loa": 3.0}
    findings = []
    if gap_loa <= float(win["luff_trap_max_loa"]):
        findings.append("Опасно близко (<= 1 LOA): соперник может привести вверх (To the Moon) и уйти в чистый ветер — безопаснее Cross Over")
    elif float(win["optimal_jibe_attack_min_loa"]) <= gap_loa <= float(win["optimal_jibe_attack_max_loa"]) and attack_toward_middle:
        findings.append("Оптимальное окно 2–3 LOA к центру: ветровая тень накрывает соперника без риска контрприведения")
    elif not attack_toward_middle:
        findings.append("Атака к краю дистанции открывает сопернику коридор внутрь — удерживать центр (Protect the Middle)")
    else:
        findings.append("Дистанция > 3 LOA: держать скорость и умеренный спуск (Soak), в слабый ветер не переспускаться")
    if rudder_peak_deg > 12.0:
        findings.append(f"Фордевинд выполнен рулём (пик {rudder_peak_deg:.0f}°): переносить управление на вес корпуса")
    if not hot_exit_trimmed:
        findings.append("Выход Come Out Hot без синхронного добора парусов: заранее предупреждать команду и добирать под вымпельный ветер")
    if tws < 8.0:
        findings.append("Слабый ветер (< 8 уз): не затягивать Soak и избегать ветровой тени наветренной лодки при Cross Over")
    return {"ok": True, "coach": coach, "boat_class": boat_class, "athletes_count": len(roster[:10]), "athletes": [a.get("name") or a.get("sail_number") for a in roster[:10]], "findings": findings, "tactical_states": g.get("tactical_states") or [], "checks": g.get("athlete_checks") or []}

@router.get("/api/v5/trener_docs/upwind_1v1_interpret")
async def api_upwind_1v1_interpret(
    coach: str = "Ebobo",
    boat_class: str = "Оптимист",
    gap_loa: float = 2.5,
    rudder_peak_deg: float = 9.0,
    protect_middle: bool = True,
    clean_air_ok: bool = True,
    tws: float = 10.0,
):
    g = _cached_json_load("rules_base/upwind_1v1_guide_v1.json", {})
    roster = (get_trener_roster(coach) or {}).get("athletes") or []
    findings = []
    if gap_loa < 1.0:
        findings.append("Слишком близкий поворот (< 1 LOA): риск нарушения ППГ-25 Пр. 13/15 и потери хода при выходе")
    elif gap_loa <= 2.0:
        findings.append("Зона подветренного поворота (lee-bow, 1–2 LOA): важен быстрый разгон, иначе соперник переедет сверху")
    elif gap_loa <= 5.0 and protect_middle:
        findings.append("Рабочее свободное прикрытие (2–5 LOA) со стороны центра: контроль дистанции без лишних поворотов")
    elif not protect_middle:
        findings.append("Поворот смещён к краю дистанции: соперник получает свободный выход в центр")
    else:
        findings.append("Дистанция > 5 LOA: приоритет — скорость и сторона следующего захода ветра, а не дуэль")
    if rudder_peak_deg > 12.0:
        findings.append(f"Резкая перекладка руля на оверштаге ({rudder_peak_deg:.0f}°): тормозит корпус в фазе приведения")
    if not clean_air_ok:
        findings.append("Лодка в отработанном воздухе: увалиться на 3–5° для разгона или уйти коротким контргалсом")
    return {"ok": True, "coach": coach, "boat_class": boat_class, "athletes_count": len(roster[:10]), "findings": findings, "checks": g.get("athlete_checks") or [], "source_excerpt": (g.get("source_excerpt") or "")[:900]}


@router.get("/api/v5/trener_docs/prestart_card")
async def api_prestart_card(phase: str = "all"):
    g = _cached_json_load("rules_base/prestart_guide_v1.json", {})
    return {"ok": True, "phase": phase, "entry": g.get("entry") or {}, "first_meeting": g.get("first_meeting") or {}, "middle_phase": g.get("middle_phase") or {}, "final_approach": g.get("final_approach") or {}, "both_rule": g.get("both_rule") or ""}

@router.get("/api/v5/trener_docs/heavy_puff_card")
async def api_heavy_puff_card(boat_class: str = "Оптимист", tws: float = 17.0):
    g = _cached_json_load("rules_base/heavy_puff_guide_v1.json", {})
    low = boat_class.strip().lower()
    mech_map = g.get("boat_mechanisms") or {}
    if any(x in low for x in ("оптим", "optim", "луч", "ilca", "кадет", "420", "29er", "49er", "финн")):
        mech = mech_map.get("dinghy_vang_sheeting") or ""
    else:
        mech = mech_map.get("keelboat_moderate") or ""
    thr = g.get("heavy_air_threshold_kts") or {"min": 15, "max": 20}
    return {"ok": True, "boat_class": boat_class, "tws_kts": tws, "is_heavy_air": float(tws) >= float(thr.get("min") or 15), "countdown_call": g.get("countdown_call") or "Puff in 3-2-1!", "physics": g.get("physics") or "", "sequence": g.get("sequence") or [], "class_mechanism": mech, "all_mechanisms": mech_map}

@router.get("/api/v5/trener_docs/penalty_c7_calc")
async def api_penalty_c7_calc(leg: int = 1, lead_loa: float = 3.5, in_mark_zone: bool = False, is_finish_zone: bool = False, gate_bias_deg: float = 0.0):
    g = _cached_json_load("rules_base/match_playbook_4ed_v1.json", {})
    pe = g.get("penalty_engine") or {}
    up = leg in (1, 3)
    cfg = pe.get("upwind_legs_1_3" if up else "downwind_legs_2_4") or {}
    need = float(cfg.get("min_lead_loa") or (3.0 if up else 4.0))
    zone_ok = (not in_mark_zone) or is_finish_zone
    verdict = "Запрещено в зоне верхнего/нижнего знака (C7.3(b)) — используйте 10 & Tack после выхода" if not zone_ok else ("Spin & Win: запаса хватает" if lead_loa >= need else "Недостаточно отрыва: Draw Them In / Luff & Spin")
    gate_warn = "Перекос ворот >= 10°: выгоднее идти на наветренный знак ворот" if gate_bias_deg >= 10.0 else "Ворота 3 LOA в допуске"
    return {"ok": True, "leg": leg, "maneuver": cfg.get("maneuver") or "", "required_lead_loa": need, "play_2_loa": 2.0, "verdict": verdict, "gate_status": gate_warn}

@router.get("/api/v5/trener_docs/drills_catalog")
async def api_drills_catalog(group: str = "all"):
    cat = (_cached_json_load("rules_base/match_playbook_4ed_v1.json", {})).get("drills_catalog") or {}
    keys = [group] if group in cat else list(cat.keys())
    items = [{"group": k, "drill": d} for k in keys for d in (cat.get(k) or [])]
    return {"ok": True, "total": len(items), "items": items}

@router.get("/api/v5/trener_docs/kb_registry_audit")
async def api_kb_registry_audit():
    import os
    want = [
        "class_specs_v5.json",
        "vfps_id_registry_guide.json",
        "marine_glossary_ru_en.json",
        "match_racing_guide_v1.json",
        "protest_prep_guide_v1.json",
        "upwind_trim_guide_v1.json",
        "downwind_1v1_guide_v1.json",
        "upwind_1v1_guide_v1.json",
        "prestart_guide_v1.json",
        "heavy_puff_guide_v1.json",
        "match_playbook_4ed_v1.json",
        "rc_rig_tuning_dreyer_v1.json",
    ]
    rdir = "rules_base" if os.path.isdir("rules_base") else os.path.join("..", "rules_base")
    status = {fn: os.path.isfile(os.path.join(rdir, fn)) for fn in want}
    return {"ok": all(status.values()), "active_count": sum(status.values()), "total_expected": len(want), "files": status}

@router.get("/api/v5/trener_docs/rc_rig_card")
async def api_rc_rig_card(arm_main_a: float = 100.0, arm_jib_b: float = 100.0, free_main_flg: float = 45.0, free_jib_flf: float = 40.0):
    g = _cached_json_load("rules_base/rc_rig_tuning_dreyer_v1.json", {})
    ratio_main = free_main_flg / max(1.0, arm_main_a)
    ratio_jib = free_jib_flf / max(1.0, arm_jib_b)
    if ratio_jib > ratio_main * 1.03:
        verdict = "SWF > SWG: стаксель-гик обгоняет грота-гик при травлении — сдвинуть точку стаксель-шкота вперёд"
    elif ratio_jib < ratio_main * 0.85:
        verdict = "SWF заметно меньше SWG: стаксель сильно отстаёт при травлении — выровнять плечо B или свободную длину FLF"
    else:
        verdict = "Оптимум по Дрейеру: SWF равен или чуть меньше SWG (закрыто 1°/4°, открыто 85°)"
    return {"ok": True, "sheet_balance": verdict, "slot_and_sheet_travel": g.get("slot_and_sheet_travel") or {}, "mast_rake": g.get("mast_rake_and_balance") or {}, "wrinkles": g.get("wrinkle_diagnostics") or {}}

@router.get("/api/v5/trener_docs/ws_casebook_search")
async def api_ws_casebook_search(rule: str = "", q: str = "", limit: int = 5):
    data = _cached_json_load("rules_base/ws_casebook_index_v1.json", {})
    r_clean = rule.strip()
    q_low = q.strip().lower()
    hits = []
    for c in data.get("cases") or []:
        if r_clean and not any(x == r_clean or x.startswith(r_clean + ".") for x in (c.get("rules") or [])):
            continue
        if q_low and q_low not in (c.get("summary") or "").lower():
            continue
        hits.append(c)
        if len(hits) >= max(1, min(20, int(limit))):
            break
    return {"ok": True, "active_cases_total": data.get("active_cases_count", 0), "matches": hits}

@router.get("/api/v5/trener_docs/elvstrom_search")
async def api_elvstrom_search(topic: str = "tacking", limit: int = 3):
    data = _cached_json_load("rules_base/elvstrom_technique_index_v1.json", {})
    t_key = topic.strip().lower()
    found = next((t for t in (data.get("topics") or []) if t.get("topic") == t_key), None)
    if not found and (data.get("topics") or []):
        found = data["topics"][0]
    ex = (found or {}).get("excerpts") or []
    return {"ok": True, "total_pages": data.get("total_pages", 0), "topic": (found or {}).get("title", ""), "pages_matched": (found or {}).get("pages_matched", 0), "excerpts": ex[:max(1, min(8, int(limit)))]}

@router.get("/api/v5/trener_docs/marchaj_search")
async def api_marchaj_search(topic: str = "sail_aero", limit: int = 3):
    data = _cached_json_load("rules_base/marchaj_aero_hydro_index_v1.json", {})
    t_key = topic.strip().lower()
    found = next((t for t in (data.get("topics") or []) if t.get("topic") == t_key), None)
    if not found and (data.get("topics") or []):
        found = data["topics"][0]
    ex = (found or {}).get("excerpts") or []
    return {"ok": True, "total_pages": data.get("total_pages", 0), "topic": (found or {}).get("title", ""), "pages_matched": (found or {}).get("pages_matched", 0), "excerpts": ex[:max(1, min(8, int(limit)))]}

@router.post("/api/v5/trener_docs/full_race_pack")
async def api_full_race_pack(payload: dict):
    from race_full_pack_analyzer import enrich_sample, build_athlete_training_plan
    wind_cfg = _cached_json_load("SIMULATION/wind_config.json", {"wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "gust_pct": 15.0, "shift_deg": 6.5})
    b_cls = str(payload.get("boat_class") or "Оптимист")
    sea = str(payload.get("sea_state") or "normal")
    raw_pts = payload.get("samples") or []
    enriched = [enrich_sample(pt, wind_cfg, b_cls, sea) for pt in raw_pts]
    plan = build_athlete_training_plan(enriched)
    return {"ok": True, "schema_version": "full_pack_v1", "coach": payload.get("coach") or "Ebobo", "source_mode": payload.get("source_mode") or "SIMULATION_SERVER", "wind_config": wind_cfg, "enriched_count": len(enriched), "sample_preview": enriched[:3], "training_plan": plan}

@router.post("/api/v5/trener_docs/engineering_debrief")
async def api_engineering_debrief(payload: dict):
    from race_full_pack_analyzer import run_engineering_debrief
    pts = payload.get("samples") or []
    return run_engineering_debrief(pts, str(payload.get("boat_class") or "Оптимист"))

@router.get("/api/v5/trener_docs/engineering_debrief_from_db")
async def api_engineering_debrief_from_db(
    sail_number: str = "RUS 101",
    period: str = "last_regatta",
    boat_class: str = "Оптимист",
    venue_type: str = "inland_lake",
    leg_length_m: float = 400.0,
    era: str = "all",
):
    import sqlite3, time as _t
    from race_full_pack_analyzer import enrich_sample, run_engineering_debrief
    wind_cfg = _cached_json_load("SIMULATION/wind_config.json", {"wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "gust_pct": 15.0, "shift_deg": 6.5})
    conn = sqlite3.connect("parus.db")
    conn.row_factory = sqlite3.Row
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(coach_telemetry_logs)").fetchall()}
    sail_col = "sail_number" if "sail_number" in cols else ("boat_id" if "boat_id" in cols else "")
    ts_col = next((c for c in ("ts", "created_at", "timestamp", "ts_epoch") if c in cols), "")
    sql = "SELECT * FROM coach_telemetry_logs"
    conds, params = [], []
    if sail_col and sail_number.strip() and sail_number.strip().upper() != "ALL":
        conds.append(f"UPPER(TRIM({sail_col})) = ?")
        params.append(sail_number.strip().upper())
    win_map = {"week": 7 * 86400, "month": 30 * 86400, "year": 365 * 86400}
    if period in win_map and ts_col:
        cutoff = _t.strftime("%Y-%m-%d %H:%M:%S", _t.localtime(_t.time() - win_map[period]))
        conds.append(f"{ts_col} >= ?")
        params.append(cutoff)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY id DESC LIMIT " + ("1000" if sail_number.strip().upper() == "ALL" else ("250" if period == "last_regatta" else "1500"))
    raw_rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
    conn.close()
    from sailing_physics_v2 import classify_row_era
    if era in ("full_computed", "legacy_partial"):
        raw_rows = [r for r in raw_rows if classify_row_era(r) == era]
    expanded = []
    for r in reversed(raw_rows):
        try:
            arr = json.loads(r.get("compact_track_json") or "[]")
        except Exception:
            arr = []
        if isinstance(arr, list) and arr:
            for h_val in arr:
                item = dict(r)
                item["heel"] = h_val
                expanded.append(enrich_sample(item, wind_cfg, boat_class, "normal"))
        else:
            expanded.append(enrich_sample(r, wind_cfg, boat_class, "normal"))
    enriched = expanded
    res = run_engineering_debrief(enriched, boat_class)
    from sailing_physics_v2 import build_engineering_debrief_payload
    from sailing_physics_v2 import diagnose_cohort_row
    res["era_debrief"] = build_engineering_debrief_payload(raw_rows[:30])
    from sailing_physics_v2 import compute_dq_score, compute_model_hashes, tack_break_even_shift_deg
    dq_rows = [r for r in raw_rows if compute_dq_score(r) >= 0.8]
    _loss = float((raw_rows[0].get("avg_tack_loss_m") if raw_rows else None) or 1.6)
    res["meta_v5_2"] = {**compute_model_hashes("optimist"), "venue_type": venue_type, "leg_length_m": float(leg_length_m), "dq_eligible_rows": len(dq_rows), "dq_rejected_rows": len(raw_rows) - len(dq_rows), "break_even_shift_deg": tack_break_even_shift_deg(_loss, float(leg_length_m))}
    res["cohort_diagnosis"] = diagnose_cohort_row(raw_rows[0], dq_rows or raw_rows) if raw_rows else {}
    from sailing_physics_v2 import attach_drills
    _cd = res["cohort_diagnosis"] or {}
    _fnd = list(_cd.get("findings") or [])
    if res["meta_v5_2"]["dq_rejected_rows"] > 0:
        _fnd.append(["sensor_dq_warning", f"rejected={res['meta_v5_2']['dq_rejected_rows']}"])
    res["recommended_drills"] = attach_drills(_fnd, _cd.get("schema_era", "full_computed"), _cd.get("distance_impact_m"))
    from sailing_physics_v2 import detect_tactical_episodes, compute_clean_balance_breakdown
    from sailing_physics_v2 import extract_judge_tactical_context, evaluate_assigned_drills
    _jctx = extract_judge_tactical_context("parus.db", sail_number, raw_rows[0].get("race_num")) if raw_rows else {}
    _wcfg = _cached_json_load("SIMULATION/wind_config.json", {})
    if _wcfg.get("shift_deg") is not None:
        _jctx["shift_deg"] = float(_wcfg["shift_deg"])
    _eps = detect_tactical_episodes(raw_rows[0], _jctx, leg_length_m=float(leg_length_m)) if raw_rows else []
    res["judge_context"] = _jctx
    res["drill_verification"] = evaluate_assigned_drills(raw_rows, res.get("recommended_drills") or [])
    res["tactical_episodes"] = _eps
    res["clean_balance"] = compute_clean_balance_breakdown(raw_rows[0], dq_rows or raw_rows, _eps, race_minutes=35.0) if raw_rows else {}
    from sailing_physics_v2 import build_engineering_debrief_response, compute_model_hashes
    _specs = _cached_json_load("rules_base/class_specs_v5.json", {})
    _mh = compute_model_hashes("optimist")
    _rmap = {r["id"]: {"venue_type": venue_type, "season_bucket": "winter_or_offseason", "class_key": "optimist", "physics_model_version": _mh["physics_model_version"], "skill_state_hash": _mh["skill_state_hash"]} for r in raw_rows if "id" in r}
    _picked, _per_sail = [], {}
    for _rr in raw_rows:
        _sn = str(_rr.get('sail_number') or '').strip().upper()
        if _per_sail.get(_sn, 0) < 10:
            _per_sail[_sn] = _per_sail.get(_sn, 0) + 1
            _picked.append(_rr)
    _picked.sort(key=lambda _x: (str(_x.get('sail_number') or ''), -int(_x.get('id') or 0)))
    _contract = build_engineering_debrief_response(_picked, _specs, row_meta_by_id=_rmap, race_minutes=35.0)
    from debrief_schemas_v52 import EngineeringDebriefResponse
    res.update(EngineeringDebriefResponse.model_validate(_contract).model_dump())
    res["sail_number"] = sail_number
    res["period"] = period
    res["db_rows_loaded"] = len(raw_rows)
    return attach_tactics_and_clean_balance(res, locals().get('raw_rows') or locals().get('rows') or [], leg_length_m=locals().get('leg_length_m', 120.0), module=locals().get('module'), polarity=locals().get('polarity'))

@router.post("/api/v5/trener_docs/apply_debrief_cycle")
async def api_apply_debrief_cycle(payload: dict):
    import sqlite3
    from physics_telemetry_loop import compute_physics_race_fields, apply_debrief_feedback
    from race_full_pack_analyzer import enrich_sample, run_engineering_debrief
    sail = str(payload.get("sail_number") or "RUS 101").strip()
    crew_kg = float(payload.get("crew_mass_kg") or 35.0)
    wind_cfg = _cached_json_load("SIMULATION/wind_config.json", {"wind_dir_deg": 0.0, "wind_speed_kts": 12.0, "gust_pct": 15.0, "shift_deg": 6.5})
    conn = sqlite3.connect("parus.db")
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM coach_telemetry_logs WHERE UPPER(TRIM(sail_number)) = ? ORDER BY id DESC LIMIT 1", (sail.upper(),)).fetchone()
    if not row:
        conn.close()
        return {"ok": False, "error": f"Нет записей для {sail}"}
    rd = dict(row)
    enr = enrich_sample(rd, wind_cfg, str(payload.get("boat_class") or "Оптимист"), str(payload.get("sea_state") or "normal"))
    deb = run_engineering_debrief([enr], str(payload.get("boat_class") or "Оптимист"))
    calc = compute_physics_race_fields(
        sail_number=sail,
        crew_mass_kg=crew_kg,
        hull_mass_kg=35.0,
        sail_area_m2=3.5,
        tws_kts=float(wind_cfg.get("wind_speed_kts") or 12.0),
        gust_pct=float(wind_cfg.get("gust_pct") or 15.0),
        shift_deg=float(wind_cfg.get("shift_deg") or 6.5),
        avg_sog=float(rd.get("avg_sog") or 4.0),
        avg_heel=float(rd.get("avg_heel") or 10.0),
        water_state=str(deb.get("water_state") or "normal"),
    )
    sets = ", ".join(f"{k}=?" for k in calc)
    conn.execute(f"UPDATE coach_telemetry_logs SET {sets} WHERE id=?", tuple(list(calc.values()) + [rd["id"]]))
    conn.commit()
    conn.close()
    skills = apply_debrief_feedback(sail, deb)
    return {"ok": True, "sail_number": sail, "row_id": rd["id"], "computed_physics": calc, "debrief": deb, "updated_skills": skills}

@router.post("/api/v5/trener_docs/apply_debrief_batch_10")
async def api_apply_debrief_batch_10(payload: dict = {}):
    from physics_telemetry_loop import PROFILES_10, sanity_check_race_row
    out = []
    for sail, prof in PROFILES_10.items():
        res = await api_apply_debrief_cycle({"sail_number": sail, "crew_mass_kg": prof["weight_kg"], "boat_class": str((payload or {}).get("boat_class") or "Оптимист")})
        if res.get("ok"):
            res["profile"] = prof
            res["sanity_warnings"] = sanity_check_race_row({"avg_sog": res["computed_physics"]["max_sog"] * 0.85, "avg_vmg": res["computed_physics"]["max_sog"] * 0.6}, res["computed_physics"])
        out.append(res)
    return {"ok": True, "processed": sum(1 for x in out if x.get("ok")), "results": out}

@router.get("/api/v5/trener_docs/athlete_skill_history")
async def api_athlete_skill_history(sail_number: str = "RUS 101", bucket: str = "day"):
    from physics_telemetry_loop import filter_skill_history
    return {"ok": True, **filter_skill_history(sail_number, bucket)}

@router.post("/api/v5/trener_docs/rig_ab_log")
async def api_rig_ab_log(payload: dict):
    import sqlite3, time as _t
    conn = sqlite3.connect("parus.db")
    conn.execute("CREATE TABLE IF NOT EXISTS rig_ab_changes (id INTEGER PRIMARY KEY AUTOINCREMENT, race_date TEXT, race_num INTEGER, sail_number TEXT, note TEXT, created_at REAL)")
    conn.execute(
        "INSERT INTO rig_ab_changes (race_date, race_num, sail_number, note, created_at) VALUES (?, ?, ?, ?, ?)",
        (str(payload.get("race_date") or _t.strftime("%Y-%m-%d")), int(payload.get("race_num") or 1), str(payload.get("sail_number") or "RUS 101").strip(), str(payload.get("note") or "").strip(), _t.time()),
    )
    conn.commit()
    conn.close()
    return {"ok": True}

@router.get("/api/v5/trener_docs/training_cycle_matrix")
async def api_training_cycle_matrix(sail_number: str = "RUS 110", coach_id: str = "Ebobo"):
    import sqlite3
    from sailing_physics_v2 import classify_row_era, percentile_rank
    conn = sqlite3.connect("parus.db")
    conn.row_factory = sqlite3.Row
    all_rows = [dict(r) for r in conn.execute("SELECT id, race_num, sail_number, coach_id, avg_vmg, heel_std, avg_rudder, max_sog, tacks_count, avg_hr, max_hr, avg_power_w, stamina_end_pct, pumping_count, sail_camber_pct, sail_twist_deg, date(ts) AS race_date FROM coach_telemetry_logs").fetchall()]
    ab_notes = [dict(r) for r in conn.execute("SELECT race_date, race_num, sail_number, note FROM rig_ab_changes WHERE sail_number=? ORDER BY id DESC LIMIT 10", (sail_number,)).fetchall()] if conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rig_ab_changes'").fetchone() else []
    conn.close()
    by_race = {}
    for r in all_rows:
        if r.get("avg_vmg") is not None:
            by_race.setdefault((r["race_date"], r["race_num"]), []).append(float(r["avg_vmg"]))
    mine = [r for r in all_rows if r.get("sail_number") == sail_number and r.get("coach_id") == coach_id]
    pcts = sorted(p for r in mine for p in [percentile_rank(r.get("avg_vmg"), by_race.get((r["race_date"], r["race_num"]), []))] if p is not None)
    def pick(q):
        return pcts[min(len(pcts) - 1, int(round((len(pcts) - 1) * q)))] if pcts else None
    p25, p75, p90 = pick(0.25), pick(0.75), pick(0.90)
    iqr = round(p75 - p25, 1) if (p25 is not None and p75 is not None) else None
    r1 = [float(r["heel_std"]) for r in mine if r.get("race_num") == 1 and r.get("heel_std") is not None]
    r34 = [float(r["heel_std"]) for r in mine if r.get("race_num") in (3, 4) and r.get("heel_std") is not None]
    fatigue_delta = round((sum(r34) / len(r34)) - (sum(r1) / len(r1)), 2) if (r1 and r34) else None
    eras = {e: sum(1 for r in mine if classify_row_era(r) == e) for e in ("full_computed", "legacy_partial")}
    return {"ok": True, "sail_number": sail_number, "coach_id": coach_id, "eras": eras, "vmg_pct_p90": p90, "vmg_pct_iqr": iqr, "heel_std_delta_r34_vs_r1": fatigue_delta, "ab_notes": ab_notes}

@router.post("/api/v5/trener_docs/post_finish_voice")
async def api_post_finish_voice(payload: dict):
    import sqlite3, time as _t
    conn = sqlite3.connect("parus.db")
    conn.execute("CREATE TABLE IF NOT EXISTS post_finish_voice_notes (id INTEGER PRIMARY KEY AUTOINCREMENT, race_date TEXT, race_num INTEGER, sail_number TEXT, speed_feel TEXT, worked_decision TEXT, external_blocker TEXT, created_at REAL)")
    conn.execute(
        "INSERT INTO post_finish_voice_notes (race_date, race_num, sail_number, speed_feel, worked_decision, external_blocker, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (str(payload.get("race_date") or _t.strftime("%Y-%m-%d")), int(payload.get("race_num") or 1), str(payload.get("sail_number") or "RUS 101").strip(), str(payload.get("speed_feel") or ""), str(payload.get("worked_decision") or ""), str(payload.get("external_blocker") or ""), _t.time()),
    )
    conn.commit()
    conn.close()
    return {"ok": True}

@router.get("/api/v5/trener_docs/field_experiments_card")
async def api_field_experiments_card(sail_number: str = "RUS 110", symptom: str = "unstable_heel_cv", venue_type: str = "inland_lake"):
    import sqlite3
    from sailing_physics_v2 import compute_dq_score, percentile_rank
    kb = _cached_json_load("rules_base/coach_field_experiments_v1.json", {})
    drills = kb.get("trigger_drills_10_15m") or {}
    drill_text = drills.get(symptom) or next(iter(drills.values()), "")
    conn = sqlite3.connect("parus.db")
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT id, race_num, sail_number, avg_sog, avg_vmg, avg_heel, avg_rudder, sail_camber_pct, sail_twist_deg, compact_track_json, date(ts) AS race_date FROM coach_telemetry_logs").fetchall()]
    conn.close()
    by_race = {}
    for r in rows:
        if r.get("avg_vmg") is not None and compute_dq_score(r) >= 0.80:
            by_race.setdefault((r["race_date"], r["race_num"]), []).append(float(r["avg_vmg"]))
    elite = []
    for r in rows:
        if r.get("sail_number") != sail_number or compute_dq_score(r) < 0.80:
            continue
        p = percentile_rank(r.get("avg_vmg"), by_race.get((r["race_date"], r["race_num"]), []))
        if p is not None and p >= 75.0:
            elite.append({"race_num": r["race_num"], "vmg_pct": p, "camber": r.get("sail_camber_pct"), "twist": r.get("sail_twist_deg")})
    return {
        "ok": True,
        "sail_number": sail_number,
        "venue_type": venue_type,
        "recommended_drill": drill_text,
        "pair_rabbit_swap": kb.get("pair_rabbit_swap") or {},
        "mark_zone_3loa": kb.get("mark_zone_3loa") or {},
        "blind_instruments_cycle": kb.get("blind_instruments_cycle") or {},
        "tuning_matrix_top_quartile_count": len(elite),
        "tuning_matrix_ready": len(elite) >= 10,
        "top_quartile_samples": elite[:5],
    }

@router.get("/api/v5/trener_docs/engineering_debrief_strict", tags=["trener_docs"])
async def api_engineering_debrief_strict(sail_number: str = "RUS 110", period: str = "last_regatta", boat_class: str = "Оптимист", venue_type: str = "inland_lake", leg_length_m: float = 400.0):
    d = await api_engineering_debrief_from_db(sail_number=sail_number, period=period, boat_class=boat_class, venue_type=venue_type, leg_length_m=leg_length_m)
    sub = {k: d[k] for k in ("endpoint", "contract_version", "counts", "items") if k in d}
    return EngineeringDebriefResponse.model_validate(sub)

@router.post("/api/v5/trener_docs/rpe_checkin")
async def api_rpe_checkin(payload: dict):
    import sqlite3, time as _t
    rpe = max(1, min(10, int(payload.get("rpe") or 5)))
    sail = str(payload.get("sail_number") or "RUS 110").strip()
    rnum = int(payload.get("race_num") or 1)
    rdate = str(payload.get("race_date") or _t.strftime("%Y-%m-%d"))
    conn = sqlite3.connect("parus.db")
    conn.execute("CREATE TABLE IF NOT EXISTS athlete_rpe_logs (id INTEGER PRIMARY KEY AUTOINCREMENT, race_date TEXT, race_num INTEGER, sail_number TEXT, rpe INTEGER, model_stamina_pct REAL, created_at REAL)")
    conn.execute("INSERT INTO athlete_rpe_logs (race_date, race_num, sail_number, rpe, model_stamina_pct, created_at) VALUES (?, ?, ?, ?, ?, ?)", (rdate, rnum, sail, rpe, payload.get("model_stamina_pct"), _t.time()))
    recent = conn.execute("SELECT rpe, model_stamina_pct FROM athlete_rpe_logs WHERE sail_number=? ORDER BY id DESC LIMIT 3", (sail,)).fetchall()
    conn.commit()
    conn.close()
    recalibrate = len(recent) == 3 and all(x[0] >= 8 and (x[1] is not None and float(x[1]) > 70.0) for x in recent)
    return {"ok": True, "sail_number": sail, "rpe": rpe, "recalibrate_fatigue_resistance": recalibrate}

@router.post("/api/v5/trener_docs/wind_map_note")
async def api_wind_map_note(payload: dict):
    import sqlite3, time as _t
    conn = sqlite3.connect("parus.db")
    conn.execute("CREATE TABLE IF NOT EXISTS prerace_wind_maps (id INTEGER PRIMARY KEY AUTOINCREMENT, race_date TEXT, venue_type TEXT, race_num INTEGER, lane TEXT, twd_avg_deg REAL, shift_span_deg REAL, tws_delta_kts REAL, gust_pct REAL, created_at REAL)")
    conn.execute(
        "INSERT INTO prerace_wind_maps (race_date, venue_type, race_num, lane, twd_avg_deg, shift_span_deg, tws_delta_kts, gust_pct, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (str(payload.get("race_date") or _t.strftime("%Y-%m-%d")), str(payload.get("venue_type") or "inland_lake"), int(payload.get("race_num") or 1), str(payload.get("lane") or "center"), payload.get("twd_avg_deg"), payload.get("shift_span_deg"), payload.get("tws_delta_kts"), payload.get("gust_pct"), _t.time()),
    )
    conn.commit()
    conn.close()
    return {"ok": True}

@router.post("/api/v5/trener_docs/video_clip_mark")
async def api_video_clip_mark(payload: dict):
    import sqlite3, time as _t
    conn = sqlite3.connect("parus.db")
    conn.execute("CREATE TABLE IF NOT EXISTS stern_video_marks (id INTEGER PRIMARY KEY AUTOINCREMENT, race_num INTEGER, sail_number TEXT, offset_sec REAL, event_tag TEXT, athlete_first_note TEXT, created_at REAL)")
    conn.execute(
        "INSERT INTO stern_video_marks (race_num, sail_number, offset_sec, event_tag, athlete_first_note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
        (int(payload.get("race_num") or 1), str(payload.get("sail_number") or "RUS 110").strip(), float(payload.get("offset_sec") or 0.0), str(payload.get("event_tag") or "puff"), str(payload.get("athlete_first_note") or ""), _t.time()),
    )
    conn.commit()
    conn.close()
    return {"ok": True}

@router.get("/api/v5/trener_docs/realtime_methods_card")
async def api_realtime_methods_card(sail_number: str = "RUS 110"):
    import sqlite3
    kb = _cached_json_load("rules_base/coach_realtime_methods_v1.json", {})
    conn = sqlite3.connect("parus.db")
    conn.row_factory = sqlite3.Row
    rows = [dict(r) for r in conn.execute("SELECT race_num, avg_vmg, heel_std, avg_rudder, date(ts) AS race_date FROM coach_telemetry_logs WHERE avg_hr IS NOT NULL AND sail_number=? AND avg_vmg IS NOT NULL ORDER BY id DESC LIMIT 40", (sail_number,)).fetchall()]
    conn.close()
    best = None
    if rows:
        in_band = [r for r in rows if r.get("avg_rudder") is not None and 2.0 <= abs(float(r["avg_rudder"])) <= 4.0]
        pool = in_band or rows
        best = max(pool, key=lambda r: (float(r.get("avg_vmg") or 0.0), -float(r.get("heel_std") or 99.0)))
    return {
        "ok": True,
        "sail_number": sail_number,
        "if_then_prestart_max3": (kb.get("if_then_prestart_max3") or [])[:3],
        "constraints_led_drills": (kb.get("constraints_led_drills") or {}).get("drills") or [],
        "best_segment": best,
    }

# PARUS_TACTICS_DEBRIEF_HOOK_V1
NUM_CHANNELS_15 = (
    "avg_sog", "max_sog", "avg_vmg", "avg_heel", "heel_std",
    "avg_rudder", "tacks_count", "avg_tack_loss_m",
    "avg_hr", "max_hr", "avg_power_w", "stamina_end_pct",
    "pumping_count", "sail_camber_pct", "sail_twist_deg",
)

def attach_tactics_and_clean_balance(payload, rows, leg_length_m=120.0, module=None, polarity=None):
    from sailing_physics_v2 import detect_tactical_episodes, compute_clean_balance_breakdown, _median, _to_float
    by_id = {int(r["id"]): r for r in (rows or []) if isinstance(r, dict) and r.get("id") is not None}
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return payload
    peers = list(by_id.values())
    t_vals = [_to_float(r.get("tacks_count")) for r in peers if r.get("tacks_count") is not None]
    v_vals = [_to_float(r.get("avg_vmg")) for r in peers if r.get("avg_vmg") is not None]
    rec_tacks = int(round(_median(t_vals))) if t_vals else 10
    vmg_med = _median(v_vals) if v_vals else 0.0
    for it in items:
        rid = it.get("id")
        row = by_id.get(int(rid)) if rid is not None else None
        if not row:
            continue
        for col in NUM_CHANNELS_15:
            it[col] = row.get(col)
        diag = it.get("diagnosis") if isinstance(it.get("diagnosis"), dict) else {}
        imp = diag.get("distance_impact_m") if isinstance(diag.get("distance_impact_m"), dict) else {}
        tacks = int(_to_float(row.get("tacks_count"), rec_tacks))
        vmg = _to_float(row.get("avg_vmg"), vmg_med)
        rud = abs(_to_float(row.get("avg_rudder"), 3.0))
        pump = int(_to_float(row.get("pumping_count"), 0.0))
        pen_m = imp.get("penalty_loss_m")
        if pen_m is None and pump > 0:
            pen_m = round(pump * 4.5, 2)
        ws_sec = None
        if vmg_med > 0.0 and vmg < vmg_med and rud <= 4.5:
            ws_sec = round(max(16.0, (vmg_med - vmg) * 90.0), 1)
        shift_deg = 3.5 if (tacks < rec_tacks and vmg >= vmg_med) else 0.0
        ctx = {
            "leg_length_m": leg_length_m,
            "start_penalty_m": imp.get("start_penalty_m"),
            "penalty_loss_m": pen_m,
            "shift_deg": shift_deg,
            "recommended_tacks": rec_tacks,
            "wind_shadow_sec": ws_sec,
        }
        eps = detect_tactical_episodes(row, context=ctx, leg_length_m=leg_length_m)
        if module:
            eps = [e for e in eps if e.get("module") == module]
        if polarity in ("good", "risk"):
            eps = [e for e in eps if e.get("polarity") == polarity]
        it["tactical_episodes"] = eps
        it["clean_balance"] = compute_clean_balance_breakdown(row, rows, eps)
    return payload
