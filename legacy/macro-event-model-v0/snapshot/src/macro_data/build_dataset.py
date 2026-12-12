from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from .features import calculate_market_features, compute_surprise
from .quality import summarize_quality, validate_event_frame


def build_dataset(
    events_path: Path,
    market_path: Path,
    output_path: Path,
    quality_report_path: Path,
) -> tuple[pd.DataFrame, dict]:
    events = pd.read_parquet(events_path)
    validation_issues = validate_event_frame(events)
    if any(issue.startswith("missing_columns") for issue in validation_issues):
        raise ValueError("; ".join(validation_issues))
    market = pd.read_parquet(market_path)
    market["symbol"] = market["symbol"].str.upper()
    symbols = sorted(market["symbol"].dropna().unique())

    output_rows: list[dict] = []
    for event in events.to_dict(orient="records"):
        row = dict(event)
        issues: list[str] = []
        if pd.isna(row.get("consensus")):
            row["consensus"] = None
            issues.append("missing_consensus")
        if pd.isna(row.get("actual")):
            row["actual"] = None
            issues.append("missing_actual")
        unit = None if pd.isna(row.get("unit")) else row.get("unit")
        row.update(compute_surprise(row.get("actual"), row.get("consensus"), unit))

        market_sources: set[str] = set()
        for symbol in symbols:
            symbol_bars = market.loc[market["symbol"] == symbol]
            feature_values, feature_issues = calculate_market_features(
                symbol_bars, row["release_timestamp_utc"]
            )
            prefix = symbol.lower()
            row.update({f"{prefix}_{name}": value for name, value in feature_values.items()})
            issues.extend(f"{prefix}:{issue}" for issue in feature_issues)
            market_sources.update(symbol_bars["source"].dropna().astype(str).unique())

        row["event_source"] = row.pop("source", None)
        row["market_source"] = ",".join(sorted(market_sources)) or None
        row["data_quality_status"] = ";".join(sorted(set(issues))) if issues else "ok"
        row["data_quality_usable_core"] = bool(
            row.get("actual") is not None
            and row.get("consensus") is not None
            and all(row.get(f"{symbol.lower()}_return_5m") is not None for symbol in symbols)
        )
        output_rows.append(row)

    result = pd.DataFrame(output_rows).sort_values(
        ["release_timestamp_utc", "event_name"], ignore_index=True
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.to_parquet(output_path, index=False)

    summary = asdict(
        summarize_quality(
            result["data_quality_status"], result["data_quality_usable_core"]
        )
    )
    summary["input_validation_issues"] = validation_issues
    summary["events_with_consensus"] = int(result["consensus"].notna().sum())
    summary["output_path"] = str(output_path)
    quality_report_path.parent.mkdir(parents=True, exist_ok=True)
    quality_report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return result, summary
