# Security Architecture — J.A.R.V.I.S. 2.0

## 1. Threat Model & Current Gaps (v1.0)
- **Unauthenticated Web API:** `/api/ask_stream` in `jarvis_web.py` currently has no auth, exposing local system commands and `run_agent_task()` to any local/network caller.
- **Unrestricted Agent Execution:** `run_agent_task()` in `jarvis_pro.py` executes LLM-generated `open_url` and `open_app` (`cmd /c start`) without URL validation, allowlists, or user approval.

## 2. Mandatory Security Controls
1. **Authentication & Device Pairing:**
   - All API and WebSocket endpoints require bearer/session tokens.
   - New devices (Android/Web) must pair via explicit user approval on the host PC.
2. **Role-Based Access Control (RBAC) & Tool Allowlist:**
   - Every tool is classified by risk tier (`READ`, `WRITE`, `SYSTEM`, `DESTRUCTIVE`).
   - Only allowlisted applications and validated `https://` URLs may be launched.
3. **Human-in-the-Loop Confirmation:**
   - `SYSTEM` and `DESTRUCTIVE` actions (e.g., terminal commands, file deletion, GitHub push, killing processes) require explicit voice or UI confirmation before execution.
4. **Prompt Injection Defense:**
   - Untrusted inputs (web pages, clipboard, local docs, active window titles) are wrapped as data, never executable instructions.
5. **Credential & Data Protection:**
   - API keys stored in OS Credential Store (Windows Credential Manager), never plaintext in code or `commands.json`.
   - Local-first SQLite + Vector DB storage.
6. **Audit Logging & Emergency Stop:**
   - Every tool invocation (caller, tool, args, approval status, result) is logged to an append-only audit log.
   - Global **Emergency Stop** hotkey/command immediately halts active agent loops and audio/screen capture.
7. **Privacy Indicators:**
   - Microphone, camera, and screen capture must display a visible active indicator in the UI/HUD.
