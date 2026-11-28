"""Errors which can be displayed by the CLI without a traceback."""


class ORDiscoveryError(Exception):
    """Base application error."""


class ConfigurationError(ORDiscoveryError):
    """Invalid environment or dotenv configuration."""


class DataImportError(ORDiscoveryError):
    """A source file cannot be imported."""


class OptionalDependencyError(DataImportError):
    """An optional importer dependency is not installed."""


class LLMError(ORDiscoveryError):
    """A model call failed or returned an unsupported response."""

