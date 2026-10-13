"""Inventory error types and run statuses.

Every message carries only a reason code and structural detail (column names, types, relative
paths, identifiers, counts) -- never a data value.

Run statuses (`InventoryResult.status`):
  GO-ELIGIBLE      completed inventory; E* constructed (QQQ panels may be QQQ-INFEASIBLE)
  NO GO            completed inventory; E* unsupported (§17.2 O)
  STOP-INTEGRITY   inventory invalid; an explicitly FAILED manifest is published, no E* tables
  REFUSED          configuration / authorization / root refused before any input row was read;
                   nothing is published
  EXECUTION-FAILED unexpected error or output-publication failure; nothing is published
"""
from __future__ import annotations

GO_ELIGIBLE = "GO-ELIGIBLE"
NO_GO = "NO GO"
QQQ_INFEASIBLE = "QQQ-INFEASIBLE"
STOP_INTEGRITY = "STOP-INTEGRITY"
REFUSED = "REFUSED"
EXECUTION_FAILED = "EXECUTION-FAILED"


class InventoryError(Exception):
    status = EXECUTION_FAILED

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{self.status} [{code}] {detail}".rstrip())


class InventoryStop(InventoryError):
    """STOP-INTEGRITY: an input or contract integrity failure (§17.2 O)."""
    status = STOP_INTEGRITY


class ForbiddenColumnRequest(InventoryStop):
    """A read requested a column outside the §17.1 A allowlist."""

    def __init__(self, columns, path_label: str):
        super().__init__("forbidden_column_request",
                         f"columns {sorted(columns)} are not in the allowlist for {path_label}")


class ExecutionRefused(InventoryError):
    """Refused before any input row is read (configuration, authorization, root). Nothing published."""
    status = REFUSED


class OutputPublicationError(InventoryError):
    """Outputs could not be published atomically. Nothing (partial or successful) is left behind."""
    status = EXECUTION_FAILED


class DataAccessPolicyError(PermissionError):
    """The audit-hook guard refused to open a path outside the inventory allowlist (defense in depth)."""
