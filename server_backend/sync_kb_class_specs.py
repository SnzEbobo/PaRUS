import json, re
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RULES_DIRS = [BASE_DIR / "rules_base", BASE_DIR.parent / "rules_base"]

RC_DEFAULTS = {
    "df-65": {"hull_mass_kg": 1.2, "crew_mass_kg": 0.0, "righting_arm_m": 0.28, "sail_area_m2": 0.22, "has_forestay": True, "target_fs_kg": 1.5, "rc_model": True},
    "f5-10": {"hull_mass_kg": 4.0, "crew_mass_kg": 0.0, "righting_arm_m": 0.55, "sail_area_m2": 0.65, "has_forestay": True, "target_fs_kg": 3.0, "rc_model": True},
    "f5-65": {"hull_mass_kg": 1.25, "crew_mass_kg": 0.0, "righting_arm_m": 0.30, "sail_area_m2": 0.23, "has_forestay": True, "target_fs_kg": 1.6, "rc_model": True},
    "f5-e": {"hull_mass_kg": 3.5, "crew_mass_kg": 0.0, "righting_arm_m": 0.50, "sail_area_m2": 0.55, "has_forestay": True, "target_fs_kg": 2.6, "rc_model": True},
    "f5-m": {"hull_mass_kg": 5.0, "crew_mass_kg": 0.0, "righting_arm_m": 0.65, "sail_area_m2": 0.52, "has_forestay": True, "target_fs_kg": 3.2, "rc_model": True},
    "mm": {"hull_mass_kg": 0.86, "crew_mass_kg": 0.0, "righting_arm_m": 0.16, "sail_area_m2": 0.14, "has_forestay": True, "target_fs_kg": 1.0, "rc_model": True},
}

def _extract_metrics(text: str, key: str) -> dict:
    item = dict(RC_DEFAULTS.get(key, {}))
    m_wt = re.search(r"(?:weight|mass|масса|вес)[^\d]{0,20}(\d+(?:[.,]\d+)?)\s*(g|г|kg|кг)", text, re.I)
    if m_wt:
        val = float(m_wt.group(1).replace(",", "."))
        item["hull_mass_kg"] = round(val / 1000.0 if m_wt.group(2).lower() in ("g", "г") and val > 50 else val, 3)
    m_sa = re.search(r"(?:sail\s*area|площад[ьи]\s*парус)[^\d]{0,20}(\d+(?:[.,]\d+)?)\s*(m2|м2|dm2|дм2|cm2|см2)?", text, re.I)
    if m_sa:
        val = float(m_sa.group(1).replace(",", "."))
        unit = (m_sa.group(2) or "").lower()
        if unit in ("cm2", "см2"):
            val = val / 10000.0
        elif unit in ("dm2", "дм2"):
            val = val / 100.0
        item["sail_area_m2"] = round(val, 4)
    return item

def sync_class_specs_from_kb() -> int:
    rdir = next((d for d in RULES_DIRS if d.is_dir()), BASE_DIR / "rules_base")
    rdir.mkdir(parents=True, exist_ok=True)
    sp = rdir / "class_specs_v5.json"
    data = json.loads(sp.read_text(encoding="utf-8-sig")) if sp.is_file() else {}
    tbl = data.setdefault("rig_physics_defaults", {})
    added = 0
    for jf in sorted(rdir.glob("*.json")):
        if jf.name == "class_specs_v5.json":
            continue
        doc = json.loads(jf.read_text(encoding="utf-8-sig"))
        if not isinstance(doc, dict):
            continue
        blob = " ".join(str(p.get("text") or "") for p in (doc.get("full_pages_content") or []))
        if isinstance(doc.get("rig_physics_defaults"), dict):
            for k, v in doc["rig_physics_defaults"].items():
                tbl.setdefault(str(k).lower(), v)
                added += 1
        stem_low = jf.stem.lower()
        for rc_key in RC_DEFAULTS:
            if rc_key in stem_low or re.search(rf"\b{re.escape(rc_key)}\b", blob, re.I):
                entry = _extract_metrics(blob, rc_key)
                entry["guide_file"] = jf.name
                entry["sources_hint"] = doc.get("doc_title") or jf.name
                tbl[rc_key] = entry
                added += 1
    sp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return added

if __name__ == "__main__":
    print("SYNCED CLASS ENTRIES:", sync_class_specs_from_kb())
