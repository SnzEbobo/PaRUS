import asyncio
import json
import re
import urllib.error
import urllib.request
from pathlib import Path

BASE_URL = "http://100.101.231.50" + ":8000"
SKIP_DIRS = {"venv", "backups", "node_modules", "__pycache__", ".git"}

def iter_frontend_files():
    for ext in ("*.html", "*.js"):
        for f in sorted(Path(".").rglob(ext)):
            if not (set(f.parts) & SKIP_DIRS):
                yield f

def scan_buttons_and_api_calls():
    buttons = []
    api_refs = set()
    btn_re = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.I | re.S)
    attr_re = re.compile(r"""(\w[\w-]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
    api_re = re.compile(r"""["'`](/api/[a-zA-Z0-9_./{}$:-]+)["'`]""")

    for f in iter_frontend_files():
        txt = f.read_text(encoding="utf-8-sig", errors="replace")
        for m in api_re.finditer(txt):
            api_refs.add((str(f), m.group(1)))
        for m in btn_re.finditer(txt):
            raw_attrs, inner = m.group(1), m.group(2)
            attrs = {}
            for am in attr_re.finditer(raw_attrs):
                attrs[am.group(1).lower()] = am.group(2) or am.group(3) or am.group(4) or ""
            label = re.sub(r"<[^>]+>", " ", inner)
            label = re.sub(r"\s+", " ", label).strip()
            line_no = txt.count("\n", 0, m.start()) + 1
            buttons.append({
                "file": str(f),
                "line": line_no,
                "id": attrs.get("id", ""),
                "class": attrs.get("class", ""),
                "onclick": attrs.get("onclick", ""),
                "style": attrs.get("style", ""),
                "label": label[:60],
            })
    return buttons, sorted(api_refs)

def check_routes_vs_frontend(api_refs):
    import server
    route_patterns = []
    for r in server.app.routes:
        if hasattr(r, "methods") and r.path.startswith("/api/"):
            rx = "^" + re.sub(r"\{[^}]+\}", r"[^/?#]+", r.path) + "$"
            route_patterns.append((tuple(sorted(r.methods)), r.path, re.compile(rx)))

    missing = []
    matched = 0
    for src_file, raw_url in api_refs:
        norm = raw_url.split("?", 1)[0]
        norm = re.sub(r"\$\{[^}]+\}", "1", norm)
        if norm.endswith("/"):
            norm = norm[:-1]
        ok = any(rx.match(norm) for _, _, rx in route_patterns)
        if ok:
            matched += 1
        else:
            missing.append({"file": src_file, "url": raw_url, "normalized": norm})
    return matched, missing, route_patterns

def http_call(method, path, payload=None):
    url = BASE_URL + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            is_html = body.lstrip().lower().startswith("<!doctype")
            return resp.status, len(body), is_html, body[:160]
    except urllib.error.HTTPError as e:
        return e.code, 0, False, e.read().decode("utf-8", errors="replace")[:160]
    except Exception as e:
        return 0, 0, False, str(e)

def run_live_scenarios():
    scenarios = [
        ("Состояние гонки и флота", "GET", "/api/race/state", None),
        ("Туннель Tailscale (status)", "GET", "/api/v5/tunnel/status", None),
        ("Туннель Tailscale (start)", "POST", "/api/v5/tunnel/start", {}),
        ("Судейка: аудит документов", "GET", "/api/v5/docs/audit/1", None),
        ("Дистанция: знаки и курсы", "GET", "/api/v5/course/marks/1", None),
        ("Слесарка: PIN-коды бригады", "GET", "/api/v5/slesarka/pins", None),
        ("Симулятор: конфиг", "GET", "/api/v5/sim/config", None),
        ("Симулятор: профили", "GET", "/api/v5/sim/profiles", None),
        ("Тренерская: состав Ebobo", "GET", "/api/v5/trener_docs/roster?coach=Ebobo", None),
        ("Тренерская: разбор группы", "GET", "/api/v5/coach/group_debrief", None),
        ("База правил: все JSON", "GET", "/api/v5/rules_base/all", None),
        ("Заявки регаты #1", "GET", "/api/v5/entries/1", None),
        ("Арбитраж ПК #1", "GET", "/api/v5/pk/arbitration/1", None),
        ("Лог OPTI 101", "GET", "/api/v5/opti101/log", None),
    ]
    results = []
    for title, method, path, payload in scenarios:
        status, size, is_html, snippet = http_call(method, path, payload)
        ok = (status == 200) and (not is_html)
        results.append({
            "scenario": title,
            "method": method,
            "path": path,
            "status": status,
            "bytes": size,
            "ok": ok,
            "sample": snippet if not ok else "",
        })
    return results

async def run_ws_scenario():
    import websockets
    uri = "ws://100.101.231.50:8000/ws/judge/audit_btn"
    async with websockets.connect(uri, open_timeout=8) as ws:
        m1 = json.loads(await asyncio.wait_for(ws.recv(), timeout=6))
        await asyncio.sleep(2.0)
        m2 = json.loads(await asyncio.wait_for(ws.recv(), timeout=6))
    b1, b2 = m1.get("boats") or {}, m2.get("boats") or {}
    moved = sum(
        1 for k in set(b1) & set(b2)
        if ((b1[k].get("telemetry") or {}).get("lat"), (b1[k].get("telemetry") or {}).get("lon"))
        != ((b2[k].get("telemetry") or {}).get("lat"), (b2[k].get("telemetry") or {}).get("lon"))
    )
    return {"boats": len(b2), "moved_in_2s": moved, "ok": len(b2) > 0 and moved > 0}

def main():
    buttons, api_refs = scan_buttons_and_api_calls()
    matched, missing_api, _ = check_routes_vs_frontend(api_refs)
    no_handler = [b for b in buttons if not b["onclick"] and not b["id"]]
    scenarios = run_live_scenarios()
    try:
        ws_res = asyncio.run(run_ws_scenario())
    except Exception as e:
        ws_res = {"boats": 0, "moved_in_2s": 0, "ok": False, "error": str(e)}

    report = {
        "buttons_total": len(buttons),
        "buttons_without_id_or_onclick": no_handler[:40],
        "api_refs_matched": matched,
        "api_refs_missing": missing_api,
        "scenarios": scenarios,
        "ws": ws_res,
        "sample_buttons": buttons[:80],
    }
    out_path = Path("logs") / "buttons_scenarios_report.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    passed = sum(1 for s in scenarios if s["ok"])
    print(f"BUTTONS FOUND: {len(buttons)} | NO id/onclick: {len(no_handler)}")
    print(f"API CALLS IN UI: matched={matched} | missing_on_backend={len(missing_api)}")
    for m in missing_api[:15]:
        print(f"  MISSING API: {m['file']} -> {m['url']}")
    print(f"SCENARIOS PASSED: {passed}/{len(scenarios)}")
    for s in scenarios:
        flag = "OK " if s["ok"] else "ERR"
        print(f"  [{flag}] {s['status']} {s['method']} {s['path']} ({s['bytes']} B) — {s['scenario']}")
    print(f"WS TELEMETRY: {ws_res}")
    print(f"FULL REPORT SAVED: {out_path}")

if __name__ == "__main__":
    main()
