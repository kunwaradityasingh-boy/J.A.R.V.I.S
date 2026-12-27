# Changelog

All notable changes to **J.A.R.V.I.S.** are documented in this file.

## [3.1.0] — 2026-12-27
### Added
- **Phase 0:** Optional voice barge-in toggle (`JARVIS_BARGE_IN=1`, **OFF** by default to prevent self-interruption).
- **Phase 1:** Persistent SQLite reminders & to-dos (survive restart, missed alerts announced once, list/cancel) + daily briefing (`"good morning"` / `"suprabhat"` / `"गुड मॉर्निंग"`).
- **Phase 2:** Clipboard helper (`"samjhao"`, `"translate"`, `"summarise"` via isolated `context=`) & screen error helper (`"screen ka error samjhao"` — cause and fix only, never executes fixes).
- **Phase 3:** `ExamQuizSession` (`jarvis/memory/quiz.py`) grounded in `JARVIS_DATA_DIR/docs` with scoring, source citations, and `"stop quiz"`.
- **Phase 4:** Safe File Finder (`jarvis/tools/file_finder.py` — scoped to `Documents`, `Downloads`, `docs`; safe document/image extensions only; blocks executables) & WhatsApp draft URL helper (never auto-sends).
- **Phase 5:** `TelegramController` (`jarvis/integrations/telegram.py`) + long-polling runner (`scripts/run_telegram.py`) with owner chat ID allowlist, rate limiting, and audit logging.
- **Phase 6:** Safe Ollama LLM tool calling (`jarvis/brain/tool_calling.py`) gated by `JARVIS_LLM_TOOLS=1`; excludes `run_terminal`, requires confirmation for `open_app`/`open_url`, and isolates untrusted context.
- **Single-Command Launcher:** `scripts/run_jarvis.py` (`.\run.ps1`) now starts FastAPI Gateway + Web UI, Desktop HUD (or `--cli`), and Telegram Bot runner automatically when configured (`--no-telegram`, `--check` supported).
- **Redesigned Web & Desktop UI:** New SVG logo (`design/jarvis_logo.svg`), dark/light theme (`#0B1020`, `#121A33`, `#1E2744`, `#5EEAD4`, `#818CF8`), 3-column Web UI with animated voice orb & wave bars, responsive mobile drawer, full HTML escaping, and real authenticated endpoints (`/api/v1/system/metrics`, `/api/v1/productivity`, `/api/v1/notes`, `/api/v1/files`).

### Security
- Enforced `BLOCKED_TELEGRAM_TOOLS` (`run_terminal`, `delete_file`, `analyze_screen`) **by tool name** inside `JarvisOrchestrator` across direct commands, agent plans, and LLM tool calls for Telegram devices.
- Added untrusted `context=` isolation so clipboard and window titles never trigger routing or tools.

### Verification
- Expanded `pytest` suite from 35 to **96 passing tests** (`.github/workflows/ci.yml` green).

## [3.0.0-alpha] — 2026-12-24
### Added
- Complete 20-document engineering specification suite in `docs/`.
- Modular `jarvis/` architecture (`core`, `brain`, `voice`, `memory`, `tools`, `agents`, `vision`, `proactive`, `integrations`, `api`, `security`).
- Multi-platform scaffolds in `apps/` (`desktop`, `web`, `android`).
- GitHub Actions CI (`.github/workflows/ci.yml`), `pyproject.toml`, `config/`, and `scripts/backup.py`.
- 35-test `pytest` suite covering core, brain, voice, memory, tools, security, and API gateway.
