"""Pilot error types. Messages carry reason codes and structural detail only (status codes, field
names, counts) -- never a credential, a header, a response body, a trade price or a trade size."""
from __future__ import annotations

from .contract import ACCESS_DENIED, EXECUTION_FAILED, REFUSED, STOP_INTEGRITY


class PilotError(Exception):
    status = EXECUTION_FAILED

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{self.status} [{code}] {detail}".rstrip())


class PilotRefused(PilotError):
    """Refused before any request is sent. Nothing is published."""
    status = REFUSED


class PilotStop(PilotError):
    """STOP-INTEGRITY: a specification or response-contract violation. A failed manifest is published."""
    status = STOP_INTEGRITY


class AccessDenied(PilotError):
    """HTTP 401/403 from the trades endpoint. The run stops; there is no fallback feed."""
    status = ACCESS_DENIED


class OutputError(PilotError):
    """Output could not be published atomically; nothing partial is left behind."""
    status = EXECUTION_FAILED


class IntervalIncomplete(Exception):
    """A single interval could not be fetched completely (bounded retries exhausted, page cap, repeated
    page, oversized response, request limit). Its minutes become INCONCLUSIVE; the run continues."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(reason)


class RequestLimitReached(IntervalIncomplete):
    def __init__(self):
        super().__init__("request_limit_reached")
