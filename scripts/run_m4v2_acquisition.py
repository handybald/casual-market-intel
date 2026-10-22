#!/usr/bin/env python3
"""M4-v2 Alternative C acquisition CLI (methodology Appendix P4).

  plan                       verify the frozen calendar and print the planned universe and its identities
  plan --write-stage-a-files additionally write the calendar-derived spec files and the configuration
                             file once (never overwritten)
  stage-a --check            regenerate the Stage-A manifest and compare it with the committed file
  stage-a --write            write the Stage-A manifest once (never overwritten)
  real --authorization PATH  the REAL acquisition; refused unless the separate, committed acquisition
                             authorization passes every check (none exists)
There is no default action and no synthetic network mode; synthetic runs are test-only.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from src.research.m4v2_acquisition import contract as C  # noqa: E402
from src.research.m4v2_acquisition.errors import AcquisitionError  # noqa: E402
from src.research.m4v2_acquisition.serialize import json_bytes  # noqa: E402
from src.research.m4v2_acquisition.store import write_once  # noqa: E402
from src.research.m4v2_acquisition.universe import frozen_universe, write_spec_files  # noqa: E402


def cmd_plan(args) -> int:
    u = frozen_universe(REPO)
    print(f"calendar clusters: {len(u.clusters)}; NYSE-session clusters: {len(u.session_clusters)}; "
          f"non-session: {', '.join(c.ny_date for c in u.non_session_clusters)}; logical intervals: {len(u.intervals)}")
    for k, v in sorted(u.identities().items()):
        print(f"{k}: {v}")
    if args.write_stage_a_files:
        for rel, sha in sorted(write_spec_files(REPO, u).items()):
            print(f"wrote {rel} {sha}")
        write_once(REPO / C.CONFIGURATION_PATH, json_bytes(C.configuration()))
        print(f"wrote {C.CONFIGURATION_PATH}")
    return 0


def cmd_stage_a(args) -> int:
    from src.research.m4v2_acquisition.provenance import runtime_problems
    from src.research.m4v2_acquisition.serialize import sha256_bytes
    from src.research.m4v2_acquisition.stage_a import stage_a_manifest_bytes
    problems = runtime_problems()
    if problems:
        print("unsupported runtime: " + "; ".join(problems), file=sys.stderr)
        return 4
    data = stage_a_manifest_bytes(REPO)
    path = REPO / C.STAGE_A_MANIFEST
    if args.write:
        write_once(path, data)
        print(f"wrote {C.STAGE_A_MANIFEST} {sha256_bytes(data)}")
        return 0
    if not path.is_file() or path.read_bytes() != data:
        print(f"MISMATCH {C.STAGE_A_MANIFEST}: regenerated {sha256_bytes(data)}", file=sys.stderr)
        return 5
    print(f"match {C.STAGE_A_MANIFEST} {sha256_bytes(data)}")
    return 0


def cmd_real(args) -> int:
    from src.research.m4v2_acquisition.runner import run_real_acquisition
    result = run_real_acquisition(args.authorization, REPO)
    print(f"verdict: {result.verdict}")
    print(f"manifest: {result.manifest_path} {result.manifest_sha256}")
    print(f"final dataset fingerprint: {result.final_dataset_fingerprint}")
    return 0 if result.verdict == C.VERIFIED else 12


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan")
    p.add_argument("--write-stage-a-files", action="store_true")
    a = sub.add_parser("stage-a")
    g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    r = sub.add_parser("real")
    r.add_argument("--authorization", required=True)
    args = ap.parse_args(argv)
    if args.cmd is None:
        ap.print_help()
        return 2
    try:
        return {"plan": cmd_plan, "stage-a": cmd_stage_a, "real": cmd_real}[args.cmd](args)
    except AcquisitionError as e:
        print(str(e), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
