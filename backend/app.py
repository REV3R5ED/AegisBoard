"""AegisBoard — unified web UI for the 8 DFIR specialist engines.

Run:  uvicorn backend.app:app --host 127.0.0.1 --port 8077
Then: http://127.0.0.1:8077
"""

from __future__ import annotations

import json
import time
from collections import deque
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import UploadFile

from . import registry, runner

ROOT = Path(__file__).resolve().parent.parent

app = FastAPI(title="AegisBoard", version="1.0.0")

# Allow the Vercel-hosted frontend to call this API from any *.vercel.app origin.
# (Local dev serves the frontend from this same backend, so it needs no CORS.)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_methods=["*"],
    allow_headers=["*"],
)

# Recent tool executions (in-memory, newest first, capped).
HISTORY: deque[dict] = deque(maxlen=50)

# Max bytes accepted for a single uploaded file (25 MB, same as PhishScope's
# message cap). Enforced with a chunked read so an oversized file is rejected
# before its full contents are buffered in memory.
MAX_UPLOAD_BYTES = 25 * 1024 * 1024


class UploadTooLargeError(Exception):
    """Raised when a single uploaded file exceeds MAX_UPLOAD_BYTES."""


async def _read_upload_capped(upload: UploadFile) -> bytes:
    total = 0
    chunks: list[bytes] = []
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            limit_text = (
                f"{MAX_UPLOAD_BYTES // (1024 * 1024)} MB"
                if MAX_UPLOAD_BYTES >= 1024 * 1024
                else f"{MAX_UPLOAD_BYTES} bytes"
            )
            msg = f"upload exceeds the {limit_text} per-file limit"
            raise UploadTooLargeError(msg)
        chunks.append(chunk)
    return b"".join(chunks)


@app.get("/api/tools")
def api_tools():
    return {"tools": registry.public_registry()}


@app.get("/api/status")
def api_status():
    statuses = {}
    for t in registry.TOOLS:
        statuses[t["id"]] = runner.probe(t["binary"])
    return {"tools": statuses}


@app.get("/api/history")
def api_history():
    return {"runs": list(HISTORY)}


@app.post("/api/run")
async def api_run(
    request: Request,
    tool: str = Form(...),
    action: str = Form(...),
    payload: str = Form("{}"),
):
    tool_def = registry.get_tool(tool)
    action_def = registry.get_action(tool, action) if tool_def else None
    if not tool_def or not action_def:
        return JSONResponse({"ok": False, "error": "unknown tool/action"}, status_code=404)
    try:
        fields = json.loads(payload)
    except Exception:
        fields = {}
    # Files arrive under their field name (e.g. "eml", "image") — that name
    # is the key the runner's argv templates ({eml}, {image}, ...) expect.
    # The old `files: list[UploadFile]` param only bound parts named
    # "files", so the frontend's uploads never arrived, and `f.name`
    # crashed with AttributeError (UploadFile has no `.name`) on any
    # upload that did arrive. Read the raw form instead: it keeps every
    # file part keyed by its field name. NOTE: the form parser produces
    # `starlette.datastructures.UploadFile`, NOT `fastapi.UploadFile`
    # (FastAPI 0.165 defines its own separate class) — hence the
    # starlette import above; isinstance against fastapi's class is
    # always False here.
    uploads: dict[str, tuple[str, bytes]] = {}
    try:
        form = await request.form()
        for field_name, value in form.multi_items():
            if isinstance(value, UploadFile):
                uploads[field_name] = (
                    value.filename or "upload",
                    await _read_upload_capped(value),
                )
    except UploadTooLargeError as exc:
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=413)
    result = runner.execute(tool_def, action_def, fields, uploads)
    HISTORY.appendleft({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "tool": tool,
        "tool_name": tool_def["name"],
        "action": action_def["label"],
        "ok": result.get("ok", False),
        "exit_code": result.get("exit_code"),
        "duration_ms": result.get("duration_ms"),
    })
    return JSONResponse(result)


# --- frontend ---
app.mount("/js", StaticFiles(directory=ROOT / "frontend" / "js"), name="js")
app.mount("/css", StaticFiles(directory=ROOT / "frontend" / "css"), name="css")


@app.get("/")
def index():
    return FileResponse(ROOT / "frontend" / "index.html")
