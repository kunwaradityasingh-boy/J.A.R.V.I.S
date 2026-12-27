# API Specification — J.A.R.V.I.S. 3.1

**Base URL:** `http://127.0.0.1:8000`  
**Auth:** `Authorization: Bearer <JARVIS_API_TOKEN>` required on all `/api/v1/*` endpoints (except `/api/v1/info`). Fails closed with `503` if `JARVIS_API_TOKEN` is unset, `401` if invalid/missing.

## Live Endpoints (`jarvis/api/gateway.py`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/` | No (token in `#token=` hash) | Redesigned 3-column HTML Web UI (`jarvis/api/web_ui.py`) |
| `GET` | `/logo.svg` | No | Official SVG logo (`design/jarvis_logo.svg`) |
| `GET` | `/favicon.ico` | No | SVG favicon (`design/jarvis_logo.svg`) |
| `GET` | `/health` | No | Health check (`{"status": "ok", "version": "2.1.0-alpha"}`) |
| `GET` | `/api/v1/info` | No | Service metadata & route discovery JSON |
| `POST` | `/api/v1/chat` | Bearer | Single-turn orchestrated chat (`text`, `session_id`) |
| `POST` | `/api/v1/ask_stream` | Bearer | Streamed plain-text orchestrated response (`text`, `session_id`) |
| `POST` | `/api/v1/vision/analyze` | Bearer | Analyze uploaded base64 photo/document (`image_base64`, `question`, max 10 MB) |
| `GET` | `/api/v1/system/metrics` | Bearer | Live CPU, RAM, disk, battery, and active Ollama model names |
| `GET` | `/api/v1/productivity` | Bearer | Real pending reminders & to-dos from SQLite `MemoryStore` |
| `GET` | `/api/v1/notes` | Bearer | Real saved notes from SQLite `MemoryStore` |
| `GET` | `/api/v1/files?q=` | Bearer | Safe files from `Documents`, `Downloads`, and `JARVIS_DATA_DIR/docs` |
