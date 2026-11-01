"""The §AH output contract: file names, columns, row order, serialization and fingerprints.

Serialization is M4-v1 §17.2 M exactly ("using v1 serialization", §AH): UTF-8 without BOM, LF, comma, one header
row, no quoting (fields asserted free of comma, quote, CR, LF), booleans true/false, base-10 integers, no floats,
timestamps YYYY-MM-DDTHH:MM:SSZ, dates YYYY-MM-DD, an undefined value is the empty field; JSON with sorted keys,
2-space indent, LF and a trailing newline. The v1-format tables (calendar, unplaceable, family_status, boundaries,
panel_eligibility, counts, panel_summary) are rendered by the unchanged M4-v1 renderers, so their bytes follow the
run-01 format exactly. Row orders: cluster instant, then symbol (SPY < QQQ), then design (A_prime < B < C), then
family (CPI_MOM < CORE_CPI_MOM < NFP), remaining ties by identifier.

Column names of the M4-v2 files are the §AH field lists transcribed literally; where §AH names an output but no
column list, the columns are the minimum needed for the stated content (recorded in the implementation review).
"""
from __future__ import annotations

from typing import Dict, Iterable, List, Mapping, Sequence, Tuple

from src.research.predictive_value.inventory import serialize as V1S
from src.research.predictive_value.inventory import tables as V1T
from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F

MANIFEST = "manifest.json"
BAR_STATUS_FILES: Dict[str, str] = {F.A_PRIME: "bar_status_A_prime.csv", F.DESIGN_B: "bar_status_B.csv",
                                    F.DESIGN_C: "bar_status_C.csv"}
HEADERS: Dict[str, Tuple[str, ...]] = {
    **{name: ("cluster_id", "symbol", "status") for name in BAR_STATUS_FILES.values()},
    "observation_detail.csv": ("cluster_id", "symbol", "design", "j_star_0", "j_star_minus_30", "age_0",
                               "age_minus_30", "n", "T", "largest_gap", "status", "reason"),
    "existence_C.csv": ("cluster_id", "symbol", "existence"),
    "provenance_coverage.csv": ("cluster_id", "symbol", "session", "acquisition_id", "interval_id",
                                "retrieval_status", "n_bars"),
    "cross_version_reconciliation.csv": ("cluster_id", "symbol", "old_dataset_id", "new_dataset_id", "old_status",
                                         "new_status", "old_existence", "new_existence", "old_provenance",
                                         "new_provenance", "explanation"),
    "status_summary.csv": ("design", "event_family", "symbol", "year", "age", "status", "family_ok", "n_observations"),
    "diagnostics.csv": ("population", "design", "symbol", "quantity", "value", "n_pairs"),
    "good_friday.csv": ("cluster_id", "ny_date", "group", "step_cluster_id", "role"),
}
V1_FORMAT_FILES: Tuple[str, ...] = ("calendar.csv", "unplaceable.csv", "family_status.csv", "boundaries.csv",
                                    "panel_eligibility.csv", "counts.csv", "panel_summary.csv")
CSV_FILES: Tuple[str, ...] = tuple(sorted(set(HEADERS) | set(V1_FORMAT_FILES)))
OUTPUT_FILES: Tuple[str, ...] = CSV_FILES + (MANIFEST,)
# E*-v2 (§AH estar_id; v1 §17.2 N): the E*-defining tables of the confirmatory design C -- the v1 set with
# bar_status.csv replaced by bar_status_C.csv.
ESTAR_FILES: Tuple[str, ...] = tuple(sorted(("bar_status_C.csv", "boundaries.csv", "calendar.csv", "counts.csv",
                                             "family_status.csv", "panel_eligibility.csv", "panel_summary.csv",
                                             "unplaceable.csv")))
SYMBOL_ORDER = {s: i for i, s in enumerate(F.INHERITED_SCIENTIFIC["symbols"])}
DESIGN_ORDER = {d: i for i, d in enumerate(F.DESIGNS)}
FAMILY_ORDER = {f: i for i, f in enumerate(F.INHERITED_SCIENTIFIC["families"])}


def csv_bytes(name: str, rows: Iterable[Sequence]) -> bytes:
    header = HEADERS[name]
    lines: List[str] = [",".join(header)]
    for row in rows:
        if len(row) != len(header):
            raise InventoryStop("unserializable_value", f"{name}: row width differs from the frozen header")
        lines.append(",".join(V1S._field(v) for v in row))          # the v1 field rules, unchanged
    return ("\n".join(lines) + "\n").encode("utf-8")


def json_bytes(obj) -> bytes:
    return V1S.json_bytes(obj)


def sha256_bytes(data: bytes) -> str:
    return V1S.sha256_bytes(data)


def estar_fingerprint(output_sha: Mapping[str, str]) -> str:
    missing = [n for n in ESTAR_FILES if n not in output_sha]
    if missing:
        raise InventoryStop("output_format", f"E* fingerprint requires {missing}")
    return sha256_bytes("".join(f"{n}\t{output_sha[n]}\n" for n in ESTAR_FILES).encode("utf-8"))


def estar_id(fingerprint: str) -> str:
    return F.ESTAR_ID_PREFIX + fingerprint[:16]


# --- renderers --------------------------------------------------------------------------------------------------------
def render_bar_status(design: str, clusters, obs) -> bytes:
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    return csv_bytes(BAR_STATUS_FILES[design], [(c.cluster_id, s, obs[(c.cluster_id, s, design)].status)
                                                for c in clusters for s in syms])


def render_observation_detail(clusters, obs) -> bytes:
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    rows = []
    for c in clusters:
        for s in syms:
            for d in F.DESIGNS:
                o = obs[(c.cluster_id, s, d)]
                rows.append((o.cluster_id, o.symbol, o.design, o.j_star_0, o.j_star_minus_30, o.age_0, o.age_minus_30,
                             o.n, o.T, o.largest_gap, o.status, o.reason))
    return csv_bytes("observation_detail.csv", rows)


def render_existence_c(clusters, obs, pairs) -> bytes:
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    return csv_bytes("existence_C.csv", [(c.cluster_id, s, pairs[(c.cluster_id, s)].pattern())
                                         for c in clusters for s in syms
                                         if obs[(c.cluster_id, s, F.DESIGN_C)].status == F.VALID])


def render_provenance(clusters, pairs, intervals, acquisition_id: str) -> bytes:
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    rows = []
    for c in clusters:
        for s in syms:
            p = pairs[(c.cluster_id, s)]
            iv = intervals.get((c.cluster_id, s))
            rows.append((c.cluster_id, s, p.session, acquisition_id if iv else None, iv.interval_id if iv else None,
                         p.retrieval, len(iv.timestamps_ns) if iv else None))
    return csv_bytes("provenance_coverage.csv", rows)


def render_reconciliation(rows: Sequence[Tuple]) -> bytes:
    return csv_bytes("cross_version_reconciliation.csv", rows)


def render_status_summary(clusters, obs, family_ok) -> bytes:
    """§AE item 1: status (by precedence) per design, panel, year, age and symbol. Unit = decision-age
    observation (cluster, family, symbol, age), v1 §4.1; a CPI/Core CPI cluster contributes one observation to
    each family panel it carries and is never counted as two clusters within a panel."""
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    counts: Dict[Tuple, int] = {}
    for c in clusters:
        for f in c.families:
            ok = family_ok[(c.cluster_id, f)][0]
            for s in syms:
                for d in F.DESIGNS:
                    st = obs[(c.cluster_id, s, d)].status
                    for a in F.DECISION_AGES:
                        key = (d, f, s, c.ny_date.year, a, st, ok)
                        counts[key] = counts.get(key, 0) + 1
    order = sorted(counts, key=lambda k: (DESIGN_ORDER[k[0]], FAMILY_ORDER[k[1]], SYMBOL_ORDER[k[2]], k[3], k[4],
                                          F.STATUS_CODES.index(k[5]), k[6]))
    return csv_bytes("status_summary.csv", [k + (counts[k],) for k in order])


_QUANTITIES = ("age_0", "age_minus_30", "n", "T", "largest_gap")


def render_diagnostics(clusters, obs, pairs) -> bytes:
    """§AE item 3: distributions (value -> number of (c, s) pairs) of g(0), g(-30), n, T and the largest gap for
    designs B and C, and of pre-release (k = -35..-1) and post-release (k = 0..34) missing-bar counts. Population
    `session`: every session pair where the quantity is defined; population `valid`: the design's valid pairs."""
    syms = F.INHERITED_SCIENTIFIC["symbols"]
    counts: Dict[Tuple, int] = {}

    def add(key):
        counts[key] = counts.get(key, 0) + 1
    for c in clusters:
        for s in syms:
            p = pairs[(c.cluster_id, s)]
            if not p.session:
                continue
            pre = sum(1 for k in range(F.WINDOW[0], 0) if not p.E(k))
            post = sum(1 for k in range(0, F.WINDOW[1] + 1) if not p.E(k))
            for d in F.DESIGNS:
                o = obs[(c.cluster_id, s, d)]
                pops = ("session",) + (("valid",) if o.status == F.VALID else ())
                for pop in pops:
                    add((pop, d, s, "missing_pre_release", pre))
                    add((pop, d, s, "missing_post_release", post))
                    if d == F.A_PRIME:
                        continue
                    for q in _QUANTITIES:
                        v = getattr(o, q)
                        if v is not None:
                            add((pop, d, s, q, v))
    qorder = {q: i for i, q in enumerate(_QUANTITIES + ("missing_pre_release", "missing_post_release"))}
    order = sorted(counts, key=lambda k: (k[0] != "session", DESIGN_ORDER[k[1]], SYMBOL_ORDER[k[2]], qorder[k[3]], k[4]))
    return csv_bytes("diagnostics.csv", [k + (counts[k],) for k in order])


def render_good_friday(clusters, blocks, non_session_ids) -> bytes:
    """§AE item 5: the non-session clusters and their boundary-table role at every evaluation step of their group
    (v1 §4.3: training before block 1, validation_block_k, evaluation_step at their own step, future otherwise)."""
    closed = [c for c in clusters if c.cluster_id in non_session_ids]
    by_step: Dict[Tuple[str, str], List] = {}
    for b in blocks:
        by_step.setdefault((b.step_cluster_id, b.group), []).append(b)
    steps = [c for c in clusters if c.is_eval_step]
    rows = []
    for g in closed:
        for st in steps:
            bl = sorted(by_step.get((st.cluster_id, g.group), []), key=lambda b: b.block)
            if g.instant_ns == st.instant_ns:
                role = "evaluation_step"
            elif g.instant_ns > st.instant_ns:
                role = "future"
            else:
                role = "training"
                for b in bl:
                    if b.start_ns <= g.instant_ns < b.end_ns:
                        role = f"validation_block_{b.block}"
            rows.append((g.cluster_id, g.ny_date, g.group, st.cluster_id, role))
    return csv_bytes("good_friday.csv", rows)


def render_v1_tables(cal, family_ok, panel_ok, boundaries_csv, counts, panels, cfg) -> Dict[str, bytes]:
    return {"calendar.csv": V1T.render_calendar(cal.clusters), "unplaceable.csv": V1T.render_unplaceable(cal.unplaceable),
            "family_status.csv": V1T.render_family_status(cal.clusters, family_ok),
            "boundaries.csv": boundaries_csv,
            "panel_eligibility.csv": V1T.render_panel_eligibility(cal.clusters, panel_ok, cfg),
            "counts.csv": V1T.render_counts(counts, cfg), "panel_summary.csv": V1T.render_panel_summary(panels)}
