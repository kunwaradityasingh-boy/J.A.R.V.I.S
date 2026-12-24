# Testing Strategy — J.A.R.V.I.S. 2.0

1. **Unit Tests (`pytest`):**
   - Config & path resolution, `MemoryDB` CRUD, `PermissionGuard` tier enforcement, `LocalRAG` chunking/retrieval, and `handle_system_command` routing.
2. **Integration Tests:**
   - FastAPI `/health`, `/auth/pair`, `/chat/stream` (mocked Ollama), and `/tools/confirm` flows.
3. **Code Quality:**
   - `ruff check` (linting/formatting) and `mypy` (type checking) before every merge.
4. **Security Testing:**
   - Prompt injection, unauthenticated access, and path traversal tests, supplemented by **Strix** security testing (not as a replacement for `pytest`).
5. **Regression Rule:**
   - Existing v1.0 working features must pass parity tests before legacy files are retired.
