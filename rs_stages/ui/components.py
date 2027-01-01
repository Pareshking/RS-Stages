"""HTML component builders for the RS-Stages site.

Each function returns a self-contained HTML fragment styled by ``theme.CSS``.
Every value that originates in data is escaped before it reaches the markup.
Components never invent a value: an unavailable number renders as an em dash.
"""
from __future__ import annotations

import html
import math
import re
from urllib.parse import quote
from typing import Any, Container, Iterable, Sequence

import pandas as pd

from .. import signal_card
from .theme import (
    DASH,
    NEGATIVE,
    POSITIVE,
    action_style,
    fmt_pct,
    fmt_price,
    fmt_return,
    fmt_rs,
    signed_color,
    stage_color,
    stage_display,
    stage_key,
    to_float,
)


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def query_href(**params: Any) -> str:
    """Build an in-app link from query parameters.

    Values are URL-encoded before being HTML-escaped. html.escape alone is not
    enough: it turns "&" into "&amp;" for the attribute but leaves it a
    parameter separator for the browser, so an industry named
    "Metals & Mining" would arrive truncated at the ampersand and match nothing.
    """
    query = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items() if v is not None)
    return html.escape(f"?{query}", quote=True)


def stock_href(symbol: Any) -> str:
    """Link into the Stock view for a symbol."""
    return query_href(view="Stock", symbol=symbol)


# --- small parts ------------------------------------------------------------


def dot(color: str, size: int = 8) -> str:
    return f'<span class="ws-dot" style="width:{size}px;height:{size}px;background:{color}"></span>'


def sparkline(values: Sequence[float], width: int = 84, height: int = 26) -> str:
    """Inline SVG trend line, coloured by net direction over the window.

    Returns an em dash when there is not enough history to draw a line, rather
    than drawing a flat line that would imply a price series we do not have.
    """
    points = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if len(points) < 2:
        return f'<span style="color:var(--faint)">{DASH}</span>'
    low, high = min(points), max(points)
    span = high - low
    step = width / (len(points) - 1)
    if span <= 0:
        coords = " ".join(f"{i * step:.1f},{height / 2:.1f}" for i in range(len(points)))
    else:
        coords = " ".join(
            f"{i * step:.1f},{(height - 2) - ((v - low) / span) * (height - 4):.1f}"
            for i, v in enumerate(points)
        )
    color = POSITIVE if points[-1] >= points[0] else NEGATIVE
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'preserveAspectRatio="none" aria-hidden="true">'
        f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="1.5" '
        f'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def range_track(low: Any, close: Any, high: Any) -> str:
    """52-week range with the close positioned inside it.

    Returns an em dash when the range cannot be bounded, rather than drawing a
    dot at an arbitrary position.
    """
    low_v, close_v, high_v = to_float(low), to_float(close), to_float(high)
    if not all(math.isfinite(v) for v in (low_v, close_v, high_v)) or high_v <= low_v:
        return f'<span class="dim">{DASH}</span>'
    position = min(100.0, max(0.0, (close_v - low_v) / (high_v - low_v) * 100.0))
    return (
        f'<span class="ws-range" title="Low {fmt_price(low_v)}, high {fmt_price(high_v)}">'
        f'<span class="ws-range-track"><span class="ws-range-dot" style="left:{position:.2f}%"></span></span></span>'
    )


def rs_cell(rs: Any) -> str:
    """RS number beside a proportional bar."""
    value = to_float(rs)
    if not math.isfinite(value):
        return f'<span class="dim">{DASH}</span>'
    return f'<span class="ws-rs num"><i><i style="width:{min(100.0, value):.0f}%"></i></i>{fmt_rs(value)}</span>'


def signed(text: str, value: Any) -> str:
    """A figure coloured by its sign. The sign is in the text too, never in colour alone."""
    value = to_float(value)
    tone = "" if not math.isfinite(value) or not re.search("[1-9]", str(text)) else (" up" if value > 0 else " down")
    return f'<span class="num{tone}">{esc(text)}</span>'


def action_chip(action: Any) -> str:
    color, background = action_style(action)
    label = esc(action) if action is not None and str(action) != "nan" else DASH
    return f'<span class="ws-chip" style="background:{background};color:{color}">{label}</span>'


def stage_cell(stage: Any) -> str:
    key = stage_key(stage)
    if key not in {"Stage 1", "Stage 2", "Stage 3", "Stage 4"}:
        return f'<span style="color:var(--faint)">{DASH}</span>'
    return f'<span class="ws-stage">{dot(stage_color(stage))}{esc(stage_display(stage))}</span>'


def symbol_cell(symbol: Any, company: Any = None, linked: bool = True) -> str:
    """Symbol over company name, linking to the stock's page. `linked`: whether it has one."""
    name = "" if company is None or str(company) == "nan" else str(company)
    name_html = f'<span class="co" title="{esc(name)}">{esc(name)}</span>' if name else ""
    inner = f'<span class="sym">{esc(symbol)}</span>{name_html}'
    return f'<a class="ws-name" target="_self" href="{stock_href(symbol)}">{inner}</a>' if linked else f'<span class="ws-name">{inner}</span>'


def pill_link(symbol: Any, meta: Any = None, linked: bool = True) -> str:
    meta_html = f'<span class="meta">{esc(meta)}</span>' if meta not in (None, "") else ""
    inner = f'<span class="sym">{esc(symbol)}</span>{meta_html}'
    return f'<a class="ws-pill-link" target="_self" href="{stock_href(symbol)}">{inner}</a>' if linked else f'<span class="ws-pill-link">{inner}</span>'


def pill_row(items: Iterable[tuple[Any, Any]], empty: str = "Nothing in this group today.", known: Container | None = None) -> str:
    """`known`: the symbols that have a page; the others are written without a link."""
    pills = "".join(pill_link(symbol, meta, known is None or symbol in known) for symbol, meta in items)
    if not pills:
        return f'<div class="ws-note">{esc(empty)}</div>'
    return f'<div class="ws-chips">{pills}</div>'


# --- cards and shelves ------------------------------------------------------


def card(inner: str) -> str:
    return f'<div class="ws-card">{inner}</div>'


def calendar_table(grid: pd.DataFrame, label: str) -> str:
    """Years down, months across, each cell tinted by its sign and size. The figure carries its sign too."""
    top = max(float(grid.iloc[:, :12].abs().max().max() or 0), 1.0)

    def cell(value: Any, whole: bool) -> str:
        value = to_float(value)
        if not math.isfinite(value):
            return "<td></td>"
        share = 0 if whole else round(6 + 26 * min(abs(value) / top, 1))
        tint = f"color-mix(in srgb,var({'--up' if value > 0 else '--down'}) {share}%,#fff)" if share and value else "none"
        text = f"{value:+.1f}"
        return f'<td style="background:{tint}">{f"<b>{text}</b>" if whole else text}</td>'

    head = "".join(f'<th scope="col">{esc(c)}</th>' for c in grid.columns)
    body = "".join(f'<tr><th scope="row">{esc(year)}</th>' + "".join(cell(v, i == 12) for i, v in enumerate(row)) + "</tr>"
                   for year, row in zip(grid.index, grid.to_numpy()))
    return (f'<div class="ws-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table class="ws-cal"><thead><tr><th scope="col">%</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def section_title(title: str, link: str = "", href: str = "") -> str:
    link_html = f'<a class="ws-more" target="_self" href="{href}">{esc(link)}</a>' if link else ""
    return f'<div class="ws-h2-row"><h2 class="ws-h2">{esc(title)}</h2>{link_html}</div>'


def stat_card(label: str, value: str, suffix: str = "", note: str = "", tone: str = "", swatch: str = "") -> str:
    """One headline figure. ``tone`` is "up", "down" or ""; ``swatch`` ties it to a chart line."""
    suffix_html = f"<small>{esc(suffix)}</small>" if suffix else ""
    note_html = f'<div class="ws-stat-note">{esc(note)}</div>' if note else ""
    return (
        f'<div><div class="ws-stat-label">{dot(swatch) if swatch else ""}{esc(label)}</div>'
        f'<div class="ws-stat-value {tone}">{esc(value)}{suffix_html}</div>{note_html}</div>'
    )


def stat_row(cards: Iterable[str]) -> str:
    return f'<div class="ws-stat-row">{"".join(cards)}</div>'


def fact_grid(items: Iterable[tuple[str, str]]) -> str:
    """Compact label / value pairs in columns. Values are ready HTML."""
    return '<div class="ws-facts">' + "".join(
        f"<div><span>{esc(label)}</span><span class=\"num\">{value}</span></div>" for label, value in items
    ) + "</div>"


#: What each Stage means, in the order a trend passes through them.
STAGE_MEANING = {
    "Stage 2": "above a rising 30-week MA",
    "Stage 3": "was rising, now stalling",
    "Stage 4": "below a falling 30-week MA",
    "Stage 1": "was falling, now steadying",
}


def stage_bar(stage_counts: dict[str, int], links: bool = True) -> str:
    """The four Stages as one bar, each part sized by its number of stocks.

    Widths are shares of the stocks that have a Stage; callers say in words how
    many do not.
    """
    total = sum(int(stage_counts.get(key, 0)) for key in STAGE_MEANING)
    if total <= 0:
        return missing_notice("No stages yet", "No stock in this group has enough history.")
    parts, keys = [], []
    for key, meaning in STAGE_MEANING.items():
        count = int(stage_counts.get(key, 0))
        share = count / total * 100
        if count:
            inside = f"{share:.0f}%" if share >= 8 else ""
            ink = "color:var(--ink);" if key == "Stage 3" else ""
            parts.append(
                f'<div style="flex:{count} 1 0"><div class="fill" style="{ink}background:{stage_color(key)}">{inside}</div></div>'
            )
        inner = f"<b>{dot(stage_color(key))}{esc(stage_display(key).split(' · ')[1])} {count:,}</b>{esc(meaning)}"
        keys.append(
            f'<a target="_self" href="{query_href(view="Screener", stage=key)}">{inner}</a>' if links else f"<div>{inner}</div>"
        )
    return f'<div class="ws-stages" aria-hidden="true">{"".join(parts)}</div><div class="ws-stage-key">{"".join(keys)}</div>'


def bar_rows(items: Iterable[tuple[str, float, str]], low: bool = False) -> str:
    """Ranked bars on a 0-100 scale. Items are (label, value, href)."""
    return "".join(
        f'<a class="ws-bar{" low" if low else ""}" target="_self" href="{href}"><span class="sym" title="{esc(label)}">{esc(label)}</span>'
        f'<span class="t"><i style="width:{min(100.0, max(0.0, value)):.0f}%"></i></span><span class="v">{value:.0f}</span></a>'
        for label, value, href in items if math.isfinite(value)
    )


def change_row(label: str, count: int, items: Iterable[Any], limit: int = 5) -> str:
    """One 'what changed' line: how many, what, and the first few stocks."""
    items = list(items)
    names = "".join(f'<a target="_self" href="{stock_href(s)}"><span class="sym">{esc(s)}</span></a>' for s in items[:limit])
    more = f"and {len(items) - limit} more" if len(items) > limit else ""
    return f'<div class="ws-change"><span class="n">{count}</span><span class="l">{esc(label)}</span><span class="s">{names}{more}</span></div>'


#: What a condition can be: css class, spoken label, mark. None: the stock is too new to tell.
MARKS = {True: ("up", "met", "✓"), False: ("down", "not met", "✕"), None: ("", "too little history to tell", DASH)}


def checklist(items: Sequence[tuple[str, bool | None]]) -> str:
    """Evidence checklist with a mark per condition."""
    out = []
    for label, passed in items:
        tone, spoken, mark = MARKS[passed]
        out.append(f'<div class="ws-check{"" if passed else " off"}"><span class="ws-check-mark {tone}" role="img" aria-label="{spoken}">{mark}</span>'
                   f"<span>{esc(label)}</span></div>")
    if any(passed is None for _, passed in items):
        out.append(f'<div class="ws-note" style="margin-top:8px">{DASH} means too little price history to tell yet, so it is not a fail.</div>')
    return "".join(out)


def met_count(items: Sequence[tuple[str, bool | None]]) -> tuple[int, int]:
    """How many conditions are met, and how many cannot be told yet."""
    answers = [passed for _, passed in items]
    return answers.count(True), answers.count(None)


#: Tone for a boolean condition. "good" means True is favourable evidence,
#: "warn" means True is a caution, "neutral" means True carries no valence.
STATE_TONES = {
    "good": (POSITIVE, "var(--up-bg)"),
    "warn": ("#8a5800", "var(--amber-bg)"),
    "bad": (NEGATIVE, "var(--down-bg)"),
    "neutral": ("var(--sub)", "var(--track)"),
}


def tag(text: str) -> str:
    """A small dark label beside a name, for the one that matters most."""
    return f'<span class="ws-state ws-tag">{esc(text)}</span>'


def state_pill(value: Any, tone: str = "good", yes: str = "Yes", no: str = "No") -> str:
    """Render a boolean condition as a pill coloured by what it means.

    A flat "Yes" loses the distinction between confirmation and a warning: a
    confirmed breakout and a distribution warning are not the same kind of Yes.
    Only the meaningful state is coloured; its absence stays neutral.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return f'<span class="ws-state" style="background:var(--track);color:var(--faint)">{DASH}</span>'
    active = bool(value)
    color, background = STATE_TONES[tone if active else "neutral"]
    return f'<span class="ws-state" style="background:{background};color:{color}">{esc(yes if active else no)}</span>'


def evidence_card(title: str, rows: Sequence[tuple[str, str, str]]) -> str:
    """A titled block of label / value rows, each with its definition beneath.

    Replaces a flat field-value dump: the reader can see which measure a number
    belongs to, and what it means, without consulting the methodology page.
    """
    body = "".join(
        f'<div class="ws-ev"><div class="ws-ev-label">{esc(label)}'
        f'<div class="ws-ev-note">{esc(note)}</div></div>'
        f'<div class="ws-ev-value num">{value}</div></div>'
        for label, value, note in rows
    )
    return card(f'<div class="ws-card-title">{esc(title)}</div>{body}')


def evidence_grid(cards: Iterable[str]) -> str:
    return f'<div class="ws-ev-grid">{"".join(cards)}</div>'


def signal_note(kind: str, text: str) -> str:
    """A WAIT / conflict / caution note. Absent notes render nothing at all."""
    if not text:
        return ""
    title, tone = {"wait": ("Waiting for", "warn"), "conflict": ("Signals disagree", ""), "caution": ("Caution", "warn")}[kind]
    return f'<div class="ws-signote"><b class="{tone}">{title}</b>{esc(text)}</div>'


def missing_notice(title: str, detail: str) -> str:
    """Explicit unavailability. Never a zero, never a placeholder number."""
    return f'<div class="ws-missing"><b>{esc(title)}</b><br>{esc(detail)}</div>'


# --- the dense screener table ----------------------------------------------

#: Column key -> (header, right-aligned, hidden on a phone, what it means)
SCREENER_COLUMNS = {
    "symbol": ("Stock", False, False, ""),
    "price": ("Price", True, True, "Last close"),
    "day": ("1 day", True, True, "Change from the close before"),
    "trend": ("3 months", False, True, "Closing prices over the last 63 sessions"),
    "r3m": ("3M", True, False, "Return over 3 calendar months"),
    "r12m": ("1Y", True, True, "Return over 12 calendar months"),
    "rs": ("RS", False, False, "Relative strength: 99 is stronger than almost every other stock, 1 weaker"),
    "range": ("52-week range", False, True, "Where the price sits between its 52-week low and high"),
    "industry": ("Industry", False, True, "NSE's own industry field"),
    "stage": ("Stage", False, True, "Where the price sits against its 30-week MA"),
    "ext": ("From 30-week MA", True, True, "How far the price is above or below its 30-week MA. Amber beyond +20%"),
    "ud": ("Up/down volume", True, True, "Volume on rising days over volume on falling days, 50 sessions. Above 1.3 is accumulation (buying), below 0.7 distribution (selling)"),
    "volume": ("Relative volume", True, True, "Last session's volume against the average of the 50 before"),
    "slope": ("30-week MA slope", True, True, "Change in the 30-week moving average over 10 sessions"),
    "evidence": ("Conditions met", False, False, "How many of the four setup conditions the stock meets"),
    "rsline": ("RS line", False, True, "Price against the Nifty 500. \u201cNew high before price\u201d: the line is at a 52-week high and the price is not yet"),
    "contraction": ("Contraction", True, True, "Size of recent price swings against the start of the base. 0.60\u00d7 or less is tight"),
    "dryup": ("Volume dry-up", True, True, "Last 10 sessions against the 50 before. 0.80\u00d7 or less is quiet"),
    "pivot": ("To pivot", True, False, "Distance up to the pivot, the highest high of the last 50 sessions"),
    "template": ("Trend template", True, True, "Minervini's trend template: conditions met out of 8, or fewer for a stock too new to be tested on all"),
    "readiness": ("Readiness", False, False, "Stage 1 stocks only: conditions met out of 5"),
    "place": ("RS rank", True, False, "Rank by RS among stocks near their 52-week high"),
    "action": ("Action", False, False, "The label the rules give. See Guide"),
}
DEFAULT_COLUMNS = ("symbol", "price", "day", "trend", "r3m", "r12m", "rs", "range", "stage", "action")
TREND_COLUMNS = ("symbol", "price", "rs", "ext", "slope", "volume", "ud", "range", "stage", "action")
PATTERN_COLUMNS = ("symbol", "price", "rs", "rsline", "contraction", "dryup", "pivot", "template", "stage", "action")

#: The setup lists. They omit Action: §11 assigns every Stage 1 stock the same
#: label, so showing it beside a readiness ranking would imply the label were
#: varying with the score. It is not.
SETUP_COLUMNS = ("symbol", "price", "trend", "rs", "rsline", "contraction", "dryup", "pivot", "stage")
READY_COLUMNS = ("symbol", "price", "trend", "rs", "readiness", "contraction", "dryup", "pivot")
STACKED_COLUMNS = ("symbol", "price", "trend", "rs", "evidence", "contraction", "dryup", "pivot", "stage")
#: The Next in line list. Action is shown because the list and the label can disagree.
NEXT_COLUMNS = ("symbol", "place", "price", "trend", "rs", "ext", "pivot", "stage", "action")

#: The four published pre-breakout conditions, in the order the Setups view
#: lists them. Evidence is how many a stock satisfies at once.
SETUP_CONDITIONS = (
    ("Trend template", "Trend_Template_Pass"),
    ("RS line new high before price", "RS_Line_NH_Before_Price"),
    ("VCP", "VCP_Setup"),
    ("Stage 1 ready", "Stage1_Readiness"),
)


def _toned(text: str, tone: str = "") -> str:
    return f'<span class="num {tone}">{text}</span>' if tone else text


def _marks(filled: int, total: int, title: str) -> str:
    marks = "".join(f'<i class="on"></i>' if i < filled else "<i></i>" for i in range(total))
    return f'<span title="{esc(title)}"><span class="ws-marks" aria-hidden="true">{marks}</span><span class="num">{filled}/{total}</span></span>'


def _cell(key: str, row: pd.Series, trend: Sequence[float] | None, day: Any) -> str:
    missing = f'<span class="dim">{DASH}</span>'
    if key == "symbol":
        return symbol_cell(row.get("Symbol"), row.get("Company Name"))
    if key == "industry":
        return f'<span class="ws-clip" title="{esc(row.get("Industry"))}">{esc(row.get("Industry"))}</span>'
    if key == "price":
        return fmt_price(row.get("Close"))
    if key == "trend":
        return sparkline(trend) if trend is not None else missing
    if key == "rs":
        return rs_cell(row.get("RS_Score"))
    if key == "stage":
        return stage_cell(row.get("Stage"))
    if key == "action":
        return action_chip(row.get("Action"))
    if key == "range":
        return range_track(row.get("Low_52W"), row.get("Close"), row.get("High_52W"))
    if key == "rsline":
        if bool(row.get("RS_Line_NH_Before_Price")):
            return '<b class="up">New high before price</b>'
        return "New high" if bool(row.get("RS_Line_At_High")) else missing

    field = {
        "place": "RS_Place", "ud": "U_D", "ext": "Ext_Pct", "r3m": "R3M", "r12m": "R12M", "volume": "Volume_Ratio",
        "slope": "MA_30W_Slope_10S_Pct", "contraction": "Contraction_Ratio", "dryup": "Volume_DryUp",
        "pivot": "Pct_To_Pivot", "template": "Trend_Template_Score", "evidence": "Setup_Evidence",
        "readiness": "Stage1_Readiness",
    }.get(key)
    value = to_float(day) if key == "day" else to_float(row.get(field))
    if math.isnan(value):
        return missing
    if key in ("day", "r3m", "r12m"):
        return signed(fmt_return(value), value)
    if key == "place":
        return f"{int(value)}"
    if key == "ud":
        return _toned("∞" if math.isinf(value) else f"{value:.2f}×", "up" if value > 1.3 else ("down" if value < 0.7 else ""))
    if key == "ext":
        return _toned(fmt_pct(value), "warn") if value > 20 else signed(fmt_pct(value), value)
    if key == "slope":
        return signed(fmt_pct(value), value)
    if key == "volume":
        return _toned(f"{value:.2f}×", "up" if value > 1.5 else "")
    if key == "contraction":
        return _toned(f"{value:.2f}×", "up" if value <= 0.60 else "")
    if key == "dryup":
        return _toned(f"{value:.2f}×", "up" if value <= 0.80 else "")
    if key == "pivot":
        return _toned("Above", "up") if value < 0 else _toned(f"+{value:.1f}%", "up" if value <= 3.0 else "")
    if key == "template":
        known = sum(signal_card.answer(row, f) is not None for f in signal_card.NEEDS if f.startswith("TT"))
        return _toned(f"{int(value)}/{known}", "up" if value == 8 else "")
    if key == "evidence":
        return _marks(int(value), len(SETUP_CONDITIONS), "Setup conditions met")
    if key == "readiness":
        return _marks(int(value), 5, "Stage 1 conditions met")
    return missing


def table(columns: Sequence[tuple[str, bool]], rows: Iterable[Sequence[str] | str], label: str,
          hide: Sequence[int] = (), help: Sequence[str] = (), active: int | None = None) -> str:
    """The one table on the site. Columns are (title, right-aligned); cells are ready HTML.

    The first cell of a row is its header and stays put when the table scrolls
    sideways. ``hide`` lists the columns left out on a phone. A row that is only a
    string is a small heading over the rows after it.
    """
    def attrs(i: int, extra: str = "") -> str:
        names = " ".join(filter(None, ["right" if columns[i][1] else "", "col-hide-sm" if i in hide else "", extra]))
        return f' class="{names}"' if names else ""

    head = "".join(
        f'<th scope="col"{attrs(i, "active" if i == active else "")}'
        + (f' title="{esc(help[i])}"' if len(help) > i and help[i] else "") + f">{esc(title)}</th>"
        for i, (title, _) in enumerate(columns)
    )
    body = "".join(
        f'<tr class="ws-group"><th scope="rowgroup" colspan="{len(columns)}">{esc(row)}</th></tr>' if isinstance(row, str) else "<tr>" + "".join(
            f'<th scope="row"{attrs(i)}>{cell}</th>' if i == 0 else f"<td{attrs(i)}>{cell}</td>" for i, cell in enumerate(row)
        ) + "</tr>"
        for row in rows
    )
    return (
        f'<div class="ws-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table class="ws-table">'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def screener_table(
    frame: pd.DataFrame,
    trends: dict[str, Sequence[float]] | None = None,
    columns: Sequence[str] | None = None,
    sorted_by: str | None = None,
    days: dict[str, float] | None = None,
    label: str = "Stocks",
) -> str:
    """Render a list of stocks.

    ``trends`` maps symbol to a short close series for the sparkline column and
    ``days`` to its last one-session return; a symbol without one shows an em
    dash rather than a fabricated value.
    """
    if frame.empty:
        return missing_notice("No stocks match these filters.", "Remove a filter to see more.")
    keys = list(columns or DEFAULT_COLUMNS)
    rows = []
    for _, row in frame.iterrows():
        symbol = str(row.get("Symbol"))
        rows.append([_cell(k, row, (trends or {}).get(symbol), (days or {}).get(symbol)) for k in keys])
    return table(
        [SCREENER_COLUMNS[k][:2] for k in keys], rows, label,
        hide=[i for i, k in enumerate(keys) if SCREENER_COLUMNS[k][2]],
        help=[SCREENER_COLUMNS[k][3] for k in keys],
        active=keys.index(sorted_by) if sorted_by in keys else None,
    )


def industry_table(frame: pd.DataFrame) -> str:
    """Industries with their typical RS, share in an uptrend and 3-month return."""
    rows = []
    for _, row in frame.iterrows():
        name = row.get("Industry")
        stocks = int(to_float(row.get("Stocks")))
        rows.append([
            f'<a class="ws-name" target="_self" href="{query_href(view="Industries", industry=name)}"><span class="sym">{esc(name)}</span></a>',
            f"{stocks:,}",
            rs_cell(row.get("Median_RS")),
            fmt_pct(row.get("Participation_Pct"), digits=0, signed=False),
            signed(fmt_return(row.get("Median_R3M")), row.get("Median_R3M")),
            f"{int(to_float(row.get('Stage2')))}",
            f"{int(to_float(row.get('Near_High')))}",
        ])
    return table(
        [("Industry", False), ("Stocks", True), ("Median RS", False), ("% above 30-week MA", True), ("Median 3M", True),
         ("In Stage 2", True), ("Near 52-week high", True)],
        rows, "Industries", hide=(1, 5, 6),
        help=("", "", "The middle stock's relative strength", "Share of the industry's stocks above their own 30-week moving average",
              "The middle stock's 3-month return", "", "Within 3% of the 52-week high"),
    )


def price_chart_payload(frame: pd.DataFrame) -> list[dict]:
    """Serialize a trend frame for the charting library."""
    payload = []
    for stamp, row in frame.iterrows():
        entry = {"time": pd.Timestamp(stamp).strftime("%Y-%m-%d")}
        for key in ("Close", "MA_10W", "MA_30W"):
            value = to_float(row.get(key))
            if math.isfinite(value):
                entry[key] = value
        payload.append(entry)
    return payload
