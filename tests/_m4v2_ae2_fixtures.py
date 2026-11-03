"""Disposable, fully synthetic fixtures for the §AE2 tests. Nothing here reads repository data or real surprise values.

A fixture root receives:
  * the frozen D14 synthetic fixture (tests/_m4v2_inventory_fixtures.build): event table, registry, synthetic "run-01"
    references, a REAL-mode VERIFIED synthetic acquisition snapshot and its bound Stage-B record;
  * the event table rewritten with varied SYNTHETIC surprise_std values (ties, signed zeros, infinities, negatives) --
    event metadata and validity unchanged, so D14 eligibility is unaffected;
  * genuine D14-format outputs produced by the frozen D14 synthetic inventory, and a binding record in the structure of
    metadata/research/m4v2_inventory_d14_result_binding_v1.json.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional

import pyarrow as pa
import pyarrow.parquet as pq

from src.research.m4v2_ae2 import frozen as F
from src.research.m4v2_ae2 import sources as SRC
from src.research.m4v2_ae2.runner import SyntheticFixture
from src.research.m4v2_inventory import outputs as D14O
from src.research.m4v2_inventory import runner as D14R
from src.research.predictive_value.inventory.access import EVENT_ALLOWED_COLUMNS, EVENT_VALIDITY_ONLY_COLUMNS
from tests import _m4v2_inventory_fixtures as FX

UTC = dt.timezone.utc
CYCLE = (-2.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.0, 2.5, 3.0, -1.0, 2.5)        # repeated values -> ties in |S|


def special_values() -> Dict[str, float]:
    """Hand-placed edge values on usable events (synthetic)."""
    return {f"NFP-{FX.day(20).isoformat()}": float("inf"), f"NFP-{FX.day(22).isoformat()}": float("-inf"),
            f"CPI_MOM-{FX.day(21).isoformat()}": -0.0, f"CORE_CPI_MOM-{FX.day(21).isoformat()}": 0.0,
            f"NFP-{FX.day(FX.NON_SESSION_IDX[0]).isoformat()}": 1.0}


def synthetic_values() -> Dict[str, Optional[float]]:
    """event_id -> synthetic surprise_std (None stays None: the frozen fixture's null event)."""
    rows = sorted(FX.event_rows(), key=lambda r: r["event_id"])
    special = special_values()
    out: Dict[str, Optional[float]] = {}
    for i, r in enumerate(rows):
        if r["surprise_std"] is None:
            out[r["event_id"]] = None
        else:
            out[r["event_id"]] = special.get(r["event_id"], CYCLE[i % len(CYCLE)])
    return out


def write_event_table(path: Path, values: Dict[str, Optional[float]],
                      mutate: Optional[Callable[[List[dict]], List[dict]]] = None) -> None:
    rows = []
    for r in FX.event_rows():
        for sym in ("SPY", "QQQ"):
            rows.append(dict(r, symbol=sym, surprise_std=values[r["event_id"]]))
    if mutate is not None:
        rows = mutate(rows)
    cols = EVENT_ALLOWED_COLUMNS + EVENT_VALIDITY_ONLY_COLUMNS + ("actual", "spy_ret_5m")
    out: Dict[str, list] = {c: [] for c in cols}
    for r in rows:
        out["event_id"].append(r["event_id"]); out["event_family"].append(r["event_family"])
        out["family_group"].append(r["family_group"]); out["release_id"].append(r["release_id"])
        out["release_timestamp_utc"].append(None if r["ts"] is None else dt.datetime.fromtimestamp(r["ts"], tz=UTC))
        out["release_date_et"].append(r["release_date_et"])
        out["release_timestamp_minute_aligned"].append(r["aligned"])
        out["event_status"].append(r["event_status"]); out["event_status_reason"].append(r["event_status_reason"])
        out["surprise_std_status"].append(r["surprise_std_status"]); out["symbol"].append(r["symbol"])
        out["surprise_std"].append(r["surprise_std"]); out["actual"].append(3.25); out["spy_ret_5m"].append(0.0125)
    types = {"release_timestamp_utc": pa.timestamp("us", tz="UTC"), "release_timestamp_minute_aligned": pa.bool_(),
             "surprise_std": pa.float64(), "actual": pa.float64(), "spy_ret_5m": pa.float64()}
    pq.write_table(pa.table({c: pa.array(v, type=types.get(c, pa.string())) for c, v in out.items()}), path)


def binding_bytes(root: Path, verdict_override: Optional[str] = None) -> bytes:
    d14 = root / F.D14_OUTPUT_DIR
    m = json.loads((d14 / "manifest.json").read_bytes())
    rec = {"record_type": "m4v2_d14_inventory_result_binding", "record_version": 1,
           "execution": {"output_dir": F.D14_OUTPUT_DIR},
           "data_provenance": {"trusted_snapshot": m["trusted_snapshot"],
                               "inputs": {"count": len(m["inputs"]), "files": m["inputs"]}},
           "outputs": {"manifest": {"path": f"{F.D14_OUTPUT_DIR}/manifest.json",
                                    "sha256": hashlib.sha256((d14 / "manifest.json").read_bytes()).hexdigest()},
                       "csv": {f"{F.D14_OUTPUT_DIR}/{n}": s for n, s in sorted(m["outputs"].items())},
                       "estar_v2": {"fingerprint": m["estar_fingerprint"], "id": m["estar_id"],
                                    "files": list(D14O.ESTAR_FILES)}},
           "feasibility_result": {"verdict": verdict_override or m["verdict"]}}
    return D14O.json_bytes(rec)


@dataclass
class Built:
    fixture: SyntheticFixture
    root: Path
    values: Dict[str, Optional[float]]


def expected_for(root: Path, data: bytes) -> SRC.Expected:
    m = json.loads((root / F.D14_OUTPUT_DIR / "manifest.json").read_bytes())
    return SRC.Expected(hashlib.sha256(data).hexdigest(),
                        hashlib.sha256((root / F.D14_OUTPUT_DIR / "manifest.json").read_bytes()).hexdigest(),
                        m["estar_fingerprint"], m["trusted_snapshot"]["final_dataset_fingerprint"],
                        hashlib.sha256((root / F.STAGE_B_RECORD_PATH).read_bytes()).hexdigest())


def build(root: Path, values: Optional[Dict[str, Optional[float]]] = None,
          mutate: Optional[Callable[[List[dict]], List[dict]]] = None) -> Built:
    root = Path(root)
    b = FX.build(root)
    vals = synthetic_values() if values is None else values
    (root / F.EVENT_TABLE).unlink()
    write_event_table(root / F.EVENT_TABLE, vals, mutate)
    res = D14R.run_synthetic_inventory(b.fixture, root / F.D14_OUTPUT_DIR)
    assert res.status == "GO-ELIGIBLE", res.reasons
    data = binding_bytes(root)
    return Built(SyntheticFixture(root, data, expected_for(root, data)), root, vals)
