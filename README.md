<p align="center">
  <img src="design/jarvis_logo.svg" alt="J.A.R.V.I.S. Logo" width="110" />
</p>

<p align="center">
  <strong>J.A.R.V.I.S. 3.0 — Personal AI Operating System</strong><br />
  Local-first, modular, multilingual (English, Hindi &amp; Hinglish) AI assistant for <b>Windows PC</b>, <b>Web</b>, and <b>Android</b>.
</p>

<p align="center">
  <a href="https://github.com/kunwaradityasingh-boy/J.A.R.V.I.S/actions/workflows/ci.yml">
    <img src="https://github.com/kunwaradityasingh-boy/J.A.R.V.I.S/actions/workflows/ci.yml/badge.svg" alt="CI Status" />
  </a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-35D6F2?logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Platform-Windows%2011-0078D4?logo=windows&logoColor=white" alt="Windows 11" />
  <img src="https://img.shields.io/badge/LLM-Ollama%20Local-8275FF" alt="Ollama Local" />
  <img src="https://img.shields.io/badge/Tests-142%20Passing-35C98A" alt="Tests Passing" />
  <img src="https://img.shields.io/badge/License-MIT-F4F7FC" alt="MIT License" />
</p>

---

## Architecture Overview

```mermaid
flowchart LR
    U["User (Voice / Text / Photo / Telegram)"] --> D["Desktop HUD (jarvis_app.py) / CLI (jarvis.py)"]
    U --> W["Web UI (jarvis/api/web_ui.py)"]
    U --> TG["Telegram Bot (scripts/run_telegram.py)"]
    W --> GW["FastAPI Gateway (Bearer Auth)"]
    D --> O["JarvisOrchestrator"]
    TG --> TGC["TelegramController (Allowlist + Rate Limit)"] --> O
    GW --> O
    O --> B["AI Brain (Router, Prompts, tool_calling.py)"]
    O --> Q["ExamQuizSession + LocalRAGv2 (PDF Citations)"]
    O --> M["MemoryStore (SQLite: Notes, Reminders, To-dos, Audit)"]
    O --> T["ToolRegistry + PermissionGuard (Tier 0-3 + Telegram Block)"]
    B --> L["Local Ollama (qwen2.5:3b & llava vision)"]
    T --> E["Safe Executors (File Finder, Screen, Routines, Web)"]
```

---

## Key Modules

| Package | Responsibility |
| :--- | :--- |
| `jarvis/core/` | Portable `JarvisConfig` (`JARVIS_DATA_DIR`), rotating logging, exceptions, central `JarvisOrchestrator` |
| `jarvis/brain/` | `OllamaClient` + `FallbackLLMClient` (`temperature=0.0` anti-hallucination), `IntentRouter`, `ModelRouter`, safe `tool_calling.py` (never exposes `run_terminal`, confirms app/URL), EN/HI/Hinglish prompts & personalities |
| `jarvis/voice/` | `WhisperSTT` (CUDA/CPU auto-detect, `hi`/`en` + `ur`→`hi` retry), natural Indian `edge-tts` (`en-IN-NeerjaNeural` / `hi-IN-SwaraNeural`, `+0%` rate) + SAPI fallback, VAD & noise gate, optional voice barge-in (`JARVIS_BARGE_IN=1`, off by default) |
| `jarvis/memory/` | Session-isolated SQLite `MemoryStore` (persistent reminders, to-dos, `audit_logs`), `LocalRAGv2` with PDF page citations, `ExamQuizSession` (`quiz.py`), `PersonalKnowledgeGraph` & backup |
| `jarvis/tools/` | `ToolRegistry`, `builtins.py` (`analyze_screen`, `daily_briefing`, reminders/to-dos, `find_files`, `open_safe_file`, `whatsapp_draft`, `learn_routine`, Hindi `kholo`, `call_info`), `helpers.py` (clipboard & screen-error helpers), `file_finder.py` (scoped roots & safe extensions), `PermissionGuard` (Risk Tiers 0–3), SSRF-safe URL validation, system metrics, web research |
| `jarvis/integrations/` | `CrossDeviceSync`, `PluginRegistry`, and `TelegramController` (`telegram.py` — allowlisted chat ID, rate limit, audit log, blocks terminal/delete/screen) |
| `jarvis/agents/` | `AgentCoordinator` (15 specialist roles with logged dispatch) & `DeveloperAssistant` |
| `jarvis/vision/` | Privacy-gated screen/camera permission manager & Ollama vision analysis (`llava`) |
| `jarvis/proactive/` | Configurable battery/CPU/RAM/disk threshold monitor with cooldowns |
| `jarvis/security/` | Device pairing, hashed tokens, RBAC, sliding-window `RateLimiter`, `EmergencyStop` |
| `jarvis/api/` | Authenticated FastAPI gateway (`GET /` serves the redesigned HTML Web UI with live metrics, voice orb & wave bars, sidebar & responsive drawer; `/api/v1/system/metrics`, `/api/v1/productivity`, `/api/v1/notes`, `/api/v1/files`, `/api/v1/chat`, `/api/v1/ask_stream`, `/api/v1/vision/analyze`, `/logo.svg`, `/favicon.ico`) |
| `scripts/` | Single-command launcher (`run_jarvis.py` via `.\run.ps1`), Telegram long-polling runner (`run_telegram.py`), `backup.py` |
| `design/` | Official SVG logo (`jarvis_logo.svg`, mirrored at `assets/brand/jarvis_icon.svg` for favicon) |
| `tests/` | 133 passing `pytest` tests covering core, brain, voice, memory, study mode, quiz, calendar, Phases 0–6, Telegram security, LLM tool calling, multi-user scaling, hardware profiles, security hardening, cookie exchange, hash-chained audit logs, tracing, MCP, routine compiler, golden evals, PySide6 HUD, Android companion, and redesigned Web UI |
| `apps/` | **Scaffolds & next-gen targets:** `apps/desktop` (**primary next-gen PySide6 HUD**), `apps/web` (React + TS scaffold), `apps/android` (Kotlin Android 13+ Gradle scaffold) |

---

## Quick Start

### 1. Setup
```powershell
git clone https://github.com/kunwaradityasingh-boy/J.A.R.V.I.S.git
cd J.A.R.V.I.S
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
```

### 2. Run Everything (One Command)
Make sure [Ollama](https://ollama.com/) is running (`qwen2.5:3b` pulled), then:
```powershell
.\run.ps1
```
- Starts the **FastAPI Gateway + Web UI** on `http://127.0.0.1:8000` (with startup checks for `JARVIS_DATA_DIR`, SQLite, and Ollama).
- Automatically starts the **Telegram Bot runner** (`scripts/run_telegram.py`) when `TELEGRAM_BOT_TOKEN` and `TELEGRAM_ALLOWED_CHAT_ID` are set in environment variables.
- Launches the **Desktop App** (Tkinter) with Dark/Light mode, status orb, voice loop, Stop button, Photo/Document upload, and **Open Web App** button (opens `http://127.0.0.1:8000/#token=<JARVIS_API_TOKEN>`).
- Optional flags: `.\run.ps1 --cli` (Voice CLI mode), `.\run.ps1 --no-telegram` (skip Telegram bot), `.\run.ps1 --check` (health check only).
- Standalone Web UI only: `.venv\Scripts\python.exe jarvis_web.py` (reuses `jarvis.api.gateway.app`, generates a session token if missing, and prints the `#token=` URL).
- Standalone Telegram Bot only: `.venv\Scripts\python.exe scripts\run_telegram.py`.
- All runtime paths resolve from `JARVIS_DATA_DIR` (defaults to the repo root; no hardcoded `D:\JARVIS` paths).

### 3. Optional Environment Variables
```powershell
[Environment]::SetEnvironmentVariable("JARVIS_DATA_DIR", "C:\Users\<you>\JarvisData", "User")
[Environment]::SetEnvironmentVariable("JARVIS_BARGE_IN", "1", "User") # Optional hands-free voice barge-in (default: 0)
[Environment]::SetEnvironmentVariable("JARVIS_LLM_TOOLS", "1", "User") # Optional Ollama tool calling (default: 0, confirms app/URL)
# Optional multi-user API scaling:
# JARVIS_MULTI_USER_TOKENS="alice:tok-a,bob:tok-b"
# JARVIS_API_RATE_LIMIT="60"
# JARVIS_MAX_CONCURRENT_REQUESTS="8"
[Environment]::SetEnvironmentVariable("TELEGRAM_BOT_TOKEN", "<your_botfather_token>", "User")
[Environment]::SetEnvironmentVariable("TELEGRAM_ALLOWED_CHAT_ID", "<your_numeric_chat_id>", "User")
```

### 4. Run Tests
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```

---

## Security & Privacy
- **Fail-Closed Auth:** `jarvis/api/gateway.py` requires `JARVIS_API_TOKEN` (`503` if unconfigured, `401` if invalid).
- **Bounded Autonomy:** Destructive (`RiskTier.DESTRUCTIVE`) tools and terminal commands require explicit confirmation.
- **SSRF & Sandbox Protection:** Private/loopback/link-local IPs are blocked; file operations stay confined inside `SafeFileManager`.
- **Untrusted Context Isolation:** Clipboard and active window data pass through a separate `context=` argument to `JarvisOrchestrator` so they never trigger routing or tools.
- **Owner & Anti-Hallucination Policy:** Owned and created by **Kunwar Aditya Singh** (`Aditya`). Strict grounding rules (`temperature=0.0`) prevent fabrication.

See [SECURITY.md](SECURITY.md) and [docs/TOOL_PERMISSION_MATRIX.md](docs/TOOL_PERMISSION_MATRIX.md).

---

## Documentation (`docs/`)
21 engineering specifications are maintained in [`docs/`](docs/):
- Product & Specs: [PRD.md](docs/PRD.md) · [SRS.md](docs/SRS.md) · [TRD.md](docs/TRD.md) · [DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md)
- Architecture: [ARCHITECTURE.md](docs/ARCHITECTURE.md) · [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) · [API_SPECIFICATION.md](docs/API_SPECIFICATION.md) · [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md)
- Security & Policy: [SECURITY.md](docs/SECURITY.md) · [AI_POLICY.md](docs/AI_POLICY.md) · [TOOL_PERMISSION_MATRIX.md](docs/TOOL_PERMISSION_MATRIX.md) · [PRIVACY_POLICY.md](docs/PRIVACY_POLICY.md)
- Operations: [IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) · [TESTING.md](docs/TESTING.md) · [DEPLOYMENT.md](docs/DEPLOYMENT.md) · [FAILURE_SIMULATION.md](docs/FAILURE_SIMULATION.md)

---

## License
Released under the [MIT License](LICENSE) © 2026 **Kunwar Aditya Singh**.
