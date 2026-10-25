# M4-v2 Alternative C acquisition: Stage-A implementation contract (M4-v2-D12-A through D12-C)

| Field | Value |
|---|---|
| Status | **STAGE A v1 FROZEN AND SUPERSEDED.** v1 (commit `d8a3163…`, tag `m4-v2-acquisition-stage-a-v1`, `stage_a_manifest.json`) is immutable. Its header-evidence defect is corrected in M4-v2-D12-C-R1 (§O). **STAGE A v2 NOT YET FROZEN:** it will be tagged `m4-v2-acquisition-stage-a-v2` with `stage_a_manifest_v2.json` after separate approval. Real acquisition is NOT authorized. |
| Governing contract | `docs/research/m4_v2_methodology_protocol.md`, Appendix P4 (frozen by tag `m4-v2-methodology-protocol` → `39be98fbf3653a6537b386ca95c4f0b8250f8682`) |
| Package | `src/research/m4v2_acquisition/` (CLI `scripts/run_m4v2_acquisition.py`) |
| Supported runtime | CPython 3.12 linked against OpenSSL (prepared: Python 3.12.15, OpenSSL 3.5.9; §F). The Python 3.9.6 / LibreSSL 2.8.3 interpreter is refused for real execution. |
| Authorization | No acquisition authorization exists. Real execution is refused by the gate. No market-data API request has been made. |

This document records every implementation choice that Appendix P4.9 leaves to the
Stage-A implementation freeze, and every other choice made while implementing
the contract.

- None of them is a scientific rule.
- None evaluates eligibility, and none changes a P4.1–P4.8 value.
- A choice that could be read as a new data-acceptance rule is listed under
  §C for explicit review.

## A. Appendix P4.9 items

| P4.9 item | Decision | Where |
|---|---|---|
| 1. Parquet writer | pyarrow (version bound in the Stage-A dependency versions). Format version `2.6`, data page version `1.0`, compression `NONE`, no dictionary encoding, no statistics, no page index, no page checksums, one row group (`row_group_size` 1,048,576 ≥ 17,500 rows), `store_schema=False` (no `ARROW:schema` metadata), no pandas metadata (tables built from Arrow arrays), INT96 off, timestamps not coerced. `created_by` is fixed by the pyarrow version. | `contract.PARQUET_WRITER`, `normalize.table_bytes` |
| 2. Normalized schema | Column order and exact Arrow types as in `contract.NORMALIZED_COLUMNS`: `timestamp_utc` timestamp[ns, UTC]; `symbol` string; `open`, `high`, `low`, `close` double; `volume` int64; `vwap` double; `transactions` int64; `source`, `feed`, `adjustment`, `timeframe`, `interval_id`, `raw_page_sha256`, `acquisition_id` string. All columns non-nullable. A non-integral JSON value in `v` or `n` aborts the acquisition (never rounded). | `contract`, `normalize`, `parse` |
| 3. Numeric parsing | Strict UTF-8 JSON. `o`, `h`, `l`, `c`, `vw` accept a JSON integer or a JSON number with fraction or exponent (never a boolean), converted by Python's correctly rounded decimal-to-binary64 parser. Non-finite results, and integers that binary64 cannot represent exactly, abort. `v`, `n` accept only a JSON integer literal in the int64 range. `NaN`, `Infinity` and `-Infinity` are invalid JSON (retryable). Duplicate object keys are a schema violation (abort). | `parse` |
| 4. Required bar fields | Exactly `t, o, h, l, c, v, n, vw`, all required, no other field. This is the documented `stock_bar` schema in the D10 documentation snapshot (`336443bc…`). Page: required `bars`, `next_page_token`; optional documented `currency` (string); no other field. | `contract.REQUIRED_BAR_FIELDS`, `parse` |
| 5. Provenance column values | `source` = `alpaca`, `feed` = `sip`, `adjustment` = `raw`, `timeframe` = `1Min`, `acquisition_id` = `alpaca-sip-m4v2-acq-v1` | `contract.PROVENANCE_VALUES` |
| 6. File names and locations | Raw bodies: `data/raw/alpaca-sip-m4v2-acq-v1/{symbol}/{cluster_key}/p{page_index}_a{attempt_index}.json` (1-based indices). Attempt log, supervision journal, response-header evidence and interval record: `data/raw/alpaca-sip-m4v2-acq-v1/attempt_log.csv`, `attempt_supervision.csv` (§E, §G), `response_evidence.csv` (§K) and `interval_record.csv`. Normalized: `data/interim/alpaca-sip-m4v2-acq-v1/{SPY,QQQ}.parquet`. Inventory projection: `data/interim/alpaca-sip-m4v2-acq-v1/inventory_projection.csv` (§H). Manifest: `data/interim/alpaca-sip-m4v2-acq-v1/snapshot_manifest.json`. Binding record: `data/interim/alpaca-sip-m4v2-acq-v1/fingerprint_binding.json`. Descriptor: `metadata/datasets/alpaca-sip-m4v2-acq-v1.json`. | `contract`, `store` |
| 7. Path-safe `cluster_key` | `YYYYMMDDTHHMMSSZ`, which is `cluster_id` without `-` and `:`. It is injective and reversible for the fixed `cluster_id` format (`universe.cluster_id_from_key`). | `universe` |
| 8. Canonical serializations | CSV: UTF-8, LF, comma, one header row, no quoting; fields asserted free of comma, quote, CR and LF; booleans `true`/`false`; empty field = undefined; floats refused. JSON: keys sorted, 2-space indent, `ensure_ascii=False`, NaN refused, LF, trailing newline. Request string: `k=v` pairs joined by `&` in the fixed order `symbols, timeframe, start, end, limit, adjustment, feed, sort, currency[, page_token]`, each value percent-encoded with no safe characters. The exact URL is built from this string, so the logged string is the sent query. | `serialize`, `acquire.canonical_query` |
| 9. Determinism test | Synthetic runs with the same controlled clock produce byte-identical raw bodies, logs, normalized files, manifest and fingerprint. Normalized files are independent of the clock. | `tests/test_m4v2_acquisition.py` §H |
| 10. Clocks | Monotonic clock: spacing, rolling window, backoff, attempt durations, the provider reset deadline and the 30 s worker deadline; recorded per row in `attempt_supervision.csv` as integer microseconds from the run start. UTC wall clock: only `request_started_utc` (microseconds), the manifest's run times, and conversion of `X-RateLimit-Reset`. The engine's clocks are injected; the worker supervisor always uses the real monotonic clock. | `ratelimit`, `acquire`, `worker` |
| 11. HTTP client and the 30 s total timeout | `requests` 2.32.5 over `urllib3` 2.6.3, run inside one **supervised, terminable worker process per attempt**; the parent enforces the 30 s deadline (§E). Inside the worker, as defence in depth: `urllib3.Timeout(total=30)`, the socket timeout lowered before each body chunk, a deadline check per chunk. The engine also classifies any attempt whose measured duration exceeds 30 s as `attempt_timeout`, whatever it returned. Other settings: `trust_env=False`, `allow_redirects=False`, `verify=True`, `stream=True`, `Accept-Encoding: identity`, body read with `decode_content=False`. | `worker.SupervisedTransport`, `transport.RequestsTransport` |
| 12. Transport-exception mapping | Exact mapping in §B | `transport.classify_transport_exception` |
| 13. Fingerprint algorithm | The repository's established aggregation (as in the frozen trade pilot): SHA-256 of the compact JSON list `[[path, sha256], …]` sorted by path. Code set: the AST import closure of `src/research/m4v2_acquisition/**/*.py` and `scripts/run_m4v2_acquisition.py`, plus `src/__init__.py` and `src/research/__init__.py`. Test set: `tests/test_m4v2_acquisition.py`, `tests/_m4v2_acquisition_fakes.py`, `tests/_m4v2_worker_targets.py`. Dependency set: the interpreter, the TLS library and every distribution of the complete transitive closure (§F). | `provenance` |

## B. Exact transport-exception mapping (requests 2.32.5, urllib3 2.6.3)

**How the search works.**

- The exception and its linked exceptions are searched breadth-first. The
  links followed are `args`, `MaxRetryError.reason`, `__cause__` and
  `__context__`, up to 64 nodes.
- The first matching rule wins.
- Any exception that escapes a transport without classification is treated
  as `transport_unclassified` (abort).

| # | Matching exception(s) | Class | Action |
|---|---|---|---|
| 1 | `ssl.SSLCertVerificationError` anywhere | `tls_certificate_verification_failed` | ABORT |
| 2 | `requests.exceptions.SSLError`, `urllib3.exceptions.SSLError` or `ssl.SSLError` | `tls_error_unclassified` | ABORT |
| 3a | `socket.gaierror` with errno `EAI_AGAIN` | `dns_transient` | RETRY |
| 3b | `socket.gaierror` with `EAI_NONAME`, `EAI_FAIL` or `EAI_NODATA` | `dns_permanent` | ABORT |
| 3c | any other `socket.gaierror`; `NameResolutionError` without a gaierror | `dns_unclassified` | ABORT |
| 4 | `ConnectionRefusedError` (or `OSError` with `ECONNREFUSED`) | `connection_refused` | RETRY |
| 5 | `ConnectionResetError` (or `OSError` with `ECONNRESET`) | `connection_reset` | RETRY |
| 6 | `requests.exceptions.ConnectTimeout`; `urllib3 ConnectTimeoutError` that is **not** a `NewConnectionError` | `connection_timeout` | RETRY |
| 7 | `requests.exceptions.ReadTimeout`, `urllib3 ReadTimeoutError`, `socket.timeout`, or the 30 s deadline | `attempt_timeout` | RETRY |
| 8 | `http.client.IncompleteRead` (includes urllib3 `IncompleteRead` and `InvalidChunkLength`), or a body shorter than its `Content-Length` | `truncated_body` | RETRY |
| 9 | anything else: `ProxyError`, `TooManyRedirects`, `InvalidURL`, `ContentDecodingError`, a bare `NewConnectionError`, unknown `OSError` | `transport_unclassified` | ABORT |

Notes on the mapping:

- **`NewConnectionError` ordering.** In urllib3 2.x, `NewConnectionError`
  subclasses `ConnectTimeoutError`. It is therefore never treated as a
  timeout; it is classified only through its cause (rules 3–5).
- **Unmatched DNS errors.** A DNS error that is not identified as transient
  aborts.
- **What a retry is bound by.** Every RETRY class uses the existing limits:
  2 additional retries per page, the deterministic backoff, the rate limits
  and the 1,500-attempt budget.
- **Failed connections count.** A failed connection attempt counts toward
  the budget.

## C. Other implementation decisions (for explicit review)

Items marked **[R]** could be read as data-acceptance rules. None affects
eligibility. Each makes the acquisition fail closed (abort or FAILED), never
more permissive.

1. **[R] Ascending order.**
   - A bar timestamp lower than an earlier timestamp of the same interval
     aborts (`response_order`).
   - This follows from `sort=asc` and the P4.2 statement that it is "needed
     for page-order checks". It is not listed separately in the P4.4
     condition map.
2. **[R] Page-token syntax.**
   - `next_page_token` must be `null` or a non-empty printable-ASCII string
     without whitespace, at most 2,048 characters. Anything else is a schema
     violation (abort).
   - The documented type is "string or null".
3. **[R] Content encoding.**
   - `Accept-Encoding: identity` is sent so that the stored bytes are exactly
     the entity body.
   - A response with any other `Content-Encoding` aborts
     (`unexpected_content_encoding`).
   - Risk: if the provider ignores `identity`, the real run aborts on its
     first response. Nothing is lost, but no snapshot is produced.
4. **Oversized responses.**
   - Reading stops at 2 MiB, and the partial body is not stored.
   - The attempt row has an empty `response_bytes` and `response_sha256`.
     The run aborts.
5. **Bodies without a complete HTTP response.**
   - A transport failure or truncated read stores no file; the attempt row
     records only timing and the class.
   - Every complete response body, including error bodies, is stored as exact
     bytes under the frozen `.json` file name, even when the body is not JSON.
6. **`rate_wait_exceeded` (corrected in R1; see §D).**
   - The pending operation is a budget reservation for which **no HTTP attempt
     is started**. Its attempt-log row has an empty `request_started_utc`,
     `elapsed_ms`, `http_status`, body and token fields; its supervision row
     says `not_started`, with the skip reason and the required wait.
   - It counts against the page's retries and the global budget (P4.3).
   - The D12-A rule that a skip "consumed" a pending reset is **withdrawn**: it
     allowed an HTTP attempt to start before the provider reset deadline.
7. **Header parsing.**
   - `X-RateLimit-Remaining`, `X-RateLimit-Reset` and `Retry-After` are read
     only as ASCII decimal integers; any other form is treated as absent.
   - Retry R uses the 429 reset first, then a numeric `Retry-After`,
     otherwise 0.
8. **Abort bookkeeping.**
   - The abort cause and interval go into the manifest.
   - The interval being collected and every later interval are FAILED with
     reason `aborted`.
   - An interruption (for example a keyboard interrupt) is recorded as abort
     `interrupted`, and the started attempt is logged.
   - An internal error is recorded as abort `internal_error:<type>`.
9. **Incremental evidence.** Raw bodies, `attempt_log.csv` rows and their
   `attempt_supervision.csv` rows are written and fsynced as the run proceeds. `interval_record.csv` is written
   once, when the run ends.
10. **Normalization source.**
    - Rows are rebuilt from the stored raw files, never from memory, and each
      file's hash is re-checked.
    - Every symbol gets a normalized file, even with zero rows.
    - Rows are sorted by (`timestamp_utc`, `interval_id`). A (symbol,
      timestamp) pair appearing in two intervals is refused; this does not
      happen in the frozen calendar, whose clusters fall on different days.
11. **Manifest.**
    - Canonical JSON written once, containing:
      - the `acquisition_id` and the mode;
      - the Stage-A identities (including the authorization identity for a
        real run);
      - run times, the attempt count, any abort, the budget flag and the
        observed rate compliance;
      - every artifact path, SHA-256 and size;
      - the per-interval classification;
      - all verification checks and failure details.
    - Final dataset fingerprint = `"sha256:" + SHA-256(manifest bytes)`.
12. **Verification checks** (`verify.CHECKS`, 15 checks): see §G. Rate
    compliance is now reconstructed from the supervision journal, not taken
    from an in-process summary.
13. **Downstream acceptance (replaced in R1).** `load_verified_snapshot` is
    removed. Stage-B full verification (`snapshot.verify_snapshot`) and the
    metadata-only inventory admission (`inventory.admit_for_inventory`) are
    separate interfaces (§H).
14. **Output safety.**
    - All files are write-once (`O_EXCL`), and a run refuses to start if the
      raw or interim namespace or the descriptor already exists.
    - Synthetic runs refuse any output root inside the repository, and refuse
      the real transport and the real worker target.

## D. Rate-limit reset state machine (R1 item 3)

**The D12-A defect.** A `rate_wait_exceeded` skip cleared the pending
`X-RateLimit-Remaining = 0` deadline, so the next operation could start an
HTTP request before `X-RateLimit-Reset + 1 s`.

**Corrected rules** (`ratelimit.RateLimiter`, `acquire.Acquisition._fetch`):

1. A received response with `X-RateLimit-Remaining = 0`, or **[R]** an HTTP
   429 carrying `X-RateLimit-Reset`, sets the provider reset deadline
   `X-RateLimit-Reset + 1 s` (converted to the monotonic clock).
2. The deadline is only ever moved later, never shortened.
3. It expires only when the monotonic clock reaches it. A skipped
   (`rate_wait_exceeded`) or refused operation, a later page or a later
   interval leave it in force.
4. `acquire()` asserts that no attempt ever starts before it.
5. Before every operation, one clock reading decides:
   - retry backoff `max(2 s × 4^(k−1), R) > 60 s` → skip
     `retry_backoff_wait` (P4.4);
   - otherwise, active reset deadline more than 60 s away → skip
     `provider_reset_wait` (P4.3);
   - otherwise wait (≤ 60 s) for spacing, rolling window, backoff and the
     reset deadline, then start.
6. R is derived from the failed response of the last **started** attempt of
   the page. A skip is not a response and does not reset R.
7. The frozen limits are unchanged: 60 s maximum wait, 3 attempts per page,
   1,500 reservations.

**Consequence (fail closed).** With a reset more than 60 s away, every later
operation is skipped instantly (no time passes), so the run consumes its
reservations without any network attempt until the budget is exhausted or the
plan ends. Every remaining interval is FAILED (`rate_wait_exceeded`), the
verdict is NOT VERIFIED, and the reset is never discarded.

**Accounting.** The manifest's `run.operations` is derived from the logs:
`budget_reservations` (attempt-log rows), `http_attempts_started` (supervision
rows `started`), `reservations_without_network_attempt` (rows `not_started`),
`skip_reasons` and `intervals_not_attempted` (planned operations never
started after an abort or budget exhaustion). The verifier re-derives the
reset state from the supervision journal (`reset_set_us`,
`reset_not_before_us`) and refuses a cleared, altered or violated deadline.

**[R] Remaining = 0 without a parseable reset.** P4.3 defines the wait only
through `X-RateLimit-Reset`. Such a response sets no deadline (as in D12-A),
and the spacing and window rules still apply. This is not a new abort rule.

## E. Hard 30 s attempt deadline (R1 item 1)

`worker.SupervisedTransport`: one fresh worker process per HTTP attempt.

| Requirement | Implementation |
|---|---|
| Deadline starts before any blocking network activity | **(R3, replaces R1.)** The worker is launched and made ready BEFORE the attempt, then sits inert. The monotonic 30 s deadline starts immediately before the start command is written; the worker cannot begin DNS, TCP, TLS, headers or body before that command. Launch time therefore neither counts toward nor extends the attempt (§E.1). |
| Parent supervision | select() and non-blocking pipes; the parent never blocks past the deadline. |
| Termination | SIGTERM to the worker's own process group, SIGKILL after 0.5 s; the worker must be reaped and the group empty within 5 s. |
| Termination not confirmed | WorkerFault `worker_termination_unconfirmed` → acquisition abort. Every later `get()` is refused (`worker_overlap`). |
| No overlap | A new worker is launched only after the previous one is confirmed dead. The engine is single-threaded; there is no background thread. |
| No leakage | The whole process group is killed (grandchildren included) and its emptiness is probed. |
| Authorization | `SupervisedTransport(REAL_TARGET)` requires the `RealExecutionGrant` that `authorize_real` returns. Constructing it starts nothing. The first worker is launched by the engine's first `prepare()`, after the gate, the recency check and the credential read. |
| IPC bounds | Request frame ≤ 64 KiB, checked before the launch. Result frame ≤ header + 16 KiB metadata + 2 MiB body; reading stops at the cap. Strict framing and field validation. |
| Credentials | The worker gets a minimal environment (`PATH` only; no credential, proxy or CA variable) and runs `python -I`. Headers travel only inside the request frame on the stdin pipe; stderr is discarded; nothing is logged. |
| Real endpoint only | The real target refuses any URL other than the canonical bars endpoint. |
| Evidence | Per started attempt, `attempt_supervision.csv` records the worker mode, the termination (`exited`, `sigterm`, `sigkill`), the return code and the deadline flag. |

### E.1 Bounded worker launch (R3 item 1)

**Investigation (macOS, CPython 3.12.15).** With `close_fds=True`, a `cwd`
and `start_new_session=True`, `subprocess.Popen` takes the `fork_exec` path:
the parent forks, the child calls `setsid()` and `exec`s, and the parent
blocks reading the internal error pipe until the `exec` has happened. During
that time no parent code runs, so no deadline can be supervised. Codex
reproduced this: a 0.30 s launch delay with a 0.05 s deadline gave a first
signal at 0.31 s. The child is owned from the moment `Popen` returns, with a
known pid and its own process group.

**Solution: a pre-launched, inert worker.**

1. *Launch (`prepare`, before the attempt).*
   - It runs only after the previous worker is confirmed dead; otherwise
     `worker_overlap`.
   - The worker gets `<code_root> <target> <nonce>` (128-bit random nonce).
   - The worker imports the allow-listed target; for the real target it also
     imports the HTTP stack (imports only).
   - **(R4) One-shot readiness channel.** The parent creates a dedicated
     pipe for each launch and passes only its write end to the worker
     (`pass_fds`), closing its own copy. The worker writes exactly
     `M4V2-READY-1 <nonce>\n` on it, **closes** it, and only then blocks
     reading stdin for the start command. Readiness is never on stdout,
     which stays the result channel.
   - The parent reads the readiness pipe **until EOF**, at most
     `launch_timeout_s` (10 s), with select(). It accepts only if the
     complete message, terminated by EOF, equals the expected bytes.
   - EOF proves that no further readiness byte can follow, so the check is
     race-free. R3 instead accepted the first matching bytes and ignored
     bytes still queued behind them.
   - Rejection covers an extra byte (in the same write, a separate write or a
     delayed write), a truncated message, a wrong nonce, EOF without a
     message, and a valid prefix with no EOF before the timeout (including a
     descendant that keeps the channel open).
   - On rejection, timeout or any exception, the worker group is terminated
     and its exit confirmed, no start command is ever sent (so the target
     never runs), and `worker_launch_failed` or `worker_launch_timeout`
     aborts the run.
   - **[R] Test seam.** `m4v2_readiness`, an attribute of a synthetic target,
     lets tests emit malformed readiness. It is ignored for the real target.
   - No attempt has started and no budget reservation is consumed.
2. *Attempt (`get`).*
   - `get` never launches; without a ready worker it refuses
     (`worker_not_ready`).
   - The deadline starts, then the start command is written.
   - The command carries the target and nonce and is strictly decoded by the
     worker: exact keys and types, timeout in (0, 30], size in (0, 2 MiB].
     A mismatch ends the worker without activity (exit 70).
   - After a valid command the worker arms `alarm(ceil(timeout)+1)`. SIGALRM's
     default action terminates the process, so even a worker whose parent
     died cannot outlive its attempt.
3. *Deadline.* SIGTERM to the group, then SIGKILL after 0.5 s; exit and an
   empty group must be confirmed within 5 s, else
   `worker_termination_unconfirmed` (abort). No retry worker can be launched
   before that confirmation.
4. *Run end.* The engine calls `close()`, which terminates any unused ready
   worker.

**Execution and cleanup are separated.**

- `mono_end_us` is the outcome time: response complete and worker exited,
  or the deadline. `elapsed_ms = mono_end_us − mono_at_us` is the HTTP
  execution time that the 30 s limit bounds.
- `mono_released_us` is the confirmed worker exit. The post-outcome cleanup
  (SIGTERM grace, SIGKILL, reaping) is `mono_released_us − mono_end_us`.
- No-overlap is checked against `mono_released_us`.
- `launch_ms` (pre-attempt) is recorded per started attempt.
- A deadline-terminated attempt is always `attempt_timeout`, never a success.

**Why not a launcher thread, `posix_spawn` or SIGALRM around `Popen`.**

- A launcher thread could not be cancelled.
- `posix_spawn` has the same synchronous exec wait.
- Interrupting `Popen` with a signal can lose the child's pid, which would
  leave an unowned process.

The pre-launch keeps every launched process owned, and it is inert until the
attempt's deadline has started.

**Classification.**

- Deadline reached → `attempt_timeout` (RETRY), only after termination is
  confirmed.
- **[R]** A worker that delivered a complete frame but had not exited by the
  deadline → `attempt_timeout`.
- **[R]** Local worker faults → abort. These are `worker_spawn_failed`,
  `worker_launch_timeout`, `worker_launch_failed`, `worker_not_ready`,
  `ipc_request_oversize`, `ipc_result_oversize`, `worker_protocol_error`,
  `worker_crashed`, `worker_termination_unconfirmed` and `worker_overlap`.
  They are unknown, non-provider failures, so the frozen rule "unknown →
  abort" applies.

**What termination proves.** It proves only that this machine sends and
receives nothing further for the attempt. It does not prove that the provider
canceled, or never processed, a request it had already received.

**Synthetic verification** (`tests/_m4v2_worker_targets.py`, real worker
processes, no network):

- a blocked resolver on the real requests/urllib3 path (`getaddrinfo` stubbed
  to block), at a 1.5 s deadline and at the full 30 s;
- slow headers and a stalled body (local socketpair);
- an endless body of 10-byte chunks every 20 ms;
- a worker that ignores SIGTERM;
- a worker that leaves a grandchild;
- a worker that sends its frame but never exits;
- oversize, garbage and crash frames;
- an unconfirmable termination;
- an interrupt during an attempt;
- an engine run that checks the workers never overlap.

## F. Supported runtime and dependency identity (R1 item 2)

**The blocker.** The previously reviewed interpreter was Python 3.9.6 linked
against LibreSSL 2.8.3. urllib3 2.6.3 supports only OpenSSL 1.1.1+ (it emits
`NotOpenSSLWarning`). The installed urllib3 2.6.3 metadata permits Python
≥ 3.9, so the blocker is the TLS library and the obsolete interpreter, **not**
a urllib3 Python-version requirement.

**Prepared environment** (outside the repository):

- Homebrew `python@3.12` 3.12.15, linked against OpenSSL 3.5.9 (29 Sep 2026);
- a virtualenv at `~/.venvs/cmi-m4v2-py312`;
- only the acquisition dependencies plus pytest, pyflakes, and their
  dependencies;
- the same exact versions as the existing `.venv`.

Network use during preparation was limited to Homebrew and PyPI package
downloads. No Alpaca endpoint was contacted.

**Bound distributions** (`contract.DEPENDENCY_DISTRIBUTIONS`, the complete
transitive closure, checked by a test against the installed metadata):

| Distribution | Version |
|---|---|
| certifi | 2026.7.22 |
| charset-normalizer | 3.5.1 |
| exchange_calendars | 4.5.6 |
| idna | 3.19 |
| korean_lunar_calendar | 0.4.0 |
| numpy | 2.0.2 |
| pandas | 2.3.3 |
| pandas_market_calendars | 4.6.1 |
| pyarrow | 21.0.0 |
| pyluach | 2.3.0 |
| python-dateutil | 2.9.0.post0 |
| pytz | 2026.3.post1 |
| PyYAML | 6.0.3 |
| requests | 2.32.5 |
| six | 1.17.0 |
| toolz | 1.1.0 |
| tzdata | 2026.3 |
| urllib3 | 2.6.3 |

**How it is bound.**

- `provenance.third_party_versions()` reads every version from the installed
  distribution metadata. It also records `python` and the exact
  `ssl.OPENSSL_VERSION`.
- The authorization must list exactly these keys.
- `provenance.runtime_problems()` refuses, in the gate and before any
  credential or worker, anything other than CPython 3.12 over OpenSSL
  ≥ 1.1.1. LibreSSL is always refused.

## G. Stage-B verification reconstructs the evidence (R1 item 4)

`verify.evaluate` recomputes every check from the files.
`snapshot.verify_snapshot` re-derives the manifest and requires byte
equality, so no summary counter is trusted. The only run facts not carried by
a file are the wall-clock bounds and the abort cause, and both are checked
against the records.

| Check | What is reconstructed |
|---|---|
| `stage_a_identities` | The recorded Stage-A identities equal the expected ones. |
| `interval_record_matches_plan` | Each planned interval appears once, in order, with its window. COMPLETE and FAILED field rules hold. |
| `all_intervals_complete` | 500/500 intervals are COMPLETE. |
| `attempt_log_consistent` | Rows are contiguous per interval, in plan order. Pages run 1..n (≤ 3) and attempts 1..k (≤ 3) per page. An accepted attempt is only the last attempt of its page. Per-outcome field rules hold. Retry reasons match the stored status and body. Record counts and failure reasons match. Nothing is attempted after a stop. The budget holds. `request_started_utc` is after the provider recency boundary. |
| `response_evidence` | (R3) One evidence row per attempt-log row with an `http_status`, in the same order, key, status and body digest. Allow-listed header values are well formed, the row digest is intact, the receipt monotonic time equals `mono_end_us`, and the receipt wall time agrees with `request_started_utc + elapsed_ms` (5 s). Missing or extra evidence fails. |
| `supervision_consistent` | Rows correspond one-to-one with the attempt log. `not_started` occurs exactly for `rate_wait_exceeded`, with a required wait > 60 s. Durations equal `elapsed_ms` (±1 ms). The deadline flag is consistent. A real-mode snapshot requires supervised-worker evidence. An accepted page requires a worker that exited with status 0. |
| `raw_identities` | Every logged body is present with its SHA-256 and size. The raw namespace holds **exactly** the logged bodies plus the three logs, with no other file or directory and no symlink. |
| `raw_responses_valid` | Every accepted page re-parses: documented schema, requested symbol, timestamps among the 70 planned starts, unique and ascending across pages in the original page order. `invalid_json` bodies really are invalid JSON. |
| `pagination_chains_terminated` | Built from the **parsed** tokens: each continuation's canonical request carries exactly the previous page's token, token presence and SHA-256 equal the log, no token repeats, and the terminal token is null. |
| `no_unresolved_failures`, `no_abort` | As in P4.6. |
| `raw_to_normalized` | The normalized files re-derive byte for byte, and `n_bars` equals the raw bars. |
| `inventory_projection` | The projection re-derives byte for byte. |
| `interim_inventory` | The interim namespace holds exactly `{QQQ,SPY}.parquet`, the projection, the manifest and (if VERIFIED) the binding record. |
| `rate_compliance` | Start spacing ≥ 1,000 ms, ≤ 60 starts in any 60 s window, no overlap (against the worker release time). **(R3)** Every pacing decision is recomputed from the header evidence (§K): R, the required backoff, each skip reason and required wait, and each provider reset deadline. `reset_set_us` must equal the deadline rebuilt from the headers; the rebuilt value, never the stored one, drives the rest of the reconstruction. |
| `run_record_consistent` | The abort cause names the first aborted interval and its aborted attempt. Attempt wall-clock times lie inside the run bounds and agree with the monotonic timings within 5 s. At finalize, the engine's in-process counters equal the derived ones. |

**Tolerances [R].** 2 µs on monotonic comparisons and ±1 ms between
`elapsed_ms` and the monotonic duration (both from integer rounding). 5 s
between wall-clock and monotonic elapsed time: a larger wall-clock step during
the run makes the snapshot NOT VERIFIED (fail closed).

**[R] New artifacts.** `attempt_supervision.csv` and (R3)
`response_evidence.csv` (raw namespace) and `inventory_projection.csv`
(interim namespace) extend the P4.7 artifact list.
Both are metadata only, recorded in the manifest and therefore covered by the
fingerprint. The P4.7 attempt-log columns are unchanged.

## H. Verifier and inventory loader are separate interfaces (R1 item 5)

| | Stage-B full verification | Outcome-free inventory admission |
|---|---|---|
| Function | `snapshot.verify_snapshot(root, universe, expected_stage_a)` | `inventory.admit_for_inventory(root, trusted, universe)`; production entry `inventory.admit_bound_snapshot(repo)` |
| Reads | Everything, including the price-bearing raw responses, solely to verify acquisition and normalization | The manifest, binding record, descriptor, interval record and `inventory_projection.csv` only. Never a raw body, never a Parquet file, never an OHLCV value. The import closure excludes parse, normalize, verify, acquire, transport, worker and snapshot; tests also check that pyarrow, pandas and requests are not loaded. |
| Trust | Internal consistency only | An **externally trusted** fingerprint from the separately bound Stage-B record |
| Result | `StageBVerification`: input for the owner's review. Not an admission. | `InventoryAdmission`: per planned interval, the present bar-start timestamps plus identifiers and provenance. No values. |

**The trusted binding.**

- The record is `config/m4v2_stage_b_verification_v1.yaml`. It does not
  exist; it is created only after the acquisition.
- Its root key is `m4v2_stage_b_verification`. Exact schema: `bound`,
  `acquisition_id`, `acquisition_scope`, `mode` (must be `real`),
  `final_dataset_fingerprint`, `manifest_sha256`,
  `inventory_projection_sha256`, `interval_record_sha256`, `stage_a` (the
  full Stage-A identities, including the authorization block),
  `verified_by`, `verification_date` and `statement`.
- `inventory.stage_b_record_template(verification)` fills the identities from
  a passed `verify_snapshot`, with `bound: false` and empty reviewer fields.
- Only the owner's reviewed, committed record with `bound: true` is trusted
  (`load_trusted_stage_b` requires it to be tracked and unmodified).
- The fingerprint is never inferred from the snapshot being accepted, and
  nothing in Stage A requires it in advance.

**Admission refuses** any of the following:

- a missing trusted record;
- a fingerprint or manifest digest that differs from the trusted one;
- a manifest that is not canonical, not mode `real`, or not VERIFIED with
  every check passed;
- Stage-A identities that differ from the trusted ones, lack an
  authorization, or bind another universe;
- a binding record or descriptor that differs from its derivation;
- an interval-record or projection digest that differs from the manifest and
  the trusted record;
- any interval that is not COMPLETE;
- a projection row outside its interval's planned bar starts, out of order,
  duplicated, citing an unknown raw digest, or with a count different from
  `n_bars`.

A synthetic snapshot is never admitted. No eligibility rule is introduced.

## I. Authorization parsing (R1 item 6)

`strict_yaml.load` accepts exactly one document. It refuses:

- invalid UTF-8 and a byte-order mark;
- duplicate keys at any depth;
- non-string keys;
- merge keys;
- anchors and aliases;
- explicit tags.

Implicit typing is reduced to `true`/`false`, `null` and decimal integers.
`yes`, `True`, `on`, `1.0`, `0x10`, `~` and unquoted dates are strings.

`authorization.parse_record` requires the root to hold exactly
`m4v2_acquisition_authorization`. `AUTH_SCHEMA` is matched exactly: key sets
at every level and exact leaf types or predicates, with no bool accepted as
an int. Examples: hexadecimal digests, a 40-hex commit, `YYYY-MM-DD` dates,
`…Z` retrieval times, exactly three documentation snapshots, and the exact
limit keys and version keys.

The refusal order is unchanged:

1. location;
2. committed;
3. parse;
4. fields;
5. methodology;
6. scope;
7. clean tree;
8. configuration;
9. universe;
10. code and tests;
11. **supported runtime** (new);
12. dependency versions;
13. outputs absent;
14. grant.

Credentials are read only after the gate and the recency check. The real
worker can be built only with the grant. No worker, DNS lookup, socket or
output exists before that point.

## K. Response-header evidence and independent retry/reset verification (R3 item 2)

**The R1 defect.** The verifier checked only the minimum backoff (2 s, 8 s),
because no response header was persisted. A 503 with `Retry-After: 40`
followed by a 2 s wait was accepted.

**Allow-list** (`contract.EVIDENCE_HEADERS`): `Retry-After`,
`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`. Nothing
else is persisted: no cookie, authorization or credential header, and no
other response header. Each value is persisted as one of:

- `""`: absent;
- the canonical decimal integer it parses to: ASCII digits after stripping,
  exactly as `ratelimit.parse_header_int` reads it;
- `invalid`: present but not an ASCII decimal integer. The raw text is
  discarded, and the policy treats it exactly as absent.

So no free text from a response header reaches disk.

**`response_evidence.csv`** (raw namespace, write-once, fsynced per row, hash
recorded in the manifest and therefore covered by the fingerprint). One row
per attempt that received an HTTP response:

| Column | Meaning |
|---|---|
| `interval_id`, `page_index`, `attempt_index` | Key, same order as the attempt log |
| `http_status`, `response_sha256` | Equal to the attempt-log row (body digest empty if the body was not stored) |
| `received_mono_us` | Monotonic receipt time (µs from the run start); equals the supervision `mono_end_us` |
| `received_wall_us` | Unix-epoch receipt time in µs: the wall anchor for `X-RateLimit-Reset` |
| `retry_after`, `x_ratelimit_limit`, `x_ratelimit_remaining`, `x_ratelimit_reset` | Header evidence as above |
| `evidence_sha256` | SHA-256 of the row's preceding fields as one canonical CSV line |

**Time anchors.**

| Anchor | Definition |
|---|---|
| Response receipt | Outcome time of the attempt (`received_mono_us`, `received_wall_us`), after cleanup is excluded |
| Unix-epoch reset | Seconds from `X-RateLimit-Reset`, converted at `received_wall_us`: wait = reset − receipt wall + 1 s |
| Monotonic waits | Provider reset deadline = `received_mono_us` + that wait. A retry's backoff is measured from the previous operation of the page: `mono_end_us` of a started attempt, or `mono_at_us` of a skip. |
| Next HTTP attempt | `mono_at_us` of the next started row |

**Recomputation (`verify.check_rate`).**

- R = reset − receipt wall + 1 s for a 429 carrying a reset; otherwise a
  numeric `Retry-After`; otherwise 0. R is taken from the last started
  attempt of the page, and is 0 for an attempt without an HTTP response,
  exactly as the engine computes it. **(D12-C)** An attempt over 30 s that
  did receive a response takes R from that response's headers, as P4.4
  requires; R3 had set R = 0 in that case.
- Retry k must satisfy `need = max(2 s × 4^(k−2), R)`:
  - if need > 60 s, the row must be a `retry_backoff_wait` skip with that
    required wait;
  - otherwise it must start at or after the previous operation + need.
- A response with `X-RateLimit-Remaining = 0`, or a 429 carrying a reset,
  sets the reset deadline from the headers. The stored `reset_set_us` must
  equal it.
- The rebuilt deadline then checks every later skip and start: it is never
  cleared before it expires, no attempt starts before it, and
  `provider_reset_wait` only occurs while it is more than 60 s away and the
  backoff rule does not apply.
- Insufficient evidence fails: a missing or extra row, a malformed value, a
  digest mismatch, or anchors that disagree.

The engine computes R and the reset deadline at the same receipt anchors, so
the engine and the verifier apply one rule. The 60 s maximum wait, the retry
limits, the 1,500 budget and the started/skipped accounting are unchanged.

## L. Strict worker IPC (R3 item 3)

`serialize.strict_json_loads` decodes every JSON message between worker and
parent. It rejects:

- duplicate keys at **every** depth (never last-key-wins);
- `NaN`, `Infinity` and numbers that overflow to infinity;
- invalid UTF-8.

Each message is then matched against its exact schema:

- **Response meta:** exactly `kind`, `status` (int 100–599, not a float or
  bool), `headers` (an object of allow-listed lower-case names to strings
  ≤ 1 KiB), `too_large` (bool) and `body_bytes` (int ≤ the cap, equal to the
  body length).
- **Failure meta:** exactly `kind` and `transport_class`.
- **Start command:** see §E.1.
- **Readiness:** exact bytes, then EOF, on a dedicated one-shot pipe (§E.1).

Any deviation is `worker_protocol_error`, which the engine logs as an aborted
attempt; the acquisition stops (controlled abort).

## M. Known limits for the Stage-A review

1. **Provider-side effects.** Terminating a worker cannot recall a request
   the provider already received (§E). The attempt is still logged and
   counted.
1a. **A launch that blocks forever.** If `fork`/`exec` itself blocked
    indefinitely inside the kernel, `prepare()` would block the run. This
    happens outside any attempt, before any network operation, and the child
    is inert, so the 30 s contract is unaffected. The run does not progress
    and can be interrupted. A readiness handshake that blocks is bounded by
    the 10 s launch timeout.
2. **Process-group sweep.** A descendant that deliberately leaves the
   worker's session (a new `setsid()`) would escape the group kill. Neither
   requests nor urllib3 does this.
3. **Wall-clock steps.** A wall-clock step of more than 5 s during the run
   makes the snapshot NOT VERIFIED (§G).
4. **Calendar location.** The frozen calendar is in
   `data/reports/m4_inventory/v1/run-01/` (git-ignored). The pipeline binds it
   by SHA-256 (`9456d03e…`). The derived `clusters.csv` and
   `planned_intervals.csv` are spec files to be committed with Stage A.
5. **Documentation evidence.** Re-fetched at milestone 2 (§N.3). An execution
   authorization must carry exactly the milestone-2 entries. If the
   documentation changes semantically before execution, that requires review
   and, if a rule is affected, an owner-approved amendment (P4.8).
6. **Runtime location.** The supported interpreter is bound by version
   identity (python, OpenSSL and the distributions), not by path. A real run
   must be launched with the prepared 3.12 interpreter; the gate refuses any
   other.
7. **Not implemented here** (later, separately authorized stages): the
   cross-version diagnostic (§AH), the Stage-B record itself, and the
   inventory computations that consume `InventoryAdmission`.

## N. Stage-A freeze (M4-v2-D12-C)

### N.1 Bound values

Every value below is a constant of `src/research/m4v2_acquisition/contract.py`
(or the cited module). It is recorded in `config/m4v2_acquisition_v1.json`
and in the Stage-A manifest, and is covered by the code fingerprint.

| Item | Bound value | Where |
|---|---|---|
| Acquisition identity | `alpaca-sip-m4v2-acq-v1`, scope `m4-v2-alternative-c-acquisition-v1`, contract version 1 | `contract` |
| HTTP request | `GET https://data.alpaca.markets/v2/stocks/bars`; query in this order: `symbols`, `timeframe=1Min`, `start`, `end`, `limit=1000`, `adjustment=raw`, `feed=sip`, `sort=asc`, `currency=USD`, then `page_token` on continuations only; `asof` never sent; `start = τ−35 min`, `end = τ+34 min` (inclusive); one symbol per request (QQQ, SPY) | `contract.FIXED_QUERY`, `QUERY_ORDER`; `acquire.canonical_query` |
| Concurrency and rate | One attempt in flight; ≥ 1,000 ms between attempt starts; ≤ 60 starts in any rolling 60 s window (monotonic) | `contract.LIMITS`, `ratelimit` |
| Budget | 1,500 reservations (HTTP attempts started plus `rate_wait_exceeded`) | `LIMITS["global_attempt_budget"]` |
| Retries and backoff | ≤ 2 retries per page (3 attempts); ≤ 3 pages per interval; `wait_k = max(2 s × 4^(k−1), R)`, skipped (`retry_backoff_wait`) if above 60 s; R from the last started attempt's response, at receipt | `ratelimit`, `acquire` |
| Provider reset | `Remaining = 0`, or a 429 with a reset → deadline at reset + 1 s; only ever extended; expires only with time; > 60 s away → `provider_reset_wait` | §D |
| Response size | ≤ 2,097,152 bytes per body; reading stops at the cap; abort | `LIMITS`, `transport`, `worker` |
| HTTP deadline | 30 s monotonic per attempt, from the start command to the outcome | §E |
| Worker preparation | Pre-launched inert worker; readiness ≤ 10 s on a one-shot pipe: exact `M4V2-READY-1 <nonce>\n` then EOF | §E.1, `contract.WORKER` |
| Termination | SIGTERM to the process group, SIGKILL after 0.5 s, exit and empty group confirmed within 5 s, else abort; per-worker `alarm(ceil(timeout)+1)` | §E, §E.1 |
| Process isolation | One process per attempt, own session and group, `python -I`, environment `PATH=/usr/bin:/bin`, stderr discarded, no shared descriptor except stdin/stdout and the readiness pipe | `worker` |
| IPC schemas | Start command: length-framed (v2), exact keys `target, nonce, url, headers, timeout_s, max_bytes`. Header evidence (v2): framed `kind, nonce, status, headers`, acknowledged by an exact nonce line before any body byte. Result frame: magic + 10-digit length + strict JSON meta (`kind, status, headers, too_large, body_bytes` or `kind, transport_class`) + body. Strict JSON throughout. | §L, §O |
| JSON numeric parsing (responses) | o, h, l, c, vw: JSON number, correctly rounded binary64, finite, integers exactly representable; v, n: JSON integer literal in int64; NaN/Infinity invalid JSON; duplicate keys a schema violation | §A item 3, `parse` |
| Parquet writer | pyarrow 21.0.0; format 2.6; data page 1.0; no compression, dictionary, statistics, page index or checksums; one row group; no Arrow schema or pandas metadata | §A item 1 |
| Outputs | Raw: bodies, `attempt_log.csv`, `attempt_supervision.csv`, `response_evidence.csv`, `interval_record.csv`. Interim: `{QQQ,SPY}.parquet`, `inventory_projection.csv`, `snapshot_manifest.json`, `fingerprint_binding.json` (VERIFIED only). Descriptor: `metadata/datasets/alpaca-sip-m4v2-acq-v1.json` (VERIFIED only). All write-once. | §A item 6, `store` |
| Canonical serialization | §A item 8; listed in the Stage-A manifest under `serialization` | `serialize` |
| Clocks and tolerances | Monotonic: pacing, deadlines, durations. Wall: `request_started_utc`, run bounds, reset conversion. Verifier tolerances: 2 µs monotonic; ±1 ms for `elapsed_ms`; 5 s wall versus monotonic | §A item 10, §G |
| Header evidence | `retry-after`, `x-ratelimit-limit`, `x-ratelimit-remaining`, `x-ratelimit-reset`; each `""`, a canonical integer or `invalid`; v2 adds `response_completeness` and `headers_received_mono_us` | §K, §O |
| Supervision journal | `contract.SUPERVISION_HEADER` (18 columns in v2: `header_frame` and `ack_write` added, §O, §P) | §G, §O, §P |
| Inventory projection | `interval_id, cluster_id, symbol, timestamp_utc, page_index, raw_page_sha256` | §H |
| Authorization gate | §I. In addition, the record must carry the exact milestone-2 documentation evidence and `stage_a_manifest_sha256`. The gate regenerates the Stage-A manifest and requires byte equality with the committed file and with the file at `m4-v2-acquisition-stage-a-v1` (an ancestor of HEAD). | `authorization.check_stage_a` |
| Snapshot verification | 500/500 COMPLETE plus the 16 checks of `verify.CHECKS` | §G |
| Runtime and dependencies | CPython 3.12 over OpenSSL ≥ 1.1.1 (prepared: 3.12.15, OpenSSL 3.5.9, macOS arm64); the 18 distributions of §F at exact versions; installed RECORD digests in the manifest | §F, N.4 |

### N.2 Review of the [R] decisions

Every [R] item was checked against the frozen protocol (P4.1–P4.10). None
conflicts with it; each is either required by an owner instruction (R1, R3,
R4) or stricter than the frozen rule.

| [R] decision | Classification | Basis |
|---|---|---|
| C.1 Ascending order: `response_order` aborts | **ACCEPTED AND BOUND** | P4.2 sends `sort=asc` "for page-order checks"; fail closed |
| C.2 Page-token syntax: printable ASCII, ≤ 2,048 characters | **ACCEPTED AND BOUND** | A documented string; a token outside the syntax aborts (fail closed), never accepted silently |
| C.3 `Accept-Encoding: identity`; any other encoding aborts | **ACCEPTED AND BOUND** | P4.7 requires exact stored bytes |
| D.1 A 429 with a reset sets the provider deadline for all later attempts | **ACCEPTED AND BOUND** | R1: never start before the applicable provider reset; only more conservative |
| D Remaining = 0 without a parseable reset sets no deadline | **ACCEPTED AND BOUND** | P4.3 defines the wait only through `X-RateLimit-Reset`; not a new abort rule |
| E Complete frame from a worker not yet exited → `attempt_timeout` | **ACCEPTED AND BOUND** | P4.3: the 30 s covers the whole attempt; retryable, never a success |
| E Local worker faults → abort | **ACCEPTED AND BOUND** | P4.4: unknown or unclassified transport errors abort |
| E.1 `m4v2_readiness` test seam | **ACCEPTED AND BOUND** | Only allow-listed synthetic targets; ignored for `REAL_TARGET` |
| G Verifier tolerances (2 µs, ±1 ms, 5 s) | **ACCEPTED AND BOUND** | Integer rounding only; a larger wall-clock step fails closed |
| G New artifacts (`attempt_supervision.csv`, `response_evidence.csv`, `inventory_projection.csv`) | **ACCEPTED AND BOUND** | P4.7 attempt-log columns unchanged; P4.8 fixes all output schemas at Stage A; metadata only |

**BLOCKING CONTRACT CONFLICTS: none.**

**One correction made during finalization.** For an attempt that exceeded
30 s but did receive an HTTP response, R3 set R = 0. P4.4 derives R from the
failed response, so D12-C makes the engine and the verifier take R from that
response's headers. This is more conservative. Under the supervised worker
the case is practically unreachable, because a response past the deadline is
never delivered. Regression tests: `test_timed_out_response_takes_R_from_its_headers`
and `test_timed_out_response_retry_too_early_is_not_verified`.

### N.3 Documentation verification (milestone 2)

- **Retrieval.** On 2026-10-22, only the three P4.10 pages were fetched, from
  the public documentation host (`docs.alpaca.markets`), unauthenticated.
  No API host was contacted. Retrieval times and SHA-256 are in
  `contract.MILESTONE2_DOCUMENTATION_EVIDENCE`. The raw snapshots are kept
  locally, git-ignored, in `data/reports/m4v2_acquisition/documentation_m2/`,
  next to copies of the D10 snapshots.
- **Byte comparison with D10.** All three digests differ.
- **Visible text.** After removing scripts and styles, the text is identical
  except for relative "N days ago" labels.
- **Raw HTML.** After normalizing documentation-platform metadata, the only
  remaining differences are platform changes: ReadMe release 5.926.0 →
  5.931.1, page and sidebar `updatedAt` values, asset and chunk hashes,
  favicon, site configuration flags and the CDN beacon.
- **Relied-on semantics** (P4.10), each checked with identical occurrence
  counts in the old and new snapshots:
  - inclusive `start`/`end`;
  - `limit` default 1000, minimum 1, maximum 10000, and "may return less";
  - `next_page_token`; required `bars`;
  - the `sip` feed, `raw` adjustment, `asc` sort, `1Min` timeframe,
    `page_token` and `currency`;
  - bar fields `t, n, vw`;
  - documented statuses 200, 400, 401, 403, 429 and 500;
  - the `X-RateLimit-Limit`, `X-RateLimit-Remaining` and `X-RateLimit-Reset`
    headers;
  - `Retry-After` still undocumented;
  - the Basic-plan statements: 15-minute recency, 200 calls per minute, data
    since 2016.
- **Finding.** No material change; no conflict with the frozen contract. No
  request parameter was changed.

### N.4 Execution environment

- **Interpreter.** CPython 3.12.15 (Homebrew `python@3.12`), linked against
  OpenSSL 3.5.9 (29 Sep 2026), on macOS (Darwin) arm64.
- **Virtualenv.** `~/.venvs/cmi-m4v2-py312`, outside the repository.
- **Pins.** `metadata/research/m4v2_acquisition_v1/requirements-py312.txt`
  pins every installed distribution exactly: the 18 bound distributions
  plus the test tools pytest, pluggy, iniconfig, packaging, Pygments and
  pyflakes.
- **Setup.**
  1. `brew install python@3.12`
  2. `python3.12 -m venv <venv>`
  3. `<venv>/bin/python -m pip install --only-binary=:all: -r requirements-py312.txt`
- **Identity mechanism.** Exact versions are read from the installed
  distribution metadata and bound by the gate. The Stage-A manifest also
  records each bound distribution's installed RECORD digest, the
  interpreter version and implementation, `ssl.OPENSSL_VERSION` and its
  version info, and the platform system and machine.
- **Runtime binding.** The gate regenerates the manifest, so a real run on
  any other runtime is refused (`stage_a_mismatch` or `unsupported_runtime`).
- **Coverage.** The acquisition suite runs under this environment. The
  full-repository suite runs only under the repository's Python 3.9
  `.venv`, whose other dependencies (for example pydantic) are not part of
  the acquisition environment. It is not Python 3.12 coverage.

### N.5 Stage-A manifest

`metadata/research/m4v2_acquisition_v1/stage_a_manifest.json` is built by
`stage_a.stage_a_manifest`. To check or regenerate it, run
`scripts/run_m4v2_acquisition.py stage-a --check` (or `--write`, once) under
the supported runtime.

**It records:**

- the methodology commit, tag objects and documents;
- the universe identities and row counts;
- the configuration;
- the code and test file lists, per-file SHA-256 and aggregates;
- the runtime;
- the D10 and milestone-2 documentation evidence;
- every provenance and output schema, with canonical header digests;
- the serialization conventions;
- this document's SHA-256.

**It contains no data-derived value.** `stage_b.final_dataset_fingerprint`
is null.

**It is not circular.** It is not an input of any identity it lists, and no
listed file contains its digest.

## O. Response headers preserved across body failures (M4-v2-D12-C-R1)

**Defect in Stage A v1.** A real transport receives the status line and
headers before the body. When the body then failed, the received evidence
was discarded:

- `RequestsTransport` raised a bare `attempt_timeout`, `truncated_body` or
  classified error;
- the supervised worker reported only the failure, and the parent's hard
  deadline knew nothing about headers.

The engine therefore used R = 0, and the verifier saw a pre-header failure.
Reproduced for a 503 with `Retry-After: 40` and a stalled body, on both
paths: the transport's own body timeout and the parent's hard deadline. The
engine retried after 2.00 s and the synthetic snapshot was VERIFIED.

**Transport.** `transport.PartialResponse(status, headers, received_mono)`.

- Any failure after the headers (`attempt_timeout`, `truncated_body`,
  `connection_reset`, a classified error) now carries it as
  `TransportFailure.partial`.
- `RequestsTransport(on_headers=…)` calls the hook after the headers and
  before any body byte. Whatever the hook raises propagates, and the body is
  then never read.

**Worker protocol** (§L extended):

1. *Start command.* Length-framed: `M4V2-START-1\n` + 10 digits + LF + strict
   JSON. stdin therefore stays open for the acknowledgement.
2. *Header evidence* (worker → parent, at most once, before the body).
   `M4V2-HEADERS-1\n` + 10 digits + LF + strict JSON with exactly `kind`
   (`"headers"`), `nonce` (the launch nonce), `status` (int 100–599) and
   `headers` (allow-listed lower-case names, string values ≤ 1 KiB). The
   real target sends it through the `RequestsTransport` hook.
3. *Acknowledgement* (parent → worker). The parent validates the complete
   frame strictly, stores the evidence and only then queues the exact line
   `M4V2-HEADERS-ACK-1 <nonce>\n`.
   - The worker reads exactly that line before the body.
   - EOF, a wrong acknowledgement or a second header frame raise
     `_HeadersNotAcknowledged`, a BaseException no client code can swallow.
     The worker then exits (70) without reading the body.
4. *Result.* As before.
   - A result that contradicts accepted evidence (status or headers) is
     `worker_protocol_error`.
   - A malformed or wrong-nonce header frame is `worker_protocol_error`.
   - Header bytes still in flight at the deadline (incomplete frame) are
     `header_evidence_incomplete`, an abort. The evidence is insufficient,
     so the run fails closed and never assumes R = 0.

Accepted evidence survives a hard-deadline termination
(`attempt_timeout` + partial), a worker crash (`worker_crashed` + partial),
oversized IPC and later protocol faults. No thread is added, and the 30 s
deadline is unchanged.

**Engine.** A failure that carries headers is logged with its
`http_status`, no body digest and an evidence row. It remains a failure:
`retryable_failure` (or an abort for an abort class), never an accepted
page. R comes from those headers, and the provider reset deadline is set
from them. A local fault after the headers logs its evidence too. The 60 s
maximum wait, retry and page limits and the 1,500 budget are unchanged.

**Provenance schema (Stage A v2).**

- `response_evidence.csv` gains `response_completeness` and
  `headers_received_mono_us`:
  - `response_completeness` is `complete` exactly when a body digest exists,
    otherwise `headers_only` (no body digest is fabricated);
  - `headers_received_mono_us` is the parent's acceptance time of the header
    frame, mapped to the engine clock; it equals the outcome time for
    in-process transports.
- `attempt_supervision.csv` gains header-frame provenance, refined in R2
  (§P) into `header_frame` and `ack_write`.
- R and reset waits stay anchored at the attempt's outcome time
  (`received_mono_us`, `received_wall_us`). For a reset deadline this is
  anchor-independent; for `Retry-After` it is more conservative than the
  header time.

**The four cases.**

| Case | `http_status` | Body digest | Evidence row | `headers_ack` (supervised) |
|---|---|---|---|---|
| Complete response | set | set | `complete` | true (real target) |
| Headers, then the body failed | set | empty | `headers_only` | true |
| Failure before any header | empty | empty | none | false |
| Termination with incomplete header evidence | none (abort `header_evidence_incomplete`) | | | |

**Verifier.**

- `attempt_log_consistent` allows a status without a body only for
  transport-class failures and aborts.
- `response_evidence` requires:
  - completeness consistent with the stored body;
  - a `headers_only` row never on an accepted attempt;
  - `mono_at_us ≤ headers_received_mono_us ≤ received_mono_us`;
  - for supervised workers, `headers_ack = true` for every `headers_only`
    row and, in real mode, for every row;
  - an evidence row for every acknowledged header frame.
- `rate_compliance` recomputes R and the reset deadline from every evidence
  row, `headers_only` included.

So a 503 / `Retry-After: 40` followed by a 2 s retry is NOT VERIFIED, and
forged completion, relabelled pre-header failures, re-associated rows and
fabricated anchors are refused.

**Stage-A versioning.**

- v1 stays immutable. `contract.STAGE_A_SUPERSEDES` records its tag,
  commit, manifest path and digest.
- The contract now targets `STAGE_A_VERSION = 2`, tag
  `m4-v2-acquisition-stage-a-v2` and
  `metadata/research/m4v2_acquisition_v1/stage_a_manifest_v2.json`.
- An authorization can bind only v2, which does not exist until its
  approved freeze.
- The v2 manifest adds `stage_a_version`, `supersedes`, the
  response-completeness values and the worker IPC magics.

## P. Ambiguous header state, abort-status precedence and ACK provenance (M4-v2-D12-C-R2)

Three defects found in R1, all reproduced before correction:

1. A parent deadline with no header bytes became a retryable `attempt_timeout`
   (R = 0), although the worker may already have received headers.
2. A 401 followed by a body timeout was retried, and the snapshot was VERIFIED.
3. `headers_ack = true` was recorded although the ACK write had failed.

### P.1 A parent deadline is not proof of a pre-header failure

- **Explicit phase.** A worker's failure frame states its phase,
  `before_headers` or `after_headers`, taken from whether its header
  reporter ran. The parent requires the phase to agree with whether it
  accepted header evidence; otherwise `worker_protocol_error`. Only such a
  validated `before_headers` report, or a pre-header failure reported by an
  in-process transport within the deadline, counts as a proven pre-header
  failure. It keeps the existing retry (R = 0).
- **Parent deadline without complete header evidence.** This covers no header
  bytes, an incomplete frame, a complete result frame from a worker that did
  not exit, a worker that received headers but had not reported them yet, and
  a blocked resolver. The outcome is `header_evidence_undetermined`, an
  **abort**. The engine applies the same rule to any attempt that exceeded
  30 s without header evidence (`Acquisition._evidence_undetermined`).
- **Real target margin.** The real target runs its own client timeout at
  30 s − `WORKER.self_deadline_margin_s` (1 s). An ordinary pre-header
  timeout (slow connect, TLS or headers) is therefore reported by the worker
  before the unchanged 30 s parent deadline and remains retryable. Only a
  failure the worker cannot report in time (for example a resolver that
  blocks beyond 29 s) aborts.
- **Verifier.** A started row beyond the deadline (`deadline_exceeded`)
  without `http_status` must be aborted with reason
  `header_evidence_undetermined`, so a forged continuation is refused.
  `deadline_exceeded` must agree with the monotonic duration, as before.

### P.2 Abort statuses take precedence

`contract.http_status_action(status)` gives `accept` for 200, RETRY for
408/429/500/502/503/504 and ABORT for every other status (400, 401, 403,
3xx, 404, …).

- **Engine.**
  - A response with an abort status is aborted before any timing rule,
    even if it took longer than 30 s.
  - A failure after headers that carry an abort status (body timeout,
    truncation, reset or the parent deadline) is aborted with reason
    `http_<status>`. Its headers-only evidence is still persisted.
  - No retry is scheduled and no later interval is collected.
- **Verifier.** Any attempt-log row whose `http_status` is an abort status
  must be `aborted`. Relabelling it as retryable fails
  `attempt_log_consistent`.
- **Retryable statuses are unchanged.**

### P.3 ACK provenance

| Fact | Established by | Recorded as |
|---|---|---|
| A. A complete, valid header-evidence frame was accepted by the parent | The parent's strict decoding | `header_frame = accepted` (else `none`) |
| B. The ACK bytes were fully written | The return value of the single `os.write` | `ack_write = complete` or `incomplete` (empty if not A) |
| C. The worker received the ACK | Not independently established | **Not claimed** |

- **One write.** The start command is fully written before the worker can
  send headers, so the ACK is the only pending output and is written with
  one non-blocking `os.write`.
- **Failed write.** A `BlockingIOError`, broken pipe, other `OSError` or
  short write is `header_ack_incomplete`, an abort. The accepted header
  evidence is preserved (`WorkerFault.partial`, a `headers_only` evidence
  row), and the worker, which reads exactly the ACK line before the body,
  never processes the body.
- **Verifier.**
  - `header_frame` and `ack_write` must be well formed.
  - `ack_write = incomplete` requires an abort with reason
    `header_ack_incomplete`.
  - Every accepted frame must have an evidence row.
  - A supervised `headers_only` row, and every evidence row in real mode,
    requires `header_frame = accepted`.

### P.4 Schema (proposed Stage A v2)

- `SUPERVISION_HEADER` replaces R1's `headers_ack` with `header_frame` and
  `ack_write`.
- The failure frame gains `phase`.
- `WORKER` gains `self_deadline_margin_s`.
- New abort reasons: `header_evidence_undetermined` and
  `header_ack_incomplete`.
- The Stage-A v2 manifest records the failure phases and the ACK line magic.

## Q. Stage-A v3: replacement acquisition identity (M4-v2-D13-RECOVERY-A)

### Q.1 Basis

- Stage-A v2's single authorized acquisition, `alpaca-sip-m4v2-acq-v1`,
  was consumed. It was interrupted by host clamshell sleep and is
  NOT VERIFIED.
- Recovery amendment 01 (`docs/research/m4_v2_acquisition_recovery_amendment_01.md`,
  tag `m4-v2-acquisition-recovery-amendment-01`) permits exactly one fresh
  acquisition, `alpaca-sip-m4v2-acq-v2`. Every acq-v1 artifact is
  retained, excluded and never reused.
- Stage-A v3 changes identity, versioning and binding values only. Worker
  supervision, IPC, timeouts, retries, response evidence, rate limiting,
  pagination, normalization, serialization, verification and inventory
  admission are unchanged.

### Q.2 Changes

| Item | Stage-A v2 | Stage-A v3 |
|---|---|---|
| `ACQUISITION_ID` | `alpaca-sip-m4v2-acq-v1` | `alpaca-sip-m4v2-acq-v2` |
| Output namespaces | `data/raw/…-acq-v1/`, `data/interim/…-acq-v1/`, `metadata/datasets/…-acq-v1.json` | the same names with `-acq-v2` |
| Configuration file | `config/m4v2_acquisition_v1.json` (kept unchanged) | `config/m4v2_acquisition_v2.json` |
| Authorization record | `config/m4v2_acquisition_authorization_v1.yaml` (consumed; kept unchanged) | `config/m4v2_acquisition_authorization_v2.yaml` (does not exist) |
| Stage-B record | `config/m4v2_stage_b_verification_v1.yaml` (never created) | `config/m4v2_stage_b_verification_v2.yaml` (does not exist) |
| Stage A | v2, tag `m4-v2-acquisition-stage-a-v2`, `stage_a_manifest_v2.json` | v3, tag `m4-v2-acquisition-stage-a-v3` (not yet created), `stage_a_manifest_v3.json`; `supersedes` = v2 |
| Amendment binding | none | `contract.RECOVERY_AMENDMENT`: commit, annotated tag and document SHA-256, in the configuration and the manifest (which also records the tag object), checked by `authorization.check_recovery_amendment` |
| Documentation evidence required by an authorization | `MILESTONE2_DOCUMENTATION_EVIDENCE` | `BOUND_DOCUMENTATION_EVIDENCE` = `STAGE_A_V3_DOCUMENTATION_EVIDENCE` (Q.3); the D10 and milestone-2 entries stay recorded |
| Stage-A manifest version | 2 | 3 (adds `recovery_amendment` and `documentation.stage_a_v3`) |

**Unchanged.**

- The frozen methodology binding: commit `39be98f`, both tags and both
  document hashes, still required in every record.
- The 23 authorization fields and their schema.
- The calendar, the cluster list, the 500-row planned-interval table and
  the spec directory.
- Every limit, including the budget of 1,500.
- The runtime and the 18 pinned distributions.
- The snapshot-manifest, interval-record, attempt-log, supervision,
  evidence and descriptor schemas.

### Q.3 Documentation re-verification (Stage-A v3)

- **Retrieval.** On 2026-10-25, only the three P4.10 pages were fetched,
  from `docs.alpaca.markets`, unauthenticated. No API host was contacted.
  Snapshots are kept locally (git-ignored) in
  `data/reports/m4v2_acquisition/documentation_v3/`.
- **Against milestone 2:**
  - Visible text is identical, except for one relative age label
    ("16 days ago" → "19 days ago").
  - All relied-on P4.10 terms have identical occurrence counts.
  - The remaining raw differences are documentation-platform metadata
    only: ReadMe release 5.931.1 → 5.934.0, site configuration flags,
    platform `sha` entries, chunk ids and the CDN beacon.
- **Finding.** No semantic change, and no conflict with the frozen contract.

### Q.4 Gate consequences

- A record for acq-v1 cannot authorize acq-v2. The gate accepts only the v2
  path, and the record's `acquisition_id`, output paths, configuration,
  code and test identities, documentation evidence and Stage-A manifest
  must all equal the v3 values.
- A missing, moved or non-annotated amendment tag is refused. So is an
  amendment commit that is not an ancestor of HEAD, or a document with a
  different SHA-256 at that commit or in the working tree.
- **Ancestry invariant: amendment → Stage-A v3 → authorization HEAD**
  (M4-v2-D13-RECOVERY-C).
  - Both commits being ancestors of HEAD is not sufficient. A
    fork-and-merge history satisfies it, with the amendment and Stage A on
    separate branches merged before the authorization commit.
  - `check_stage_a` therefore also calls `check_amendment_precedes_stage_a`.
    It resolves `refs/tags/m4-v2-acquisition-stage-a-v3^{commit}` to a full
    commit id, then requires
    `git merge-base --is-ancestor <amendment commit> <Stage-A commit>` to
    exit with status 0.
  - Status 1 is refused as `amendment_not_in_stage_a`, and so is a
    malformed amendment commit id. Any other status is refused as
    `amendment_ancestry_undetermined`. An unresolved tag is refused as
    `stage_a_tag_missing`.
  - HEAD may be any descendant of the Stage-A commit; it need not equal it.
  - A git execution error during the ancestry query is refused as
    `git_unavailable` (see the next item).
  - The Stage-A manifest contains neither the Stage-A tag's commit nor any
    freeze commit. So it still regenerates offline before the tag exists,
    and the gate stays unavailable until the tag exists and satisfies the
    invariant.
- **Git failures never read as "nothing found"** (M4-v2-D13-RECOVERY-D).
  - The gate's git helper refuses a git execution error (`OSError`,
    `ValueError`) at once as `git_unavailable`. It never converts one into
    a result, so an empty output always comes from a git process that ran.
  - The working-tree check requires `git status --porcelain
    --untracked-files=no` to exit with status 0 before its output is read.
    An empty output is evidence of a clean tree only then. Any other status
    is refused as `working_tree_unverified`, and a non-empty output as
    `working_tree_dirty`.
  - The same applies to the untracked-file listing of the acquisition scope
    (`untracked_code`) and to resolving HEAD for the grant
    (`head_unresolved`).
  - Command-specific statuses are unchanged: `git merge-base --is-ancestor`
    exit 0 means ancestor, 1 means not an ancestor, anything else is
    indeterminate, and only 0 is accepted.
