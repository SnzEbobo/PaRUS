import os
import threading
import time
from typing import Optional
from fastapi import APIRouter

router = APIRouter()
_LOCK = threading.Lock()
_BUF: list[str] = []
_LAST_FLUSH = time.time()
_FLUSH_SEC = 10.0
_MAX_BUF = 400
_HEADER = "ts_ms,race_id,boat_id,lat,lon,sog,cog,hdg,heel,rudder,tws,twd,eta_shadow\n"

def _tracks_dir() -> str:
    termux_v = "/data/data/com.termux/files/home/parus_docs_vault/04_protocols/tracks"
    if os.path.isdir("/data/data/com.termux/files/home"):
        d = termux_v
    else:
        d = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "parus_docs_vault", "04_protocols", "tracks"))
    os.makedirs(d, exist_ok=True)
    return d

def smooth_sog_ema(prev_sog: Optional[float], raw_sog: float, alpha: float = 0.25) -> float:
    val = float(raw_sog or 0.0)
    if prev_sog is None:
        return round(val, 3)
    return round(float(prev_sog) + alpha * (val - float(prev_sog)), 3)

def _flush_unlocked(force: bool = False) -> dict:
    global _LAST_FLUSH
    now = time.time()
    if not _BUF:
        return {"flushed": 0, "file": ""}
    if not force and (now - _LAST_FLUSH) < _FLUSH_SEC and len(_BUF) < _MAX_BUF:
        return {"flushed": 0, "buffered": len(_BUF), "file": ""}
    day_tag = time.strftime("%Y%m%d")
    fpath = os.path.join(_tracks_dir(), f"tracks_{day_tag}.csv")
    need_hdr = not os.path.exists(fpath) or os.path.getsize(fpath) == 0
    chunk = "".join(_BUF)
    count = len(_BUF)
    _BUF.clear()
    _LAST_FLUSH = now
    with open(fpath, "a", encoding="utf-8") as f:
        if need_hdr:
            f.write(_HEADER)
        f.write(chunk)
    return {"flushed": count, "file": fpath}

def append_sample(sample: dict, force_flush: bool = False) -> dict:
    row = (
        f"{int(sample.get('ts_ms') or time.time() * 1000)},"
        f"{int(sample.get('race_id') or 0)},"
        f"{str(sample.get('boat_id') or '').replace(',', '_')},"
        f"{float(sample.get('lat') or 0.0):.6f},"
        f"{float(sample.get('lon') or 0.0):.6f},"
        f"{float(sample.get('sog') or 0.0):.2f},"
        f"{float(sample.get('cog') or 0.0):.1f},"
        f"{float(sample.get('hdg') or 0.0):.1f},"
        f"{float(sample.get('heel') or 0.0):.1f},"
        f"{float(sample.get('rudder') or 0.0):.1f},"
        f"{float(sample.get('tws') or 0.0):.1f},"
        f"{float(sample.get('twd') or 0.0):.1f},"
        f"{float(sample.get('eta_shadow') or 1.0):.3f}\n"
    )
    with _LOCK:
        _BUF.append(row)
        return _flush_unlocked(force=force_flush)

@router.post("/api/v5/tracks/batch_ingest")
async def batch_ingest_tracks(payload: dict):
    samples = payload.get("samples") or []
    force = bool(payload.get("force_flush", False))
    accepted = 0
    last_res = {"flushed": 0, "file": ""}
    for s in samples:
        if isinstance(s, dict):
            accepted += 1
            last_res = append_sample(s, force_flush=False)
    if force:
        with _LOCK:
            last_res = _flush_unlocked(force=True)
    return {"ok": True, "accepted": accepted, **last_res}

@router.get("/api/v5/tracks/vault_stats")
async def tracks_vault_stats():
    d = _tracks_dir()
    files = []
    total_b = 0
    for fn in sorted(os.listdir(d)):
        fp = os.path.join(d, fn)
        if os.path.isfile(fp):
            sz = os.path.getsize(fp)
            total_b += sz
            files.append({"file": fn, "kb": round(sz / 1024.0, 2)})
    with _LOCK:
        buffered = len(_BUF)
    return {"ok": True, "dir": d, "buffered": buffered, "total_kb": round(total_b / 1024.0, 2), "files": files}
_LAST_BOAT_TS: dict[str, float] = {}
_EMA_SOG: dict[str, float] = {}

def record_throttled(boat_id: str, pkt: dict, min_interval_sec: float = 2.0) -> None:
    if not isinstance(pkt, dict):
        return
    lat = pkt.get('lat')
    lon = pkt.get('lon')
    if lat is None or lon is None:
        return
    bid = str(boat_id or pkt.get('sail_number') or '').strip()
    if not bid:
        return
    now = time.time()
    if now - _LAST_BOAT_TS.get(bid, 0.0) < min_interval_sec:
        return
    _LAST_BOAT_TS[bid] = now
    sog_f = smooth_sog_ema(_EMA_SOG.get(bid), float(pkt.get('sog') or 0.0), alpha=0.25)
    _EMA_SOG[bid] = sog_f
    append_sample({
        'ts_ms': int(now * 1000),
        'race_id': int(pkt.get('race') or 0),
        'boat_id': bid,
        'lat': lat,
        'lon': lon,
        'sog': sog_f,
        'cog': pkt.get('cog') or 0.0,
        'hdg': pkt.get('hdg') or 0.0,
        'heel': pkt.get('heel') or 0.0,
        'rudder': pkt.get('rudder') or 0.0,
        'tws': pkt.get('tws') or 0.0,
        'twd': pkt.get('twd') or 0.0,
        'eta_shadow': pkt.get('eta_shadow') or 1.0,
    })
from fastapi.responses import FileResponse, JSONResponse

@router.get('/api/v5/tracks/download')
async def download_daily_tracks_csv(date: str = ''):
    d = _tracks_dir()
    tag = ''.join(ch for ch in (date or time.strftime('%Y%m%d')) if ch.isdigit())[:8] or time.strftime('%Y%m%d')
    fp = os.path.join(d, f'tracks_{tag}.csv')
    if not os.path.exists(fp):
        csvs = sorted((f for f in os.listdir(d) if f.endswith('.csv')), reverse=True)
        if not csvs:
            return JSONResponse({'ok': False, 'detail': 'Суточный CSV ещё не создан'}, status_code=404)
        fp = os.path.join(d, csvs[0])
    return FileResponse(fp, media_type='text/csv; charset=utf-8', filename=os.path.basename(fp))
@router.post('/api/v5/tracks/device_summary')
async def accept_device_track_summary(payload: dict):
    import json
    sdir = os.path.join(_tracks_dir(), 'device_summaries')
    os.makedirs(sdir, exist_ok=True)
    sail = ''.join(ch for ch in str(payload.get('sail_number') or 'BOAT') if ch.isalnum() or ch in ('_', '-')) or 'BOAT'
    day = time.strftime('%Y%m%d')
    fp = os.path.join(sdir, f'{sail}_{day}.jsonl')
    row = {'ts': int(time.time()), 'source': 'DEVICE_LOCAL', **payload}
    with open(fp, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return {'ok': True, 'stored': fp, 'mode': 'summary_only'}
