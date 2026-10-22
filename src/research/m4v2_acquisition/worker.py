"""Hard 30 s attempt deadline: one supervised, terminable worker process per HTTP attempt (P4.3; P4.9 item 11).

WHY A PROCESS. requests/urllib3 cannot bound a whole attempt: getaddrinfo() is not interruptible, and socket
timeouts bound single blocking operations, not their sum. A thread cannot be killed and may keep a request in
flight after its deadline. A child process can be killed, and the kernel confirms its exit.

WHY PRE-LAUNCH (R3). `subprocess.Popen` is synchronous: on macOS/CPython 3.12 (close_fds, cwd and a new session
select the fork_exec path) the parent blocks until the child has exec'd, and nothing in the parent can
supervise a deadline during that time. The launch is therefore moved OUT of the attempt:

  PHASE 1, LAUNCH (`prepare`, before the attempt; no attempt is active and no budget is used):
    * refused while any previous worker is not confirmed dead (`worker_overlap`);
    * `python -I -c <bootstrap> <code_root> <target> <nonce>` in its own session and process group, minimal
      environment (no credential, proxy or CA variable), stdin/stdout pipes, stderr discarded;
    * the worker imports its allow-listed target (and, for the real target, the HTTP stack), writes the
      exact readiness message `M4V2-READY-1 <nonce>\\n` on a DEDICATED ONE-SHOT PIPE (R4; inherited via
      pass_fds, held by no other process), CLOSES it, and then BLOCKS reading stdin. It performs no network
      operation before the start command: the only code it runs before reading the command is the import
      of allow-listed modules (no I/O) and that one write;
    * the parent reads the readiness pipe UNTIL EOF within `launch_timeout_s` and accepts only if the
      complete message equals the expected bytes. Any extra byte (same or later write), a truncated or
      wrong message, EOF without a message, or no EOF before the timeout is a rejection: the worker group is
      terminated and its exit confirmed, no start command is ever sent, and WorkerFault
      `worker_launch_timeout` / `worker_launch_failed` aborts the acquisition. The readiness channel is
      separate from the result channel (stdout), so readiness bytes can never be confused with a result. A launched worker is owned (pid, group) from the moment
      Popen returns; until then no worker exists that could act.
  PHASE 2, ATTEMPT (`get`, after the engine has recorded the attempt start):
    * `get` never launches: without a ready worker it refuses (`worker_not_ready`, abort);
    * the 30 s deadline (monotonic) starts BEFORE the start command is written, i.e. before the worker may
      begin DNS, TCP, TLS, headers or the body; launch time is not part of the attempt and cannot extend it;
    * the start command (the request frame) carries the launch nonce and target and is validated by the
      worker; the worker then arms a kernel alarm at ceil(timeout)+1 s (SIGALRM, default action: process
      termination), so even a worker whose parent died cannot outlive its attempt;
    * the result frame is read with select() and non-blocking I/O; the parent never blocks past the deadline;
    * at the deadline, on oversize or malformed IPC and on ANY exception (KeyboardInterrupt included) the
      process group receives SIGTERM, then SIGKILL after `term_grace_s`; the worker must be reaped and the
      group empty within `reap_timeout_s`. Otherwise WorkerFault `worker_termination_unconfirmed` (abort), and
      every later prepare/get is refused (`worker_overlap`);
    * a result counts only if the complete frame arrived AND the worker exited with status 0 before the
      deadline; a worker still alive at the deadline is an `attempt_timeout`, whatever it already sent.
  CLEANUP time (outcome decided -> exit confirmed) is reported separately (`cleanup_s`) from the HTTP
  execution time (start command -> outcome), which is what the 30 s deadline bounds.
Terminating the local worker proves only that THIS machine sends and receives nothing further for that
attempt. It does not prove that the provider canceled, or never processed, a request it had received.

IPC. Readiness: exact bytes then EOF on its own one-shot pipe. Start command (parent -> worker): strict JSON with exactly the keys target,
nonce, url, headers, timeout_s, max_bytes. Result (worker -> parent): MAGIC, 10 ASCII digits giving the
metadata length, LF, strict JSON metadata, exactly `body_bytes` raw body bytes, EOF. Every JSON message is
decoded by serialize.strict_json_loads (duplicate keys rejected at every depth, non-finite numbers
rejected) and matched against its exact schema; any deviation is `worker_protocol_error` (abort).

TARGETS. A worker runs exactly one allowed target: REAL_TARGET (requests/urllib3 through RequestsTransport,
for the canonical Alpaca bars URL only) or a synthetic test target of `tests._m4v2_worker_targets`. A
SupervisedTransport for REAL_TARGET can only be constructed with the RealExecutionGrant that
authorization.authorize_real returns after every Stage-A check has passed; constructing it starts nothing.
"""
from __future__ import annotations

import importlib
import json
import math
import os
import re
import secrets
import select
import signal
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Mapping, Optional, Tuple, Union

from . import contract as C
from .errors import AcquisitionRefused, TransportFailure, WorkerFault
from .serialize import StrictJsonError, strict_json_loads
from .transport import RESPONSE_HEADERS, HttpResponse, failure

MAGIC = b"M4V2-WORKER-1\n"
READY_MAGIC = b"M4V2-READY-1 "
_LEN_DIGITS = 10
FRAME_HEADER_BYTES = len(MAGIC) + _LEN_DIGITS + 1
REAL_TARGET = "src.research.m4v2_acquisition.worker:real_http_get"
TEST_TARGET_MODULE = "tests._m4v2_worker_targets"
CODE_ROOT = Path(__file__).resolve().parents[3]
BOOTSTRAP = ("import sys; sys.path.insert(0, sys.argv[1]); "
             "from src.research.m4v2_acquisition.worker import worker_main; "
             "worker_main(sys.argv[2], sys.argv[3], sys.argv[4])")
WORKER_ENV = {"PATH": "/usr/bin:/bin"}         # nothing inherited: no credential, proxy or CA variable
_MAX_HEADER_VALUE = 1024
_REQUEST_KEYS = frozenset({"target", "nonce", "url", "headers", "timeout_s", "max_bytes"})
_NONCE = re.compile(r"^[0-9a-f]{32}$")
_RESPONSE_META_KEYS = frozenset({"kind", "status", "headers", "too_large", "body_bytes"})
_FAILURE_META_KEYS = frozenset({"kind", "transport_class"})


def allowed_target(target: object) -> bool:
    if type(target) is not str:
        return False
    if target == REAL_TARGET:
        return True
    mod, sep, fn = target.partition(":")
    return sep == ":" and mod == TEST_TARGET_MODULE and fn.isidentifier() and not fn.startswith("_")


def ready_line(nonce: str) -> bytes:
    return READY_MAGIC + nonce.encode("ascii") + b"\n"


# --- frames ---------------------------------------------------------------------------------------------------
def encode_request(target: str, nonce: str, url: str, headers: Mapping[str, str], timeout_s: float,
                   max_bytes: int) -> bytes:
    return json.dumps({"target": target, "nonce": nonce, "url": url, "headers": dict(headers),
                       "timeout_s": float(timeout_s), "max_bytes": int(max_bytes)},
                      sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def encode_result(meta: dict, body: bytes = b"") -> bytes:
    m = json.dumps(meta, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return MAGIC + b"%010d\n" % len(m) + m + body


def response_frame(resp: HttpResponse) -> bytes:
    hdrs = {k.lower(): v for k, v in dict(resp.headers).items() if k.lower() in RESPONSE_HEADERS}
    body = b"" if resp.too_large else resp.body
    return encode_result({"kind": "response", "status": resp.status, "headers": hdrs, "too_large": bool(resp.too_large),
                          "body_bytes": len(body)}, body)


def failure_frame(transport_class: str) -> bytes:
    return encode_result({"kind": "failure", "transport_class": transport_class})


def decode_result(frame: bytes, max_bytes: int) -> Union[HttpResponse, TransportFailure]:
    """Strict decoding of a complete worker frame. Any deviation is `worker_protocol_error`."""
    def bad():
        raise WorkerFault("worker_protocol_error")

    if len(frame) < FRAME_HEADER_BYTES or not frame.startswith(MAGIC) or frame[FRAME_HEADER_BYTES - 1:FRAME_HEADER_BYTES] != b"\n":
        bad()
    digits = frame[len(MAGIC):len(MAGIC) + _LEN_DIGITS]
    if not (digits.isascii() and digits.isdigit()):
        bad()
    n = int(digits)
    if n > C.WORKER["max_meta_bytes"] or len(frame) < FRAME_HEADER_BYTES + n:
        bad()
    try:
        meta = strict_json_loads(frame[FRAME_HEADER_BYTES:FRAME_HEADER_BYTES + n])
    except (UnicodeDecodeError, StrictJsonError, ValueError, RecursionError):
        bad()
    body = frame[FRAME_HEADER_BYTES + n:]
    if type(meta) is not dict:
        bad()
    if meta.get("kind") == "failure":
        if set(meta) != _FAILURE_META_KEYS or body or type(meta["transport_class"]) is not str:
            bad()
        cls = meta["transport_class"]
        return failure(cls if cls in C.TRANSPORT_CLASSES else "transport_unclassified")
    if meta.get("kind") != "response" or set(meta) != _RESPONSE_META_KEYS:
        bad()
    status, hdrs, too_large, nb = meta["status"], meta["headers"], meta["too_large"], meta["body_bytes"]
    if type(status) is not int or not 100 <= status <= 599 or type(too_large) is not bool or type(nb) is not int:
        bad()
    if type(hdrs) is not dict or any(type(k) is not str or k not in RESPONSE_HEADERS or type(v) is not str
                                     or len(v) > _MAX_HEADER_VALUE for k, v in hdrs.items()):
        bad()
    if nb < 0 or nb > max_bytes or len(body) != nb or (too_large and nb != 0):
        bad()
    return HttpResponse(status, body, dict(hdrs), too_large)


def decode_request(data: bytes, target: str, nonce: str) -> dict:
    """Strict decoding of the start command inside the worker; raises WorkerFault on any deviation."""
    try:
        spec = strict_json_loads(data)
    except (UnicodeDecodeError, StrictJsonError, ValueError, RecursionError):
        raise WorkerFault("worker_protocol_error") from None
    if type(spec) is not dict or set(spec) != _REQUEST_KEYS or spec["target"] != target or spec["nonce"] != nonce \
            or type(spec["url"]) is not str or type(spec["headers"]) is not dict \
            or any(type(k) is not str or type(v) is not str for k, v in spec["headers"].items()) \
            or type(spec["timeout_s"]) is not float or not 0 < spec["timeout_s"] <= C.LIMITS["attempt_timeout_s"] \
            or type(spec["max_bytes"]) is not int or not 0 < spec["max_bytes"] <= C.LIMITS["max_response_bytes"]:
        raise WorkerFault("worker_protocol_error")
    return spec


# --- worker side ------------------------------------------------------------------------------------------------
def _write_all(fd: int, data: bytes) -> None:
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view):]


def _read_until_eof(limit: int) -> bytes:
    fd = sys.stdin.fileno()
    chunks: List[bytes] = []
    size = 0
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            return b"".join(chunks)
        size += len(chunk)
        if size > limit:
            raise WorkerFault("ipc_request_oversize")
        chunks.append(chunk)


def worker_main(target: str, nonce: str, ready_fd_text: str) -> None:
    """Entry point of the worker process. Exits through os._exit (no atexit, no lingering threads).

    Readiness is reported on the dedicated one-shot channel `ready_fd` (inherited write end of a pipe that
    only this process holds): exactly one readiness message, then the descriptor is closed, so the parent
    sees EOF and can verify the COMPLETE message. Only after that does the worker read the start command.
    `m4v2_readiness` is a test-only seam (never honored for REAL_TARGET) that lets synthetic targets emit
    malformed readiness to prove the parent rejects it."""
    try:
        if not allowed_target(target) or type(nonce) is not str or not _NONCE.match(nonce) \
                or not (ready_fd_text.isascii() and ready_fd_text.isdigit()):
            os._exit(70)
        ready_fd = int(ready_fd_text)
        mod, _, fn = target.partition(":")
        func: Callable[[dict], HttpResponse] = getattr(importlib.import_module(mod), fn)
        prepare = getattr(func, "m4v2_prepare", None)
        if prepare is not None:
            prepare()                                     # imports only; no network before the start command
        emit = getattr(func, "m4v2_readiness", None) if target != REAL_TARGET else None
        if emit is not None:
            emit(ready_fd, nonce)                         # synthetic malformed-readiness scenarios only
        else:
            _write_all(ready_fd, ready_line(nonce))
            os.close(ready_fd)                            # one-shot: EOF marks the end of the message
        spec = decode_request(_read_until_eof(int(C.WORKER["max_request_frame_bytes"])), target, nonce)
        signal.alarm(int(math.ceil(spec["timeout_s"])) + 1)   # kernel-enforced end even if the parent is gone
        try:
            resp = func(spec)
            frame = response_frame(resp) if isinstance(resp, HttpResponse) else failure_frame("transport_unclassified")
        except TransportFailure as tf:
            frame = failure_frame(tf.transport_class)
        except Exception:  # noqa: BLE001 -- unknown failures are reported unclassified (abort)
            frame = failure_frame("transport_unclassified")
        _write_all(sys.stdout.fileno(), frame)
    except BaseException:  # noqa: BLE001 -- no frame: the parent records a protocol fault or crash (abort)
        os._exit(70)
    os._exit(0)


def real_http_get(spec: dict) -> HttpResponse:
    """REAL_TARGET: the single network path. Only the canonical bars endpoint is ever contacted."""
    url = spec["url"]
    if not url.startswith(f"{C.BASE_URL}{C.BARS_PATH}?"):
        raise failure("transport_unclassified")
    from .transport import RequestsTransport
    return RequestsTransport().get(url, spec["headers"], spec["timeout_s"], spec["max_bytes"])


def _preload_http_stack() -> None:
    """Import the HTTP stack during launch so that import time is not spent inside the attempt. Imports only:
    no socket is created and no name is resolved."""
    for name in ("certifi", "urllib3", "requests"):
        importlib.import_module(name)


real_http_get.m4v2_prepare = _preload_http_stack


# --- parent side ------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class WorkerEvidence:
    mode: str                       # contract.WORKER_MODE_PROCESS
    termination: str                # exited | sigterm | sigkill
    returncode: Optional[int]
    deadline_exceeded: bool
    launch_s: float                 # launch -> readiness (before the attempt; not part of it)
    cleanup_s: float                # outcome decided -> exit confirmed (not HTTP execution time)
    spawned_mono: float             # parent monotonic clock (tests; not persisted)
    go_mono: float                  # the attempt deadline starts here (start command)
    decided_mono: float             # complete frame and exit, or the deadline
    first_signal_mono: Optional[float]
    reaped_mono: float
    reaped_wall: float              # parent wall clock at confirmed exit (cross-process ordering in tests)


def _killpg(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except ProcessLookupError:
        pass


@dataclass
class _Ready:
    proc: subprocess.Popen
    nonce: str
    spawned_mono: float
    launch_s: float


class SupervisedTransport:
    """Transport whose every attempt runs in a fresh, supervised worker process (see the module docstring)."""

    def __init__(self, target: str, grant: object = None, python: Optional[str] = None, code_root: Path = CODE_ROOT,
                 signal_group: Callable[[int, int], None] = _killpg, term_grace_s: Optional[float] = None,
                 reap_timeout_s: Optional[float] = None, launch_timeout_s: Optional[float] = None):
        if not allowed_target(target):
            raise WorkerFault("worker_target_not_allowed")
        if target == REAL_TARGET:
            from .authorization import grant_is_valid
            if not grant_is_valid(grant):
                raise AcquisitionRefused("real_worker_without_authorization",
                                         "the real worker requires the grant of a passed authorization gate")
        self._target = target
        self._python = python or sys.executable
        self._code_root = Path(code_root)
        self._signal = signal_group
        self._grace = float(C.WORKER["term_grace_s"] if term_grace_s is None else term_grace_s)
        self._reap = float(C.WORKER["reap_timeout_s"] if reap_timeout_s is None else reap_timeout_s)
        self._launch = float(C.WORKER["launch_timeout_s"] if launch_timeout_s is None else launch_timeout_s)
        self._alive: Optional[subprocess.Popen] = None      # the one worker not yet confirmed dead, if any
        self._ready: Optional[_Ready] = None                # a launched, inert, ready worker
        self.last_evidence: Optional[WorkerEvidence] = None
        self.history: List[WorkerEvidence] = []

    @property
    def target(self) -> str:
        return self._target

    @property
    def is_real(self) -> bool:
        return self._target == REAL_TARGET

    # --- phase 1: launch (outside any attempt) -----------------------------------------------------------------
    def prepare(self) -> None:
        """Launch the worker for the next attempt and wait (bounded) for its exact readiness line."""
        if self._ready is not None:
            return
        if self._alive is not None:
            raise WorkerFault("worker_overlap")
        nonce = secrets.token_hex(16)
        t0 = time.monotonic()
        ready_r, ready_w = os.pipe()                         # dedicated one-shot readiness channel
        try:
            try:
                proc = subprocess.Popen([self._python, "-I", "-c", BOOTSTRAP, str(self._code_root), self._target,
                                         nonce, str(ready_w)],
                                        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                        env=dict(WORKER_ENV), cwd=str(self._code_root), start_new_session=True,
                                        close_fds=True, pass_fds=(ready_w,))
            except OSError:
                raise WorkerFault("worker_spawn_failed") from None
            finally:
                os.close(ready_w)                            # only the worker holds the write end now
            self._alive = proc
            try:
                state = self._await_ready(ready_r, ready_line(nonce), t0 + self._launch)
            except BaseException:
                self._finish_quietly(proc)
                raise
        finally:
            os.close(ready_r)
        if state != "ready":
            self._terminate_and_confirm(proc)                # no start command is ever sent to this worker
            raise WorkerFault("worker_launch_timeout" if state == "timeout" else "worker_launch_failed")
        self._ready = _Ready(proc, nonce, t0, time.monotonic() - t0)

    def _await_ready(self, fd: int, expected: bytes, until: float) -> str:
        """Read the readiness channel UNTIL EOF (bounded by `until`). Accept only if the complete message,
        terminated by EOF, equals `expected` byte for byte. Returns "ready", "failed" or "timeout"."""
        os.set_blocking(fd, False)
        buf = b""
        while True:
            remaining = until - time.monotonic()
            if remaining <= 0:
                return "timeout"                             # includes a valid prefix that never reaches EOF
            readable, _, _ = select.select([fd], [], [], min(remaining, 0.1))
            if not readable:
                continue
            try:
                chunk = os.read(fd, len(expected) + 1 - len(buf))
            except BlockingIOError:
                continue
            if not chunk:
                return "ready" if buf == expected else "failed"   # EOF: the message is complete
            buf += chunk
            if len(buf) > len(expected) or not expected.startswith(buf):
                return "failed"                              # an extra, wrong or foreign byte

    def close(self) -> None:
        """Terminate an unused ready worker (end of run); confirms its exit."""
        if self._ready is not None:
            proc, self._ready = self._ready.proc, None
            self._terminate_and_confirm(proc)

    # --- phase 2: the attempt -------------------------------------------------------------------------------------
    def get(self, url, headers, timeout_s, max_bytes) -> HttpResponse:
        self.last_evidence = None
        if self._ready is None:
            raise WorkerFault("worker_not_ready")            # a worker is never launched inside an attempt
        ready, self._ready = self._ready, None
        proc = ready.proc
        request = encode_request(self._target, ready.nonce, url, headers, timeout_s, max_bytes)
        if len(request) > int(C.WORKER["max_request_frame_bytes"]):
            self._terminate_and_confirm(proc)
            raise WorkerFault("ipc_request_oversize")
        cap = FRAME_HEADER_BYTES + int(C.WORKER["max_meta_bytes"]) + int(max_bytes)
        go = time.monotonic()                                # the attempt deadline starts before the command
        deadline = go + float(timeout_s)
        try:
            frame, state, decided = self._exchange(proc, request, deadline, cap)
        except BaseException:
            self._finish_quietly(proc, ready, go)
            raise
        self._finish(proc, ready, go, decided, deadline_exceeded=(state == "deadline"))
        if state == "deadline":
            raise failure("attempt_timeout")
        if state == "oversize":
            raise WorkerFault("ipc_result_oversize")
        if proc.returncode != 0:
            raise WorkerFault("worker_crashed")
        result = decode_result(frame, int(max_bytes))
        if isinstance(result, TransportFailure):
            raise result
        return result

    def _exchange(self, proc: subprocess.Popen, request: bytes, deadline: float, cap: int) -> Tuple[bytes, str, float]:
        """Feed the start command and collect the result without ever blocking past the deadline.
        Returns (frame, state, decided) with state "complete" (EOF and exit before the deadline), "deadline"
        or "oversize", and `decided` the monotonic time at which the outcome was determined."""
        out_fd, in_fd = proc.stdout.fileno(), proc.stdin.fileno()
        os.set_blocking(out_fd, False)
        os.set_blocking(in_fd, False)
        pending = memoryview(request)
        buf = bytearray()
        eof = False
        while True:
            now = time.monotonic()
            remaining = deadline - now
            if remaining <= 0:
                return bytes(buf), "deadline", now
            if eof:
                try:
                    proc.wait(timeout=min(remaining, 0.02))
                    return bytes(buf), "complete", time.monotonic()
                except subprocess.TimeoutExpired:
                    continue
            wlist = [in_fd] if pending else []
            readable, writable, _ = select.select([out_fd], wlist, [], min(remaining, 0.1))
            if writable and pending:
                try:
                    pending = pending[os.write(in_fd, pending[:65536]):]
                except BlockingIOError:
                    pass
                except BrokenPipeError:
                    pending = memoryview(b"")
                if not pending:
                    proc.stdin.close()
            if readable:
                try:
                    chunk = os.read(out_fd, 65536)
                except BlockingIOError:
                    continue
                if not chunk:
                    eof = True
                    continue
                buf += chunk
                if len(buf) > cap:
                    return bytes(buf), "oversize", time.monotonic()

    # --- termination ------------------------------------------------------------------------------------------------
    def _wait(self, proc: subprocess.Popen, timeout_s: float) -> bool:
        try:
            proc.wait(timeout=timeout_s)
            return True
        except subprocess.TimeoutExpired:
            return False

    def _group_empty(self, pgid: int) -> bool:
        """SIGKILL anything left in the worker's process group and confirm that the group is empty."""
        self._signal(pgid, signal.SIGKILL)
        until = time.monotonic() + self._reap
        while True:
            try:
                os.killpg(pgid, 0)
            except ProcessLookupError:
                return True
            except PermissionError:
                return False
            if time.monotonic() >= until:
                return False
            time.sleep(0.01)

    def _stop(self, proc: subprocess.Popen) -> Tuple[str, Optional[float]]:
        """SIGTERM, SIGKILL after the grace, confirm exit and an empty group. Returns (termination, first
        signal time); raises `worker_termination_unconfirmed` (self._alive stays set) if not confirmed."""
        termination, first_signal = "exited", None
        if proc.poll() is None:
            first_signal = time.monotonic()
            self._signal(proc.pid, signal.SIGTERM)
            termination = "sigterm"
            if not self._wait(proc, self._grace):
                self._signal(proc.pid, signal.SIGKILL)
                termination = "sigkill"
                self._wait(proc, self._reap)
        clear = proc.returncode is not None and self._group_empty(proc.pid)
        for f in (proc.stdin, proc.stdout):
            try:
                if f is not None and not f.closed:
                    f.close()
            except OSError:
                pass
        if not clear:
            raise WorkerFault("worker_termination_unconfirmed")
        self._alive = None
        return termination, first_signal

    def _terminate_and_confirm(self, proc: subprocess.Popen) -> None:
        self._stop(proc)

    def _finish_quietly(self, proc: subprocess.Popen, ready: Optional[_Ready] = None, go: Optional[float] = None) -> None:
        """Used while another exception propagates (it aborts the run anyway)."""
        try:
            if ready is None:
                self._stop(proc)
            else:
                self._finish(proc, ready, go, time.monotonic(), deadline_exceeded=False)
        except WorkerFault:
            pass

    def _finish(self, proc: subprocess.Popen, ready: _Ready, go: float, decided: float,
                deadline_exceeded: bool) -> WorkerEvidence:
        termination, first_signal = self._stop(proc)
        reaped = time.monotonic()
        ev = WorkerEvidence(C.WORKER_MODE_PROCESS, termination, proc.returncode, deadline_exceeded, ready.launch_s,
                            max(0.0, reaped - decided), ready.spawned_mono, go, decided, first_signal, reaped,
                            time.time())
        self.last_evidence = ev
        self.history.append(ev)
        return ev
