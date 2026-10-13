"""Enforced constants of the M4-I1 inventory (m4-methodology-protocol-v1, §2.3, §4.3, §5, §17).

Two categories, both enforced identically (the YAML must reproduce them type-exactly, checked
before any input row is read), but with DIFFERENT provenance (contract amendment 01 §E):

* FROZEN_SCIENTIFIC -- fixed by the frozen problem definition / frozen protocol rules: window
  b(-31)..b(34) (derived from the frozen Q/U/M(a) features, ages and horizon, §2.3), ages, horizon,
  families and groups, symbols and their roles, research end and evaluation start, timezone, and
  the frozen M2 usability statuses.
* INVENTORY_THRESHOLDS -- PROPOSED in the protocol (§5.1, §5.3, §17.2 O) and FINALIZED for the
  inventory by contract amendment 01 (APPROVED 2026-10-13): 24 training observations,
  12 first-fold training observations, 2 per validation block, K = 4 inner folds, n_eval >= 24.
  They are not claimed to have been frozen by the protocol tag.

The only operational parameter is the registry identity of a synthetic fixture (synthetic profile);
in the real profile it must equal the frozen registry identity.
"""
from __future__ import annotations

import json
from typing import Any, Dict

PROTOCOL = {"tag": "m4-methodology-protocol-v1", "commit": "f7731b0f4453a01ca67b5f243de4cd07ae69a94e"}
PROBLEM_DEFINITION = {"tag": "m4-problem-definition-v1", "commit": "e4974bec8ab798dd4d79c11ebf100c2df86a8766"}
AMENDMENT_PATH = "docs/research/m4_inventory_contract_amendment_01.md"
PROTOCOL_DOC = "docs/research/m4_methodology_protocol_v1.md"
PROBLEM_DEFINITION_DOC = "docs/research/m4_research_problem_definition.md"
CANONICAL_CONFIG_PATH = "config/m4_inventory_v1.yaml"
INVENTORY_VERSION = 1

# FROZEN SCIENTIFIC CONSTANTS ------------------------------------------------------------------
FROZEN_SCIENTIFIC: Dict[str, Any] = {
    "window_minutes": {"first": -31, "last": 34},     # b(-31) .. b(34)  (§2.3, §17.2 D)
    "window_bar_count": 66,
    "decision_ages_minutes": [1, 5, 15, 30],          # PD frozen ages
    "horizon_minutes": 5,                             # future five-minute simple return
    "max_decision_age_minutes": 30,                   # target completion tau + a + 5, a <= 30
    "families": ["CPI_MOM", "CORE_CPI_MOM", "NFP"],
    "groups": {"CPI": ["CPI_MOM", "CORE_CPI_MOM"], "NFP": ["NFP"]},
    "symbols": ["SPY", "QQQ"],
    "primary_symbol": "SPY",
    "secondary_symbol": "QQQ",
    "research_end": "2026-09-30",
    "evaluation_start_utc": "2023-01-01T05:00:00Z",   # 2023-01-01 00:00 America/New_York
    "ny_timezone": "America/New_York",
    "usable_event_status": "usable",
    "usable_surprise_std_status": "ok",
}

# PROPOSED IN THE PROTOCOL, FINALIZED BY AMENDMENT 01 (APPROVED 2026-10-13) -----------------------
INVENTORY_THRESHOLDS: Dict[str, Any] = {
    "thresholds": {"n_min_train": 24, "min_fold1_train": 12, "min_val_block": 2, "n_folds": 4, "min_n_eval": 24},
}

# FROZEN INPUT CONTRACT (§17.1 A) ---------------------------------------------------------------
FROZEN_INPUTS: Dict[str, Any] = {
    "event_table": "data/processed/event_response/event_response_v2.parquet",
    "bars_template": "data/interim/alpaca/sip/{symbol}/1min/raw/{year}.parquet",
    "bar_years": [2016, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026],
    "exception_registry": "config/market_exceptions.yaml",
    "research_config": "config/event_research.yaml",
}
FROZEN_MARKET = {"provider": "alpaca", "feed": "sip"}
FROZEN_DATA_IDENTITY = {
    "registry_content_sha256": "12ec83cfca55cf5ea9558d3db2fb903edb2e837e5c6a05207f508c415458df01",
    "event_table_content_sha256": "a6f83a05be0699032dba64e1d712d8d5d6f132dcdf154db8e890fd571c049986",
    "market_dataset_fingerprint": "sha256:b4c6573e873774053183ecbe9a8a981431926795b8bcaaa9b6c440e7b654b1d7",
}

# The ONLY operational parameter: the registry identity of a synthetic fixture (synthetic profile).
OPERATIONAL_KEYS = ("frozen_hashes.registry_content_sha256 (synthetic profile only)",)

ENFORCED_CONSTANTS: Dict[str, Any] = dict(FROZEN_SCIENTIFIC, **INVENTORY_THRESHOLDS)
CONFIG_TOP_KEYS = frozenset(ENFORCED_CONSTANTS) | {"inventory_version", "protocol", "problem_definition", "inputs",
                                                   "frozen_hashes", "market"}


def canonical(value: Any) -> str:
    """Type-exact canonical form (24 and 24.0 differ; key order is irrelevant)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def scientific_snapshot() -> Dict[str, Any]:
    """The frozen constants as recorded in every manifest (bound into E*)."""
    return json.loads(canonical({"scientific": FROZEN_SCIENTIFIC, "inventory_thresholds": INVENTORY_THRESHOLDS,
                                 "inputs": FROZEN_INPUTS, "market": FROZEN_MARKET,
                                 "protocol": PROTOCOL, "problem_definition": PROBLEM_DEFINITION,
                                 "inventory_version": INVENTORY_VERSION}))
