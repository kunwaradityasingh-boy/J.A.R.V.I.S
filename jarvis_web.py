"""Legacy Web UI entrypoint — now backed by shared HTML_PAGE & JarvisOrchestrator."""

from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from pydantic import BaseModel
import uvicorn

from jarvis.api.web_ui import HTML_PAGE
from jarvis.core.orchestrator import JarvisOrchestrator
from jarvis_features import load_or_create_routines

app = FastAPI(title="J.A.R.V.I.S.")
routines = load_or_create_routines()
orchestrator = JarvisOrchestrator(routines=routines)


class Query(BaseModel):
    text: str
    session_id: str = "web-legacy"


@app.get("/", response_class=HTMLResponse)
def index():
    return HTML_PAGE


@app.get("/favicon.ico")
def favicon():
    icon_path = Path(__file__).resolve().parent / "assets" / "brand" / "jarvis_icon.svg"
    if icon_path.exists():
        return FileResponse(icon_path, media_type="image/svg+xml")
    return Response(status_code=204)


@app.post("/api/ask_stream")
def ask_stream(q: Query):
    return StreamingResponse(
        orchestrator.stream_text(q.text.strip(), session_id=q.session_id, device_id="web-client"),
        media_type="text/plain",
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
