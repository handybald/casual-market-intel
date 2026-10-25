"""Synthetic targets for supervised worker processes (M4-v2 acquisition tests only).

Each function runs INSIDE a worker process launched by worker.SupervisedTransport. None of them contacts any
network: `_guard()` replaces the resolver and every connect function before anything else runs, and the
"server" side of a slow connection is a local socketpair inside the worker itself. Bar values are
arbitrary synthetic numbers. Internal client timeouts are deliberately huge (3600 s) so that only the
parent's deadline can end a blocked attempt.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from src.research.m4v2_acquisition import contract as C
from src.research.m4v2_acquisition.transport import HttpResponse, RequestsTransport, failure

_KEEP = []                       # socketpair peers kept alive for the life of the worker
NEVER = 3600.0


def _guard() -> None:
    def blocked(*a, **k):
        raise OSError("network access blocked in a synthetic worker")
    socket.socket.connect = blocked
    socket.socket.connect_ex = blocked
    socket.create_connection = blocked
    socket.getaddrinfo = blocked


def _local_peer(server=None):
    """Make urllib3 'connect' to one end of a local socketpair; `server(peer)` runs in a thread."""
    import urllib3.util.connection as uconn
    a, b = socket.socketpair()
    _KEEP.extend([a, b])
    uconn.create_connection = lambda *args, **kw: a
    if server is not None:
        threading.Thread(target=server, args=(b,), daemon=True).start()


def _read_request(peer) -> None:
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = peer.recv(65536)
        if not chunk:
            return
        data += chunk


def _log(spec, event: str, **kw) -> None:
    d = spec["headers"].get("X-Synthetic-Dir")
    if d:
        with open(Path(d) / "calls.log", "a") as fh:
            fh.write(json.dumps(dict(kw, event=event, url=spec["url"], pid=os.getpid(), mono=time.monotonic(),
                                     wall=time.time())) + "\n")


# --- deadline scenarios -------------------------------------------------------------------------------------------
def blocking_dns(spec):
    """getaddrinfo() never returns (a blocked resolver), on the real requests/urllib3 path."""
    _guard()

    def resolver(*a, **k):
        _log(spec, "dns_blocked", host=a[0] if a else None)
        time.sleep(NEVER)
    socket.getaddrinfo = resolver
    return RequestsTransport().get("https://dns-blocked.invalid/v2/stocks/bars?x=1", {}, NEVER, spec["max_bytes"])


def slow_headers(spec):
    """The connection is established but no response header ever arrives."""
    _guard()
    _local_peer(lambda peer: (_read_request(peer), _log(spec, "request_received"), time.sleep(NEVER)))
    return RequestsTransport().get("http://slow-headers.invalid/v2/stocks/bars?x=1", {}, NEVER, spec["max_bytes"])


def stalled_body(spec):
    """Headers arrive (Content-Length: 100000), the body never does."""
    _guard()

    def server(peer):
        _read_request(peer)
        peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 100000\r\n\r\n{")
        _log(spec, "headers_sent")
        time.sleep(NEVER)
    _local_peer(server)
    return RequestsTransport().get("http://stalled-body.invalid/v2/stocks/bars?x=1", {}, NEVER, spec["max_bytes"])


def endless_small_chunks(spec):
    """A never-ending chunked body of tiny chunks every 20 ms: no single read ever times out."""
    _guard()

    def server(peer):
        _read_request(peer)
        peer.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n")
        k = 0
        while True:
            peer.sendall(b"a\r\n0123456789\r\n")
            k += 1
            if k % 10 == 0:
                _log(spec, "chunks_sent", chunks=k)
            time.sleep(0.02)
    _local_peer(server)
    return RequestsTransport().get("http://endless.invalid/v2/stocks/bars?x=1", {}, NEVER, spec["max_bytes"])


def ignore_sigterm(spec):
    """A worker that does not exit cooperatively: SIGTERM is ignored, only SIGKILL ends it."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    _log(spec, "start")
    time.sleep(NEVER)


def grandchild(spec):
    """A worker that leaves a child process behind in its process group (request leakage probe)."""
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"])
    _log(spec, "grandchild", child_pid=child.pid)
    time.sleep(NEVER)


def exit_late(spec):
    """Sends a complete, valid result frame but never exits."""
    from src.research.m4v2_acquisition.worker import response_frame
    frame = response_frame(HttpResponse(200, b'{"bars":{},"next_page_token":null}', {}))
    os.write(1, frame)
    time.sleep(NEVER)


# --- protocol scenarios --------------------------------------------------------------------------------------------
def oversize_ipc(spec):
    junk = b"x" * 65536
    for _ in range(64):                       # 4 MiB > the 2 MiB + metadata cap
        os.write(1, junk)
    time.sleep(NEVER)


def garbage_frame(spec):
    os.write(1, b"not a worker frame")
    os._exit(0)


def crash(spec):
    os._exit(3)


def connection_reset(spec):
    raise failure("connection_reset")


def unknown_error(spec):
    raise RuntimeError("synthetic unknown failure")


def echo_headers(spec):
    """Returns the received header NAMES (never values) and the deadline it was given, as the body."""
    payload = {"header_names": sorted(spec["headers"]), "timeout_s": spec["timeout_s"],
               "env_credentials": [v for v in C.CREDENTIAL_ENV_VARS if v in os.environ]}
    return HttpResponse(200, json.dumps(payload, sort_keys=True).encode(), {"X-RateLimit-Remaining": "199"})


# --- synthetic pages for the engine ---------------------------------------------------------------------------------
def _page(spec) -> HttpResponse:
    from tests._m4v2_acquisition_fakes import bar, body
    from src.research.m4v2_acquisition.universe import parse_cluster_id
    q = dict(parse_qsl(urlsplit(spec["url"]).query, keep_blank_values=True))
    first = parse_cluster_id(q["start"])
    bars = [bar(first + 60 * k, k) for k in range(C.N_OFFSETS)]
    return HttpResponse(200, body(q["symbols"], bars, None), {"x-ratelimit-remaining": "199"})


def scripted(spec):
    """Behaviour per occurrence of the URL, from <X-Synthetic-Dir>/scenario.json: {"<url>": ["block", "ok"]};
    unlisted occurrences are "ok". Every call is logged (start / end, worker monotonic clock)."""
    _guard()
    d = Path(spec["headers"]["X-Synthetic-Dir"])
    log = d / "calls.log"
    n = sum(1 for ln in log.read_text().splitlines() if json.loads(ln)["url"] == spec["url"]
            and json.loads(ln)["event"] == "start") if log.exists() else 0
    _log(spec, "start", n=n + 1)
    plan = json.loads((d / "scenario.json").read_text()).get(spec["url"], [])
    action = plan[n] if n < len(plan) else "ok"
    if action == "block":
        time.sleep(NEVER)
    if action.startswith("headers_stall:"):                 # 503 + Retry-After: <s>, then the body never comes
        spec["_on_headers"](503, {"retry-after": action.split(":", 1)[1]})
        _log(spec, "headers_acknowledged", n=n + 1)
        time.sleep(NEVER)
    if action == "503":
        _log(spec, "end", n=n + 1)
        return HttpResponse(503, b'{"message":"synthetic"}', {})
    resp = _page(spec)
    _log(spec, "end", n=n + 1)
    return resp


# --- launch / readiness scenarios (R3) ------------------------------------------------------------------------------
def delayed_ready(spec):
    """Readiness is delayed by 1 s during launch; the attempt itself is instantaneous."""
    return echo_headers(spec)


delayed_ready.m4v2_prepare = lambda: time.sleep(1.0)


def blocked_ready(spec):
    """Launch never completes: the readiness handshake blocks forever."""
    return echo_headers(spec)


blocked_ready.m4v2_prepare = lambda: time.sleep(NEVER)


# --- one-shot readiness channel scenarios (R4) -----------------------------------------------------------------------
# Each scenario writes to the dedicated readiness descriptor (worker.worker_main passes it to `m4v2_readiness`).
# The target itself only records that it ran, in an events file keyed by the launch nonce, so a test can prove
# that NO target execution follows a rejected readiness. Events live in /tmp (the worker has no TMPDIR).
_SEEN = {}
EVENTS_DIR = Path("/tmp")


def events_path(nonce: str) -> Path:
    return EVENTS_DIR / f"m4v2-readiness-events-{nonce}.log"


def _note(event: str) -> None:
    with open(events_path(_SEEN.get("nonce", "unknown")), "a") as fh:
        fh.write(event + "\n")


def _emit(writes, close=True, descendant=False):
    def emit(fd, nonce):
        from src.research.m4v2_acquisition.worker import ready_line
        _SEEN["nonce"] = nonce
        if descendant:                                   # a child keeps the channel open (no EOF ever)
            child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"], pass_fds=(fd,))
            _note(f"descendant {child.pid}")
        for w in writes(ready_line(nonce)):
            if isinstance(w, float):
                time.sleep(w)
            else:
                os.write(fd, w)
        if close:
            os.close(fd)
    return emit


def _readiness_target(writes, close=True, descendant=False):
    def target(spec):
        _note("target_started")
        return echo_headers(spec)
    target.m4v2_readiness = _emit(writes, close, descendant)
    return target


ready_exact = _readiness_target(lambda line: [line])
ready_exact_in_pieces = _readiness_target(lambda line: [line[:5], 0.05, line[5:]])
ready_extra_same_write = _readiness_target(lambda line: [line + b"X"])          # the Codex counterexample
ready_extra_separate_write = _readiness_target(lambda line: [line, b"X"])
ready_extra_delayed = _readiness_target(lambda line: [line, 0.3, b"X"])
ready_prefix_without_eof = _readiness_target(lambda line: [line], close=False)
ready_truncated = _readiness_target(lambda line: [line[:-5]])
ready_wrong_nonce = _readiness_target(lambda line: [line[:13] + b"0" * 32 + b"\n"])
ready_empty = _readiness_target(lambda line: [])
ready_descendant_holds_channel = _readiness_target(lambda line: [line], descendant=True)
forged_ready = ready_wrong_nonce


# --- strict IPC scenarios (R3) ----------------------------------------------------------------------------------------
def _raw_frame(meta: bytes, body: bytes = b"") -> None:
    from src.research.m4v2_acquisition.worker import MAGIC
    os.write(1, MAGIC + b"%010d\n" % len(meta) + meta + body)
    os._exit(0)


def duplicate_status_frame(spec):
    _raw_frame(b'{"body_bytes":0,"headers":{},"kind":"response","status":503,"status":200,"too_large":false}')


# --- headers received, then the body stalls (D12-C-R1) ---------------------------------------------------------------
def _stalling_server(status_line: bytes, header_lines: bytes):
    def server(peer):
        _read_request(peer)
        peer.sendall(status_line + b"\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n" + header_lines
                     + b"\r\n{")
        time.sleep(NEVER)
    return server


def real_503_headers_then_stall(spec):
    """The real requests/urllib3 path: 503 + Retry-After: 40 arrive, the body never completes; the parent's
    hard deadline ends the attempt."""
    _guard()
    _local_peer(_stalling_server(b"HTTP/1.1 503 Service Unavailable", b"Retry-After: 40\r\n"))
    return RequestsTransport(on_headers=spec.get("_on_headers")).get(
        "http://stall.invalid/v2/stocks/bars?x=1", {}, NEVER, spec["max_bytes"])


def real_503_headers_then_body_timeout(spec):
    """As above, but the transport's own (ordinary) body timeout fires first (1 s), inside the worker."""
    _guard()
    _local_peer(_stalling_server(b"HTTP/1.1 503 Service Unavailable", b"Retry-After: 40\r\n"))
    return RequestsTransport(on_headers=spec.get("_on_headers")).get(
        "http://stall.invalid/v2/stocks/bars?x=1", {}, 1.0, spec["max_bytes"])



# --- header evidence handed to the parent before the body (D12-C-R1) -------------------------------------------------
def headers_then_stall(spec):
    spec["_on_headers"](503, {"retry-after": "40", "set-cookie": "SECRET-COOKIE"})
    _log(spec, "headers_acknowledged")
    time.sleep(NEVER)


def headers_429_reset_then_stall(spec):
    spec["_on_headers"](429, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(int(time.time()) + 600)})
    time.sleep(NEVER)


def headers_then_crash(spec):
    spec["_on_headers"](503, {"retry-after": "40"})
    os._exit(3)


def headers_then_body(spec):
    spec["_on_headers"](503, {"retry-after": "40"})
    _log(spec, "body_read")
    return HttpResponse(503, b'{"message":"synthetic"}', {"retry-after": "40"})


def headers_then_contradicting_result(spec):
    spec["_on_headers"](503, {"retry-after": "40"})
    return HttpResponse(200, b'{"bars":{},"next_page_token":null}', {})


def _raw_headers_frame(meta: bytes) -> None:
    from src.research.m4v2_acquisition.worker import HEADERS_MAGIC
    os.write(1, HEADERS_MAGIC + b"%010d\n" % len(meta) + meta)


def headers_frame_duplicate_status(spec):
    _raw_headers_frame(b'{"headers":{},"kind":"headers","nonce":"' + spec["nonce"].encode() + b'","status":503,"status":200}')
    time.sleep(NEVER)


def headers_frame_wrong_nonce(spec):
    _raw_headers_frame(b'{"headers":{},"kind":"headers","nonce":"' + b"0" * 32 + b'","status":503}')
    time.sleep(NEVER)


def headers_frame_extra_field(spec):
    _raw_headers_frame(b'{"body":"x","headers":{},"kind":"headers","nonce":"' + spec["nonce"].encode() + b'","status":503}')
    time.sleep(NEVER)


def headers_frame_truncated_then_stall(spec):
    from src.research.m4v2_acquisition.worker import headers_frame
    frame = headers_frame(spec["nonce"], 503, {"retry-after": "40"})
    os.write(1, frame[: len(frame) // 2])
    time.sleep(NEVER)


# --- D12-C-R2 scenarios ----------------------------------------------------------------------------------------------
def real_503_received_then_pause_before_ipc(spec):
    """Codex counterexample: requests receives 503 + Retry-After: 40, then the worker pauses BEFORE writing any
    header-evidence byte; the parent deadline fires with no header IPC at all."""
    _guard()
    _local_peer(_stalling_server(b"HTTP/1.1 503 Service Unavailable", b"Retry-After: 40\r\n"))

    def paused(status, headers):
        _log(spec, "headers_received_not_reported", status=status)
        time.sleep(NEVER)
    return RequestsTransport(on_headers=paused).get("http://pause.invalid/v2/stocks/bars?x=1", {}, NEVER,
                                                    spec["max_bytes"])


def real_slow_headers_reported_timeout(spec):
    """A genuine, explicitly reported pre-header failure: the worker's own (shorter) timeout fires while no
    response header has arrived, and the worker reports it in a failure frame before the parent deadline."""
    _guard()
    _local_peer(lambda peer: (_read_request(peer), time.sleep(NEVER)))
    return RequestsTransport(on_headers=spec["_on_headers"]).get("http://slow.invalid/v2/stocks/bars?x=1", {}, 1.0,
                                                                 spec["max_bytes"])


def _status_then_stall(code: int):
    def target(spec):
        spec["_on_headers"](code, {"retry-after": "1"})
        _log(spec, "headers_acknowledged")
        time.sleep(NEVER)
    return target


headers_400_then_stall = _status_then_stall(400)
headers_401_then_stall = _status_then_stall(401)
headers_403_then_stall = _status_then_stall(403)
