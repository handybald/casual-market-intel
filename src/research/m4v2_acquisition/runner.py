"""Acquisition entry points (importing runs nothing, sends nothing, reads no credential).

  run_synthetic_acquisition(out_root, universe, transport, stage_a, ...)
      an injected (fake) transport; output root OUTSIDE the repository; no credentials.
  run_real_acquisition(authorization_path, repo_root)
      refused without the separate, committed acquisition authorization (none exists). After the gate
      passes (every Stage-A identity and the supported runtime) it -- and only it -- checks the provider
      recency restriction, reads the credentials from the process environment and constructs the
      supervised transport for the real worker with the gate's RealExecutionGrant. No worker process, DNS
      lookup, socket or output exists before that point; the first worker starts with the first attempt.
Both paths run the same engine (acquire.Acquisition) and the same Stage B (snapshot.finalize). The
manifest records the mode; only a "real" snapshot bound by the separate Stage-B record can be admitted to
the inventory (inventory.py).
"""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Callable, Mapping, Optional

from . import contract as C
from .acquire import Acquisition
from .authorization import authorize_real
from .credentials import Credentials
from .errors import AcquisitionRefused
from .snapshot import SnapshotResult, finalize
from .store import Layout
from .transport import RequestsTransport, Transport
from .universe import Universe
from .worker import REAL_TARGET, SupervisedTransport

CODE_ROOT = Path(__file__).resolve().parents[3]


def _inside(path: Path, root: Path) -> bool:
    p, r = os.path.realpath(os.fspath(path)), os.path.realpath(os.fspath(root))
    return p == r or p.startswith(r.rstrip(os.sep) + os.sep)


def run_acquisition(root: Path, universe: Universe, transport: Transport, request_headers: Mapping[str, str],
                    stage_a: Mapping, mode: str, clock: Callable[[], float], wall: Callable[[], float],
                    sleep: Callable[[float], None]) -> SnapshotResult:
    layout = Layout(Path(root))
    layout.assert_fresh()
    outcome = Acquisition(universe.intervals, transport, layout, request_headers, clock, wall, sleep).run()
    return finalize(layout, universe, stage_a, stage_a, outcome, mode)


def run_synthetic_acquisition(out_root, universe: Universe, transport: Transport, stage_a: Mapping,
                              clock: Callable[[], float], wall: Callable[[], float],
                              sleep: Callable[[float], None]) -> SnapshotResult:
    out = Path(out_root)
    if _inside(out, CODE_ROOT):
        raise AcquisitionRefused("synthetic_output_in_repository", "synthetic outputs must live outside the repository")
    if isinstance(transport, RequestsTransport) or (isinstance(transport, SupervisedTransport) and transport.is_real):
        raise AcquisitionRefused("synthetic_requires_fake_transport")
    return run_acquisition(out, universe, transport, {}, stage_a, "synthetic", clock, wall, sleep)


def run_real_acquisition(authorization_path, repo_root=CODE_ROOT, environ: Optional[Mapping[str, str]] = None,
                         clock: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time,
                         sleep: Callable[[float], None] = time.sleep) -> SnapshotResult:
    auth = authorize_real(authorization_path, repo_root)                 # refuses; nothing read or sent before
    universe: Universe = auth["universe"]
    now = wall()
    if any(iv.tau_s + 60 * C.REQUEST_END_OFFSET_MIN >= now - C.PROVIDER_RECENCY_RESTRICTION_S for iv in universe.intervals):
        raise AcquisitionRefused("recency_truncation", "a planned interval would be truncated by the provider")
    creds = Credentials.from_environment(os.environ if environ is None else environ)
    transport = SupervisedTransport(REAL_TARGET, grant=auth["grant"])
    return run_acquisition(Path(repo_root), universe, transport, creds.headers(), auth["stage_a"], "real",
                           clock, wall, sleep)
