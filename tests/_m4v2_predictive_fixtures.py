"""Disposable, fully synthetic fixtures for the S1 predictive-core tests.

Nothing here reads repository data, real prices, real surprises or E*-v2. The calendar, the existence patterns, the
closes, the surprise values and the panel_ok masks are generated deterministically from a seed. This is a TEST FIXTURE,
not the calibration data-generating process of P2 §AF / P1 §12 (unresolved item U-2); it makes no claim about real
markets and is never used for calibration.

The boundary table is produced by the frozen M4-v1 `compute_boundaries` (P1 §4.3), fed the synthetic scheduled
calendar; eligibility is chosen by the fixture (an input to the core, as E*-v2 is for real data).
"""
from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass, field, replace
from types import SimpleNamespace
from typing import Callable, Dict, List, Mapping, Optional, Set, Tuple

from src.research.m4v2_predictive import frozen as F
from src.research.m4v2_predictive.design import PairedDesign, build_design
from src.research.m4v2_predictive.targets import TargetStore
from src.research.m4v2_predictive.walkforward import FrozenSample
from src.research.m4v2_predictive.window import Window, window_from_bars
from src.research.predictive_value.inventory.calendar import Cluster, compute_boundaries

UTC = dt.timezone.utc
_SHIM = SimpleNamespace(thresholds=SimpleNamespace(n_folds=4), groups=F.GROUPS)


def instant(c: Cluster) -> dt.datetime:
    return dt.datetime.fromtimestamp(c.instant_ns // 1_000_000_000, tz=UTC)


def synthetic_calendar(n_per_group: int = 40, n_eval_per_group: int = 6) -> List[Cluster]:
    """Monthly synthetic release instants at 13:30Z: NFP on day 5 and CPI (both families) on day 12."""
    out = []
    for i in range(n_per_group):
        y, m = 2019 + i // 12, 1 + i % 12
        for g, day, fams in (("NFP", 5, ("NFP",)), ("CPI", 12, ("CPI_MOM", "CORE_CPI_MOM"))):
            t = dt.datetime(y, m, day, 13, 30, tzinfo=UTC)
            out.append(Cluster(t.strftime("%Y-%m-%dT%H:%M:%SZ"), int(t.timestamp()) * 1_000_000_000, g,
                               t.date(), fams, i >= n_per_group - n_eval_per_group))
    return sorted(out, key=lambda c: c.instant_ns)


def blocks_for(clusters) -> tuple:
    return tuple(compute_boundaries(clusters, _SHIM))


def complete_existence() -> List[bool]:
    return [True] * F.WINDOW_LENGTH


def random_existence(rng: random.Random) -> List[bool]:
    """Pre-release bars missing at random but with every §R condition kept (gaps <= 5, n >= 15, references
    defined) and every K_end bar present; some non-K_end post-release bars missing."""
    e = complete_existence()
    for k in range(-35, -1):
        if k not in (-31,) and rng.random() < 0.15:
            e[k + 35] = False
    # keep j*(0) defined (some bar in -5..-1) and the max gap <= 5 over the chain
    e[-1 + 35] = True
    run = 0
    for k in range(-30, 0):
        run = 0 if e[k + 35] else run + 1
        if run >= 4:
            e[k + 35] = True
            run = 0
    for k in range(0, 35):
        if k not in (0, 4, 5, 9, 14, 19, 29, 34) and rng.random() < 0.1:
            e[k + 35] = False
    return e


def bars_for(c: Cluster, symbol: str, existence: List[bool], closes: List[float]):
    tau = instant(c)
    for i, k in enumerate(range(F.WINDOW[0], F.WINDOW[1] + 1)):
        if existence[i]:
            yield (tau + dt.timedelta(minutes=k), symbol, closes[i])


def price_path(rng: random.Random, s_rel: float, symbol: str) -> List[float]:
    """A synthetic minute path over [-35, 34] with a post-release drift proportional to s_rel (fixture only)."""
    vol = 4e-4 if symbol == "SPY" else 6e-4
    level, out = 100.0 + 50.0 * rng.random(), []
    for k in range(F.WINDOW[0], F.WINDOW[1] + 1):
        drift = 2e-4 * s_rel if k >= 0 else 0.0
        level *= 1.0 + drift + vol * rng.gauss(0.0, 1.0)
        out.append(level)
    return out


@dataclass
class Built:
    clusters: List[Cluster]
    blocks: tuple
    windows: Dict[Tuple[str, str], Window]
    surprise: Dict[Tuple[str, str], float]
    panel_ok: Dict[Tuple[str, str, str], bool]
    sample: FrozenSample
    design: PairedDesign
    targets: TargetStore
    ineligible: Set[Tuple[str, str]] = field(default_factory=set)
    non_session: Set[str] = field(default_factory=set)


def assemble(clusters, windows, surprise, panel_ok, blocks=None) -> Built:
    blocks = blocks_for(clusters) if blocks is None else blocks
    instants = {c.cluster_id: c.instant_ns for c in clusters}
    sample = FrozenSample(tuple(clusters), blocks, dict(panel_ok))
    eligible = [k for k, ok in panel_ok.items() if ok]
    design = build_design(windows, eligible, surprise, instants)
    targets = TargetStore.build(windows, sample)
    return Built(list(clusters), blocks, dict(windows), dict(surprise), dict(panel_ok), sample, design, targets)


def build(seed: int = 7, n_per_group: int = 40, n_eval_per_group: int = 6,
          core_mask_differs: bool = False,
          mutate_closes: Optional[Callable[[str, str, List[float]], List[float]]] = None,
          mutate_existence: Optional[Callable[[str, str, List[bool]], List[bool]]] = None) -> Built:
    rng = random.Random(seed)
    clusters = synthetic_calendar(n_per_group, n_eval_per_group)
    non_session = {clusters[9].cluster_id, clusters[-3].cluster_id}       # e.g. Good Friday: in 𝒦, never panel_ok
    windows, surprise, panel_ok = {}, {}, {}
    ineligible: Set[Tuple[str, str]] = set()
    for i, c in enumerate(clusters):
        s_vals = {f: round(rng.gauss(0.0, 1.0), 6) for f in c.families}
        surprise.update({(c.cluster_id, f): v for f, v in s_vals.items()})
        s_rel = sum(s_vals.values()) / len(s_vals)
        for sym in F.SYMBOLS:
            drop = c.cluster_id in non_session or rng.random() < 0.06
            for f in c.families:
                panel_ok[(c.cluster_id, f, sym)] = not drop
            if c.cluster_id in non_session:
                continue                                                 # no bars at all (P0)
            e = random_existence(rng)
            closes = price_path(rng, s_rel, sym)
            if drop:
                ineligible.add((c.cluster_id, sym))
                e[5 + 35] = False                                        # an ineligible pair: missing endpoint
            if mutate_existence:
                e = mutate_existence(c.cluster_id, sym, list(e))
            if mutate_closes:
                closes = mutate_closes(c.cluster_id, sym, list(closes))
            windows[(c.cluster_id, sym)] = window_from_bars(c.cluster_id, sym, instant(c), bars_for(c, sym, e, closes))
        if core_mask_differs and c.group == "CPI" and i % 7 == 3:
            for sym in F.SYMBOLS:
                if panel_ok[(c.cluster_id, "CPI_MOM", sym)]:
                    panel_ok[(c.cluster_id, "CORE_CPI_MOM", sym)] = False   # family_ok differs (e.g. unusable S)
    b = assemble(clusters, windows, surprise, panel_ok)
    b.ineligible = ineligible
    b.non_session = non_session
    return b


def fresh(b: Built) -> Built:
    """The same synthetic inputs with a new (unused) target store and ledger."""
    out = assemble(b.clusters, b.windows, b.surprise, b.panel_ok, b.blocks)
    out.ineligible, out.non_session = b.ineligible, b.non_session
    return out


def with_surprise(b: Built, changes: Mapping[Tuple[str, str], float]) -> Built:
    s = dict(b.surprise)
    s.update(changes)
    return assemble(b.clusters, b.windows, s, b.panel_ok, b.blocks)


def with_window(b: Built, key: Tuple[str, str], closes_fn: Callable[[Window], Window]) -> Built:
    w = dict(b.windows)
    w[key] = closes_fn(w[key])
    return assemble(b.clusters, w, b.surprise, b.panel_ok, b.blocks)


def replace_close(w: Window, k: int, factor: float) -> Window:
    cl = list(w.closes)
    i = k - F.WINDOW[0]
    cl[i] = cl[i] * factor
    return replace(w, closes=tuple(cl))
