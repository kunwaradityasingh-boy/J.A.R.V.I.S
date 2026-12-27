"""Auth-protected FastAPI gateway for J.A.R.V.I.S. 2.1."""

from __future__ import annotations

import os
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from pydantic import BaseModel

from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.orchestrator import JarvisOrchestrator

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
    icon_path = Path(__file__).resolve().parents[2] / "assets" / "brand" / "jarvis_icon.svg"
    if icon_path.exists():
        return FileResponse(icon_path, media_type="image/svg+xml")
    return Response(status_code=204)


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
