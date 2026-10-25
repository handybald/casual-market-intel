"""Acquisition error types. Messages carry reason codes and structural detail only (status codes,
field names, counts, interval ids) -- never a credential, a header value, a response body or a price."""
from __future__ import annotations


class AcquisitionError(Exception):
    kind = "error"

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{self.kind} [{code}] {detail}".rstrip())


class AcquisitionRefused(AcquisitionError):
    """Refused before any HTTP attempt. Nothing is requested and nothing is written."""
    kind = "REFUSED"


class AcquisitionAbort(AcquisitionError):
    """An abort condition of Appendix P4.4: no further attempts; verdict NOT VERIFIED; artifacts kept."""
    kind = "ABORT"


class SnapshotNotVerified(AcquisitionError):
    """A snapshot that is not VERIFIED (or whose identities do not re-verify) is never accepted."""
    kind = "NOT VERIFIED"


class OutputError(AcquisitionError):
    """An artifact could not be written write-once (e.g. the path exists)."""
    kind = "OUTPUT"


class TransportFailure(Exception):
    """A classified attempt failure without an accepted HTTP response.

    `transport_class` is a key of contract.TRANSPORT_CLASSES; `action` is contract.RETRY or ABORT."""

    def __init__(self, transport_class: str, action: str, partial=None):
        self.transport_class = transport_class
        self.action = action
        self.partial = partial          # transport.PartialResponse: status line and headers already received
        super().__init__(f"{transport_class} ({action})")

    def with_partial(self, partial) -> "TransportFailure":
        """The same failure, carrying the response status/headers that were received before it."""
        if partial is None or self.partial is not None:
            return self
        return TransportFailure(self.transport_class, self.action, partial)


class SchemaViolation(Exception):
    """A response that is valid JSON but violates the documented schema or the interval contract.
    Always an abort (P4.4)."""

    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.detail = detail
        super().__init__(f"{code} {detail}".rstrip())


class InvalidJson(Exception):
    """A response body that is not valid UTF-8 JSON. Retryable (P4.4)."""


class WorkerFault(Exception):
    """A local failure of the supervised attempt worker (protocol violation, oversize IPC, crash, spawn
    failure, or a worker whose termination could not be confirmed). Never a provider outcome; always an
    abort, so no further HTTP attempt can start while a worker might still be alive."""

    def __init__(self, code: str, partial=None):
        self.code = code
        self.partial = partial          # header evidence already accepted from the worker, if any
        super().__init__(code)
