"""Audit error types. Messages carry reason codes and structural detail only (paths, column names,
types, counts) -- never a market value."""
from __future__ import annotations

from .contract import EXECUTION_FAILED, REFUSED, STOP_INTEGRITY


class AuditError(Exception):
    status = EXECUTION_FAILED

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{self.status} [{code}] {detail}".rstrip())


class AuditStop(AuditError):
    """STOP-INTEGRITY: an input or contract integrity failure. A failed manifest is published."""
    status = STOP_INTEGRITY


class ForbiddenColumn(AuditStop):
    def __init__(self, columns, label: str):
        super().__init__("forbidden_column_request", f"{sorted(columns)} are not allowlisted for {label}")


class AuditRefused(AuditError):
    """Refused before any input byte is read. Nothing is published."""
    status = REFUSED


class OutputError(AuditError):
    """Output could not be published atomically; nothing partial is left behind."""
    status = EXECUTION_FAILED


class DataAccessDenied(PermissionError):
    """The audit-hook guard refused to open a non-allowlisted path (defense in depth only)."""
