# J.A.R.V.I.S. 3.0 — Personal AI Operating System

**Just A Rather Very Intelligent System** — A local-first, modular, multimodal personal AI assistant built for **Windows PC**, **Web**, and **Android**.

---

## Key Capabilities
- **AI Brain (`jarvis/brain/`):** Multilingual (English, Hindi, Hinglish), intent & model routing, Ollama local inference (`qwen2.5:3b`) with fallback, personalities, and structured task planning.
- **Voice Engine (`jarvis/voice/`):** `Hey JARVIS` wake-word detection, `faster-whisper` STT (CUDA/CPU auto-detect), noise reduction & VAD, interruptible neural `edge-tts` with offline Windows SAPI fallback.
- **Memory & Knowledge (`jarvis/memory/`):** Session-isolated SQLite store, `LocalRAGv2` with source citations, and `PersonalKnowledgeGraph` with JSON export & DB backup.
- **Security & Tooling (`jarvis/tools/`, `jarvis/security/`):** `PermissionGuard` (Risk Tiers 0–3), app allowlists, SSRF-safe URL validation, device pairing, rate limiting, audit logging, and Emergency Stop.
- **Specialist Agents & Automation (`jarvis/agents/`, `jarvis/vision/`, `jarvis/proactive/`):** Multi-agent coordinator, Developer Assistant, privacy-gated Vision, PC system/file tools, and proactive health alerts.
- **Multi-Platform (`apps/`):** PySide6 Desktop HUD, React + TypeScript Web UI, and Kotlin Android companion scaffolds.

---

## Quick Start

```powershell
# 1. Activate virtual environment
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run test suite
.venv\Scripts\python.exe -m pytest tests/ -v
```

### Legacy v1.0 Entrypoints
- **Voice CLI:** `.venv\Scripts\python.exe jarvis.py`
- **Desktop GUI:** `.venv\Scripts\python.exe jarvis_app.py`
- **Web UI:** `.venv\Scripts\python.exe jarvis_web.py`

---

## Documentation
All 20 engineering specifications are maintained in [`docs/`](docs/):
- [PRD.md](docs/PRD.md) | [ARCHITECTURE.md](docs/ARCHITECTURE.md) | [SECURITY.md](docs/SECURITY.md) | [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md)
