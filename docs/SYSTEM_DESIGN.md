# System Design — J.A.R.V.I.S. 2.0

## 1. Target Package Structure
```text
jarvis/
├── core/           # Config, logging, exceptions, orchestrator, model router
├── api/            # FastAPI app, WebSocket, auth middleware, rate limiting
├── voice/          # Wake word, STT, TTS, audio device manager
├── memory/         # SQLite models, ChromaDB vector store, LocalRAG v2
├── agents/         # Planner, self-correction, bounded execution loop
├── tools/          # Tool registry, permission guard, PC/Web/Dev tools
├── vision/         # Screen capture, OCR, on-demand LLaVA/vision client
├── proactive/      # Battery/CPU/RAM watcher, reminders, daily briefing
└── ui/             # Desktop (PySide6) & Web (React+TS)
```

## 2. Request Lifecycle
1. **Input:** Voice (STT) or Text (API/Desktop) arrives with `session_id` and `device_id`.
2. **Auth & Rate Limit:** Gateway validates token and device permissions.
3. **Intent & Context:** Orchestrator loads recent session memory, active window (if permitted), and relevant RAG chunks.
4. **Routing:** Model Router selects local Ollama or cloud LLM; Tool Registry checks if a direct tool matches.
5. **Permission Gate:** `PermissionGuard` checks `TOOL_PERMISSION_MATRIX.md`; Tier 3 pauses for user confirmation.
6. **Response & Audit:** Streaming response sent to client; interaction and tool calls logged to SQLite/audit log.
