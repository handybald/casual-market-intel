"""Strict loader for config/m4_inventory_v1.yaml, validated against the frozen constants.

The file is read as bytes (its SHA-256 is the configuration identity bound into manifests, E* and
authorizations), parsed, and compared type-exactly with `frozen.py`. Any difference raises
`ExecutionRefused("configuration_mismatch")` before a single input row is read.

Profiles: "real" additionally requires the registry content hash to equal the frozen value;
"synthetic" accepts a fixture registry hash (the only operational parameter).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Tuple

import yaml

from . import frozen as F
from .errors import ExecutionRefused

PROFILES = ("real", "synthetic")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def parse_utc_instant(text: str) -> dt.datetime:
    """'YYYY-MM-DDTHH:MM:SSZ' or an explicit offset -> aware UTC datetime (Python 3.9 safe)."""
    s = str(text)
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    value = dt.datetime.fromisoformat(s)
    if value.tzinfo is None:
        raise ValueError("timestamp without timezone")
    return value.astimezone(dt.timezone.utc)


@dataclass(frozen=True)
class Thresholds:
    n_min_train: int
    min_fold1_train: int
    min_val_block: int
    n_folds: int
    min_n_eval: int


@dataclass(frozen=True)
class InventoryConfig:
    profile: str
    source_label: str                       # canonical relative path label
    source_sha256: str                      # SHA-256 of the exact YAML bytes
    raw: Mapping[str, Any]
    families: Tuple[str, ...]
    group_of: Mapping[str, str]
    groups: Tuple[str, ...]
    symbols: Tuple[str, ...]
    primary_symbol: str
    window_first: int
    window_last: int
    research_end: dt.date
    evaluation_start: dt.datetime
    ny_timezone: str
    max_decision_age_minutes: int
    horizon_minutes: int
    usable_event_status: str
    usable_surprise_std_status: str
    thresholds: Thresholds
    event_table: str
    bars_template: str
    bar_years: Tuple[int, ...]
    exception_registry: str
    research_config: str
    registry_content_sha256: str
    provider: str
    feed: str

    @property
    def window_length(self) -> int:
        return self.window_last - self.window_first + 1

    @property
    def target_completion_minutes(self) -> int:
        return self.max_decision_age_minutes + self.horizon_minutes

    def bar_path(self, symbol: str, year: int) -> str:
        return self.bars_template.format(symbol=symbol, year=year)

    def input_paths(self) -> Tuple[str, ...]:
        rels = [self.event_table, self.exception_registry, self.research_config]
        rels += [self.bar_path(s, y) for s in self.symbols for y in self.bar_years]
        return tuple(sorted(rels))


def _refuse(what: str) -> None:
    raise ExecutionRefused("configuration_mismatch", what)


def validate_against_frozen(raw: Any, profile: str) -> None:
    if profile not in PROFILES:
        _refuse(f"unknown profile {profile!r}")
    if not isinstance(raw, Mapping):
        _refuse("configuration must be a mapping")
    keys = set(raw)
    if keys != set(F.CONFIG_TOP_KEYS):
        _refuse(f"keys differ from the frozen schema: missing={sorted(F.CONFIG_TOP_KEYS - keys)} "
                f"unexpected={sorted(keys - F.CONFIG_TOP_KEYS)}")
    for key, value in F.ENFORCED_CONSTANTS.items():
        if F.canonical(raw[key]) != F.canonical(value):
            _refuse(f"enforced constant '{key}' differs from the frozen / finalized value")
    checks = (("inputs", F.FROZEN_INPUTS), ("market", F.FROZEN_MARKET), ("protocol", F.PROTOCOL),
              ("problem_definition", F.PROBLEM_DEFINITION), ("inventory_version", F.INVENTORY_VERSION))
    for key, value in checks:
        if F.canonical(raw[key]) != F.canonical(value):
            _refuse(f"frozen field '{key}' differs from the frozen contract")
    hashes = raw["frozen_hashes"]
    if not isinstance(hashes, Mapping) or set(hashes) != set(F.FROZEN_DATA_IDENTITY):
        _refuse("frozen_hashes keys differ from the frozen schema")
    for key in ("event_table_content_sha256", "market_dataset_fingerprint"):
        if hashes[key] != F.FROZEN_DATA_IDENTITY[key]:
            _refuse(f"frozen data identity '{key}' differs")
    reg = hashes["registry_content_sha256"]
    if profile == "real" and reg != F.FROZEN_DATA_IDENTITY["registry_content_sha256"]:
        _refuse("registry_content_sha256 differs from the frozen registry identity")
    if not isinstance(reg, str) or not _SHA256.match(reg):
        _refuse("registry_content_sha256 is not a SHA-256 hex digest")


def _build(raw: Mapping[str, Any], profile: str, label: str, sha: str) -> InventoryConfig:
    """Built from the FROZEN constants (validated equal to `raw`), so canonical orders -- notably the
    group order CPI < NFP -- never depend on YAML mapping order. `raw` is kept only for identity."""
    th, inp, win = F.INVENTORY_THRESHOLDS["thresholds"], F.FROZEN_INPUTS, F.FROZEN_SCIENTIFIC["window_minutes"]
    groups = F.FROZEN_SCIENTIFIC["groups"]
    group_of = {f: str(g) for g, members in groups.items() for f in members}
    fs = F.FROZEN_SCIENTIFIC
    raw = dict(raw)
    return InventoryConfig(
        profile=profile, source_label=label, source_sha256=sha, raw=raw,
        families=tuple(fs["families"]), group_of=group_of, groups=tuple(str(g) for g in groups),
        symbols=tuple(fs["symbols"]), primary_symbol=str(fs["primary_symbol"]),
        window_first=int(win["first"]), window_last=int(win["last"]),
        research_end=dt.date.fromisoformat(str(fs["research_end"])),
        evaluation_start=parse_utc_instant(fs["evaluation_start_utc"]), ny_timezone=str(fs["ny_timezone"]),
        max_decision_age_minutes=int(fs["max_decision_age_minutes"]), horizon_minutes=int(fs["horizon_minutes"]),
        usable_event_status=str(fs["usable_event_status"]),
        usable_surprise_std_status=str(fs["usable_surprise_std_status"]),
        thresholds=Thresholds(**{k: int(v) for k, v in th.items()}),
        event_table=str(inp["event_table"]), bars_template=str(inp["bars_template"]),
        bar_years=tuple(int(y) for y in inp["bar_years"]), exception_registry=str(inp["exception_registry"]),
        research_config=str(inp["research_config"]),
        registry_content_sha256=str(raw["frozen_hashes"]["registry_content_sha256"]),
        provider=str(F.FROZEN_MARKET["provider"]), feed=str(F.FROZEN_MARKET["feed"]))


def load_config(path, profile: str, label: str = F.CANONICAL_CONFIG_PATH) -> InventoryConfig:
    """Read bytes -> SHA-256 -> parse -> validate against the frozen constants -> build."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        raise ExecutionRefused("configuration_unreadable", label) from None
    try:
        raw = yaml.safe_load(data.decode("utf-8"))
    except (yaml.YAMLError, UnicodeDecodeError):
        raise ExecutionRefused("configuration_malformed", label) from None
    validate_against_frozen(raw, profile)
    return _build(raw, profile, label, hashlib.sha256(data).hexdigest())
