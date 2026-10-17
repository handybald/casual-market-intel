"""Alpaca's documented stock-bar updating rules, encoded verbatim, and per-trade minute-bar eligibility.

Source: Alpaca Market Data FAQ, "How are bars aggregated?" (https://docs.alpaca.markets/us/docs/market-data-faq),
table "Condition code / Condition description / Tape / Bar type / Update open-close / Update high-low /
Update volume", transcribed from the page snapshot of 2026-10-17 (HTML SHA-256 recorded in
`CONDITION_RULES_SOURCE`). Markers: G = updates, Y = updates open/close only if first trade of the bar,
R = does not update. Documented semantics used here:
  * "The (SIP) timestamp of the trade is truncated to the minute for minute bars";
  * "A trade can have more than one condition. In this case the strictest rule is applied." -- per
    component, R is stricter than Y, which is stricter than G;
  * open is set by a G/Y open-close rule, high/low by a G high-low rule, volume by a G volume rule;
  * "the bar is only emitted if none of its fields (open, high, low, close, volume) are 0".
Hence a trade is PRICE-SETTING for a minute bar iff its combined minute rule is open/close in {G, Y},
high/low G and volume G: such a trade alone makes every bar field non-zero. Only the minute-bar (M)
rows are used for classification; daily (D) rows are kept for a faithful transcription.

A (code, tape) pair absent from the table, or an empty condition list, is UNMAPPED -- never guessed.
No price or size is ever an input here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .contract import EXPECTED_TAPE

CONDITION_RULES_SOURCE = {
    "url": "https://docs.alpaca.markets/us/docs/market-data-faq",
    "section": "How are bars aggregated? (stock trade conditions table)",
    "retrieved_on": "2026-10-17",
    "page_html_sha256": "910cea39601ca7c3ac440f40cb928b93872c626f508d2a987002934617259285",
    "note": "public documentation page; transcription verified against the saved HTML; not a data API",
}
MARKERS = {"G": "updates the value", "Y": "updates open/close only if the trade is the first trade of the bar",
           "R": "does not update the value"}
_STRICTNESS = {"R": 0, "Y": 1, "G": 2}

# (code, description, tapes, bar types, open/close, high/low, volume) -- verbatim table order.
CONDITION_TABLE: Tuple[Tuple[str, str, str, str, str, str, str], ...] = (
    (" ", "Regular Sale", "AB", "MD", "G", "G", "G"),
    ("@", "Regular Sale", "CO", "MD", "G", "G", "G"),
    ("A", "Acquisition", "C", "MD", "G", "G", "G"),
    ("B", "Average Price Trade", "AB", "MD", "R", "R", "G"),
    ("B", "Bunched Trade", "C", "MD", "G", "G", "G"),
    ("C", "Cash Sale", "ABCO", "MD", "R", "R", "G"),
    ("D", "Distribution", "C", "MD", "G", "G", "G"),
    ("E", "Automatic Execution", "AB", "MD", "G", "G", "G"),
    ("F", "Intermarket Sweep", "ABC", "MD", "G", "G", "G"),
    ("G", "Bunched Sold Trade", "C", "M", "R", "R", "G"),
    ("G", "Bunched Sold Trade", "C", "D", "Y", "G", "G"),
    ("H", "Price Variation Trade", "ABC", "MD", "R", "R", "G"),
    ("I", "Odd Lot Trade", "ABCO", "MD", "R", "R", "G"),
    ("K", "Rule 127 or Rule 155", "ABC", "MD", "G", "G", "G"),
    ("L", "Sold Last", "ABC", "MD", "G", "G", "G"),
    ("M", "Market Center Official Close", "ABC", "MD", "R", "R", "R"),
    ("N", "Next Day", "ABCO", "MD", "R", "R", "G"),
    ("O", "Market Center Opening Trade", "ABC", "MD", "G", "G", "G"),
    ("P", "Prior Reference Price", "ABCO", "M", "R", "R", "G"),
    ("P", "Prior Reference Price", "ABCO", "D", "Y", "G", "G"),
    ("Q", "Market Center Official Open", "ABC", "MD", "R", "R", "R"),
    ("R", "Seller", "ABCO", "MD", "R", "R", "G"),
    ("T", "Extended Hours Trade", "ABCO", "M", "G", "G", "G"),
    ("T", "Extended Hours Trade", "ABCO", "D", "R", "R", "G"),
    ("U", "Extended Trading Hours", "ABCO", "MD", "R", "R", "G"),
    ("V", "Contingent Trade", "ABC", "MD", "R", "R", "G"),
    ("W", "Average Price Trade", "CO", "MD", "R", "R", "G"),
    ("X", "Cross Trade", "ABC", "MD", "G", "G", "G"),
    ("Y", "Yellow Flag Regular Trade", "C", "MD", "G", "G", "G"),
    ("Z", "Sold Out Of Sequence", "ABC", "M", "R", "R", "G"),
    ("Z", "Sold Out Of Sequence", "ABC", "D", "Y", "G", "G"),
    ("4", "Derivatively Priced", "ABC", "M", "R", "R", "G"),
    ("4", "Derivatively Priced", "ABC", "D", "Y", "G", "G"),
    ("5", "Market Center Reopening Trade", "ABC", "MD", "G", "G", "G"),
    ("6", "Market Center Closing Trade", "ABC", "MD", "G", "G", "G"),
    ("7", "Qualified Contingent Trade", "ABC", "MD", "R", "R", "G"),
    ("9", "Corrected Consolidated Close", "ABC", "M", "R", "R", "R"),
    ("9", "Corrected Consolidated Close", "ABC", "D", "G", "G", "R"),
)
TAPES = ("A", "B", "C", "N", "O")       # documented `z` values


def _minute_rules() -> Dict[Tuple[str, str], Tuple[str, str, str]]:
    out: Dict[Tuple[str, str], Tuple[str, str, str]] = {}
    for code, _desc, tapes, bars, oc, hl, vol in CONDITION_TABLE:
        if "M" not in bars:
            continue
        for tape in tapes:
            key = (code, tape)
            if key in out:
                raise AssertionError(f"ambiguous minute rule for {key}")
            out[key] = (oc, hl, vol)
    return out


MINUTE_RULES = _minute_rules()

# `u` (trade update) per the historical-trades schema: absent = valid.
UPDATE_VALID = (None, "corrected")      # "corrected" = the valid correction of an earlier trade
UPDATE_INVALIDATED = ("canceled", "incorrect")


def combine(rules: Sequence[Tuple[str, str, str]]) -> Tuple[str, str, str]:
    """Strictest rule per component (R < Y < G)."""
    return tuple(min((r[i] for r in rules), key=_STRICTNESS.__getitem__) for i in range(3))  # type: ignore


def is_price_setting(rule: Tuple[str, str, str]) -> bool:
    oc, hl, vol = rule
    return oc in ("G", "Y") and hl == "G" and vol == "G"


@dataclass(frozen=True)
class TradeEvaluation:
    mapped: bool
    rule: Optional[Tuple[str, str, str]]     # None when unmapped
    price_setting: bool                      # combined minute rule sets every bar field (mapped only)
    tape_ok: bool
    update: str                              # "valid" | "corrected" | "invalidated" | "unknown"
    unmapped_codes: Tuple[str, ...]

    @property
    def rule_text(self) -> str:
        return "".join(self.rule) if self.rule else ""


def evaluate_trade(symbol: str, tape: str, conditions: Sequence[str], update: Optional[str]) -> TradeEvaluation:
    """Minute-bar eligibility of one trade from its tape, condition codes and update flag only."""
    tape_ok = tape == EXPECTED_TAPE[symbol]
    if update is None:
        upd = "valid"
    elif update == "corrected":
        upd = "corrected"
    elif update in UPDATE_INVALIDATED:
        upd = "invalidated"
    else:
        upd = "unknown"
    unmapped: List[str] = []
    rules = []
    for code in conditions:
        r = MINUTE_RULES.get((code, tape))
        if r is None:
            unmapped.append(code)
        else:
            rules.append(r)
    if not conditions:
        unmapped.append("<empty>")
    if unmapped:
        return TradeEvaluation(False, None, False, tape_ok, upd, tuple(sorted(set(unmapped))))
    rule = combine(rules)
    return TradeEvaluation(True, rule, is_price_setting(rule), tape_ok, upd, ())


def rules_document() -> dict:
    """The persisted, deterministic form of the rule mapping (condition_rules.json)."""
    return {
        "source": CONDITION_RULES_SOURCE,
        "markers": MARKERS,
        "precedence": "per component, the strictest rule applies: R < Y < G",
        "price_setting_definition": "combined minute-bar rule has open/close in {G, Y}, high/low G and volume G",
        "unmapped_definition": "a (code, tape) pair absent from the minute-bar rows, or an empty condition list",
        "update_handling": {"absent": "valid", "corrected": "valid (correction of an earlier trade)",
                            "canceled": "invalidated", "incorrect": "invalidated", "other": "unknown"},
        "expected_tape": EXPECTED_TAPE,
        "table": [{"code": c, "description": d, "tapes": t, "bar_types": b, "update_open_close": oc,
                   "update_high_low": hl, "update_volume": v} for c, d, t, b, oc, hl, v in CONDITION_TABLE],
    }
