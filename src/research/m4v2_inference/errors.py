"""Structured STOP for the S2 inference core. Every invalid numerical, identity or configuration state raises
`InferenceStop(code, detail)`; nothing is clipped, replaced or silently skipped (P1 §10.D item 1, §15.2)."""
from __future__ import annotations


class InferenceStop(Exception):
    """STOP-INTEGRITY in the inference core. `code` is a stable machine-readable contract code."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(f"STOP-INTEGRITY [{code}] {detail}".rstrip())
        self.code = code
        self.detail = detail
