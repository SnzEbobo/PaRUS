from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.responses import FileResponse
import json, os, glob

app = FastAPI()
conns: dict[str, WebSocket] = {}
state = {
    "wind_mode": "auto", "wind_dir": 180,
    "marks": {"rc_boat": [56.0820, 60.7515], "pin_end": [56.0820, 60.7485], "mark_1": [56.0880, 60.7500], "mark_2": [56.0825, 60.7500]},
    "boats": {}
}
os.makedirs("saved_tracks", exist_ok=True)

@app.websocket("/ws/{role}/{cid}")
async def ws_end(ws: WebSocket, role: str, cid: str):
    await ws.accept()
    conns[cid] = ws
    await ws.send_text(json.dumps({"type": "state_update", "data": state}))
    try:
        while True:
            msg = json.loads(await ws.receive_text())
            if role == "racer" and msg["type"] == "telemetry":
                state["boats"][cid] = msg["payload"]
            elif msg["type"] == "update_course":
                state.update({k: msg[k] for k in ("marks", "wind_mode", "wind_dir") if k in msg})
            elif msg["type"] == "request_full_track" and msg["target_id"] in conns:
                await conns[msg["target_id"]].send_text(json.dumps({"command": "UPLOAD_AND_STOP"}))
            for c in list(conns.values()):
                try: await c.send_text(json.dumps({"type": "state_update", "data": state}))
                except: pass
    except WebSocketDisconnect:
        conns.pop(cid, None)
        state["boats"].pop(cid, None)

@app.post("/upload_track/{bid}")
async def up_track(bid: str, file: UploadFile = File(...)):
    open(f"saved_tracks/{bid}.json", "wb").write(await file.read())
    return {"status": "ok"}

@app.get("/api/tracks")
async def get_tracks():
    return {os.path.splitext(os.path.basename(f))[0]: json.load(open(f, encoding="utf-8")) for f in glob.glob("saved_tracks/*.json")}

@app.get("/{fname}")
async def static_files(fname: str = "index.html"):
    return FileResponse(fname if fname else "index.html")

@app.get("/")
async def root():
    return FileResponse("index.html")