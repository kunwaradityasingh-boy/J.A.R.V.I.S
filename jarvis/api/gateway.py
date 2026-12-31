"""Auth-protected FastAPI gateway for J.A.R.V.I.S. 2.1."""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from pathlib import Path
from fastapi import Cookie, Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel

from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.exceptions import LLMConnectionError
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis.security.auth import RateLimiter
from jarvis.security.secrets import get_secret
from jarvis.vision.screen import analyze_image_bytes

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
_EXCHANGE_TTL_SEC = 60.0
_SESSION_COOKIE_NAME = "jarvis_session"
_exchange_codes: dict[str, tuple[str, float]] = {}
_session_cookies: dict[str, tuple[str, float]] = {}
_auth_lock = threading.Lock()

app = FastAPI(title="J.A.R.V.I.S. 3.1 Gateway")


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(self), microphone=(self), geolocation=()"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


_SESSION_SAFE_RE = re.compile(r"[^a-zA-Z0-9_-]")
_orchestrator: JarvisOrchestrator | None = None
_rate_limiter = RateLimiter(
    max_requests=int(os.environ.get("JARVIS_API_RATE_LIMIT", "60")),
    window_sec=60.0,
)
_max_concurrent = max(1, int(os.environ.get("JARVIS_MAX_CONCURRENT_REQUESTS", "8")))
_concurrency_sem = threading.BoundedSemaphore(_max_concurrent)


def _load_token_map() -> dict[str, str]:
    """Return {token: user_id} from JARVIS_API_TOKEN and optional JARVIS_MULTI_USER_TOKENS."""
    mapping: dict[str, str] = {}
    multi = os.environ.get("JARVIS_MULTI_USER_TOKENS", "").strip()
    if multi:
        for entry in multi.split(","):
            if ":" in entry:
                user_id, tok = entry.split(":", 1)
                if user_id.strip() and tok.strip():
                    mapping[tok.strip()] = user_id.strip()
    owner_tok = get_secret("JARVIS_API_TOKEN", "")
    if owner_tok:
        mapping[owner_tok] = "owner"
    return mapping


def issue_exchange_code(user_id: str) -> str:
    """Create a short-lived, single-use code redeemable for an HttpOnly session cookie."""
    code = secrets.token_urlsafe(24)
    with _auth_lock:
        _exchange_codes[code] = (user_id, time.time() + _EXCHANGE_TTL_SEC)
    return code


def _hash_session_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def verify_bearer_token(
    request: Request,
    authorization: str | None = Header(default=None),
    jarvis_session: str | None = Cookie(default=None),
) -> str:
    token_map = _load_token_map()
    if not token_map:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="JARVIS_API_TOKEN is not configured on the server",
        )
    user_id: str | None = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        for candidate_tok, candidate_uid in token_map.items():
            if hmac.compare_digest(token, candidate_tok):
                user_id = candidate_uid
    elif jarvis_session:
        # CSRF check on cookie-authenticated state-changing requests
        if request.method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            xrw = (request.headers.get("x-requested-with") or "").strip().lower()
            origin = (request.headers.get("origin") or "").strip().rstrip("/")
            expected_origin = f"{request.url.scheme}://{request.url.netloc}".rstrip("/")
            if xrw != "jarvis" and origin != expected_origin:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="CSRF protection: missing X-Requested-With: JARVIS or same-origin header.",
                )
        token_hash = _hash_session_token(jarvis_session)
        user_id = get_orchestrator().memory.lookup_session(token_hash, time.time())
        if user_id is None:
            now = time.time()
            with _auth_lock:
                entry = _session_cookies.get(jarvis_session)
                if entry and entry[1] >= now:
                    user_id = entry[0]
                elif entry:
                    _session_cookies.pop(jarvis_session, None)
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing Bearer token")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if not _rate_limiter.allow(f"api:{user_id}"):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment.",
        )
    return user_id


def _scope_session(user_id: str, session_id: str) -> str:
    clean = _SESSION_SAFE_RE.sub("", (session_id or "web-default").strip())[:64] or "web-default"
    if user_id == "owner":
        return clean
    return f"{user_id}:{clean}"


def get_orchestrator() -> JarvisOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = JarvisOrchestrator()
    return _orchestrator


def _require_owner(user_id: str = Depends(verify_bearer_token)) -> str:
    if user_id != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner token required for host PC data.",
        )
    return user_id


class ChatRequest(BaseModel):
    text: str
    session_id: str = "web-default"


class VisionRequest(BaseModel):
    image_base64: str
    question: str = "Describe this photo or document clearly and read any important text."


@app.post("/api/v1/vision/analyze")
def vision_analyze(req: VisionRequest, _user: str = Depends(verify_bearer_token)):
    raw_b64 = req.image_base64.strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    try:
        image_bytes = base64.b64decode(raw_b64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid base64 image data") from exc
    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Image is empty or exceeds 10 MB limit")

    if not _concurrency_sem.acquire(timeout=2.0):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server is busy handling other requests. Please retry shortly.",
        )
    try:
        cfg = get_orchestrator().config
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
    finally:
        _concurrency_sem.release()
    return {"reply": reply, "model": cfg.ollama_vision_model}


@app.get("/", response_class=HTMLResponse)
def root():
    return HTML_PAGE


@app.get("/api/v1/info")
def info():
    return {
        "service": "J.A.R.V.I.S. 3.1 API Gateway",
        "health": "/health",
        "chat": "/api/v1/chat",
        "ask_stream": "/api/v1/ask_stream",
        "max_concurrent_requests": _max_concurrent,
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
def system_metrics(_user: str = Depends(_require_owner)):
    from jarvis.tools.system import get_system_metrics

    orch = get_orchestrator()
    m = get_system_metrics()
    m["model"] = orch.config.ollama_model
    m["vision_model"] = orch.config.ollama_vision_model
    return m


@app.get("/api/v1/productivity")
def productivity(_user: str = Depends(_require_owner)):
    orch = get_orchestrator()
    return {
        "reminders": orch.memory.list_reminders(),
        "todos": orch.memory.list_todos(),
    }


class FeedbackRequest(BaseModel):
    session_id: str = "web-default"
    reply_text: str
    rating: int
    note: str = ""


@app.post("/api/v1/feedback")
def submit_feedback(req: FeedbackRequest, user_id: str = Depends(verify_bearer_token)):
    orch = get_orchestrator()
    scoped_sid = _scope_session(user_id, req.session_id)
    fid = orch.memory.save_feedback(scoped_sid, req.reply_text, req.rating, req.note, owner_id=user_id)
    return {"id": fid, "summary": orch.memory.get_feedback_summary(owner_id=user_id)}


@app.get("/api/v1/notes")
def list_notes(_user: str = Depends(_require_owner)):
    orch = get_orchestrator()
    return {"notes": orch.memory.get_notes(limit=20)}


@app.get("/api/v1/files")
def list_files(q: str = "", _user: str = Depends(_require_owner)):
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


@app.get("/api/v1/audit/verify")
def verify_audit(_user: str = Depends(_require_owner)):
    ok, bad_id = get_orchestrator().memory.verify_audit_chain()
    return {"intact": ok, "tampered_row_id": bad_id}


class EmergencyStopRequest(BaseModel):
    reason: str = "owner_requested"


@app.post("/api/v1/emergency-stop")
def trigger_emergency_stop(req: EmergencyStopRequest, user_id: str = Depends(_require_owner)):
    orch = get_orchestrator()
    orch.emergency_stop.trigger(reason=req.reason, by=user_id)
    orch.memory.log_tool_execution(
        f"api:{user_id}", "emergency_stop", 3, {"reason": req.reason}, True, "triggered"
    )
    return {"triggered": True, "reason": orch.emergency_stop.reason, "by": user_id}


@app.post("/api/v1/emergency-stop/reset")
def reset_emergency_stop(user_id: str = Depends(_require_owner)):
    orch = get_orchestrator()
    orch.emergency_stop.reset()
    orch.memory.log_tool_execution(
        f"api:{user_id}", "emergency_stop_reset", 3, {}, True, "reset"
    )
    return {"triggered": False}


class MissionPlanRequest(BaseModel):
    goal: str
    steps: list[dict]


class MissionExecuteRequest(BaseModel):
    approval_id: str = ""


@app.post("/api/v1/missions")
def plan_mission(req: MissionPlanRequest, user_id: str = Depends(_require_owner)):
    orch = get_orchestrator()
    try:
        mission = orch.missions.plan(req.goal, req.steps, owner_id=user_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return mission.to_dict()


@app.get("/api/v1/missions")
def list_missions(user_id: str = Depends(_require_owner)):
    return {"missions": [m.to_dict() for m in get_orchestrator().missions.list_missions(owner_id=user_id)]}


@app.post("/api/v1/missions/{mission_id}/approve")
def approve_mission(mission_id: str, user_id: str = Depends(_require_owner)):
    try:
        approval_id = get_orchestrator().missions.approve(mission_id, owner_id=user_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return {"mission_id": mission_id, "approval_id": approval_id}


@app.post("/api/v1/missions/{mission_id}/execute")
def execute_mission(mission_id: str, req: MissionExecuteRequest, user_id: str = Depends(_require_owner)):
    orch = get_orchestrator()
    try:
        mission, receipt = orch.missions.execute(
            mission_id, owner_id=user_id, approval_id=req.approval_id, device_id=f"web:{user_id}"
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    return {
        "mission": mission.to_dict(),
        "receipt": None if receipt is None else {
            "tool_name": receipt.tool_name,
            "sha256_hash": receipt.sha256_hash,
            "timestamp": receipt.timestamp,
        },
    }


@app.post("/api/v1/missions/{mission_id}/cancel")
def cancel_mission(mission_id: str, user_id: str = Depends(_require_owner)):
    try:
        mission = get_orchestrator().missions.cancel(mission_id, owner_id=user_id)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return mission.to_dict()


@app.get("/api/v1/emergency-stop/status")
def emergency_stop_status(_user: str = Depends(_require_owner)):
    es = get_orchestrator().emergency_stop
    return {"triggered": es.triggered, "reason": es.reason, "by": es.triggered_by}


@app.post("/api/v1/auth/code")
def create_exchange_code(user_id: str = Depends(verify_bearer_token)):
    code = issue_exchange_code(user_id)
    return {"code": code, "exchange_url": f"/auth/exchange?code={code}", "expires_in": int(_EXCHANGE_TTL_SEC)}


@app.get("/auth/exchange")
def exchange_code(code: str, request: Request):
    now = time.time()
    with _auth_lock:
        entry = _exchange_codes.pop(code.strip(), None)
    if not entry or entry[1] < now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired exchange code")
    user_id = entry[0]
    session_tok = secrets.token_urlsafe(32)
    expires_at = now + 8 * 3600
    get_orchestrator().memory.save_session(_hash_session_token(session_tok), user_id, expires_at)
    resp = RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)
    resp.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=session_tok,
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
        max_age=8 * 3600,
    )
    return resp


@app.post("/api/v1/auth/logout")
def logout(
    jarvis_session: str | None = Cookie(default=None),
    user_id: str = Depends(verify_bearer_token),
):
    if jarvis_session:
        get_orchestrator().memory.revoke_session(_hash_session_token(jarvis_session))
        with _auth_lock:
            _session_cookies.pop(jarvis_session, None)
    get_orchestrator().memory.log_tool_execution(
        f"api:{user_id}", "auth_logout", 1, {}, True, "revoked"
    )
    resp = Response(content='{"logged_out": true}', media_type="application/json")
    resp.delete_cookie(_SESSION_COOKIE_NAME)
    return resp


class RevokeDeviceRequest(BaseModel):
    device_id: str


@app.get("/api/v1/auth/devices")
def list_devices(_user: str = Depends(_require_owner)):
    return {"devices": get_orchestrator().memory.list_paired_devices()}


@app.post("/api/v1/auth/devices/revoke")
def revoke_device(req: RevokeDeviceRequest, user_id: str = Depends(_require_owner)):
    ok = get_orchestrator().memory.revoke_paired_device(req.device_id.strip())
    get_orchestrator().memory.log_tool_execution(
        f"api:{user_id}", "revoke_device", 2, {"device_id": req.device_id}, True, "revoked" if ok else "not_found"
    )
    return {"revoked": ok, "device_id": req.device_id}


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.1.0-alpha"}


@app.post("/api/v1/chat")
def chat(req: ChatRequest, user_id: str = Depends(verify_bearer_token)):
    if not _concurrency_sem.acquire(timeout=2.0):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server is busy handling other requests. Please retry shortly.",
        )
    try:
        orch = get_orchestrator()
        scoped_sid = _scope_session(user_id, req.session_id)
        res = orch.handle_text(req.text, session_id=scoped_sid, owner_id=user_id, device_id=f"web:{user_id}")
        return {"reply": res.text, "lang": res.lang, "intent": res.intent.value, "model": res.model}
    finally:
        _concurrency_sem.release()


@app.post("/api/v1/ask_stream")
def ask_stream(req: ChatRequest, user_id: str = Depends(verify_bearer_token)):
    if not _concurrency_sem.acquire(timeout=2.0):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server is busy handling other requests. Please retry shortly.",
        )
    orch = get_orchestrator()
    scoped_sid = _scope_session(user_id, req.session_id)

    def _guarded_stream():
        try:
            yield from orch.stream_text(req.text, session_id=scoped_sid, owner_id=user_id, device_id=f"web:{user_id}")
        finally:
            _concurrency_sem.release()

    return StreamingResponse(_guarded_stream(), media_type="text/plain")
