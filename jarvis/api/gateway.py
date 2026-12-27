"""Auth-protected FastAPI gateway for J.A.R.V.I.S. 2.1."""

from __future__ import annotations

import base64
import binascii
import os
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from pydantic import BaseModel

from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.exceptions import LLMConnectionError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.vision.screen import analyze_image_bytes

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

app = FastAPI(title="J.A.R.V.I.S. 3.0 Gateway")
_orchestrator: JarvisOrchestrator | None = None


def get_orchestrator() -> JarvisOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = JarvisOrchestrator()
    return _orchestrator


def verify_bearer_token(authorization: str | None = Header(default=None)) -> str:
    expected = os.environ.get("JARVIS_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="JARVIS_API_TOKEN is not configured on the server",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    if token != expected:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return token


class ChatRequest(BaseModel):
    text: str
    session_id: str = "web-default"


class VisionRequest(BaseModel):
    image_base64: str
    question: str = "Describe this photo or document clearly and read any important text."


@app.post("/api/v1/vision/analyze")
def vision_analyze(req: VisionRequest, _token: str = Depends(verify_bearer_token)):
    raw_b64 = req.image_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        image_bytes = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid base64 image data") from exc
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image is empty or exceeds 10 MB limit")

    cfg = get_orchestrator().config
    try:
        reply = analyze_image_bytes(
            image_bytes,
            question=req.question.strip() or "Describe this image.",
            model=cfg.ollama_vision_model,
            ollama_host=cfg.ollama_host,
        )
    except LLMConnectionError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Vision model '{cfg.ollama_vision_model}' unavailable: {exc}",
        ) from exc
    return {"reply": reply, "model": cfg.ollama_vision_model}


@app.get("/", response_class=HTMLResponse)
def root():
    return HTML_PAGE


@app.get("/api/v1/info")
def info():
    return {
        "service": "J.A.R.V.I.S. 3.0 API Gateway",
        "health": "/health",
        "chat": "/api/v1/chat",
        "ask_stream": "/api/v1/ask_stream",
    }


@app.get("/favicon.ico")
def favicon():
    root = Path(__file__).resolve().parents[2]
    for candidate in (root / "design" / "jarvis_logo.svg", root / "assets" / "brand" / "jarvis_icon.svg"):
        if candidate.exists():
            return FileResponse(candidate, media_type="image/svg+xml")
    return Response(status_code=204)


@app.get("/logo.svg")
def logo_svg():
    return favicon()


@app.get("/api/v1/system/metrics")
def system_metrics(_token: str = Depends(verify_bearer_token)):
    from jarvis.tools.system import get_system_metrics

    orch = get_orchestrator()
    m = get_system_metrics()
    m["model"] = orch.config.ollama_model
    m["vision_model"] = orch.config.ollama_vision_model
    return m


@app.get("/api/v1/productivity")
def productivity(_token: str = Depends(verify_bearer_token)):
    orch = get_orchestrator()
    return {
        "reminders": orch.memory.list_reminders(),
        "todos": orch.memory.list_todos(),
    }


@app.get("/api/v1/notes")
def list_notes(_token: str = Depends(verify_bearer_token)):
    orch = get_orchestrator()
    return {"notes": orch.memory.get_notes(limit=20)}


@app.get("/api/v1/files")
def list_files(q: str = "", _token: str = Depends(verify_bearer_token)):
    from jarvis.tools.file_finder import default_search_roots, find_safe_files

    orch = get_orchestrator()
    roots = default_search_roots(orch.config.docs_dir)
    if q.strip():
        matches = find_safe_files(q.strip(), roots, limit=20)
    else:
        matches = []
        for root in roots:
            if not root.exists():
                continue
            for p in sorted(root.iterdir()):
                if p.is_file() and p.suffix.lower() in {".pdf", ".docx", ".pptx", ".txt", ".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
                    matches.append(p.resolve())
                    if len(matches) >= 20:
                        break
    return {"files": [{"name": p.name, "folder": p.parent.name, "path": str(p)} for p in matches[:20]]}


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.1.0-alpha"}


@app.post("/api/v1/chat")
def chat(req: ChatRequest, _token: str = Depends(verify_bearer_token)):
    orch = get_orchestrator()
    res = orch.handle_text(req.text, session_id=req.session_id)
    return {"reply": res.text, "lang": res.lang, "intent": res.intent.value, "model": res.model}


@app.post("/api/v1/ask_stream")
def ask_stream(req: ChatRequest, _token: str = Depends(verify_bearer_token)):
    orch = get_orchestrator()
    return StreamingResponse(
        orch.stream_text(req.text, session_id=req.session_id),
        media_type="text/plain",
    )
