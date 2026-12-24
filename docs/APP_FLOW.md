# Application Flow — J.A.R.V.I.S. 2.0

1. **Startup:**
   - Load config (`JARVIS_DATA_DIR`), initialize SQLite + ChromaDB, verify Ollama connectivity, start FastAPI gateway, and launch Desktop HUD / Tray icon.
2. **Voice Interaction:**
   - `IDLE` (wake-word listener) → `"Hey JARVIS"` detected → `LISTENING` (VAD recording) → `THINKING` (STT + Orchestrator) → Tool/LLM → `SPEAKING` (interruptible TTS) → `IDLE`.
3. **Text / Web / Android Interaction:**
   - Client sends authenticated `/chat/stream` request → Orchestrator routes to Tool Registry or LLM → Streams tokens back → Saves to session history.
4. **Proactive Alert Flow:**
   - Watcher detects threshold (e.g., Battery <= 15%, CPU/RAM sustained high, meeting in 15m) → Emits WebSocket event + optional voice alert (respecting cooldown).
