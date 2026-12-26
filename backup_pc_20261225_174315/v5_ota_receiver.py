import os, zipfile, threading, time, urllib.request
from fastapi import UploadFile, File, Header, HTTPException

OTA_SECRET = 'PARUS_OTA_2026'
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
INFINIX_URL = 'http://10.109.21'

def _delayed_restart():
    time.sleep(1.2)
    os._exit(0)

def register_ota_routes(app):
    @app.post('/api/v5/ota/push')
    async def ota_push(file: UploadFile = File(...), x_ota_key: str = Header('')):
        if x_ota_key != OTA_SECRET:
            raise HTTPException(status_code=403, detail='Bad OTA key')
        raw = await file.read()
        zpath = os.path.join(ROOT_DIR, 'ota_incoming.zip')
        with open(zpath, 'wb') as f:
            f.write(raw)
        with zipfile.ZipFile(zpath, 'r') as zf:
            zf.extractall(ROOT_DIR)
        os.remove(zpath)
        threading.Thread(target=_delayed_restart, daemon=True).start()
        return dict(ok=True, bytes=len(raw), status='restarting')
