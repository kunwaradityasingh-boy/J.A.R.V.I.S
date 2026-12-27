# Testing Strategy — J.A.R.V.I.S. 3.1

## 1. Running the Suite
```powershell
.venv\Scripts\python.exe -m pytest tests/ -v
```
- `pyproject.toml` sets `pythonpath = ["."]` under `[tool.pytest.ini_options]`.
- GitHub Actions CI (`.github/workflows/ci.yml`) runs `python -m pytest tests/ -v` on every push to `main`.
- Current status: **96 passing tests**.

## 2. Coverage Areas
- **Core & Paths:** `test_core.py`, `test_portable_paths.py`, `test_legacy_migration_and_pro_security.py`.
- **Brain, Routing & LLM Tools:** `test_brain.py`, `test_brain_advanced.py`, `test_builtin_tools_and_orchestrator.py`, `test_step1_fixes.py`, `test_targeted_fixes.py`, `test_final_regressions.py`.
- **Voice:** `test_voice.py`, `test_voice_advanced.py`, `test_voice_session_fixes.py`, `test_voice_barge_in.py`, `test_interrupt_and_vision_upload.py`.
- **Memory, RAG & Quiz:** `test_memory_and_tools.py`, `test_memory_vision_pc.py`, `test_study_mode.py`, `test_phase1_productivity.py`.
- **Phases 2–6, Telegram & UI Redesign:** `test_phases_2_to_6.py`, `test_telegram_runner.py`, `test_security_and_ui_redesign.py`, `test_web_ui_gateway.py`, `test_orchestrator_migration.py`.
- **Ecosystem & Security:** `test_orchestrator_and_api.py`, `test_developer_agent.py`, `test_web_and_multiagent.py`, `test_productivity_proactive_security.py`, `test_ecosystem_and_apps.py`.

## 3. Regression Rule
- Every security rule (Telegram tool-name blocking, `context=` isolation, `run_terminal` exclusion, SSRF blocking, safe file extensions) must keep passing unit tests before pushing to `main`.
