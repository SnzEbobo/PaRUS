
def _atomic_json_dump(path, obj, indent=2):
    import json as _j, os as _o
    _o.makedirs(_o.path.dirname(_o.path.abspath(path)), exist_ok=True)
    _tmp = str(path) + '.tmp'
    with open(_tmp, 'w', encoding='utf-8') as _f:
        _j.dump(obj, _f, ensure_ascii=False, indent=indent)
    _o.replace(_tmp, path)

import os, json, time, random

BRAIN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fleet_brain.json")
LOG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "logs")
os.makedirs(LOG_DIR, exist_ok=True)
OPTI101_LOG = os.path.join(LOG_DIR, "opti_101_h5000.csv")

def load_brain():
    if os.path.exists(BRAIN_PATH):
        try:
            return json.load(open(BRAIN_PATH, encoding="utf-8"))
        except Exception:
            pass
    return {}

def get_boat_genes(sail):
    return load_brain().get(sail, {"beat_ang": 43.0, "tack_thr": 15.0, "start_bias": 0.5, "races": 0, "best_place": 10})

def learn_after_race(fin_rows, boats):
    br = load_brain()
    places = {r["sail_number"]: r["row_order"] for r in fin_rows}
    for b in boats:
        s = b.get("cid") or b["sail"]
        p = places.get(b["sail"], places.get(s, 10))
        g = br.get(s, get_boat_genes(s))
        g["races"] = g.get("races", 0) + 1
        g["best_place"] = min(g.get("best_place", 10), p)
        br[s] = g
    _atomic_json_dump(BRAIN_PATH, br, indent=2)

def log_opti101_row(pkt_dict):
    need_hdr = not os.path.exists(OPTI101_LOG) or os.path.getsize(OPTI101_LOG) == 0
    with open(OPTI101_LOG, "a", encoding="utf-8") as f:
        if need_hdr:
            f.write("time;race;stage;lat;lon;sog;bs;cog;hdg;aws;awa;tws;twa;twd;vmg;heel;rudder;leeway;polar_pct;hr_bpm\n")
        f.write(f"{time.strftime('%H:%M:%S')};{pkt_dict.get('race',1)};{pkt_dict.get('stage',0)};{pkt_dict['lat']};{pkt_dict['lon']};{pkt_dict['sog']};{pkt_dict['bs']};{pkt_dict['cog']};{pkt_dict['hdg']};{pkt_dict['aws']};{pkt_dict['awa']};{pkt_dict['tws']};{pkt_dict['twa']};{pkt_dict['twd']};{pkt_dict['vmg']};{pkt_dict['heel']};{pkt_dict['rudder']};{pkt_dict['leeway_deg']};{pkt_dict['polar_pct']};{pkt_dict['hr_bpm']}\n")
