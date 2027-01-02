"""RS-Stages: relative strength and stages for NSE stocks.

Presentation layer only. Every number rendered here comes from the validated
repository snapshot published by the Real Data Research Audit; this module
performs no locked calculation of its own. Filters change what is displayed,
never what was computed.

The pages are drawn in the browser by one component (``rs_stages/ui/site.js``)
from the data and sentences that ``rs_stages/ui/site.py`` prepares. Only the full
record of a portfolio (``?view=Track record``) is still built from Streamlit's own
widgets. Every address the site has ever used still opens (``site.VIEWS``).
"""
from __future__ import annotations

import logging
import math
import pathlib
import pickle
import sys
import zlib
from urllib.parse import parse_qsl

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
if _changed := tuple(sorted((str(path), path.stat().st_mtime_ns) for path in (pathlib.Path(__file__).parent / "rs_stages").rglob("*.*")
                            if path.suffix in {".py", ".js", ".css"} and path.stat().st_mtime > _started)):
    use_current_files(_changed)

from rs_stages import buy_list, climb, live_test, prices, record
from rs_stages.quant import TREND_TEMPLATE_RISING_SESSIONS
from rs_stages.ui import charts, dispatch, site, theme
from rs_stages.ui import components as ui
from rs_stages.ui.books import (
    ALL, BOOKS, BUYS, LIVE, MAIN, N500, ONLY_BOUGHT, OTHER, PAST, SHORT, SINCE, TRI, VARIANTS,
    book_title, finished_months, group, how_chosen, only_bought, records, since_bought,
)
from rs_stages.ui.loaders import load_price_panel, load_snapshot, panel_matches
from rs_stages.ui.theme import fmt_date

st.set_page_config(page_title="Surge · NSE stock strength", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")
st.markdown(theme.stylesheet(), unsafe_allow_html=True)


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


@st.cache_resource(ttl=1800, max_entries=1, show_spinner="Preparing the pages…")
def _store(day, mark: int) -> dict:
    """What every page needs for the data of `day`. `mark` changes with the snapshot and the paper portfolios."""
    return site.store(cached_snapshot(), cached_panel()[0], cached_days())


def cached_store() -> dict:
    """The day's pages, prepared once and prepared again when the data behind them changes."""
    snap = cached_snapshot()
    behind = (snap.research, snap.previous, snap.breadth, len(snap.universe), climb.load(), buy_list.load(), live_test.load(), cached_panel()[1])
    return _store(snap.decision_date, zlib.crc32(pickle.dumps(behind)))


SNAP = cached_snapshot()
DATA = SNAP.research
INDUSTRIES = DATA["Industry"].dropna().astype(str).unique().tolist() if "Industry" in DATA.columns else []
COMPANY = DATA.set_index("Symbol")["Company Name"].to_dict() if "Company Name" in DATA.columns else {}


# --- navigation -------------------------------------------------------------
# The address decides the page. The component draws a clicked page at once and then reports it here; this changes the
# address, and the rerun tells the component which page the address now asks for. So Back, bookmarks and links all work.
state = st.session_state
SITE = "site"


def _strongest() -> str:
    """The stock page needs a subject: the strongest stock the rules call a BUY."""
    ordered = site.strongest_first(DATA)
    buys = ordered[ordered["Action"].astype(str).str.startswith("BUY")]
    names = (buys if len(buys) else ordered)["Symbol"].dropna().astype(str)
    return names.iloc[0] if len(names) else ""


def _moved() -> None:
    """A page was opened inside the component. Only the addresses' own keys are taken over."""
    at = state[SITE].get("at") or {}
    asked = dict(parse_qsl(str(at.get("url", "")).lstrip("?")))
    st.query_params.from_dict({k: v for k, v in asked.items() if k in site.KEYS})


PARAMS = {k: st.query_params[k] for k in site.KEYS if st.query_params.get(k)}
ROUTE = site.route(PARAMS, set(COMPANY), INDUSTRIES)
PAGE = ROUTE["page"]
if PAGE == "stock" and not ROUTE["symbol"]:
    ROUTE["symbol"] = _strongest()
if state.get("_address") != PARAMS:
    state["_address"] = PARAMS
    if "book" in ROUTE:
        state["record_book"] = ROUTE["book"]
    if "kind" in ROUTE:
        state["record_kind"] = ROUTE["kind"]


# --- notices ----------------------------------------------------------------
MISSING_TITLES = {
    "panel": "Price history is not published yet",
    "previous": "The previous day's data is not available",
    "breadth": "Market history is not published yet",
    "v21_fields": "This snapshot predates locked-spec v2.1",
    "v22_fields": "The setup measurements are not published yet",
    "v24_fields": "Waiting for the first run on the corrected formulas",
}


def old_notice(newest, what: str = "prices") -> list[str] | None:
    """Say so when an update has been missed: the site then keeps its last good data."""
    if newest is None or pd.isna(newest) or not prices.is_old(newest):
        return None
    advice = "Prices and labels may have changed since then." if what == "prices" else "Values may have changed since then."
    return [f"Old {what}: last updated for the close on {fmt_date(newest)}", f"A daily update was missed, or the market was closed for several days. {advice}"]


def lag_notice() -> list[str] | None:
    """Dates are per stock: the provider updates larger names first, so some can lag by a session."""
    coverage = SNAP.date_coverage
    if not coverage.is_split:
        return None
    dates = pd.to_datetime(DATA["Date"], errors="coerce")
    behind = DATA[dates.dt.normalize() != coverage.latest].sort_values("Symbol")
    shown = [f"{s} ({d:%-d %b})" if pd.notna(d) else s for s, d in zip(behind["Symbol"], dates[behind.index])]
    return ["Not every stock is on today's close",
            f"{coverage.current_count:,} of {len(DATA):,} stocks are on {fmt_date(coverage.latest)}. The other {coverage.lagging_count:,} are still on an earlier close because the price provider "
            f"is late with them (provider lag). Each stock's numbers are right for its own date. Behind: {', '.join(shown[:60])}{f' and {len(shown) - 60} more' if len(shown) > 60 else ''}."]


def notices() -> list[list[str]]:
    """Everything the reader must know before using the page."""
    lacking = {k: v for k, v in SNAP.missing.items() if v} | ({"panel": cached_panel()[1]} if cached_panel()[1] else {})
    found = [[MISSING_TITLES.get(k, "Unavailable"), v] for k, v in lacking.items()]
    aged = [old_notice(SNAP.decision_date)] if PAGE != "portfolios" else []
    if PAGE in ("today", "portfolios") and not any(aged):                       # one missed update is told once
        aged.append(old_notice(min((t.index[-1] for t in records()[LIVE] if len(t)), default=None), "portfolio values"))
    found += aged
    if PAGE == "today":
        found.append(lag_notice())
    return [n for n in found if n]


# --- the component ------------------------------------------------------------
# The day's data and the page script go to the browser once, through their own element, which Streamlit does not send
# again while it is unchanged. Every click afterwards sends only the route and, on a stock's page, that stock.
with st.container(key="store"):
    st.components.v2.component("surge_store", js=site.assets()["js"])(data={"data": cached_store(), "css": site.assets()["css"]}, key="store_data")
st.components.v2.component(
    "surge_site", html='<div id="app">Loading…</div>',
    js="""export default c => {
      const show = () => window.__surge.mount(c);
      if (window.__surge) show(); else addEventListener("surge-ready", show, { once: true });
    }""",
)(
    data={
        "route": ROUTE, "echo": (state.get(SITE, {}).get("at") or {}).get("id"), "notes": [] if PAGE == "record" else notices(),
        "detail": site.stock(can_test_200(DATA), ROUTE["symbol"], cached_panel()[0]) if PAGE == "stock" else None,
    },
    key=SITE, on_at_change=_moved,
)


# --- the full record ----------------------------------------------------------
def heading(title: str, subtitle: str = "", tag: str = "") -> None:
    sub = f'<div class="ws-page-sub">{subtitle}</div>' if subtitle else ""
    write(f'<h1 class="ws-page-title">{ui.esc(title)}{" " + ui.tag(tag) if tag else ""}</h1>{sub}')


def section(title: str, link: str = "", href: str = "") -> None:
    write(ui.section_title(title, link, href))


def note(markup: str) -> None:
    write(f'<div class="ws-note">{markup}</div>')


def draw(series: list[dict], element_id: str, height: int = 320) -> None:
    """Every chart on the site goes through here."""
    st.iframe(charts.line_chart(series, element_id=element_id, height=height), height=height + 4)


def points(frame: pd.DataFrame, column: str, digits: int = 2) -> list[dict]:
    """One column of a date-indexed frame as chart points; gaps are left out."""
    if column not in frame.columns:
        return []
    values = pd.to_numeric(frame[column], errors="coerce").dropna()
    return [{"time": f"{pd.Timestamp(d):%Y-%m-%d}", "value": round(float(v), digits)} for d, v in values.items()]


def stock_cell(symbol: str) -> str:
    """A portfolio's stock, linked only when this site has a page for it."""
    return ui.symbol_cell(symbol, COMPANY.get(symbol), symbol in COMPANY)


def warn_if_old(newest, what: str = "prices") -> None:
    if told := old_notice(newest, what):
        write(f'<div class="ws-missing ws-old" role="status"><b>{told[0]}</b><br>{told[1]}</div>')


def sessions(n: int) -> str:
    return f"{n:,} session{'' if n == 1 else 's'}"


def percent(value: float) -> str:
    return ui.signed(f"{value:+.1f}%", value)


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


# --- the page's end -----------------------------------------------------------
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


if PAGE == "record":
    with st.container(key="record"):
        page_track_record()
        write(theme.FOOTER)
elif PAGE == "today":
    with st.container(key="refresh"):
        _manual_trigger_control()
with st.container(key="address"):
    st.html(theme.ADDRESS_JS, unsafe_allow_javascript=True)
