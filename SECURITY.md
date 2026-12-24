# Security Policy — J.A.R.V.I.S.

## Reporting a Vulnerability
If you discover a security issue, please do **not** open a public issue with exploit details. Report it privately to the repository maintainer.

## Security Architecture
- All tool executions pass through `jarvis/tools/permissions.py` (`RiskTier` 0–3).
- Tier 3 (`DESTRUCTIVE`) actions require explicit user confirmation.
- API endpoints require `JARVIS_API_TOKEN` Bearer authentication.
- See [docs/SECURITY.md](docs/SECURITY.md) and [docs/TOOL_PERMISSION_MATRIX.md](docs/TOOL_PERMISSION_MATRIX.md) for full details.
