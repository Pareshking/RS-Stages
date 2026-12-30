"""Transparent RS/Stage interpretation layer based on the NSE Signal Interpretation Guide.

This module does not alter the quantitative engine. It maps already-calculated fields
into the guide's nine production-facing action labels.
"""
from __future__ import annotations

from typing import Any

import math

ACTIONS = ("BUY★", "BUY", "HOLD", "WAIT", "WATCH★", "WATCH", "REDUCE", "SELL", "AVOID")


def _num(value: Any) -> float:
    try:
        x = float(value)
        return x if math.isfinite(x) else math.nan
    except (TypeError, ValueError):
        return math.nan


def _stage(value: Any) -> str:
    text = str(value or "")
    return text.split(" — ", 1)[0].strip()


def action_for(row: Any) -> str:
    """Return the guide action (docs/ACTION_SPEC.md) from the published fields.

    Volume and extension are cautions on the signal card and decide nothing here:
    in the tests neither marked stocks that went on to do worse (D-2.4.0).
    """
    stage = _stage(row.get("Stage"))
    rs = _num(row.get("RS_Score"))

    if stage == "Stage 4":
        return "SELL"
    if stage == "Stage 3":
        if rs >= 80:
            return "HOLD"
        return "SELL" if rs < 50 else "REDUCE"
    if stage == "Stage 1":
        if rs >= 80:
            return "WATCH★"
        return "WATCH" if rs >= 50 else "AVOID"
    if stage != "Stage 2" or not rs >= 50:
        return "WAIT"
    if rs < 80 or bool(row.get("Below_50DMA", False)):
        return "HOLD"
    return "BUY★" if bool(row.get("In_Buy_Range", False)) else "BUY"


def action_reason(row: Any, action: str) -> str:
    """Name the exact rule that produced an Action (ACTION_SPEC section 5)."""
    stage = _stage(row.get("Stage"))
    rs = _num(row.get("RS_Score"))
    rs_text = "RS unavailable" if not math.isfinite(rs) else f"RS {rs:.0f}"
    lead = f"{stage} + {rs_text}; "

    if stage == "Stage 4":
        return "Stage 4 takes precedence: SELL whatever the RS."
    if stage == "Stage 3":
        if action == "HOLD":
            return lead + "a leader pulling back after an advance is held, not sold, and not bought."
        if action == "SELL":
            return lead + "the advance has stalled and RS is below 50, so SELL."
        if not math.isfinite(rs):
            return lead + "the advance has stalled and there is too little history to rank it, so REDUCE."
        return lead + "the advance has stalled and RS is below the 80 leadership band, so REDUCE."
    if stage == "Stage 1":
        if not math.isfinite(rs):
            return lead + "coming out of a decline with too little history to rank it is AVOID."
        return lead + {
            "WATCH★": "a leader coming out of a decline is WATCH★, not a buy: Stage 2 has to come first.",
            "WATCH": "adequate RS coming out of a decline is WATCH until Stage 2.",
        }.get(action, "weak RS coming out of a decline is AVOID.")
    if stage != "Stage 2":
        return f"{rs_text}; wait because there is too little history to place the stock in a stage."
    if action == "WAIT":
        if not math.isfinite(rs):
            return lead + "wait because there is too little history to rank it."
        return lead + "wait because RS is below 50: the trend is up but the stock lags most of the universe."
    if action == "HOLD":
        if rs < 80:
            return lead + f"the trend is up, but buying needs RS 80, short by {80.0 - rs:.0f}."
        return lead + "a leader, but the close is below its 50-DMA, so hold and do not add."
    if action == "BUY★":
        return lead + "a leader within 5% of the pivot it broke out of in the last 10 sessions."
    return lead + "a leader above its 50-DMA. It is not in buy range of a fresh breakout."


def with_actions(frame):
    out = frame.copy()
    out["Action"] = out.apply(action_for, axis=1)
    out["Action_Reason"] = out.apply(lambda r: action_reason(r, r["Action"]), axis=1)
    return out
