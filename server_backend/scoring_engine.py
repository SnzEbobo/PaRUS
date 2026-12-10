import io
import csv
import math
import json
import zipfile
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as xml_escape

from database import get_db, create_emergency_backup

PENALTY_CODES_INFO: Dict[str, Dict[str, str]] = {
    "DNC": {"ru": "НУ", "desc": "Не стартовала; не прибыла в район старта"},
    "DNS": {"ru": "НС", "desc": "Не стартовала (прибыла в район старта)"},
    "OCS": {"ru": "ФС", "desc": "Фальстарт (Пр. 29.1 / 30.1)"},
    "ZFP": {"ru": "ZFP", "desc": "20% наказание по Пр. 30.2"},
    "UFD": {"ru": "ЖФ", "desc": "Дисквалификация по Пр. 30.3 (флаг U)"},
    "BFD": {"ru": "ЧФ", "desc": "Дисквалификация по Пр. 30.3 (черный флаг)"},
    "SCP": {"ru": "SCP", "desc": "Штрафные очки по Пр. 44.3"},
    "DNF": {"ru": "НФ", "desc": "Не финишировала"},
    "NSC": {"ru": "NSC", "desc": "Не прошла дистанцию правильно (Пр. 28)"},
    "RET": {"ru": "RET", "desc": "Вышла из гонки после финиша"},
    "DSQ": {"ru": "ДФ", "desc": "Дисквалифицирована"},
    "RCT": {"ru": "RCT", "desc": "Вышла из гонки после запутывания (кайт)"},
    "DCT": {"ru": "DCT", "desc": "Дисквалификация после запутывания (кайт)"},
    "DGM": {"ru": "ДГМ", "desc": "Дисквалификация за серьезный проступок, не выбрасывается (Пр. 90.3(b))"},
    "DNE": {"ru": "ДФН", "desc": "Дисквалификация не выбрасывается (Пр. 90.3(b))"},
    "DPI": {"ru": "DPI", "desc": "Наказание по усмотрению протестового комитета"},
    "TLE": {"ru": "TLE", "desc": "Не уложилась в контрольное время (Пр. 35 / А5)"},
    "RDG(a)": {"ru": "СП(a)", "desc": "Восстановление результата по среднему всех гонок (Пр. А10(a))"},
    "RDG(b)": {"ru": "СП(b)", "desc": "Восстановление результата по среднему предыдущих гонок (Пр. А10(b))"},
    "RDG(c)": {"ru": "СП(c)", "desc": "Восстановление результата: очки заданы ПК (Пр. А10(c))"},
}

NON_DISCARDABLE_CODES = {"DGM", "DNE", "ДГМ", "ДФН"}
PERCENT_CODES = {"ZFP", "SCP", "DPI"}

TRANSLIT_MAP = {
    "А": "A", "Б": "B", "В": "V", "Г": "G", "Д": "D", "Е": "E", "Ё": "Yo", "Ж": "Zh",
    "З": "Z", "И": "I", "Й": "Y", "К": "K", "Л": "L", "М": "M", "Н": "N", "О": "O",
    "П": "P", "Р": "R", "С": "S", "Т": "T", "У": "U", "Ф": "F", "Х": "Kh", "Ц": "Ts",
    "Ч": "Ch", "Ш": "Sh", "Щ": "Shch", "Ъ": "", "Ы": "Y", "Ь": "", "Э": "E", "Ю": "Yu", "Я": "Ya",
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh",
    "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o",
    "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f", "х": "kh", "ц": "ts",
    "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def transliterate_ru(text: str) -> str:
    if not text:
        return ""
    return "".join(TRANSLIT_MAP.get(ch, ch) for ch in text)


def normalize_penalty_code(raw: str) -> str:
    u = (raw or "").strip().upper()
    rev = {
        "НУ": "DNC", "НС": "DNS", "ФС": "OCS", "ЖФ": "UFD", "ЧФ": "BFD",
        "НФ": "DNF", "ДФ": "DSQ", "ДГМ": "DGM", "ДФН": "DNE",
        "СП(А)": "RDG(a)", "СП(A)": "RDG(a)", "RDG(A)": "RDG(a)",
        "СП(Б)": "RDG(b)", "СП(B)": "RDG(b)", "RDG(B)": "RDG(b)",
        "СП(С)": "RDG(c)", "СП(C)": "RDG(c)", "RDG(C)": "RDG(c)",
    }
    return rev.get(u, u)


def parse_hms_to_seconds(hms: str) -> float:
    s = (hms or "").strip()
    if not s:
        return 0.0
    try:
        if ":" not in s and "." not in s and s.isdigit() and len(s) == 6:
            return int(s[0:2]) * 3600.0 + int(s[2:4]) * 60.0 + float(s[4:6])
        parts = s.replace(",", ".").split(":")
        if len(parts) == 3:
            return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
        return float(parts[0])
    except Exception:
        return 0.0


def format_seconds_hms(sec: float, dec_places: int = 0) -> str:
    if sec <= 0:
        return "00:00:00"
    total_int = int(sec)
    frac = sec - total_int
    h = total_int // 3600
    m = (total_int % 3600) // 60
    s = total_int % 60
    base = f"{h:02d}:{m:02d}:{s:02d}"
    if dec_places > 0:
        f_str = f"{frac:.{dec_places}f}"[1:]
        return base + f_str
    return base


def compute_corrected_time(
    et_sec: float,
    formula: str,
    hcap: Dict[str, Any],
    distance_nm: float = 1.0,
    course_type: str = "Round",
    wind_band: str = "MEDIUM",
    laps: int = 1,
) -> float:
    """Расчет исправленного времени (CT) для всех крейсерских гандикапов SailingRaces 1.13.96."""
    if et_sec <= 0:
        return 0.0
    f = (formula or "NONE").upper()
    dist = max(0.01, float(distance_nm or 1.0))

    if f == "NONE" or f == "ACTUAL":
        return et_sec

    if f == "ORC_TOT":
        tot = float(hcap.get("orc_tot") or hcap.get("tot") or 1.0)
        return et_sec * tot

    if f == "ORC_TOD":
        tod = float(hcap.get("orc_tod") or hcap.get("tod") or 0.0)
        return max(0.0, et_sec - tod * dist)

    if f == "ORC_TRIPLE_TOT":
        key = {"LOW": "orc_tot_low", "HIGH": "orc_tot_high"}.get(wind_band.upper(), "orc_tot_med")
        tot = float(hcap.get(key) or hcap.get("orc_tot") or 1.0)
        return et_sec * tot

    if f == "ORC_TRIPLE_TOD":
        key = {"LOW": "orc_tod_low", "HIGH": "orc_tod_high"}.get(wind_band.upper(), "orc_tod_med")
        tod = float(hcap.get(key) or hcap.get("orc_tod") or 0.0)
        return max(0.0, et_sec - tod * dist)

    if f in ("IOR_TOTD", "UPO_TOTD", "УПО_TOTD"):
        tmf = float(hcap.get("tmf") or hcap.get("upo_tmf") or 1.0)
        tod = float(hcap.get("tod") or hcap.get("upo_tod") or 0.0)
        return max(0.0, et_sec * tmf - tod * dist)

    if f == "RS2000":
        ct_map = {
            "Round": ("RoundA", "RoundB"),
            "Loop": ("LoopA", "LoopB"),
            "UpWind": ("UpWindA", "UpWindB"),
            "DownWind": ("DownWindA", "DownWindB"),
            "Olympic": ("OlympA", "OlympB"),
        }
        ka, kb = ct_map.get(course_type, ("RoundA", "RoundB"))
        a_val = float(hcap.get(ka) or hcap.get("RoundA") or 1.0)
        b_val = float(hcap.get(kb) or hcap.get("RoundB") or 0.0)
        return max(0.0, et_sec * a_val - b_val * dist)

    if f == "TOD":
        b_val = float(hcap.get("RoundMain") or hcap.get("tod") or 0.0)
        return max(0.0, et_sec - b_val * dist)

    if f == "TMF":
        tmf = float(hcap.get("tmf") or 1.0)
        return et_sec * tmf

    if f == "RPO":
        band = wind_band.upper()
        k_rpo = float(hcap.get(f"rpo_{band.lower()}") or hcap.get("rpo") or 1.0)
        return et_sec * k_rpo

    if f == "PORTSMOUTH":
        pn = float(hcap.get("pn") or 1000.0)
        l_cnt = max(1, int(laps or 1))
        return (et_sec * 1000.0) / (pn * l_cnt)

    return et_sec


def place_to_points(place: float, system: str, bonus_first: bool, custom_cfg: Dict[str, Any]) -> float:
    sys_u = (system or "LINEAR").upper()
    if sys_u == "LINEAR":
        if bonus_first and abs(place - 1.0) < 1e-6:
            return 0.75
        return float(place)
    if sys_u == "BONUS":
        table = {1: 0.0, 2: 3.0, 3: 5.7, 4: 8.0, 5: 10.0, 6: 11.7}
        p_int = int(round(place))
        if p_int in table:
            return table[p_int]
        return float(p_int + 6.0)
    if sys_u == "SCIRA":
        table = {1: 0.0, 2: 3.0, 3: 5.7, 4: 8.0, 5: 10.0, 6: 11.7, 7: 13.0}
        p_int = int(round(place))
        return table.get(p_int, float(p_int + 6.0))
    if sys_u == "IDNIYRA":
        return float(place)
    if sys_u == "CUSTOM":
        pt_map = custom_cfg.get("places", {})
        p_str = str(int(round(place)))
        if p_str in pt_map:
            return float(pt_map[p_str])
    return float(place)


def _calc_percent_penalty_points(
    base_place: float,
    spec: str,
    counts: Dict[str, int],
    max_dnf_pts: float,
    system: str,
    bonus_first: bool,
    custom_cfg: Dict[str, Any],
) -> float:
    """Расчет штрафных очков для ZFP, SCP, DPI по ППГ Пр. 44.3(c) с точностью до 0.1."""
    s = (spec or "").strip().lower()
    if not s:
        s = "20%"
    if s.startswith("+") and "%" not in s:
        shift = float(s[1:])
        new_place = min(float(counts["entered"]), base_place + shift)
        pts = place_to_points(new_place, system, bonus_first, custom_cfg)
        return min(max_dnf_pts, round(pts, 1))

    if "%" not in s:
        try:
            return round(float(s), 1)
        except Exception:
            s = "20%"

    sign = 1.0
    if s.startswith("-"):
        sign = -1.0
        s = s[1:]
    elif s.startswith("+"):
        s = s[1:]

    num_part, suffix = s.split("%", 1)
    pct = float(num_part or 20.0) / 100.0
    base_n = counts["entered"]
    if suffix == "s":
        base_n = max(1, counts["started"])
    elif suffix == "f":
        base_n = max(1, counts["finished"])
    elif suffix == "r":
        base_n = max(1, counts["admitted"])
    elif suffix == "c":
        base_n = max(1, counts["entered"])

    delta = round(base_n * pct, 1)
    if delta < 1.0 and sign > 0:
        delta = 1.0
    raw_pts = place_to_points(base_place, system, bonus_first, custom_cfg) + sign * delta
    return min(max_dnf_pts, max(0.0, round(raw_pts, 1)))


def validate_race_protocols(regatta_id: int, race_id: int) -> List[Dict[str, str]]:
    """Встроенный контроль ошибок протоколов как в SailingRaces 1.13.96."""
    conn = get_db()
    entries = conn.execute("SELECT * FROM entries WHERE regatta_id = ? AND status = 'APPROVED'", (regatta_id,)).fetchall()protos = conn.execute("SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC, id ASC", (race_id,)).fetchall()
conn.close()
errors: List[Dict[str, str]] = []
sail_map: Dict[str, List[sqlite3.Row]] = {}
for e in entries:
key = (e["sail_number"] or "").strip().upper()
sail_map.setdefault(key, []).append(e)
start_sails = set()
finish_sails = set()
for p in protos:
sn = (p["sail_number"] or "").strip().upper()
pt = p["protocol_type"]
if sn not in sail_map and not p["entry_id"]:
errors.append({"protocol": pt, "sail": sn, "message": f"Яхта {sn} отсутствует в списке заявленных участников"})
if pt == "START":
start_sails.add(sn)
elif pt == "FINISH":
if sn in finish_sails:
errors.append({"protocol": "FINISH", "sail": sn, "message": f"Дубликат яхты {sn} в финишном протоколе"})
finish_sails.add(sn)
if start_sails:
for sn in finish_sails:
if sn not in start_sails:
errors.append({"protocol": "FINISH", "sail": sn, "message": f"Яхта {sn} есть в финишном, но не отмечена в стартовом протоколе"})
return errors
def calculate_class_standings(regatta_id: int, class_id: int, sub_filter: Optional[str] = None) -> Dict[str, Any]:
"""Полный расчет результатов класса по ППГ 2025-2028 и формату SailingRaces 1.13.96."""
conn = get_db()
reg = conn.execute("SELECT * FROM regattas WHERE id = ?", (regatta_id,)).fetchone()
cls = conn.execute("SELECT * FROM regatta_classes WHERE id = ? AND regatta_id = ?", (class_id, regatta_id)).fetchone()
if not reg or not cls:
conn.close()
return {"error": "Класс или регата не найдены"}
entries_raw = conn.execute(
"SELECT * FROM entries WHERE regatta_id = ? AND class_id = ? AND status = 'APPROVED' ORDER BY id ASC",
(regatta_id, class_id),
).fetchall()
races_raw = conn.execute(
"SELECT * FROM races WHERE regatta_id = ? ORDER BY race_order ASC, id ASC",
(regatta_id,),
).fetchall()
# Формат "Кубок класса" (объединение этапов)
if reg["regatta_type"] == "CUP":
conn.close()
return calculate_cup_standings(reg, cls, entries_raw, races_raw)
entries = []
for e in entries_raw:
if sub_filter:
subs = [e["helm_gender"], e["helm_birth_year"], e["team"], e["city"], e["helm_rank"]]
if sub_filter not in " ".join(str(x or "") for x in subs):
continue
entries.append(dict(e))
entry_by_id = {e["id"]: e for e in entries}
entry_by_sail = {(e["sail_number"] or "").strip().upper(): e for e in entries}
# Фильтруем гонки, в которых участвует данный класс
active_races = []
for r in races_raw:
if not r["included"]:
continue
cparams = json.loads(r["class_params_json"] or "{}")
if cparams and str(class_id) in cparams and not cparams[str(class_id)].get("participates", True):
continue
active_races.append((dict(r), cparams.get(str(class_id), {})))
race_results: Dict[int, Dict[int, Dict[str, Any]]] = {e["id"]: {} for e in entries}
rdga_pending: List[Tuple[int, int, str, int]] = []  # (entry_id, race_id, rdg_type, rdg_shift)
for race, r_cparam in active_races:
rid = race["id"]
protos = conn.execute(
"SELECT * FROM race_protocols WHERE race_id = ? ORDER BY row_order ASC, id ASC",
(rid,),
).fetchall()
zone_set = set()
start_set = set()
finish_records: List[Dict[str, Any]] = []
protest_map: Dict[int, Dict[str, Any]] = {}
for p in protos:
eid = p["entry_id"]
if not eid:
sn = (p["sail_number"] or "").strip().upper()
if sn in entry_by_sail:
eid = entry_by_sail[sn]["id"]
if not eid or eid not in entry_by_id:
continue
pt = p["protocol_type"]
if pt == "ZONE":
zone_set.add(eid)
elif pt == "START":
start_set.add(eid)
elif pt == "FINISH":
finish_records.append(dict(p) | {"resolved_eid": eid})
elif pt == "PROTEST":
protest_map[eid] = dict(p) | {"resolved_eid": eid}
# Разрешение дублей в финишном протоколе (FIRST / LAST)
dedup_finish: List[Dict[str, Any]] = []
seen_f: Dict[int, int] = {}
for rec in finish_records:
eid = rec["resolved_eid"]
if eid not in seen_f:
seen_f[eid] = len(dedup_finish)
dedup_finish.append(rec)
elif reg["finish_multi_rule"] == "LAST":
dedup_finish[seen_f[eid]] = rec
# Расчет времени для крейсерских гонок
is_offshore = reg["regatta_type"] == "OFFSHORE" or cls["handicap_formula"] != "NONE"
dist_nm = float(r_cparam.get("distance_nm") or 1.0)
course_type = r_cparam.get("course_type") or "Round"
wind_band = r_cparam.get("wind_band") or "MEDIUM"
race_start_sec = parse_hms_to_seconds(r_cparam.get("start_time") or "")
time_limit_spec = str(r_cparam.get("time_limit") or "").strip()
if is_offshore:
for rec in dedup_finish:
ent = entry_by_id[rec["resolved_eid"]]
hcap = json.loads(ent["handicap_json"] or "{}")
et = float(rec["elapsed_sec"] or 0.0)
if et <= 0 and rec["finish_time_str"]:
ft = parse_hms_to_seconds(rec["finish_time_str"])
et = (ft - race_start_sec) if race_start_sec > 0 and ft >= race_start_sec else ft
et = round(et, reg["et_calc_prec"])
ct = compute_corrected_time(et, cls["handicap_formula"], hcap, dist_nm, course_type, wind_band, rec["laps"])
ct = round(ct, reg["ct_calc_prec"])
rec["et_calc"] = et
rec["ct_calc"] = ct
dedup_finish.sort(key=lambda x: x.get("ct_calc", 99999999.0))
# Учет контрольного времени (TLE)
leader_ct = 0.0
for rec in dedup_finish:
eid = rec["resolved_eid"]
pcode = normalize_penalty_code(protest_map.get(eid, {}).get("penalty_code", ""))
if not pcode and rec.get("ct_calc", 0) > 0:
leader_ct = rec["ct_calc"]
break
tle_limit_sec = 0.0
if time_limit_spec:
if time_limit_spec.endswith("%") and leader_ct > 0:
tle_limit_sec = leader_ct * (float(time_limit_spec[:-1]) / 100.0)
elif ":" in time_limit_spec:
ft_lim = parse_hms_to_seconds(time_limit_spec)
tle_limit_sec = (ft_lim - race_start_sec) if race_start_sec > 0 else ft_lim
else:
try:
tle_limit_sec = float(time_limit_spec) * 3600.0
except Exception:
tle_limit_sec = 0.0
# Подсчет кворумов для процентных штрафов и дисквалификаций
admitted_cnt = int(r_cparam.get("admitted_count") or len(entries))
entered_cnt = len(entries)
started_cnt = len(start_set) if start_set else len(dedup_finish)
finished_valid = []
# Первый проход: определяем финишировавших без жесткого штрафа и без сдвигающего RDG
for rec in dedup_finish:
eid = rec["resolved_eid"]
if tle_limit_sec > 0 and rec.get("et_calc", 0) > tle_limit_sec and eid not in protest_map:
protest_map[eid] = {"penalty_code": "TLE", "penalty_value": "", "rdg_shift": 0}
p_info = protest_map.get(eid)
pcode = normalize_penalty_code(p_info["penalty_code"]) if p_info else ""
if not pcode or pcode in PERCENT_CODES:
finished_valid.append(rec)
counts = {
"entered": entered_cnt,
"admitted": admitted_cnt,
"started": max(started_cnt, len(finished_valid)),
"finished": len(finished_valid),
}
# В медальной гонке очки за DNC/DNF считаются по числу участников медальной гонки
medal_n = len(set(zone_set | start_set | {r["resolved_eid"] for r in dedup_finish} | set(protest_map.keys()))) if race["is_medal_race"] else entered_cnt
if medal_n == 0:
medal_n = entered_cnt
max_dnf_pts = float(medal_n + 1)
if cls["scoring_system"] in ("BONUS", "SCIRA"):
max_dnf_pts = float(medal_n + 6)
# Начисляем места финишировавшим
place_cursor = 1
for rec in finished_valid:
eid = rec["resolved_eid"]
p_info = protest_map.get(eid)
pcode = normalize_penalty_code(p_info["penalty_code"]) if p_info else ""
base_place = float(place_cursor)
place_cursor += 1
if pcode in PERCENT_CODES:
pts = _calc_percent_penalty_points(
base_place, p_info.get("penalty_value", "20%"), counts, max_dnf_pts,
cls["scoring_system"], bool(cls["bonus_first"]), json.loads(cls["custom_scoring_json"] or "{}")
)
disp = f"{int(base_place)}+{pcode}"
else:
pts = place_to_points(
base_place, cls["scoring_system"], bool(cls["bonus_first"]),
json.loads(cls["custom_scoring_json"] or "{}")
)
disp = str(int(base_place))
if race["is_medal_race"]:
pts *= 2.0
race_results[eid][rid] = {
"race_id": rid,
"display": disp,
"code": pcode or "OK",
"place": base_place,
"points": round(pts, 2),
"et": round(rec.get("et_calc", 0.0), reg["et_out_prec"]),
"ct": round(rec.get("ct_calc", 0.0), reg["ct_out_prec"]),
"discarded": False,
"locked": False,
}
# Второй проход: не финишировавшие, дисквалифицированные и RDG
for ent in entries:
eid = ent["id"]
if eid in race_results[eid]:
continue
if race["is_medal_race"] and eid not in zone_set and eid not in start_set and eid not in protest_map:
race_results[eid][rid] = {
"race_id": rid, "display": "—", "code": "NO_MEDAL", "place": 0, "points": 0.0,
"et": 0.0, "ct": 0.0, "discarded": False, "locked": False,
}
continue
p_info = protest_map.get(eid)
pcode = normalize_penalty_code(p_info["penalty_code"]) if p_info else ""
if not pcode:
if eid in start_set:
pcode = "DNF"
elif eid in zone_set:
pcode = "DNS"
else:
pcode = "DNC"
if pcode in ("RDG(a)", "RDG(b)"):
rdga_pending.append((eid, rid, pcode, int(p_info.get("rdg_shift") or 0)))
race_results[eid][rid] = {
"race_id": rid, "display": pcode, "code": pcode, "place": 0, "points": 0.0,
"et": 0.0, "ct": 0.0, "discarded": False, "locked": False,
}
continue
if pcode == "RDG(c)":
pts = float(p_info.get("penalty_value") or max_dnf_pts)
elif pcode == "TLE":
tle_place = float(len(finished_valid) + 1)
pts = place_to_points(tle_place, cls["scoring_system"], bool(cls["bonus_first"]), json.loads(cls["custom_scoring_json"] or "{}"))
elif p_info and p_info.get("penalty_value") and pcode not in PENALTY_CODES_INFO:
pts = float(p_info["penalty_value"])
else:
pts = max_dnf_pts
if race["is_medal_race"]:
pts *= 2.0
race_results[eid][rid] = {
"race_id": rid,
"display": pcode,
"code": pcode,
"place": float(medal_n + 1),
"points": round(pts, 2),
"et": 0.0,
"ct": 0.0,
"discarded": False,
"locked": False,
}
# Применяем ручные переопределения с символом защиты "!"
for ent in entries:
eid = ent["id"]
overrides = json.loads(ent["manual_override_json"] or "{}")
for rid_str, ov in overrides.items():
rid = int(rid_str)
if rid in race_results[eid]:
race_results[eid][rid]["points"] = float(ov.get("points", race_results[eid][rid]["points"]))
race_results[eid][rid]["display"] = str(ov.get("display", race_results[eid][rid]["display"])).replace("!", "")
race_results[eid][rid]["locked"] = True
# Расчет RDG(a) и RDG(b) по ППГ Пр. А10 (с точностью до 0.1)
for eid, target_rid, rdg_type, _shift in rdga_pending:
sample_pts = []
for race, _ in active_races:
rid = race["id"]
if rid == target_rid:
continue
if rdg_type == "RDG(b)" and rid > target_rid:
continue
cell = race_results[eid].get(rid)
if cell and cell["code"] not in ("RDG(a)", "RDG(b)", "NO_MEDAL"):
sample_pts.append(cell["points"])
avg_pts = round(sum(sample_pts) / len(sample_pts), 1) if sample_pts else 0.0
race_results[eid][target_rid]["points"] = avg_pts
race_results[eid][target_rid]["display"] = f"{avg_pts:.1f} {rdg_type}"
# Определение числа выбросов по таблице класса
discards_table = json.loads(cls["discards_json"] or "[0,0,0,0,1,1,1,1,2,2,2,2]")
num_races = len(active_races)
num_discards = 0
if num_races > 0:
idx = min(num_races - 1, len(discards_table) - 1)
num_discards = max(0, min(7, int(discards_table[idx])))
# Выбросы и подсчет чистой/общей суммы очков
standings: List[Dict[str, Any]] = []
for ent in entries:
eid = ent["id"]
if ent["overall_note"]:
standings.append({
"entry": ent, "races": race_results[eid], "gross_points": 999999.0,
"net_points": 999999.0, "excluded_note": ent["overall_note"], "place": 0,
})
continue
discardable_cells = []
gross = 0.0
for race, _ in active_races:
rid = race["id"]
cell = race_results[eid][rid]
gross += cell["points"]
if not race["non_discardable"] and not race["is_medal_race"] and cell["code"] not in NON_DISCARDABLE_CODES and cell["code"] != "NO_MEDAL":
discardable_cells.append(cell)
# При равенстве очков выбрасывается более ранняя гонка (ППГ А2)
discardable_cells.sort(key=lambda c: (-c["points"], c["race_id"]))
for c in discardable_cells[:num_discards]:
c["discarded"] = True
net = sum(c["points"] for c in race_results[eid].values() if not c["discarded"])
standings.append({
"entry": ent,
"races": race_results[eid],
"gross_points": round(gross, reg["pts_out_prec"]),
"net_points": round(net, reg["pts_out_prec"]),
"excluded_note": "",
"place": 0,
})
# Разрешение равенства очков по Приложению А (ППГ 2025-2028 Пр. А8)
medal_races = [r for r, _ in active_races if r["is_medal_race"] and r["medal_tiebreak"]]
def tiebreak_key(row: Dict[str, Any]):
if row["excluded_note"]:
return (1, 999999.0, 999999.0, (), ())
medal_pts = tuple(row["races"][mr["id"]]["points"] for mr in medal_races) if medal_races else ()
# А8.1: лучшие места в порядке убывания (учитываются только невыброшенные гонки; для досок — лучший 1 выброс)
counted = [
row["races"][r["id"]]["points"]
for r, _ in active_races
if not row["races"][r["id"]]["discarded"] and row["races"][r["id"]]["code"] != "NO_MEDAL"
]
if cls["is_board_class"]:
disc = sorted([row["races"][r["id"]]["points"] for r, _ in active_races if row["races"][r["id"]]["discarded"]])
if disc:
counted.append(disc[0])
a81 = tuple(sorted(counted))
# А8.2: очки в последней гонке, предпоследней и т.д. (включая выброшенные!)
a82 = tuple(row["races"][r["id"]]["points"] for r, _ in reversed(active_races))
return (0, row["net_points"], medal_pts, a81, a82)
standings.sort(key=tiebreak_key)
for idx, row in enumerate(standings, start=1):
row["place"] = idx if not row["excluded_note"] else 0
conn.close()
return {
"regatta": dict(reg),
"boat_class": dict(cls),
"races": [r for r, _ in active_races],
"num_discards": num_discards,
"standings": standings,
}
def calculate_cup_standings(reg: sqlite3.Row, cls: sqlite3.Row, entries_raw: List[sqlite3.Row], stages_raw: List[sqlite3.Row]) -> Dict[str, Any]:
"""Расчет соревнований формата 'Кубок класса' (S = K * G или S = K + G)."""
stages = [dict(s) for s in stages_raw if s["included"]]
discards_table = json.loads(cls["discards_json"] or "[0,0,0,0,1,1,1,1]")
num_discards = discards_table[min(len(stages) - 1, len(discards_table) - 1)] if stages else 0
standings = []
for e in entries_raw:
ent = dict(e)
overrides = json.loads(ent["manual_override_json"] or "{}")
r_cells = {}
disc_pool = []
gross = 0.0
for st in stages:
sid = st["id"]
st_meta = json.loads(st["cup_stage_json"] or "{}")
g_coeff = float(st_meta.get("rating_g") or 1.0)
n_stage = int(st_meta.get("participants_n") or len(entries_raw))
ov = overrides.get(str(sid), {})
place = int(ov.get("place") or 0)
if place > 0:
k_pts = max(1, n_stage - place + 1)
s_pts = (k_pts + g_coeff) if reg["cup_formula"] == "ADD" else (k_pts * g_coeff)
else:
s_pts = 0.0
cell = {"race_id": sid, "display": str(place) if place > 0 else "—", "points": round(s_pts, 2), "discarded": False}
r_cells[sid] = cell
gross += s_pts
if not st["non_discardable"]:
disc_pool.append(cell)
disc_pool.sort(key=lambda c: (c["points"], c["race_id"]))
for c in disc_pool[:num_discards]:
c["discarded"] = True
net = sum(c["points"] for c in r_cells.values() if not c["discarded"])
standings.append({"entry": ent, "races": r_cells, "gross_points": round(gross, 2), "net_points": round(net, 2), "place": 0})
standings.sort(key=lambda r: (-r["net_points"], -r["gross_points"]))
for i, r in enumerate(standings, 1):
r["place"] = i
return {"regatta": dict(reg), "boat_class": dict(cls), "races": stages, "num_discards": num_discards, "standings": standings}
def export_standings_csv(data: Dict[str, Any], encoding: str = "utf-8-sig") -> bytes:
"""Экспорт готового протокола в CSV (UTF-8-SIG или Windows-1251 для SailingRaces 1.13.96)."""
reg = data["regatta"]
is_en = reg.get("lang") == "EN"
races = data["races"]
out = io.StringIO()
w = csv.writer(out, delimiter=";")
if is_en:
hdr = ["Place", "Country", "Sail No", "Helm", "Birth", "Rank", "VFPS ID", "Team / City", "Coach"]
hdr += [r["name"] for r in races] + ["Total", "Net Points"]
else:
hdr = ["Место", "Страна", "Парус", "Рулевой", "Год р.", "Разряд", "ID ВФПС", "Команда / Город", "Тренер"]
hdr += [r["name"] for r in races] + ["Всего", "Очки"]
w.writerow(hdr)
for row in data["standings"]:
e = row["entry"]
helm = transliterate_ru(e["helm_name"]) if is_en else e["helm_name"]
team = transliterate_ru(f"{e['team']} {e['city']}".strip()) if is_en else f"{e['team']} {e['city']}".strip()
coach = transliterate_ru(e["coach"]) if is_en else e["coach"]
line = [
row["place"] or "—", e["country"], e["sail_number"], helm,
e["helm_birth_year"], e["helm_rank"], e["vfps_id"], team, coach,
]
for r in races:
c = row["races"].get(r["id"], {})
txt = f"{c.get('display', '')} ({c.get('points', 0)})"
if c.get("discarded"):
txt = f"[{txt}]"
line.append(txt)
line += [row["gross_points"], row["excluded_note"] or row["net_points"]]
w.writerow(line)
return out.getvalue().encode(encoding, errors="replace")
def export_standings_html(data: Dict[str, Any]) -> str:
"""Генерация официального печатного HTML-протокола для браузера и MS Word."""
reg = data["regatta"]
cls = data["boat_class"]
races = data["races"]
is_en = reg.get("lang") == "EN"
title = transliterate_ru(reg["name"]) if is_en else reg["name"]
cls_name = transliterate_ru(cls["name"]) if is_en else cls["name"]
th_cols = (
["Place", "Sail", "Helm", "Year", "ID", "Team / City"] + [r["name"] for r in races] + ["Total", "Net"]
if is_en else
["Место", "Парус", "Рулевой", "Год р.", "ID ВФПС", "Команда / Город"] + [r["name"] for r in races] + ["Сумма", "Очки"]
)
ths = "".join(f"{xml_escape(str(c))}" for c in th_cols)
trs = []
for row in data["standings"]:
e = row["entry"]
helm = transliterate_ru(e["helm_name"]) if is_en else e["helm_name"]
team = transliterate_ru(f"{e['team']} {e['city']}".strip()) if is_en else f"{e['team']} {e['city']}".strip()
tds = [
f"{row['place'] or '—'}",
f"{xml_escape(e['country'] + ' ' + e['sail_number'])}",
f"{xml_escape(helm)}",
f"{xml_escape(str(e['helm_birth_year']))}",
f"{xml_escape(str(e['vfps_id']))}",
f"{xml_escape(team)}",
]
for r in races:
c = row["races"].get(r["id"], {})
val = f"{c.get('display', '')} ({c.get('points', 0)})"
if c.get("discarded"):
val = f"[{xml_escape(val)}]"
else:
val = xml_escape(val)
tds.append(f"{val}")
tds.append(f"{row['gross_points']}")
tds.append(f"{xml_escape(str(row['excluded_note'] or row['net_points']))}")
trs.append("" + "".join(tds) + "")
cj = transliterate_ru(reg.get("chief_judge_name", "")) if is_en else reg.get("chief_judge_name", "")
cs = transliterate_ru(reg.get("chief_secretary_name", "")) if is_en else reg.get("chief_secretary_name", "")
lbl_cj = "Chair of Race Committee" if is_en else "Председатель ГК"
lbl_cs = "Chief Secretary" if is_en else "Главный секретарь"
return f"""

{xml_escape(title)} — {xml_escape(cls_name)}

body{{font-family:Arial,sans-serif;font-size:12px;color:#000;margin:20px}}
h2,h3{{margin:4px 0}}
table{{border-collapse:collapse;width:100%;margin-top:12px}}
th,td{{border:1px solid #333;padding:4px 6px;text-align:center}}
th{{background:#e2e8f0}}
td:nth-child(3),td:nth-child(6){{text-align:left}}
.signs{{margin-top:24px;display:flex;justify-content:space-between;font-weight:bold}}
@media print{{@page{{size:landscape;margin:10mm}}}}


{xml_escape(title)}
{xml_escape(reg.get('place', ''))} | {xml_escape(reg.get('dates', ''))} | Класс: {xml_escape(cls_name)}
{ths}
{''.join(trs)}
{lbl_cj}: _________________ / {xml_escape(cj)}{lbl_cs}: _________________ / {xml_escape(cs)}
window.onload=function(){{if(location.search.includes('print=1'))window.print();}};
"""
def export_standings_docx(data: Dict[str, Any]) -> bytes:
"""Генерация нативного файла MS Word (.docx) без внешних библиотек (OOXML ZIP)."""
reg = data["regatta"]
cls = data["boat_class"]
races = data["races"]
is_en = reg.get("lang") == "EN"
title = transliterate_ru(reg["name"]) if is_en else reg["name"]
cls_name = transliterate_ru(cls["name"]) if is_en else cls["name"]
headers = (
["Place", "Sail", "Helm", "ID", "Team"] + [r["name"] for r in races] + ["Total", "Net"]
if is_en else
["Место", "Парус", "Рулевой", "ID ВФПС", "Команда"] + [r["name"] for r in races] + ["Сумма", "Очки"]
)
def make_row(cells: List[str], bold: bool = False) -> str:
tcs = []
for val in cells:
b_tag = "<w:b/>" if bold else ""
tcs.append(
f"<w:tc><w:p><w:r><w:rPr>{b_tag}<w:sz w:val='18'/></w:rPr>"
f"<w:t xml:space='preserve'>{xml_escape(str(val))}</w:t></w:r></w:p></w:tc>"
)
return "<w:tr>" + "".join(tcs) + "</w:tr>"
rows_xml = [make_row(headers, bold=True)]
for row in data["standings"]:
e = row["entry"]
helm = transliterate_ru(e["helm_name"]) if is_en else e["helm_name"]
team = transliterate_ru(f"{e['team']} {e['city']}".strip()) if is_en else f"{e['team']} {e['city']}".strip()
cells = [str(row["place"] or "—"), f"{e['country']} {e['sail_number']}", helm, str(e["vfps_id"]), team]
for r in races:
c = row["races"].get(r["id"], {})
txt = f"{c.get('display', '')} ({c.get('points', 0)})"
if c.get("discarded"):
txt = f"[{txt}]"
cells.append(txt)
cells += [str(row["gross_points"]), str(row["excluded_note"] or row["net_points"])]
rows_xml.append(make_row(cells, bold=False))
doc_xml = f"""
<w:document xmlns:w="openxmlformats.org">
<w:body>
<w:p><w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr><w:t>{xml_escape(title)} — {xml_escape(cls_name)}</w:t></w:r></w:p>
<w:p><w:r><w:rPr><w:sz w:val="20"/></w:rPr><w:t>{xml_escape(reg.get('place', ''))} | {xml_escape(reg.get('dates', ''))}</w:t></w:r></w:p>
<w:tbl>
<w:tblPr><w:tblBorders>
<w:top w:val="single" w:sz="4"/><w:left w:val="single" w:sz="4"/>
<w:bottom w:val="single" w:sz="4"/><w:right w:val="single" w:sz="4"/>
<w:insideH w:val="single" w:sz="4"/><w:insideV w:val="single" w:sz="4"/>
</w:tblBorders></w:tblPr>
{''.join(rows_xml)}
</w:tbl>
<w:p><w:r><w:t xml:space="preserve"> </w:t></w:r></w:p>
<w:p><w:r><w:rPr><w:b/></w:rPr><w:t>Председатель ГК: ______________________   Главный секретарь: ______________________</w:t></w:r></w:p>
<w:sectPr><w:pgSz w:w="16838" w:h="11906" w:orient="landscape"/></w:sectPr>
</w:body>
</w:document>"""
content_types = """




"""
rels_xml = """


"""
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
zf.writestr("[Content_Types].xml", content_types)
zf.writestr("_rels/.rels", rels_xml)
zf.writestr("word/document.xml", doc_xml)
return buf.getvalue()
def export_sailingraces_lists() -> Tuple[bytes, bytes]:
"""Экспорт справочников sailors.list и offshore.list в Windows-1251 для SailingRaces 1.13.96."""
conn = get_db()
sailors = conn.execute("SELECT * FROM sailors_catalog ORDER BY full_name ASC").fetchall()
yachts = conn.execute("SELECT * FROM yachts_catalog ORDER BY sail_number ASC").fetchall()
conn.close()
s_lines = []
for s in sailors:
s_lines.append(";".join([
s["vfps_id"], s["full_name"], s["birth_year"], s["gender"],
s["sport_rank"], s["city"], s["team"], s["coach"], s["default_sail"], s["default_class"]
]))
y_lines = []
for y in yachts:
hc = json.loads(y["handicap_json"] or "{}")
y_lines.append(";".join([
y["country"], y["sail_number"], y["boat_name"], y["boat_type"],
y["city"], y["team"], y["captain_name"],
str(hc.get("RoundMain", "")), str(hc.get("RoundA", "")), str(hc.get("RoundB", "")),
str(hc.get("orc_tot", "")), str(hc.get("orc_tod", "")), str(hc.get("pn", ""))
]))
return (
"\r\n".join(s_lines).encode("cp1251", errors="replace"),
"\r\n".join(y_lines).encode("cp1251", errors="replace"),
)
def generate_crew_swap_table(entries: List[Dict[str, Any]], num_races: int) -> Dict[int, List[str]]:
"""Генерация таблицы пересадок экипажей (сдвиг номеров лодок по кругу)."""
boats = [e["sail_number"] for e in entries if e["sail_number"]]
if not boats:
boats = [f"B-{i+1}" for i in range(len(entries))]
n = len(boats)
schedule: Dict[int, List[str]] = {}
for idx, ent in enumerate(entries):
assigned = []
for r in range(num_races):
assigned.append(boats[(idx + r) % n])
schedule[ent["id"]] = assigned
return schedule
def distribute_fleets_snake(entries: List[Dict[str, Any]], num_fleets: int = 2) -> Dict[int, str]:
"""Автораспределение по флотам 'змейкой' как в Ассоциации класса Оптимист."""
colors = ["Желтый", "Синий", "Красный", "Зеленый", "Белый", "Оранжевый"]
k = max(2, min(num_fleets, len(colors)))
active_colors = colors[:k]
result: Dict[int, str] = {}
for idx, ent in enumerate(entries):
row_num = idx // k
col_num = idx % k
if row_num % 2 == 1:
col_num = k - 1 - col_num
result[ent["id"]] = active_colors[col_num]
return result
