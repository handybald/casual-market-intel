"""Deterministic seed derivation (P1 §21), the M3 convention with the M4 prefix.

  key  = "m4_predictive_value|v1|" + "|".join(str(part) for part in parts)     (no part may contain "|")
  seed = the first 8 bytes, big-endian, of SHA-256(key encoded as UTF-8)
  rng  = numpy.random.Generator(numpy.random.PCG64(numpy.random.SeedSequence(seed)))

There is no global RNG; every stochastic computation builds its own generator from explicit parts. The real-data key
of P1 §21.1 is ("realdata", candidate, test_id); calibration keys are ("inf", stage, W, E, w, candidate, test_id). S2
uses only synthetic keys. Bit identity is established for the reviewed numpy version only (dist:numpy in the provenance
record); no cross-version identity is claimed.
"""
from __future__ import annotations

import hashlib
from typing import Tuple

import numpy as np

from . import frozen as F
from .errors import InferenceStop


def seed_key(parts: Tuple, spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> str:
    spec = F.checked_spec(spec)
    if not isinstance(parts, tuple) or not parts:
        raise InferenceStop("invalid_seed_key", "seed parts must be a non-empty tuple")
    texts = [str(p) for p in parts]
    if any("|" in t for t in texts):
        raise InferenceStop("invalid_seed_key", "a seed part contains '|'")
    return spec.seed_prefix + "|".join(texts)


def derive_seed(parts: Tuple, spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> int:
    return int.from_bytes(hashlib.sha256(seed_key(parts, spec).encode("utf-8")).digest()[:8], "big")


def rng_for(parts: Tuple, spec: F.InferenceSpec = F.PROTOCOL_SPEC) -> np.random.Generator:
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence(derive_seed(parts, spec))))
