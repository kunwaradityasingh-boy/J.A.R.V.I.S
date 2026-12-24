# Implementation Plan — J.A.R.V.I.S. 2.0

| Phase | Focus | Key Deliverables |
| :--- | :--- | :--- |
| **0** | Architecture & Docs | 17 engineering docs in `docs/` (Current Milestone) |
| **1** | Core Refactoring | `jarvis/` package, config (`JARVIS_DATA_DIR`), logging, `pytest` baseline |
| **2** | AI Brain | Model Router, multilingual prompt, intent router |
| **3** | Voice Engine | `openWakeWord`, `faster-whisper` CUDA/CPU parity, interruptible TTS |
| **4** | Memory Engine | Scoped sessions, SQLite schema v2, ChromaDB RAG with citations |
| **5** | Tool System | Tool Registry, `PermissionGuard`, Tier 0–3 enforcement, audit log |
| **6** | Computer Vision | On-demand `llava`/OCR with privacy indicator |
| **7** | PC Intelligence | `pywinauto` / Playwright automation with allowlists |
| **8** | Web Intelligence | Live search + summarization with source & date citations |
| **9** | Developer Assistant | GitHub, Docker, K8s, AWS, VS Code tools (confirmed writes) |
| **10** | Futuristic Desktop UI | PySide6 HUD, animated orb, metrics & memory dashboard |
| **11** | Android App | Paired remote voice/chat client & notifications |
| **12** | Testing & Hardening | Unit/integration tests, Strix security audit, performance profiling |
| **13** | Deployment | PyInstaller build, auto-update, backup & restore |
