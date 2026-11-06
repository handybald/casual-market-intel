"""Deterministic serialization of S1 walk-forward results (ENGINEERING: no scientific effect).

CSV: UTF-8, LF, one header row, comma separator, no quoting; identifiers and integers as text; floats as the shortest
round-trip repr (so the bytes determine the binary64 values exactly). Rows in P1 §4.2 order. These files are
synthetic-test artifacts of the core; no real-data output contract is defined at S1.
"""
from __future__ import annotations

import math
from typing import Dict, Iterable, Sequence, Tuple

from src.research.predictive_value.inventory.errors import InventoryStop

from .walkforward import LossRecord, PanelSummary, WalkForwardResult

HEADERS: Dict[str, Tuple[str, ...]] = {
    "losses.csv": ("step_cluster_id", "event_family", "symbol", "age", "n_train", "lambda_index_f0",
                   "lambda_index_f1", "yhat_f0", "yhat_f1", "yhat_g1", "y", "d", "mae_diff"),
    "summary.csv": ("event_family", "symbol", "age", "n_eval", "delta_l_hat", "mae_diff_mean"),
}


def _field(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if not math.isfinite(v):
            raise InventoryStop("unserializable_value", "non-finite float")
        return repr(v)
    text = str(v)
    if any(ch in text for ch in (",", '"', "\r", "\n")):
        raise InventoryStop("unserializable_identifier", text)
    return text


def csv_bytes(name: str, rows: Iterable[Sequence]) -> bytes:
    header = HEADERS[name]
    lines = [",".join(header)]
    for r in rows:
        if len(r) != len(header):
            raise InventoryStop("row_width", name)
        lines.append(",".join(_field(v) for v in r))
    return ("\n".join(lines) + "\n").encode("utf-8")


def loss_rows(losses: Sequence[LossRecord]):
    for r in losses:
        o = r.obs
        yield (o.cluster_id, o.family, o.symbol, o.age, r.n_train, r.lambda_index_f0, r.lambda_index_f1,
               r.yhat_f0, r.yhat_f1, r.yhat_g1, r.y, r.d, r.mae_diff)


def summary_rows(summaries: Sequence[PanelSummary]):
    for s in summaries:
        yield (s.family, s.symbol, s.age, s.n_eval, s.delta_l_hat, s.mae_diff_mean)


def render(result: WalkForwardResult, summaries: Sequence[PanelSummary]) -> Dict[str, bytes]:
    return {"losses.csv": csv_bytes("losses.csv", loss_rows(result.losses)),
            "summary.csv": csv_bytes("summary.csv", summary_rows(summaries))}
