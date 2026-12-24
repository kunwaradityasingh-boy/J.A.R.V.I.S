# Technical Requirements Document (TRD) — J.A.R.V.I.S. 2.0

## 1. Technology Stack
| Layer | Technology | Notes |
| :--- | :--- | :--- |
| **Backend** | Python 3.11+ / FastAPI / Uvicorn | Async API + WebSocket gateway |
| **Local LLM** | Ollama (`qwen2.5:3b`, `llava` on-demand) | Quantized models for 4 GB VRAM |
| **STT / Wake Word** | `faster-whisper`, `openWakeWord` | CUDA `float16` if available, else CPU `int8` |
| **TTS** | `edge-tts` (online), `Piper` / Windows SAPI (offline) | Interruptible playback via `sounddevice` |
| **Database** | SQLite + ChromaDB | Local-first; upgradeable to PostgreSQL/pgvector |
| **Desktop UI** | PySide6 | Replaces Tkinter `jarvis_app.py` |
| **Web UI** | React + TypeScript | Replaces inline HTML in `jarvis_web.py` |
| **Automation** | `pywinauto`, `psutil`, `pywin32`, Playwright | Allowlist-enforced |
| **Quality & Security** | `pytest`, `ruff`, `mypy`, Strix | Automated CI + security checks |
| **Packaging** | PyInstaller | Windows installer/bundle |

## 2. Environment & Configuration
- `JARVIS_DATA_DIR`: Base directory for DB, logs, models, and `commands.json`.
- `JARVIS_API_TOKEN`: Local/device auth secret (stored in Windows Credential Manager).
- `OLLAMA_HOST`: Default `http://127.0.0.1:11434`.
