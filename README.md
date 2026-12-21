# J.A.R.V.I.S. — Local AI Assistant

A fast, privacy-first personal AI assistant for Windows powered by **Faster-Whisper**, **Ollama (`qwen2.5:3b`)**, and **Edge Neural TTS**, available as a **CLI**, **Desktop App (`JARVIS.exe`)**, and **Web App**.

## Features
- **Hands-Free Wake Word**: Say `"Hey JARVIS"` once to start a continuous conversation; say `"bye"`, `"exit"`, or `"close"` to shut down.
- **Natural Neural Female Voice**: Uses `edge-tts` (`en-US-AriaNeural`) with automatic fallback to Windows SAPI.
- **Desktop & Web Interfaces**:
  - **Desktop App** (`jarvis_app.py` / `JARVIS.exe`): Minimalist dark UI with voice + text input and mic mute toggle.
  - **Web App** (`jarvis_web.py`): FastAPI + real-time token streaming (`/api/ask_stream`), Markdown/code formatting, browser mic, and quick-action chips.
- **PC Control & System Commands**: Open apps (`Chrome`, `VS Code`, `Notepad`, `Calculator`, `YouTube`, `Google`), play songs on YouTube, control volume/media, check CPU/RAM/battery, and set voice reminders.
- **Long-Term Memory & Local RAG**: SQLite-backed conversation/notes memory (`jarvis_memory.db`) and offline document retrieval over `D:\JARVIS\docs`.
- **Multi-Step Agent & Custom Routines**: Plan and execute multi-step tasks and save custom voice macros in `commands.json`.

## Project Structure
- `jarvis.py` — Core voice pipeline, STT, Ollama chat, and system commands
- `jarvis_features.py` — SQLite memory, weather, web search, screen vision, reminders, tray icon, and HUD
- `jarvis_pro.py` — Proactive battery watcher, Local RAG, active-window context, and multi-step agent
- `jarvis_app.py` — Desktop GUI application
- `jarvis_web.py` — FastAPI streaming web application
- `requirements.txt` — Python dependencies

## Quick Start
1. Ensure **Ollama** is running with `qwen2.5:3b`:
   ```powershell
   ollama pull qwen2.5:3b
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Run your preferred interface:
   - **Voice CLI**: `python jarvis.py`
   - **Desktop App**: `python jarvis_app.py`
   - **Web App**: `python jarvis_web.py` (open `http://127.0.0.1:8000`)
