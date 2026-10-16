"""M4-I2-C2 timestamp-only market-data coverage audit (POST-INVENTORY DIAGNOSTIC).

Independent of the frozen M4-I1 inventory (`src/research/predictive_value/**`): it does not import
it, is outside its behavior-code fingerprint, and never changes an eligibility rule or the original
NO GO verdict. Reads only `timestamp_utc` and `symbol` from the bar files (explicit projection), the
frozen run-01 calendar/bar-status artifacts and the market-exception registry. Real execution is
disabled without a separate, committed audit authorization (none exists). Importing runs nothing.
"""
from .contract import AUDIT_SCOPE, COMPLETE, EXECUTION_FAILED, INCONSISTENT, REFUSED, STOP_INTEGRITY
from .runner import AuditResult, run_real_audit, run_synthetic_audit

__all__ = ["AUDIT_SCOPE", "COMPLETE", "EXECUTION_FAILED", "INCONSISTENT", "REFUSED", "STOP_INTEGRITY",
           "AuditResult", "run_real_audit", "run_synthetic_audit"]
