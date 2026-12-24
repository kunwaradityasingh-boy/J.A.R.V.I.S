# System Architecture — J.A.R.V.I.S. 2.0

## 1. High-Level Layered Architecture

```
User (Voice / Text / Camera / Screen)
  │
  ▼
Interface Layer (Windows Desktop PySide6 | Web React+TS | Android | CLI)
  │
  ▼
API Gateway (FastAPI + WebSocket) ──► Authentication & Device Pairing (RBAC)
  │
  ▼
AI Orchestrator
  ├── LLM Model Router (Local Ollama qwen2.5:3b | Optional Cloud AI)
  ├── Intent & Planning Engine (Multilingual: EN / HI / Hinglish)
  ├── Memory Engine (SQLite + ChromaDB Vector Store)
  └── Tool Registry ──► Permission Check (Allowlist / Confirmation) ──► Execution + Audit Log
```

## 2. Migration from v1.0 Monolith
| Legacy File | Target Service / Package |
| :--- | :--- |
| `jarvis.py` | `core/orchestrator.py`, `voice/stt.py`, `voice/tts.py`, `voice/wakeword.py` |
| `jarvis_features.py` | `memory/db.py`, `tools/system.py`, `tools/web.py`, `vision/screen.py` |
| `jarvis_pro.py` | `memory/rag.py`, `proactive/watcher.py`, `agents/planner.py` |
| `jarvis_app.py` | `ui/desktop/` (upgraded from Tkinter to PySide6) |
| `jarvis_web.py` | `api/gateway.py` + `ui/web/` (auth-enabled FastAPI + React/TS) |
| `commands.json` | Validated routine schema in configurable app data directory |

## 3. Key Architectural Rules
- **No Hardcoded Paths:** Replace all `D:\JARVIS` literals with a configurable `JARVIS_DATA_DIR` (defaulting to `%LOCALAPPDATA%\JARVIS` or repo root in dev).
- **Per-User, Per-Device Sessions:** Replace global `history` deque with scoped session IDs.
- **Service Isolation:** Voice, Vision, Proactive Watcher, and LLM services can start/stop independently to respect 4 GB VRAM / 16 GB RAM limits.
