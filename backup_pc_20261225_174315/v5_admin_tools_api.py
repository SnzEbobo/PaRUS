import os
from fastapi import APIRouter
import sailing_math_engine as sm
try:
    from project_indexer import run_full_project_index
except ImportError:
    from project_index import run_full_project_index

admin_tools_router = APIRouter(prefix="/api/v5/admin", tags=["AdminTools"])

@admin_tools_router.post("/run_tool/{tool_id}")
async def api_run_admin_tool(tool_id: str):
    if tool_id == "run_indexer":
        return run_full_project_index()
    if tool_id == "audit_35_rules":
        rep = run_full_project_index()
        return {"ok": True, "total_docs": len(rep["rules_docs"]), "docs": rep["rules_docs"]}
    if tool_id == "run_qa_math":
        from full_qa_suite import test_math_accuracy
        return test_math_accuracy()
    if tool_id == "run_qa_load50":
        from full_qa_suite import run_ws_load_test
        return await run_ws_load_test(boats_count=50, duration_sec=60)
    if tool_id == "audit_ui_links":
        from full_qa_suite import audit_ui_and_docs_links
        return audit_ui_and_docs_links()
    return {"ok": False, "error": "Неизвестный инструмент"}