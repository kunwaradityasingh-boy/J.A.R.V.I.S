# System Architecture — J.A.R.V.I.S. 3.1

## 1. High-Level Layered Architecture

```
User (Voice / Text / Photo / Screen / Telegram)
  │
  ├── Desktop HUD (`jarvis_app.py`, Tkinter, #0B1020/#5EEAD4 theme + logo)
  ├── Voice CLI (`jarvis.py`, WhisperSTT + Edge-TTS/SAPI + optional barge-in)
  ├── Web UI (`jarvis/api/web_ui.py` served by FastAPI Gateway, #token= auth)
  └── Telegram Bot (`scripts/run_telegram.py` → `TelegramController`)
        │
        ▼
FastAPI Gateway (`jarvis/api/gateway.py`) ──► Fail-Closed Bearer Auth
        │
        ▼
`JarvisOrchestrator` (`jarvis/core/orchestrator.py`)
  ├── `IntentRouter` & `ModelRouter` (EN / Hinglish / Devanagari word-boundary routing)
  ├── `tool_calling.py` (`JARVIS_LLM_TOOLS=1`, never exposes `run_terminal`, confirms app/URL)
  ├── `OllamaClient` + `FallbackLLMClient` (`temperature=0.0` anti-hallucination)
  ├── `MemoryStore` (SQLite: sessions, notes, reminders, to-dos, `audit_logs`)
  ├── `LocalRAGv2` + `ExamQuizSession` (`jarvis/memory/quiz.py`, PDF page citations)
  └── `ToolRegistry` + `PermissionGuard` (Risk Tiers 0–3 + `BLOCKED_TELEGRAM_TOOLS`)
```

## 2. Actual Repository Layout
| Path | Status / Responsibility |
| :--- | :--- |
| `jarvis/core/` | `JarvisConfig` (`JARVIS_DATA_DIR`), logging, exceptions, `JarvisOrchestrator` |
| `jarvis/brain/` | Prompts, language detection, router, planner, LLM clients, safe `tool_calling.py` |
| `jarvis/voice/` | `WhisperSTT` (`hi`/`en`, `ur`→`hi` retry), `edge-tts` / SAPI TTS, VAD & noise gate |
| `jarvis/memory/` | SQLite `MemoryStore` (reminders, to-dos, notes, audit logs), `LocalRAGv2`, `ExamQuizSession`, knowledge graph |
| `jarvis/tools/` | `ToolRegistry`, `builtins.py`, `helpers.py` (clipboard & screen error), `file_finder.py`, `permissions.py`, `system.py`, `web.py` |
| `jarvis/integrations/` | `CrossDeviceSync`, `PluginRegistry`, `TelegramController` (`telegram.py`) |
| `jarvis/api/` | FastAPI `gateway.py` + redesigned 3-column `web_ui.py` |
| `jarvis/vision/` | Privacy-gated screen & uploaded photo analysis (`llava`) |
| `jarvis/agents/` | `AgentCoordinator` & `DeveloperAssistant` |
| `jarvis/proactive/` | Threshold-based system health watcher with cooldowns |
| `jarvis/security/` | Device auth, RBAC, `RateLimiter`, `EmergencyStop` |
| `scripts/` | `run_jarvis.py` (single-command launcher), `run_telegram.py`, `backup.py` |
| `design/` | Official SVG logo (`design/jarvis_logo.svg`, mirrored at `assets/brand/jarvis_icon.svg`) |
| `apps/` | **Scaffolds only** (`apps/web`, `apps/desktop`, `apps/android`) |

## 3. Architectural Rules
- **No Hardcoded Paths:** All runtime paths resolve from `JARVIS_DATA_DIR` via `JarvisConfig`.
- **Single Orchestrator:** CLI, Desktop HUD, Web UI, and Telegram bot all dispatch through `JarvisOrchestrator`.
- **Untrusted Context Isolation:** Clipboard and active window title pass via `context=` only to the LLM, never to routing or tools.
- **Telegram Defense-in-Depth:** `BLOCKED_TELEGRAM_TOOLS` enforced by tool name inside `JarvisOrchestrator` across direct commands, agent plans, and LLM tool calls.
