# Security Architecture — J.A.R.V.I.S. 3.1

## 1. Enforced Security Controls
1. **Fail-Closed Bearer Authentication (`jarvis/api/gateway.py`):**
   - All authenticated API endpoints require `Authorization: Bearer <JARVIS_API_TOKEN>`.
   - Returns `503` if `JARVIS_API_TOKEN` is unset and `401` if missing/invalid.
   - Desktop "Open Web App" button passes the token in the client-only URL fragment (`#token=`), which the browser moves to `sessionStorage` and strips from the address bar immediately.
2. **Risk-Tiered Tool Execution (`ToolRegistry` & `PermissionGuard`):**
   - Tools are classified as `READ_ONLY` (0), `SAFE_MUTATE` (1), `CONTROLLED_SYSTEM` (2), or `DESTRUCTIVE` (3).
   - Tier 3 (`run_terminal`) requires explicit `confirmed=True`.
   - Apps are checked against the allowlist; URLs are validated for `https://` and SSRF-blocked (private/loopback/link-local IPs rejected).
3. **Telegram Remote Security (`TelegramController` + `JarvisOrchestrator`):**
   - Strictly allowlists `TELEGRAM_ALLOWED_CHAT_ID`; unauthorized senders are silently ignored and audit-logged.
   - Sliding-window `RateLimiter` protects against spam.
   - `BLOCKED_TELEGRAM_TOOLS` (`run_terminal`, `delete_file`, `analyze_screen`) is enforced **by tool name** inside `JarvisOrchestrator` across direct tool routing, agent plans, and LLM tool calls.
4. **Safe LLM Tool Calling (`jarvis/brain/tool_calling.py`):**
   - Opt-in via `JARVIS_LLM_TOOLS=1` (default `0`).
   - `run_terminal` is **never** exposed to the model.
   - Model-selected `open_app` and `open_url` always require explicit confirmation (`confirmed=True`).
   - Untrusted context (clipboard, notes, web text) is never passed into the tool-calling prompt.
5. **Prompt Injection & XSS Defense:**
   - Clipboard and active window text travel only via the separate `context=` argument, never into routing or tool parsing.
   - Web UI escapes all user, assistant, reminder, to-do, note, and filename content via `esc()`.
6. **Safe File Finder & Messaging:**
   - `find_files` / `open_safe_file` search only `Documents`, `Downloads`, and `JARVIS_DATA_DIR/docs`, and allow only `.pdf`, `.docx`, `.pptx`, `.txt`, and image extensions. Executables/scripts are blocked.
   - WhatsApp draft only opens a pre-filled `https://web.whatsapp.com/send` URL — never sends automatically.
7. **Secrets & Privacy:**
   - Secrets (`JARVIS_API_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_CHAT_ID`) come only from environment variables and are never committed or logged.
   - `temperature=0.0` anti-hallucination policy enforced across LLM calls.
