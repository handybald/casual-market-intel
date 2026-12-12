# Causal Market Intelligence — data layer v0

This repository builds a reproducible, provider-independent event table for studying how
US macroeconomic releases propagate into QQQ and SPY. It deliberately stops at the data
layer: there is no model, LLM agent, RAG system, database or web application.

## What the pipeline does

1. Fetches historical economic-calendar rows from Trading Economics and preserves the raw
   JSON response.
2. Normalizes CPI, Core CPI, Nonfarm Payrolls, Unemployment Rate and Average Hourly Earnings
   into one canonical event schema.
3. Fetches adjusted one-minute OHLCV bars from the Polygon-compatible Massive API and
   preserves every raw response page.
4. Creates deterministic surprise and pre/post-release return features.
5. Writes `data/processed/macro_events.parquet` plus a JSON quality report. Rows with missing
   inputs or windows are retained and annotated rather than silently discarded.

FRED/ALFRED and BLS adapters are included for later official-value and vintage validation.
They do not replace historical consensus data.

## Setup and credentials

Python 3.11 or newer is required.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
cp .env.example .env
```

The code reads environment variables directly; `.env` files are not loaded automatically.
Export the required values in the shell or use your preferred environment manager:

```bash
export TRADING_ECONOMICS_API_KEY='client:secret'
export MASSIVE_API_KEY='...'
export FRED_API_KEY='...'
export BLS_API_KEY='...'  # optional for limited public BLS requests
```

No credential is committed. Missing credentials produce an actionable error and a non-zero
exit code.

## Commands

```bash
python scripts/fetch_macro_events.py
python scripts/fetch_market_data.py
python scripts/build_macro_dataset.py
```

Use bounded date ranges while developing to control API usage:

```bash
python scripts/fetch_macro_events.py --start 2024-01-01 --end 2024-12-31
python scripts/fetch_market_data.py --start 2024-01-01 --end 2024-01-31
```

The Trading Economics parser can be exercised without credentials:

```bash
python scripts/fetch_macro_events.py --fixture tests/fixtures/trading_economics_calendar.json
```

Run the unit tests with either command:

```bash
pytest
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Data layout and traceability

- `data/raw`: immutable timestamped API response pages as JSON.
- `data/interim/macro_events.parquet`: normalized canonical events.
- `data/interim/market_bars.parquet`: normalized one-minute bars.
- `data/processed/macro_events.parquet`: features and row-level quality status.
- `data/processed/data_quality_report.json`: issue counts and input validation results.

Normalized rows retain `source_event_id` and `raw_file`. Market rows retain their raw file
path. `event_source`, `market_source` and `data_quality_status` are copied into the final
dataset.

The core processed columns are:

```text
event_id, release_timestamp_utc, event_name, actual, consensus, previous,
revised_previous, surprise_raw, surprise_pct,
{qqq,spy}_pre_return_{5m,30m},
{qqq,spy}_return_{1m,5m,15m,30m,60m,1d},
event_source, market_source, data_quality_status, data_quality_usable_core
```

## Timestamp and price conventions

All internal timestamps are timezone-aware UTC. Naive Trading Economics release timestamps
are interpreted in `America/New_York` with `zoneinfo`, so EST/EDT transitions are not
represented by a hard-coded offset.

One-minute bar timestamps are treated as interval starts. For a release at time `r`, `t` is
the open of the first complete bar beginning at or after `r` (the exact release-minute bar
when `r` lies exactly on a minute boundary). An h-minute return is:

```text
close of the bar ending at t+h / open at t - 1
```

`return_1d` means 24 elapsed hours under the same convention, not “next exchange session.”
Missing weekend/holiday windows remain null and are reported. This definition is explicit so
it can be replaced by a next-session-close target in a later experiment without mixing labels.

`surprise_pct` is not calculated for percentage-valued indicators or zero consensus values;
`surprise_raw` remains available. This avoids economically misleading ratios such as dividing
a CPI percentage-point miss by a small percentage consensus.

## Data-quality checks

The pipeline checks and reports duplicate releases, missing/naive timestamps, missing actual
or consensus values, missing market anchors, pre/post-window gaps, releases outside regular
US hours, and possible weekend/holiday closures. Outside-session status is expected for many
08:30 ET macro releases and is a warning, not a reason to delete a row.

`data_quality_usable_core` means that actual, consensus, and both symbols' 5-minute targets
are present. Other horizons remain target-specific: a missing 1-day target does not make a
row unusable for a 5-minute experiment.

The holiday check is data-observed rather than a hard-coded exchange calendar: absence of the
expected window is surfaced as `possible_weekend_or_market_holiday`. A dedicated exchange
calendar should be added before defining session-based daily targets.

## Point-in-time and look-ahead limitations

Historical Trading Economics calendar access and true historical point-in-time consensus are
subscription-dependent. The default config sets
`trading_economics_point_in_time_consensus: false`. Change it only after confirming the exact
entitlement and semantics with Trading Economics. The adapter and README do not claim that a
forecast returned today necessarily equals the consensus stored at the original release time.

FRED series can be requested with an ALFRED vintage date using `FredSource.fetch_observations`,
but official revised values must not be substituted for release-time actual/previous values.
Likewise, adjusted market aggregates can embed later corporate-action knowledge; record the
chosen adjustment policy when moving from prototype to a frozen research dataset.

The initial event definitions are explicitly **MoM** for CPI, Core CPI and Average Hourly
Earnings. The configured FRED/BLS identifiers are level series, so an official-value
validation step must apply and record the matching period transformation before comparison.
Do not mix YoY and MoM releases under the same canonical event name.

## PyTorch preparation

`macro_data.dataset.MacroEventDataset` loads selected Parquet columns and returns tensors.
Missing-value behavior (`raise`, `drop`, or `zero`) is explicit. Feature means/scales must be
computed on the training split and passed in; they are never fitted in `__getitem__`.

```bash
pip install -e '.[torch]'
```

No neural network is included in this version.
