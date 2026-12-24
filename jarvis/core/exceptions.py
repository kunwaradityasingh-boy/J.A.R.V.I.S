"""Custom exception hierarchy for J.A.R.V.I.S. 2.0."""


class JarvisError(Exception):
    """Base exception for all J.A.R.V.I.S. errors."""


class ConfigError(JarvisError):
    """Raised when configuration or environment setup is invalid."""


class PermissionDeniedError(JarvisError):
    """Raised when a tool or action is blocked by the Permission Matrix."""


class ToolExecutionError(JarvisError):
    """Raised when an allowed tool fails during execution."""


class LLMConnectionError(JarvisError):
    """Raised when the local or cloud LLM backend is unreachable."""
