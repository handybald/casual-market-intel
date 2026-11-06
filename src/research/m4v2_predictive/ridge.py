"""The inherited ridge procedure 𝒜̂ (P2 §AA; P1 §5.3, §6.1-§6.7, §12.7(B), §16 item 5).

Model (P1 §6.1): (β̂0, β̂) = argmin (1/n) Σ (y_j - β0 - x̃_jᵀβ)² + λ‖β‖², x̃ standardized; the intercept is
unpenalized, so β̂0 = ȳ and β̂ = (G + λI)⁻¹ g with G = X̃ᵀX̃/n and g = X̃ᵀ(y - ȳ)/n. Every column, S included,
carries the same penalty (P1 §6.2). Prediction: ŷ = ȳ + ((x - mean) / sd)ᵀ β̂.

Standardization (P1 §6.2-§6.3): training-only, two-pass mean and population SD (ddof = 0); abort if
SD <= max(1e-12, 1e-4·|mean|). A column is never dropped.

Float64 guards (P1 §6.6, §12.7(B)), each an abort -> STOP: |G_ij| <= 1 + 1e-12; every eigenvalue of G + λI >= λ/2;
condition number of G + λI <= 1e12; a solver error; any non-finite intermediate, coefficient or prediction. Every
intermediate array is checked (P1 §6.6 "Every intermediate array is checked for finiteness"): training means and
standard deviations, standardized values, ȳ, G, g, eigenvalues, coefficients, predictions and objectives -- finite
inputs can overflow in (x - mean)², which is an abort, never clipped or replaced.

All λ of the grid come from one symmetric eigendecomposition of G (P1 §16 item 5: a scientifically equivalent
optimization; the naive direct solve is the test oracle). λ selection (P1 §5.3): the largest λ whose pooled
objective is <= (1 + 1e-12)·min; the full grid is used every time (P1 §6.5).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Sequence, Tuple

import numpy as np

from src.research.predictive_value.inventory.errors import InventoryStop

from .frozen import PROTOCOL_SPEC, ProcedureSpec


class RidgeAbort(InventoryStop):
    """A frozen numerical guard fired (P1 §6.6): the run aborts and STOPs; nothing is dropped or retried."""


def _finite(a: np.ndarray, what: str) -> None:
    if not np.all(np.isfinite(a)):
        raise RidgeAbort("non_finite_value", what)


def _real(v) -> bool:
    return isinstance(v, (int, float, np.floating, np.integer)) and not isinstance(v, (bool, np.bool_))


@dataclass(frozen=True)
class Standardizer:
    """Training-only column means and population SDs. Its state is validated on construction (finite, SD > 0,
    consistent dimensions) and, against the frozen §6.3 guard, wherever it is applied."""
    mean: Tuple[float, ...]
    sd: Tuple[float, ...]
    n: int

    def __post_init__(self):
        if not (isinstance(self.mean, tuple) and isinstance(self.sd, tuple) and len(self.mean) == len(self.sd) >= 1):
            raise RidgeAbort("shape_mismatch", "a standardizer needs equally long, non-empty mean and SD tuples")
        if type(self.n) is not int or self.n < 1:
            raise RidgeAbort("shape_mismatch", "a standardizer needs a positive integer training count")
        if not all(_real(v) and math.isfinite(v) for v in self.mean + self.sd):
            raise RidgeAbort("non_finite_value", "standardizer means and SDs must be finite")
        if not all(v > 0 for v in self.sd):
            raise RidgeAbort("standardization_guard", "standardizer SDs must be positive")


def validate_standardizer(st: Standardizer, spec: ProcedureSpec = PROTOCOL_SPEC) -> None:
    """The frozen §6.3 guard on supplied state: SD > max(1e-12, 1e-4·|mean|) for every column."""
    if not isinstance(st, Standardizer):
        raise RidgeAbort("shape_mismatch", "not a Standardizer")
    Standardizer.__post_init__(st)                    # re-check the invariants: state may bypass the constructor
    for j, (m, sd) in enumerate(zip(st.mean, st.sd)):
        if not sd > max(spec.sd_abs_tol, spec.sd_rel_tol * abs(m)):
            raise RidgeAbort("standardization_guard", f"column {j}: SD {sd!r} at mean {m!r}")


def standardize_fit(x: np.ndarray, spec: ProcedureSpec = PROTOCOL_SPEC) -> Standardizer:
    if x.ndim != 2 or x.shape[0] < 1:
        raise RidgeAbort("empty_training_set", "standardization needs at least one training row")
    _finite(x, "training features")
    n = x.shape[0]
    with np.errstate(over="ignore", invalid="ignore"):           # overflow is detected below, never suppressed
        mean = x.sum(axis=0) / n                                 # pass 1
        _finite(mean, "training means")
        sd = np.sqrt(((x - mean) ** 2).sum(axis=0) / n)          # pass 2, ddof = 0
    _finite(sd, "training standard deviations")                  # finite inputs can still overflow (x - mean)²
    for j in range(x.shape[1]):
        if not sd[j] > max(spec.sd_abs_tol, spec.sd_rel_tol * abs(mean[j])):
            raise RidgeAbort("standardization_guard", f"column {j}: SD {sd[j]!r} at mean {mean[j]!r}")
    return Standardizer(tuple(float(v) for v in mean), tuple(float(v) for v in sd), n)


def standardize_apply(st: Standardizer, x: np.ndarray, spec: ProcedureSpec = PROTOCOL_SPEC) -> np.ndarray:
    validate_standardizer(st, spec)
    x = np.asarray(x, dtype=np.float64)
    if x.ndim != 2 or x.shape[1] != len(st.mean):
        raise RidgeAbort("shape_mismatch", f"features with shape {x.shape} for a {len(st.mean)}-column standardizer")
    _finite(x, "features to standardize")
    with np.errstate(over="ignore", invalid="ignore"):
        z = (x - np.asarray(st.mean)) / np.asarray(st.sd)
    _finite(z, "standardized features")
    return z


@dataclass(frozen=True)
class RidgePath:
    """A fitted ridge path over the whole λ grid on one training set. State is validated on construction."""
    standardizer: Standardizer
    intercept: float                     # ȳ
    betas: np.ndarray                    # shape (len(λ), p), standardized scale
    spec: ProcedureSpec = PROTOCOL_SPEC

    def __post_init__(self):
        validate_standardizer(self.standardizer, self.spec)
        if not (_real(self.intercept) and math.isfinite(self.intercept)):
            raise RidgeAbort("non_finite_value", "the intercept must be finite")
        b = self.betas
        if not isinstance(b, np.ndarray) or b.shape != (len(self.spec.lambdas), len(self.standardizer.mean)):
            raise RidgeAbort("shape_mismatch", "coefficients must have shape (len(λ grid), number of columns)")
        _finite(b, "coefficients")

    def predict(self, x: np.ndarray) -> np.ndarray:
        """Predictions for every λ: shape (len(λ), rows)."""
        z = standardize_apply(self.standardizer, x, self.spec)
        with np.errstate(over="ignore", invalid="ignore"):
            out = self.intercept + self.betas @ z.T
        _finite(out, "predictions")
        return out


def check_system(gram: np.ndarray, eigenvalues: np.ndarray, lam: float, spec: ProcedureSpec = PROTOCOL_SPEC) -> None:
    """The §12.7(B) and §6.6 guards for G + λI."""
    if np.any(np.abs(gram) > 1.0 + spec.gram_tol):
        raise RidgeAbort("gram_entry_guard", "an entry of G exceeds 1 + 1e-12 in magnitude")
    shifted = eigenvalues + lam
    if np.any(shifted < spec.eig_floor_fraction * lam):
        raise RidgeAbort("eigenvalue_guard", f"an eigenvalue of G + λI is below λ/2 at λ = {lam!r}")
    cond = float(np.max(shifted) / np.min(shifted))
    if not np.isfinite(cond) or cond > spec.cond_max:
        raise RidgeAbort("condition_number_guard", f"cond(G + λI) = {cond!r} at λ = {lam!r}")


def fit_path(x: np.ndarray, y: Sequence[float], spec: ProcedureSpec = PROTOCOL_SPEC) -> RidgePath:
    y = np.asarray(y, dtype=np.float64)
    if y.ndim != 1 or y.shape[0] != x.shape[0]:
        raise RidgeAbort("shape_mismatch", "training targets and features differ in length")
    _finite(y, "training targets")
    st = standardize_fit(x, spec)
    z = standardize_apply(st, x, spec)
    n = x.shape[0]
    with np.errstate(over="ignore", invalid="ignore"):
        ybar = float(y.sum() / n)
        _finite(np.asarray(ybar), "training target mean")
        gram = (z.T @ z) / n
        g = (z.T @ (y - ybar)) / n
    _finite(gram, "Gram matrix")
    _finite(g, "moment vector")
    try:
        ev, vec = np.linalg.eigh(gram)
    except np.linalg.LinAlgError as exc:                          # a solver error aborts (P1 §6.6)
        raise RidgeAbort("solver_error", str(exc)) from None
    _finite(ev, "eigenvalues")
    vg = vec.T @ g
    betas = np.empty((len(spec.lambdas), x.shape[1]), dtype=np.float64)
    for i, lam in enumerate(spec.lambdas):
        check_system(gram, ev, lam, spec)
        with np.errstate(over="ignore", invalid="ignore"):
            betas[i] = vec @ (vg / (ev + lam))
    _finite(betas, "coefficients")
    return RidgePath(st, ybar, betas, spec)


def select_lambda(objectives: Sequence[float], spec: ProcedureSpec = PROTOCOL_SPEC) -> int:
    """P1 §5.3 implementation rule: the largest λ (highest grid index) with objective <= (1 + tol)·min."""
    obj = np.asarray(objectives, dtype=np.float64)
    if obj.shape != (len(spec.lambdas),):
        raise RidgeAbort("objective_shape", "one pooled objective per grid λ is required")
    _finite(obj, "pooled validation objective")
    bound = (1.0 + spec.tie_rel_tol) * float(obj.min())
    return int(max(i for i in range(len(obj)) if obj[i] <= bound))
