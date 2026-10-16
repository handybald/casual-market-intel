"""M4-I2-C2 timestamp-only coverage audit -- synthetic tests only (POST-INVENTORY DIAGNOSTIC).

Every fixture is built in pytest's tmp_path, OUTSIDE the repository. No real market file, inventory
output or authorization is read except where a test asserts that a real-mode request is REFUSED
before any data access.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import yaml

from src.research.coverage_audit import contract as C
from src.research.coverage_audit import access as A
from src.research.coverage_audit import authorization as AUTH
from src.research.coverage_audit.errors import AuditRefused, DataAccessDenied, ForbiddenColumn
from src.research.coverage_audit.runner import run_real_audit, run_synthetic_audit
from src.research.coverage_audit.serialize import CSV_FILES, OUTPUT_FILES

REPO = Path(__file__).resolve().parents[1]
NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc
NS = 60_000_000_000
FAMILIES = {"CPI": "CPI_MOM;CORE_CPI_MOM", "NFP": "NFP"}


# --- fixture builders -----------------------------------------------------------------------------------
def ns_of(t: dt.datetime) -> int:
    return int(t.timestamp()) * 1_000_000_000


def release(date: str, group: str = "CPI") -> int:
    d = dt.date.fromisoformat(date)
    return ns_of(dt.datetime.combine(d, dt.time(8, 30), tzinfo=NY))


def day_minutes(date: str, start=(4, 0), end=(20, 0)) -> list:
    d = dt.date.fromisoformat(date)
    a = ns_of(dt.datetime.combine(d, dt.time(*start), tzinfo=NY))
    b = ns_of(dt.datetime.combine(d, dt.time(*end), tzinfo=NY))
    return list(range(a, b, NS))


def utc_text(ns: int) -> str:
    return dt.datetime.fromtimestamp(ns / 1e9, tz=UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def bar_table(ns_values, symbol, ts_type=pa.timestamp("ns", tz="UTC"), drop=(), extra=None):
    n = len(ns_values)
    cols = {
        "timestamp_utc": pa.array(ns_values, type=pa.int64()).cast(ts_type) if ts_type != pa.string()
        else pa.array([str(v) for v in ns_values], pa.string()),
        "open": pa.array([987.0] * n, pa.float64()), "high": pa.array([988.0] * n, pa.float64()),
        "low": pa.array([986.0] * n, pa.float64()), "close": pa.array([987.5] * n, pa.float64()),
        "volume": pa.array([123.0] * n, pa.float64()), "vwap": pa.array([987.2] * n, pa.float64()),
        "transactions": pa.array([7] * n, type=pa.int64()), "symbol": pa.array([symbol] * n, pa.string()),
        "source": pa.array(["ALPACA"] * n, pa.string()), "feed": pa.array(["sip"] * n, pa.string()),
        "feed_scope": pa.array(["consolidated"] * n, pa.string()), "timeframe": pa.array(["1min"] * n, pa.string()),
        "adjustment": pa.array(["raw"] * n, pa.string()),
        "retrieval_timestamp_utc": pa.array([0] * n, type=pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "normalized_at_utc": pa.array([0] * n, type=pa.int64()).cast(pa.timestamp("ns", tz="UTC")),
        "raw_artifact_checksum": pa.array(["x"] * n, pa.string()), "raw_artifact_path": pa.array(["x"] * n, pa.string())}
    for c in drop:
        cols.pop(c)
    cols.update(extra or {})
    return pa.table(cols)


def nyse_session_dates(first: str, last: str):
    import pandas_market_calendars as mcal
    return [d.date() for d in mcal.get_calendar("NYSE").schedule(start_date=first, end_date=last).index]


def build(root: Path, clusters, bars, registry_entries=(), status_override=None, file_override=None,
          coverage=("2016-01-01", "2026-10-02"), research_end="2026-09-30", descriptor_edit=None,
          failed_windows=()):
    """clusters: [(release_ns, group)]; bars: {symbol: [ns, ...]} (duplicates/misaligned allowed).
    coverage = the descriptor's declared [requested_start, evaluation_end]; research_end goes into the
    synthetic run-01 manifest exactly where the real one records it."""
    root.mkdir(parents=True, exist_ok=True)
    for s in C.SYMBOLS:
        by_year = {y: [] for y in C.BAR_YEARS}
        for v in bars.get(s, []):
            y = dt.datetime.fromtimestamp((v // NS * NS) / 1e9, tz=UTC).astimezone(NY).year
            by_year[y].append(v)
        for y in C.BAR_YEARS:
            p = root / C.BARS_TEMPLATE.format(symbol=s, year=y)
            p.parent.mkdir(parents=True, exist_ok=True)
            table = (file_override or {}).get((s, y))
            if table is None:
                table = bar_table(sorted(by_year[y]), s)
            pq.write_table(table, p)
    rows, status = [], []
    for ns, g in sorted(clusters):
        t = utc_text(ns)
        nyd = dt.datetime.fromtimestamp(ns / 1e9, tz=UTC).astimezone(NY).date().isoformat()
        rows.append(f"{t},{t},{g},{nyd},{FAMILIES[g]},false")
        for s in C.SYMBOLS:
            have = set(bars.get(s, []))
            dup = len(bars.get(s, [])) != len(have)
            complete = all(ns + k * NS in have for k in C.WINDOW_OFFSETS) and not dup
            st = (status_override or {}).get((t, s), "valid" if complete else "insufficient_market_window")
            status.append(f"{t},{s},{st}")
    run = root / C.INVENTORY_RUN_DIR
    run.mkdir(parents=True, exist_ok=True)
    cal = ("cluster_id,instant_utc,group,ny_date,families_present,is_eval_step\n" + "".join(r + "\n" for r in rows)).encode()
    bst = ("cluster_id,symbol,status\n" + "".join(r + "\n" for r in status)).encode()
    (run / "calendar.csv").write_bytes(cal)
    (run / "bar_status.csv").write_bytes(bst)
    (run / "manifest.json").write_text(json.dumps({"outputs": {"calendar.csv": hashlib.sha256(cal).hexdigest(),
                                                               "bar_status.csv": hashlib.sha256(bst).hexdigest()},
                                                   "verdict": "NO GO", "estar_fingerprint": "f" * 64,
                                                   "parameters": {"frozen_constants": {"scientific": {
                                                       "research_end": research_end}}}}))
    start, end = coverage
    sessions = nyse_session_dates(start, end)
    years = range(int(start[:4]), int(end[:4]) + 1)
    sym = {s: {"years": {str(y): {"expected_sessions": sum(1 for d in sessions if d.year == y),
                                  "artifacts": {"normalized": {
                                      "path": C.BARS_TEMPLATE.format(symbol=s, year=y),
                                      "file_sha256": hashlib.sha256((root / C.BARS_TEMPLATE.format(
                                          symbol=s, year=y)).read_bytes()).hexdigest()}}} for y in years},
                   "manifest_operational_state": {"failed_windows": list(failed_windows)}} for s in C.SYMBOLS}
    desc = {"benchmark": {"requested_start": start, "evaluation_end": end},
            "fingerprint": C.FROZEN_MARKET_DATASET_FINGERPRINT,
            "source": {"provider": "alpaca", "feed": "sip", "adjustment": "raw", "timeframe": "1min"}, "symbols": sym}
    if descriptor_edit:
        descriptor_edit(desc)
    (root / C.DESCRIPTOR_PATH).parent.mkdir(parents=True, exist_ok=True)
    (root / C.DESCRIPTOR_PATH).write_text(json.dumps(desc, sort_keys=True))
    (root / "config").mkdir(exist_ok=True)
    (root / C.REGISTRY_PATH).write_text(yaml.safe_dump({"schema_version": 1, "registry_version": 1,
                                                        "entries": list(registry_entries)}))
    return root


def read_csv(out: Path, name: str):
    return list(csv.DictReader(io.StringIO((out / name).read_text())))


def win(out, symbol="SPY", cid=None):
    rows = [r for r in read_csv(out, "window_coverage.csv") if r["symbol"] == symbol]
    return rows if cid is None else [r for r in rows if r["cluster_id"] == cid][0]


def tree_hashes(root: Path):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


DAY = "2018-03-14"                     # EDT: 08:30 ET = 12:30Z
TAU = release(DAY)


@pytest.fixture
def full(tmp_path):
    bars = {s: day_minutes(DAY) for s in C.SYMBOLS}
    return tmp_path / "fx", bars


def run(root, tmp_path, name="out", **kw):
    out = tmp_path / name
    return run_synthetic_audit(root, out, **kw), out


# --- 1. window coverage --------------------------------------------------------------------------------
def test_complete_66_minute_window(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    assert res.status == C.COMPLETE and sorted(os.listdir(out)) == sorted(OUTPUT_FILES)
    w = win(out)[0]
    assert (w["n_expected"], w["n_observed"], w["n_missing"], w["missing_offsets"]) == ("66", "66", "0", "")
    assert (w["first_observed_offset"], w["last_observed_offset"]) == ("-31", "34")
    assert w["release_local_time"] == "08:30" and w["utc_offset_minutes"] == "-240"
    assert w["inventory_bar_status"] == "valid" and w["inventory_consistent"] == "true"
    d = [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == "SPY" and r["ny_date"] == DAY][0]
    assert d["full_0759_0904"] == "true" and d["n_bars_0759_0904"] == "66" and d["n_premarket"] == "330"
    assert d["release_day"] == "true" and d["release_groups"] == "CPI" and d["nyse_session"] == "true"


def test_one_missing_minute(full, tmp_path):
    root, bars = full
    bars["SPY"].remove(TAU + 5 * NS)
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert res.status == C.COMPLETE
    assert (w["n_missing"], w["missing_offsets"], w["n_missing_pre_release"], w["n_missing_post_release"]) == \
        ("1", "5", "0", "1")
    assert (w["n_missing_runs"], w["longest_missing_run"]) == ("1", "1")
    assert w["inventory_bar_status"] == "insufficient_market_window" and w["inventory_consistent"] == "true"
    assert win(out, "QQQ")[0]["n_missing"] == "0"


def test_consecutive_missing_pre_release_minutes(full, tmp_path):
    root, bars = full
    for k in range(-10, -5):
        bars["SPY"].remove(TAU + k * NS)
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert w["missing_offsets"] == "-10;-9;-8;-7;-6"
    assert (w["n_missing_pre_release"], w["n_missing_post_release"], w["n_missing_runs"], w["longest_missing_run"]) == \
        ("5", "0", "1", "5")


def test_missing_post_release_and_window_edges(full, tmp_path):
    root, bars = full
    for k in (-31, 0, 33, 34):
        bars["SPY"].remove(TAU + k * NS)
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert w["missing_offsets"] == "-31;0;33;34"
    assert (w["n_missing_pre_release"], w["n_missing_post_release"], w["n_missing_runs"], w["longest_missing_run"]) == \
        ("1", "3", "3", "2")
    assert (w["first_observed_offset"], w["last_observed_offset"]) == ("-30", "32")
    rows = [r for r in read_csv(out, "offset_coverage.csv") if r["symbol"] == "SPY" and r["offset"] in ("-31", "0")]
    assert {(r["offset"], r["local_time"], r["n_windows"], r["n_present"]) for r in rows} == \
        {("-31", "07:59", "1", "0"), ("0", "08:30", "1", "0")}


def test_duplicate_timestamps_are_counted_not_dropped(full, tmp_path):
    root, bars = full
    bars["SPY"].append(TAU + 1 * NS)
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert res.status == C.COMPLETE
    assert (w["n_missing"], w["n_duplicate_timestamps"]) == ("0", "1")
    assert w["inventory_bar_status"] == "insufficient_market_window" and w["inventory_consistent"] == "true"
    f = [r for r in read_csv(out, "file_inventory.csv") if r["path"].endswith("SPY/1min/raw/2018.parquet")][0]
    assert (f["n_duplicate_timestamps"], f["n_rows"], f["n_unique_timestamps"]) == ("1", "961", "960")


def test_misaligned_timestamp_never_matches_the_grid(full, tmp_path):
    root, bars = full
    bars["SPY"].remove(TAU + 2 * NS)
    bars["SPY"].append(TAU + 2 * NS + 30_000_000_000)      # 08:32:30 -- off the minute grid
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert (w["n_missing"], w["missing_offsets"], w["n_misaligned_timestamps"]) == ("1", "2", "1")
    f = [r for r in read_csv(out, "file_inventory.csv") if r["path"].endswith("SPY/1min/raw/2018.parquet")][0]
    assert f["n_misaligned_timestamps"] == "1"


def test_missing_entire_premarket_session(tmp_path):
    root = tmp_path / "fx"
    bars = {s: day_minutes(DAY, (9, 30), (16, 0)) for s in C.SYMBOLS}
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert (w["n_observed"], w["n_missing"], w["n_missing_pre_release"], w["n_missing_post_release"]) == \
        ("0", "66", "31", "35")
    assert w["first_observed_offset"] == "" and w["longest_missing_run"] == "66"
    d = [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == "SPY" and r["ny_date"] == DAY][0]
    assert (d["n_premarket"], d["first_premarket_bar_local"], d["n_session_regular"],
            d["n_session_regular_expected"]) == ("0", "", "390", "390")
    assert (d["session_open_bar"], d["session_last_bar"], d["first_bar_local"]) == ("true", "true", "09:30")
    prof = {r["local_time"]: r for r in read_csv(out, "session_minute_profile.csv")
            if r["symbol"] == "SPY" and r["year"] == "2018"}
    assert prof["07:59"]["n_sessions_with_bar"] == "0" and prof["09:30"]["n_sessions_with_bar"] == "1"


# --- 2. DST and timezone semantics --------------------------------------------------------------------------
@pytest.mark.parametrize("date,offset,utc", [("2017-03-13", "-240", "12:30"),    # day after spring-forward
                                             ("2017-11-06", "-300", "13:30")])   # day after fall-back
def test_dst_transition_windows(tmp_path, date, offset, utc):
    root = tmp_path / "fx"
    tau = release(date)
    assert utc_text(tau)[11:16] == utc
    build(root, [(tau, "NFP")], {s: day_minutes(date) for s in C.SYMBOLS})
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert (w["n_missing"], w["release_local_time"], w["utc_offset_minutes"], w["days_from_dst_transition"]) == \
        ("0", "08:30", offset, "1")
    d = [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == "SPY" and r["ny_date"] == date][0]
    assert (d["first_bar_local"], d["last_bar_local"], d["utc_offset_minutes"]) == ("04:00", "19:59", offset)


def test_one_hour_timezone_shift_is_visible(tmp_path):
    """Bars stored one hour late (a conversion error) show as missing window minutes and shifted sessions."""
    root = tmp_path / "fx"
    shifted = [v + 60 * NS for v in day_minutes(DAY)]
    build(root, [(TAU, "CPI")], {"SPY": shifted, "QQQ": day_minutes(DAY)})
    res, out = run(root, tmp_path)
    w = win(out)[0]
    assert w["n_missing"] == "0"                         # 07:59..09:04 still inside the shifted day
    d = [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == "SPY" and r["ny_date"] == DAY][0]
    assert (d["first_bar_local"], d["n_pm_0400"], d["last_bar_local"]) == ("05:00", "0", "20:59")
    assert int(d["n_late"]) == 60


# --- 3. integrity STOPs --------------------------------------------------------------------------------------
def test_wrong_symbol_stops(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars, file_override={("SPY", 2018): bar_table(sorted(bars["SPY"]), "QQQ")})
    res, out = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["bar_symbol_mismatch"]
    assert sorted(os.listdir(out)) == ["manifest.json"]
    m = json.loads((out / "manifest.json").read_text())
    assert m["status"] == C.STOP_INTEGRITY and m["outputs"] == {} and m["label"] == C.LABEL


@pytest.mark.parametrize("ts_type,code", [(pa.timestamp("ns"), "timestamp_naive"),
                                          (pa.timestamp("ns", tz="America/New_York"), "timestamp_not_utc"),
                                          (pa.string(), "timestamp_type")])
def test_malformed_timestamp_types_stop(full, tmp_path, ts_type, code):
    root, bars = full
    build(root, [(TAU, "CPI")], bars, file_override={("SPY", 2018): bar_table(sorted(bars["SPY"]), "SPY", ts_type)})
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == [code]


def test_null_timestamp_stops(full, tmp_path):
    root, bars = full
    t = bar_table(sorted(bars["SPY"]), "SPY")
    ts = pa.array([None] + sorted(bars["SPY"])[1:], type=pa.int64()).cast(pa.timestamp("ns", tz="UTC"))
    t = t.set_column(t.schema.get_field_index("timestamp_utc"), "timestamp_utc", ts)
    build(root, [(TAU, "CPI")], bars, file_override={("SPY", 2018): t})
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["timestamp_null"]


@pytest.mark.parametrize("drop,extra", [(("vwap",), None), ((), {"bid": pa.array([1.0] * 960)})])
def test_unexpected_schema_change_stops(full, tmp_path, drop, extra):
    root, bars = full
    build(root, [(TAU, "CPI")], bars,
          file_override={("SPY", 2018): bar_table(sorted(bars["SPY"]), "SPY", drop=drop, extra=extra)})
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["unexpected_schema"]


def test_input_identity_mismatch_stops_before_any_parse(full, tmp_path, monkeypatch):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    expected = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in C.input_paths()}
    expected[C.BARS_TEMPLATE.format(symbol="QQQ", year=2020)] = "0" * 64
    parsed = []
    monkeypatch.setattr(A.TimestampReader, "read", lambda self, cols: parsed.append(cols))
    res, out = run(root, tmp_path, expected_inputs=expected)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["input_identity_mismatch"] and parsed == []


def test_bound_input_identities_accepted(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    expected = {rel: hashlib.sha256((root / rel).read_bytes()).hexdigest() for rel in C.input_paths()}
    res, out = run(root, tmp_path, expected_inputs=expected)
    m = json.loads((out / "manifest.json").read_text())
    assert res.status == C.COMPLETE and {i["path"]: i["byte_sha256"] for i in m["inputs"]} == expected


def test_inventory_artifact_mismatch_stops(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    m = root / C.INVENTORY_RUN_DIR / "manifest.json"
    d = json.loads(m.read_text())
    d["outputs"]["calendar.csv"] = "1" * 64                 # calendar no longer matches its manifest
    m.write_text(json.dumps(d))
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["inventory_artifact_mismatch"]


def test_inventory_disagreement_is_reported_not_hidden(full, tmp_path):
    root, bars = full
    bars["SPY"].remove(TAU)
    build(root, [(TAU, "CPI")], bars, status_override={(utc_text(TAU), "SPY"): "valid"})
    res, out = run(root, tmp_path)
    assert res.status == C.INCONSISTENT and res.reasons == ["inventory_bar_status_disagreement"]
    assert win(out)[0]["inventory_consistent"] == "false"
    assert json.loads((out / "manifest.json").read_text())["inventory_consistency"]["mismatch"] == 1


def test_registry_entries_are_annotated(full, tmp_path):
    root, bars = full
    entry = {"id": "fx-gap-1", "classification": "provider_gap", "status": "observed", "symbols": ["SPY"],
             "provider": "alpaca", "feed": "sip", "date": DAY, "timezone": "America/New_York",
             "start_local": "08:40", "end_local": "08:42", "start_utc": utc_text(TAU + 10 * NS),
             "end_utc": utc_text(TAU + 12 * NS), "retry_appropriate": False, "invalidates_event_window": True,
             "evidence": "synthetic", "source": "test"}
    build(root, [(TAU, "CPI")], bars, registry_entries=[entry])
    res, out = run(root, tmp_path)
    assert win(out)[0]["registry_ids"] == "fx-gap-1" and win(out, "QQQ")[0]["registry_ids"] == ""
    d = [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == "SPY" and r["ny_date"] == DAY][0]
    assert d["registry_ids"] == "fx-gap-1"


# --- 4. column contract ------------------------------------------------------------------------------------------
def test_forbidden_column_request_raises_before_decoding(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    blob = A.load_inputs(root, [C.BARS_TEMPLATE.format(symbol="SPY", year=2018)], None)
    reader = A.TimestampReader(next(iter(blob.values())))
    for cols in (["close"], ["timestamp_utc", "open"], ["volume"], ["vwap"], ["transactions"], ["high", "low"]):
        with pytest.raises(ForbiddenColumn):
            reader.read(cols)


def test_end_to_end_reads_only_allowlisted_columns(full, tmp_path, monkeypatch):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    seen, real_read = [], pq.ParquetFile.read

    def spy_read(self, columns=None, *a, **k):
        seen.append(None if columns is None else tuple(columns))
        return real_read(self, columns=columns, *a, **k)

    def forbid(*a, **k):
        raise AssertionError("whole-file Parquet readers must never be used")
    monkeypatch.setattr(pq.ParquetFile, "read", spy_read)
    for name in ("read_table", "read_pandas"):
        monkeypatch.setattr(pq, name, forbid)
    res, out = run(root, tmp_path)
    assert res.status == C.COMPLETE
    assert seen and set(seen) == {("timestamp_utc", "symbol")}            # 22 projected reads, never None
    assert len(seen) == len(C.bar_inputs())
    for name in CSV_FILES:                                                  # nothing price-like leaks
        text = (out / name).read_text()
        assert "987" not in text and "123.0" not in text


def test_access_guard_refuses_non_allowlisted_files(tmp_path):
    allowed = tmp_path / "data" / "a.parquet"
    other = tmp_path / "data" / "b.parquet"
    allowed.parent.mkdir()
    allowed.write_bytes(b"x"); other.write_bytes(b"y")
    with A.access_guard([allowed], [tmp_path / "data"]):
        open(allowed, "rb").close()
        with pytest.raises(DataAccessDenied):
            open(other, "rb")
        with pytest.raises(DataAccessDenied):
            open(tmp_path / "elsewhere.parquet", "wb")
    open(other, "rb").close()                                              # inactive outside the guard


# --- 5. paths, immutability, determinism ---------------------------------------------------------------------------
def test_symlinked_input_is_refused(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    target = root / C.BARS_TEMPLATE.format(symbol="SPY", year=2018)
    moved = tmp_path / "elsewhere.parquet"
    target.rename(moved)
    target.symlink_to(moved)
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["path_authorization"]


def test_traversal_rejected_and_repository_root_refused(tmp_path):
    with pytest.raises(Exception):
        A.canonical_path(tmp_path, "../etc/passwd")
    with pytest.raises(Exception):
        A.canonical_path(tmp_path, "/abs/path")
    res = run_synthetic_audit(REPO, tmp_path / "out")                       # real tree: refused, nothing read
    assert res.status == C.REFUSED and res.reasons == ["synthetic_root_invalid"]
    assert not (tmp_path / "out").exists()


def test_existing_output_is_never_overwritten(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    out = tmp_path / "out"
    out.mkdir()
    (out / "keep.txt").write_text("previous")
    res = run_synthetic_audit(root, out)
    assert res.status == C.REFUSED and res.reasons == ["output_exists"]
    assert os.listdir(out) == ["keep.txt"] and (out / "keep.txt").read_text() == "previous"


def test_second_run_refused_inputs_untouched_and_byte_deterministic(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI"), (release("2018-04-06"), "NFP")], bars)
    before = tree_hashes(root)
    r1, o1 = run(root, tmp_path, "o1")
    r2, o2 = run(root, tmp_path, "o2")
    again = run_synthetic_audit(root, o1)
    assert r1.status == r2.status == C.COMPLETE and again.reasons == ["output_exists"]
    assert tree_hashes(o1) == tree_hashes(o2)
    assert tree_hashes(root) == before
    assert not [p for p in tmp_path.iterdir() if ".partial-" in p.name]


def test_output_inside_original_inventory_refused(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    res = run_synthetic_audit(root, root / C.INVENTORY_RUN_DIR / "audit")
    assert res.status == C.REFUSED and res.reasons == ["output_inside_original_inventory"]


def test_manifest_records_identities(full, tmp_path):
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    res, out = run(root, tmp_path)
    m = json.loads((out / "manifest.json").read_text())
    assert m["label"] == "POST-INVENTORY DIAGNOSTIC" and m["mode"] == "synthetic" and m["authorization"] is None
    assert m["original_inventory"]["verdict"] == "NO GO"
    assert len(m["inputs"]) == 27 and set(m["outputs"]) == set(CSV_FILES)
    assert m["coverage_domain"]["start"] == "2016-01-01" and m["coverage_domain"]["end"] == "2026-09-30"
    assert all(hashlib.sha256((out / n).read_bytes()).hexdigest() == h for n, h in m["outputs"].items())
    assert m["parameters"]["allowed_bar_columns"] == ["timestamp_utc", "symbol"]
    assert set(m["code_fingerprint"]["diagnostic_code"]) == {"aggregate_sha256", "file_count", "files"}


# --- 6. real-mode authorization boundary (no data is read in any of these) ----------------------------------------
def test_real_mode_refused_without_authorization(tmp_path):
    res = run_real_audit(tmp_path / "out", None)
    assert res.status == C.REFUSED and res.reasons == ["authorization_missing"]


def test_inventory_authorization_cannot_authorize_the_audit(tmp_path):
    inv_auth = REPO / "config" / "m4_inventory_execution_authorization_v1.yaml"
    if not inv_auth.is_file():
        pytest.skip("inventory authorization not present in this checkout")
    res = run_real_audit(REPO / "data" / "reports" / "m4_timestamp_audit" / "never-created", inv_auth)
    assert res.status == C.REFUSED and res.reasons == ["authorization_schema"]
    assert not (REPO / "data" / "reports" / "m4_timestamp_audit" / "never-created").exists()


def test_authorization_outside_repository_refused(tmp_path):
    p = tmp_path / "auth.yaml"
    p.write_text(yaml.safe_dump({AUTH.AUTH_KEY: {}}))
    res = run_real_audit(tmp_path / "out", p)
    assert res.status == C.REFUSED and res.reasons == ["authorization_location"]


def _record(**over):
    rec = {"authorized": True, "audit_scope": C.AUDIT_SCOPE, "inventory_reference": dict(C.FROZEN_INVENTORY_REFERENCE),
           "permitted_columns": ["timestamp_utc", "symbol"], "diagnostic_code_sha256": "a" * 64,
           "diagnostic_test_sha256": "b" * 64, "data_root": ".",
           "third_party_versions": {k: "1.0" for k in ("numpy", "pandas", "pandas_market_calendars", "pyarrow",
                                                       "python", "yaml")},
           "output_dir": "data/reports/m4_timestamp_audit/v1/run-01",
           "expected_input_byte_sha256": {r: "c" * 64 for r in C.input_paths()},
           "approved_by": "owner", "approval_date": "2026-10-20", "expires_on": "2026-10-31", "statement": "s"}
    for name, key in (("manifest.json", "manifest_sha256"), ("calendar.csv", "calendar_sha256"),
                      ("bar_status.csv", "bar_status_sha256")):
        rec["expected_input_byte_sha256"][f"{C.INVENTORY_RUN_DIR}/{name}"] = C.FROZEN_INVENTORY_REFERENCE[key]
    rec.update(over)
    return rec


OUT = "data/reports/m4_timestamp_audit/v1/run-01"


@pytest.mark.parametrize("over,today,code", [
    ({}, "2026-11-01", "authorization_expired"),
    ({}, "2026-10-19", "authorization_not_yet_valid"),
    ({"authorized": False}, "2026-10-21", "authorization_not_granted"),
    ({"audit_scope": "m4-i1-outcome-free-inventory-real-v1"}, "2026-10-21", "authorization_scope"),
    ({"permitted_columns": ["timestamp_utc", "symbol", "close"]}, "2026-10-21", "column_scope"),
    ({"inventory_reference": dict(C.FROZEN_INVENTORY_REFERENCE, verdict="GO-ELIGIBLE")}, "2026-10-21",
     "inventory_reference_mismatch"),
    ({"output_dir": "data/reports/elsewhere"}, "2026-10-21", "output_dir_mismatch"),
    ({"data_root": "/"}, "2026-10-21", "data_root_mismatch"),
    ({"expected_input_byte_sha256": {}}, "2026-10-21", "input_identity_schema"),
])
def test_authorization_field_checks(over, today, code):
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(_record(**over), OUT, dt.date.fromisoformat(today))
    assert exc.value.code == code


def test_authorization_output_dir_must_stay_outside_run01():
    rec = _record(output_dir=C.INVENTORY_RUN_DIR + "/audit")
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(rec, C.INVENTORY_RUN_DIR + "/audit", dt.date(2026, 10, 21))
    assert exc.value.code == "output_dir_invalid"
    AUTH._check_record_fields(_record(), OUT, dt.date(2026, 10, 21))           # the valid shape passes


def test_inventory_run01_hash_cannot_be_rebound():
    exp = _record()["expected_input_byte_sha256"]
    exp[f"{C.INVENTORY_RUN_DIR}/calendar.csv"] = "d" * 64
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(_record(expected_input_byte_sha256=exp), OUT, dt.date(2026, 10, 21))
    assert exc.value.code == "inventory_reference_mismatch"


# --- 7. isolation from the frozen inventory --------------------------------------------------------------------------
def test_audit_is_outside_the_frozen_inventory_fingerprint():
    from src.research.predictive_value.inventory import provenance as INV
    from src.research.coverage_audit.provenance import diagnostic_files
    inv_files = INV.behavior_files(REPO)
    assert not [f for f in inv_files if "coverage_audit" in f or "timestamp_audit" in f]
    rec = INV.provenance_record(REPO, "config/m4_inventory_v1.yaml", "0" * 64)
    assert rec["behavior_code"]["aggregate_sha256"] == "be7090fd9e38bd196da5ed8b5527b2af82fa84fb698e6204479c9a394750fa22"
    assert rec["test_files"]["aggregate_sha256"] == "5f590ec0ed50b0d7c9f2a4ae1ca138ecaca175241e5aefd8f2434cbac5729a8e"
    diag = diagnostic_files(REPO)
    assert "src/data/market_exceptions.py" in diag and "scripts/run_m4_timestamp_audit.py" in diag
    assert not [f for f in diag if "predictive_value" in f]


def test_input_list_is_exactly_the_27_files():
    paths = C.input_paths()
    assert len(paths) == 27 and len(C.bar_inputs()) == 22
    assert set(paths) - set(C.bar_inputs()) == {C.REGISTRY_PATH, C.DESCRIPTOR_PATH, *C.inventory_inputs()}


def test_cli_requires_explicit_mode_and_runs_synthetic(full, tmp_path, capsys):
    import importlib.util
    spec = importlib.util.spec_from_file_location("cli", REPO / "scripts" / "run_m4_timestamp_audit.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    assert cli.main([]) == 2
    root, bars = full
    build(root, [(TAU, "CPI")], bars)
    assert cli.main(["synthetic", "--fixture-root", str(root), "--out", str(tmp_path / "cli-out")]) == 0
    assert cli.main(["real", "--out", str(tmp_path / "real-out")]) == 3


# --- 8. the real-mode gate end to end, in a throwaway git SANDBOX (synthetic data only) -----------------------
def _git(cwd, *args):
    import subprocess
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=True)


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    """A git repository outside the real one: copies of the diagnostic code, synthetic inputs at the canonical
    paths, a sandbox audit authorization committed. The frozen run-01 reference is rebound (in this test
    process only) to the sandbox's synthetic run-01 artifacts."""
    import shutil
    from src.research.coverage_audit import runner as R
    from src.research.coverage_audit.provenance import diagnostic_files, provenance_record, third_party_versions
    sb = tmp_path / "sandbox"
    for rel in diagnostic_files(REPO) + ["tests/test_m4_timestamp_audit.py"]:
        (sb / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, sb / rel)
    (sb / ".gitignore").write_text("/data/\n__pycache__/\n")
    build(sb, [(TAU, "CPI")], {s: day_minutes(DAY) for s in C.SYMBOLS})
    run_dir = sb / C.INVENTORY_RUN_DIR
    shas = {n: hashlib.sha256((run_dir / n).read_bytes()).hexdigest() for n in C.INVENTORY_FILES}
    monkeypatch.setitem(C.FROZEN_INVENTORY_REFERENCE, "manifest_sha256", shas["manifest.json"])
    monkeypatch.setitem(C.FROZEN_INVENTORY_REFERENCE, "calendar_sha256", shas["calendar.csv"])
    monkeypatch.setitem(C.FROZEN_INVENTORY_REFERENCE, "bar_status_sha256", shas["bar_status.csv"])
    monkeypatch.setitem(C.FROZEN_INVENTORY_REFERENCE, "estar_fingerprint", "f" * 64)
    _git(sb, "init", "-q")
    _git(sb, "config", "user.email", "sandbox@example.invalid")
    _git(sb, "config", "user.name", "sandbox")
    prov = provenance_record(sb)
    body = {"authorized": True, "audit_scope": C.AUDIT_SCOPE, "inventory_reference": dict(C.FROZEN_INVENTORY_REFERENCE),
            "permitted_columns": ["timestamp_utc", "symbol"],
            "diagnostic_code_sha256": prov["diagnostic_code"]["aggregate_sha256"],
            "diagnostic_test_sha256": prov["test_files"]["aggregate_sha256"],
            "third_party_versions": third_party_versions(), "data_root": ".", "output_dir": OUT,
            "expected_input_byte_sha256": {r: hashlib.sha256((sb / r).read_bytes()).hexdigest() for r in C.input_paths()},
            "approved_by": "sandbox", "approval_date": "2026-10-20", "expires_on": "2026-10-31",
            "statement": "sandbox gate test; synthetic data only"}
    (sb / "config" / "audit_auth.yaml").write_text(yaml.safe_dump({AUTH.AUTH_KEY: body}))
    _git(sb, "add", "-A")
    _git(sb, "commit", "-q", "-m", "sandbox")
    monkeypatch.setattr(R, "CODE_ROOT", sb)
    monkeypatch.setattr(AUTH, "_today", lambda: dt.date(2026, 10, 21))     # private clock seam (tests only)
    return sb


def test_real_gate_accepts_a_valid_sandbox_record_once(sandbox, monkeypatch):
    auth = sandbox / "config" / "audit_auth.yaml"
    res = run_real_audit(sandbox / OUT, auth)
    assert res.status == C.COMPLETE and res.published
    m = json.loads((sandbox / OUT / "manifest.json").read_text())
    assert m["mode"] == "real" and m["authorization"]["output_dir"] == OUT
    assert m["authorization"]["authorization_sha256"] == hashlib.sha256(auth.read_bytes()).hexdigest()
    again = run_real_audit(sandbox / OUT, auth)
    assert again.status == C.REFUSED and again.reasons == ["output_exists"]
    other = run_real_audit(sandbox / "data/reports/m4_timestamp_audit/v1/run-02", auth)
    assert other.status == C.REFUSED and other.reasons == ["output_dir_mismatch"]
    monkeypatch.setattr(AUTH, "_today", lambda: dt.date(2026, 11, 1))
    late = run_real_audit(sandbox / "data/reports/x", auth)
    assert late.status == C.REFUSED


def test_real_gate_refuses_modified_diagnostic_code(sandbox):
    f = sandbox / "src/research/coverage_audit/analysis.py"
    f.write_text(f.read_text() + "\n# drift\n")
    res = run_real_audit(sandbox / OUT, sandbox / "config" / "audit_auth.yaml")
    assert res.status == C.REFUSED and res.reasons == ["uncommitted_source"]
    assert not (sandbox / OUT).exists()


def test_real_gate_stops_on_changed_input_bytes(sandbox):
    p = sandbox / C.BARS_TEMPLATE.format(symbol="QQQ", year=2016)
    pq.write_table(bar_table([release("2016-06-01")], "QQQ"), p)
    res = run_real_audit(sandbox / OUT, sandbox / "config" / "audit_auth.yaml")
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["input_identity_mismatch"]
    assert sorted(os.listdir(sandbox / OUT)) == ["manifest.json"]


# =====================================================================================================
# REGRESSION TESTS FOR THE INDEPENDENT-REVIEW BLOCKERS (M4-I2-C2 targeted corrections)
# =====================================================================================================
def daily(out, symbol="SPY"):
    return [r for r in read_csv(out, "daily_coverage.csv") if r["symbol"] == symbol]


def by_date(out, symbol="SPY"):
    return {r["ny_date"]: r for r in daily(out, symbol)}


def mins(date, *hhmm_list):
    d = dt.date.fromisoformat(date)
    return [ns_of(dt.datetime.combine(d, dt.time(h, m), tzinfo=NY)) for h, m in hhmm_list]


BANDS = ("n_overnight", "n_premarket", "n_session_regular", "n_clock_regular_outside_session", "n_1600_2000", "n_late")
WEEK = ("2018-03-12", "2018-03-15")                          # Mon..Thu: four scheduled NYSE sessions


# --- Blocker 1: coverage denominators come from the DECLARED domain ---------------------------------------
def test_b1a_four_sessions_bars_on_one_day(tmp_path):
    root = tmp_path / "fx"
    build(root, [(TAU, "CPI")], {s: day_minutes(DAY) for s in C.SYMBOLS}, coverage=WEEK)
    res, out = run(root, tmp_path)
    rows = by_date(out)
    assert res.status == C.COMPLETE and sorted(rows) == ["2018-03-12", "2018-03-13", "2018-03-14", "2018-03-15"]
    assert [rows[d]["n_bars"] for d in sorted(rows)] == ["0", "0", "960", "0"]
    assert all(r["nyse_session"] == "true" for r in rows.values())
    f = [r for r in read_csv(out, "file_inventory.csv") if r["path"].endswith("SPY/1min/raw/2018.parquet")][0]
    assert (f["n_nyse_sessions"], f["n_sessions_with_bars"]) == ("4", "1")


def test_b1b_four_sessions_zero_bars(tmp_path):
    root = tmp_path / "fx"
    build(root, [(TAU, "CPI")], {}, coverage=WEEK)
    res, out = run(root, tmp_path)
    for s in C.SYMBOLS:
        rows = daily(out, s)
        assert len(rows) == 4 and all(r["n_bars"] == "0" and r["n_session_regular_expected"] == "390" for r in rows)
    assert win(out)[0]["n_missing"] == "66"
    prof = [r for r in read_csv(out, "session_minute_profile.csv") if r["symbol"] == "QQQ"]
    assert prof and all(r["n_sessions"] == "4" and r["n_sessions_with_bar"] == "0" for r in prof)


def test_b1c_one_symbol_completely_empty(tmp_path):
    root = tmp_path / "fx"
    spy = [v for d in ("2018-03-12", "2018-03-13", "2018-03-14", "2018-03-15") for v in day_minutes(d)]
    build(root, [(TAU, "CPI")], {"SPY": spy}, coverage=WEEK)
    res, out = run(root, tmp_path)
    assert len(daily(out, "SPY")) == len(daily(out, "QQQ")) == 4
    assert all(r["n_bars"] == "0" for r in daily(out, "QQQ"))


def test_b1d_empty_first_and_last_sessions_stay_in_denominator(tmp_path):
    root = tmp_path / "fx"
    bars = {s: day_minutes("2018-03-13") + day_minutes("2018-03-14") for s in C.SYMBOLS}
    build(root, [(TAU, "CPI")], bars, coverage=WEEK)
    res, out = run(root, tmp_path)
    rows = by_date(out)
    assert sorted(rows) == ["2018-03-12", "2018-03-13", "2018-03-14", "2018-03-15"]
    assert rows["2018-03-12"]["n_bars"] == rows["2018-03-15"]["n_bars"] == "0"


def test_b1e_partial_final_year_respects_declared_coverage_and_cutoff(tmp_path):
    root = tmp_path / "fx"
    days = ("2026-09-28", "2026-09-29", "2026-09-30", "2026-10-01", "2026-10-02")
    bars = {s: [v for d in days for v in day_minutes(d)] for s in C.SYMBOLS}
    build(root, [(release("2026-09-29"), "CPI")], bars, coverage=("2026-09-28", "2026-10-02"),
          research_end="2026-09-30")
    res, out = run(root, tmp_path)
    assert res.status == C.COMPLETE
    assert sorted(by_date(out)) == ["2026-09-28", "2026-09-29", "2026-09-30"]          # cutoff, not data end
    ood = [r for r in read_csv(out, "out_of_domain_dates.csv") if r["symbol"] == "SPY"]
    assert [(r["ny_date"], r["position"], r["n_aligned"]) for r in ood] == \
        [("2026-10-01", "after_domain", "960"), ("2026-10-02", "after_domain", "960")]
    m = json.loads((out / "manifest.json").read_text())["coverage_domain"]
    assert (m["start"], m["end"], m["declared_end"], m["nyse_sessions"]) == ("2026-09-28", "2026-09-30", "2026-10-02", 3)
    prof = {r["n_sessions"] for r in read_csv(out, "session_minute_profile.csv")}
    assert prof == {"3"}


def test_b1f_failed_fetch_month_sessions_are_kept(tmp_path):
    root = tmp_path / "fx"
    may = ("2018-05-01", "2018-05-31")
    build(root, [(release("2018-05-10"), "CPI")], {s: day_minutes("2018-05-10") for s in C.SYMBOLS}, coverage=may,
          failed_windows=["2018-05-01..2018-05-31"])
    res, out = run(root, tmp_path)
    expected = [d.isoformat() for d in nyse_session_dates(*may)]
    assert len(expected) == 22 and sorted(by_date(out, "QQQ")) == expected
    assert sum(r["n_bars"] != "0" for r in daily(out, "QQQ")) == 1


@pytest.mark.parametrize("edit,code", [
    (lambda d: d["benchmark"].pop("evaluation_end"), "coverage_domain_undefined"),
    (lambda d: d.pop("benchmark"), "coverage_domain_undefined"),
    (lambda d: d["symbols"]["SPY"]["years"]["2018"].__setitem__("expected_sessions", 3), "coverage_domain_inconsistent"),
    (lambda d: d["symbols"]["QQQ"]["years"]["2018"]["artifacts"]["normalized"].__setitem__("file_sha256", "0" * 64),
     "descriptor_artifact_mismatch"),
    (lambda d: d["source"].__setitem__("feed", "iex"), "descriptor_source_mismatch"),
])
def test_b1_undefined_or_inconsistent_domain_stops(tmp_path, edit, code):
    root = tmp_path / "fx"
    build(root, [(TAU, "CPI")], {s: day_minutes(DAY) for s in C.SYMBOLS}, coverage=WEEK, descriptor_edit=edit)
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == [code]


def test_b1_calendar_outside_declared_domain_stops(tmp_path):
    root = tmp_path / "fx"
    build(root, [(release("2018-04-11"), "CPI")], {s: day_minutes(DAY) for s in C.SYMBOLS}, coverage=WEEK)
    res, _ = run(root, tmp_path)
    assert res.status == C.STOP_INTEGRITY and res.reasons == ["calendar_outside_coverage_domain"]


# --- Blocker 2: anomalies keep their ACTUAL New York date ----------------------------------------------------
JAN = ("2018-01-02", "2018-01-05")
HALF = 30_000_000_000


def test_b2a_misaligned_jan2_first_aligned_jan3(tmp_path):
    root = tmp_path / "fx"
    bars = {s: day_minutes("2018-01-03") for s in C.SYMBOLS}
    bars["SPY"] = bars["SPY"] + [mins("2018-01-02", (10, 0))[0] + HALF]
    build(root, [(release("2018-01-04"), "NFP")], bars, coverage=JAN)
    res, out = run(root, tmp_path)
    rows = by_date(out)
    assert rows["2018-01-02"]["n_misaligned_timestamps"] == "1" and rows["2018-01-02"]["n_bars"] == "0"
    assert rows["2018-01-03"]["n_misaligned_timestamps"] == "0"


def test_b2b_misaligned_before_first_expected_session(tmp_path):
    root = tmp_path / "fx"
    bars = {s: day_minutes("2018-01-03") for s in C.SYMBOLS}
    bars["SPY"] = bars["SPY"] + [mins("2017-12-29", (10, 0))[0] + HALF]
    build(root, [(release("2018-01-04"), "NFP")], bars, coverage=JAN)
    res, out = run(root, tmp_path)
    assert all(r["n_misaligned_timestamps"] == "0" for r in daily(out))
    ood = read_csv(out, "out_of_domain_dates.csv")
    assert [(r["symbol"], r["ny_date"], r["position"], r["n_misaligned"], r["n_aligned"]) for r in ood] == \
        [("SPY", "2017-12-29", "before_domain", "1", "0")]


def test_b2c_misaligned_after_last_expected_session(tmp_path):
    root = tmp_path / "fx"
    bars = {s: day_minutes("2018-01-03") for s in C.SYMBOLS}
    bars["SPY"] = bars["SPY"] + [mins("2018-01-08", (10, 0))[0] + HALF]
    build(root, [(release("2018-01-04"), "NFP")], bars, coverage=JAN)
    res, out = run(root, tmp_path)
    assert all(r["n_misaligned_timestamps"] == "0" for r in daily(out))
    ood = read_csv(out, "out_of_domain_dates.csv")
    assert [(r["ny_date"], r["position"], r["n_misaligned"]) for r in ood] == [("2018-01-08", "after_domain", "1")]


def test_b2d_only_misaligned_records(tmp_path):
    root = tmp_path / "fx"
    bars = {"SPY": [mins("2018-01-03", (8, 0))[0] + HALF], "QQQ": []}
    build(root, [(release("2018-01-04"), "NFP")], bars, coverage=JAN)
    res, out = run(root, tmp_path)
    rows = by_date(out)
    assert len(rows) == 4 and rows["2018-01-03"]["n_misaligned_timestamps"] == "1"
    assert sum(int(r["n_bars"]) for r in rows.values()) == 0
    f = [r for r in read_csv(out, "file_inventory.csv") if r["path"].endswith("SPY/1min/raw/2018.parquet")][0]
    assert f["n_misaligned_timestamps"] == "1"


def test_b2e_dst_transition_dates_are_preserved(tmp_path):
    """2018-03-11 spring-forward. 04:59:30Z is 23:59:30 EST on Sat 03-10; 03:59:30Z (next day) is
    23:59:30 EDT on Sun 03-11: the UTC date and the New York date differ, and the NY date wins."""
    root = tmp_path / "fx"
    a = ns_of(dt.datetime(2018, 3, 11, 4, 59, 30, tzinfo=UTC))
    b = ns_of(dt.datetime(2018, 3, 12, 3, 59, 30, tzinfo=UTC))
    bars = {"SPY": day_minutes("2018-03-12") + [a, b], "QQQ": day_minutes("2018-03-12")}
    build(root, [(release("2018-03-13"), "CPI")], bars, coverage=("2018-03-09", "2018-03-13"))
    res, out = run(root, tmp_path)
    rows = by_date(out)
    assert rows["2018-03-10"]["n_misaligned_timestamps"] == "1" and rows["2018-03-10"]["nyse_session"] == "false"
    assert rows["2018-03-11"]["n_misaligned_timestamps"] == "1" and rows["2018-03-11"]["utc_offset_minutes"] == "-240"
    assert rows["2018-03-12"]["n_misaligned_timestamps"] == "0"


def test_b2_duplicates_outside_domain_keep_their_date(tmp_path):
    root = tmp_path / "fx"
    dup = mins("2018-01-08", (10, 0))[0]
    bars = {"SPY": day_minutes("2018-01-03") + [dup, dup], "QQQ": day_minutes("2018-01-03")}
    build(root, [(release("2018-01-04"), "NFP")], bars, coverage=JAN)
    res, out = run(root, tmp_path)
    ood = read_csv(out, "out_of_domain_dates.csv")
    assert [(r["ny_date"], r["n_aligned"], r["n_duplicate_extra"]) for r in ood] == [("2018-01-08", "1", "1")]


# --- Blocker 3: regular-session counts follow the official NYSE schedule ------------------------------------------
JULY = ("2018-07-02", "2018-07-08")                         # 07-03 early close, 07-04 holiday, 07-07/08 weekend


def _july(tmp_path, registry_entries=()):
    root = tmp_path / "fx"
    spy = (day_minutes("2018-07-02", (9, 30), (16, 0)) + day_minutes("2018-07-03", (9, 30), (16, 0))
           + mins("2018-07-04", (10, 0)) + mins("2018-07-05", (9, 29), (9, 30), (15, 59), (16, 0))
           + day_minutes("2018-07-07", (10, 0), (10, 5)))
    build(root, [(release("2018-07-06"), "NFP")], {"SPY": spy, "QQQ": []}, coverage=JULY,
          registry_entries=registry_entries)
    res, out = run(root, tmp_path)
    assert res.status == C.COMPLETE
    return by_date(out), out


def test_b3a_holiday_bar_is_out_of_session_not_regular(tmp_path):
    r = _july(tmp_path)[0]["2018-07-04"]
    assert (r["nyse_session"], r["n_session_regular"], r["n_session_regular_expected"]) == ("false", "0", "0")
    assert (r["n_clock_regular_outside_session"], r["n_bars"]) == ("1", "1")
    assert r["session_open_bar"] == "" and r["session_last_bar"] == ""


def test_b3b_normal_full_session(tmp_path):
    r = _july(tmp_path)[0]["2018-07-02"]
    assert (r["n_session_regular"], r["n_session_regular_expected"], r["session_open_bar"], r["session_last_bar"]) == \
        ("390", "390", "true", "true")
    assert (r["n_clock_regular_outside_session"], r["early_close"]) == ("0", "false")


def test_b3c_early_close_has_210_expected_minutes(tmp_path):
    r = _july(tmp_path)[0]["2018-07-03"]
    assert (r["early_close"], r["n_session_regular"], r["n_session_regular_expected"]) == ("true", "210", "210")
    assert (r["n_clock_regular_outside_session"], r["session_last_bar"]) == ("180", "true")


def test_b3d_weekend_bars_are_preserved_out_of_session(tmp_path):
    rows, _ = _july(tmp_path)
    r = rows["2018-07-07"]
    assert (r["nyse_session"], r["n_session_regular"], r["n_session_regular_expected"]) == ("false", "0", "0")
    assert r["n_clock_regular_outside_session"] == "5"
    assert "2018-07-08" not in rows                         # empty non-session date: no row, nothing invented


def test_b3e_session_boundary_timestamps(tmp_path):
    r = _july(tmp_path)[0]["2018-07-05"]
    assert (r["n_premarket"], r["n_session_regular"], r["n_1600_2000"], r["n_bars"]) == ("1", "2", "1", "4")
    assert (r["session_open_bar"], r["session_last_bar"]) == ("true", "true")


def test_b3f_registered_exception_is_an_annotation_only(tmp_path):
    entry = {"id": "fx-gap-0705", "classification": "provider_gap", "status": "observed", "symbols": ["SPY"],
             "provider": "alpaca", "feed": "sip", "date": "2018-07-05", "timezone": "America/New_York",
             "start_local": "10:00", "end_local": "10:30", "start_utc": "2018-07-05T14:00:00Z",
             "end_utc": "2018-07-05T14:30:00Z", "retry_appropriate": False, "invalidates_event_window": True,
             "evidence": "synthetic", "source": "test"}
    r = _july(tmp_path, [entry])[0]["2018-07-05"]
    assert r["registry_ids"] == "fx-gap-0705" and r["n_session_regular_expected"] == "390"


def test_b3_bands_are_exclusive_and_sum_to_n_bars(tmp_path):
    rows, out = _july(tmp_path)
    for r in list(rows.values()) + daily(out, "QQQ"):
        assert sum(int(r[b]) for b in BANDS) == int(r["n_bars"]), r["ny_date"]
        if r["nyse_session"] == "false":
            assert r["n_session_regular"] == r["n_session_regular_expected"] == "0"


# --- Blocker 4A: approval fields are validated on the actual YAML value ---------------------------------------
GOOD_DAY = dt.date(2026, 10, 21)


@pytest.mark.parametrize("field", ["approved_by", "statement"])
@pytest.mark.parametrize("value", [None, "", "   ", "\t\n", True, False, 123, 0, 1.5, [], ["x"], {}, {"a": "b"}])
def test_b4a_invalid_free_text_values_rejected(field, value):
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(_record(**{field: value}), OUT, GOOD_DAY)
    assert exc.value.code == "authorization_schema"


def test_b4a_yaml_null_is_rejected_after_real_parsing():
    text = yaml.safe_dump({AUTH.AUTH_KEY: dict(_record(), approved_by=None, statement=None)})
    rec = AUTH.parse_record(text.encode())
    assert rec["approved_by"] is None
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(rec, OUT, GOOD_DAY)
    assert exc.value.code == "authorization_schema"


def test_b4a_legitimate_strings_and_dates_accepted():
    AUTH._check_record_fields(_record(approved_by="handybald (project owner)", statement="One timestamp audit."),
                              OUT, GOOD_DAY)
    AUTH._check_record_fields(_record(approval_date=dt.date(2026, 10, 20), expires_on=dt.date(2026, 10, 31)),
                              OUT, GOOD_DAY)


@pytest.mark.parametrize("over,code", [
    ({"approval_date": True}, "authorization_schema"),
    ({"approval_date": 20261020}, "authorization_schema"),
    ({"expires_on": dt.datetime(2026, 10, 31, 12)}, "authorization_schema"),
    ({"expires_on": None}, "authorization_schema"),
    ({"diagnostic_code_sha256": None}, "authorization_schema"),
    ({"diagnostic_test_sha256": 7}, "authorization_schema"),
    ({"output_dir": None}, "output_dir_invalid"),
    ({"data_root": None}, "data_root_mismatch"),
    ({"audit_scope": None}, "authorization_scope"),
    ({"permitted_columns": ("timestamp_utc", "symbol")}, "column_scope"),
    ({"third_party_versions": {"numpy": "2.0.2"}}, "dependency_mismatch"),
    ({"third_party_versions": {k: None for k in ("numpy", "pandas", "pandas_market_calendars", "pyarrow",
                                                 "python", "yaml")}}, "dependency_mismatch"),
])
def test_b4a_other_required_fields_are_type_checked(over, code):
    with pytest.raises(AuditRefused) as exc:
        AUTH._check_record_fields(_record(**over), OUT, GOOD_DAY)
    assert exc.value.code == code


# --- Blocker 4B: no caller-controlled date in any public real-mode interface ---------------------------------------
def test_b4b_public_real_mode_api_has_no_date_parameter():
    import inspect
    from src.research.coverage_audit import run_real_audit as public
    assert list(inspect.signature(public).parameters) == ["out_dir", "authorization_path"]
    assert list(inspect.signature(AUTH.authorize_real).parameters) == ["auth_path", "out_dir", "repo_root"]
    with pytest.raises(TypeError):
        public(Path("/nonexistent/out"), None, today=dt.date(2026, 10, 21))
    with pytest.raises(TypeError):
        AUTH.authorize_real(None, Path("/nonexistent/out"), REPO, dt.date(2026, 10, 21))


def test_b4b_validity_clock_is_the_new_york_system_date():
    before = dt.datetime.now(NY).date()
    assert AUTH._today() in (before, before + dt.timedelta(days=1))


@pytest.mark.parametrize("today,status,reasons", [
    (dt.date(2026, 11, 1), C.REFUSED, ["authorization_expired"]),
    (dt.date(2026, 10, 19), C.REFUSED, ["authorization_not_yet_valid"]),
    (dt.date(2026, 10, 31), C.COMPLETE, []),                       # last valid day
])
def test_b4b_expiry_enforced_programmatically(sandbox, monkeypatch, today, status, reasons):
    monkeypatch.setattr(AUTH, "_today", lambda: today)
    res = run_real_audit(sandbox / OUT, sandbox / "config" / "audit_auth.yaml")
    assert (res.status, res.reasons) == (status, reasons)


@pytest.mark.parametrize("today,code", [(dt.date(2026, 11, 1), 3), (dt.date(2026, 10, 19), 3), (dt.date(2026, 10, 21), 0)])
def test_b4b_cli_applies_the_same_validation(sandbox, monkeypatch, today, code):
    import importlib.util
    spec = importlib.util.spec_from_file_location("cli_b4b", REPO / "scripts" / "run_m4_timestamp_audit.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    monkeypatch.setattr(AUTH, "_today", lambda: today)
    assert cli.main(["real", "--authorization", str(sandbox / "config" / "audit_auth.yaml"),
                     "--out", str(sandbox / OUT)]) == code
