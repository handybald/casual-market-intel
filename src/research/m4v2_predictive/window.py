"""Minute windows over K_ext = [-35, 34] and the decision-time access boundary (P2 §E, §F, §G, §D, §X).

A `Window` is built from timestamped bars of one (cluster, symbol):
  * s(k) = tau + 60 k seconds is the start of bar b(k) (§E); b(k) covers [s(k), s(k) + 60 s);
  * E(k) = 1 iff exactly one bar starts at s(k) (§F). A duplicate bar, a non-minute-aligned or timezone-naive
    timestamp, or a symbol mismatch is STOP-INTEGRITY (§F). Bars outside the window are not part of it (§G);
  * a missing bar is never filled or interpolated (§F); C(k) exists only where E(k) = 1;
  * a close that is non-finite or <= 0 aborts (P1 §2.4, applied by P2 §Q).
Non-session clusters (§X, P0) have no window: they are never panel_ok, so no feature or target is ever built for them.

`DecisionView(window, a)` is the only object the feature builder receives. It holds copies of offsets -35..a-1 only,
exposes E(k) and C(k) for k <= a - 1 and raises `FeatureCutoffViolation` for any later offset (§E: "the price at
instant k may use only bars j <= k - 1"; P1 §3: the anchor b(a-1) is complete at tau + a, target bars are not). Its
`pair_input()` is a frozen D14 `PairInput` whose later existence flags are masked, whose E(k) raises for k >= a and
whose pattern() refuses, so the frozen §H/§Q functions `j_star` and `chain` are reused unchanged and cannot see later
bars either.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Optional, Tuple
from zoneinfo import ZoneInfo

from src.research.m4v2_inventory import frozen as D14
from src.research.m4v2_inventory.eligibility import PairInput
from src.research.predictive_value.inventory.errors import InventoryStop

from . import frozen as F

UTC = dt.timezone.utc
NY = ZoneInfo("America/New_York")


class FeatureCutoffViolation(InventoryStop):
    """A decision-time feature tried to read a bar that is not complete at tau + a."""

    def __init__(self, detail: str = ""):
        super().__init__("feature_cutoff_violation", detail)


def session_start_s(tau_s: int) -> int:
    """σ(τ) = 04:00 America/New_York on d(τ) (P2 §D), as UTC epoch seconds."""
    d = dt.datetime.fromtimestamp(tau_s, tz=UTC).astimezone(NY).date()
    h, m = D14.SESSION_START_LOCAL
    return int(dt.datetime(d.year, d.month, d.day, h, m, tzinfo=NY).timestamp())


@dataclass(frozen=True)
class Window:
    cluster_id: str
    symbol: str
    tau_s: int
    sigma_s: int
    existence: Tuple[bool, ...]          # E(k), k = -35..34
    closes: Tuple[Optional[float], ...]  # C(k) where E(k) = 1, else None

    def __post_init__(self):
        if self.tau_s % 60:
            raise InventoryStop("cluster_not_minute_aligned", self.cluster_id)
        if len(self.existence) != F.WINDOW_LENGTH or len(self.closes) != F.WINDOW_LENGTH:
            raise InventoryStop("existence_length", f"{self.cluster_id}|{self.symbol}")
        for e, c in zip(self.existence, self.closes):
            if e != (c is not None):
                raise InventoryStop("window_inconsistent", f"{self.cluster_id}|{self.symbol}")
            if c is not None and (type(c) is not float or not math.isfinite(c) or c <= 0.0):
                raise InventoryStop("invalid_close", f"{self.cluster_id}|{self.symbol}: a close is non-finite or <= 0")

    @staticmethod
    def index(k: int) -> int:
        if not F.WINDOW[0] <= k <= F.WINDOW[1]:
            raise InventoryStop("offset_outside_window", f"offset {k} is outside [-35, 34]")
        return k - F.WINDOW[0]

    def s(self, k: int) -> int:
        return self.tau_s + 60 * k

    def E(self, k: int) -> bool:
        return self.existence[self.index(k)]

    def C(self, k: int) -> float:
        c = self.closes[self.index(k)]
        if c is None:
            raise InventoryStop("missing_bar", f"{self.cluster_id}|{self.symbol}: C({k}) requested but E({k}) = 0")
        return c

    def pattern(self) -> str:
        return "".join("1" if e else "0" for e in self.existence)


def window_from_bars(cluster_id: str, symbol: str, tau: dt.datetime,
                     bars: Iterable[Tuple[dt.datetime, str, float]]) -> Window:
    """Assemble the window of (cluster, symbol) from (timestamp_utc, symbol, close) rows (P2 §E, §F, §G)."""
    if tau.tzinfo is None or tau.utcoffset() != dt.timedelta(0):
        raise InventoryStop("timezone_naive_timestamp", f"{cluster_id}: the release instant must be UTC-aware")
    tau_s = int(tau.timestamp())
    closes: Dict[int, float] = {}
    for ts, sym, close in bars:
        if ts.tzinfo is None or ts.utcoffset() is None:
            raise InventoryStop("timezone_naive_timestamp", f"{cluster_id}|{symbol}")
        if sym != symbol:
            raise InventoryStop("symbol_mismatch", f"{cluster_id}|{symbol}: row for {sym}")
        sec = ts.timestamp()
        if sec != int(sec) or int(sec) % 60:
            raise InventoryStop("timestamp_not_minute_aligned", f"{cluster_id}|{symbol}")
        k = (int(sec) - tau_s) // 60
        if not F.WINDOW[0] <= k <= F.WINDOW[1]:
            continue                                            # outside K_ext: not part of the window (§G)
        if k in closes:
            raise InventoryStop("duplicate_bar", f"{cluster_id}|{symbol}: more than one bar at offset {k}")
        closes[k] = float(close)
    ks = range(F.WINDOW[0], F.WINDOW[1] + 1)
    return Window(cluster_id, symbol, tau_s, session_start_s(tau_s), tuple(k in closes for k in ks),
                  tuple(closes.get(k) for k in ks))


class _CutoffPairInput(PairInput):
    """A frozen D14 PairInput for decision-time use: its `existence` holds the true flags only up to the cutoff (later
    offsets are masked to 0 and carry no information), E(k) refuses any offset after the cutoff, and `pattern()`
    refuses outright. The frozen `j_star`/`chain` read E(j) for j <= -1 only, so their semantics are unchanged."""

    def E(self, k: int) -> bool:                                        # noqa: N802 (frozen name)
        limit = object.__getattribute__(self, "_limit")
        if k > limit:
            raise FeatureCutoffViolation(f"E({k}) requested; the decision cutoff is offset {limit}")
        return PairInput.E(self, k)

    def pattern(self):
        raise FeatureCutoffViolation("the full existence pattern is not decision-time information")


class DecisionView:
    """Read-only access to a window up to offset a - 1 (the last bar complete at tau + a).

    Capability separation: the view is built from COPIES of the window's existence flags and closes for offsets
    -35..a-1 only. It holds no reference to the Window, so no attribute, method or adapter of the view can reveal a
    later bar's existence or close. Full-window checks (bar assembly, target endpoints) happen outside it."""

    __slots__ = ("_cid", "_sym", "_tau", "_sigma", "_limit", "_exist", "_closes", "age")

    def __init__(self, window: Window, age: int):
        if age not in F.DECISION_AGES:
            raise InventoryStop("unknown_decision_age", str(age))
        n = (age - 1) - F.WINDOW[0] + 1                                   # offsets -35 .. a-1
        for name, value in (("_cid", window.cluster_id), ("_sym", window.symbol), ("_tau", window.tau_s),
                            ("_sigma", window.sigma_s), ("_limit", age - 1), ("_exist", tuple(window.existence[:n])),
                            ("_closes", tuple(window.closes[:n])), ("age", age)):
            object.__setattr__(self, name, value)

    def __setattr__(self, name, value):
        raise AttributeError("DecisionView is read-only")

    @property
    def cutoff(self) -> int:
        return self._limit

    @property
    def cluster_id(self) -> str:
        return self._cid

    @property
    def symbol(self) -> str:
        return self._sym

    @property
    def sigma_s(self) -> int:
        return self._sigma

    def s(self, k: int) -> int:
        return self._tau + 60 * k

    def _index(self, k: int) -> int:
        if k > self._limit:
            raise FeatureCutoffViolation(f"offset {k} requested at age {self.age}; the cutoff is {self._limit}")
        return Window.index(k)

    def E(self, k: int) -> bool:                                        # noqa: N802
        return self._exist[self._index(k)]

    def C(self, k: int) -> float:                                       # noqa: N802
        c = self._closes[self._index(k)]
        if c is None:
            raise InventoryStop("missing_bar", f"{self._cid}|{self._sym}: C({k}) requested but E({k}) = 0")
        return c

    def pair_input(self) -> PairInput:
        """The frozen D14 PairInput of this pair, with every offset after the cutoff masked and refused."""
        masked = self._exist + (False,) * (F.WINDOW_LENGTH - len(self._exist))
        p = _CutoffPairInput(self._cid, self._sym, self._tau, True, self._sigma, False, D14.COMPLETE, masked)
        object.__setattr__(p, "_limit", self._limit)
        return p


def windows_by_pair(windows: Iterable[Window]) -> Mapping[Tuple[str, str], Window]:
    out: Dict[Tuple[str, str], Window] = {}
    for w in windows:
        key = (w.cluster_id, w.symbol)
        if key in out:
            raise InventoryStop("duplicate_window", f"{key}")
        out[key] = w
    return out
