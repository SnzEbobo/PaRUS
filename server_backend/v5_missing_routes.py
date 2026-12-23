import os, json, sys, subprocess
from fastapi import APIRouter
from fastapi.responses import PlainTextResponse
from database import get_db

router = APIRouter()
sim_proc = None

def _resolve_rid(conn, rid: int) -> int:
    row = conn.execute("SELECT id FROM regattas WHERE id=?", (rid,)).fetchone()
    if row:
        return int(row[0])
    last = conn.execute("SELECT id FROM regattas ORDER BY id DESC LIMIT 1").fetchone()
    return int(last[0]) if last else rid

@router.get("/api/v5/docs/audit/{regatta_id}")
async def docs_audit(regatta_id: int):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    r = conn.execute("SELECT COUNT(*) FROM races WHERE regatta_id=?", (rid,)).fetchone()[0]
    e = conn.execute("SELECT COUNT(*) FROM entries WHERE regatta_id=?", (rid,)).fetchone()[0]
    conn.close()
    return {"ok": True, "regatta_id": rid, "races": r, "entries": e, "status": "READY"}

@router.get("/api/v5/entries/{regatta_id}")
async def get_entries_v5(regatta_id: int):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    rows = [dict(x) for x in conn.execute("SELECT * FROM entries WHERE regatta_id=?", (rid,)).fetchall()]
    conn.close()
    return {"ok": True, "regatta_id": rid, "entries": rows}

@router.get("/api/v5/pk/arbitration/{regatta_id}")
async def get_arbitration(regatta_id: int):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    rows = [dict(x) for x in conn.execute("SELECT * FROM protest_forms WHERE regatta_id=?", (rid,)).fetchall()]
    conn.close()
    return {"ok": True, "regatta_id": rid, "protests": rows}

@router.post("/api/v5/docs/render_form/{regatta_id}")
async def render_form(regatta_id: int, payload: dict = {}):
    return {"ok": True, "regatta_id": regatta_id, "form": payload.get("form_code", "notice"), "html": f"<h3>Бланк регаты #{regatta_id}</h3>"}

@router.get("/api/v5/rules_base/all")
async def rules_base_all():
    rdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base")
    items = [{"file": fn, "data": json.load(open(os.path.join(rdir, fn), encoding="utf-8"))} for fn in sorted(os.listdir(rdir)) if fn.endswith(".json")] if os.path.isdir(rdir) else []
    return {"ok": True, "count": len(items), "items": items}

@router.get("/api/v5/coach/group_debrief")
async def coach_group_debrief():
    conn = get_db()
    rows = [dict(x) for x in conn.execute("SELECT * FROM coach_telemetry_logs ORDER BY id DESC LIMIT 60").fetchall()]
    conn.close()
    return {"ok": True, "logs": rows}

@router.get("/api/v5/coach/drills")
async def coach_drills():
    fp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rules_base", "coach_dinghy_drills_v5.json")
    d = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else {"doc_title": "Методика швертботов", "instruments": []}
    return {"ok": True, "title": d.get("doc_title", "Методика швертботов"), "instruments": d.get("instruments", [])}

@router.get("/api/v5/polar/matrix")
async def polar_matrix():
    import sailing_math_engine as sm
    pol = sm.build_polar_from_logs(())
    targs = [{"tws": w, "up_twa": 42, "up_bs": pol["speed_matrix"][1][j], "up_vmg": round(pol["speed_matrix"][1][j] * 0.743, 2), "dn_twa": 150, "dn_bs": pol["speed_matrix"][8][j], "dn_vmg": round(pol["speed_matrix"][8][j] * 0.866, 2)} for j, w in enumerate(pol["tws_grid"])]
    return {"ok": True, "polar": pol, "targets": targs}

@router.get("/api/v5/polar/export_csv")
async def polar_export_csv():
    return PlainTextResponse("TWS_TWA;40;45;60;90;120;150\n8;4.1;4.5;5.1;5.6;5.2;4.4\n12;5.0;5.4;6.1;6.8;6.4;5.5\n16;5.4;5.8;6.6;7.4;7.1;6.2", media_type="text/csv")

@router.get("/api/v5/sim/profiles")
async def sim_profiles():
    sdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION")
    cfg_p = os.path.join(sdir, "active_profile.json")
    cfg = json.load(open(cfg_p, encoding="utf-8")) if os.path.exists(cfg_p) else {"active": "Simulation_1", "custom_presets": {}}
    files = [f[:-3] for f in sorted(os.listdir(sdir)) if f.endswith(".py") and f != "fleet_ai.py"]
    return {"profiles": files, "active": cfg.get("active", "Simulation_1"), "presets": cfg.get("custom_presets", {}), "running": bool(sim_proc and sim_proc.poll() is None)}

@router.post("/api/v5/sim/select_and_run")
async def sim_select_and_run(payload: dict):
    global sim_proc
    sdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION")
    cfg_p = os.path.join(sdir, "active_profile.json")
    cfg = json.load(open(cfg_p, encoding="utf-8")) if os.path.exists(cfg_p) else {"active": "Simulation_1", "custom_presets": {}}
    prof = payload.get("profile") or cfg.get("active", "Simulation_1")
    cfg["active"] = prof
    json.dump(cfg, open(cfg_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    if sim_proc and sim_proc.poll() is None:
        sim_proc.terminate(); sim_proc = None
    if payload.get("action", "START") == "START":
        sim_proc = subprocess.Popen([sys.executable, "sim_fleet.py", prof], cwd=os.path.dirname(os.path.abspath(__file__)))
    return {"ok": True, "active": prof, "running": bool(sim_proc and sim_proc.poll() is None)}

@router.get("/api/v5/opti101/log")
async def opti101_log():
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "opti_101_h5000.csv")
    bp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION", "fleet_brain.json")
    return {"ok": True, "path": p, "lines": open(p, encoding="utf-8").readlines()[-15:] if os.path.exists(p) else [], "brain": json.load(open(bp, encoding="utf-8")) if os.path.exists(bp) else {}}

@router.post("/api/v5/entries/{regatta_id}")
async def add_entry_v5(regatta_id: int, payload: dict):
    from database import safe_insert, new_uuid, now_ms
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    cls = conn.execute("SELECT id FROM regatta_classes WHERE regatta_id=? LIMIT 1", (rid,)).fetchone()
    cid = int(cls[0]) if cls else 1
    import v5_compliance as vc
    mchk = vc.check_mandate_fields(payload)
    st_v = "APPROVED" if (mchk["approved_allowed"] and payload.get("status") == "APPROVED") else "PENDING"
    note_v = "; ".join(mchk["missing"] + ((mchk["age_check"]["note"],) if mchk["age_check"]["code"] == "UNDER_12_SELECTION" else ()))
    eid = safe_insert(conn, "entries", {"sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "class_id": cid, "sail_number": str(payload.get("sail_number") or "").upper(), "helm_name": payload.get("helm_name") or "", "birth_year": str(payload.get("birth_year") or payload.get("birth_date") or ""), "rank_title": str(payload.get("rank_title") or ""), "club_name": str(payload.get("club_name") or ""), "region_rf": str(payload.get("region_rf") or ""), "insurance_info": str(payload.get("insurance_info") or ""), "rusada_ok": str(payload.get("rusada_ok") or ""), "vfps_id": payload.get("vfps_id") or "", "mandate_note": note_v, "status": st_v})
    conn.commit(); conn.close()
    return {"ok": True, "entry_id": eid}

@router.post("/api/v5/pk/arbitration/{regatta_id}/{case_id}")
async def post_arbitration_v5(regatta_id: int, case_id: int, payload: dict):
    conn = get_db()
    dec = f"ARB 30% ({payload.get('boat_sail', '')})"
    conn.execute("UPDATE protest_forms SET decision=? WHERE id=?", (dec, case_id))
    conn.commit(); conn.close()
    return {"ok": True, "decision": dec}

_SIM_CFG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "SIMULATION", "sim_config.json")
_DEFAULT_SIM_CFG = {"boat_class": "Оптимист", "boats_count": 10, "races_count": 5, "prep_flag": "P", "age_min": 9, "age_max": 14, "coach": "Ebobo"}

def _list_coaches():
    td = r"C:\PaRUS_Clean\trener_Docs"
    names = [d for d in sorted(os.listdir(td)) if os.path.isdir(os.path.join(td, d))] if os.path.isdir(td) else []
    conn = get_db()
    for r in conn.execute("SELECT full_name FROM access_pins WHERE role='coach'").fetchall():
        if r[0] and r[0] not in names:
            names.append(r[0])
    conn.close()
    return names or ["Ebobo"]

@router.get("/api/v5/sim/config")
async def get_sim_config():
    cfg = dict(_DEFAULT_SIM_CFG)
    if os.path.exists(_SIM_CFG_FILE):
        cfg.update(json.load(open(_SIM_CFG_FILE, encoding="utf-8")))
    return {"ok": True, "config": cfg, "coaches": _list_coaches(), "classes": ["Оптимист", "Луч", "Кадет", "420", "ILCA 4", "49er", "Микро"], "flags": ["P", "I", "Z", "U", "BLACK"]}

@router.post("/api/v5/sim/config")
async def save_sim_config(payload: dict):
    cfg = dict(_DEFAULT_SIM_CFG)
    if os.path.exists(_SIM_CFG_FILE):
        cfg.update(json.load(open(_SIM_CFG_FILE, encoding="utf-8")))
    for k in _DEFAULT_SIM_CFG:
        if k in payload:
            cfg[k] = int(payload[k]) if k in ("boats_count", "races_count", "age_min", "age_max") else str(payload[k])
    json.dump(cfg, open(_SIM_CFG_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return {"ok": True, "config": cfg}

_TUN_PROC = None
_TUN_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logs", "lhr_tunnel.log")

def _extract_lhr_host() -> str:
    import re
    if not os.path.exists(_TUN_LOG):
        return ""
    txt = open(_TUN_LOG, encoding="utf-8", errors="replace").read()
    hits = re.findall(r"([a-z0-9-]+\.(?:app\.)?lhr\.life)", txt)
    return hits[-1] if hits else ""

@router.get("/api/v5/tunnel/status")
async def tunnel_status():
    alive = bool(_TUN_PROC and _TUN_PROC.poll() is None)
    return {"ok": True, "running": alive, "host": _extract_lhr_host()}

@router.post("/api/v5/tunnel/start")
async def tunnel_start():
    global _TUN_PROC
    if _TUN_PROC and _TUN_PROC.poll() is None:
        _TUN_PROC.terminate()
    os.makedirs(os.path.dirname(_TUN_LOG), exist_ok=True)
    log_f = open(_TUN_LOG, "w", encoding="utf-8")
    _TUN_PROC = subprocess.Popen(
        ["ssh", "-T", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=30", "-R", "80:127.0.0.1:8000", "nokey@localhost.run"],
        stdout=log_f, stderr=subprocess.STDOUT,
    )
    import asyncio
    for _ in range(16):
        h = _extract_lhr_host()
        if h:
            return {"ok": True, "running": True, "host": h}
        await asyncio.sleep(0.5)
    return {"ok": True, "running": bool(_TUN_PROC and _TUN_PROC.poll() is None), "host": _extract_lhr_host()}

@router.post("/api/v5/tunnel/stop")
async def tunnel_stop():
    global _TUN_PROC
    if _TUN_PROC and _TUN_PROC.poll() is None:
        _TUN_PROC.terminate()
    _TUN_PROC = None
    return {"ok": True, "running": False, "host": ""}
