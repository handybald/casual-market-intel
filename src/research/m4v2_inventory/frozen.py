"""Frozen constants of the M4-v2 outcome-free inventory (m4-v2-methodology-protocol, 39be98f).

Every value is transcribed from the frozen M4-v2 protocol or inherited, unchanged, from M4-v1 where the
M4-v2 protocol says INHERITED. Nothing here was chosen with reference to any M4-v2 eligibility count
(none exists). Section references are to docs/research/m4_v2_methodology_protocol.md unless noted.
"""
from __future__ import annotations

import json
from typing import Any, Dict, Tuple

from src.research.m4v2_acquisition import contract as AC
from src.research.predictive_value.inventory import frozen as V1

INVENTORY_VERSION = 1
MANIFEST_VERSION = 1
INVENTORY_SCOPE = "m4-v2-outcome-free-inventory-v1"

# --- frozen documents (§AH identifiers) --------------------------------------------------------------------------
PROTOCOL = {"tag": "m4-v2-methodology-protocol", "commit": AC.METHODOLOGY_COMMIT}
PROBLEM_DEFINITION = {"tag": "m4-v2-problem-definition", "commit": AC.METHODOLOGY_COMMIT}
METHODOLOGY_DOCUMENTS: Dict[str, str] = dict(AC.METHODOLOGY_DOCUMENTS)
RECOVERY_AMENDMENT: Dict[str, str] = dict(AC.RECOVERY_AMENDMENT)

# --- window, references, regions (§E, §G, §H, §L, §O, §P, §V) ------------------------------------------------
WINDOW: Tuple[int, int] = (-35, 34)                 # K_ext (§E, §G)
WINDOW_LENGTH = WINDOW[1] - WINDOW[0] + 1           # 70
F_REGION: Tuple[int, int] = (-31, 34)               # F (§L)
DECISION_AGES: Tuple[int, ...] = (1, 5, 15, 30)     # problem definition §10
HORIZON_MINUTES = 5
ANCHOR_OFFSETS: Tuple[int, ...] = tuple(a - 1 for a in DECISION_AGES)      # §O: 0, 4, 14, 29
ENDPOINT_OFFSETS: Tuple[int, ...] = tuple(a + 4 for a in DECISION_AGES)    # §P: 5, 9, 19, 34
K_END: Tuple[int, ...] = (0, 4, 5, 9, 14, 19, 29, 34)                      # §V
assert K_END == tuple(sorted(set(ANCHOR_OFFSETS) | set(ENDPOINT_OFFSETS)))
REFERENCE_INSTANTS: Tuple[int, int] = (0, -30)      # R0 = P(0), R-30 = P(-30) (§H)
CHAIN_RANGE: Tuple[int, int] = (-30, -1)            # §Q: J_G = {j*(-30)} U {j in -30..-1 : E(j) = 1}
SESSION_START_LOCAL = (4, 0)                        # sigma(tau) = 04:00 America/New_York on d(tau) (§D)

# --- designs (§J, §K, §L P5-P7, §R) --------------------------------------------------------------------------------
A_PRIME, DESIGN_B, DESIGN_C = "A_prime", "B", "C"
DESIGNS: Tuple[str, ...] = (A_PRIME, DESIGN_B, DESIGN_C)                   # output order
G_OF: Dict[str, int] = {DESIGN_B: 0, DESIGN_C: 4}
N_MIN: Dict[int, int] = {0: 30, 4: 15}                                     # §R condition 4
CONFIRMATORY_DESIGN = DESIGN_C                                             # §J: sole confirmatory design

# --- precedence outcome codes (§L) ---------------------------------------------------------------------------------
EXCHANGE_CLOSED_SESSION = "exchange_closed_session"      # P0
PROVISIONAL = "provisional"                               # P1
PROVIDER_GAP_IN_WINDOW = "provider_gap_in_window"         # P2
RETRIEVAL_INCOMPLETE = "retrieval_incomplete"             # P2 (policy B only; unreachable under policy C, §M)
EXCHANGE_CLOSED = "exchange_closed"                       # P3
HALT_OR_NO_TRADE = "halt_or_no_trade_in_window"           # P4
INSUFFICIENT_MARKET_WINDOW = "insufficient_market_window"  # P5, A'
INSUFFICIENT_ENDPOINT = "insufficient_endpoint"           # P5, B and C
STALE_REFERENCE = "stale_reference"                       # P6, B and C
INSUFFICIENT_VOLATILITY_COVERAGE = "insufficient_volatility_coverage"  # P7, B and C
VALID = "valid"
STATUS_CODES: Tuple[str, ...] = (EXCHANGE_CLOSED_SESSION, PROVISIONAL, PROVIDER_GAP_IN_WINDOW, RETRIEVAL_INCOMPLETE,
                                 EXCHANGE_CLOSED, HALT_OR_NO_TRADE, INSUFFICIENT_MARKET_WINDOW, INSUFFICIENT_ENDPOINT,
                                 STALE_REFERENCE, INSUFFICIENT_VOLATILITY_COVERAGE, VALID)

# --- retrieval status under policy C (§M) --------------------------------------------------------------------------
COMPLETE = "COMPLETE"
NO_INTERVAL_NON_SESSION = "no_interval_non_session"       # non-session clusters have no collection interval

# --- inherited M4-v1 constants (§A, §C, §W, §Y, §Z, §AB: INHERITED) ------------------------------------------------
INHERITED_SCIENTIFIC: Dict[str, Any] = {k: V1.FROZEN_SCIENTIFIC[k] for k in (
    "families", "groups", "symbols", "primary_symbol", "secondary_symbol", "research_end", "evaluation_start_utc",
    "ny_timezone", "usable_event_status", "usable_surprise_std_status", "decision_ages_minutes", "horizon_minutes",
    "max_decision_age_minutes")}
INHERITED_THRESHOLDS: Dict[str, int] = dict(V1.INVENTORY_THRESHOLDS["thresholds"])   # §AB (amendment-01 values)
assert tuple(INHERITED_SCIENTIFIC["decision_ages_minutes"]) == DECISION_AGES
assert INHERITED_SCIENTIFIC["horizon_minutes"] == HORIZON_MINUTES
assert INHERITED_THRESHOLDS == {"n_min_train": 24, "min_fold1_train": 12, "min_val_block": 2, "n_folds": 4,
                                "min_n_eval": 24}

# --- inputs (§B) -------------------------------------------------------------------------------------------------
EVENT_TABLE = V1.FROZEN_INPUTS["event_table"]
EXCEPTION_REGISTRY = V1.FROZEN_INPUTS["exception_registry"]
RESEARCH_CONFIG = V1.FROZEN_INPUTS["research_config"]
REGISTRY_CONTENT_SHA256 = V1.FROZEN_DATA_IDENTITY["registry_content_sha256"]          # 12ec83cf...
EVENT_TABLE_CONTENT_SHA256 = V1.FROZEN_DATA_IDENTITY["event_table_content_sha256"]    # recorded; verified at real-data time
NYSE_CALENDAR_VERSION = AC.NYSE_CALENDAR_VERSION                                       # 4.6.1 (§B, §D)

# Read-only M4-v1 run-01 references (§A), never modified.
RUN01_DIR = "data/reports/m4_inventory/v1/run-01"
RUN01_SHA256: Dict[str, str] = {
    "calendar.csv": "9456d03e436348d3a7d222dce28e8e0466904884e4ec8404ae3ce45aa65da2b1",
    "unplaceable.csv": "32cd00c6b66560ca8050234df0cc0f89da1e91e672bcc0396a9d975a3473ffd5",
    "family_status.csv": "38f8b9f1e8ec1ed9a8741f9af9449c68a97643b5f095f518dab9cf01b202144e",
    "boundaries.csv": "00fea2286b648ea442817ee47645fe2d21028b7acbda4592f578fddd500a63a8",
    "bar_status.csv": "cea9be0bf29ab186c41af3950d0211d946aaf4c3f1eb0b16e5511eb992e40b8b",
    "manifest.json": "bf1f3b0bf8cf90a36d031fe818a968b9d635655d2a5539cebdc700f1f7aa4f71",
}
assert RUN01_SHA256["calendar.csv"] == AC.CALENDAR_SHA256
# The shared tables that must be byte-identical to run-01 (§C: calendar, unplaceable; §Y: boundaries; §AH "the
# shared tables, identical to run-01": family_status is design-independent and inherited unchanged, §W).
SHARED_TABLES: Tuple[str, ...] = ("calendar.csv", "unplaceable.csv", "family_status.csv", "boundaries.csv")

# The historical dataset of policy B: old_dataset_id of the cross-version diagnostic (§AH; amendment R6).
HISTORICAL_DATASET_ID = "core_market_alpaca_sip_1min_raw_qqq_spy"
HISTORICAL_FINGERPRINT = V1.FROZEN_DATA_IDENTITY["market_dataset_fingerprint"]          # sha256:b4c6573e...
HISTORICAL_BARS_TEMPLATE = V1.FROZEN_INPUTS["bars_template"]
HISTORICAL_BAR_YEARS: Tuple[int, ...] = tuple(V1.FROZEN_INPUTS["bar_years"])
HISTORICAL_DESCRIPTOR = "metadata/datasets/core_market_alpaca_sip_1min_raw_qqq_spy.json"
# The independent identity binding of the historical dataset (§B, policy B): "the 22 file SHA-256 values bound in the
# M4-I2-C3 timestamp-audit authorization". Read from the git objects of this commit (never from the working tree);
# the record bytes must have this SHA-256 and the commit must be an ancestor of HEAD.
C3_AUTHORIZATION: Dict[str, str] = {
    "path": "config/m4_timestamp_audit_authorization_v1.yaml",
    "commit": "b4e23393ac47b7d05cbfd7e89e9fc4bf47f48549",
    "sha256": "86c542ed332fe6730a4bf9456931aed898d24e3666d27eba817a41a837cfa586",
    "root_key": "m4_timestamp_audit_authorization",
    "hashes_key": "expected_input_byte_sha256",
}

# The bound data snapshot (§B policy C; D13 Stage-B binding, commit 1e7129b). Real profile only.
TRUSTED_ACQUISITION_ID = AC.ACQUISITION_ID                                             # alpaca-sip-m4v2-acq-v2
TRUSTED_FINGERPRINT = "sha256:5c590db758c9c5086c4c870ae8380aa6291a8e72381e6dcef80fe7adf6bb54b1"
assert TRUSTED_ACQUISITION_ID == "alpaca-sip-m4v2-acq-v2"

# --- outputs (§AH) -----------------------------------------------------------------------------------------------
OUTPUT_ROOT = "data/reports/m4v2_inventory/v1"
REAL_OUTPUT_DIR = f"{OUTPUT_ROOT}/run-01"
AUTHORIZATION_PATH = "config/m4v2_inventory_authorization_v1.yaml"      # does not exist; never written here
ESTAR_ID_PREFIX = "Estar-v2-"


def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def snapshot() -> Dict[str, Any]:
    """The frozen constants as recorded in every manifest."""
    return json.loads(canonical({
        "inventory_version": INVENTORY_VERSION, "inventory_scope": INVENTORY_SCOPE,
        "protocol": PROTOCOL, "problem_definition": PROBLEM_DEFINITION, "methodology_documents": METHODOLOGY_DOCUMENTS,
        "recovery_amendment": RECOVERY_AMENDMENT,
        "window": list(WINDOW), "f_region": list(F_REGION), "decision_ages": list(DECISION_AGES),
        "k_end": list(K_END), "reference_instants": list(REFERENCE_INSTANTS), "chain_range": list(CHAIN_RANGE),
        "session_start_local": "%02d:%02d" % SESSION_START_LOCAL, "designs": list(DESIGNS), "g_of": G_OF,
        "n_min": {str(k): v for k, v in N_MIN.items()}, "confirmatory_design": CONFIRMATORY_DESIGN,
        "inherited_scientific": INHERITED_SCIENTIFIC, "inherited_thresholds": INHERITED_THRESHOLDS,
        "registry_content_sha256": REGISTRY_CONTENT_SHA256, "event_table_content_sha256": EVENT_TABLE_CONTENT_SHA256,
        "nyse_calendar_version": NYSE_CALENDAR_VERSION, "run01_sha256": RUN01_SHA256,
        "shared_tables": list(SHARED_TABLES), "historical_dataset_id": HISTORICAL_DATASET_ID,
        "historical_fingerprint": HISTORICAL_FINGERPRINT, "historical_descriptor": HISTORICAL_DESCRIPTOR,
        "c3_authorization": C3_AUTHORIZATION}))
