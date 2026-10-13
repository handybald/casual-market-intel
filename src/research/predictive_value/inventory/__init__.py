"""M4-I1 outcome-free feasibility inventory (docs/research/m4_methodology_protocol_v1.md §17;
contract amendment docs/research/m4_inventory_contract_amendment_01.md, APPROVED 2026-10-13).

Components: frozen scientific constants (`frozen`), strict configuration (`config`), canonical paths
(`paths`), metadata readers + audit-hook guard (`access`), release clusters and the global boundary
table (`calendar`), bar existence (`bars`), eligibility and feasibility (`feasibility`), artifact
rendering (`tables`), serialization (`serialize`), atomic publication (`publish`), provenance
(`provenance`), execution authorization (`authorization`), E* (`estar`) and orchestration (`runner`).
Importing this package has no side effects; nothing runs until an entry point is called, and the
real-data entry point is disabled without a committed, approved authorization.
"""
from .config import InventoryConfig, load_config
from .errors import (EXECUTION_FAILED, GO_ELIGIBLE, NO_GO, QQQ_INFEASIBLE, REFUSED, STOP_INTEGRITY,
                     DataAccessPolicyError, ExecutionRefused, ForbiddenColumnRequest, InventoryStop,
                     OutputPublicationError)
from .estar import Estar, EstarUnsupported, TrustedContext, load_estar, verify_reproduction
from .runner import InventoryResult, run_real_inventory, run_synthetic_inventory

__all__ = ["InventoryConfig", "load_config", "EXECUTION_FAILED", "GO_ELIGIBLE", "NO_GO", "QQQ_INFEASIBLE", "REFUSED",
           "STOP_INTEGRITY", "DataAccessPolicyError", "ExecutionRefused", "ForbiddenColumnRequest", "InventoryStop",
           "OutputPublicationError", "Estar", "EstarUnsupported", "TrustedContext", "load_estar", "verify_reproduction",
           "InventoryResult", "run_real_inventory", "run_synthetic_inventory"]
