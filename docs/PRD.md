# Product Requirements Document (PRD) — J.A.R.V.I.S. 2.0

**Product Name:** J.A.R.V.I.S. (Just A Rather Very Intelligent System)  
**Vision:** An AI-powered, local-first, multimodal personal operating assistant with secure automation, persistent memory, and cross-device intelligence across Windows PC, Web, and Android.

## 1. Core Identity & Principles
1. **Intelligent:** Understands context, active window, and multi-step intent rather than just keyword matching.
2. **Autonomous (Bounded):** Executes multi-step tasks strictly within a Tool Permission System and user confirmation gates.
3. **Personal:** Learns user preferences, projects, routines, and workflows.
4. **Cross-Platform:** Windows-first core with Web dashboard and Android remote companion.
5. **Private:** Local-first data storage, encrypted credentials, and explicit permissions for mic/camera/screen.

## 2. Target Hardware Baseline
- **OS:** Windows 11 (Windows-first)
- **CPU:** Intel Core i5-12450H
- **RAM:** 16 GB
- **GPU:** NVIDIA RTX 2050 (4 GB VRAM)
- **Constraint:** Lightweight/quantized local models (`qwen2.5:3b`, `whisper-small`), on-demand heavy vision models (`llava`), optional cloud fallback.

## 3. Existing Baseline (v1.0)
- CLI Voice Assistant (`jarvis.py`)
- Desktop Tkinter App (`jarvis_app.py`)
- FastAPI Web UI (`jarvis_web.py`)
- SQLite Memory & System Utilities (`jarvis_features.py`)
- LocalRAG, Proactive Watcher, & Agent (`jarvis_pro.py`)

## 4. 12-Module Roadmap Scope
1. Advanced AI Brain (Multi-LLM, Model Router, Multilingual Hindi/English/Hinglish)
2. Advanced Voice Intelligence (Wake-word, interruption, noise cancellation, offline TTS/STT)
3. Computer Vision (Screen/camera analysis with explicit permission indicators)
4. Smart PC Automation (App/file/VS Code/browser/settings control with undo/audit)
5. Long-Term Memory (Structured SQLite + Vector DB: Profile, Conversation, Knowledge, Project, Task, Semantic, Episodic)
6. Internet Intelligence (Live search, summarization, citations with source & date)
7. Developer Assistant (GitHub, Docker, K8s, AWS, terminal with destructive-action confirmation)
8. Personal Productivity (Calendar, reminders, to-do, daily briefing, notes)
9. Security & Privacy (Auth, RBAC, tool allowlist, audit logs, prompt-injection defense, emergency stop)
10. Futuristic Interface (Animated Orb, HUD, metrics, memory dashboard)
11. Proactive Intelligence (Configurable thresholds for battery, CPU, RAM, meetings, CI)
12. Multi-Device Ecosystem (PC + Web + Android with per-device auth)
