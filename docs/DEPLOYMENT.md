# Deployment & Operations — J.A.R.V.I.S. 2.0

1. **Local Development:**
   - Python 3.11+ `.venv`, `pip install -r requirements.txt`, Ollama running locally (`ollama serve`).
2. **Windows Packaging:**
   - `PyInstaller` spec (`JARVIS.spec`) updated for modular `jarvis/` package and assets.
3. **Data & Backups:**
   - All persistent data (`jarvis_memory.db`, ChromaDB, `commands.json`, logs) stored under `JARVIS_DATA_DIR`.
   - Scheduled/manual backup script exporting `JARVIS_DATA_DIR` to a compressed archive.
4. **Service Control:**
   - Voice, Vision, and Proactive Watcher services can be toggled independently to manage RAM/VRAM on RTX 2050 (4 GB).
