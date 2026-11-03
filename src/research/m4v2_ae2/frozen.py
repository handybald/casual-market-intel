"""Frozen constants of the M4-v2 §AE2 pre-fit surprise diagnostics.

Sources: methodology §AE2 (m4-v2-methodology-protocol, 39be98f) and the approved prospective numerical clarification
`docs/research/m4_v2_ae2_numerical_clarification_01.md` (tag m4-v2-ae2-numerical-clarification-01 -> dd91be1),
referred to below as "clarification C1-C11". Nothing here was chosen with reference to any real surprise value.
"""
from __future__ import annotations

from typing import Dict, Tuple

from src.research.m4v2_inventory import frozen as D14
from src.research.predictive_value.inventory import frozen as V1

AE2_VERSION = 1
MANIFEST_VERSION = 1
AE2_SCOPE = "m4-v2-ae2-surprise-diagnostics-v1"

# --- frozen documents ---------------------------------------------------------------------------------------------
PROTOCOL = dict(D14.PROTOCOL)
PROBLEM_DEFINITION = dict(D14.PROBLEM_DEFINITION)
METHODOLOGY_DOCUMENTS: Dict[str, str] = dict(D14.METHODOLOGY_DOCUMENTS)
CLARIFICATION: Dict[str, str] = {
    "path": "docs/research/m4_v2_ae2_numerical_clarification_01.md",
    "tag": "m4-v2-ae2-numerical-clarification-01",
    "commit": "dd91be146b6d31acd1b62bcd33f1c77455e54587",
    "sha256": "94b4d5ecc31d469d08dd2146c5106494f22c013adf749808607a2d12e01da6fb",
}

# --- the bound D14 result (clarification C10.1) ---------------------------------------------------------------------
D14_BINDING: Dict[str, str] = {
    "path": "metadata/research/m4v2_inventory_d14_result_binding_v1.json",
    "commit": "631eeab64298031e649e562e14bc151d4e3a5709",
    "sha256": "0ed2cb639060448a61d187733020835bf4877b92586f748fa0ac04af280d54ae",
}
D14_OUTPUT_DIR = D14.REAL_OUTPUT_DIR
D14_MANIFEST_SHA256 = "8c41c4a7e3ce501887b21a58dc4024e181363f39d2490cacdff9b58f80a014e6"
ESTAR_V2_FINGERPRINT = "b2dbf70b3d256050be3a2ce84f4cdc1a0a45d61fed683999fb9c56323cf2a799"
ESTAR_V2_ID = "Estar-v2-b2dbf70b3d256050"
TRUSTED_FINGERPRINT = D14.TRUSTED_FINGERPRINT
STAGE_B_RECORD_PATH = "config/m4v2_stage_b_verification_v2.yaml"
STAGE_B_RECORD_SHA256 = "c7046ce5d04a89a696a5c4b672f909ac54917004dadf4ea9bccf301de3ecd3ca"
REQUIRED_D14_VERDICT = "GO-ELIGIBLE"                       # §AE2 timing: only after GO-ELIGIBLE with E*-v2 frozen
D14_OUTPUT_COUNT = 18

# --- authorized inputs (§AE2 data permissions; clarification C3) ---------------------------------------------------
EVENT_TABLE = D14.EVENT_TABLE
D14_SEMANTIC_INPUTS: Tuple[str, ...] = ("bar_status_A_prime.csv", "bar_status_B.csv", "bar_status_C.csv",
                                        "panel_eligibility.csv")       # observation_detail.csv is permitted but unused
EVENT_PROJECTION: Tuple[str, ...] = ("event_id", "event_family", "release_timestamp_utc", "symbol", "event_status",
                                     "surprise_std_status", "surprise_std")          # clarification C3.3, exactly
USABLE_EVENT_STATUS = V1.FROZEN_SCIENTIFIC["usable_event_status"]                    # "usable"
USABLE_SURPRISE_STD_STATUS = V1.FROZEN_SCIENTIFIC["usable_surprise_std_status"]      # "ok"

# --- dimensions and encodings (clarification C4, C5, C9) -----------------------------------------------------------
FAMILIES: Tuple[str, ...] = tuple(V1.FROZEN_SCIENTIFIC["families"])                  # CPI_MOM, CORE_CPI_MOM, NFP
SYMBOLS: Tuple[str, ...] = tuple(V1.FROZEN_SCIENTIFIC["symbols"])                    # SPY, QQQ
DESIGNS: Tuple[str, ...] = D14.DESIGNS                                               # A_prime, B, C
SIGNS: Tuple[int, ...] = (-1, 0, 1)
QUARTILES: Tuple[int, ...] = (1, 2, 3, 4)
BAR_STATUS_FILE = {D14.A_PRIME: "bar_status_A_prime.csv", D14.DESIGN_B: "bar_status_B.csv",
                   D14.DESIGN_C: "bar_status_C.csv"}
VALID = D14.VALID
RHO_SCALE = 1_000_000

# --- outputs (§AE2 output schema; clarification C9) ----------------------------------------------------------------
SIGN_FILE = "s_sign_eligibility.csv"
QUARTILE_FILE = "s_abs_quartile_eligibility.csv"
SPEARMAN_FILE = "s_spearman.csv"
HEADERS: Dict[str, Tuple[str, ...]] = {
    SIGN_FILE: ("event_family", "symbol", "design", "sign", "n_clusters", "n_eligible"),
    QUARTILE_FILE: ("event_family", "symbol", "design", "quartile", "n_clusters", "n_eligible"),
    SPEARMAN_FILE: ("event_family", "symbol", "design", "n", "rho_e6"),
}
GRID_ROWS = {SIGN_FILE: 54, QUARTILE_FILE: 72, SPEARMAN_FILE: 18}
MANIFEST = "manifest.json"                       # provenance only (input/output identities); not a scientific output
OUTPUT_FILES: Tuple[str, ...] = (QUARTILE_FILE, SIGN_FILE, SPEARMAN_FILE, MANIFEST)
REAL_OUTPUT_DIR = "data/reports/m4v2_ae2/v1/run-01"
AUTHORIZATION_PATH = "config/m4v2_ae2_authorization_v1.yaml"      # does not exist; never written here

assert len(FAMILIES) * len(SYMBOLS) * len(DESIGNS) * len(SIGNS) == GRID_ROWS[SIGN_FILE]
assert len(FAMILIES) * len(SYMBOLS) * len(DESIGNS) * len(QUARTILES) == GRID_ROWS[QUARTILE_FILE]
assert len(FAMILIES) * len(SYMBOLS) * len(DESIGNS) == GRID_ROWS[SPEARMAN_FILE]


def snapshot() -> Dict[str, object]:
    return {"ae2_version": AE2_VERSION, "ae2_scope": AE2_SCOPE, "protocol": PROTOCOL,
            "problem_definition": PROBLEM_DEFINITION, "clarification": CLARIFICATION, "d14_binding": D14_BINDING,
            "d14_manifest_sha256": D14_MANIFEST_SHA256, "estar_v2": {"fingerprint": ESTAR_V2_FINGERPRINT,
                                                                   "id": ESTAR_V2_ID},
            "event_projection": list(EVENT_PROJECTION), "d14_semantic_inputs": list(D14_SEMANTIC_INPUTS),
            "families": list(FAMILIES), "symbols": list(SYMBOLS), "designs": list(DESIGNS), "signs": list(SIGNS),
            "quartiles": list(QUARTILES), "rho_scale": RHO_SCALE}
