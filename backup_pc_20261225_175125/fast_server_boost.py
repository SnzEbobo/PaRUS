import os
import py_compile

def apply_boost():
    # 1. Ускорение database.py (WAL + 128MB mmap + 32MB RAM cache при каждом get_db)
    db_src = open("database.py", encoding="utf-8").read()
    if "mmap_size" not in db_src and "conn.row_factory = sqlite3.Row" in db_src:
        pragma_block = (
            "conn.row_factory = sqlite3.Row\n"
            "    conn.execute(\"PRAGMA journal_mode=WAL;\")\n"
            "    conn.execute(\"PRAGMA synchronous=NORMAL;\")\n"
            "    conn.execute(\"PRAGMA cache_size=-32000;\")\n"
            "    conn.execute(\"PRAGMA temp_store=MEMORY;\")\n"
            "    conn.execute(\"PRAGMA mmap_size=134217728;\")"
        )
        db_src = db_src.replace("conn.row_factory = sqlite3.Row", pragma_block, 1)
        open("database.py", "w", encoding="utf-8").write(db_src)
        print("[BOOST] database.py ускорен (WAL + 128MB MMAP + RAM Cache)")

    # 2. GZip-сжатие + подключение роутера Слесарки в server.py
    srv = open("server.py", encoding="utf-8").read()
    if "GZipMiddleware" not in srv and "app = FastAPI(" in srv:
        srv = "from fastapi.middleware.gzip import GZipMiddleware\n" + srv
        srv = srv.replace(
            "app = FastAPI(",
            "app = FastAPI("
        )
        idx = srv.find("app.add_middleware(")
        if idx != -1:
            srv = srv[:idx] + "app.add_middleware(GZipMiddleware, minimum_size=512)\n" + srv[idx:]
        print("[BOOST] Включено GZip-сжатие сетевых пакетов в server.py")

    if "admin_tools_router" not in srv and os.path.exists("v5_admin_tools_api.py"):
        if "app.include_router(math_router)" in srv:
            srv = srv.replace(
                "app.include_router(math_router)",
                "app.include_router(math_router)\nfrom v5_admin_tools_api import admin_tools_router\napp.include_router(admin_tools_router)"
            )
            print("[OK] Роутер Слесарки подключён в server.py")

    open("server.py", "w", encoding="utf-8").write(srv)
    py_compile.compile("database.py", doraise=True)
    py_compile.compile("server.py", doraise=True)
    print("[READY] Все ускорения применены и проверены компилятором!")

if __name__ == "__main__":
    apply_boost()