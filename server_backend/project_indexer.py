
def _atomic_json_dump(path, obj, indent=2):
    import json as _j, os as _o
    _o.makedirs(_o.path.dirname(_o.path.abspath(path)), exist_ok=True)
    _tmp = str(path) + '.tmp'
    with open(_tmp, 'w', encoding='utf-8') as _f:
        _j.dump(obj, _f, ensure_ascii=False, indent=indent)
    _o.replace(_tmp, path)

import os
import ast
import re
import json
from datetime import datetime

ROOT_DIR = r"C:\PaRUS_Clean\server_backend"
RULES_DIR = r"C:\PaRUS_Clean\rules_base"

def run_full_project_index() -> dict:
    py_files, js_files, html_files, css_files = [], [], [], []
    api_routes = []
    ui_buttons = []
    doc_links = []
    syntax_errors = []

    for fn in sorted(os.listdir(ROOT_DIR)):
        fp = os.path.join(ROOT_DIR, fn)
        if not os.path.isfile(fp) or fn.startswith("_"):
            continue
        size_kb = round(os.path.getsize(fp) / 1024.0, 1)
        if fn.endswith(".py"):
            src = open(fp, encoding="utf-8", errors="ignore").read()
            try:
                tree = ast.parse(src, filename=fn)
                funcs = [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
                py_files.append({"file": fn, "size_kb": size_kb, "functions_count": len(funcs), "status": "OK"})
            except SyntaxError as e:
                syntax_errors.append({"file": fn, "line": e.lineno, "msg": str(e.msg)})
                py_files.append({"file": fn, "size_kb": size_kb, "status": f"SYNTAX_ERROR:{e.lineno}"})
            for i, line in enumerate(src.splitlines(), start=1):
                m = re.search(r'@(?:app|router|ml_router|math_router)\.(get|post|put|patch|delete)\([\'"]([^\'"]+)[\'"]', line)
                if m:
                    api_routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": fn, "line": i})
        elif fn.endswith(".js"):
            src = open(fp, encoding="utf-8", errors="ignore").read()
            js_files.append({"file": fn, "size_kb": size_kb, "lines": len(src.splitlines())})
            for m in re.finditer(r'fetch\([\'"`]([^\'"`]+)[\'"`]', src):
                doc_links.append({"type": "JS_FETCH", "target": m.group(1), "file": fn})
        elif fn.endswith(".html"):
            src = open(fp, encoding="utf-8", errors="ignore").read()
            html_files.append({"file": fn, "size_kb": size_kb})
            for m in re.finditer(r'<button[^>]*id=[\'"]([^\'"]+)[\'"][^>]*>(.*?)</button>', src, re.S):
                lbl = re.sub(r'<[^>]+>', '', m.group(2)).strip()
                ui_buttons.append({"id": m.group(1), "label": lbl[:60], "file": fn})
            for m in re.finditer(r'(?:href|src)=[\'"]([^\'"]+)[\'"]', src):
                doc_links.append({"type": "HTML_REF", "target": m.group(1), "file": fn})
        elif fn.endswith(".css"):
            css_files.append({"file": fn, "size_kb": size_kb})

    rules_docs = []
    if os.path.isdir(RULES_DIR):
        for fn in sorted(os.listdir(RULES_DIR)):
            if fn.endswith(".json"):
                fp = os.path.join(RULES_DIR, fn)
                try:
                    jd = json.load(open(fp, encoding="utf-8"))
                    rules_docs.append({"file": fn, "title": jd.get("doc_title", fn), "pages": jd.get("total_pages", 0), "status": "OK"})
                except Exception as ex:
                    rules_docs.append({"file": fn, "status": f"ERR:{ex}"})

    # Проверка целостности локальных ссылок HTML (script/link)
    broken_refs = []
    for ref in doc_links:
        if ref["type"] == "HTML_REF":
            t = ref["target"].split("?")[0].lstrip("/")
            if t and not t.startswith("http") and not t.startswith("#") and not t.startswith("data:"):
                if not os.path.exists(os.path.join(ROOT_DIR, t)):
                    broken_refs.append(ref)

    report = {
        "indexed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "summary": {
            "py_files": len(py_files),
            "js_files": len(js_files),
            "html_files": len(html_files),
            "css_files": len(css_files),
            "api_routes": len(api_routes),
            "ui_buttons": len(ui_buttons),
            "rules_docs": len(rules_docs),
            "syntax_errors": len(syntax_errors),
            "broken_refs": len(broken_refs),
        },
        "syntax_errors": syntax_errors,
        "broken_refs": broken_refs,
        "py_files": py_files,
        "js_files": js_files,
        "html_files": html_files,
        "api_routes": api_routes,
        "ui_buttons": ui_buttons,
        "rules_docs": rules_docs,
    }
    out_path = os.path.join(ROOT_DIR, "project_index.json")
    _atomic_json_dump(out_path, report, indent=2)
    return report

if __name__ == "__main__":
    rep = run_full_project_index()
    print("=== ИНДЕКСАЦИЯ ПРОЕКТА ЗАВЕРШЕНА ===")
    print(json.dumps(rep["summary"], ensure_ascii=False, indent=2))
    if rep["syntax_errors"]:
        print("ОШИБКИ СИНТАКСИСА:", rep["syntax_errors"])
    if rep["broken_refs"]:
        print("БИТЫЕ ССЫЛКИ:", rep["broken_refs"])