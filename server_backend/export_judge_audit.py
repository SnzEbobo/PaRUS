import json
import re
from pathlib import Path
import database

JUDGE_FILES = [
    "v5_secretary_vfps.js",
    "v5_measurer.js",
    "v5_docs_hub.js",
    "v5_su_panel.js",
    "v5_form_editor.js",
    "v5_mark_layer_ui.js",
    "v5_workspace.js",
    "v5_compliance.py",
    "scoring_engine.py",
    "v5_mark_layer_api.py",
]

btn_re = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.I | re.S)
api_re = re.compile(r"/api/[a-zA-Z0-9_./{}$:-]+")

out_lines = []
summary = {}

for fn in JUDGE_FILES:
    p = Path(fn)
    if not p.exists():
        summary[fn] = "MISSING"
        continue
    txt = p.read_text(encoding="utf-8-sig", errors="replace")
    btns = []
    for m in btn_re.finditer(txt):
        attrs = re.sub(r"\s+", " ", m.group(1)).strip()
        label = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(2))).strip()
        line_no = txt.count("\n", 0, m.start()) + 1
        btns.append(f"  L{line_no}: [{label[:60]}] | {attrs[:120]}")
    apis = sorted(set(api_re.findall(txt)))
    summary[fn] = {"lines": txt.count("\n") + 1, "buttons": len(btns), "apis": len(apis)}
    out_lines.append(f"\n==================== {fn} (lines={txt.count(chr(10))+1}, btns={len(btns)}, apis={len(apis)}) ====================")
    out_lines.append("BUTTONS:")
    out_lines.extend(btns if btns else ["  (no static <button> tags)"])
    out_lines.append("API ENDPOINTS:")
    out_lines.extend(f"  {a}" for a in apis)

conn = database.get_db()
mark_rows = conn.execute(
    "SELECT regatta_id, mark_code, COUNT(*) AS cnt FROM regatta_course_marks GROUP BY regatta_id, mark_code ORDER BY regatta_id, mark_code"
).fetchall()
conn.close()
dup_marks = [dict(r) for r in mark_rows if r["cnt"] > 1]

out_lines.append("\n==================== COURSE MARKS DUPLICATES ====================")
out_lines.append(json.dumps(dup_marks, ensure_ascii=False, indent=2))

Path("logs").mkdir(exist_ok=True)
bundle_path = Path("logs") / "judge_full_audit_bundle.txt"
bundle_path.write_text("\n".join(out_lines), encoding="utf-8")

print("SUMMARY:", json.dumps(summary, ensure_ascii=False))
print("DUPLICATE COURSE MARKS:", len(dup_marks))
print("BUNDLE SAVED:", bundle_path, f"({bundle_path.stat().st_size} bytes)")