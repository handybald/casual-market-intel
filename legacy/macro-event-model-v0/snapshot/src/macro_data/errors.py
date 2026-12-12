"""Domain-specific failures with actionable messages."""


class DataSourceError(RuntimeError):
    """A source request failed or returned an unusable response."""


class MissingCredentialError(DataSourceError):
    """A required credential was not configured."""

