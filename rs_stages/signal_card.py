"""The Signal Card — the guide's Option B evidence panel.

Section 4 of the NSE Signal Interpretation Guide specifies a card that puts the
interpretation label on top and keeps every component that produced it visible
underneath: a stage line, an RS line, a volume line, an extension line, the
source attribution, and — when they apply — a note for what a WAIT is waiting
for, a note where RS and Stage disagree, and a caution the label alone misses.

This module produces that content from already-computed locked fields. It adds
no quantitative definition: the bands below are presentation vocabulary for
numbers the screener already published, and no locked signal consumes them.

The guide's own framing: "The label is a filter. The evidence panel is the
decision."
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pandas as pd

from .actions import _stage


def _num(value: Any) -> float:
    """Float for display, preserving infinity.

    The action layer deliberately collapses a non-finite value to NaN, because
    an infinite ratio cannot be compared against a decision threshold there. For
    display the distinction matters: an infinite U/D means zero down-volume over
    the window, which the locked spec defines explicitly. Showing it as
    "unavailable" would hide a real, meaningful reading.
    """
    try:
        return float(value)
    except (TypeError, ValueError):
        return math.nan

#: Locked thresholds the guide states, quoted so a card can show value against
#: threshold rather than a bare number.
RS_LEADERSHIP = 80.0
RS_ADEQUATE = 50.0
VOLUME_BREAKOUT = 1.5
UD_CONFIRM = 1.3
UD_DISTRIBUTION = 0.7
UD_HEAVY = 0.6
EXTENSION_IDEAL = 20.0

#: Presentation bands for how far price sits from the 30-week MA. The guide
#: calls +12% "normal range", +53% and +66% "extended", and +89% "very
#: extended". "At the line" is added for crossings inside a couple of percent,
#: where the label reads as a decisive move but the distance is a hair.
#: These are display vocabulary only; the locked warning remains Close > 1.20 × MA.
EXTENSION_BANDS = (
    (75.0, "very extended", "bad"),
    (EXTENSION_IDEAL, "extended", "warn"),
    (2.0, "normal range", "good"),
    (-2.0, "at the line", "warn"),
    (float("-inf"), "below the line", "bad"),
)


@dataclass(frozen=True)
class SignalRow:
    """One line of the threshold table: value against the rule it must meet."""

    signal: str
    value: str
    threshold: str
    status: str  # "met" | "unmet" | "caution" | "neutral"
    note: str = ""


def rs_percentile_text(rs: Any) -> str:
    """Describe an RS score in the guide's language: 'RS 99 — top 1%'."""
    value = _num(rs)
    if not math.isfinite(value):
        return "RS unavailable"
    if value >= RS_LEADERSHIP:
        return f"RS {value:.0f} — top {max(1, int(round(100 - value)))}%"
    if value >= RS_ADEQUATE:
        return f"RS {value:.0f} — adequate, not leadership"
    return f"RS {value:.0f} — lagging"


def extension_band(ext_pct: Any) -> tuple[str, str]:
    """Return the (band name, tone) for extension above the 30-week MA."""
    value = _num(ext_pct)
    if not math.isfinite(value):
        return "unavailable", "neutral"
    for floor, name, tone in EXTENSION_BANDS:
        if value >= floor:
            return name, tone
    return "unavailable", "neutral"


def volume_state(row: Any) -> str:
    """Describe accumulation using the locked U/D bands."""
    ud = _num(row.get("U_D"))
    if math.isnan(ud):
        return "Up/down volume unavailable"
    if ud < UD_HEAVY:
        return "heavy distribution"
    if ud < UD_DISTRIBUTION:
        return "distribution warning"
    if ud <= UD_CONFIRM:
        return "neutral"
    if ud <= 1.5:
        return "accumulating"
    return "strong accumulation"


def wait_note(row: Any, action: Any) -> str:
    """State exactly what a WAIT or WATCH is waiting for.

    The guide requires the card to show the gap, not merely that one exists.
    """
    if str(action) not in {"WAIT", "WATCH", "WATCH★"}:
        return ""
    stage = _stage(row.get("Stage"))
    rs = _num(row.get("RS_Score"))
    reasons: list[str] = []

    if not str(stage).startswith("Stage"):
        reasons.append("Too little price history for a stage; the guide requires Stage 2 before buying")
    elif stage != "Stage 2":
        reasons.append(f"{stage} — the guide requires Stage 2 before buying")
    if math.isfinite(rs) and rs < RS_LEADERSHIP:
        shortfall = RS_LEADERSHIP - rs
        reasons.append(f"RS {rs:.0f} (needs {RS_LEADERSHIP:.0f}, short by {shortfall:.0f})")
    if bool(row.get("Below_50DMA")):
        reasons.append("below the 50-DMA")
    return " · ".join(reasons)


def conflict_note(row: Any) -> str:
    """Flag the cases where the three signals disagree with each other.

    Section 6 of the guide: when RS and Stage conflict, resolve in favour of
    Stage. The card must say so rather than leaving the reader to notice.
    """
    stage = _stage(row.get("Stage"))
    rs = _num(row.get("RS_Score"))
    ud = _num(row.get("U_D"))

    if stage == "Stage 3" and math.isfinite(rs) and rs >= RS_LEADERSHIP:
        return (
            f"RS {rs:.0f} in a stalled advance. Either a pullback in a leader or the start of a "
            "top; the chart cannot say which yet. Hold, do not add; Stage 4 is the exit."
        )
    if stage == "Stage 4" and math.isfinite(rs) and rs >= RS_LEADERSHIP:
        return (
            f"RS {rs:.0f} in a {stage.lower()} trend. A high rank in a falling market means "
            "least bad, not good. Stage overrides RS absolutely."
        )
    if stage == "Stage 2" and math.isfinite(ud) and ud < UD_DISTRIBUTION:
        return (
            f"Price is above a rising 30-week MA but up/down volume is {ud:.2f} — volume contradicts "
            "the price stage. In our tests such stocks did no worse afterwards, so it is a "
            "caution and does not change the Action."
        )
    if stage == "Stage 2" and math.isfinite(rs) and rs < RS_ADEQUATE:
        ext = _num(row.get("Ext_Pct"))
        hair = " by a hair" if math.isfinite(ext) and abs(ext) < 2.0 else ""
        return (
            f"The 30-week structure turned up{hair}, but RS {rs:.0f} means the stock still lags "
            "most of the universe. Stage describes its own trend; RS describes strength against "
            "everything else."
        )
    return ""


def caution_note(row: Any) -> str:
    """Risk the label alone misses — chiefly entry timing at high extension."""
    ext = _num(row.get("Ext_Pct"))
    if not math.isfinite(ext):
        return ""
    band, _ = extension_band(ext)
    if band == "very extended":
        return (
            f"Extension {ext:+.0f}% — very far above the 30-week MA. The signal may be valid "
            "but the drop back to the line is large, so size very small. Extended leaders did no "
            "worse than others in our tests, so this is a sizing warning, not a WAIT."
        )
    if band == "extended":
        return (
            f"Extension {ext:+.0f}% — beyond the guide's 20% comfort band. The drop back to the "
            "line is large, so size for it."
        )
    if band == "at the line":
        return (
            f"Extension {ext:+.1f}% — price is sitting on the 30-week MA. A crossing this "
            "narrow can reverse on a single session."
        )
    return ""


#: The close is this far or more below the close two sessions before: docs/research/SUDDEN_FALL_RESULTS_2027-01-01.md.
SUDDEN_FALL_PCT = -20.0


def sudden_fall_note(two_sessions_pct: Any, action: Any) -> str:
    """Say that a stock the label still calls strong has just fallen very fast. The label itself does not look at speed."""
    fall = _num(two_sessions_pct)
    if not fall <= SUDDEN_FALL_PCT or str(action) not in {"HOLD", "BUY", "BUY★"}:
        return ""
    return (
        f"The price fell {-fall:.0f}% in two sessions. {action} comes from the stage, RS and the 50-DMA, and none of them looks at how fast a stock falls. "
        "In our tests, stocks with this label that fell 20% or more in two sessions did 4 to 9 percentage points worse than the others over the "
        "next three months. Larger falls were too rare to judge. Find out why it fell before you rely on the label."
    )


def weinstein_line(row: Any) -> str:
    """Weinstein's own reading alone: the stage."""
    stage = _stage(row.get("Stage"))
    parts: list[str] = []
    if stage == "Stage 2":
        parts.append("Weinstein: price above a rising 30-week MA is Stage 2")
    elif stage == "Stage 4":
        parts.append("Weinstein: never hold Stage 4")
    elif stage == "Stage 3":
        parts.append("Weinstein: Stage 3 is an advance that has stalled — buy nothing new")
    elif stage == "Stage 1":
        parts.append("Weinstein: Stage 1 follows a decline — wait for the breakout")
    return " · ".join(parts)


#: The numbers each published yes/no needs. Without them the answer is "cannot tell yet", not "no".
#: SMA_200_Before is set by the pages, from the length of the price history.
NEEDS = {
    "Above_MA_30W": ("MA_30W",), "MA_30W_Rising": ("MA_30W_Slope_10S_Pct",), "MA10W_Above_MA30W": ("MA_10W", "MA_30W"), "Above_MA_10W": ("MA_10W",),
    "RS_Not_Lagging": ("RS_Score",), "TT1_Above_150_200": ("SMA_150", "SMA_200"), "TT2_150_Above_200": ("SMA_150", "SMA_200"),
    "TT3_200_Rising": ("SMA_200", "SMA_200_Before"), "TT4_50_Above_150_200": ("SMA_50", "SMA_150", "SMA_200"), "TT5_Above_50": ("SMA_50",),
    "TT6_Above_52W_Low": ("Low_52W",), "TT7_Near_52W_High": ("High_52W",), "TT8_RS": ("RS_Score",), "Near_52W_High": ("High_52W",),
    "RS_Line_At_High": ("RS_Line_High_52W",), "RS_Line_NH_Before_Price": ("RS_Line_High_52W", "High_52W"), "Below_50DMA": ("SMA_50",),
}


def answer(row: Any, field: str) -> bool | None:
    """A published yes/no, or None when the stock is too new for it. A number missing from the whole snapshot does not count."""
    if any(need in row.index and math.isnan(_num(row.get(need))) for need in NEEDS.get(field, ())):
        return None
    return bool(row.get(field, False))


def _passes(value: float, test: bool) -> bool | None:
    return None if math.isnan(value) else bool(test)


def weinstein_checklist(row: Any) -> list[tuple[str, bool | None]]:
    """Weinstein's own tests for a buy, and nobody else's. None: too little history to tell.

    The 10-week MA and the RS rank are not here: they belong to the trend-health
    count, which is ours. Newer fields appear only when the snapshot carries them.
    """
    items = [
        ("Close is above the 30-week MA", answer(row, "Above_MA_30W")),
        ("30-week MA is rising", answer(row, "MA_30W_Rising")),
    ]
    if "Mansfield_RS" in row.index:
        items.append(("Mansfield relative strength is above zero", _passes(_num(row.get("Mansfield_RS")), _num(row.get("Mansfield_RS")) > 0)))
    if "Volume_Ratio_4W" in row.index:
        items.append(
            ("This week's volume is at least 2× the four weeks before (needed at a breakout)",
             _passes(_num(row.get("Volume_Ratio_4W")), _num(row.get("Volume_Ratio_4W")) >= 2.0))
        )
    return items


def oneil_line(row: Any) -> str:
    """O'Neil's own reading alone: relative-strength rank and the RS line.

    The RS-line evidence is guarded on the field actually being present, so a
    snapshot published before v2.2 cites only the rank, which is all it ever
    carried.
    """
    parts: list[str] = []
    rs = _num(row.get("RS_Score"))
    if math.isfinite(rs):
        parts.append(
            "O'Neil: leadership requires RS ≥ 80"
            if rs >= RS_LEADERSHIP
            else "O'Neil: buy leaders, not laggards"
        )
    if bool(row.get("Breakout")):
        parts.append("O'Neil: broke out of its base on heavy volume")
    if bool(row.get("RS_Line_NH_Before_Price")):
        parts.append(
            "O'Neil: the RS line at a new high before price is an early sign of leadership"
        )
    return " · ".join(parts)


def minervini_line(row: Any) -> str:
    """Minervini's own reading alone: the contraction setup and the template."""
    parts: list[str] = []
    if bool(row.get("VCP_Setup")):
        parts.append(
            "Minervini: a contracting range on drying volume is a volatility contraction pattern (VCP)"
        )
    if bool(row.get("Trend_Template_Pass")):
        parts.append(
            "Minervini: all eight trend-template criteria met (thresholds provisional)"
        )
    return " · ".join(parts)


def oneil_checklist(row: Any) -> list[tuple[str, bool | None]]:
    """O'Neil's leadership and confirmation criteria, itemized.

    The first three are threshold comparisons against locked numeric fields
    using the same constants signal_rows() already applies — no new number is
    introduced, only a new itemized presentation of an existing comparison.
    The last two are the relative-strength-line evidence: they are O'Neil's
    per the attribution above, not Minervini's, so they are read from the
    row here rather than shown in the trend-template section. Each is
    included only when the underlying v2.2 field is actually present, so an
    older snapshot shows three items rather than five silently-failed ones.
    """
    rs = _num(row.get("RS_Score"))
    vol = _num(row.get("Volume_Ratio"))
    ud = _num(row.get("U_D"))
    items = [
        ("Relative strength 80 or better (leadership)", _passes(rs, rs >= RS_LEADERSHIP)),
        ("Relative volume above 1.5× confirms a breakout", _passes(vol, math.isfinite(vol) and vol > VOLUME_BREAKOUT)),
        ("Up/down volume above 1.3 confirms accumulation (IBD's own mark is 1.0)", _passes(ud, ud > UD_CONFIRM)),
    ]
    if "In_Buy_Range" in row.index:
        items.append(("In Stage 2, within 5% above the pivot of a fresh breakout (last 10 sessions, none in the 10 before)", bool(row.get("In_Buy_Range"))))
    if "RS_Line_At_High" in row.index:
        items.append(("RS line at a 52-week high, or within 0.5% of it", answer(row, "RS_Line_At_High")))
    if "RS_Line_NH_Before_Price" in row.index:
        items.append(
            ("RS line at a new high before price (price at least 5% below its own high)", answer(row, "RS_Line_NH_Before_Price"))
        )
    return items


#: Yes/no fields that must all hold, one author after another. The numbers are checked in all_three.
ALL_THREE = ("Above_MA_30W", "MA_30W_Rising", "In_Buy_Range", "Trend_Template_Pass")


def all_three(frame: pd.DataFrame) -> pd.Series:
    """Stocks that meet all three authors' rules at a buy point: the rule of docs/research/ALL_THREE_TEST_PLAN_2026-12-28.md.

    Weinstein: Stage 2 and Mansfield RS above zero. O'Neil: RS 80, U/D above 1.3, in the buy range of a fresh breakout. Minervini: 8 of 8.
    Not every tick on the stock page: some cannot hold together for long. A missing number is a no.
    """
    out = pd.Series(True, index=frame.index)
    for field in ALL_THREE:
        out &= frame[field].astype(str).str.lower().eq("true") if field in frame else False
    for field, passes in (("Mansfield_RS", lambda x: x > 0), ("RS_Score", lambda x: x >= RS_LEADERSHIP), ("U_D", lambda x: x > UD_CONFIRM)):
        out &= passes(pd.to_numeric(frame[field], errors="coerce")) if field in frame else False
    return out


def source_line(row: Any) -> str:
    """Trace the reading back to the book it comes from, all three combined."""
    return " · ".join(filter(None, [weinstein_line(row), oneil_line(row), minervini_line(row)]))


def signal_rows(row: Any) -> list[SignalRow]:
    """The threshold table: every signal, its value, its rule and whether it is met."""
    stage = _stage(row.get("Stage"))
    rs = _num(row.get("RS_Score"))
    vol = _num(row.get("Volume_Ratio"))
    ud = _num(row.get("U_D"))
    slope = _num(row.get("MA_30W_Slope_10S_Pct"))
    ext = _num(row.get("Ext_Pct"))

    def num(value: float, suffix: str = "", digits: int = 2) -> str:
        if math.isnan(value):
            return "—"
        if math.isinf(value):
            return "∞" if value > 0 else "−∞"
        return f"{value:,.{digits}f}{suffix}"

    rows = [
        SignalRow(
            "Stage",
            stage or "—",
            "Stage 2 required to buy",
            "met" if stage == "Stage 2" else "unmet",
            "Price above a rising 30-week MA" if stage == "Stage 2" else "Not an entry condition",
        ),
        SignalRow(
            "Relative strength",
            num(rs, digits=0),
            f"≥ {RS_LEADERSHIP:.0f} for leadership",
            "met" if math.isfinite(rs) and rs >= RS_LEADERSHIP else "unmet",
            rs_percentile_text(rs),
        ),
        SignalRow(
            "Relative volume",
            num(vol, "×"),
            f"> {VOLUME_BREAKOUT}× confirms a breakout",
            "met" if not math.isnan(vol) and vol > VOLUME_BREAKOUT else "unmet",
            "Latest session against the prior-50 baseline",
        ),
        SignalRow(
            "Up/down volume",
            num(ud),
            f"> {UD_CONFIRM} confirms accumulation",
            "met"
            if ud > UD_CONFIRM
            else ("caution" if not math.isnan(ud) and ud < UD_DISTRIBUTION else "unmet"),
            volume_state(row).capitalize(),
        ),
        SignalRow(
            "Extension",
            num(ext, "%", 1) if math.isfinite(ext) else "—",
            f"0 to {EXTENSION_IDEAL:.0f}% above the line is the comfort band",
            "met"
            if 2.0 <= ext <= EXTENSION_IDEAL
            else ("unmet" if ext < -2.0 else "caution"),
            extension_band(ext)[0].capitalize(),
        ),
        SignalRow(
            "30-week MA slope",
            num(slope, "%", 2),
            "> 0% means the line is rising",
            "met" if math.isfinite(slope) and slope > 0 else "unmet",
            "Change over 10 completed sessions",
        ),
    ]
    if "Near_52W_High" in getattr(row, "index", {}) or isinstance(row, dict):
        rows.append(
            SignalRow(
                "Near the 52-week high",
                "Yes" if bool(row.get("Near_52W_High")) else "No",
                "within 3%",
                "met" if bool(row.get("Near_52W_High")) else "unmet",
                "Close against the 52-week adjusted high",
            )
        )
    to_pivot = _num(row.get("Pct_To_Pivot"))
    if math.isfinite(to_pivot):
        rows.append(
            SignalRow(
                "Base pivot",
                "Above it" if to_pivot < 0 else f"{to_pivot:.1f}% below",
                "a close above the prior 50-session high",
                "met" if to_pivot < 0 else "unmet",
                "One of the three parts of a breakout, with Stage 2 and volume",
            )
        )
    return rows
