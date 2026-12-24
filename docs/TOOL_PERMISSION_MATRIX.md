# Tool Permission Matrix — J.A.R.V.I.S. 2.0

Every tool registered in the Tool Registry must declare a **Risk Tier** and **Approval Policy**.

| Risk Tier | Description | Examples | Approval Policy |
| :--- | :--- | :--- | :--- |
| **Tier 0: Read-Only** | Non-mutating local/web reads | `get_system_health`, `get_weather`, `search_web_summary`, `get_notes`, `LocalRAG.query` | Auto-approved |
| **Tier 1: Safe Mutate** | Reversible, low-impact user data | `add_note`, `schedule_reminder`, `play_youtube`, media keys (`play/pause/next/vol`) | Auto-approved (logged) |
| **Tier 2: Controlled System** | Launching allowlisted apps/URLs, clipboard read | `open_app` (allowlist only), `open_url` (`https://` validated), `run_routine`, `analyze_screen` | Policy-based / First-time prompt |
| **Tier 3: Destructive / Privileged** | File write/delete, terminal, Docker/K8s/AWS/Git mutations | `run_terminal`, `delete_file`, `git_push`, `kill_process`, `modify_settings` | **Explicit User Confirmation Required** |

## Enforcement Rules
- Unknown apps or non-`http(s)` URLs are **denied by default**.
- `run_agent_task()` cannot chain more than `MAX_AGENT_STEPS` (default: 5) without re-confirmation.
- Rate limiting applies to web/API callers to prevent resource exhaustion.
