class SoliDigError(Exception):
    """Base error for user-facing SoliDig failures."""


class ConfigurationError(SoliDigError):
    """Raised when configuration is invalid."""


class AnalysisError(SoliDigError):
    """Raised when a target cannot be analyzed."""
