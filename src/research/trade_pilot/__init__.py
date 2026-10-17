"""M4-I2-D3 historical trade-eligibility pilot (POST-INVENTORY DIAGNOSTIC).

Asks, for 110 frozen minutes whose Alpaca SIP minute bar is absent, whether Alpaca's historical trades
show no reported trade, only trades that cannot set bar prices, an apparently eligible trade, or nothing
conclusive -- using Alpaca's documented minute-bar rules and 129 stored-bar control minutes. Independent of
the frozen M4-I1 inventory and the frozen timestamp audit (imports neither), never reads, computes with or
persists a trade price or size, and never changes the original NO GO. Real execution is disabled without a
separate, committed pilot authorization (none exists). Importing runs nothing and sends nothing.
"""
from .contract import (ACCESS_DENIED, COMPLETE, EXECUTION_FAILED, METHOD_CHECK_FAILED, PILOT_SCOPE, REFUSED,
                       STOP_INTEGRITY)
from .runner import PilotResult, run_real_pilot, run_synthetic_pilot

__all__ = ["ACCESS_DENIED", "COMPLETE", "EXECUTION_FAILED", "METHOD_CHECK_FAILED", "PILOT_SCOPE", "REFUSED",
           "STOP_INTEGRITY", "PilotResult", "run_real_pilot", "run_synthetic_pilot"]
