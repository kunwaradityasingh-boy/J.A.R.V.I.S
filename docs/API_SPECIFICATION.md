# API Specification — J.A.R.V.I.S. 2.0

**Base URL:** `http://127.0.0.1:8000/api/v1`  
**Auth:** `Authorization: Bearer <device_token>` required on all endpoints (except `/health`).

## 1. Endpoints
| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service & Ollama/Whisper status (no sensitive data) |
| `POST` | `/auth/pair` | Request device pairing (requires host PC approval) |
| `POST` | `/chat/stream` | Streamed chat response (`session_id`, `text`, `lang`) |
| `WS` | `/ws/events` | Real-time state (`IDLE/LISTENING/THINKING/SPEAKING`), proactive alerts, confirmation prompts |
| `POST` | `/tools/confirm` | Approve or deny a pending Tier 3 tool execution (`action_id`, `approved: bool`) |
| `GET` | `/memory/notes` | List saved notes |
| `POST` | `/memory/notes` | Create a note |
| `GET` | `/system/health` | CPU, RAM, battery metrics |
| `POST` | `/emergency-stop` | Immediately halt active agent tasks and audio/screen capture |
