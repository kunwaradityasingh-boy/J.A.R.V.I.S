# Security Policy — J.A.R.V.I.S.

## Reporting a Vulnerability
If you discover a security issue, please do **not** open a public issue with exploit details. Report it privately to the repository maintainer.

## Security Architecture
- All tool executions pass through `jarvis/tools/permissions.py` (`RiskTier` 0–3).
- Tier 3 (`DESTRUCTIVE`) actions (`run_terminal`) require explicit user confirmation and are never exposed to LLM tool calling (`JARVIS_LLM_TOOLS=1`).
- API endpoints require `JARVIS_API_TOKEN` Bearer authentication (fail-closed `503` if unset, `401` if invalid).
- `TelegramController` allowlists `TELEGRAM_ALLOWED_CHAT_ID`, rate-limits requests, and `JarvisOrchestrator` enforces `BLOCKED_TELEGRAM_TOOLS` (`run_terminal`, `delete_file`, `analyze_screen`) **by tool name** across direct commands, agent plans, and LLM tool calls.
- Untrusted inputs (clipboard, active window title) pass only through `context=`, never to routing or tools; Web UI escapes all rendered text via `esc()`.
- See [docs/SECURITY.md](docs/SECURITY.md) and [docs/TOOL_PERMISSION_MATRIX.md](docs/TOOL_PERMISSION_MATRIX.md) for full details.
