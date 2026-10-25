"""Injectable HTTP transport and the approved transport-error classification (Appendix P4.4).

`Transport.get(url, headers, timeout_s, max_bytes)` returns an `HttpResponse` or raises
`TransportFailure(transport_class, action)`. ANY other exception escaping a transport is treated by the
acquisition as `transport_unclassified` (abort): unrecognized failures fail closed and are never retried.

The selected client is `requests` 2.32.5 over `urllib3` 2.6.3 (bound as Stage-A dependency versions).
`RequestsTransport` is the only real network client; in a real run it executes only inside the supervised
worker process of each attempt (worker.py), launched only after the authorization gate has passed. Tests
use fake transports and never open a network socket.

EXACT EXCEPTION MAPPING (`classify_transport_exception`). The exception, its `args`, a urllib3
`MaxRetryError.reason`, `__cause__` and `__context__` are searched breadth-first (bounded) and the first
matching rule wins, in this order:
   1. ssl.SSLCertVerificationError anywhere                          -> tls_certificate_verification_failed  ABORT
   2. requests.exceptions.SSLError, urllib3.exceptions.SSLError or
      ssl.SSLError anywhere                                           -> tls_error_unclassified               ABORT
   3. socket.gaierror with errno EAI_AGAIN                           -> dns_transient                        RETRY
      socket.gaierror with errno EAI_NONAME, EAI_FAIL or EAI_NODATA  -> dns_permanent                        ABORT
      any other socket.gaierror, or urllib3 NameResolutionError
      without a gaierror cause                                        -> dns_unclassified                     ABORT
   4. ConnectionRefusedError anywhere                                -> connection_refused                   RETRY
   5. ConnectionResetError anywhere                                  -> connection_reset                     RETRY
   6. requests.exceptions.ConnectTimeout, or urllib3 ConnectTimeoutError
      that is NOT a NewConnectionError                                -> connection_timeout                   RETRY
      (urllib3 2.x makes NewConnectionError a subclass of ConnectTimeoutError; a NewConnectionError is
       classified only through rules 3-5 and otherwise falls through to rule 9)
   7. requests.exceptions.ReadTimeout, urllib3 ReadTimeoutError,
      socket.timeout, or the 30 s total deadline                      -> attempt_timeout                      RETRY
   8. http.client.IncompleteRead (includes urllib3 IncompleteRead and
      InvalidChunkLength) anywhere, or a body shorter than its
      Content-Length                                                  -> truncated_body                       RETRY
   9. anything else (incl. ProxyError, TooManyRedirects, InvalidURL,
      ContentDecodingError, a bare NewConnectionError, unknown OSError) -> transport_unclassified            ABORT
A permanent DNS error is never classified as transient by default.

Other transport-level decisions (P4.9 items 10-11):
  * `Accept-Encoding: identity` is sent and the body is read with `decode_content=False`, so the stored
    bytes are exactly the HTTP entity body. A response with a non-identity Content-Encoding is returned
    flagged and aborts the acquisition (`unexpected_content_encoding`).
  * redirects are not followed (3xx aborts as an undocumented status); `trust_env=False`, so no proxy,
    .netrc or environment CA override applies; certificate verification is always on (requests/certifi).
  * the 30 s total timeout is ENFORCED BY THE PARENT (worker.SupervisedTransport): every real attempt runs
    RequestsTransport inside its own worker process, which is terminated at the deadline, so a blocked
    getaddrinfo, a slow TLS handshake, slow headers or an endless body cannot extend the attempt. Inside
    the worker, as defence in depth only, urllib3 `Timeout(total=30)` bounds connect plus header read, the
    socket timeout is lowered to the remaining time before each body chunk and the deadline is re-checked.
    The acquisition additionally classifies ANY attempt whose measured duration exceeds 30 s as
    `attempt_timeout`, whatever it returned.
"""
from __future__ import annotations

import errno as _errno
import http.client
import socket
import ssl
import time
from dataclasses import dataclass, field
from typing import Callable, Iterator, List, Mapping, Optional, Protocol

from . import contract as C
from .errors import TransportFailure

RESPONSE_HEADERS = ("content-length", "content-encoding", "x-ratelimit-limit", "x-ratelimit-remaining",
                    "x-ratelimit-reset", "retry-after")
_PERMANENT_EAI = tuple(getattr(socket, n) for n in ("EAI_NONAME", "EAI_FAIL", "EAI_NODATA") if hasattr(socket, n))


@dataclass(frozen=True)
class PartialResponse:
    """A response whose status line and headers were received but whose body did not complete (timeout,
    truncation, reset, worker termination). Never a success: it only carries the header evidence (P4.4 R and
    provider reset) to the engine. `received_mono` is the supervisor's monotonic receipt time, if known."""
    status: int
    headers: Mapping[str, str] = field(default_factory=dict)   # lower-case names, RESPONSE_HEADERS only
    received_mono: Optional[float] = None


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes                                  # empty when too_large
    headers: Mapping[str, str] = field(default_factory=dict)   # lower-case names, RESPONSE_HEADERS only
    too_large: bool = False


class Transport(Protocol):
    def get(self, url: str, headers: Mapping[str, str], timeout_s: float, max_bytes: int) -> HttpResponse: ...


def failure(transport_class: str) -> TransportFailure:
    return TransportFailure(transport_class, C.TRANSPORT_CLASSES[transport_class])


def _chain(exc: BaseException, limit: int = 64) -> List[BaseException]:
    seen, out, todo = set(), [], [exc]
    while todo and len(out) < limit:
        e = todo.pop(0)
        if id(e) in seen:
            continue
        seen.add(id(e))
        out.append(e)
        nxt = [a for a in getattr(e, "args", ()) if isinstance(a, BaseException)]
        for attr in ("reason", "__cause__", "__context__"):
            v = getattr(e, attr, None)
            if isinstance(v, BaseException):
                nxt.append(v)
        todo.extend(nxt)
    return out


def classify_transport_exception(exc: BaseException) -> TransportFailure:
    import requests.exceptions as rexc
    import urllib3.exceptions as uexc

    chain = _chain(exc)
    has = lambda *types: any(isinstance(e, types) for e in chain)  # noqa: E731
    if has(ssl.SSLCertVerificationError):
        return failure("tls_certificate_verification_failed")
    if has(rexc.SSLError, uexc.SSLError, ssl.SSLError):
        return failure("tls_error_unclassified")
    gai = [e for e in chain if isinstance(e, socket.gaierror)]
    if gai:
        code = gai[0].errno if gai[0].errno is not None else (gai[0].args[0] if gai[0].args else None)
        if code == socket.EAI_AGAIN:
            return failure("dns_transient")
        if code in _PERMANENT_EAI:
            return failure("dns_permanent")
        return failure("dns_unclassified")
    if has(uexc.NameResolutionError):
        return failure("dns_unclassified")
    if has(ConnectionRefusedError) or any(isinstance(e, OSError) and e.errno == _errno.ECONNREFUSED for e in chain):
        return failure("connection_refused")
    if has(ConnectionResetError) or any(isinstance(e, OSError) and e.errno == _errno.ECONNRESET for e in chain):
        return failure("connection_reset")
    if has(rexc.ConnectTimeout) or any(isinstance(e, uexc.ConnectTimeoutError)
                                       and not isinstance(e, uexc.NewConnectionError) for e in chain):
        return failure("connection_timeout")
    if has(rexc.ReadTimeout, uexc.ReadTimeoutError, socket.timeout):
        return failure("attempt_timeout")
    if has(http.client.IncompleteRead):
        return failure("truncated_body")
    return failure("transport_unclassified")


TRANSPORT_EXCEPTION_MAPPING = __doc__   # the documented mapping is part of the frozen code


class RequestsTransport:
    """The only real network client (requests/urllib3). In a real run it is constructed only inside a
    supervised worker process (worker.real_http_get); tests drive it with fake sessions or with synthetic
    worker targets whose resolver and sockets are local stubs."""

    def __init__(self, session_factory: Optional[Callable[[], object]] = None,
                 clock: Callable[[], float] = time.monotonic,
                 on_headers: Optional[Callable[[int, Mapping[str, str]], None]] = None):
        """`on_headers(status, headers)` is called after the status line and headers are received and BEFORE any
        body byte is read (the worker uses it to hand the header evidence to the parent and wait for its
        acknowledgement). Anything it raises propagates; the body is then never read."""
        import requests
        import urllib3
        self._urllib3 = urllib3
        self._on_headers = on_headers
        session = session_factory() if session_factory is not None else requests.Session()
        session.trust_env = False                      # no proxies, .netrc or env CA bundles
        self._session = session
        self._clock = clock

    def get(self, url, headers, timeout_s, max_bytes) -> HttpResponse:
        start = self._clock()
        deadline = start + float(timeout_s)
        hdrs = dict(headers)
        hdrs["Accept-Encoding"] = "identity"
        try:
            resp = self._session.get(url, headers=hdrs, stream=True, allow_redirects=False, verify=True,
                                     timeout=self._urllib3.Timeout(total=float(timeout_s)))
        except TransportFailure:
            raise
        except Exception as exc:  # noqa: BLE001 -- every client exception is classified, unknown ones abort
            raise classify_transport_exception(exc) from None
        try:
            names = {k.lower(): v for k, v in resp.headers.items() if k.lower() in RESPONSE_HEADERS}
            partial = PartialResponse(int(resp.status_code), dict(names))
        except Exception as exc:  # noqa: BLE001
            resp.close()
            raise classify_transport_exception(exc) from None
        if self._on_headers is not None:
            try:
                self._on_headers(partial.status, dict(partial.headers))   # before the body; may refuse
            except BaseException:
                resp.close()
                raise
        try:
            chunks, size = [], 0
            for chunk in self._stream(resp, deadline):
                size += len(chunk)
                if size > max_bytes:
                    return HttpResponse(resp.status_code, b"", names, too_large=True)
                chunks.append(chunk)
            body = b"".join(chunks)
            declared = names.get("content-length")
            if declared is not None and declared.isdigit() and int(declared) != len(body):
                raise failure("truncated_body")
            if self._clock() > deadline:
                raise failure("attempt_timeout")
            return HttpResponse(resp.status_code, body, names)
        except TransportFailure as tf:
            raise tf.with_partial(partial) from None          # the received headers are never discarded
        except Exception as exc:  # noqa: BLE001
            raise classify_transport_exception(exc).with_partial(partial) from None
        finally:
            try:
                resp.close()
            except Exception:  # noqa: BLE001
                pass

    def _stream(self, resp, deadline: float) -> Iterator[bytes]:
        raw = resp.raw
        while True:
            remaining = deadline - self._clock()
            if remaining <= 0:
                raise failure("attempt_timeout")
            sock = getattr(getattr(raw, "connection", None), "sock", None)
            if sock is not None:
                try:
                    sock.settimeout(max(0.001, remaining))
                except OSError:
                    pass
            chunk = raw.read(65536, decode_content=False)
            if not chunk:
                return
            yield chunk
