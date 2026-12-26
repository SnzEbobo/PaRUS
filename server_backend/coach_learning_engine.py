
def _atomic_json_dump(path, obj, indent=2):
    import json as _j, os as _o
    _o.makedirs(_o.path.dirname(_o.path.abspath(path)), exist_ok=True)
    _tmp = str(path) + '.tmp'
    with open(_tmp, 'w', encoding='utf-8') as _f:
        _j.dump(obj, _f, ensure_ascii=False, indent=indent)
    _o.replace(_tmp, path)

import os, json, time, statistics

TRENER_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "trener_Docs"))
BRAIN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION", "fleet_brain.json")

def _coach_dir(coach: str) -> str:
    safe = "".join(c for c in (coach or "Ebobo") if c.isalnum() or c in ("_", "-")) or "Ebobo"
    d = os.path.join(TRENER_ROOT, safe)
    os.makedirs(os.path.join(d, "plans"), exist_ok=True)
    return d

def _latest_plan(coach: str) -> dict:
    pdir = os.path.join(_coach_dir(coach), "plans")
    files = sorted((f for f in os.listdir(pdir) if f.endswith(".json")), reverse=True)
    if not files:
        return {"mode": "auto", "file": "auto_default", "per_boat": []}
    try:
        data = json.load(open(os.path.join(pdir, files[0]), encoding="utf-8"))
        data["file"] = files[0]
        return data
    except Exception:
        return {"mode": "auto", "file": files[0], "per_boat": []}

def load_learning_state(coach: str = "Ebobo") -> dict:
    fp = os.path.join(_coach_dir(coach), "learning_state.json")
    return json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else {"coach": coach, "boats": {}}

def apply_experience_to_fleet(fleet: list, coach: str = "Ebobo") -> list:
    st = load_learning_state(coach).get("boats") or {}
    brain = json.load(open(BRAIN_PATH, encoding="utf-8")) if os.path.exists(BRAIN_PATH) else {}
    for b in fleet:
        if str(b.get("coach_name") or coach).lower() != str(coach).lower():
            continue
        sail = str(b.get("sail") or "").upper()
        cid = str(b.get("cid") or "")
        rec = st.get(sail) or {}
        br = brain.get(cid) if isinstance(brain.get(cid), dict) else {}
        bonus = min(0.18, float(rec.get("skill_bonus") or 0.0))
        b["skill"] = round(min(1.22, float(b.get("skill") or 0.96) + bonus), 4)
        b["frac"] = float(rec.get("start_frac") or br.get("start_frac") or b.get("frac") or 0.5)
        b["advice"] = {
            "opt_twa": round(max(43.2, 46.5 - 0.35 * (int(rec.get("level") or 1) - 1)), 1),
            "header_sens_deg": round(max(1.6, 3.4 - 0.18 * (int(rec.get("level") or 1) - 1)), 2),
            "tack_loss_k": round(max(0.014, 0.028 - 0.0014 * (int(rec.get("level") or 1) - 1)), 4),
            "heel_trim": float(rec.get("heel_trim") or br.get("heel_trim") or 1.0),
            "start_frac": b["frac"],
            "level": int(rec.get("level") or 1),
            "plan_mode": str(rec.get("active_plan_mode") or "auto"),
        }
    return fleet

def record_post_race_learning(coach: str, race_num: int, boats: list, bias_deg: float, bias_m: float, fav_frac: float) -> dict:
    d = _coach_dir(coach)
    state_p = os.path.join(d, "learning_state.json")
    jrn_p = os.path.join(d, "debrief_journal.json")
    state = load_learning_state(coach)
    bmap = state.setdefault("boats", {})
    plan = _latest_plan(coach)
    p_mode = str(plan.get("mode") or "auto")
    p_file = str(plan.get("file") or "auto_default")
    brain = json.load(open(BRAIN_PATH, encoding="utf-8")) if os.path.exists(BRAIN_PATH) else {}
    trends = []
    for bt in boats:
        if str(bt.get("coach_name") or coach).lower() != str(coach).lower():
            continue
        sail = str(bt.get("sail") or "").upper()
        cid = str(bt.get("cid") or "")
        avg_h = round(statistics.mean(bt["heel_log"]), 1) if bt.get("heel_log") else 10.5
        avg_s = round(statistics.mean(bt["sog_log"]), 2) if bt.get("sog_log") else 3.8
        avg_vmg = round(avg_s * 0.71, 2)
        prev = bmap.get(sail) or {"xp": 0, "level": 1, "races": 0, "skill_bonus": 0.0, "last_vmg": avg_vmg}
        heel_ok = 8.0 <= avg_h <= 12.5
        gain_xp = 25 + (15 if heel_ok else 6) + (10 if p_mode in ("gusts", "tacks", "vmg") else 5)
        xp = int(prev["xp"]) + gain_xp
        lvl = min(10, 1 + xp // 100)
        bonus = round(min(0.18, 0.012 * (lvl - 1) + (0.006 if heel_ok else 0.002)), 4)
        opt_twa = 44.5 if (heel_ok and p_mode == "vmg") else (45.0 if avg_h <= 12.5 else 46.5)
        heel_trim = 0.88 if (avg_h > 12.5 or p_mode == "gusts") else 1.0
        span = max(-0.26, min(0.26, (fav_frac - 0.50) * 0.65))
        digits = int("".join(ch for ch in sail if ch.isdigit()) or 105)
        next_frac = max(0.10, min(0.90, round(0.50 + span + (digits - 105.5) * 0.045, 3)))
        dvmg = round(avg_vmg - float(prev.get("last_vmg") or avg_vmg), 2)
        end_lbl = "Старт. буй" if bias_m < 0 else "Судно ГК"
        smart = f"Перекос линии (Bias): {bias_deg}° ({bias_m} м) · Выгоднее: {end_lbl}. План: {p_mode} ({p_file}). Опт. TWA {opt_twa}° · крен {avg_h}° · Уровень {lvl} (XP {xp})."
        verdict = "РОСТ ЭФФЕКТИВНОСТИ" if (dvmg >= 0 and heel_ok) else ("ПРОГРЕСС ПО ПЛАНУ" if gain_xp >= 35 else "НУЖНА КОРРЕКЦИЯ")
        bmap[sail] = {"sail": sail, "athlete": bt.get("helm") or sail, "xp": xp, "level": lvl, "races": int(prev["races"]) + 1, "skill_bonus": bonus, "opt_twa": opt_twa, "heel_trim": heel_trim, "start_frac": next_frac, "last_vmg": avg_vmg, "last_heel": avg_h, "active_plan_mode": p_mode, "active_plan_file": p_file, "smart_interpretation": smart, "verdict": verdict}
        if cid:
            brain[cid] = {"sail": sail, "opt_twa": opt_twa, "heel_trim": heel_trim, "start_frac": next_frac, "bias_deg": bias_deg, "bias_m": bias_m, "avg_heel": avg_h, "level": lvl, "plan_mode": p_mode}
        trends.append({"sail_number": sail, "boat_class": bt.get("boat_class") or "Оптимист", "athlete": bt.get("helm") or sail, "races": bmap[sail]["races"], "vmg_first": prev.get("last_vmg", avg_vmg), "vmg_last": avg_vmg, "delta_vmg": dvmg, "heel_last": avg_h, "level": lvl, "xp": xp, "plan_file": p_file, "verdict": verdict, "smart_interpretation": smart})
    _atomic_json_dump(state_p, state, indent=2)
    _atomic_json_dump(BRAIN_PATH, brain, indent=2)
    hist = json.load(open(jrn_p, encoding="utf-8")) if os.path.exists(jrn_p) else []
    hist.append({"ts": time.strftime("%d.%m.%Y %H:%M"), "note": f"Авто-обучение Гн#{race_num} · план {p_file}", "trends": trends})
    _atomic_json_dump(jrn_p, hist[-120:], indent=2)
    return state
