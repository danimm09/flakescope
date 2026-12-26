class RunVarianceError(Exception):
    """Base exception for expected RunVariance errors."""


class ConfigurationError(RunVarianceError):
    """Raised when project configuration is invalid."""


class StorageError(RunVarianceError):
    """Raised when persistence fails."""


class ExecutionError(RunVarianceError):
    """Raised when test execution cannot be started."""


class JUnitImportError(RunVarianceError):
    """Raised when a JUnit XML report cannot be imported safely."""
