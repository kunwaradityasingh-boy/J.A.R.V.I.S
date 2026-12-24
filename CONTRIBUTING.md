# Contributing to J.A.R.V.I.S.

Thank you for contributing to **J.A.R.V.I.S. 3.0**.

## Workflow
1. Create a focused branch from `main` (e.g., `feat/voice-wakeword`, `fix/api-auth`).
2. Keep changes minimal and scoped. Do not modify or delete legacy entrypoints without regression test parity.
3. Follow Conventional Commits (`feat:`, `fix:`, `perf:`, `docs:`, `test:`, `chore:`).
4. Run the test suite before opening a PR:
   ```powershell
   .venv\Scripts\python.exe -m pytest tests/ -v
   ```

## Security Guidelines
- Never commit `.env`, API tokens, credentials, or `jarvis_memory.db`.
- Register all new tools in `jarvis/tools/registry.py` with an explicit `RiskTier` (`0`–`3`).
- Validate external URLs with `validate_https_url()` (SSRF protection) and scope file operations to `SafeFileManager`.
- See [SECURITY.md](SECURITY.md) and [docs/TOOL_PERMISSION_MATRIX.md](docs/TOOL_PERMISSION_MATRIX.md).
