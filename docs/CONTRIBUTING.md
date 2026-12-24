# Contributing Guidelines — J.A.R.V.I.S.

1. **Branching & Commits:** Use clear, scoped commit messages (`feat:`, `fix:`, `docs:`, `test:`).
2. **Code Quality:** Run `pytest tests/ -v` before every commit.
3. **Security First:** Never commit API keys, tokens, or `jarvis_memory.db`. All new tools must register with `ToolRegistry` and declare a `RiskTier`.
4. **Legacy Preservation:** Do not delete legacy v1.0 entrypoints until regression tests pass on their v2/v3 replacements.
