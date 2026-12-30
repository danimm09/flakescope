class FlakeScopeError(Exception):
    """Base exception for expected FlakeScope errors."""


class ConfigurationError(FlakeScopeError):
    """Raised when project configuration is invalid."""


class StorageError(FlakeScopeError):
    """Raised when persistence fails."""


class ExecutionError(FlakeScopeError):
    """Raised when test execution cannot be started."""


class JUnitImportError(FlakeScopeError):
    """Raised when a JUnit XML report cannot be imported safely."""
