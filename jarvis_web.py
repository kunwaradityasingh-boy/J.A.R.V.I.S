"""Web UI entrypoint reusing the authenticated FastAPI gateway."""

import os
import secrets

import uvicorn

from jarvis.api.gateway import app
from jarvis.api.web_ui import build_web_app_url

def main() -> None:
    token = os.environ.get("JARVIS_API_TOKEN", "").strip()
    if not token:
        token = secrets.token_urlsafe(24)
        os.environ["JARVIS_API_TOKEN"] = token
    print(f"Open J.A.R.V.I.S. Web UI: {build_web_app_url('http://127.0.0.1:8000', token)}")
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
