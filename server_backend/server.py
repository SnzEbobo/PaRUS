import os, json, gzip, time, sqlite3, csv, io
from datetime import datetime
from typing import Dict, Optional
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'parus.db')
TRACKS_DIR = os.path.join(BASE_DIR, 'saved_tracks')
os.makedirs(TRACKS_DIR, exist_ok=True)

app = FastAPI(title='PaRUS')
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

def get_db():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('CREATE TABLE IF NOT EXISTS race_state (id INTEGER PRIMARY KEY CHECK (id = 1), race_status TEXT DEFAULT "PREPARATION", start_timestamp REAL DEFAULT 0, wind_dir_deg REAL DEFAULT 0, wind_speed_kts REAL DEFAULT 8.0, wind_mode TEXT DEFAULT "AUTO", marks_json TEXT)')
    c.execute('CREATE TABLE IF NOT EXISTS boats (boat_id TEXT PRIMARY KEY, sail_number TEXT, helm_name TEXT DEFAULT "Racer", vfps_id TEXT DEFAULT "", penalty_code TEXT DEFAULT "OK", ocs_time TEXT DEFAULT "", finish_order INTEGER DEFAULT 0, track_uploaded INTEGER DEFAULT 0, last_seen REAL DEFAULT 0, battery INTEGER DEFAULT 100, last_telemetry_json TEXT)')
    dm = json.dumps({'rc_boat':{'lat':56.0885,'lon':60.7320,'name':'RC Boat'},'start_pin':{'lat':56.0885,'lon':60.7285,'name':'Start Pin'},'mark_1':{'lat':56.0955,'lon':60.7302,'name':'Mark 1'},'mark_2':{'lat':56.0875,'lon':60.7302,'name':'Mark 2'}})
    c.execute('INSERT OR IGNORE INTO race_state (id, marks_json) VALUES (1, ?)', (dm,))
    conn.commit()
    conn.close()

init_db()

class ConnectionManager:
    def __init__(self):
        self.active_connections = {'racer': {}, 'coach': {}, 'judge': {}}
    async def connect(self, ws: WebSocket, role: str, cid: str):
        await ws.accept()
        self.active_connections.setdefault(role, {})[cid] = ws
    def disconnect(self, role: str, cid: str):
        self.active_connections.get(role, {}).pop(cid, None)
    async def send_to_role(self, role: str, msg: dict):
        dead = []
        for cid, ws in self.active_connections.get(role, {}).items():
            try:
                await ws.send_json(msg)
            except Exception:
                dead.append(cid)
        for cid in dead:
            self.disconnect(role, cid)
    async def send_to_client(self, role: str, cid: str, msg: dict):
        ws = self.active_connections.get(role, {}).get(cid)
        if ws:
            try:
                await ws.send_json(msg)
            except Exception:
                self.disconnect(role, cid)
    async def broadcast_all(self, msg: dict):
        for r in list(self.active_connections.keys()):
            await self.send_to_role(r, msg)

manager = ConnectionManager()

def build_full_state():
    conn = get_db()
    race = conn.execute('SELECT * FROM race_state WHERE id = 1').fetchone()
    rows = conn.execute('SELECT * FROM boats ORDER BY sail_number ASC').fetchall()
    conn.close()
    now = time.time()
    boats = {}
    for r in rows:
        t = json.loads(r['last_telemetry_json']) if r['last_telemetry_json'] else {}
        age = now - (r['last_seen'] or 0)
        st = 'ONLINE' if age < 10 else ('WEAK' if age < 45 else 'OFFLINE')
        boats[r['boat_id']] = {'boat_id': r['boat_id'], 'sail_number': r['sail_number'] or r['boat_id'], 'helm_name': r['helm_name'], 'vfps_id': r['vfps_id'], 'penalty_code': r['penalty_code'], 'ocs_time': r['ocs_time'], 'finish_order': r['finish_order'], 'track_uploaded': bool(r['track_uploaded']), 'battery': r['battery'], 'connection_status': st, 'telemetry': t}
    return {'type': 'STATE_UPDATE', 'server_time': now, 'race': {'status': race['race_status'], 'start_timestamp': race['start_timestamp'], 'wind_dir_deg': race['wind_dir_deg'], 'wind_speed_kts': race['wind_speed_kts'], 'wind_mode': race['wind_mode'], 'marks': json.loads(race['marks_json'])}, 'boats': boats}

class BoatMetaUpdate(BaseModel):
    sail_number: Optional[str] = None
    helm_name: Optional[str] = None
    vfps_id: Optional[str] = None
    penalty_code: Optional[str] = None
    ocs_time: Optional[str] = None
    finish_order: Optional[int] = None

class RaceCommand(BaseModel):
    action: str
    value: Optional[dict] = None

@app.get('/')
async def get_index(): return FileResponse(os.path.join(BASE_DIR, 'index.html'))
@app.get('/favicon.ico')
async def get_fav(): return Response(status_code=204)
@app.get('/style.css')
async def get_css(): return FileResponse(os.path.join(BASE_DIR, 'style.css'))
@app.get('/app.js')
async def get_js(): return FileResponse(os.path.join(BASE_DIR, 'app.js'))
@app.get('/leaflet.css')
async def get_lcss(): return FileResponse(os.path.join(BASE_DIR, 'leaflet.css'))
@app.get('/leaflet.js')
async def get_ljs(): return FileResponse(os.path.join(BASE_DIR, 'leaflet.js'))
@app.get('/api/state')
async def api_state(): return build_full_state()

@app.post('/api/boat/{boat_id}')
async def upd_boat(boat_id: str, data: BoatMetaUpdate):
    conn = get_db()
    conn.execute('INSERT OR IGNORE INTO boats (boat_id, sail_number) VALUES (?, ?)', (boat_id, boat_id))
    d = data.dict(exclude_unset=True)
    if d:
        cols = ', '.join([k + ' = ?' for k in d.keys()])
        conn.execute('UPDATE boats SET ' + cols + ' WHERE boat_id = ?', tuple(list(d.values()) + [boat_id]))
    conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {'status': 'ok'}

@app.post('/api/race/command')
async def race_cmd(cmd: RaceCommand):
    conn = get_db()
    race = conn.execute('SELECT * FROM race_state WHERE id = 1').fetchone()
    marks = json.loads(race['marks_json'])
    now = time.time()
    if cmd.action == 'UPDATE_MARK' and cmd.value:
        k = cmd.value.get('key')
        if k in marks:
            marks[k]['lat'] = float(cmd.value['lat']); marks[k]['lon'] = float(cmd.value['lon'])
            conn.execute('UPDATE race_state SET marks_json = ? WHERE id = 1', (json.dumps(marks),))
    elif cmd.action == 'SET_WIND' and cmd.value:
        conn.execute('UPDATE race_state SET wind_mode = ?, wind_dir_deg = ?, wind_speed_kts = ? WHERE id = 1', (cmd.value.get('mode', race['wind_mode']), float(cmd.value.get('dir', 0)), float(cmd.value.get('speed', 8))))
    elif cmd.action == 'START_TIMER':
        sec = int((cmd.value or {}).get('seconds', 300))
        conn.execute('UPDATE race_state SET race_status = "STARTING", start_timestamp = ? WHERE id = 1', (now + sec,))
    elif cmd.action == 'SYNC_TIMER':
        rem = race['start_timestamp'] - now
        if rem > 0: conn.execute('UPDATE race_state SET start_timestamp = ? WHERE id = 1', (now + round(rem / 60.0) * 60.0,))
    elif cmd.action == 'RESET_RACE':
        conn.execute('UPDATE race_state SET race_status = "PREPARATION", start_timestamp = 0 WHERE id = 1')
        conn.execute('UPDATE boats SET penalty_code = "OK", ocs_time = "", finish_order = 0, track_uploaded = 0')
    elif cmd.action == 'REQUEST_ALL_TRACKS':
        await manager.send_to_role('racer', {'type': 'CMD', 'command': 'UPLOAD_AND_STOP'})
    elif cmd.action == 'REQUEST_BOAT_TRACK' and cmd.value:
        await manager.send_to_client('racer', cmd.value.get('boat_id', ''), {'type': 'CMD', 'command': 'UPLOAD_AND_STOP'})
    elif cmd.action == 'WAKE_ALL_BOATS':
        await manager.send_to_role('racer', {'type': 'CMD', 'command': 'WAKE_UP'})
    conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {'status': 'ok'}

@app.post('/upload_track/{boat_id}')
async def up_track(boat_id: str, file: UploadFile = File(...)):
    raw = await file.read()
    if file.filename and file.filename.endswith('.gz'): raw = gzip.decompress(raw)
    txt = raw.decode('utf-8', errors='ignore')
    out = os.path.join(TRACKS_DIR, boat_id + '_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.json')
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    pts = [json.loads(l) for l in lines if l.startswith('{')] if len(lines) > 1 else []
    with open(out, 'w', encoding='utf-8') as f:
        if pts: json.dump({'boat_id': boat_id, 'points': pts}, f)
        else: f.write(txt)
    conn = get_db(); conn.execute('UPDATE boats SET track_uploaded = 1 WHERE boat_id = ?', (boat_id,)); conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {'status': 'saved'}

@app.get('/api/tracks')
async def list_tr(): return {'tracks': sorted([f for f in os.listdir(TRACKS_DIR) if f.endswith('.json')], reverse=True)}

@app.get('/api/tracks/{fn}')
async def get_tr(fn: str): return FileResponse(os.path.join(TRACKS_DIR, os.path.basename(fn)))

@app.get('/api/export_vfps')
async def exp_vfps():
    conn = get_db(); rows = conn.execute('SELECT * FROM boats ORDER BY finish_order ASC, sail_number ASC').fetchall(); conn.close()
    out = io.StringIO(); w = csv.writer(out, delimiter=';')
    w.writerow(['Place', 'Sail', 'Name', 'VFPS_ID', 'Code', 'Points'])
    for i, r in enumerate(rows, 1):
        c = (r['penalty_code'] or "OK").upper()
        pl = (r['finish_order'] or i) if c == "OK" else c
        pts = pl if c == "OK" else len(rows) + 1
        w.writerow([pl, r['sail_number'], r['helm_name'], r['vfps_id'], c, pts])
    return Response(content=out.getvalue().encode('utf-8-sig'), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename=Protocol_VFPS.csv'})

@app.websocket('/ws/{role}/{cid}')
async def ws_ep(ws: WebSocket, role: str, cid: str):
    await manager.connect(ws, role, cid); await ws.send_json(build_full_state())
    try:
        while True:
            d = await ws.receive_json()
            if role == 'racer' and d.get('type') == 'TELEMETRY':
                conn = get_db()
                conn.execute('INSERT OR IGNORE INTO boats (boat_id, sail_number) VALUES (?, ?)', (cid, d.get('sail_number') or cid))
                conn.execute('UPDATE boats SET last_seen = ?, battery = ?, last_telemetry_json = ? WHERE boat_id = ?', (time.time(), int(d.get('battery', 100)), json.dumps(d), cid))
                conn.commit(); conn.close(); st = build_full_state()
                await manager.send_to_role('coach', st); await manager.send_to_role('judge', st)
            elif role in ('coach', 'judge') and d.get('type') == 'PING_MARK':
                conn = get_db(); race = conn.execute('SELECT marks_json FROM race_state WHERE id = 1').fetchone(); marks = json.loads(race['marks_json'])
                k = d.get('key')
                if k in marks:
                    marks[k]['lat'] = float(d['lat']); marks[k]['lon'] = float(d['lon'])
                    conn.execute('UPDATE race_state SET marks_json = ? WHERE id = 1', (json.dumps(marks),)); conn.commit()
                conn.close(); await manager.broadcast_all(build_full_state())
    except Exception: manager.disconnect(role, cid)

@app.post('/api/course/config')
async def cfg_course(cfg: dict):
    conn = get_db()
    race = conn.execute('SELECT marks_json FROM race_state WHERE id = 1').fetchone()
    marks = json.loads(race['marks_json'])
    if 'add_mark' in cfg:
        n = len([k for k in marks if k.startswith('mark_')]) + 1
        marks[f'mark_{n}'] = {'lat': 56.0915 + n*0.001, 'lon': 60.7302, 'name': f'Mark {n}'}
    if 'del_mark' in cfg and cfg['del_mark'] in marks:
        del marks[cfg['del_mark']]
    if 'split_rc' in cfg:
        if cfg['split_rc'] and 'finish_rc' not in marks:
            marks['finish_rc'] = {'lat': 56.0885, 'lon': 60.7330, 'name': 'Finish RC'}
        elif not cfg['split_rc'] and 'finish_rc' in marks:
            del marks['finish_rc']
    if 'finish_pin' not in marks:
        marks['finish_pin'] = {'lat': 56.0885, 'lon': 60.7275, 'name': 'Finish Pin'}
    conn.execute('UPDATE race_state SET marks_json = ? WHERE id = 1', (json.dumps(marks),))
    conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {'status': 'ok'}

if __name__ == '__main__':
    import uvicorn; uvicorn.run(app, host='0.0.0.0', port=8000)


BOAT_CLASSES = {
    "Optimist Carter": {"loa": 2.31, "beam": 1.13, "sail": 3.3, "optimal_twa": 45, "target_kmh": 7.4},
    "Cadet": {"loa": 3.22, "beam": 1.27, "sail": 5.2, "optimal_twa": 43, "target_kmh": 8.9},
    "Luch": {"loa": 4.00, "beam": 1.37, "sail": 7.06, "optimal_twa": 42, "target_kmh": 10.2},
    "420": {"loa": 4.20, "beam": 1.64, "sail": 10.2, "optimal_twa": 41, "target_kmh": 11.1},
    "ILCA 7": {"loa": 4.23, "beam": 1.39, "sail": 7.06, "optimal_twa": 42, "target_kmh": 10.6},
    "29er": {"loa": 4.40, "beam": 1.70, "sail": 12.5, "optimal_twa": 40, "target_kmh": 13.0},
    "Finn": {"loa": 4.50, "beam": 1.49, "sail": 10.6, "optimal_twa": 42, "target_kmh": 11.0},
    "470": {"loa": 4.70, "beam": 1.72, "sail": 12.7, "optimal_twa": 40, "target_kmh": 11.8},
    "Micro": {"loa": 5.50, "beam": 2.45, "sail": 18.5, "optimal_twa": 41, "target_kmh": 11.5},
    "SB20": {"loa": 6.15, "beam": 2.15, "sail": 27.0, "optimal_twa": 38, "target_kmh": 13.5},
    "MX700": {"loa": 6.93, "beam": 2.28, "sail": 21.0, "optimal_twa": 38, "target_kmh": 14.2},
    "Open 800": {"loa": 8.00, "beam": 2.50, "sail": 37.0, "optimal_twa": 39, "target_kmh": 15.0}
}
@app.get("/api/classes")
async def get_classes(): return BOAT_CLASSES
@app.post("/api/import_polar")
async def import_polar(p: dict):
    BOAT_CLASSES[p.get("name", "Custom")] = {"loa": float(p.get("loa", 2.31)), "beam": float(p.get("beam", 1.13)), "sail": float(p.get("sail", 3.3)), "optimal_twa": float(p.get("optimal_twa", 45)), "target_kmh": float(p.get("target_kmh", 7.4))}
    return {"status": "ok", "classes": BOAT_CLASSES}

@app.get("/api/course/routes")
async def get_routes():
    conn = get_db()
    r = conn.execute("SELECT routes_json FROM race_state WHERE id = 1").fetchone()
    conn.close()
    return json.loads(r["routes_json"]) if (r and r["routes_json"]) else {"ALL": ["mark_1", "mark_2", "finish"]}

@app.post("/api/course/routes")
async def save_routes(payload: dict):
    conn = get_db()
    try: conn.execute("ALTER TABLE race_state ADD COLUMN routes_json TEXT")
    except Exception: pass
    conn.execute("UPDATE race_state SET routes_json = ? WHERE id = 1", (json.dumps(payload),))
    conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {"status": "ok"}

RACE_SERIES = {"number": 1, "start_stats": {}}
@app.post("/api/race/new_series")
async def new_series():
    RACE_SERIES["number"] += 1
    RACE_SERIES["start_stats"] = {}
    conn = get_db()
    conn.execute("UPDATE race_state SET race_status = \"PREPARATION\", start_timestamp = 0 WHERE id = 1")
    conn.execute("UPDATE boats SET penalty_code = \"OK\", ocs_time = \"\", finish_order = 0")
    conn.commit(); conn.close()
    await manager.broadcast_all(build_full_state())
    return {"status": "ok", "series": RACE_SERIES["number"]}
