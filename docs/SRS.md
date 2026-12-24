# Software Requirements Specification (SRS) — J.A.R.V.I.S. 2.0

## 1. Functional Requirements
- **FR-1 Multilingual AI Brain:** Auto-detect English, Hindi, and Hinglish; respond in the user's language/preference unless overridden.
- **FR-2 Voice Pipeline:** Wake-word detection (`Hey JARVIS`), VAD-based recording, interruptible TTS (`edge-tts` + SAPI fallback), and noise-tolerant STT (`faster-whisper`).
- **FR-3 Memory & RAG:** Per-user/per-device session history, structured notes, and semantic vector retrieval over local documents with source citations.
- **FR-4 Secure Tool Execution:** Intent routing + Tool Registry with Risk Tier enforcement (`TOOL_PERMISSION_MATRIX.md`).
- **FR-5 Proactive Intelligence:** Configurable background monitoring for battery, CPU, RAM, reminders, and scheduled briefings.
- **FR-6 Multi-Interface:** Unified backend serving CLI, Windows Desktop (PySide6), Web (React+TS), and Android clients.

## 2. Non-Functional Requirements
- **NFR-1 Performance:** Voice-to-first-token latency < 2.0s on local `qwen2.5:3b` + `whisper-small`.
- **NFR-2 Resource Budget:** Idle RAM < 500 MB (without vision model loaded); GPU VRAM <= 4 GB (RTX 2050).
- **NFR-3 Security:** Zero unauthenticated endpoints; all Tier 3 actions require explicit confirmation.
- **NFR-4 Portability:** Configurable `JARVIS_DATA_DIR`; no hardcoded `D:\JARVIS` paths.
