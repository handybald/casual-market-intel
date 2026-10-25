"""Frozen M4-v2 Alternative C acquisition contract (methodology Appendix P4; tag m4-v2-methodology-protocol).

Single source of the acquisition constants. Every value below is the owner-approved D10-R1 value of
Appendix P4.1-P4.8 (approved 2026-10-18, M4-v2-D11-FREEZE). The implementation settings that
Appendix P4.9 leaves to the Stage-A implementation freeze are recorded in docs/research/m4_v2_acquisition_implementation_decisions.md
and in the module that applies them. Nothing here is a scientific eligibility rule: the pipeline
collects and verifies the planned intervals only and never evaluates bars against the methodology.
"""
from __future__ import annotations

from typing import Dict, Tuple

CONTRACT_VERSION = 1
# Preassigned (P4.8); independent of every data hash. Recovery amendment 01 (R1-R5) replaces the interrupted,
# NOT VERIFIED "alpaca-sip-m4v2-acq-v1" (retained for audit, never reused) with this single fresh acquisition.
ACQUISITION_ID = "alpaca-sip-m4v2-acq-v2"
ACQUISITION_SCOPE = "m4-v2-alternative-c-acquisition-v1"

# --- frozen methodology (milestone 1) ---------------------------------------------------------------------
METHODOLOGY_COMMIT = "39be98fbf3653a6537b386ca95c4f0b8250f8682"
METHODOLOGY_TAGS: Tuple[str, ...] = ("m4-v2-problem-definition", "m4-v2-methodology-protocol")
METHODOLOGY_DOCUMENTS: Dict[str, str] = {
    "docs/research/m4_v2_research_problem_definition.md":
        "46d80841a0635a42eb46c82be0640c93a9bfe20ed36de79128a48fa0f7b0c329",
    "docs/research/m4_v2_methodology_protocol.md":
        "e35bd6be7a1848346416ae13ee0173c46ca2366b0af6d0c1da9d7f2abb997617",
}

# --- acquisition recovery amendment 01 (append-only, versioning only) -----------------------------------------
# Owner-approved (M4-v2-D13-RECOVERY-A). Bound separately from the frozen methodology above, which is unchanged:
# the annotated tag must point at RECOVERY_AMENDMENT["commit"], and the document must have the bound SHA-256
# both at that commit and in the working tree (authorization.check_recovery_amendment).
RECOVERY_AMENDMENT: Dict[str, str] = {
    "path": "docs/research/m4_v2_acquisition_recovery_amendment_01.md",
    "sha256": "648e395a7647f9de94d83fed56a4591de62950de360a08d4439a3ae862ac299a",
    "tag": "m4-v2-acquisition-recovery-amendment-01",
    "commit": "201baad12ab96b90fb60c743503599bba9ea6ebf",
}

# --- release-cluster universe (P4.1) ------------------------------------------------------------------------
CALENDAR_PATH = "data/reports/m4_inventory/v1/run-01/calendar.csv"     # frozen run-01 calendar (read-only)
CALENDAR_SHA256 = "9456d03e436348d3a7d222dce28e8e0466904884e4ec8404ae3ce45aa65da2b1"
CALENDAR_HEADER: Tuple[str, ...] = ("cluster_id", "instant_utc", "group", "ny_date", "families_present",
                                    "is_eval_step")
NY_TIMEZONE = "America/New_York"
NYSE_CALENDAR_NAME = "NYSE"
NYSE_CALENDAR_VERSION = "4.6.1"                    # pandas_market_calendars (methodology §D)
RESEARCH_END = "2026-09-30"                        # every planned end lies on or before this NY date
SYMBOLS: Tuple[str, ...] = ("QQQ", "SPY")          # interval order within a cluster
EXPECTED_UNIVERSE: Dict[str, object] = {
    "calendar_clusters": 255,
    "cpi_clusters": 127,                           # each shared by CPI and Core CPI
    "nfp_clusters": 128,
    "non_session_dates": ("2017-04-14", "2020-04-10", "2021-04-02", "2023-04-07", "2026-04-03"),
    "session_clusters": 250,
    "intervals": 500,
    "first_cluster_id": "2016-01-08T13:30:00Z",
    "last_cluster_id": "2026-09-11T12:30:00Z",
}

# --- logical interval and HTTP encoding (P4.1) --------------------------------------------------------------
OFFSET_FIRST, OFFSET_LAST = -35, 34                # bar starts [tau - 35 min, tau + 35 min)
N_OFFSETS = OFFSET_LAST - OFFSET_FIRST + 1         # 70
REQUEST_START_OFFSET_MIN = OFFSET_FIRST            # start = tau - 35 min (inclusive)
REQUEST_END_OFFSET_MIN = OFFSET_LAST               # end   = tau + 34 min (inclusive)
PROVIDER_RECENCY_RESTRICTION_S = 15 * 60           # Basic plan: latest 15 minutes restricted

# --- endpoint and request parameters (P4.2) -------------------------------------------------------------------
BASE_URL = "https://data.alpaca.markets"
BARS_PATH = "/v2/stocks/bars"
ENDPOINT = f"GET {BASE_URL}{BARS_PATH}"
# Exact query parameter order of the canonical request string; `page_token` only on continuations.
QUERY_ORDER: Tuple[str, ...] = ("symbols", "timeframe", "start", "end", "limit", "adjustment", "feed", "sort",
                                "currency", "page_token")
FIXED_QUERY: Dict[str, str] = {"timeframe": "1Min", "limit": "1000", "adjustment": "raw", "feed": "sip",
                               "sort": "asc", "currency": "USD"}      # `asof` is never sent
PAGE_LIMIT = 1000
CREDENTIAL_ENV_VARS: Tuple[str, ...] = ("APCA_API_KEY_ID", "APCA_API_SECRET_KEY")
CREDENTIAL_HEADERS: Tuple[str, ...] = ("APCA-API-KEY-ID", "APCA-API-SECRET-KEY")

# --- operational limits (P4.3, P4.4) ----------------------------------------------------------------------------
LIMITS: Dict[str, int] = {
    "concurrency": 1,
    "max_attempts_per_minute": 60,
    "min_start_spacing_ms": 1000,
    "rolling_window_s": 60,
    "max_starts_in_rolling_window": 60,
    "attempt_timeout_s": 30,                       # total: DNS, TCP, TLS and body
    "max_additional_retries_per_page": 2,          # at most 3 attempts per page
    "max_pages_per_interval": 3,
    "max_response_bytes": 2 * 1024 * 1024,         # 2 MiB per response body
    "global_attempt_budget": 1500,
    "backoff_base_s": 2,                           # wait_k = min(60, max(2 * 4^(k-1), R))
    "backoff_factor": 4,
    "max_wait_s": 60,
    "rate_limit_reset_margin_s": 1,
}

# --- status and transport classification (P4.4) ------------------------------------------------------------------
RETRYABLE_HTTP: Tuple[int, ...] = (408, 429, 500, 502, 503, 504)
ABORT_HTTP_DOCUMENTED: Tuple[int, ...] = (400, 401, 403)              # every other non-200 status also aborts
RETRY = "retry"
ABORT = "abort"


def http_status_action(status: int) -> str:
    """P4.4 status classes: 200 -> "accept" (page validation follows), RETRYABLE_HTTP -> RETRY, every other
    status (400, 401, 403, 3xx, 404, ...) -> ABORT. The status decides first: a later body timeout, truncation
    or worker failure never turns an abort status into a retry."""
    if status == 200:
        return "accept"
    return RETRY if status in RETRYABLE_HTTP else ABORT
# Transport classes (approved transport policy, P4.4). The exact client-exception mapping is in
# transport.classify_transport_exception and TRANSPORT_EXCEPTION_MAPPING.
TRANSPORT_CLASSES: Dict[str, str] = {
    "dns_transient": RETRY,
    "connection_refused": RETRY,
    "connection_reset": RETRY,
    "connection_timeout": RETRY,
    "attempt_timeout": RETRY,
    "truncated_body": RETRY,
    "dns_permanent": ABORT,
    "dns_unclassified": ABORT,
    "tls_certificate_verification_failed": ABORT,
    "tls_error_unclassified": ABORT,
    "transport_unclassified": ABORT,
}

# --- outcomes ------------------------------------------------------------------------------------------------------
COMPLETE = "COMPLETE"
FAILED = "FAILED"
VERIFIED = "VERIFIED"
NOT_VERIFIED = "NOT VERIFIED"
ATTEMPT_ACCEPTED = "accepted"
ATTEMPT_RETRYABLE = "retryable_failure"
ATTEMPT_ABORTED = "aborted"
ATTEMPT_RATE_WAIT_EXCEEDED = "rate_wait_exceeded"      # a budget reservation; no HTTP attempt was started
ATTEMPT_OUTCOMES: Tuple[str, ...] = (ATTEMPT_ACCEPTED, ATTEMPT_RETRYABLE, ATTEMPT_ABORTED, ATTEMPT_RATE_WAIT_EXCEEDED)
DISPATCH_STARTED = "started"                   # an HTTP attempt was started (worker launched / transport called)
DISPATCH_NOT_STARTED = "not_started"           # a budget reservation consumed without any network attempt
SKIP_PROVIDER_RESET = "provider_reset_wait"    # P4.3: the active X-RateLimit-Reset deadline is > 60 s away
SKIP_RETRY_BACKOFF = "retry_backoff_wait"      # P4.4: max(2 s * 4^(k-1), R) > 60 s
SKIP_REASONS: Tuple[str, ...] = (SKIP_PROVIDER_RESET, SKIP_RETRY_BACKOFF)
REASON_BUDGET_EXHAUSTED = "budget_exhausted"
REASON_PAGE_CAP_EXCEEDED = "page_cap_exceeded"
REASON_ABORTED = "aborted"
REASON_RATE_WAIT_EXCEEDED = "rate_wait_exceeded"

# --- storage layout (P4.7; P4.9 items 6 and 7) ----------------------------------------------------------------------
RAW_DIR = f"data/raw/{ACQUISITION_ID}"
INTERIM_DIR = f"data/interim/{ACQUISITION_ID}"
DESCRIPTOR_PATH = f"metadata/datasets/{ACQUISITION_ID}.json"
ATTEMPT_LOG = "attempt_log.csv"                    # in RAW_DIR
INTERVAL_RECORD = "interval_record.csv"            # in RAW_DIR
MANIFEST = "snapshot_manifest.json"                # in INTERIM_DIR
BINDING_RECORD = "fingerprint_binding.json"        # in INTERIM_DIR (VERIFIED only)
ATTEMPT_SUPERVISION = "attempt_supervision.csv"    # in RAW_DIR: dispatch, timing and worker evidence per row
RESPONSE_EVIDENCE = "response_evidence.csv"        # in RAW_DIR: rate-header evidence per received response
INVENTORY_PROJECTION = "inventory_projection.csv"  # in INTERIM_DIR: timestamps and provenance only, no prices
NORMALIZED_FILE = "{symbol}.parquet"               # in INTERIM_DIR, one per symbol
RAW_BODY_FILE = "{symbol}/{cluster_key}/p{page_index}_a{attempt_index}.json"   # in RAW_DIR

# --- Stage-A specification files (calendar-derived metadata; no prices) ---------------------------------------
SPEC_DIR = "metadata/research/m4v2_acquisition_v1"
CLUSTER_LIST = f"{SPEC_DIR}/clusters.csv"
PLANNED_INTERVALS = f"{SPEC_DIR}/planned_intervals.csv"
# Stage-A v3 control records (amendment R5). The acq-v1 configuration and authorization files stay unchanged and
# cannot authorize this acquisition.
CONFIGURATION_PATH = "config/m4v2_acquisition_v2.json"
AUTHORIZATION_PATH = "config/m4v2_acquisition_authorization_v2.yaml"   # does not exist; never written here
STAGE_B_RECORD_PATH = "config/m4v2_stage_b_verification_v2.yaml"      # does not exist; written after Stage B only
MAX_VALIDITY_DAYS = 14

# --- hard attempt deadline (P4.3 "30 s total"; P4.9 item 11) ------------------------------------------------
# One supervised worker process per HTTP attempt. The parent starts the 30 s deadline (monotonic) before the
# worker is launched, terminates the worker's process group when the deadline passes, and confirms that it
# has exited before any further attempt. These values bound post-deadline CLEANUP only; they never extend
# the 30 s attempt limit.
WORKER: Dict[str, object] = {
    "isolation": "one subprocess per HTTP attempt, own process group, minimal environment, python -I",
    "startup": "pre-launched inert worker: launched and ready BEFORE the attempt; network only after the "
               "start command, which is sent after the 30 s deadline has started",
    "launch_timeout_s": 10.0,                      # launch -> exact readiness line (outside any attempt), else abort
    "self_deadline_margin_s": 1.0,                 # the real target's own timeout = 30 s - 1 s, so a pre-header
                                                   # failure is REPORTED by the worker before the parent deadline
    "term_grace_s": 0.5,                           # SIGTERM to the group, then SIGKILL after this grace
    "reap_timeout_s": 5.0,                         # SIGKILL must be confirmed within this time, else abort
    "max_request_frame_bytes": 65536,              # parent -> worker request (URL, headers, limits)
    "max_meta_bytes": 16384,                       # worker -> parent metadata (status, selected headers)
}
WORKER_MODE_PROCESS = "process"
WORKER_MODE_IN_PROCESS = "in_process"              # synthetic in-process fake transports (tests only)
WORKER_TERMINATIONS: Tuple[str, ...] = ("exited", "sigterm", "sigkill")

# --- supported runtime and bound dependency distributions (P4.8 "Dependency versions") ----------------------
SUPPORTED_RUNTIME: Dict[str, object] = {"python_major_minor": "3.12", "ssl_library": "OpenSSL",
                                        "min_openssl_version_info": [1, 1, 1]}
# Every third-party distribution in the acquisition's import closure, including transitive dependencies.
DEPENDENCY_DISTRIBUTIONS: Tuple[str, ...] = (
    "certifi", "charset-normalizer", "exchange_calendars", "idna", "korean_lunar_calendar", "numpy", "pandas",
    "pandas_market_calendars", "pyarrow", "pyluach", "python-dateutil", "pytz", "PyYAML", "requests", "six",
    "toolz", "tzdata", "urllib3")

# --- D10 documentation evidence (P4.10; re-fetched and re-hashed at milestone 2) -------------------------------------
DOCUMENTATION_EVIDENCE: Tuple[Dict[str, str], ...] = (
    {"url": "https://docs.alpaca.markets/us/reference/stockbars", "retrieved_utc": "2026-10-18T13:45:50Z",
     "sha256": "336443bcf78c966fc00d9811260aad5cf9520eb3153ef6ee2eeae30c713bce52"},
    {"url": "https://docs.alpaca.markets/us/docs/about-market-data-api", "retrieved_utc": "2026-10-18T13:45:51Z",
     "sha256": "9f792c0aa33fff438f2b29ea8950b48c03d1532080855370bb684da928b7fc47"},
    {"url": "https://docs.alpaca.markets/us/docs/market-data-faq", "retrieved_utc": "2026-10-18T13:45:52Z",
     "sha256": "8905c274d7f172c680518d6ac44c1180fd741dca786c2926f50678264be32c08"},
)

# --- milestone-2 documentation evidence (P4.8 "re-fetched and re-hashed immediately before milestone 2") ---------
# Re-fetched 2026-10-22 (M4-v2-D12-C) from the public documentation host only. The raw bytes differ from D10 only
# by documentation-platform metadata (ReadMe release 5.926.0 -> 5.931.1, asset hashes, page "updatedAt" values,
# relative "N days ago" labels); the visible text and every relied-on semantic of P4.10 are unchanged. The
# snapshots are kept locally (git-ignored) in data/reports/m4v2_acquisition/documentation_m2/. An execution
# authorization must carry exactly these entries.
MILESTONE2_DOCUMENTATION_EVIDENCE: Tuple[Dict[str, str], ...] = (
    {"url": "https://docs.alpaca.markets/us/reference/stockbars", "retrieved_utc": "2026-10-22T17:53:22Z",
     "sha256": "f29ae7738731a1c5f32639dbe44704858c9e5f1aacd6eb4e97002b444a615000"},
    {"url": "https://docs.alpaca.markets/us/docs/about-market-data-api", "retrieved_utc": "2026-10-22T17:53:23Z",
     "sha256": "35f19d9a6c58079ffaad845bb3332eef5d7926a46344a9a59ccf12ad531dd98e"},
    {"url": "https://docs.alpaca.markets/us/docs/market-data-faq", "retrieved_utc": "2026-10-22T17:53:26Z",
     "sha256": "2de71b50943a1db11761eb30ae38ddd41ad49999afdf1e05db9a0ebb7a7580da"},
)

# --- Stage-A v3 documentation evidence (P4.8 re-verification before the Stage-A v3 freeze; amendment R8) ---------
# Re-fetched 2026-10-25 (M4-v2-D13-RECOVERY-A) from the public documentation host only. Against milestone 2 the raw
# bytes differ only by documentation-platform metadata (ReadMe release 5.931.1 -> 5.934.0, site configuration flags,
# platform "sha" entries, chunk ids, CDN beacon) and one relative "N days ago" label; the visible text and every
# relied-on semantic of P4.10 are unchanged. Snapshots kept locally (git-ignored) in
# data/reports/m4v2_acquisition/documentation_v3/. An execution authorization must carry exactly these entries.
STAGE_A_V3_DOCUMENTATION_EVIDENCE: Tuple[Dict[str, str], ...] = (
    {"url": "https://docs.alpaca.markets/us/reference/stockbars", "retrieved_utc": "2026-10-25T18:38:01Z",
     "sha256": "b5936c24de54254b3e13f217f6f7f069ff52f3bdc0fbb48e14c68bff451812bf"},
    {"url": "https://docs.alpaca.markets/us/docs/about-market-data-api", "retrieved_utc": "2026-10-25T18:38:02Z",
     "sha256": "92e982118db815c8f176aba35782ce8ce6464dc9a0e1c5f795e900febc8b958b"},
    {"url": "https://docs.alpaca.markets/us/docs/market-data-faq", "retrieved_utc": "2026-10-25T18:38:04Z",
     "sha256": "1a1459f5ef2286b954d0c1909b4b60a371ec03cbb4e61bf7cf7f64829a99d987"},
)
BOUND_DOCUMENTATION_EVIDENCE = STAGE_A_V3_DOCUMENTATION_EVIDENCE   # what an execution authorization must carry

# --- Stage-A freeze (milestone 2) ------------------------------------------------------------------------------
# Stage-A v1 (commit d8a3163fbe0b7267e689087e3e4415f6f27808ed, tag m4-v2-acquisition-stage-a-v1) is immutable and
# SUPERSEDED (M4-v2-D12-C-R1: header evidence received before a body failure was discarded). Stage-A v2 (commit
# 658711494fb44bae0fe8b3daf925a2ad13ac8593, tag m4-v2-acquisition-stage-a-v2) is immutable and SUPERSEDED for new
# executions by recovery amendment 01: its single authorized acquisition, alpaca-sip-m4v2-acq-v1, was consumed.
# Stage-A v3 changes identity and versioning values only. An execution authorization can only bind Stage-A v3,
# which does not exist until its separately approved freeze.
STAGE_A_VERSION = 3
STAGE_A_TAG = "m4-v2-acquisition-stage-a-v3"
STAGE_A_MANIFEST = f"{SPEC_DIR}/stage_a_manifest_v3.json"         # deterministic; regenerated by the gate
STAGE_A_SUPERSEDES: Dict[str, str] = {
    "tag": "m4-v2-acquisition-stage-a-v2", "commit": "658711494fb44bae0fe8b3daf925a2ad13ac8593",
    "manifest": f"{SPEC_DIR}/stage_a_manifest_v2.json",
    "manifest_sha256": "4e2ac248c4aa96d942e4338f2af8c56a8425b0a00cc8370771316ddc702f75c3",
    "reason": "its single authorized acquisition alpaca-sip-m4v2-acq-v1 was consumed and is NOT VERIFIED "
              "(host sleep); recovery amendment 01 assigns the fresh acquisition alpaca-sip-m4v2-acq-v2",
}
STAGE_A_V1: Dict[str, str] = {                    # immutable, superseded by v2 (audit reference only)
    "tag": "m4-v2-acquisition-stage-a-v1", "commit": "d8a3163fbe0b7267e689087e3e4415f6f27808ed",
    "manifest": f"{SPEC_DIR}/stage_a_manifest.json",
    "manifest_sha256": "735f59e8033ec9fad92eb8571652d0db547a12b506aa616067f0797506e4ff71",
}
RUNTIME_REQUIREMENTS = f"{SPEC_DIR}/requirements-py312.txt"        # exact pins of the supported environment
IMPLEMENTATION_DECISIONS = "docs/research/m4_v2_acquisition_implementation_decisions.md"

# --- response schema (documented "stock_bars_resp" / "stock_bar", D10 snapshot of 2026-10-18) -------------------------
REQUIRED_PAGE_FIELDS = frozenset({"bars", "next_page_token"})
ALLOWED_PAGE_FIELDS = REQUIRED_PAGE_FIELDS | {"currency"}
REQUIRED_BAR_FIELDS = frozenset({"t", "o", "h", "l", "c", "v", "n", "vw"})   # all required; no other field
FLOAT_BAR_FIELDS: Tuple[str, ...] = ("o", "h", "l", "c", "vw")              # "number", format double
INT_BAR_FIELDS: Tuple[str, ...] = ("v", "n")                                # "integer", format int64

# --- normalized schema (P4.7; P4.9 items 2 and 5) ---------------------------------------------------------------------
NORMALIZED_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("timestamp_utc", "timestamp[ns, tz=UTC]"),
    ("symbol", "string"),
    ("open", "double"), ("high", "double"), ("low", "double"), ("close", "double"),
    ("volume", "int64"),
    ("vwap", "double"),
    ("transactions", "int64"),
    ("source", "string"), ("feed", "string"), ("adjustment", "string"), ("timeframe", "string"),
    ("interval_id", "string"), ("raw_page_sha256", "string"), ("acquisition_id", "string"),
)
PROVENANCE_VALUES: Dict[str, str] = {"source": "alpaca", "feed": "sip", "adjustment": "raw", "timeframe": "1Min",
                                     "acquisition_id": ACQUISITION_ID}
PARQUET_WRITER: Dict[str, object] = {
    "library": "pyarrow",
    "version": "2.6",                              # Parquet format version
    "data_page_version": "1.0",
    "compression": "NONE",
    "use_dictionary": False,
    "write_statistics": False,
    "row_group_size": 1048576,                     # every file fits one row group (<= 17,500 rows)
    "store_schema": False,                         # no ARROW:schema key-value metadata
    "write_page_index": False,
    "write_page_checksum": False,
    "use_deprecated_int96_timestamps": False,
    "coerce_timestamps": None,
    "pandas_metadata": False,                      # tables are built from Arrow arrays, never from pandas
}

ATTEMPT_LOG_HEADER: Tuple[str, ...] = (
    "interval_id", "cluster_id", "symbol", "page_index", "attempt_index", "requested_start_utc",
    "requested_end_utc", "request_params", "request_started_utc", "elapsed_ms", "http_status", "response_bytes",
    "response_sha256", "next_token_present", "next_token_sha256", "retry_reason", "attempt_outcome")
SUPERVISION_HEADER: Tuple[str, ...] = (
    "interval_id", "page_index", "attempt_index", "dispatch", "skip_reason", "required_wait_ms", "mono_at_us",
    "mono_end_us", "mono_released_us", "reset_not_before_us", "reset_set_us", "deadline_exceeded", "worker_mode",
    "worker_termination", "worker_returncode", "launch_ms", "header_frame", "ack_write")
# Response-header evidence (R3): one row per attempt that received an HTTP response (http_status present).
# Only the allow-listed rate headers are captured; each value is persisted as "" (absent), the canonical
# decimal integer it parses to, or "invalid" (present but not an ASCII decimal integer; the raw text is
# discarded). Nothing else of the response headers is ever persisted (no cookie, credential or other header).
EVIDENCE_HEADERS: Tuple[str, ...] = ("retry-after", "x-ratelimit-limit", "x-ratelimit-remaining", "x-ratelimit-reset")
# response_completeness: "complete" (the whole body was received and stored; response_sha256 is its digest) or
# "headers_only" (status line and headers received, body incomplete or not stored: timeout, truncation, reset,
# size cap, worker termination or crash after the headers; response_sha256 is empty, never fabricated).
RESPONSE_COMPLETE = "complete"
RESPONSE_HEADERS_ONLY = "headers_only"
RESPONSE_EVIDENCE_HEADER: Tuple[str, ...] = (
    "interval_id", "page_index", "attempt_index", "http_status", "response_completeness", "response_sha256",
    "headers_received_mono_us", "received_mono_us", "received_wall_us", "retry_after", "x_ratelimit_limit",
    "x_ratelimit_remaining", "x_ratelimit_reset", "evidence_sha256")
PROJECTION_HEADER: Tuple[str, ...] = ("interval_id", "cluster_id", "symbol", "timestamp_utc", "page_index",
                                      "raw_page_sha256")
INTERVAL_RECORD_HEADER: Tuple[str, ...] = (
    "interval_id", "cluster_id", "symbol", "start", "end", "n_pages", "n_attempts", "n_bars", "terminal_page_index",
    "final_status", "failure_reason")
CLUSTER_LIST_HEADER: Tuple[str, ...] = ("cluster_id", "ny_date", "group", "families_present")
PLANNED_INTERVALS_HEADER: Tuple[str, ...] = (
    "interval_id", "cluster_id", "symbol", "cluster_key", "logical_start_utc", "logical_end_exclusive_utc",
    "request_start", "request_end")


def configuration() -> Dict[str, object]:
    """The acquisition configuration (Stage-A item). Its canonical bytes are CONFIGURATION_PATH."""
    return {
        "contract_version": CONTRACT_VERSION,
        "acquisition_id": ACQUISITION_ID,
        "acquisition_scope": ACQUISITION_SCOPE,
        "methodology": {"commit": METHODOLOGY_COMMIT, "tags": list(METHODOLOGY_TAGS),
                        "documents": dict(METHODOLOGY_DOCUMENTS)},
        "universe": {"calendar_path": CALENDAR_PATH, "calendar_sha256": CALENDAR_SHA256,
                     "nyse_calendar": f"pandas_market_calendars {NYSE_CALENDAR_VERSION}",
                     "symbols": list(SYMBOLS), "offsets": [OFFSET_FIRST, OFFSET_LAST],
                     "expected": {k: (list(v) if isinstance(v, tuple) else v) for k, v in EXPECTED_UNIVERSE.items()}},
        "request": {"endpoint": ENDPOINT, "fixed_query": dict(FIXED_QUERY), "query_order": list(QUERY_ORDER),
                    "asof": "not sent", "start_offset_min": REQUEST_START_OFFSET_MIN,
                    "end_offset_min_inclusive": REQUEST_END_OFFSET_MIN},
        "limits": dict(LIMITS),
        "http_status": {"retry": list(RETRYABLE_HTTP), "abort": "every other non-200 status, including 400, 401, 403"},
        "transport_classes": dict(TRANSPORT_CLASSES),
        "storage": {"raw_dir": RAW_DIR, "interim_dir": INTERIM_DIR, "descriptor": DESCRIPTOR_PATH,
                    "attempt_log": ATTEMPT_LOG, "interval_record": INTERVAL_RECORD, "manifest": MANIFEST,
                    "binding_record": BINDING_RECORD, "normalized_file": NORMALIZED_FILE,
                    "raw_body_file": RAW_BODY_FILE, "attempt_supervision": ATTEMPT_SUPERVISION,
                    "response_evidence": RESPONSE_EVIDENCE, "evidence_headers": list(EVIDENCE_HEADERS),
                    "inventory_projection": INVENTORY_PROJECTION},
        "attempt_deadline": dict(WORKER),
        "runtime": {"supported": dict(SUPPORTED_RUNTIME), "dependency_distributions": list(DEPENDENCY_DISTRIBUTIONS)},
        "skip_reasons": list(SKIP_REASONS),
        "normalized_columns": [list(c) for c in NORMALIZED_COLUMNS],
        "provenance_values": dict(PROVENANCE_VALUES),
        "parquet_writer": dict(PARQUET_WRITER),
        "documentation_evidence": [dict(d) for d in DOCUMENTATION_EVIDENCE],
        "documentation_evidence_milestone_2": [dict(d) for d in MILESTONE2_DOCUMENTATION_EVIDENCE],
        "documentation_evidence_stage_a_v3": [dict(d) for d in STAGE_A_V3_DOCUMENTATION_EVIDENCE],
        "recovery_amendment": dict(RECOVERY_AMENDMENT),
        "stage_a": {"version": STAGE_A_VERSION, "tag": STAGE_A_TAG, "manifest": STAGE_A_MANIFEST,
                    "runtime_requirements": RUNTIME_REQUIREMENTS, "supersedes": dict(STAGE_A_SUPERSEDES)},
    }
