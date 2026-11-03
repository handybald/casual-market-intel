"""The three frozen §AE2 diagnostics and their canonical CSV bytes (§AE2 items 1-3; clarification C4-C9).

Every (family, symbol, design[, sign | quartile]) combination is written, in the frozen order, including zero-count
groups (C9.3-C9.4). Serialization is M4-v1 §17.2 M via the unchanged v1 field rule (integers, identifiers, empty
field for an undefined rho_e6). No p-value or test is computed (C8.5).
"""
from __future__ import annotations

from typing import Dict, List, Sequence

from src.research.predictive_value.inventory import serialize as V1S
from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F
from . import stats as ST
from .population import Population


def csv_bytes(name: str, rows: Sequence[Sequence]) -> bytes:
    header = F.HEADERS[name]
    lines: List[str] = [",".join(header)]
    for row in rows:
        if len(row) != len(header):
            raise InventoryStop("unserializable_value", f"{name}: row width differs from the frozen header")
        lines.append(",".join(V1S._field(v) for v in row))
    if len(lines) - 1 != F.GRID_ROWS[name]:
        raise InventoryStop("output_format", f"{name}: {len(lines) - 1} rows, expected {F.GRID_ROWS[name]}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def compute(pop: Population) -> Dict[str, bytes]:
    sign_rows, quart_rows, rho_rows = [], [], []
    for fam in F.FAMILIES:
        members = pop.members[fam]
        q_of = ST.quartile_labels([(ST.abs_value(m.s), m.cluster_id) for m in members])     # per family (C5.5)
        for sym in F.SYMBOLS:
            for d in F.DESIGNS:
                e = {m.cluster_id: pop.indicator[(m.cluster_id, fam, sym, d)] for m in members}
                for sg in F.SIGNS:
                    grp = [m for m in members if ST.sign(m.s) == sg]
                    sign_rows.append((fam, sym, d, sg, len(grp), sum(e[m.cluster_id] for m in grp)))
                for q in F.QUARTILES:
                    grp = [m for m in members if q_of[m.cluster_id] == q]
                    quart_rows.append((fam, sym, d, q, len(grp), sum(e[m.cluster_id] for m in grp)))
                rho = ST.spearman_rho_e6([ST.abs_value(m.s) for m in members], [e[m.cluster_id] for m in members])
                rho_rows.append((fam, sym, d, len(members), rho))
    return {F.SIGN_FILE: csv_bytes(F.SIGN_FILE, sign_rows), F.QUARTILE_FILE: csv_bytes(F.QUARTILE_FILE, quart_rows),
            F.SPEARMAN_FILE: csv_bytes(F.SPEARMAN_FILE, rho_rows)}
