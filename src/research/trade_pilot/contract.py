"""Trade-eligibility pilot contract (M4-I2-D3; POST-INVENTORY DIAGNOSTIC).

Single source of the pilot's constants. The pilot investigates why Alpaca SIP minute bars are absent
in 110 frozen minutes by fetching Alpaca's HISTORICAL TRADES (never the latest-trade endpoint) for 60
frozen request intervals and classifying each minute with Alpaca's documented minute-bar rules.

It does not import or alter the frozen M4-I1 inventory or the frozen timestamp audit, never changes an
eligibility rule, threshold or the original NO GO, and never reads, computes with or persists a trade
price or size. Real execution is disabled without a separate, committed pilot authorization.
"""
from __future__ import annotations

from typing import Dict, Tuple

PILOT_VERSION = 1
PILOT_SCOPE = "m4-i2-d-trade-eligibility-pilot-v1"
LABEL = "POST-INVENTORY DIAGNOSTIC"

# --- endpoint (the only one this package can call) ----------------------------------------------------
BASE_URL = "https://data.alpaca.markets"
TRADES_PATH = "/v2/stocks/trades"
ENDPOINT = f"GET {BASE_URL}{TRADES_PATH}"
FEED = "sip"
SORT = "asc"
PAGE_LIMIT = 10000                      # documented maximum
SYMBOLS: Tuple[str, ...] = ("QQQ", "SPY")
# Listing tape: SPY is NYSE Arca-listed (CTA tape B), QQQ Nasdaq-listed (UTP tape C).
EXPECTED_TAPE: Dict[str, str] = {"SPY": "B", "QQQ": "C"}
CREDENTIAL_ENV_VARS: Tuple[str, ...] = ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")

# --- request bounds -----------------------------------------------------------------------------------
REQUEST_LIMITS: Dict[str, int] = {
    "max_requests": 200,                # every HTTP attempt (pages and retries) counts
    "max_pages_per_interval": 25,
    "page_limit": PAGE_LIMIT,
    "min_request_spacing_ms": 350,      # <= ~171 requests/min (Basic plan: 200/min)
    "max_response_bytes": 8 * 1024 * 1024,
    "max_retries_429": 3,
    "max_retries_transient": 2,         # 5xx and transport errors
    "max_wait_429_seconds": 60,
    "connect_timeout_seconds": 10,
    "read_timeout_seconds": 60,
}

# --- frozen window and control design (D1/D2) -------------------------------------------------------
WINDOW_FIRST, WINDOW_LAST = -31, 34     # 07:59 .. 09:04 ET for an 08:30 ET release (66 minutes)
WINDOW_CONTROL_OFFSETS: Tuple[int, ...] = (-31, -30, -16, -1, 0, 16, 34)   # complete (group D) windows
STRATA: Tuple[str, ...] = ("A", "B", "C", "D")
STRATUM_LABELS: Dict[str, str] = {
    "A": "SPY 2017 windows missing 07:59",
    "B": "QQQ 2016-2017 windows with a missing run of 5+ minutes",
    "C": "windows missing only 1-2 minutes",
    "D": "complete windows (positive controls)",
}

# --- timestamp-boundary ambiguity -----------------------------------------------------------------------
BOUNDARY_NS = 1_000_000_000             # primary: a price-setting trade within 1 s of a minute edge
SENSITIVITY_BOUNDARY_NS = 10_000_000_000  # reported only (does not change a classification)

# --- frozen specification files (deterministic bytes; identities below) ------------------------------
SPEC_DIR = "metadata/research/m4_trade_pilot_v1"
SAMPLE_MANIFEST = f"{SPEC_DIR}/sample_manifest.csv"
REQUEST_INTERVALS = f"{SPEC_DIR}/request_intervals.csv"
MINUTE_IDENTIFIERS = f"{SPEC_DIR}/minute_identifiers.csv"
CONDITION_RULES = f"{SPEC_DIR}/condition_rules.json"
PILOT_PROTOCOL = f"{SPEC_DIR}/pilot_protocol.json"
SPEC_FILES: Tuple[str, ...] = (SAMPLE_MANIFEST, REQUEST_INTERVALS, MINUTE_IDENTIFIERS, CONDITION_RULES,
                               PILOT_PROTOCOL)
# The sample identity reported in M4-I2-D2 (canonical CSV bytes, recovered unchanged).
SAMPLE_MANIFEST_SHA256 = "2d603adf9dbc3d753f9230e782fddbba048f1800efda1130e029647a424d9e14"
REQUEST_INTERVALS_SHA256 = "8646097a1999f9f0bfc5f2b7559517a7afb12ad6c89dc5e357f895da57d3f5ab"
MINUTE_IDENTIFIERS_SHA256 = "95fbf59d1fee48e2b65a4ae43642b4c8f9c0a40d19fe7f9d74a83df9a4f8e381"
CONDITION_RULES_SHA256 = "c27a0938176017ef637377594c6583e33a09348551fd16b95664f489261f72f3"
# D3-R1 (approved 2026-10-17): original protocol identity 09bc21d87fd462ba11456fa349540e9d85dee61ef0ab66e04e75977721e800d8
PILOT_PROTOCOL_SHA256 = "de14717b609bc9669d0ba1f588cdae6fef37ffebce0f1e7e6cafe075200ae2c6"
SPEC_SHA256: Dict[str, str] = {
    SAMPLE_MANIFEST: SAMPLE_MANIFEST_SHA256, REQUEST_INTERVALS: REQUEST_INTERVALS_SHA256,
    MINUTE_IDENTIFIERS: MINUTE_IDENTIFIERS_SHA256, CONDITION_RULES: CONDITION_RULES_SHA256,
    PILOT_PROTOCOL: PILOT_PROTOCOL_SHA256,
}
EXPECTED_COUNTS: Dict[str, int] = {"windows": 16, "intervals": 60, "missing_minutes": 110,
                                   "control_minutes": 129, "minutes": 239}

# --- frozen upstream diagnostics (read-only references) ----------------------------------------------
FROZEN_INVENTORY_REFERENCE: Dict[str, str] = {
    "inventory_tag": "m4-inventory-v1",
    "inventory_commit": "6311f015507093c1c5da1ebdf4fcff4d2221be02",
    "inventory_authorization_commit": "d1d76c0aa9342afd6d630ab862ded8f68f3d8922",
    "run_dir": "data/reports/m4_inventory/v1/run-01",
    "verdict": "NO GO",
    "manifest_sha256": "bf1f3b0bf8cf90a36d031fe818a968b9d635655d2a5539cebdc700f1f7aa4f71",
    "estar_fingerprint": "c682ce2503c8ec04aea63029ac3a603c42c1cc42ba3811e40ae644fb06731965",
}
TIMESTAMP_AUDIT_REFERENCE: Dict[str, str] = {
    "audit_tag": "m4-timestamp-audit-v1",
    "audit_commit": "a4fc6bfc254f8770dccf3e988333a75e64b251ff",
    "audit_authorization_commit": "b4e23393ac47b7d05cbfd7e89e9fc4bf47f48549",
    "run_dir": "data/reports/m4_timestamp_audit/v1/run-01",
    "manifest_sha256": "2cfb44f4b3a63ee0b9374626bd34d41581c3a8c2c6acab0bf1191b333205c1fa",
    "window_coverage_sha256": "8be686eb0b4e5ee2393156a5a9e30c5c8a753f3b9234c0fdbb240a08778c90ce",
}
PROTECTED_OUTPUT_DIRS: Tuple[str, ...] = (FROZEN_INVENTORY_REFERENCE["run_dir"], TIMESTAMP_AUDIT_REFERENCE["run_dir"])
OUTPUT_PARENT = "data/reports"
NY_TIMEZONE = "America/New_York"        # authorization validity clock
MAX_VALIDITY_DAYS = 14                  # expires_on - approval_date may not exceed this

# --- outcomes ---------------------------------------------------------------------------------------------
NO_REPORTED_TRADES = "NO_REPORTED_TRADES"
NON_PRICE_SETTING_TRADES_ONLY = "NON_PRICE_SETTING_TRADES_ONLY"
APPARENTLY_ELIGIBLE_NO_BAR = "APPARENTLY_ELIGIBLE_NO_BAR"
INCONCLUSIVE = "INCONCLUSIVE"
MISSING_OUTCOMES: Tuple[str, ...] = (NO_REPORTED_TRADES, NON_PRICE_SETTING_TRADES_ONLY, APPARENTLY_ELIGIBLE_NO_BAR,
                                     INCONCLUSIVE)
CONTROL_COMPATIBLE = "CONTROL_COMPATIBLE"
CONTROL_NO_REPORTED_TRADES = "CONTROL_NO_REPORTED_TRADES"
CONTROL_NON_PRICE_SETTING_ONLY = "CONTROL_NON_PRICE_SETTING_ONLY"
CONTROL_INCONCLUSIVE = "CONTROL_INCONCLUSIVE"
CONTROL_OUTCOMES: Tuple[str, ...] = (CONTROL_COMPATIBLE, CONTROL_NO_REPORTED_TRADES, CONTROL_NON_PRICE_SETTING_ONLY,
                                     CONTROL_INCONCLUSIVE)

# --- run statuses and exit codes ------------------------------------------------------------------------
COMPLETE = "COMPLETE"                   # all controls compatible; preregistered criteria evaluated
METHOD_CHECK_FAILED = "METHOD-CHECK-FAILED"   # published descriptively; criteria NOT evaluated
ACCESS_DENIED = "ACCESS-DENIED"         # HTTP 401/403; no fallback feed; failed manifest published
STOP_INTEGRITY = "STOP-INTEGRITY"       # response-contract violation; failed manifest published
EXECUTION_FAILED = "EXECUTION-FAILED"   # nothing published
REFUSED = "REFUSED"                     # nothing requested, nothing published
EXIT_CODES = {COMPLETE: 0, METHOD_CHECK_FAILED: 12, ACCESS_DENIED: 21, STOP_INTEGRITY: 20,
              EXECUTION_FAILED: 30, REFUSED: 3}
