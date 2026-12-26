import os, re, json, shutil
from datetime import datetime
from fastapi import APIRouter, UploadFile, File, Form
from database import get_db

ml_router = APIRouter(prefix="/api/v5", tags=["MarkLayerAndDocs"])
DOCS_STORE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "regatta_docs"))
EXPORT_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "Results_All_Regata"))
os.makedirs(DOCS_STORE_DIR, exist_ok=True)
os.makedirs(EXPORT_ROOT_DIR, exist_ok=True)

@ml_router.get("/course/marks/{regatta_id}")
async def get_course_marks_and_sequences(regatta_id: int):
    conn = get_db()
    marks = [dict(r) for r in conn.execute("SELECT * FROM regatta_course_marks WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall()]
    seqs = [dict(r) for r in conn.execute("SELECT * FROM regatta_class_courses WHERE regatta_id = ? ORDER BY id", (regatta_id,)).fetchall()]
    dirs = [dict(r) for r in conn.execute("SELECT * FROM regatta_directives WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    docs = [dict(r) for r in conn.execute("SELECT * FROM regatta_uploaded_docs WHERE regatta_id = ? ORDER BY id DESC", (regatta_id,)).fetchall()]
    conn.close()
    return {"marks": marks, "class_courses": seqs, "directives": dirs, "uploaded_docs": docs}

@ml_router.post("/course/marks/{regatta_id}")
async def save_course_marks_and_sequences(regatta_id: int, payload: dict):
    conn = get_db()
    if "marks" in payload:
        conn.execute("DELETE FROM regatta_course_marks WHERE regatta_id = ?", (regatta_id,))
        for m in (payload.get("marks") or ()):
            conn.execute(
                "INSERT INTO regatta_course_marks (regatta_id, mark_code, mark_color, mark_size, mark_shape, notes) VALUES (?, ?, ?, ?, ?, ?)",
                (regatta_id, str(m.get("mark_code") or ""), str(m.get("mark_color") or "Оранжевый"), str(m.get("mark_size") or "Большой 1.8м"), str(m.get("mark_shape") or "Цилиндр"), str(m.get("notes") or ""))
            )
    if "class_courses" in payload:
        conn.execute("DELETE FROM regatta_class_courses WHERE regatta_id = ?", (regatta_id,))
        now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
        for s in (payload.get("class_courses") or ()):
            conn.execute(
                "INSERT INTO regatta_class_courses (regatta_id, class_group, course_code, mark_sequence, updated_by, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (regatta_id, str(s.get("class_group") or "Все классы"), str(s.get("course_code") or "LA2"), str(s.get("mark_sequence") or "Старт - 1(лев) - 1а(лев) - 2s/2p(ворота) - 1(лев) - Финиш"), str(s.get("updated_by") or "Главный судья"), now_s)
            )
    conn.commit()
    conn.close()
    return {"ok": True}

@ml_router.post("/docs/directive/{regatta_id}")
async def create_gk_directive(regatta_id: int, payload: dict):
    conn = get_db()
    now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
    dnum = str(payload.get("directive_num") or f"Р-{datetime.now().strftime('%H%M')}")
    title = str(payload.get("title") or "Распоряжение ГК об изменении Гоночной инструкции (Пр. 90.2(c) ППГ-25)")
    rref = str(payload.get("rule_ref") or "Пр. 90.2(c) ППГ-25, п. 7-8 ГИ")
    body = str(payload.get("body_text") or "")
    author = str(payload.get("issued_by") or "Главный судья ССВК")
    conn.execute(
        "INSERT INTO regatta_directives (regatta_id, directive_num, title, rule_ref, body_text, issued_by, issued_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (regatta_id, dnum, title, rref, body, author, now_s)
    )
    conn.commit()
    conn.close()
    return {"ok": True, "directive_num": dnum, "issued_at": now_s}

@ml_router.post("/docs/upload/{regatta_id}")
async def upload_regatta_official_doc(regatta_id: int, doc_type: str = Form("ГИ"), file: UploadFile = File(...)):
    safe_name = re.sub(r'[^A-Za-z0-9А-Яа-я._-]', '_', file.filename or "doc.pdf")
    sub_dir = os.path.join(DOCS_STORE_DIR, f"regatta_{regatta_id}")
    os.makedirs(sub_dir, exist_ok=True)
    dest = os.path.join(sub_dir, f"{doc_type}_{safe_name}")
    raw = await file.read()
    with open(dest, "wb") as f:
        f.write(raw)
    conn = get_db()
    now_s = datetime.now().strftime("%d.%m.%Y %H:%M")
    conn.execute("INSERT INTO regatta_uploaded_docs (regatta_id, doc_type, file_name, saved_path, uploaded_at) VALUES (?, ?, ?, ?, ?)", (regatta_id, doc_type, safe_name, dest, now_s))
    conn.commit()
    conn.close()
    return {"ok": True, "file_name": safe_name, "saved_path": dest}

@ml_router.post("/regattas/export_all_folder/{regatta_id}")
async def export_all_regatta_docs_to_folder(regatta_id: int):
    from v5_rules_export_ext import build_full_regatta_package
    return build_full_regatta_package(regatta_id, get_db, EXPORT_ROOT_DIR)
