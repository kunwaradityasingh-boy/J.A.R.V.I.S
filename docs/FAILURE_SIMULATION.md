# Failure Simulation & Resilience Audit — J.A.R.V.I.S. 2.0

| Failure Scenario | Impact | Mitigation / Fallback |
| :--- | :--- | :--- |
| **Ollama server down** | LLM & Vision unavailable | Graceful error message; Tier 0/1 local PC commands still work |
| **No internet connection** | `edge-tts`, `wttr.in`, DuckDuckGo fail | Auto-fallback to offline Windows SAPI / Piper TTS; cached/local tools |
| **GPU VRAM exhausted (4 GB)** | Whisper/LLaVA crash | Auto-fallback Whisper to CPU `int8`; unload vision model after use |
| **Corrupted `commands.json`** | Routines fail to load | Schema validation + fallback to default safe routines + backup restore |
| **Unresponsive agent loop** | High CPU/hang | `MAX_AGENT_STEPS = 5` cap + global Emergency Stop |
