"""RS-Stages: relative strength and stages for NSE stocks.

Presentation layer only. Every number rendered here comes from the validated
repository snapshot published by the Real Data Research Audit; this module
performs no locked calculation of its own. Filters change what is displayed,
never what was computed.

The site has five sections (SECTIONS) over the pages in VIEWS, plus the stock
page, which is reached from the search box and from every stock name. Any page
opens directly with ``?view=…``; ``symbol``, ``industry`` and ``stage`` narrow it.
"""
from __future__ import annotations

import logging
import math
import pathlib
import re
import sys

import numpy as np
import pandas as pd
import streamlit as st


@st.cache_resource(show_spinner=False, max_entries=1)
def use_current_files(files: tuple) -> None:
    """Forget the loaded copies of our own files, once each time those files change.

    An update reaches the running site without a restart. This script is read again on every visit, but the files it imports
    are kept from the first visit, so a new page could run on old code and fail. Streamlit makes simultaneous visitors wait
    for one call, so the files are never dropped twice for the same update.
    """
    for name in [name for name in sys.modules if name.split(".")[0] == "rs_stages"]:
        sys.modules.pop(name, None)


_now = logging.makeLogRecord({})
_started = _now.created - _now.relativeCreated / 1000   # when this server began
if _changed := tuple(sorted((str(path), path.stat().st_mtime_ns) for path in (pathlib.Path(__file__).parent / "rs_stages").rglob("*.py")
                            if path.stat().st_mtime > _started)):
    use_current_files(_changed)

from rs_stages import buy_list, climb, live_test, prices, record, signal_card
from rs_stages.market import breadth_snapshot, industry_leadership
from rs_stages.movers import rs_movers, transitions
from rs_stages.quant import TREND_TEMPLATE_RISING_SESSIONS, ma_10w_series, ma_30w_series
from rs_stages.screener import TREND_HEALTH_CONDITIONS, TREND_TEMPLATE_CONDITIONS, next_in_line
from rs_stages.ui import charts, dispatch, theme
from rs_stages.ui import components as ui
from rs_stages.ui.loaders import load_price_panel, load_snapshot, panel_matches
from rs_stages.ui.theme import (
    fmt_date,
    fmt_inr,
    fmt_number,
    fmt_pct,
    fmt_price,
    fmt_ratio,
    fmt_return,
    fmt_rs,
    stage_color,
    stage_display,
    to_float,
)

st.set_page_config(page_title="Surge · NSE stock strength", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")
st.markdown(theme.stylesheet(), unsafe_allow_html=True)

VIEWS = ["Dashboard", "Setups", "Screener", "Industries", "Market", "Movers", "Stock", "Track record", "Surge", "Surge portfolio", "BUY portfolio", "Live test", "Methodology"]
SECTIONS = {
    "Today": ["Dashboard"],
    "Stocks": ["Screener", "Setups"],
    "Market": ["Market", "Industries", "Movers"],
    "Portfolios": ["Track record", "Surge portfolio", "Surge", "BUY portfolio", "Live test"],
    "Guide": ["Methodology"],
}
SECTION_OF = {view: section for section, views in SECTIONS.items() for view in views}
#: Every paper portfolio with a record: key -> name. The keys are used in links. MAIN is the one that matters; the rest are experiments beside it.
MAIN = "Surge"
VARIANTS = {
    "Surge weekly": ("weekly", "Surge weekly rebalance", "It keeps only the 20 strongest stocks and is rebalanced weekly instead of monthly."),
    "Half cash": ("half", "Surge with 200-DMA cash filter", "It holds what Surge holds. When the Nifty 500 ends a week below its 200-day moving average (200-DMA), half the money moves to cash. "
                  "It goes back in once the index ends a week above it. The cash earns nothing here."),
}
#: The portfolio of the site's own BUY list. Not plain "BUY": in an address that already means a filter.
BUYS = "BUY list"
BOOKS = {"Surge": "Surge portfolio"} | {k: name for k, (_, name, _) in VARIANTS.items()} | {BUYS: "BUY portfolio"} | {k: name for k, (name, _) in live_test.RULES.items()}
#: Names short enough for a button, a table head and a file. The rest use their key.
SHORT = {"Half cash": "Surge 200-DMA filter"}
#: Pages whose numbers come from the paper portfolios' own daily jobs.
PORTFOLIO_VIEWS = {"Track record", "Surge portfolio", "BUY portfolio", "Live test"}
#: Addresses used before the pages were renamed, so saved links still open.
OLD_VIEWS = {"Clean Climb": "Surge", "Climb portfolio": "Surge portfolio"}
#: Page names as shown. The keys are the addresses older links already use.
PAGE_NAMES = {"Screener": "All stocks", "Market": "Overview", "Movers": "What changed", "Surge": "Surge scores"}
STAGE_ORDER = ["Stage 2", "Stage 3", "Stage 4", "Stage 1"]
ACTION_ORDER = ["BUY★", "BUY", "HOLD", "WAIT", "WATCH★", "WATCH", "REDUCE", "SELL", "AVOID"]
PAGE_SIZE = 50
#: Rows shown before the rest of a list moves behind an expander.
MOVERS_INLINE = 25
#: An industry with fewer stocks says more about one company than about the industry.
MIN_INDUSTRY = 5


def write(markup: str) -> None:
    """Inject an HTML fragment as one block.

    Blank lines are stripped because CommonMark would otherwise end the HTML
    block there and render the remainder of the fragment as literal text.
    """
    st.markdown(theme.collapse_blank_lines(markup), unsafe_allow_html=True)


@st.cache_data(ttl=1800, show_spinner="Loading today's data…")
def cached_snapshot():
    """The committed snapshot. Small enough to serialise on every rerun."""
    return load_snapshot()


@st.cache_resource(ttl=1800, max_entries=1, show_spinner="Loading price history…")
def _panel(day):
    """The price panel for the snapshot of `day`, loaded once and held by reference.

    A new snapshot loads a new panel. The time limit is for a visit in the seconds between the two being published.

    Deliberately cache_resource, not cache_data: cache_data serialises its value
    on every rerun, and the panel is by far the largest artifact. A problem
    reading it costs a page its charts and one-day changes, never the page.
    """
    panel, error = load_price_panel()
    if panel is not None:
        mismatch = panel_matches(panel, cached_snapshot().research)
        if mismatch:
            return None, mismatch
    return panel, error


def cached_panel():
    return _panel(cached_snapshot().decision_date)


@st.cache_resource(ttl=1800, max_entries=2, show_spinner=False)
def _sparklines(day, sessions: int):
    panel, _ = cached_panel()
    return {} if panel is None else panel.tails(sessions)


def cached_sparklines(sessions: int = 63):
    """Trailing closes per symbol for the sparkline column."""
    return _sparklines(cached_snapshot().decision_date, sessions)


@st.cache_resource(ttl=1800, max_entries=1, show_spinner=False)
def _days(day) -> dict[str, float]:
    panel, _ = cached_panel()
    if panel is None:
        return {}
    last = panel.tails(2)
    return {s: v[1] / v[0] - 1 for s, v in last.items() if len(v) == 2 and v[0]}


def cached_days() -> dict[str, float]:
    """Each stock's return over its own latest session, from the published closes."""
    return _days(cached_snapshot().decision_date)


@st.cache_resource(ttl=1800, max_entries=1, show_spinner=False)
def _young(day) -> frozenset[str]:
    panel, _ = cached_panel()
    if panel is None:
        return frozenset()
    return frozenset(s for s, n in zip(panel.symbols, (~np.isnan(panel.close)).sum(axis=0)) if n < 200 + TREND_TEMPLATE_RISING_SESSIONS)


def can_test_200(rows: pd.DataFrame) -> pd.DataFrame:
    """Marks the stocks too new to have had a 200-DMA a month ago, so that no page says it is not rising."""
    young = _young(cached_snapshot().decision_date)
    return rows.assign(SMA_200_Before=[math.nan if s in young else 0.0 for s in rows["Symbol"]])


SNAP = cached_snapshot()
DATA = SNAP.research
BREADTH = breadth_snapshot(DATA)
INDUSTRIES = sorted(DATA["Industry"].dropna().astype(str).unique().tolist())
COMPANY = DATA.set_index("Symbol")["Company Name"].to_dict() if "Company Name" in DATA.columns else {}


# --- navigation -------------------------------------------------------------
# The address and the page stay in step both ways: a link, a bookmark or the Back
# button changes the page, and moving around changes the address.
def _address() -> tuple:
    return tuple(st.query_params.get(k) for k in ("view", "symbol", "industry", "stage", "list", "record"))


def _strongest() -> str:
    """The stock page needs a subject: the strongest stock the rules call a BUY."""
    ordered = DATA.sort_values("RS_Score", ascending=False)
    buys = ordered[ordered["Action"].astype(str).str.startswith("BUY")]
    names = (buys if len(buys) else ordered)["Symbol"].dropna().astype(str)
    return names.iloc[0] if len(names) else ""


state = st.session_state
if state.get("_address") != _address():
    view, symbol, industry, stage, ready_list, kept_record = _address()
    view = OLD_VIEWS.get(view, view)
    state["view"] = view if view in VIEWS else "Dashboard"
    symbol = (symbol or "").strip().upper()
    if symbol in COMPANY or (state["view"] == "Stock" and re.fullmatch(r"[\w&-]{1,20}", symbol)):
        state["symbol"] = symbol                    # an unknown one is said to be unknown; it never opens another stock
    elif state.get("symbol") not in COMPANY:
        state.pop("symbol", None)
    state["screener_industry"] = industry if industry in INDUSTRIES else "All"
    state["industry_pick"] = industry if industry in INDUSTRIES else "None"
    state["screener_stage"] = stage_display(stage) if stage in STAGE_ORDER else "All"
    if ready_list in BOOKS:
        state["record_book"] = ready_list
    if kept_record in ("live", "past"):
        state["record_kind"] = kept_record
    state["screener_preset"] = ready_list if ready_list in ("BUY", "SELL") else "All"
state.setdefault("symbol", _strongest())


def _open_section() -> None:
    if state["nav_section"]:
        state["view"] = SECTIONS[state["nav_section"]][0]


def _open_page() -> None:
    if state["nav_page"]:
        state["view"] = state["nav_page"]


def _open_stock() -> None:
    if state["find_stock"]:
        state["view"], state["symbol"] = "Stock", state["find_stock"]
        state["find_stock"] = None


VIEW = state["view"]
SECTION = SECTION_OF.get(VIEW)
state["nav_section"] = SECTION

with st.container(key="top", horizontal=True):
    write(
        '<a class="ws-brand" target="_self" href="?view=Dashboard">'
        '<svg width="34" height="34" viewBox="0 0 26 26" aria-hidden="true"><rect width="26" height="26" rx="6" fill="#14181f"/>'
        '<path d="M5 19h4v-4h4v-4h4V7h4" fill="none" stroke="#fff" stroke-width="2.4"/></svg>'
        '<span class="ws-wordmark">Surge<small>By Paresh Patel</small></span></a>'
    )
    st.segmented_control("Sections", list(SECTIONS), key="nav_section", on_change=_open_section, label_visibility="collapsed")
    with st.container(key="find"):
        st.selectbox(
            "Find a stock", sorted(COMPANY), index=None, key="find_stock", on_change=_open_stock,
            format_func=lambda s: f"{s} · {COMPANY[s]}", placeholder="Find a stock", label_visibility="collapsed",
        )
if SECTION and len(SECTIONS[SECTION]) > 1:
    state["nav_page"] = VIEW
    st.segmented_control(
        "Pages", SECTIONS[SECTION], key="nav_page", on_change=_open_page,
        format_func=lambda v: PAGE_NAMES.get(v, v), label_visibility="collapsed",
    )

wanted = {} if VIEW == "Dashboard" and not st.query_params.get("view") else {"view": VIEW}
if VIEW == "Stock":
    wanted["symbol"] = state["symbol"]
elif VIEW == OLD_VIEWS.get(st.query_params.get("view"), st.query_params.get("view")):
    wanted |= {k: st.query_params[k] for k in ("industry", "stage", "list", "record") if st.query_params.get(k)}
if dict(st.query_params) != wanted:
    st.query_params.from_dict(wanted)
state["_address"] = _address()


# --- shared fragments -------------------------------------------------------
CLOSE_ON = f"Prices are from the close on {fmt_date(SNAP.decision_date)}."


def heading(title: str, subtitle: str = "", tag: str = "") -> None:
    sub = f'<div class="ws-page-sub">{subtitle}</div>' if subtitle else ""
    write(f'<h1 class="ws-page-title">{ui.esc(title)}{" " + ui.tag(tag) if tag else ""}</h1>{sub}')


def section(title: str, link: str = "", href: str = "") -> None:
    write(ui.section_title(title, link, href))


def note(markup: str) -> None:
    write(f'<div class="ws-note">{markup}</div>')


def missing(key: str) -> bool:
    """Render the explicit unavailability notice for an artifact, if missing."""
    detail = cached_panel()[1] if key == "panel" else SNAP.missing.get(key)
    if not detail:
        return False
    titles = {
        "panel": "Price history is not published yet",
        "previous": "The previous day's data is not available",
        "breadth": "Market history is not published yet",
        "v21_fields": "This snapshot predates locked-spec v2.1",
        "v22_fields": "The setup measurements are not published yet",
        "v24_fields": "Waiting for the first run on the corrected formulas",
    }
    write(ui.missing_notice(titles.get(key, "Unavailable"), detail))
    return True


def draw(series: list[dict], element_id: str, height: int = 320) -> None:
    """Every chart on the site goes through here."""
    st.iframe(charts.line_chart(series, element_id=element_id, height=height), height=height + 4)


def points(frame: pd.DataFrame, column: str, digits: int = 2) -> list[dict]:
    """One column of a date-indexed frame as chart points; gaps are left out."""
    if column not in frame.columns:
        return []
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    return [{"time": f"{pd.Timestamp(d):%Y-%m-%d}", "value": round(float(v), digits)} for d, v in values.items()]


def stock_table(frame: pd.DataFrame, columns=None, sorted_by: str | None = None, label: str = "Stocks") -> None:
    write(ui.screener_table(can_test_200(frame), cached_sparklines(), columns=columns, sorted_by=sorted_by, days=cached_days(), label=label))


def stock_cell(symbol: str) -> str:
    """A portfolio's stock, linked only when this site has a page for it."""
    return ui.symbol_cell(symbol, COMPANY.get(symbol), symbol in COMPANY)


def stage_gap() -> str:
    """Why the four Stages do not add up to the whole index."""
    universe, placed = len(SNAP.universe), BREADTH["classified"]
    unpriced, new = universe - len(DATA), len(DATA) - placed
    parts = [f"{new} are too new to have a stage"] if new else []
    parts += [f"{unpriced} have no usable prices"] if unpriced else []
    tail = f" Of the rest, {' and '.join(parts)}." if parts else ""
    return f"{placed:,} of the {universe:,} stocks in the Nifty Total Market index have a stage.{tail}"


def flag(frame: pd.DataFrame, column: str) -> pd.Series:
    """A published yes/no field, False where it is missing."""
    if column not in frame.columns:
        return pd.Series(False, index=frame.index)
    return frame[column].fillna(False).astype(bool)


def warn_if_old(newest, what: str = "prices") -> None:
    """Say so when an update has been missed: the site then keeps its last good data."""
    if newest is None or pd.isna(newest) or not prices.is_old(newest):
        return
    advice = "Prices and labels may have changed since then." if what == "prices" else "Values may have changed since then."
    write(f'<div class="ws-missing ws-old" role="status"><b>Old {what}: last updated for the close on {fmt_date(newest)}</b><br>'
          f"A daily update was missed, or the market was closed for several days. {advice}</div>")


missing("v24_fields")
if VIEW not in PORTFOLIO_VIEWS:       # those check their own dates
    warn_if_old(SNAP.decision_date)


# --- Today ------------------------------------------------------------------
#: Movers groups on this page: (published label, plain wording).
BETTER = (
    ("Entered Stage 2 — Advancing", "entered Stage 2 (advancing)"),
    ("New breakout", "broke out on heavy volume"),
    ("Moved within 3% of the 52-week high", "came within 3% of a 52-week high"),
    ("Reclaimed the 10-week MA", "moved back above the 10-week MA"),
)
WORSE = (
    ("Left Stage 2 — Advancing", "left Stage 2 (no longer advancing)"),
    ("Entered Stage 4 — Declining", "entered Stage 4 (declining)"),
    ("New distribution warning", "show distribution (selling)"),
    ("Lost the 10-week MA", "fell below the 10-week MA"),
)


def breadth_frame() -> pd.DataFrame | None:
    return None if SNAP.breadth is None or SNAP.breadth.empty else SNAP.breadth.set_index("Date")


def page_dashboard() -> None:
    share = BREADTH["pct_above_ma_30w"]
    history = breadth_frame()
    lead = {
        "Broad": "Most stocks are above trend.",
        "Mixed": "The market is split.",
        "Narrow": "Most stocks are below trend.",
    }.get(BREADTH["regime"], "Today's market")
    left, right = st.columns([5, 6], gap="large", vertical_alignment="center")
    with left:
        then = ""
        if history is not None and len(history) > 21:
            before = float(history["Pct_Above_MA_30W"].iloc[-22])
            word = "up from" if share > before + 0.5 else "down from" if share < before - 0.5 else "about the same as the"
            then = f", {word} {before:.0f}% a month ago"
        write(
            f'<h1 class="ws-lead">{lead}</h1>'
            f'<div class="ws-lead-sub"><b style="color:var(--ink)">{fmt_pct(share, 0, signed=False)}</b> of stocks closed above their '
            f"30-week moving average (MA) on {fmt_date(SNAP.decision_date)}{then}.</div>"
        )
    with right:
        if history is None:
            missing("breadth")
        else:
            draw([{"data": points(history, "Pct_Above_MA_30W", 1), "name": "% of stocks above 30-week MA", "color": theme.STAGE_COLORS["Stage 2"],
                   "area": True, "unit": "%", "digits": 0}], "today", 260)

    lag_notice()
    write(ui.stage_bar(BREADTH["stages"]))
    note(f'<div style="margin-top:10px">{stage_gap()}</div>')

    section("Strongest stocks with a BUY label", "All BUY stocks", ui.query_href(view="Screener", list="BUY"))
    ranked = DATA.sort_values("RS_Score", ascending=False)
    buys = ranked[ranked["Action"].isin(["BUY", "BUY★"])]
    if buys.empty:
        write(ui.missing_notice("No stock has a BUY label today", "A BUY needs Stage 2, RS of 80 or more and a price above the 50-DMA."))
    else:
        stock_table(buys.head(10), ("symbol", "price", "day", "trend", "r3m", "r12m", "rs", "range", "industry", "action"), "rs", "Strongest stocks with a BUY label")
        note('<div style="margin-top:10px">A list to study, not advice. These stocks have already risen a lot, so they overlap with any momentum '
             "portfolio. BUY★ means the stock broke out in the last 10 sessions, with no other breakout in the 10 before, and is 0 to 5% above its pivot, the price it broke out from.</div>")

    section("What changed since the last close", "Every change", "?view=Movers")
    groups = {} if SNAP.previous is None else transitions(DATA, SNAP.previous)
    if SNAP.previous is None:
        missing("previous")
    else:
        for column, title, wanted_groups in zip(st.columns(2, gap="large"), ("Got stronger", "Got weaker"), (BETTER, WORSE)):
            rows = "".join(
                ui.change_row(text, len(groups[key]["rows"]), groups[key]["rows"]["Symbol"]) for key, text in wanted_groups if key in groups
            )
            with column:
                write(f'<div class="ws-h3">{title}</div>' + (rows or '<div class="ws-note">Nothing today.</div>'))

    section("Industries", "All industries", "?view=Industries")
    industries = industry_leadership(DATA)
    if not industries.empty:
        industries = industries[industries["Stocks"] >= MIN_INDUSTRY]
        rows = [(r.Industry, to_float(r.Median_RS), ui.query_href(view="Industries", industry=r.Industry)) for r in industries.itertuples()]
        for column, title, part, low in zip(st.columns(2, gap="large"), ("Strongest", "Weakest"), (rows[:6], rows[-6:][::-1]), (False, True)):
            with column:
                write(f'<div class="ws-h3">{title}</div>' + ui.bar_rows(part, low))
        note(f"Median RS (relative strength, 1 to 99): the middle stock of each industry. Industries with fewer than {MIN_INDUSTRY} stocks are left out here.")

    section("Paper portfolios", "Track record", ui.query_href(view="Track record"))
    note(portfolio_line())
    _manual_trigger_control()


#: Every paper portfolio was bought at this close.
SINCE = "31 Dec 2026"
ONLY_BOUGHT = f"The stocks were bought at the close on {SINCE}, so this is only trading costs so far, and the index counts as 0%."


def since_bought(track: pd.DataFrame) -> pd.DataFrame:
    """A live record from the evening of the purchase, so that its costs do not read as a fall in prices."""
    return track.iloc[1:] if len(track) > 1 else track


def finished_months(track: pd.DataFrame) -> pd.DataFrame:
    """A live record up to the end of its last whole month."""
    last = track.index[-1]
    return track if climb.month_end(last)[1] <= last else track[track.index < last.replace(day=1)]


def next_check(day: pd.Timestamp) -> str:
    """When a weekly portfolio is next looked at, for a record that ends on `day`."""
    left = pd.bdate_range(day + pd.Timedelta(days=1), climb.friday(day)).difference(climb._closed())
    return f"Next check: after the last close of the week ending {fmt_date(climb.friday(day))}." if len(left) else "This week's last close is in, so any trade it calls for is made at the next session's close."


def only_bought(track: pd.DataFrame) -> bool:
    """Whether the record holds the money put in and the evening of the purchase, and no price has moved since."""
    return len(track) == 2


def portfolio_line() -> str:
    track, live = climb.load()["track"], live_test.load()[1]
    if track is None or len(track) < 2:
        return "The Surge portfolio, the BUY portfolio and the six Live test lists start at the close on 31 Dec 2026. No real money is involved."
    now = track.iloc[-1]
    buys = buy_list.load()["track"]
    text = f"<b>Surge portfolio {now['monthly'] - 100:+.1f}%</b>"
    if buys is not None and len(buys) > 1:
        text += f" and BUY portfolio {buys.iloc[-1][buy_list.BOOK] - 100:+.1f}%"
    text += (f" since {SINCE}, against {now['all'] - 100:+.1f}% for the equal-weight universe and {now['nifty500'] - 100:+.1f}% for the Nifty 500 (price return).")
    if only_bought(track):
        return f"{text} {ONLY_BOUGHT} The six Live test lists were bought the same day. No real money is involved."
    if live is not None and len(live) > 1:
        beating = sum(live.iloc[-1][k] > live.iloc[-1]["universe"] for k in live_test.RULES)
        text += f" {beating} of the 6 Live test lists are beating their equal-weight universe."
    return text + " No real money is involved."


def lag_notice() -> None:
    """Dates are per stock: the provider updates larger names first, so some can lag by a session."""
    coverage = SNAP.date_coverage
    if not coverage.is_split:
        return
    dates = pd.to_datetime(DATA["Date"], errors="coerce")
    behind = DATA[dates.dt.normalize() != coverage.latest].sort_values("Symbol")
    items = list(zip(behind["Symbol"], dates[behind.index].dt.strftime("%d %b")))
    write(ui.missing_notice(
        "Not every stock is on today's close",
        f"{coverage.current_count:,} of {len(DATA):,} stocks are on {fmt_date(coverage.latest)}. The other {coverage.lagging_count:,} are still on "
        "an earlier close because the price provider is late with them (provider lag). Each stock's numbers are right for its own date.",
    ))
    with st.expander(f"The {len(items):,} stocks that are behind"):
        write(ui.pill_row(items))


def _manual_trigger_control() -> None:
    """A small, bottom-of-page control to re-run the audit on demand.

    Today only, by design: this triggers a real GitHub Actions run and a
    real git push, so it does not belong on every view. Never crashes the
    page it sits on — a missing secret, an unreachable API, or a bad token
    all degrade to a disabled control with a plain reason, not an exception.
    """
    try:
        status = dispatch.check_status(st.secrets)
    except Exception:
        return
    if not status.configured:
        return
    with st.expander("Data looks old? Refresh it"):
        st.caption(f"Runs the nightly update now. Shared by everyone on this site, at most once every {dispatch.COOLDOWN_MINUTES} minutes.")
        if st.button("Start the update", disabled=not status.can_dispatch, key="manual_trigger"):
            ok, message = dispatch.trigger_audit(st.secrets)
            (st.success if ok else st.error)(message)
        elif status.message:
            st.caption(status.message)


# --- All stocks ---------------------------------------------------------------
SORTS = {
    "RS (high to low)": ("RS_Score", False, "rs"),
    "RS (low to high)": ("RS_Score", True, "rs"),
    "3-month return": ("R3M", False, "r3m"),
    "1-year return": ("R12M", False, "r12m"),
    "Extension from 30-week MA": ("Ext_Pct", False, "ext"),
    "Up/down volume": ("U_D", False, "ud"),
    "Symbol (A–Z)": ("Symbol", True, "symbol"),
}

#: Ready-made lists. Each composes published fields only; none introduces a rule.
SCREENER_PRESETS = {
    "All": ("", lambda f: f),
    "All three authors": (
        "Stocks that meet all three authors' rules on the same day. Weinstein: above a rising 30-week MA, Mansfield RS above zero. O'Neil: RS 80 or more, "
        "up/down volume above 1.3, within 5% above a pivot broken in the last 10 sessions, with no other breakout in the 10 before. Minervini: all eight trend conditions. "
        "In our test these did no better than the BUY list.",
        lambda f: f[signal_card.all_three(f)],
    ),
    "BUY": (
        "Stage 2, RS 80 or more, above the 50-DMA. The backtest bought the 20 with the highest RS, not the whole list. "
        "BUY★ did not do clearly better than BUY.",
        lambda f: f[f["Action"].isin(["BUY", "BUY★"])],
    ),
    "SELL": ("Stage 4, or Stage 3 with RS below 50. For stocks you hold.", lambda f: f[f["Action"] == "SELL"]),
    "VCP": (
        "Volatility contraction pattern: Stage 2 stocks whose price swings over the last 50 sessions have shrunk to 0.60× or less and whose volume has dried to 0.80× or less, in at least 2 tighter steps and a base no deeper than 35%.",
        lambda f: f[flag(f, "VCP_Setup")],
    ),
    "RS line new high before price": (
        "The RS line (price against the Nifty 500) is at a 52-week high, or within 0.5% of it, while the price is still at least 5% below its own.",
        lambda f: f[flag(f, "RS_Line_NH_Before_Price")],
    ),
    "Trend template": (
        "All eight of Minervini's trend conditions. Three of the eight limits are provisional: they are untested on NSE history.",
        lambda f: f[flag(f, "Trend_Template_Pass")],
    ),
}
COLUMN_SETS = {"Returns": ui.DEFAULT_COLUMNS, "Trend and volume": ui.TREND_COLUMNS, "Price pattern": ui.PATTERN_COLUMNS}


def page_screener() -> None:
    heading("All stocks", f"The Nifty Total Market index at the close on {fmt_date(SNAP.decision_date)}. Open a stock by its name.")
    preset = st.segmented_control("List", list(SCREENER_PRESETS), key="screener_preset") or "All"

    with st.container(key="filters"):
        row = st.columns([3, 3, 2, 3])
    query = row[0].text_input("Search", placeholder="Symbol, company or industry", key="screener_query")
    industry = row[1].selectbox("Industry", ["All"] + INDUSTRIES, key="screener_industry")
    stage = row[2].selectbox("Stage", ["All"] + [stage_display(s) for s in STAGE_ORDER], key="screener_stage")
    sort_label = row[3].selectbox("Sort by", list(SORTS), key="screener_sort")
    with st.expander("More filters"):
        more = st.columns([4, 3, 3], vertical_alignment="center")
        actions = more[0].multiselect("Action", ACTION_ORDER, key="screener_action", placeholder="Any label")
        rs_low, rs_high = more[1].slider("RS between", 1, 99, (1, 99), key="screener_rs")
        liquid_only = more[2].toggle("Avg daily turnover above ₹5 Cr", key="screener_liquid", help="Average traded value of the last 20 sessions.")

    description, predicate = SCREENER_PRESETS[preset]
    view = predicate(DATA)
    if industry != "All":
        view = view[view["Industry"].astype(str) == industry]
    if stage != "All":
        view = view[view["Stage_Label"] == stage.split(" · ")[0]]
    if actions:
        view = view[view["Action"].isin(actions)]
    if (rs_low, rs_high) != (1, 99):
        view = view[pd.to_numeric(view["RS_Score"], errors="coerce").between(rs_low, rs_high)]
    if liquid_only:
        view = view[flag(view, "Liquid_UI_Filter")]
    if query and query.strip():
        text = view["Symbol"].astype(str) + " " + view["Industry"].astype(str)
        if "Company Name" in view.columns:
            text = text + " " + view["Company Name"].astype(str)
        view = view[text.str.upper().str.contains(query.strip().upper(), na=False, regex=False)]
    column, ascending, sort_key = SORTS[sort_label]
    if column in view.columns:
        view = view.sort_values(column, ascending=ascending, na_position="last")

    total, pages = len(view), max(1, math.ceil(len(view) / PAGE_SIZE))
    page = min(int(state.get("screener_page", 1)), pages)
    bar = st.columns([4, 5], vertical_alignment="center")
    with bar[0]:
        note(f"<b>{total:,}</b> {'stock' if total == 1 else 'stocks'}. {ui.esc(description)}")
    with bar[1]:
        columns = st.segmented_control("Columns", list(COLUMN_SETS), default="Returns", key="screener_columns", label_visibility="collapsed") or "Returns"
    stock_table(view.iloc[(page - 1) * PAGE_SIZE : page * PAGE_SIZE], COLUMN_SETS[columns], sort_key)

    foot = st.columns([2, 5, 3], vertical_alignment="bottom")
    if pages > 1:
        state["screener_page"] = page
        foot[0].number_input(f"Page, of {pages}", min_value=1, max_value=pages, step=1, key="screener_page")
    foot[2].download_button(f"Download all {total:,} (CSV)", view.to_csv(index=False).encode("utf-8"), file_name="rs-stages-stocks.csv",
                            mime="text/csv", key="screener_csv", width="stretch")
    if cached_panel()[0] is None:
        missing("panel")


# --- Industries -------------------------------------------------------------
INDUSTRY_SORTS = {
    "Median RS (high to low)": ("Median_RS", False),
    "Median RS (low to high)": ("Median_RS", True),
    "% above 30-week MA": ("Participation_Pct", False),
    "Median 3-month return": ("Median_R3M", False),
    "Number of stocks": ("Stocks", False),
    "Industry (A–Z)": ("Industry", True),
}


def page_industries() -> None:
    industries = industry_leadership(DATA)
    if industries.empty:
        heading("Industries")
        write(ui.missing_notice("No industry data", "The snapshot carries no Industry field."))
        return
    enough = industries[industries["Stocks"] >= MIN_INDUSTRY]
    top, bottom = enough["Industry"].iloc[0], enough["Industry"].iloc[-1]
    heading("Industries", f"{ui.esc(top)} is the strongest and {ui.esc(bottom)} the weakest, by median RS (relative strength). {CLOSE_ON}")

    controls = st.columns(2)
    sort_label = controls[0].selectbox("Sort by", list(INDUSTRY_SORTS), key="industry_sort")
    selected = controls[1].selectbox("Show stocks in", ["None"] + industries["Industry"].astype(str).tolist(), key="industry_pick")
    column, ascending = INDUSTRY_SORTS[sort_label]

    if selected != "None":
        members = DATA[DATA["Industry"].astype(str) == selected].sort_values("RS_Score", ascending=False, na_position="last")
        section(f"{selected}, {len(members):,} {'stock' if len(members) == 1 else 'stocks'}", "Filter them", ui.query_href(view="Screener", industry=selected))
        write(f'<div class="ws-h3">Stages in {ui.esc(selected)}</div>'
              + ui.stage_bar({s: int((members["Stage_Label"] == s).sum()) for s in STAGE_ORDER}, links=False))
        stock_table(members.head(PAGE_SIZE), sorted_by="rs", label=f"Stocks in {selected}")
        if len(members) > PAGE_SIZE:
            note(f"The {PAGE_SIZE} strongest are shown.")
        section("All industries")

    write(ui.industry_table(enough.sort_values(column, ascending=ascending, na_position="last")))
    few = industries[industries["Stocks"] < MIN_INDUSTRY]
    if len(few):
        with st.expander(f"{len(few)} industries with fewer than {MIN_INDUSTRY} stocks"):
            write(ui.industry_table(few))
            note("Too few stocks for a fair ranking, so they are kept apart.")


# --- Market -----------------------------------------------------------------
def page_market() -> None:
    history = breadth_frame()
    heading("Market breadth", "How many stocks are taking part in the market's move. It describes the market up to the last close; it does not predict direction. " + CLOSE_ON)
    cards = [ui.stat_card("% above 30-week MA", fmt_pct(BREADTH["pct_above_ma_30w"], 0, signed=False), note=f"{BREADTH['above_ma_30w']:,} stocks")]
    if BREADTH["has_ma_10w"]:
        cards.append(ui.stat_card("% above 10-week MA", fmt_pct(BREADTH["pct_above_ma_10w"], 0, signed=False), note=f"{BREADTH['above_ma_10w']:,} stocks"))
    cards += [
        ui.stat_card("Near a 52-week high", f"{BREADTH['near_52w_high']:,}", note="within 3% of it"),
        ui.stat_card("Breakouts today", f"{BREADTH['breakout']:,}", note="Stage 2, on heavy volume"),
        ui.stat_card("Distribution", f"{BREADTH['distribution']:,}", note="selling: up/down volume below 0.7"),
    ]
    write(ui.stat_row(cards))
    section("Stages")
    write(ui.stage_bar(BREADTH["stages"]))
    note(f'<div style="margin-top:10px">{stage_gap()}</div>')

    if history is None:
        missing("breadth")
        return
    section("Market breadth and the Nifty 500")
    index = points(history, "Benchmark_Close")
    draw(
        [
            {"data": points(history, "Pct_Above_MA_30W", 1), "name": "% above 30-week MA", "color": charts.SERIES[0], "unit": "%", "digits": 0},
            {"data": points(history, "Pct_Above_MA_10W", 1), "name": "% above 10-week MA", "color": charts.SERIES[1], "unit": "%", "digits": 0},
            {"data": index, "name": "Nifty 500 (lower panel)", "color": charts.INK, "digits": 0, "pane": 1},
        ],
        "breadth", 440 if index else 320,
    )
    note(f"{len(history)} sessions, each counted with what was known that day. The Nifty 500 follows 500 companies and the counts cover the "
         "whole Nifty Total Market index, so the two can part ways without anything being wrong.")
    if not index:
        write(ui.missing_notice("No index in this snapshot", "Only the share of stocks is drawn. The next nightly update should add the Nifty 500."))


# --- What changed -----------------------------------------------------------
RS_GROUP = "Largest RS changes"
CHANGE_NAMES = {
    "Entered Stage 2 — Advancing": "Entered Stage 2", "Left Stage 2 — Advancing": "Left Stage 2", "Entered Stage 4 — Declining": "Entered Stage 4",
    "New breakout": "Breakout", "Newly confirmed breakout": "Breakout confirmed", "Left the buy range": "Left buy range",
    "Reclaimed the 10-week MA": "Back above 10-week MA", "Lost the 10-week MA": "Below 10-week MA",
    "Moved within 3% of the 52-week high": "Near 52-week high", "Newly extended beyond 20%": "Extended",
    "New distribution warning": "Distribution", "Distribution warning cleared": "Distribution ended", "Action changed": "Action label changed",
}


def page_movers() -> None:
    if SNAP.previous_date is None:
        heading("What changed")
    else:
        heading("What changed", f"Between the closes on {fmt_date(SNAP.previous_date)} and {fmt_date(SNAP.decision_date)}.")
    if missing("previous"):
        return
    groups = transitions(DATA, SNAP.previous)
    movers = rs_movers(DATA, SNAP.previous, count=20)
    breakout, confirmed = groups.get("New breakout"), groups.get("Newly confirmed breakout")
    if breakout and confirmed and list(breakout["rows"]["Symbol"]) == list(confirmed["rows"]["Symbol"]):
        groups.pop("Newly confirmed breakout")
        breakout["description"] += " All of them also have up/down volume above 1.3, which confirms it."
    options = list(groups) + ([RS_GROUP] if len(movers) else [])
    if not options:
        write(ui.missing_notice("Nothing changed", "No stock changed stage, label or position between the two closes."))
        return
    counts = {k: len(v["rows"]) for k, v in groups.items()} | {RS_GROUP: len(movers)}
    if state.get("movers_group") not in options:
        state["movers_group"] = options[0]
    pick = st.segmented_control("Change", options, key="movers_group", format_func=lambda k: f"{CHANGE_NAMES.get(k, k)} ({counts[k]})") or options[0]

    if pick == RS_GROUP:
        note("RS is a rank against all other stocks, so this is a change in place, not a return.")
        write(ui.table(
            [("Stock", False), ("Before", True), ("Now", True), ("Change", True), ("Stage", False)],
            [[ui.symbol_cell(r["Symbol"], r.get("Company Name")), fmt_rs(r["RS_Previous"]), fmt_rs(r["RS_Score"]),
              ui.signed(f"{r['RS_Change']:+.0f}", r["RS_Change"]), ui.stage_cell(r["Stage"])] for _, r in movers.iterrows()],
            RS_GROUP, hide=(4,),
        ))
        return
    rows = groups[pick]["rows"]
    note(ui.esc(groups[pick]["description"]))
    write(change_table(rows.head(MOVERS_INLINE), pick))
    if len(rows) > MOVERS_INLINE:
        with st.expander(f"Show the remaining {len(rows) - MOVERS_INLINE:,}"):
            write(change_table(rows.iloc[MOVERS_INLINE:], pick))


def change_table(rows: pd.DataFrame, label: str) -> str:
    days = cached_days()
    if "Stage_To" in rows.columns:
        before, after = (lambda r: ui.stage_cell(r["Stage_From"])), (lambda r: ui.stage_cell(r["Stage_To"]))
    elif "Action_To" in rows.columns:
        before, after = (lambda r: ui.action_chip(r["Action_From"])), (lambda r: ui.action_chip(r["Action_To"]))
    else:
        before = after = None
    cells = [
        [ui.symbol_cell(r["Symbol"], r.get("Company Name"))]
        + ([before(r), after(r)] if before else [ui.stage_cell(r["Stage"])])
        + [ui.signed(fmt_return(days.get(r["Symbol"])), days.get(r["Symbol"])), ui.rs_cell(r["RS_Score"]),
           ui.signed(fmt_pct(r["Ext_Pct"]), r["Ext_Pct"]), f'<span class="ws-clip">{ui.esc(r["Industry"])}</span>']
        for _, r in rows.iterrows()
    ]
    middle = [("Before", False), ("Now", False)] if before else [("Stage", False)]
    size = 1 + len(middle)
    hide = ((1,) if before else ()) + (size, size + 2, size + 3)
    return ui.table([("Stock", False), *middle, ("1 day", True), ("RS", False), ("From 30-week MA", True), ("Industry", False)], cells, label, hide=hide)


# --- Stock ------------------------------------------------------------------
def page_stock() -> None:
    symbol = state["symbol"]
    match = can_test_200(DATA[DATA["Symbol"] == symbol])
    if match.empty:
        heading(symbol or "Stock")
        write(ui.missing_notice(f"{symbol} is not covered here", f"This site has pages for the {len(DATA):,} stocks of the Nifty Total Market index that have prices, and {symbol} is not one of them. "
                                "It may be a smaller company, or have left the index or changed its symbol. Use the search box at the top to find another.")
              if symbol else ui.missing_notice("No stock to show", "Use the search box at the top to find one."))
        return
    row = match.iloc[0].copy()
    company = row.get("Company Name")
    change = cached_days().get(symbol)
    change_html = f'<small>{ui.signed(fmt_return(change), change)} <span class="dim">1 day</span></small>' if change is not None else ""
    write(
        '<div class="ws-stock"><div>'
        f'<h1 class="ws-page-title">{ui.esc(company if pd.notna(company) else symbol)}</h1>'
        f'<div class="ws-page-sub">{ui.esc(symbol)} · {ui.esc(row.get("Industry"))} · close on {fmt_date(row.get("Date"))}</div></div>'
        f'<div class="ws-price num">{fmt_price(row.get("Close"))}{change_html}</div></div>'
    )
    action = str(row.get("Action", theme.DASH))
    action_color, action_bg = theme.action_style(action)
    write(
        f'<div class="ws-verdict" style="background:{action_bg}"><b style="color:{action_color}">{ui.esc(action)}</b>'
        f'<span>{ui.esc(row.get("Action_Reason", ""))}</span></div>'
    )

    ext = to_float(row.get("Ext_Pct"))
    conditions = [(label, signal_card.answer(row, field)) for field, label in TREND_TEMPLATE_CONDITIONS if field in row.index]
    met, early = ui.met_count(conditions)
    write(ui.fact_grid([
        ("Stage", ui.stage_cell(row.get("Stage"))),
        ("Relative strength (1–99)", fmt_rs(row.get("RS_Score"))),
        ("From 30-week MA", f'<span class="warn">{fmt_pct(ext)}</span>' if ext > 20 else ui.signed(fmt_pct(ext), ext)),
        ("Avg daily turnover", fmt_inr(row.get("AvgValue20"))),
        *((f"{label} return", ui.signed(fmt_return(row.get(key)), row.get(key)))
          for label, key in (("3-month", "R3M"), ("6-month", "R6M"), ("9-month", "R9M"), ("1-year", "R12M"))),
        ("52-week high", fmt_price(row.get("High_52W"))),
        ("52-week low", fmt_price(row.get("Low_52W"))),
        ("From 52-week high", ui.signed(fmt_pct(row.get("Pct_From_52W_High")), row.get("Pct_From_52W_High"))),
        ("Trend template", f"{met} of {len(conditions)}" + (f", {early} too early to tell" if early else "") if conditions else theme.DASH),
    ]))
    _stock_chart(symbol)

    section("Three ways to read it")
    note("Each box is one author's own test. A tick means the stock meets that condition today.")
    left, right = st.columns(2, gap="large")
    with left:
        write(_author_box("Weinstein", signal_card.weinstein_checklist(row), signal_card.weinstein_line(row)))
        write(_author_box("O'Neil", signal_card.oneil_checklist(row), signal_card.oneil_line(row)))
    if conditions:
        with right:
            write(_author_box("Minervini trend-template checklist", conditions, signal_card.minervini_line(row)))
            note("<b>Three of the trend template's eight thresholds are provisional</b>: the 52-week low, 52-week high and RS limits come from "
                 "Minervini's published template and have not been checked against NSE history.")

    # The one locked decision again, now that its evidence has been seen. Nothing new is computed.
    lines = [line for line in (signal_card.weinstein_line(row), signal_card.oneil_line(row), signal_card.minervini_line(row)) if line]
    left, right = st.columns(2, gap="large")
    if lines:
        with left:
            write(
                '<div class="ws-h2" style="margin:0 0 10px">Bottom line</div>'
                f'<div class="ws-note"><span class="ws-chip" style="background:{action_bg};color:{action_color}">{ui.esc(action)}</span> '
                f'{ui.esc(row.get("Action_Reason", ""))}<div style="margin-top:8px">' + "<br>".join(ui.esc(line) for line in lines)
                + '</div><div style="margin-top:8px">The label comes from Weinstein\'s stage plus O\'Neil\'s strength and buy range. '
                "Minervini's reading is context, not a vote.</div></div>"
            )
    notes = "".join([
        ui.signal_note("wait", signal_card.wait_note(row, action)),
        ui.signal_note("conflict", signal_card.conflict_note(row)),
        ui.signal_note("caution", sudden_fall(symbol, action)),
        ui.signal_note("caution", signal_card.caution_note(row)),
    ])
    if notes:
        with right:
            write('<div class="ws-h2" style="margin:0 0 6px">Where the readings interact</div>' + notes)
    with st.expander("All numbers for this stock"):
        write(_all_numbers(row))


#: Sessions a sudden fall stays on the stock's page: the stretch over which such stocks did worse in the test.
FALL_SHOWN = 63


def sudden_fall(symbol: str, action: str) -> str:
    """The warning about the stock's fastest two-session fall of the last three months, with its date."""
    panel = cached_panel()[0]
    history = None if panel is None else panel.series(symbol)
    if history is None or len(history) < 3:
        return ""
    moves = (history / history.shift(2) - 1).iloc[2:].tail(FALL_SHOWN) * 100
    told = signal_card.sudden_fall_note(round(float(moves.min()), 6), action)
    return told and f"{told} That fall was in the two sessions to {fmt_date(moves.idxmin())}; this note stays for {FALL_SHOWN} sessions."


def _author_box(title: str, conditions: list[tuple[str, bool | None]], conclusion: str) -> str:
    """One author's evidence: their own checklist and their own conclusion, nobody else's.

    The conclusion is not free text: signal_card.py builds it from the row's own
    values, so it can only name a criterion the checklist already shows as met.
    """
    met, early = ui.met_count(conditions)               # out of those a new stock can be tested on, as in the tables
    closing = f'<div class="ws-note" style="margin-top:10px">{ui.esc(conclusion)}</div>' if conclusion else ""
    return (
        f'<div class="ws-box"><div class="ws-card-title"><div>{ui.esc(title)}</div><span class="num">{met}/{len(conditions) - early}</span></div>'
        f"{ui.checklist(conditions)}{closing}</div>"
    )


def _all_numbers(row: pd.Series) -> str:
    """Every published field behind the page, each with its definition."""
    health = [(label, signal_card.answer(row, field)) for field, label in TREND_HEALTH_CONDITIONS if field in row.index]
    ma30, close = to_float(row.get("MA_30W")), to_float(row.get("Close"))
    back = (ma30 / close - 1) * 100 if close else math.nan
    readiness = to_float(row.get("Stage1_Readiness"))
    cards = [
        ui.evidence_card("Strength", [
            ("RS blend", fmt_number(row.get("RS_Blend"), 4), "0.40 × 3M + 0.20 × 6M + 0.20 × 9M + 0.20 × 12M return, before ranking."),
            ("Mansfield relative strength", fmt_pct(row.get("Mansfield_RS")), "Weinstein's measure: the RS line against its own 52-week average."),
            ("RS line", fmt_number(row.get("RS_Line"), 4), "Close ÷ Nifty 500, on days both traded."),
            ("RS line, 52-week high", fmt_number(row.get("RS_Line_High_52W"), 4), "Highest RS line in 52 calendar weeks."),
        ]),
        ui.evidence_card("Averages", [
            ("30-week MA", fmt_price(ma30), "Average close over 30 calendar weeks."),
            ("Move back to the 30-week MA", fmt_pct(back), "What the price would have to do to return there."),
            ("30-week MA slope", fmt_pct(row.get("MA_30W_Slope_10S_Pct")), "Change in that average over 10 sessions."),
            ("10-week MA", fmt_price(row.get("MA_10W")), "Same method, shorter. Not used for the stage."),
            ("50-DMA", fmt_price(row.get("SMA_50")), "Average of the last 50 closes."),
            ("Below 50-DMA", ui.state_pill(signal_card.answer(row, "Below_50DMA"), "warn"), "Turns a BUY into a HOLD. Does not change the stage."),
        ]),
        ui.evidence_card("Volume", [
            ("Relative volume", fmt_ratio(row.get("Volume_Ratio")), "Last session against the average of the 50 before."),
            ("Weekly relative volume", fmt_ratio(row.get("Volume_Ratio_4W")), "Last five sessions against a usual week. Weinstein wants 2×."),
            ("Up/down volume", fmt_ratio(row.get("U_D")), "Volume on rising days over volume on falling days, 50 sessions. Below 0.7 is distribution (selling), below 0.6 heavy."),
            ("Avg daily turnover above ₹5 Cr", ui.state_pill(row.get("Liquid_UI_Filter"), "neutral"), "A filter only. It never changes a rank."),
        ]),
        ui.evidence_card("Breakout", [
            ("Breakout", ui.state_pill(row.get("Breakout"), "good"), "Stage 2, close above the pivot (the high of the 50 sessions before), relative volume above 1.5×."),
            ("Confirmed", ui.state_pill(row.get("Breakout_Confirmed"), "good"), "The breakout, plus up/down volume above 1.3."),
            ("In buy range", ui.state_pill(row.get("In_Buy_Range"), "good"), "0 to 5% past the pivot of a fresh breakout: one in the last 10 sessions, with no other in the 10 before it."),
            ("Breakout pivot", fmt_price(row.get("Breakout_Pivot")), "The price that fresh breakout started from. Empty without one."),
            ("Within 3% of the 52-week high", ui.state_pill(signal_card.answer(row, "Near_52W_High"), "good"), "Highest price in 52 calendar weeks."),
        ]),
    ]
    if SNAP.has("Contraction_Ratio", "Trend_Template_Score"):
        to_pivot = to_float(row.get("Pct_To_Pivot"))
        cards.append(ui.evidence_card("Volatility contraction pattern (VCP)", [
            ("Contraction", fmt_ratio(row.get("Contraction_Ratio")), "Recent swings against the start of the 50-session base. 0.60× or less is tight."),
            ("Volume dry-up", fmt_ratio(row.get("Volume_DryUp")), "Last 10 sessions against the 50 before. 0.80× or less is quiet."),
            ("Tighter steps", fmt_number(row.get("VCP_Contractions"), 0), "Out of 4."),
            ("VCP", ui.state_pill(row.get("VCP_Setup") if pd.notna(row.get("Stage")) else None, "good"), "All of the above (at least 2 tighter steps), in Stage 2, with a base no deeper than 35%. Not a decision rule."),
            ("Pivot", fmt_price(row.get("VCP_Pivot")), "Highest high of the 50 sessions before the last."),
            ("To pivot", "Above it" if to_pivot < 0 else fmt_pct(to_pivot), "How far the price has to rise."),
            ("ATR (14-day)", fmt_pct(row.get("ATR_Pct"), signed=False), "Average true range: the usual daily move, as a % of the price."),
            ("Stage 1 readiness", "Stage 1 only" if math.isnan(readiness) else f"{int(readiness)} of 5", "Even 5 of 5 keeps the Stage 1 label."),
        ]))
    if health:
        met, early = ui.met_count(health)
        cards.append(ui.card(f'<div class="ws-card-title"><div>Trend health (our own count)</div><span class="num">{met}/{len(health) - early}</span></div>' + ui.checklist(health)))
    return ui.evidence_grid(cards)


def _stock_chart(symbol: str) -> None:
    """Price with the locked 10- and 30-week MAs, drawn from the price panel.

    The averages are recomputed here from the published closes using the same
    locked functions the audit used, so a drawn line can never drift from the
    definition it claims to show.
    """
    panel = cached_panel()[0]
    history = None if panel is None else panel.series(symbol)
    if history is None or len(history) < 40:
        if not missing("panel"):
            write(ui.missing_notice("Too little price history for a chart", "This stock has traded for fewer than 40 sessions."))
        return
    frame = pd.DataFrame({"Close": history, "MA_10W": ma_10w_series(history), "MA_30W": ma_30w_series(history)}).tail(260)
    write('<div style="height:10px"></div>')
    draw([
        {"data": points(frame, "Close"), "name": "Close", "color": charts.INK, "unit": "₹"},
        {"data": points(frame, "MA_10W"), "name": "10-week MA", "color": charts.SERIES[1], "unit": "₹"},
        {"data": points(frame, "MA_30W"), "name": "30-week MA", "color": charts.SERIES[0], "unit": "₹"},
    ], "price", 400)


# --- Setups -----------------------------------------------------------------
SETUP_SORTS = {
    "RS (high to low)": ("RS_Score", False),
    "Most conditions met": ("Setup_Evidence", False),
    "Closest to pivot": ("Pct_To_Pivot", True),
    "Tightest contraction": ("Contraction_Ratio", True),
    "Strongest volume dry-up": ("Volume_DryUp", True),
}
#: Name -> (columns, explanation, filter). The first four are the published conditions.
SETUPS = {
    "Trend template": (
        ui.SETUP_COLUMNS,
        "Stocks already in a strong rise, close to their 52-week high. They meet all eight of Minervini's trend conditions. "
        "Three of the eight limits are provisional: they come from another market and are untested on NSE history.",
        lambda f: f[flag(f, "Trend_Template_Pass")],
    ),
    "RS line new high before price": (
        ui.SETUP_COLUMNS,
        "The RS line (price against the Nifty 500) is at a 52-week high, or within 0.5% of it, while the price is still at least 5% below its own. O'Neil's early sign.",
        lambda f: f[flag(f, "RS_Line_NH_Before_Price")],
    ),
    "VCP": (
        ui.SETUP_COLUMNS,
        "Volatility contraction pattern: Stage 2 stocks whose price swings have shrunk to 0.60× or less and whose volume has dried to 0.80× or less, in at least 2 tighter steps and a base no deeper than 35%. Minervini's pattern, our detector.",
        lambda f: f[flag(f, "VCP_Setup")],
    ),
    "Stage 1 ready": (
        ui.READY_COLUMNS,
        "Stocks that stopped falling and meet 4 or 5 of five conditions: 30-week MA no longer falling (by 0.10% at most over 10 sessions), RS 50 or more, tighter range, "
        "quieter volume, price above the 10-week MA.",
        lambda f: f[pd.to_numeric(f["Stage1_Readiness"], errors="coerce") >= 4],
    ),
    "Next in line": (
        ui.NEXT_COLUMNS,
        "Strong stocks in a rising trend that sit just behind the leaders a momentum portfolio usually holds, so they may be early. "
        "In a backtest on the Nifty 500 from 2010 to 2026 its CAGR was 21.9% before tax, against 10.9% for the equal-weight "
        "universe. Its max drawdown was 36%, and it lost 17% in 2025. The rule was found by searching, so expect less.",
        lambda f: f,
    ),
    "Multiple setups (2+)": (
        ui.STACKED_COLUMNS,
        "Stocks that meet two or more of the first four conditions at once.",
        lambda f: f[f["Setup_Evidence"] >= 2],
    ),
    "All three authors": (
        ui.SETUP_COLUMNS,
        "Stocks that meet all three authors' rules on the same day. Weinstein: above a rising 30-week MA, Mansfield RS above zero. O'Neil: RS 80 or more, "
        "up/down volume above 1.3, within 5% above a pivot broken in the last 10 sessions, with no other breakout in the 10 before. Minervini: all eight trend conditions. "
        "Leave out the breakout and the volume, and almost every BUY stock qualifies.",
        lambda f: f[signal_card.all_three(f)],
    ),
    "All": (ui.STACKED_COLUMNS, "Every stock, with the setup measurements.", lambda f: f),
}


#: What stocks on each list did over the next 63 sessions, Nifty 500 members 2010-2026 (docs/research/SETUP_TEST_RESULTS_2026-12-27.md).
EXPECT = {
    "Trend template": ("Usually up", "57 of 100 rose over the next three months, by about 6% on average. When these turn they fall fast: one in ten lost 18% or more."),
    "RS line new high before price": ("Usually up, but not proven", "59 of 100 rose over the next three months, by about 6% on average. The first one to two months usually bring nothing special; the gain has tended to come over six to twelve. From 1999 to 2009 the list did no better than the average stock."),
    "VCP": ("Slightly more often up", "55 of 100 rose over the next three months, by about 5% on average, the same as other Stage 2 stocks. The pattern does not say which way it breaks."),
    "Stage 1 ready": ("Mostly sideways", "50 of 100 rose over the next three months, by about 2% on average, less than the average stock. Watch these, do not buy early."),
    "Next in line": ("Usually up", "56 of 100 rose over the next three months, by about 5% on average. It beat the average stock in every period we tested."),
    "Multiple setups (2+)": ("Usually up", "56 of 100 rose over the next three months, by about 5% on average, no more than the Trend template alone."),
}
#: docs/research/ALL_THREE_TEST_RESULTS_2026-12-28.md, Nifty 500 members 2010-2026, from the first day on the list.
EXPECT["All three authors"] = (
    "Usually up",
    "56 of 100 rose over the next three months, by about 6% on average, and 60 of 100 over a year, by about 22%. They did no better than the BUY list, and the first week brought nothing special. "
    "Only half beat the average stock of their size: a few big winners made the difference. Among Nifty 100 stocks they did not clearly beat the average.",
)
AVERAGE_STOCK = "For comparison, 53 of 100 stocks rose over any three months, by about 3% on average. Past figures, before costs."


def page_setups() -> None:
    heading("Setups", "Lists of stocks whose price pattern may come before a move. Some have already risen a lot; each list says which kind it is. " + CLOSE_ON)
    if missing("v22_fields"):
        return
    label = st.segmented_control("Setup", list(SETUPS), default="Trend template", key="setups_group") or "Trend template"
    columns, description, predicate = SETUPS[label]
    with st.container(key="filters"):
        row = st.columns([3, 3, 3], vertical_alignment="bottom")
    sort_label = row[0].selectbox("Sort by", list(SETUP_SORTS), key="setups_sort")
    industry = row[1].selectbox("Industry", ["All"] + INDUSTRIES, key="setups_industry")
    liquid_only = row[2].toggle("Avg daily turnover above ₹5 Cr", value=True, key="setups_liquid", help="Average traded value of the last 20 sessions.")

    view = DATA.copy()
    ready = pd.to_numeric(view.get("Stage1_Readiness", pd.Series(np.nan, index=view.index)), errors="coerce") >= 4
    view["Setup_Evidence"] = sum((ready if field == "Stage1_Readiness" else flag(view, field)).astype(int) for _, field in ui.SETUP_CONDITIONS)
    in_line = label == "Next in line"
    if in_line:
        view = next_in_line(view)      # places are counted before the filters below
    if liquid_only and "Liquid_UI_Filter" in view.columns:
        view = view[flag(view, "Liquid_UI_Filter")]
    if industry != "All":
        view = view[view["Industry"].astype(str) == industry]
    view = predicate(view)

    column, ascending = SETUP_SORTS[sort_label]
    if in_line and sort_label == next(iter(SETUP_SORTS)):
        sort_label, column, ascending = "RS rank", "RS_Place", True
    # Ties are common in a count, so the stronger stock comes first within one.
    view = view.sort_values([column, "RS_Score"], ascending=[ascending, False], na_position="last")

    if view.empty:
        note(description)
        write(ui.missing_notice(
            f"No stock currently matches “{label}”",
            f"All {len(SNAP.universe):,} stocks were checked and none meets it with these filters. That is a real reading, not a missing artifact: "
            "some of these patterns are rare.",
        ))
        return
    note(f'<b>{len(view):,} {"stock" if len(view) == 1 else "stocks"}</b>, sorted by {ui.esc(sort_label.lower().replace("rs ", "RS "))}. {description}')
    if label in EXPECT:
        direction, detail = EXPECT[label]
        note(f"<b>What to expect: {direction.lower()}.</b> {detail} {AVERAGE_STOCK}")
    active = {"RS_Score": "rs", "Pct_To_Pivot": "pivot", "Contraction_Ratio": "contraction", "Volume_DryUp": "dryup", "RS_Place": "place"}.get(column)
    stock_table(view.head(PAGE_SIZE), columns, active, label)
    if len(view) > PAGE_SIZE:
        with st.expander(f"The remaining {len(view) - PAGE_SIZE:,}"):
            stock_table(view.iloc[PAGE_SIZE:], columns, active, label)
    st.download_button("Download this list (CSV)", view.to_csv(index=False).encode("utf-8"),
                       file_name=f"rs-stages-setups-{label.lower().replace(' ', '-')}.csv", mime="text/csv", key="setups_csv")
    note("A setup is not a signal: none of these conditions changes a stock's Action label.")


# --- Live test --------------------------------------------------------------
def sessions(n: int) -> str:
    return f"{n:,} session{'' if n == 1 else 's'}"


def percent(value: float) -> str:
    return ui.signed(f"{value:+.1f}%", value)


def page_live_test() -> None:
    heading("Live test", "Six stock lists fixed on 24 Dec 2026 and followed on paper through 2027, to see whether good backtests were skill or luck.")
    picks, track, grown = live_test.load()
    started = track is not None and not track.empty
    if started:
        warn_if_old(track.index[-1], "portfolio values")
    colours = dict(zip(live_test.RULES, charts.SERIES))
    if not started:
        write(ui.missing_notice("Starts at the close on 31 Dec 2026", "The lists below are fixed. Results appear the next morning."))
    else:
        now, moved = track.iloc[-1], len(track) - 1
        write(ui.table(
            [("List", False), ("Since inception", True), ("Beats random portfolios", True)],
            [[f'<span class="ws-stage" style="white-space:normal">{ui.dot(colours[k])}<b>{k}</b> {ui.esc(name)}</span>', percent(now[k] - 100), f'{now[k + "_rank"]:.0f} of 100' if moved else theme.DASH]
             for k, (name, _) in live_test.RULES.items()]
            + [["Equal-weight universe (1,042 eligible stocks)", percent(now["universe"] - 100), ""],
               ["Nifty 500 (price return)", percent(now["nifty500"] - 100), ""]],
            "Live test results", help=("", "Return from the close on 31 Dec 2026", "How many of 100 portfolios of the same size, picked at random, it beats"),
        ))
        paid = [100 * (1 - ((1 - c) / (1 + c)).mean()) for c in (live_test.COST[rows["tier"]] for _, rows in picks.groupby("strategy"))]
        costs = f"Buying and selling costs are both taken on the first day, so the lists started {min(paid):.1f}% to {max(paid):.1f}% below zero."
        spread = f'The middle 90 of 100 random 20-stock portfolios: {now["random_5"] - 100:+.1f}% to {now["random_95"] - 100:+.1f}%.'
        note(f'<div style="margin-top:10px">As of {fmt_date(track.index[-1])}, ' + (f"{sessions(moved)} since they were bought. {spread} {costs}" if moved else f"the day they were bought. {ONLY_BOUGHT} {costs}") + "</div>")
        if len(track) > 1:
            section("Growth of ₹100", "Full track record", ui.query_href(view="Track record", list="S1"))
            draw([{"data": points(track, k, 4), "name": k, "color": c} for k, c in colours.items()]
                 + [{"data": points(track, "universe"), "name": "Equal-weight universe", "color": charts.INK, "dashed": True}], "livetest", 340)
    section("The lists")
    for key, (name, rule) in live_test.RULES.items():
        rows = picks[picks["strategy"] == key]["symbol"]
        items = [(s, "" if grown is None else f"{(float(grown.get(s, 1.0)) - 1) * 100:+.1f}%") for s in rows]
        with st.expander(f"{key} · {name} · {len(items)} stocks"):
            note(f'<div style="margin-bottom:8px">{ui.esc(rule)}</div>')
            write(ui.pill_row(items, known=COMPANY))
    note("A stock without a link has no page here: this site covers the Nifty Total Market index, and these lists were picked from a wider set.")
    note("S1 to S5 are the best of 3,886 rules tried, so some of their backtested return is certainly luck. S6 comes from a published paper. Each list is bought "
         "equally at the 31 Dec 2026 close and held unchanged to 31 Dec 2027. The lists share several stocks, so they will move together. Beating 95 of 100 random "
         "portfolios at the end would be encouraging, not proof: with six rules, one can get there by luck about one time in four.")


# --- Track record -----------------------------------------------------------
ALL, N500, TRI = "Equal-weight universe", "Nifty 500", "Nifty 500 TRI"
OTHER = {ALL: "the equal-weight universe", N500: "the Nifty 500 (price return)", TRI: "the Nifty 500 TRI"}
LIVE, PAST = "live", "past"


TRI_FILE = pathlib.Path(__file__).resolve().parent / "data" / "nifty500_tri.csv"


def book_title(book: str) -> str:
    return f"{book} · {BOOKS[book]}" if book in live_test.RULES else BOOKS[book]


def how_chosen(book: str) -> str:
    """Why the backtest flatters this portfolio. Never leave it out beside a figure from it."""
    if book == "S6":
        return "The idea comes from a published paper, but we chose it after seeing these years, so expect less from it."
    if book in live_test.RULES:
        return "The rule is one of the best of 3,886 tried on these same years, so luck helped it a lot. Expect much less from it."
    if book == BUYS:
        return "Selling below RS 50 was chosen on 2010 to 2020 only, but the BUY rule was already known to have done well in these years, so expect less from it."
    return "The rule was chosen after seeing these years, so expect less from it."


def group(book: str) -> int:
    """Which of the frames in `records` holds this portfolio."""
    return 1 if book in live_test.RULES else 2 if book == BUYS else 0


def records() -> dict[str, tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]]:
    """For the live record and the backtest: (Surge, the lists, the BUY portfolio) as daily values of 100, with the same line names everywhere."""
    names = {"monthly": MAIN} | {column: k for k, (column, _, _) in VARIANTS.items()} | {"all": ALL, "universe": ALL, "nifty500": N500, buy_list.BOOK: BUYS}
    data, lists = climb.load(), live_test.load()[1]
    mine = pd.DataFrame() if data["track"] is None else data["track"].rename(columns=names)
    lists = pd.DataFrame() if lists is None else record.with_start(lists.rename(columns=names)[[*live_test.RULES, ALL, N500]], mine.index if len(mine) else None)
    kept = buy_list.load()
    past, past_lists, buys, past_buys = (pd.DataFrame() if t is None else t.rename(columns=names) for t in (data["past"], live_test.load_past(), kept["track"], kept["past"]))
    tri = pd.read_csv(TRI_FILE, index_col="date", parse_dates=True)["tri"] if TRI_FILE.exists() else pd.Series(dtype=float)
    mine, lists, buys, past, past_lists, past_buys = (t if t.empty else t.assign(**{TRI: record.against_index(t, N500, tri)}) for t in (mine, lists, buys, past, past_lists, past_buys))
    return {LIVE: (mine, lists, buys), PAST: (past, past_lists, past_buys)}


def excess(value: float) -> str:
    return ui.signed(f"{value:+.1f}", value)


def period_name(day: pd.Timestamp, frequency: str, last: pd.Timestamp) -> str:
    period = day.to_period(record.FREQUENCIES[frequency])
    open_ = day == last and frequency not in ("Daily", "Weekly") and len(pd.bdate_range(day, period.end_time)) > 1
    name = {
        "Daily": fmt_date(day), "Weekly": f"Week to {fmt_date(day)}", "Monthly": f"{day:%b %Y}", "Quarterly": f"{period.start_time:%b}–{period.end_time:%b %Y}",
        "Yearly": f"{day:%Y}", "Financial year": f"FY {period.start_time:%Y}-{period.end_time:%y}",
    }[frequency]
    return name + (", to date" if open_ else "")


def standings(mine: pd.DataFrame, lists: pd.DataFrame, buys: pd.DataFrame, kind: str) -> None:
    """Every portfolio on one table from the same first day, each against all the stocks it could have picked."""
    whole, grown = "Since inception", "Return from the close on " + (SINCE if kind == LIVE else fmt_date(mine.index[0] if len(mine) else lists.index[0]))
    fall_is = "The deepest fall from a peak to a later low"
    if kind == LIVE:
        looks, base = ("1 day", "1 week", "MTD", "3 months", whole), whole
        columns = [("1 day", True), ("1 week", True), ("MTD", True), ("3 months", True), (whole, True), ("Excess return (pp)", True)]
        hidden = (2, 3, 4, 7)
        help = ("", "", "", "Month to date", "", grown, "Return minus that of its equal-weight universe, in percentage points (pp)", fall_is)
    else:
        looks, base = (whole, "CAGR"), "CAGR"
        columns = [(whole, True), ("CAGR", True), ("Excess return (pp a year)", True)]
        hidden = (1,)
        help = ("", grown, "Compound annual growth rate: the steady yearly return that gives the same result", "CAGR minus that of its equal-weight universe, in percentage points (pp)", fall_is)

    def line(frame: pd.DataFrame, column: str, name: str, against: str | None = None) -> list[str]:
        got = record.summary(frame)
        over = excess(got[base][column] - got[base][against]) if against else ""
        return [name, *(percent(got[k][column]) if k in got else theme.DASH for k in looks), over, theme.DASH if kind == LIVE and only_bought(frame) else f"{record.worst_fall((since_bought(frame) if kind == LIVE else frame)[column])['fall']:.1f}%"]

    def portfolios(frame: pd.DataFrame, keys) -> list[list[str]]:
        link = lambda k: ui.query_href(view="Track record", list=k, record=kind)  # noqa: E731
        return [line(frame, k, f'<a target="_self" href="{link(k)}"><b>{ui.esc(book_title(k))}</b></a>' + (f" {ui.tag('Main')}" if k == MAIN else ""), ALL)
                for k in keys] if len(frame) > 1 else []

    sizes = (" (750 stocks)", " (1,042 stocks)") if kind == LIVE else ("", "")          # in the past the number changed from year to year
    held = [line(frame, ALL, name) for frame, name in ((mine, f"{ALL}, Surge{sizes[0]}"), (buys, f"{ALL}, BUY{sizes[0]}"), (lists, f"{ALL}, S1 to S6{sizes[1]}")) if len(frame) > 1]
    if len(mine) > 1:                                     # one day short of the portfolios would compare different days
        held.append(line(mine, TRI, "Nifty 500 TRI (total return)") if mine[TRI].notna().all() else line(mine, N500, "Nifty 500 (price return)"))
    rows = [*portfolios(mine, [MAIN]), "Experiments, for comparison only", *portfolios(mine, VARIANTS), *portfolios(buys, [BUYS]), *portfolios(lists, live_test.RULES),
            "Benchmarks", *held]
    write(ui.table([("Portfolio", False), *columns, ("Max drawdown", True)], rows, "All paper portfolios", hide=hidden, help=help))


def _keep_choice(key: str, param: str) -> None:
    """A tapped choice goes into the address. Tapping the chosen one again changes nothing."""
    if state[key] is None:
        state[key] = state["_" + key]
    else:
        st.query_params[param] = state[key]


def page_track_record() -> None:
    kept = records()
    started = any(len(t) > 1 for t in kept[LIVE])
    heading("Track record", "Surge is the main portfolio. The others are experiments, kept to compare it with. All are on paper, with no real money.")
    warn_if_old(min((t.index[-1] for t in kept[LIVE] if len(t)), default=None), "portfolio values")
    usual = LIVE if started or not any(len(t) for t in kept[PAST]) else PAST
    state.setdefault("record_kind", usual)
    write('<div style="height:8px"></div>')
    span = next((f", {t.index[0]:%b %Y} to {t.index[-1]:%b %Y}" for t in kept[PAST] if len(t)), "")
    kind = st.segmented_control("Record", [LIVE, PAST], key="record_kind", on_change=_keep_choice, args=("record_kind", "record"),
                                format_func=lambda k: f"Live, since {SINCE}" if k == LIVE else f"Backtest{span}") or usual
    state["_record_kind"] = kind
    if any(len(t) > 1 for t in kept[kind]):
        standings(*kept[kind], kind)
        if kind == PAST:
            begins = "" if started else f" The live record starts at the close on {SINCE}."
            note('<div style="margin-top:10px"><b>A backtest on past prices, not a live record.</b> Every rule here was chosen after seeing these years, so expect less from all of them. '
                 "S1 to S5 are flattered most: they are the best of 3,886 rules tried. S6 comes from a published paper." + begins + "</div>")
            note("Surge is rebalanced once a month, the BUY portfolio checked every week, S1 to S6 only once a year. S1 to S6 also pay more to trade: 0.22% to 0.87% each way, by company size, against 0.15% for the others. "
                 "Every excess return in this table is against the equal-weight universe: all the stocks a portfolio could have picked, in equal amounts.")

    write('<div style="height:18px"></div>')
    state.setdefault("record_book", MAIN)
    left, right = st.columns([9, 2], vertical_alignment="bottom")
    book = left.segmented_control("Portfolio", list(BOOKS), key="record_book", on_change=_keep_choice, args=("record_book", "list"),
                                  format_func=lambda k: f"{k} · main" if k == MAIN else SHORT.get(k, k)) or MAIN
    state["_record_book"] = book
    against = right.selectbox("Benchmark", [TRI, ALL, N500], key="record_against", help="TRI is the Total Return Index: dividends are reinvested. “Nifty 500” is the price return index, "
                              "without dividends. The equal-weight universe is all the stocks the portfolio could have picked, in equal amounts.")
    track, past = kept[kind][group(book)], kept[PAST][group(book)]
    if len(track) < 2:
        write(ui.missing_notice(f"{book_title(book)}: nothing recorded yet", f"The live record starts at the close on {SINCE}. Each day's value is then saved overnight and never changed. "
                                "Until then, choose the backtest above.") if kind == LIVE else ui.missing_notice(f"{book_title(book)}: no backtest", "Its file is missing."))
        return
    track = track[[book, ALL, N500, TRI]]
    if against == TRI:
        track = track.dropna(subset=[TRI])
        if len(track) < 2:
            write(ui.missing_notice("The Nifty 500 TRI is not published yet for these days", "Choose another benchmark, or look again tomorrow."))
            return
    _record_detail(track, book, against, kind, None if past.empty else past)


def _record_detail(track: pd.DataFrame, book: str, against: str, kind: str, past: pd.DataFrame | None) -> None:
    got, last, total = record.summary(track), track.index[-1], track.iloc[-1] - 100
    started = since_bought(track) if kind == LIVE else track          # what the market did, without the evening of the purchase
    days, quiet = len(started) - 1, len(started) < 2
    since = SINCE if kind == LIVE else fmt_date(track.index[0])
    name, short, other = book_title(book), SHORT.get(book, book), OTHER[against]
    section(f"{name}: {total[book]:+.1f}% since {since}", "What the terms mean", "?view=Methodology")
    role = "The main portfolio." if book == MAIN else "An experiment, for comparison only."
    if book in VARIANTS:
        note(VARIANTS[book][2])
    note(f"<b>{role}</b> Excess return {total[book] - total[against]:+.1f} percentage points against {other}, after costs, before tax. Up to {fmt_date(last)}, {sessions(days)}{" since the purchase" if kind == LIVE else ""}."
         + (f" {ONLY_BOUGHT}" if quiet else "")
         + (f" <b>This is a backtest on past prices, not a live record.</b> {how_chosen(book)}" if kind == PAST else "")
         + (" The TRI counts dividends and the portfolio's figures leave out ordinary ones, so this benchmark is a little hard on the portfolio." if against == TRI else ""))
    fall, their_fall = record.worst_fall(started[book]), record.worst_fall(started[against])
    months = record.by_period(track, "Monthly")
    whole = record.by_period(finished_months(started) if kind == LIVE else started, "Monthly")
    yearly = got.get("CAGR")
    write(ui.stat_row([
        ui.stat_card("Growth of ₹100", f"₹{track[book].iloc[-1]:,.1f}", note=f"{other}: ₹{track[against].iloc[-1]:,.1f}"),
        ui.stat_card("CAGR", f"{yearly[book]:+.1f}%", note=f"{other}: {yearly[against]:+.1f}%") if yearly is not None
        else ui.stat_card("1-day return", f"{got['1 day'][book]:+.1f}%", note=f"{other}: {got['1 day'][against]:+.1f}%", tone="up" if got["1 day"][book] > 0 else "down"),
        ui.stat_card("Months beating benchmark", theme.DASH if whole.empty else f"{int((whole[book] > whole[against]).sum())} of {len(whole)}", note="no whole month yet" if whole.empty else f"against {other}"),
        ui.stat_card("Max drawdown", theme.DASH if quiet else f"{fall['fall']:.1f}%", note="" if quiet else f"{other}: {their_fall['fall']:.1f}%"),
        ui.stat_card("Current drawdown", theme.DASH if quiet else f"{fall['now']:.1f}%", note="" if quiet else f"peak {fmt_date(started[book].idxmax())}"),
    ]))

    colours = {book: charts.SERIES[0], against: charts.INK}
    down = pd.DataFrame({k: record.falls(started[k]) for k in colours})
    section("Growth of ₹100 and drawdown")
    draw([{"data": points(track, k, 4), "name": SHORT.get(k, k), "color": c, "unit": "₹", "digits": 1, "dashed": k == against} for k, c in colours.items()]
         + [{"data": points(down, k), "name": f"{SHORT.get(k, k)}, drawdown", "color": c, "unit": "%", "digits": 1, "dashed": k == against, "pane": 1} for k, c in colours.items()], "record", 440)
    if fall["fall"] < 0 and not quiet:
        back = f"and was recovered by {fmt_date(fall['back'])}" if fall["back"] is not None else "and has not been recovered yet"
        note(("Drawdowns are counted from the evening of the purchase. " if kind == LIVE else "") + f"The max drawdown, the deepest fall from a peak, ran from {fmt_date(fall['peak'])} to {fmt_date(fall['low'])} {back}.")

    section("Trailing returns")
    full = {"MTD": "Month to date (MTD)", "YTD": "Year to date (YTD)", "CAGR": "CAGR since inception"}
    write(ui.table([("Period", False), (short, True), (against, True), ("Excess return (pp)", True)],
                   [[ui.esc(full.get(k, k)), percent(v[book]), percent(v[against]), excess(v[book] - v[against])] for k, v in got.items()], "Trailing returns"))

    section("Returns by period")
    default = "Monthly" if len(months) > 3 else "Daily"
    frequency = st.segmented_control("Show each", list(record.FREQUENCIES), default=default, key="record_frequency") or default
    table = record.by_period(track, frequency)
    over = table[book] - table[against]
    bars = [{"time": f"{d:%Y-%m-%d}", "value": round(float(v), 2), "color": theme.STAGE_COLORS["Stage 2" if v >= 0 else "Stage 4"]} for d, v in over.tail(260).items()]
    draw([{"data": bars, "name": f"Excess return against {other}, percentage points", "color": charts.INK, "bars": True, "digits": 1}], "excess", 220)
    value = track[book].reindex(table.index)
    shown = table.iloc[::-1]
    write(ui.table([("Period", False), (short, True), (against, True), ("Excess return (pp)", True), ("Growth of ₹100", True)],
                   [[period_name(d, frequency, last), percent(r[book]), percent(r[against]), excess(r[book] - r[against]), f"{value[d]:,.1f}"] for d, r in shown.head(24).iterrows()],
                   f"{frequency} returns", hide=(4,)))
    bought = next(iter(track.index[1:2]), None)
    if kind == LIVE and frequency == "Daily" and bought in shown.index[:24]:
        both = " for buying and for selling a year later" if book in live_test.RULES else ""
        note(f"On {fmt_date(bought)} the portfolio bought at the close, so it shows only its trading costs{both}, and the Nifty 500 counts as 0% that day.")
    if len(shown) > 24:
        note(f"The latest 24 of {len(shown):,}. The file has them all.")
    out = table[[book, against]].assign(**{"Excess return (pp)": over, "Growth of 100": value}).rename(columns={book: short}).round(3)
    write('<div style="height:10px"></div>')
    slug = f"{short}-{'backtest' if kind == PAST else kind}".lower().replace(" ", "-")
    first, second, _ = st.columns([2, 2, 3])
    first.download_button("Download these returns (CSV)", out.to_csv().encode(), file_name=f"{slug}-{frequency.lower().replace(' ', '-')}.csv", mime="text/csv", key="record_csv")
    second.download_button("Download daily values (CSV)", track.rename(columns={book: short}).round(4).to_csv(index_label="date").encode(), file_name=f"{slug}-values.csv", mime="text/csv", key="record_values")

    section("Monthly and calendar-year returns")
    view = st.segmented_control("Show", ["Portfolio", "Benchmark", "Excess return"], default="Portfolio", key="record_calendar") or "Portfolio"
    grids = {k: record.calendar(track, k) for k in (book, against)}
    write(ui.calendar_table({"Portfolio": grids[book], "Benchmark": grids[against], "Excess return": grids[book] - grids[against]}[view], f"Monthly and calendar-year returns, {view.lower()}"))

    _record_risk(track, book, against, other, kind, past)
    if kind == PAST:
        section("Backtest methodology")
        again = {MAIN: "rebalanced once a month", "Surge weekly": "rebalanced once a week", "Half cash": "checked every week", BUYS: "checked every week"}.get(book, "rebalanced once a year, with no changes in between")
        cost = "0.22% to 0.87% of each trade, by company size" if book in live_test.RULES else "0.15% of each trade"
        note(f"Every portfolio starts with ₹100 at the close on {since} and buys at the next session's close. This one is then {again}. It pays {cost}, both when buying "
             "and when selling. Ordinary dividends are left out everywhere except in the Nifty 500 TRI. The test is never joined to the live record.")
        return
    _record_stocks(book)
    section("How it is recorded")
    note("The morning after each trading day, that day's values are added to files in this site's repository. A recorded day is never changed, and the file history shows "
         "when each one was added. The record starts on 31 Dec 2026: two trial days, 28 and 29 Dec, were dropped when every portfolio moved to the same first day. Prices are NSE closes adjusted for splits, or Screener's for a few small stocks. Ordinary dividends are left out everywhere except in the Nifty 500 TRI, which NSE publishes with them. S1 to S6 pay for buying and selling on the first day. "
         "Every return above is worked out from those values.")


def _record_risk(track: pd.DataFrame, book: str, against: str, other: str, kind: str, past: pd.DataFrame | None) -> None:
    section("Statistical significance: skill or luck?")
    started = since_bought(track) if kind == LIVE else track
    check, days = record.lead_check(finished_months(started) if kind == LIVE else started, book, against), len(started) - 1
    if check["months"] < 12:
        text = f"Too early to say: {check['months']} whole month{'s' if check['months'] != 1 else ''} recorded, and fewer than 12 tell you almost nothing."
        before = record.lead_check(past, book, against) if past is not None and book in past else {}
        if before.get("needed", math.nan) == before.get("needed"):
            text += (f" Even if it keeps the excess return it had in the backtest, it would take about {before['needed']} months of live results "
                     "before luck became an unlikely explanation.")
    else:
        text = (f"Over {check['months']} months the excess return averaged {check['average']:+.1f} percentage points a month. "
                + ("One this steady would rarely come from luck alone" if check["t"] >= 2 else "One this uneven can still come from luck")
                + f" (t-statistic {check['t']:.2f}; 2 or more is the usual bar)."
                + (" But it was chosen after seeing these years, so the backtest flatters it. Only the live record can settle it." if kind == PAST else ""))
    note(text)
    if kind == LIVE and past is not None and book in past:
        band = record.usual_range(past[book], days) if days else None
        if band:
            now = track[book].iloc[-1] - 100
            place = "inside" if band[0] <= now <= band[2] else "below" if now < band[0] else "above"
            note(f"<b>Live against backtest:</b> after {sessions(days)}, the backtest stood between {band[0]:+.1f}% and {band[2]:+.1f}% in 8 cases out of 10. "
                 f"The live record is at {now:+.1f}%, {place} that range."
                 + (" The live list paid for both buying and selling on the first day, so it starts a little low." if book in live_test.RULES else ""))
    if kind == LIVE and days and book in live_test.RULES:                # the random lists exist only beside the live ones
        rank = live_test.load()[1][f"{book}_rank"].iloc[-1]
        note(f"<b>Against random portfolios:</b> it beats {rank:.0f} of 100 portfolios of the same size picked at random.")
    numbers = record.risk(track, book, against)
    if not numbers:
        note("Volatility, beta and tracking error appear after 20 sessions.")
        return
    write(ui.fact_grid([
        ("Volatility (annualised)", f"{numbers['swing']:.0f}%"), ("Benchmark volatility (annualised)", f"{numbers['swing_other']:.0f}%"),
        ("Beta", f"{numbers['beta']:.2f}"), ("Tracking error (annualised)", f"{numbers['stray']:.0f}%"),
        ("Worst day", f"{percent(numbers['worst_day'])} on {fmt_date(numbers['worst_day_on'])}"),
    ]))
    note("Volatility is how widely returns swing over a year. Beta is how much the portfolio usually moves when the benchmark moves 1%. "
         "Tracking error is how far its returns usually stray from the benchmark's over a year.")


def _record_stocks(book: str) -> None:
    """Contribution to return: what each stock added, in points of the money put in."""
    data = buy_list.load() if book == BUYS else climb.load()
    if book == "Half cash":
        section("Contribution to return")
        note("It holds the same stocks as Surge, in smaller amounts when half is in cash. Choose Surge above to see them.")
        return
    if book in live_test.RULES:
        picks, recorded, grown = live_test.load()
        quiet = recorded is not None and len(recorded) < 2
        made = None if grown is None else live_test.earned(picks, grown, book)
    else:
        key = "monthly" if book == MAIN else buy_list.BOOK if book == BUYS else VARIANTS[book][0]
        quiet = data["track"] is not None and only_bought(data["track"])
        made = None if data["diary"] is None else climb.earned(data["diary"], key)
    if made is None or made.empty:
        return
    section("Contribution to return")
    if quiet:
        note(f"Nothing yet: no price has moved since the purchase. Trading costs took {-made.sum():.1f}%.")
        made = made.iloc[:0]
    else:
        note(f"Percentage points (pp) each stock added to the total return of {made.sum():+.1f}%" + (". Trading costs have their own line." if climb.COSTS in made else ", after costs."))
    cell = lambda s: "Trading costs" if s == climb.COSTS else stock_cell(s)  # noqa: E731
    best, worst = made[made > 0].head(6), made[made < 0].iloc[::-1].head(6)
    for column, title, part in [] if quiet else zip(st.columns(2, gap="large"), ("Top contributors", "Top detractors"), (best, worst)):
        with column:
            write(f'<div class="ws-h3">{title}</div>' + (ui.table([("Stock", False), ("Contribution (pp)", True)], [[cell(s), ui.signed(f"{v:+.2f}", v)] for s, v in part.items()], title)
                                                         if len(part) else '<div class="ws-note">None.</div>'))
    if book not in live_test.RULES:
        done = data["trades"][data["trades"]["book"] == key]
        if len(done):
            won, lost, held = done[done["gain"] > 0], done[done["gain"] <= 0], (done["sold"] - done["bought"]).dt.days
            section("Closed trades")
            write(ui.fact_grid([
                ("Win rate", f"{len(won) / len(done) * 100:.0f}% ({len(won)} of {len(done)})"), ("Average win", percent(won["gain"].mean() * 100) if len(won) else theme.DASH),
                ("Average loss", percent(lost["gain"].mean() * 100) if len(lost) else theme.DASH), ("Median holding period", f"{held.median():.0f} days"),
            ]))


# --- Surge ------------------------------------------------------------------
#: The site says what Surge is, never how it is calculated: no formula, cut-off or column that gives it away.
ZONE_NOTES = {"Strong surge": "rising fast and steadily", "Steady surge": "a clear, orderly rise", "Weak surge": "rising a little, or unevenly", "No surge": "flat or falling"}
SURGE_IS = ("Surge looks for stocks that have risen strongly over the past year and done it steadily, rather than in a few sudden jumps. "
            "Each stock gets one score from its prices alone, updated after each week closes. A higher score means a stronger, steadier rise.")


def page_surge_scores() -> None:
    heading("Surge scores", "Which stocks have risen strongly and steadily over the past year? Updated after each week closes.")
    table = climb.load()["scores"]
    if table is None or table.empty:
        write(ui.missing_notice("No scores yet", "They appear after the next weekly update."))
        return
    table["zone"], table["place"] = table["score"].map(climb.zone), range(1, len(table) + 1)
    counts = table["zone"].value_counts()
    write(ui.stat_row(ui.stat_card(z, f"{int(counts.get(z, 0))}", note=ZONE_NOTES[z]) for z in climb.ZONES))
    pick = st.segmented_control("Show", ["Top 50", *climb.ZONES], default="Top 50", key="surge_zone") or "Top 50"
    shown = table.head(50) if pick == "Top 50" else table[table["zone"] == pick]
    stage = DATA.set_index("Symbol")["Stage_Label"]
    rows = []
    for r in shown.head(200).itertuples():
        change = r.score - r.score_before
        rows.append([
            stock_cell(r.symbol), str(r.place), f"<b>{r.score:.2f}</b>",
            theme.DASH if pd.isna(change) else ui.signed(f"{change:+.2f}", change), ui.signed(f"{r.gain * 100:+.0f}%", r.gain),
            "Intact" if r.trend_ok else '<span class="down">Broken</span>', ui.stage_cell(stage.get(r.symbol)),
        ])
    write(ui.table([("Stock", False), ("Rank", True), ("Score", True), ("1-week change", True), ("1-year return", True),
                    ("Trend", False), ("Stage", False)], rows, "Surge scores", hide=(3, 5, 6),
                   help=("", "", "Higher means a stronger, steadier rise", "Against last week's score", "", "Whether the long-term rise is still holding", "")))
    if len(shown) > 200:
        note(f"First 200 of {len(shown)} shown.")
    note(f'<div style="margin-top:10px">Week ending {fmt_date(table["week"].iloc[0])}, {len(table)} stocks with a full year of prices. '
         f"{SURGE_IS} In backtests it did little better than picking the biggest 1-year gains, so read a high score as “strong stock”, not as a safer one. The 1-year return here is measured a little differently from the one on All stocks, so the two can differ.</div>")


FIRST_LISTS = "The first stocks are ranked at the close on 30 Dec 2026 and shown here the next morning, before they are bought."


def next_rebalance(day: pd.Timestamp) -> str:
    ranked, traded = climb.next_review(day)
    return f"ranked at the close on {fmt_date(ranked)}, traded at the close on {fmt_date(traded)}"


def page_surge_portfolio() -> None:
    heading("Surge portfolio", "A paper portfolio of 20 stocks picked by surge score, followed live from the 31 Dec 2026 close. No real money.", "Main")
    data = climb.load()
    track, held, trades, table = data["track"], data["holdings"], data["trades"], data["scores"]
    colours = {"monthly": charts.SERIES[0], "weekly": charts.SERIES[1], "all": charts.INK, "nifty500": charts.SERIES[2]}
    names = {"monthly": "Portfolio", "weekly": "Surge weekly rebalance", "all": ALL, "nifty500": N500}
    if track is None or table is None:
        write(ui.missing_notice(f"Starts at the close on {SINCE}", FIRST_LISTS))
        return
    warn_if_old(track.index[-1], "portfolio values")
    if len(track) == 1:
        write(ui.missing_notice(f"Starts at the close on {SINCE}", "These are the first 20 stocks, 5% each. Results appear the next morning."))
        ranked = (table if data["first"] is None else data["first"]).set_index("symbol")
        first = climb.choose(ranked, "monthly", set())[1][: climb.SIZE]
        section("Initial holdings: 20 stocks")
        rows = [[stock_cell(s), "5%", f"<b>{ranked.at[s, 'score']:.2f}</b>",
                 ui.signed(f"{ranked.at[s, 'gain'] * 100:+.0f}%", ranked.at[s, "gain"])] for s in first]
        write(ui.table([("Stock", False), ("Weight", True), ("Score", True), ("1-year return", True)], rows, "Initial holdings"))
    else:
        now = track.iloc[-1]
        notes = {"monthly": "after costs", "weekly": "after costs", "all": "the main benchmark", "nifty500": "price return, without dividends"}
        write(ui.stat_row(
            ui.stat_card(names[k], f"{now[k] - 100:+.1f}%", note=notes[k], swatch=colours[k], tone="up" if now[k] > 100 else "down" if now[k] < 100 else "")
            for k in names))
        section("Growth of ₹100", "Full track record", ui.query_href(view="Track record", list="Surge"))
        draw([{"data": points(track, k, 4), "name": names[k], "color": c, "dashed": k == "all"} for k, c in colours.items()], "climb", 340)
        fall = ONLY_BOUGHT if only_bought(track) else f"Max drawdown since the purchase: {record.worst_fall(since_bought(track)['monthly'])['fall']:.1f}%."
        note(f"As of {fmt_date(track.index[-1])}. {fall} Next rebalance: {next_rebalance(track.index[-1])}.")
        mine = held[(held["book"] == "monthly") & (held["symbol"] != climb.CASH)]
        place = {s: i for i, s in enumerate(table["symbol"], start=1)}
        section(f"Current holdings: {len(mine)} stocks")
        write(ui.table(
            [("Stock", False), ("Bought", False), ("Weight", True), ("Return", True), ("Score rank", True)],
            [[stock_cell(r.symbol), fmt_date(r.bought), f"{r.value / now['monthly'] * 100:.1f}%",
              percent((r.value / r.amount - 1) * 100), str(place.get(r.symbol, theme.DASH))] for r in mine.sort_values("value", ascending=False).itertuples()],
            "Current holdings", hide=(1,), help=("", "", "Share of the portfolio's value", "Since it was bought, before costs", "Its place in the Surge scores of the last finished week")))
        note(f"Score rank is the stock's place in the Surge scores of the week to {fmt_date(table['week'].iloc[0])}.")
        done = trades[trades["book"] == "monthly"].sort_values("sold", ascending=False)
        if len(done):
            section(f"Closed trades: {len(done)}, win rate {(done['gain'] > 0).mean() * 100:.0f}%")
            write(ui.table(
                [("Stock", False), ("Bought", False), ("Sold", False), ("Return after costs", True)],
                [[stock_cell(r.symbol), fmt_date(r.bought), fmt_date(r.sold), percent(r.gain * 100)] for r in done.head(100).itertuples()],
                "Closed trades", hide=(1,)))
    section("How it works")
    note("The portfolio holds up to 20 of the strongest Surge stocks in equal amounts when bought. It is rebalanced once a month: ranked at the close of the second-last trading day and traded at the close of the last. "
         "Stocks that have weakened are sold and stronger ones take their place. Results are after trading costs. Prices are adjusted for splits, not dividends.<br><br><b>Backtests.</b> CAGR of about 31% on the Nifty Total Market since Nov 2021 with a max drawdown of 32%. Trading on another day of the month gave a CAGR of 24% to 37%, with a max drawdown of up to 42%, so much of the figure is luck. On the Nifty 500 "
         "since 2010 it was about 23% with a max drawdown of 39%. All before tax. This rule was picked after seeing that history, so expect less. Judge it on the live record here, against the "
         "equal-weight universe.")


# --- BUY portfolio ----------------------------------------------------------
def shared_with_surge(symbols) -> str:
    """How alike the two portfolios are. Without it, two good results would look like two confirmations."""
    data = climb.load()
    held, first = data["holdings"], data["first"]
    mine = set() if held is None else set(held.loc[held["book"] == "monthly", "symbol"]) - {climb.CASH}
    if not mine and first is not None:                      # ranked, and not bought yet
        mine = set(climb.choose(first.set_index("symbol"), "monthly", set())[1][:climb.SIZE])
    if not mine:
        return ""
    both = set(symbols) & mine
    return f"<b>{len(both)} of these {len(symbols)} stocks are also in the Surge portfolio</b>, so expect the two to rise and fall together."


def page_buy_portfolio() -> None:
    heading("BUY portfolio", f"An experiment beside Surge: 20 stocks from this site's BUY list, each kept until its RS falls below {buy_list.SELL_RS}. Followed live from the {SINCE} close. No real money.")
    data = buy_list.load()
    track, held, trades = data["track"], data["holdings"], data["trades"]
    if track is None:
        write(ui.missing_notice(f"Starts at the close on {SINCE}", FIRST_LISTS))
        return
    warn_if_old(track.index[-1], "portfolio values")
    rs = DATA.set_index("Symbol")["RS_Score"]
    if len(track) == 1:
        write(ui.missing_notice(f"Starts at the close on {SINCE}", "These are the first 20 stocks, 5% each. Results appear the next morning."))
        first = data["first"][data["first"]["buy"]]
        section(f"Initial holdings: {buy_list.SIZE} stocks")
        write(ui.table([("Stock", False), ("Weight", True), ("RS on 30 Dec", True)],
                       [[stock_cell(s), "5%", f"<b>{r:.0f}</b>"] for s, r in first["rs"].head(buy_list.SIZE).items()], "Initial holdings"))
        note(f"The 20 with the highest RS of the {len(first)} BUY stocks at the 30 Dec 2026 close. " + shared_with_surge(list(first.index[:buy_list.SIZE])))
    else:
        now = track.iloc[-1]
        colours = {buy_list.BOOK: charts.SERIES[0], "all": charts.INK, "nifty500": charts.SERIES[2]}
        names = {buy_list.BOOK: "BUY portfolio", "all": ALL, "nifty500": N500}
        notes = {buy_list.BOOK: "after costs", "all": "the main benchmark", "nifty500": "price return, without dividends"}
        write(ui.stat_row(
            ui.stat_card(names[k], f"{now[k] - 100:+.1f}%", note=notes[k], swatch=colours[k], tone="up" if now[k] > 100 else "down" if now[k] < 100 else "") for k in names))
        section("Growth of ₹100", "Full track record", ui.query_href(view="Track record", list=BUYS))
        draw([{"data": points(track, k, 4), "name": names[k], "color": c, "dashed": k == "all"} for k, c in colours.items()], "buys", 340)
        fall = ONLY_BOUGHT if only_bought(track) else f"Max drawdown since the purchase: {record.worst_fall(since_bought(track)[buy_list.BOOK])['fall']:.1f}%."
        note(f"As of {fmt_date(track.index[-1])}. {fall} {next_check(track.index[-1])}")
        mine = held[held["symbol"] != climb.CASH].sort_values("value", ascending=False)
        section(f"Current holdings: {len(mine)} stocks")
        write(ui.table(
            [("Stock", False), ("Bought", False), ("Weight", True), ("Return", True), ("RS now", True)],
            [[stock_cell(r.symbol), fmt_date(r.bought), f"{r.value / now[buy_list.BOOK] * 100:.1f}%", percent((r.value / r.amount - 1) * 100),
              fmt_rs(rs.get(r.symbol))] for r in mine.itertuples()],
            "Current holdings", hide=(1,), help=("", "", "Share of the portfolio's value", "Since it was bought, before costs", f"Sold if below {buy_list.SELL_RS} at the week's last close")))
        note(shared_with_surge(list(mine["symbol"])))
        done = trades.sort_values("sold", ascending=False)
        if len(done):
            section(f"Closed trades: {len(done)}, win rate {(done['gain'] > 0).mean() * 100:.0f}%")
            write(ui.table([("Stock", False), ("Bought", False), ("Sold", False), ("Return after costs", True)],
                           [[stock_cell(r.symbol), fmt_date(r.bought), fmt_date(r.sold), percent(r.gain * 100)] for r in done.head(100).itertuples()],
                           "Closed trades", hide=(1,)))
    section("How it works")
    past = data["past"]
    tested = ""
    if past is not None:
        got = record.summary(past)["CAGR"]
        tested = (f"<br><br><b>Backtest.</b> {got[buy_list.BOOK]:+.1f}% CAGR on the Nifty Total Market from {fmt_date(past.index[0])} to {fmt_date(past.index[-1])}, against {got['all']:+.1f}% for the equal-weight universe, "
                  f"with a max drawdown of {record.worst_fall(past[buy_list.BOOK])['fall']:.0f}%, after costs and before tax. Luck matters a lot with 20 stocks: taking BUY stocks in a random order gave 16% to 26% in eight tries, "
                  "and starting some weeks later gave 24% to 31%. On 1999 to 2009, buying this list did not clearly beat holding every stock.")
    note(f"<b>BUY</b> is this site's label for a stock in Stage 2 (above a rising 30-week MA) with RS {buy_list.BUY_RS} or more and above its 50-DMA. Surge is a different idea: it scores how strongly and steadily a stock rose over a year. "
         f"A stock can be in both.<br><br>Every week's last close decides, and trades are made at the next session's close. A stock is sold when its RS is below {buy_list.SELL_RS}, or when it leaves the Nifty Total Market. "
         f"Empty places go to the BUY stocks with the highest RS, about 5% each. Nothing else triggers a sale: not a stop-loss, and not the BUY label turning to HOLD. Each trade costs 0.15%." + tested)


# --- Guide ------------------------------------------------------------------
ACTION_RULES = (
    ("BUY★", "Stage 2, RS 80 or more, above the 50-DMA, and 0 to 5% above the pivot of a breakout from the last 10 sessions, with no other breakout in the 10 before"),
    ("BUY", "Stage 2, RS 80 or more, above the 50-DMA"),
    ("HOLD", "Stage 2 with RS 50 to 79; or RS 80 or more in Stage 3 or below the 50-DMA"),
    ("WAIT", "Stage 2 with RS below 50, or too little history"),
    ("WATCH★", "Stage 1 with RS 80 or more"),
    ("WATCH", "Stage 1 with RS 50 to 79"),
    ("REDUCE", "Stage 3 with RS 50 to 79"),
    ("SELL", "Stage 4, or Stage 3 with RS below 50"),
    ("AVOID", "Stage 1 with RS below 50"),
)


PERFORMANCE_TERMS = (
    ("Backtest", "The rule tried on past prices. It is not a live record and usually looks better than what follows."),
    ("Live", "Followed day by day from 31 Dec 2026 as a paper portfolio, with no real money. Also called paper trading or forward testing."),
    ("Since inception", "From the first day of the record shown."),
    ("MTD, YTD", "Month to date and year to date: the return since the last close of the previous month or year."),
    ("CAGR", "Compound annual growth rate: the steady yearly return that would give the same final value."),
    ("Growth of ₹100", "What ₹100 put in on the first day is worth."),
    ("Benchmark", "What a portfolio is measured against."),
    ("Nifty 500 TRI", "The Total Return Index, with dividends reinvested. The plain Nifty 500 is the price return index, without dividends."),
    ("Equal-weight universe", "Every stock a portfolio could have picked, bought in equal amounts on the first day and not rebalanced. For Surge that is the Nifty Total Market. For S1 to S6 it is chosen again once a year."),
    ("Excess return", "The portfolio's return minus the benchmark's, in percentage points (pp). Some sites call it active return. It is not adjusted for risk, so it is not alpha."),
    ("Drawdown", "How far the value is below its highest point so far. Max drawdown is the deepest one."),
    ("Volatility", "How widely returns swing, as a yearly figure (annualised standard deviation)."),
    ("Beta", "How much the portfolio usually moves when the benchmark moves 1%."),
    ("Tracking error", "How far the portfolio's returns usually stray from the benchmark's over a year."),
    ("t-statistic", "How large the average excess return is next to its margin of error. Below 2, luck is still a fair explanation."),
    ("Contribution to return", "How many percentage points one stock added to the portfolio's return, or took away."),
    ("Rebalance", "Selling stocks that no longer fit the rule and buying the ones that now do."),
    ("Win rate", "The share of closed trades that made money."),
)
CHART_TERMS = (
    ("MA, DMA", "Moving average: the average close over a period. The 30-week MA covers 30 weeks, the 50-DMA 50 trading days."),
    ("Extension", "How far the price is above or below its 30-week MA. More than 20% above is called extended."),
    ("Market breadth", "How many stocks share in a move, for example the share above their 30-week MA."),
    ("RS line", "Price divided by the Nifty 500. It rises when the stock beats the index. RS, the rank from 1 to 99, is a different measure."),
    ("Pivot", "The price a stock must close above to break out: here, the highest high of the last 50 sessions."),
    ("Relative volume", "The last session's volume against the average of the 50 before."),
    ("Up/down volume", "Volume on rising days divided by volume on falling days, over 50 sessions. Above 1.3 is accumulation (buying), below 0.7 distribution (selling)."),
    ("VCP", "Volatility contraction pattern: price swings that get smaller while volume dries up. The idea is Minervini's, the detector is ours."),
    ("Turnover", "The value of shares traded in a day, in rupees."),
    ("ATR", "Average true range: the usual daily move."),
)


def page_methodology() -> None:
    heading("Guide", "What the numbers mean, how the labels are made, and how far to trust them.")
    section("Stage")
    note("A stock's stage says where its price sits against its 30-week moving average (MA), the average close of the last 30 weeks.")
    write(ui.stage_bar(BREADTH["stages"]))
    section("Relative strength (RS)")
    note("A rank from 1 to 99 of the last year's return, with the latest three months counting double. RS 90 means the stock did better than about "
         "90% of the others. It says how strong a stock has been, not how strong it will be.")
    section("Action labels")
    write(ui.table([("Label", False), ("When a stock gets it", False), ("Today", True)],
                   [[ui.action_chip(label), rule, f"{int((DATA['Action'] == label).sum()):,}"] for label, rule in ACTION_RULES], "Action labels"))
    section("Surge")
    note(SURGE_IS + " The Surge portfolio follows the strongest of these stocks on paper. The exact calculation is our own and is not published here.")
    section("Glossary")
    for title, terms, shown in (("Performance terms", PERFORMANCE_TERMS, True), ("Price and volume terms", CHART_TERMS, False)):
        with st.expander(title, expanded=shown):
            write(ui.table([("Term", False), ("Meaning", False)], [[f"<b>{ui.esc(term)}</b>", ui.esc(meaning)] for term, meaning in terms], title))
    section("How far to trust it")
    note("In a backtest on the Nifty 500 from 2018 to 2026, holding the 20 BUY stocks with the highest RS, rebalanced weekly, had a CAGR of 21.7% before tax against "
         "9.9% for the equal-weight universe. Its max drawdown was 43%. That is close to a plain momentum strategy, so it adds little to one you already run. "
         "Backtests always look better than what follows; the paper portfolios on this site are there to check.")
    section("Stage, RS and signal formulas")
    sections = [
        (
            "The universe",
            "The official Nifty Total Market constituent CSV is authoritative; the live count is read "
            "from the file rather than hard-coded. Symbols NSE reserves for corporate actions (the "
            "DUMMY prefix) are excluded before anything is computed, so the analytical universe is "
            f"{len(SNAP.universe):,} constituents in this snapshot, of which {len(DATA):,} have "
            f"usable prices and {BREADTH['classified']:,} have enough history for a stage. Industry is exactly the CSV's Industry field, never "
            "remapped. There is no F&O filter.",
        ),
        (
            "Before the move (setups)",
            "Most of this site measures what has already happened: a breakout is "
            "confirmed after it breaks out. Locked-spec v2.2 adds the structure that precedes "
            "it, sourced from Minervini alongside Weinstein and O'Neil rather than invented. "
            "The RS line is Close ÷ Nifty 500 on the sessions both actually traded; when it "
            "reaches a 52-week high while price is still 5% or more below its own, the RS line "
            "has made a new high before price — O'Neil's early sign. Contraction splits the 50-session base "
            "into five blocks and compares the last block's high-low range against the first; "
            "volume dry-up compares the last ten sessions against the fifty before them, which "
            "is the opposite instrument to the relative volume used for breakouts. The pivot is "
            "the highest high of the 50 sessions before the latest one, and a breakout is a close "
            "above it. Stage 1 readiness counts five conditions. Apart from the pivot, none of it "
            "is a decision rule. In our tests VCP stocks did about as well as other Stage 2 "
            "stocks, and Stage 1 stocks scoring 4 or 5 still trailed the market. "
            "Three of the trend template's eight thresholds are provisional — the 52-week-low, "
            "52-week-high and RS cut-offs are transcribed from the published template and await "
            "verification against NSE history; the other five are structural comparisons and "
            "carry no invented number.",
        ),
        (
            "Information boundary",
            "Decisions are pre-market for the upcoming session. For decision session D only information "
            "through the latest completed NSE session T may be used; no upcoming or incomplete session "
            "enters any calculation. Missing history produces explicit insufficiency, never a "
            "fabricated value.",
        ),
        (
            "Relative strength",
            "Returns are measured over 3, 6, 9 and 12 calendar months, each referenced to the last "
            "session on or before the calendar date. They blend as 0.40×3M + 0.20×6M + 0.20×9M + "
            "0.20×12M with no skip month. The cross-sectional score is rank(blend, pct, method='min') "
            "× 98 + 1, rounded to an integer 1–99. Bands: 80–99 leadership, 50–79 adequate, below 50 "
            "lagging. Ranking happens before any liquidity filter, so UI filters never change a rank.",
        ),
        (
            "Stage",
            "The 30-week MA is a simple average over every valid session in a 30-calendar-week window "
            "ending at T — not a fixed 150-row trading-day average. Slope is the 10-session percentage "
            "change in that average. Stage 2 Advancing: close above the line, slope positive. Stage 4 "
            "Declining: at or below, slope not positive. When only one of the two holds, the last "
            "trend decides: after Stage 2 it is Stage 3 Topping, after Stage 4 it is Stage 1 Basing. "
            "Most Stage 3 spells are pullbacks that last days, not tops. A stock with no earlier "
            "trend in its history has no stage.",
        ),
        (
            "The 10-week MA",
            "Adopted in locked-spec v2.1, built with exactly the same calendar-window construction as "
            "the 30-week MA so the two are directly comparable. It is a trend reference and a "
            "checklist input; it does not reclassify Stage and no locked signal depends on it.",
        ),
        (
            "52-week range, volume and accumulation",
            "The 52-week high is the maximum adjusted High over the preceding 52 calendar weeks, "
            "requiring at least 200 valid sessions; the 52-week low mirrors it exactly. Proximity means "
            "close at or above 97% of that high. Relative volume divides the latest completed session's "
            "volume by the mean of the 50 sessions before it, which excludes the session itself. Up/down volume "
            "sums up-volume against down-volume over the 50 completed sessions ending at T; unchanged "
            "closes count as neither. Bands: above 1.5 strong accumulation, above 1.3 accumulating, "
            "0.7–1.3 neutral, below 0.7 distribution warning, below 0.6 heavy distribution.",
        ),
        (
            "Breakout and confirmation",
            "A breakout is a Stage 2 close above the highest high of the 50 sessions before it, on a "
            "relative volume above 1.5. It belongs to that one session. Confirmation additionally "
            "requires up/down volume above 1.3. A stock is in buy range while it is in Stage 2, broke out in "
            "the last 10 sessions with no other breakout in the 10 before, and is 0 to 5% above that pivot. The 5% is O'Neil's limit "
            "for chasing.",
        ),
        (
            "Timing warnings",
            "Extended is close above 1.20 × the 30-week MA. Below 50-DMA is close under the average of the last 50 "
            "completed sessions. Below 50-DMA turns a BUY into a HOLD. Extended is a warning "
            "about size only: extended leaders did no worse in our tests. Neither "
            "reclassifies Stage. The guide's pullback-with-volume-drying condition was held open "
            "through v2.1 for want of a precise definition; v2.2 closes it by sourcing the "
            "concept from Minervini rather than inventing one. See \u201cBefore the move\u201d above.",
        ),
        (
            "The Action layer",
            "Stage 4 is always SELL. Stage 3 is HOLD at RS 80+, REDUCE at 50–79, SELL below 50. "
            "Stage 1 is WATCH★ at RS 80+, WATCH at 50–79, AVOID below 50. In Stage 2, RS below 50 "
            "gives WAIT, 50–79 gives HOLD, and 80+ gives BUY while the close is above its 50-DMA, "
            "else HOLD. BUY★ is a BUY that is also in buy range. "
            "Tested on 20 equal places filled by highest RS and rebalanced weekly, these labels had a CAGR of "
            "21.7% on the Nifty 500 from 2018 to 2026 before tax, against 9.9% for the equal-weight "
            "universe, with a max drawdown of 43%. The old labels had a CAGR of \u22120.6% with half "
            "the money in cash. The rules were picked "
            "from eight versions on 2010–2017. A BUY is close to a momentum rank, so expect overlap "
            "with a momentum book.",
        ),
        (
            "Liquidity",
            "The 20-session mean of close × volume; liquid means above ₹5 crore. This is a "
            "presentation filter only and never re-ranks the RS universe.",
        ),
        (
            "Attribution and limits",
            "Each rule belongs to one author. Stan Weinstein: the stages, the 30-week MA, Mansfield "
            "relative strength and the 2× weekly volume test. William O'Neil: the RS rank, 50-session "
            "up/down volume, the breakout on heavy volume and the 5% buy range; the 40/20/20/20 weights "
            "are the common reconstruction of his rating, not a published formula. Ours: the pivot as a "
            "50-session high, the 1.3 and 0.7 up/down marks, the 10-session window, trend health, "
            "readiness and Next in line. The trend template and the "
            "volatility-contraction pattern added in v2.2 follow Mark Minervini, whose numeric "
            "criteria are implemented verbatim while the contraction detector is ours, and whose "
            "template thresholds remain provisional pending verification against the source text. "
            "The nine-label mechanical "
            "mapping is this project's specification adopted from the supplied NSE Signal "
            "Interpretation Guide, not a verbatim rule from either book. Prices are end-of-day from "
            "NSE, adjusted for splits, bonuses, demergers, rights and dividends of 10% or more, and so is volume. Figures are for study, not "
            "real-time execution.",
        ),
    ]
    for title, body in sections:
        with st.expander(title):
            note(ui.esc(body))
    with st.expander("This snapshot"):
        st.json({
            "decision_date": None if SNAP.decision_date is None else f"{SNAP.decision_date:%Y-%m-%d}",
            "previous_session": None if SNAP.previous_date is None else f"{SNAP.previous_date:%Y-%m-%d}",
            "universe_rows": int(len(SNAP.universe)),
            "research_rows": int(len(DATA)),
            "with_a_stage": BREADTH["classified"],
            "valid_rs": int(BREADTH.get("valid_rs", 0)),
            "stages": BREADTH["stages"],
            "above_30_week_pct": round(float(BREADTH["pct_above_ma_30w"]), 2),
            "confirmed_breakouts": int(BREADTH["breakout_confirmed"]),
            "price_panel_available": cached_panel()[0] is not None,
            "breadth_history_sessions": 0 if SNAP.breadth is None else int(len(SNAP.breadth)),
            "unavailable": SNAP.missing,
        })


PAGES = {
    "Dashboard": page_dashboard,
    "Setups": page_setups,
    "Screener": page_screener,
    "Industries": page_industries,
    "Market": page_market,
    "Movers": page_movers,
    "Stock": page_stock,
    "Track record": page_track_record,
    "Surge": page_surge_scores,
    "Surge portfolio": page_surge_portfolio,
    "BUY portfolio": page_buy_portfolio,
    "Live test": page_live_test,
    "Methodology": page_methodology,
}
PAGES[VIEW]()
write(theme.FOOTER)
with st.container(key="address"):
    st.html(theme.ADDRESS_JS, unsafe_allow_javascript=True)
