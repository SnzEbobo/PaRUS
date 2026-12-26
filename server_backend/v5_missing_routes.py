
def _enrich_debrief_rows(rows):
    import json, os
    sim_d = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'SIMULATION')
    brain_p = os.path.join(sim_d, 'fleet_brain.json')
    wind_p = os.path.join(sim_d, 'wind_config.json')
    brain = json.load(open(brain_p, encoding='utf-8')) if os.path.exists(brain_p) else {}
    wind = json.load(open(wind_p, encoding='utf-8')) if os.path.exists(wind_p) else {}
    by_sail = {str(v.get('sail') or '').strip(): v for v in brain.values() if isinstance(v, dict)}
    tws_def = float(wind.get('wind_speed_kts') or 12.0)
    out = []
    for r in (rows or []):
        d = dict(r) if isinstance(r, dict) else {}
        sail = str(d.get('sail_number') or '').strip()
        b = by_sail.get(sail) or {}
        heel = abs(float(d.get('avg_heel') or b.get('avg_heel') or 0.0))
        sog = max(1.2, abs(float(d.get('avg_sog') or 2.0)))
        d.setdefault('tws', round(tws_def, 1))
        d.setdefault('twa', round(float(b.get('opt_twa') or 45.0), 1))
        d.setdefault('bias_deg', round(float(b.get('bias_deg') or 0.0), 1))
        d.setdefault('start_frac', round(float(b.get('start_frac') or 0.5), 3))
        d.setdefault('avg_tack_loss_m', round(float(d.get('avg_tack_loss_m') or 1.6), 2))
        d.setdefault('leeway_deg', round(min(9.5, max(0.8, (9.5 * heel) / max(1.6, sog * sog))), 1))
        out.append(d)
    return out

import asyncio
import json
import os
import re
import subprocess
import sys
from typing import Optional
from fastapi import APIRouter
from database import get_db

router = APIRouter()
sim_proc = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RULES_DIR = os.path.join(BASE_DIR, "rules_base") if os.path.isdir(os.path.join(BASE_DIR, "rules_base")) else os.path.abspath(os.path.join(BASE_DIR, "..", "rules_base"))
TRENER_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "trener_Docs"))
SIM_DIR = os.path.join(BASE_DIR, "SIMULATION")
LOGS_DIR = os.path.join(BASE_DIR, "logs")

def _read_json(path: str, default):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def _write_json(path: str, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def _resolve_rid(conn, rid: int) -> int:
    row = conn.execute("SELECT id FROM regattas WHERE id=?", (rid,)).fetchone()
    if row:
        return int(row[0])
    last = conn.execute("SELECT id FROM regattas ORDER BY id DESC LIMIT 1").fetchone()
    return int(last[0]) if last else rid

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
async def render_form(regatta_id: int, payload: Optional[dict] = None):
    body = payload or {}
    return {"ok": True, "regatta_id": regatta_id, "form": body.get("form_code", "notice"), "html": f"<h3>Бланк регаты #{regatta_id}</h3>"}

@router.get("/api/v5/rules_base/all")
async def rules_base_all():
    items = []
    if os.path.isdir(RULES_DIR):
        for fn in sorted(os.listdir(RULES_DIR)):
            if fn.endswith(".json"):
                items.append({"file": fn, "data": _read_json(os.path.join(RULES_DIR, fn), {})})
    return {"ok": True, "count": len(items), "items": items}

@router.get("/api/v5/coach/group_debrief")
async def coach_group_debrief():
    conn = get_db()
    rows = [dict(x) for x in conn.execute("SELECT * FROM coach_telemetry_logs ORDER BY id DESC LIMIT 60").fetchall()]
    conn.close()
    return {"ok": True, "logs": rows}

@router.get("/api/v5/sim/profiles")
async def sim_profiles():
    cfg_p = os.path.join(SIM_DIR, "active_profile.json")
    cfg = _read_json(cfg_p, {"active": "Simulation_1", "custom_presets": {}})
    files = [f[:-3] for f in sorted(os.listdir(SIM_DIR)) if f.endswith(".py") and f != "fleet_ai.py"] if os.path.isdir(SIM_DIR) else []
    return {"profiles": files, "active": cfg.get("active", "Simulation_1"), "presets": cfg.get("custom_presets", {}), "running": bool(sim_proc and sim_proc.poll() is None)}

@router.post("/api/v5/sim/select_and_run")
async def sim_select_and_run(payload: dict):
    global sim_proc
    cfg_p = os.path.join(SIM_DIR, "active_profile.json")
    cfg = _read_json(cfg_p, {"active": "Simulation_1", "custom_presets": {}})
    prof = payload.get("profile") or cfg.get("active", "Simulation_1")
    cfg["active"] = prof
    _write_json(cfg_p, cfg)
    if sim_proc and sim_proc.poll() is None:
        sim_proc.terminate()
        sim_proc = None
    if payload.get("action", "START") == "START":
        _sp = os.path.join(SIM_DIR, f"{prof}.py")
        sim_proc = subprocess.Popen([sys.executable, _sp if os.path.exists(_sp) else "sim_fleet.py"], cwd=BASE_DIR)
    return {"ok": True, "active": prof, "running": bool(sim_proc and sim_proc.poll() is None)}

@router.get("/api/v5/opti101/log")
async def opti101_log():
    p = os.path.join(LOGS_DIR, "opti_101_h5000.csv")
    bp = os.path.join(SIM_DIR, "fleet_brain.json")
    lines = []
    if os.path.exists(p):
        with open(p, encoding="utf-8", errors="replace") as f:
            lines = f.readlines()[-15:]
    return {"ok": True, "path": p, "lines": lines, "brain": _read_json(bp, {})}

@router.post("/api/v5/entries/{regatta_id}")
async def add_entry_v5(regatta_id: int, payload: dict):
    from database import safe_insert, new_uuid, now_ms
    import v5_compliance as vc
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    cls = conn.execute("SELECT id FROM regatta_classes WHERE regatta_id=? LIMIT 1", (rid,)).fetchone()
    cid = int(cls[0]) if cls else 1
    mchk = vc.check_mandate_fields(payload)
    st_v = "APPROVED" if (mchk["approved_allowed"] and payload.get("status") == "APPROVED") else "PENDING"
    note_v = "; ".join(mchk["missing"] + ((mchk["age_check"]["note"],) if mchk["age_check"]["code"] == "UNDER_12_SELECTION" else ()))
    eid = safe_insert(conn, "entries", {
        "sync_uuid": new_uuid(), "updated_at_ms": now_ms(), "regatta_id": rid, "class_id": cid,
        "sail_number": str(payload.get("sail_number") or "").upper(), "helm_name": payload.get("helm_name") or "",
        "birth_year": str(payload.get("birth_year") or payload.get("birth_date") or ""),
        "rank_title": str(payload.get("rank_title") or ""), "club_name": str(payload.get("club_name") or ""),
        "region_rf": str(payload.get("region_rf") or ""), "insurance_info": str(payload.get("insurance_info") or ""),
        "rusada_ok": str(payload.get("rusada_ok") or ""), "vfps_id": payload.get("vfps_id") or "",
        "mandate_note": note_v, "status": st_v,
    })
    conn.commit()
    conn.close()
    return {"ok": True, "entry_id": eid}

@router.post("/api/v5/pk/arbitration/{regatta_id}/{case_id}")
async def post_arbitration_v5(regatta_id: int, case_id: int, payload: dict):
    conn = get_db()
    sail = str(payload.get("boat_sail") or "").strip().upper()
    dec = f"ARB 30% ({sail})"
    conn.execute("UPDATE protest_forms SET decision=? WHERE id=?", (dec, case_id))
    if sail:
        _rr = conn.execute("SELECT id FROM races WHERE regatta_id=? ORDER BY id DESC LIMIT 1", (regatta_id,)).fetchone()
        if _rr:
            conn.execute("UPDATE race_protocols SET penalty_code='ARB' WHERE race_id=? AND UPPER(sail_number)=? AND protocol_type='FINISH'", (int(_rr[0]), sail))
    conn.commit()
    conn.close()
    return {"ok": True, "decision": dec}

_SIM_CFG_FILE = os.path.join(SIM_DIR, "sim_config.json")
_DEFAULT_SIM_CFG = {"boat_class": "Оптимист", "boats_count": 10, "races_count": 5, "prep_flag": "P", "age_min": 9, "age_max": 14, "coach": "Ebobo"}

def _list_coaches():
    names = [d for d in sorted(os.listdir(TRENER_DIR)) if os.path.isdir(os.path.join(TRENER_DIR, d))] if os.path.isdir(TRENER_DIR) else []
    conn = get_db()
    for r in conn.execute("SELECT full_name FROM access_pins WHERE role='coach'").fetchall():
        if r[0] and r[0] not in names:
            names.append(r[0])
    conn.close()
    return names or ["Ebobo"]

@router.get("/api/v5/sim/config")
async def get_sim_config():
    cfg = dict(_DEFAULT_SIM_CFG)
    cfg.update(_read_json(_SIM_CFG_FILE, {}))
    return {"ok": True, "config": cfg, "coaches": _list_coaches(), "classes": ["Оптимист", "Луч", "Кадет", "420", "ILCA 4", "49er", "Микро"], "flags": ["P", "I", "Z", "U", "BLACK"]}

@router.post("/api/v5/sim/config")
async def save_sim_config(payload: dict):
    cfg = dict(_DEFAULT_SIM_CFG)
    cfg.update(_read_json(_SIM_CFG_FILE, {}))
    for k in _DEFAULT_SIM_CFG:
        if k in payload:
            cfg[k] = int(payload[k]) if k in ("boats_count", "races_count", "age_min", "age_max") else str(payload[k])
    _write_json(_SIM_CFG_FILE, cfg)
    return {"ok": True, "config": cfg}

_TS_IP = "100.77.86.38:8000"
_TS_DNS = "v.tail490fe7.ts.net"

@router.get("/api/v5/tunnel/status")
async def tunnel_status():
    return {"ok": True, "running": True, "mode": "tailscale_infinix", "host": _TS_IP, "dns": _TS_DNS, "url": f"http://{_TS_IP}", "https_url": f"https://{_TS_DNS}"}

@router.post("/api/v5/tunnel/start")
async def tunnel_start():
    return {"ok": True, "running": True, "mode": "tailscale_infinix", "host": _TS_IP, "dns": _TS_DNS, "url": f"http://{_TS_IP}", "https_url": f"https://{_TS_DNS}"}

@router.post("/api/v5/tunnel/stop")
async def tunnel_stop():
    return {"ok": True, "running": False, "mode": "tailscale_infinix", "host": _TS_IP, "dns": _TS_DNS}

@router.get("/api/v5/secretary/races/{regatta_id}")
async def secretary_races_v5(regatta_id: int):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    rows = [dict(x) for x in conn.execute("SELECT * FROM races WHERE regatta_id=? ORDER BY id", (rid,)).fetchall()]
    conn.close()
    return {"ok": True, "regatta_id": rid, "races": rows}

@router.get("/api/v5/secretary/team_standings/{regatta_id}")
async def secretary_team_standings_v5(regatta_id: int):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    rows = [dict(x) for x in conn.execute("SELECT * FROM entries WHERE regatta_id=?", (rid,)).fetchall()]
    conn.close()
    teams = {}
    for r in rows:
        key = (r.get("club_name") or r.get("region_rf") or "Без команды").strip() or "Без команды"
        teams.setdefault(key, []).append(r.get("sail_number") or "")
    standings = [
        {"team": name, "boats_count": len(sails), "sails": sails}
        for name, sails in sorted(teams.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]
    return {"ok": True, "regatta_id": rid, "standings": standings}
@router.get("/api/v5/secretary/team_standings/{regatta_id}/{class_id}")
async def secretary_team_standings_cls_v5(regatta_id: int, class_id: int):
    res = await secretary_team_standings_v5(regatta_id)
    teams = [
        {
            "place": idx + 1,
            "team": item["team"],
            "best_sails": ", ".join(item["sails"][:2]),
            "points": float(idx + 1),
        }
        for idx, item in enumerate(res.get("standings") or [])
    ]
    return {"ok": True, "regatta_id": res["regatta_id"], "class_id": class_id, "teams": teams, "standings": res.get("standings") or []}

def _vault_root() -> str:
    termux_v = '/data/data/com.termux/files/home/parus_docs_vault'
    base = termux_v if os.path.isdir('/data/data/com.termux/files/home') else os.path.abspath(os.path.join(BASE_DIR, '..', 'parus_docs_vault'))
    for sub in ('01_mandate', '02_si_directives', '03_measurement', '04_protocols', '05_protests_r42', '06_telegram_pack'):
        os.makedirs(os.path.join(base, sub), exist_ok=True)
    return base

@router.get('/api/v5/coach/entries/{regatta_id}')
async def coach_filtered_entries_v5(regatta_id: int, coach_id: str = 'ALL'):
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    cols = {r[1] for r in conn.execute('PRAGMA table_info(entries)').fetchall()}
    rows = [dict(x) for x in conn.execute('SELECT * FROM entries WHERE regatta_id=?', (rid,)).fetchall()]
    conn.close()
    cid = (coach_id or 'ALL').strip()
    if cid.upper() != 'ALL':
        low = cid.lower()
        if 'coach_id' in cols:
            rows = [r for r in rows if str(r.get('coach_id') or r.get('club_name') or '').strip().lower() == low or low in str(r.get('mandate_note') or '').lower()]
        else:
            rows = [r for r in rows if low in str(r.get('club_name') or '').lower() or low in str(r.get('mandate_note') or '').lower()]
    return {'ok': True, 'regatta_id': rid, 'coach_id': cid, 'count': len(rows), 'entries': rows}

@router.post('/api/v5/vault/telegram_digest/{regatta_id}')
async def build_telegram_digest_v5(regatta_id: int, payload: Optional[dict] = None):
    body = payload or {}
    coach_filter = str(body.get('coach_id') or 'ALL').strip()
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    entries = [dict(x) for x in conn.execute('SELECT * FROM entries WHERE regatta_id=?', (rid,)).fetchall()]
    dirs = [dict(x) for x in conn.execute('SELECT * FROM regatta_directives WHERE regatta_id=? ORDER BY id DESC LIMIT 10', (rid,)).fetchall()]
    protests = [dict(x) for x in conn.execute('SELECT * FROM protest_forms WHERE regatta_id=? ORDER BY id DESC LIMIT 15', (rid,)).fetchall()]
    last_race = conn.execute('SELECT id FROM races WHERE regatta_id=? ORDER BY id DESC LIMIT 1', (rid,)).fetchone()
    protos = []
    if last_race:
        protos = [dict(x) for x in conn.execute('SELECT * FROM race_protocols WHERE race_id=? ORDER BY id', (int(last_race[0]),)).fetchall()]
    conn.close()
    if coach_filter.upper() != 'ALL':
        low = coach_filter.lower()
        entries = [e for e in entries if low in str(e.get('coach_id') or e.get('club_name') or '').lower()]
    nl = chr(10)
    lines = [
        f'PaRUS | Оперативная сводка дня (Регата #{rid})',
        f'Фильтр тренера: {coach_filter} | Заявок в выборке: {len(entries)}',
        f'Распоряжений ГК: {len(dirs)} | Протестов/ARB: {len(protests)} | Строк протокола: {len(protos)}',
    ]
    if dirs:
        lines.append('Последнее распоряжение ГК: №' + str(dirs[0].get('directive_num') or '') + ' ? ' + str(dirs[0].get('title') or ''))
    for pr in protests[:5]:
        if pr.get('decision'):
            lines.append('Решение ПК #' + str(pr.get('id')) + ': ' + str(pr.get('decision')))
    for pt in protos[:12]:
        lines.append(f"[{pt.get('protocol_type')}] {pt.get('sail_number')} {pt.get('penalty_code') or ''} {pt.get('finish_time') or ''}".strip())
    text = nl.join(lines)
    vdir = os.path.join(_vault_root(), '06_telegram_pack')
    safe_c = re.sub(r'[^a-zA-Z0-9_-]+', '_', coach_filter)
    fpath = os.path.join(vdir, f'regatta_{rid}_{safe_c}_telegram.txt')
    with open(fpath, 'w', encoding='utf-8') as vf:
        vf.write(text + nl)
    return {'ok': True, 'regatta_id': rid, 'coach_id': coach_filter, 'vault_path': fpath, 'text': text}

@router.post('/api/v5/offline/sync_queue/{regatta_id}')
async def sync_offline_water_queue_v5(regatta_id: int, payload: dict):
    events = payload.get('events') or []
    conn = get_db()
    rid = _resolve_rid(conn, regatta_id)
    applied = 0
    nl = chr(10)
    log_path = os.path.join(_vault_root(), '04_protocols', f'offline_batch_regatta_{rid}.jsonl')
    with open(log_path, 'a', encoding='utf-8') as lf:
        for ev in events:
            if isinstance(ev, dict):
                lf.write(json.dumps(ev, ensure_ascii=False) + nl)
                applied += 1
    conn.close()
    return {'ok': True, 'regatta_id': rid, 'applied': applied, 'vault_log': log_path}
def _init_slesarka_ops_tables() -> None:
    conn = get_db()
    conn.execute('CREATE TABLE IF NOT EXISTS slesarka_kv (k TEXT PRIMARY KEY, v TEXT DEFAULT "", updated_at REAL DEFAULT 0)')
    conn.execute('CREATE TABLE IF NOT EXISTS slesarka_audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT DEFAULT "slesarka", action TEXT NOT NULL, detail TEXT DEFAULT "", ts_epoch REAL DEFAULT 0)')
    conn.commit()
    conn.close()


@router.get('/api/v5/slesarka/health')
async def slesarka_health_v5():
    import shutil, time
    _init_slesarka_ops_tables()
    root = '/data/data/com.termux/files/home' if os.path.isdir('/data/data/com.termux/files/home') else BASE_DIR
    du = shutil.disk_usage(root)
    db_p = os.path.join(BASE_DIR, 'parus.db')
    wal_p = db_p + '-wal'
    vault_p = _vault_root()
    vault_bytes = 0
    for dp, _, fns in os.walk(vault_p):
        for fn in fns:
            try:
                vault_bytes += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    pids = {}
    for name, fn in (('server_loop', 'loop.pid'), ('sim_loop', 'sim_loop.pid'), ('server', 'srv.pid'), ('sim', 'sim.pid')):
        fp = os.path.join(BASE_DIR, 'logs', fn)
        if os.path.exists(fp):
            with open(fp, encoding='utf-8', errors='replace') as f:
                pids[name] = f.read().strip()
    return {
        'ok': True,
        'ts': time.time(),
        'disk_free_gb': round(du.free / (1024 ** 3), 2),
        'disk_total_gb': round(du.total / (1024 ** 3), 2),
        'db_mb': round(os.path.getsize(db_p) / (1024 ** 2), 2) if os.path.exists(db_p) else 0.0,
        'wal_mb': round(os.path.getsize(wal_p) / (1024 ** 2), 2) if os.path.exists(wal_p) else 0.0,
        'vault_mb': round(vault_bytes / (1024 ** 2), 2),
        'pids': pids,
        'nodes': [
            {'name': 'Infinix (сервер)', 'ip': '100.77.86.' + '38:8000'},
            {'name': 'Meizu Note 21', 'ip': '100.126.31.' + '46'},
            {'name': 'ПК диспетчера', 'ip': '100.101.231.' + '50'},
        ],
    }


@router.get('/api/v5/slesarka/ui_theme')
async def slesarka_get_ui_theme():
    _init_slesarka_ops_tables()
    conn = get_db()
    row = conn.execute('SELECT v FROM slesarka_kv WHERE k="ui_theme"').fetchone()
    conn.close()
    theme = json.loads(row[0]) if (row and row[0]) else {'preset': 'sharp', 'btnSize': 12, 'btnWeight': 600, 'radius': 3, 'padY': 4, 'padX': 9, 'shadow': False}
    return {'ok': True, 'theme': theme}


@router.post('/api/v5/slesarka/ui_theme')
async def slesarka_save_ui_theme(payload: dict):
    import time
    _init_slesarka_ops_tables()
    conn = get_db()
    conn.execute('INSERT OR REPLACE INTO slesarka_kv (k, v, updated_at) VALUES ("ui_theme", ?, ?)', (json.dumps(payload, ensure_ascii=False), time.time()))
    conn.execute('INSERT INTO slesarka_audit_log (actor, action, detail, ts_epoch) VALUES (?, ?, ?, ?)', (str(payload.get('actor') or 'slesarka'), 'UI_THEME_SAVE', json.dumps(payload, ensure_ascii=False)[:180], time.time()))
    conn.commit()
    conn.close()
    return {'ok': True, 'theme': payload}


@router.get('/api/v5/slesarka/logs_tail')
async def slesarka_logs_tail(target: str = 'server', lines: int = 40):
    fn = 'infinix_sim.log' if target == 'sim' else 'infinix_server.log'
    fp = os.path.join(BASE_DIR, 'logs', fn)
    if not os.path.exists(fp):
        return {'ok': True, 'file': fn, 'lines': []}
    with open(fp, encoding='utf-8', errors='replace') as f:
        tail = [x.rstrip() for x in f.readlines()[-max(5, min(120, lines)):]]
    return {'ok': True, 'file': fn, 'lines': tail}


@router.post('/api/v5/slesarka/clean_logs')
async def slesarka_clean_logs():
    import time
    _init_slesarka_ops_tables()
    removed = 0
    ldir = os.path.join(BASE_DIR, 'logs')
    if os.path.isdir(ldir):
        for fn in os.listdir(ldir):
            if fn.endswith('.bak') or fn.endswith('.tmp'):
                try:
                    os.remove(os.path.join(ldir, fn))
                    removed += 1
                except OSError:
                    pass
    conn = get_db()
    conn.execute('INSERT INTO slesarka_audit_log (actor, action, detail, ts_epoch) VALUES (?, ?, ?, ?)', ('slesarka', 'CLEAN_LOGS', f'removed={removed}', time.time()))
    conn.commit()
    conn.close()
    return {'ok': True, 'removed': removed}


@router.get('/api/v5/slesarka/audit_log')
async def slesarka_audit_log_list():
    _init_slesarka_ops_tables()
    conn = get_db()
    rows = [dict(r) for r in conn.execute('SELECT * FROM slesarka_audit_log ORDER BY id DESC LIMIT 40').fetchall()]
    conn.close()
    return {'ok': True, 'items': rows}
@router.get('/api/v5/slesarka/rescue_check')
async def slesarka_rescue_check():
    import shutil, time
    _init_slesarka_ops_tables()
    conn = get_db()
    integ = conn.execute('PRAGMA integrity_check').fetchone()[0]
    conn.close()
    root = '/data/data/com.termux/files/home' if os.path.isdir('/data/data/com.termux/files/home') else BASE_DIR
    free_gb = round(shutil.disk_usage(root).free / (1024 ** 3), 2)
    log_sizes = {}
    ldir = os.path.join(BASE_DIR, 'logs')
    if os.path.isdir(ldir):
        for fn in ('infinix_server.log', 'infinix_sim.log'):
            fp = os.path.join(ldir, fn)
            if os.path.exists(fp):
                sz_mb = round(os.path.getsize(fp) / (1024 ** 2), 2)
                if sz_mb > 5.0:
                    with open(fp, 'rb') as rf:
                        rf.seek(-262144, os.SEEK_END)
                        tail = rf.read()
                    with open(fp, 'wb') as wf:
                        wf.write(tail)
                    sz_mb = round(len(tail) / (1024 ** 2), 2)
                log_sizes[fn] = sz_mb
    return {'ok': True, 'ts': time.time(), 'db_integrity': integ, 'disk_free_gb': free_gb, 'disk_warn': free_gb < 1.5, 'logs_mb': log_sizes}


@router.post('/api/v5/slesarka/reset_theme')
async def slesarka_reset_theme():
    import time
    _init_slesarka_ops_tables()
    safe_theme = {'preset': 'sharp', 'btnSize': 12, 'btnWeight': 600, 'radius': 3, 'padY': 4, 'padX': 9, 'shadow': False}
    conn = get_db()
    conn.execute('INSERT OR REPLACE INTO slesarka_kv (k, v, updated_at) VALUES ("ui_theme", ?, ?)', (json.dumps(safe_theme), time.time()))
    conn.execute('INSERT INTO slesarka_audit_log (actor, action, detail, ts_epoch) VALUES (?, ?, ?, ?)', ('slesarka', 'RESET_THEME_SAFE', 'sharp 12/600/3', time.time()))
    conn.commit()
    conn.close()
    return {'ok': True, 'theme': safe_theme}


def get_infinix_health_snapshot():
    import os, shutil, subprocess, time
    from pathlib import Path
    home = Path.home()
    du = shutil.disk_usage(str(home))
    free_gb = round(du.free / (1024 ** 3), 2)
    total_gb = round(du.total / (1024 ** 3), 2)
    used_pct = round((du.used / max(1, du.total)) * 100.0, 1)
    try:
        load1, load5, load15 = os.getloadavg()
    except Exception:
        load1, load5, load15 = 0.0, 0.0, 0.0
    mem_avail_mb, mem_total_mb = 0, 0
    mi = Path('/proc/meminfo')
    if mi.exists():
        for ln in mi.read_text(encoding='utf-8', errors='replace').splitlines():
            if ln.startswith('MemTotal:'):
                mem_total_mb = int(ln.split()[1]) // 1024
            elif ln.startswith('MemAvailable:'):
                mem_avail_mb = int(ln.split()[1]) // 1024
    procs = []
    try:
        out = subprocess.check_output(['ps', '-ef'], text=True, stderr=subprocess.DEVNULL)
        for ln in out.splitlines():
            if ('server.py' in ln or 'sim_fleet.py' in ln) and 'grep' not in ln:
                procs.append(ln.strip()[:140])
    except Exception:
        pass
    db_mb = round(sum(p.stat().st_size for p in Path('.').glob('*.db')) / (1024 ** 2), 2)
    return {
        'ok': True,
        'ts': time.strftime('%H:%M:%S'),
        'disk_free_gb': free_gb,
        'disk_total_gb': total_gb,
        'disk_used_pct': used_pct,
        'load_1_5_15': [round(load1, 2), round(load5, 2), round(load15, 2)],
        'ram_avail_mb': mem_avail_mb,
        'ram_total_mb': mem_total_mb,
        'db_size_mb': db_mb,
        'python_procs_count': len(procs),
        'python_procs': procs,
    }
