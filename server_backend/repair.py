with open("server.py", "r", encoding="utf-8") as f:
    srv = f.read()

srv = srv.replace('@app.get("/api/regattas/list")', '@app.get("/api/all_regattas")')
with open("server.py", "w", encoding="utf-8") as f:
    f.write(srv)

with open("app.js", "r", encoding="utf-8") as f:
    js = f.read()

js = js.replace('"/api/regattas/list"', '"/api/all_regattas"')
with open("app.js", "w", encoding="utf-8") as f:
    f.write(js)

print("OFFICE_ROUTE_FIXED_OK")