"""What every page of the site shows: the numbers, and every sentence that changes with them.

`site.js` draws the pages from this. Nothing here calculates a signal: it reads the published snapshot and the
paper-portfolio records, rounds, and words them so that each sentence stays true on any day, not only on the day it was written.
"""
from __future__ import annotations

import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from .. import buy_list, climb, live_test, record, signal_card
from ..market import industry_leadership
from ..movers import rs_movers, transitions
from ..quant import ma_10w_series, ma_30w_series
from ..screener import TREND_HEALTH_CONDITIONS, TREND_TEMPLATE_CONDITIONS, next_in_line
from . import books, components as ui, words
from .theme import fmt_number, fmt_pct, fmt_price, fmt_ratio, to_float

HERE = Path(__file__).parent
#: An industry with fewer stocks says more about one company than about the industry.
MIN_INDUSTRY = 5
#: Trading days below which a live record is called too early to judge.
EARLY = 63
#: The chart on a stock's page covers about a year.
CHART_SESSIONS = 260
#: Sessions a sudden fall stays on the stock's page: the stretch over which such stocks did worse in the test.
FALL_SHOWN = 63
#: Ready-made lists by the letter that marks them on a stock.
LETTERS = {"T": "Trend template", "R": "RS line new high before price", "V": "VCP", "O": "Stage 1 ready", "N": "Next in line", "M": "Multiple setups (2+)", "A": "All three authors"}
INDUSTRY_SHORT = {
    "Oil Gas & Consumable Fuels": "Oil and gas", "Financial Services": "Financials", "Information Technology": "IT", "Consumer Durables": "Consumer durables",
    "Metals & Mining": "Metals, mining", "Telecommunication": "Telecom", "Construction Materials": "Cement, materials", "Automobile and Auto Components": "Automobiles",
    "Media Entertainment & Publication": "Media", "Fast Moving Consumer Goods": "Consumer goods", "Capital Goods": "Capital goods", "Consumer Services": "Consumer services",
}
UPPER = re.compile(r"\b(Fsn|Jsw|Jk|Uti|Nmdc|Itc|Gmr|Idbi|Irb|Pcbl|Hfcl|Mtar|Ntpc|Ongc|Bse|Cdsl|Kpit|Nbcc|Pnb|Sjvn|Tvs|Lic|Mrf|Nhpc|Rbl)\b")


# --- numbers and names --------------------------------------------------------
def num(value: Any, digits: int = 1) -> float | int | None:
    """A number the page can read, or None."""
    value = to_float(value)
    if not math.isfinite(value):
        return None
    return (round(value, digits) or 0.0) if digits else int(math.floor(value + 0.5))


def half(value: float, digits: int = 1) -> float:
    """Rounded half away from zero, as the page does, so a sentence and a table never differ."""
    unit = 10**digits
    return math.copysign(math.floor(abs(value) * unit + 0.5 + 1e-9) / unit, value)


def pct(value: float, digits: int = 1) -> str:
    """A signed percentage with a real minus sign. Zero has no sign."""
    shown = half(value, digits)
    return ("+" if shown > 0 else "−" if shown < 0 else "") + f"{abs(shown):.{digits}f}%"


def tidy(name: Any, symbol: str) -> str:
    """A company's name without Ltd, and not in capitals."""
    if name is None or name != name:
        return symbol
    text = re.sub(r"\s+(ltd|limited)\.?$", "", str(name).strip(), flags=re.I)
    if len(text) > 6 and " " in text and text == text.upper():
        text = re.sub(r"(^|[ (&])([a-z])", lambda m: m[1] + m[2].upper(), text.lower()).replace(" And ", " and ").replace(" Of ", " of ")
        text = UPPER.sub(lambda m: m[0].upper(), text)
    return text


def short_name(name: str) -> str:
    """Two words of a name, for a sentence or a narrow column."""
    parts = name.split()
    parts = parts[:3] if parts[:1] == ["The"] or (len(parts) > 2 and parts[1] in ("&", "and", "of")) else parts[:2]
    return " ".join(parts)


def industry_name(value: Any) -> str:
    return INDUSTRY_SHORT.get(str(value), str(value)) if value is not None and value == value else "Other"


def joined(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


def count(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def long_date(day) -> str:
    return f"{pd.Timestamp(day):%A %-d %B}"


def plain(text: Any) -> str:
    """The checklists' wording without their dashes, dots and side notes."""
    out = str(text or "")
    for old, new in (
        (" — ", ", "), (" · ", ", "), ("The drop back to the line", "The drop back to the 30-week MA"), (", provisional threshold", ""), (" (needed at a breakout)", ""),
        (" confirms a breakout", ""), (" confirms accumulation (IBD's own mark is 1.0)", ", a sign of buying"), (" (thresholds provisional)", ""),
        ("Minervini: a contracting range on drying volume is a volatility contraction pattern (VCP)", "Minervini: it also shows a VCP, price swings that shrink while volume dries up"),
    ):
        out = out.replace(old, new)
    return out


def fraction(share: float) -> str:
    """A share in the words people use for it."""
    for least, said in ((0.95, "Almost all"), (0.85, "Nine in ten"), (0.775, "Four in five"), (0.71, "Three in four"), (0.63, "Two in three"), (0.55, "Three in five")):
        if share >= least:
            return said
    return "About half"


# --- the day's stocks ---------------------------------------------------------
def sparks(panel, points: int = 16, sessions: int = 63) -> dict[str, str]:
    """Three months of closes per stock as 16 heights from 0 to z, small enough to send for every stock."""
    out, digits = {}, "0123456789abcdefghijklmnopqrstuvwxyz"
    for symbol, closes in ({} if panel is None else panel.tails(sessions)).items():
        if len(closes) < 20:
            continue
        picked = [closes[round(i * (len(closes) - 1) / (points - 1))] for i in range(points)]
        low, high = min(picked), max(picked)
        out[symbol] = "".join(digits[round((v - low) / ((high - low) or 1) * 35)] for v in picked)
    return out


def stage_number(value: Any) -> int:
    found = re.match(r"Stage ([1-4])", str(value))
    return int(found[1]) if found else 0


def setups(data: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The stocks on each ready-made list."""
    ready = pd.to_numeric(data["Stage1_Readiness"], errors="coerce") >= 4 if "Stage1_Readiness" in data.columns else pd.Series(False, index=data.index)
    evidence = sum((ready if column == "Stage1_Readiness" else words.flag(data, column)).astype(int) for _, column in words.SETUP_CONDITIONS)
    marked = data.assign(Setup_Evidence=evidence)
    return {name: (rule(next_in_line(marked)) if name == "Next in line" else rule(marked)) for name, (_, rule) in words.SETUPS.items()}


def strongest_first(data: pd.DataFrame) -> pd.DataFrame:
    """By the blend behind RS, so that stocks sharing an RS keep their true order."""
    return data.sort_values(["RS_Blend" if "RS_Blend" in data.columns else "RS_Score", "Symbol"], ascending=[False, True], na_position="last")


def stock_rows(data: pd.DataFrame, days: dict[str, float], spark: dict[str, str], lists: dict[str, pd.DataFrame], in_surge: set[str], in_buys: set[str], scores) -> list[list]:
    """One short row per stock, strongest first. `site.js` names the columns in the same order."""
    places = {} if scores is None else {r.symbol: (i, r.score, r.score_before) for i, r in enumerate(scores.itertuples(), start=1)}
    members = {letter: set(lists[name]["Symbol"]) for letter, name in LETTERS.items()}
    rows = []
    for r in strongest_first(data).to_dict("records"):
        s, place = r["Symbol"], places.get(r["Symbol"], (None, None, None))
        day = days.get(s)
        rows.append([
            s, tidy(r.get("Company Name"), s), industry_name(r.get("Industry")), stage_number(r.get("Stage")), str(r.get("Action")), num(r.get("RS_Score"), 0), num(r.get("Close"), 2),
            None if day is None else num(day * 100, 3), num(to_float(r.get("R3M")) * 100, 2), num(to_float(r.get("R12M")) * 100, 1), num(r.get("Ext_Pct"), 3),
            num(r.get("Pct_From_52W_High"), 2), place[0], num(place[1], 2), None if place[2] is None else num(to_float(place[1]) - to_float(place[2]), 2),
            int(s in in_surge), int(s in in_buys), int(bool(r.get("Liquid_UI_Filter"))), "".join(k for k, held in members.items() if s in held), spark.get(s, ""),
        ])
    return rows


# --- one stock ----------------------------------------------------------------
def sudden_fall(symbol: str, action: str, panel) -> tuple[str, str]:
    """(what happened, what it means) for the stock's fastest two-session fall of the last three months, or two empty texts."""
    history = None if panel is None else panel.series(symbol)
    if history is None or len(history) < 3:
        return "", ""
    moves = (history / history.shift(2) - 1).iloc[2:].tail(FALL_SHOWN) * 100
    told = signal_card.sudden_fall_note(round(float(moves.min()), 6), action)
    if not told:
        return "", ""
    first, rest = told.split(". ", 1)
    return f"{first}, to {books.fmt_date(moves.idxmin())}.", f"{rest} This note stays for {FALL_SHOWN} sessions."


def _yes(value: Any) -> str:
    return "–" if value is None or value != value else "Yes" if value else "No"


def all_numbers(row: pd.Series) -> list[list]:
    """Every published field behind the page, each with its definition: [title, [[name, value, meaning], …]]."""
    health = [(label, signal_card.answer(row, field)) for field, label in TREND_HEALTH_CONDITIONS if field in row.index]
    ma30, close = to_float(row.get("MA_30W")), to_float(row.get("Close"))
    back = (ma30 / close - 1) * 100 if close else math.nan
    readiness, to_pivot = to_float(row.get("Stage1_Readiness")), to_float(row.get("Pct_To_Pivot"))
    answer = lambda field: _yes(signal_card.answer(row, field))
    cards = [
        ["Strength", [
            ("RS blend", fmt_number(row.get("RS_Blend"), 4), "0.40 × 3M + 0.20 × 6M + 0.20 × 9M + 0.20 × 12M return, before ranking."),
            ("Mansfield relative strength", fmt_pct(row.get("Mansfield_RS")), "Weinstein's measure: the RS line against its own 52-week average."),
            ("RS line", fmt_number(row.get("RS_Line"), 4), "Close ÷ Nifty 500, on days both traded."),
            ("RS line, 52-week high", fmt_number(row.get("RS_Line_High_52W"), 4), "Highest RS line in 52 calendar weeks."),
        ]],
        ["Averages", [
            ("30-week MA", fmt_price(ma30), "Average close over 30 calendar weeks."),
            ("Move back to the 30-week MA", fmt_pct(back), "What the price would have to do to return there."),
            ("30-week MA slope", fmt_pct(row.get("MA_30W_Slope_10S_Pct")), "Change in that average over 10 sessions."),
            ("10-week MA", fmt_price(row.get("MA_10W")), "Same method, shorter. Not used for the stage."),
            ("50-DMA", fmt_price(row.get("SMA_50")), "Average of the last 50 closes."),
            ("Below 50-DMA", answer("Below_50DMA"), "Turns a BUY into a HOLD. Does not change the stage."),
        ]],
        ["Volume", [
            ("Relative volume", fmt_ratio(row.get("Volume_Ratio")), "Last session against the average of the 50 before."),
            ("Weekly relative volume", fmt_ratio(row.get("Volume_Ratio_4W")), "Last five sessions against a usual week. Weinstein wants 2×."),
            ("Up/down volume", fmt_ratio(row.get("U_D")), "Volume on rising days over volume on falling days, 50 sessions. Below 0.7 is distribution (selling), below 0.6 heavy."),
            ("Avg daily turnover above ₹5 Cr", _yes(row.get("Liquid_UI_Filter")), "A filter only. It never changes a rank."),
        ]],
        ["Breakout", [
            ("Breakout", _yes(row.get("Breakout")), "Stage 2, close above the pivot (the high of the 50 sessions before), relative volume above 1.5×."),
            ("Confirmed", _yes(row.get("Breakout_Confirmed")), "The breakout, plus up/down volume above 1.3."),
            ("In buy range", _yes(row.get("In_Buy_Range")), "0 to 5% past the pivot of a fresh breakout: one in the last 10 sessions, with no other in the 10 before it."),
            ("Breakout pivot", fmt_price(row.get("Breakout_Pivot")), "The price that fresh breakout started from. Empty without one."),
            ("Within 3% of the 52-week high", answer("Near_52W_High"), "Highest price in 52 calendar weeks."),
        ]],
    ]
    if {"Contraction_Ratio", "Trend_Template_Score"} <= set(row.index):
        cards.append(["Volatility contraction pattern (VCP)", [
            ("Contraction", fmt_ratio(row.get("Contraction_Ratio")), "Recent swings against the start of the 50-session base. 0.60× or less is tight."),
            ("Volume dry-up", fmt_ratio(row.get("Volume_DryUp")), "Last 10 sessions against the 50 before. 0.80× or less is quiet."),
            ("Tighter steps", fmt_number(row.get("VCP_Contractions"), 0), "Out of 4."),
            ("VCP", _yes(row.get("VCP_Setup") if pd.notna(row.get("Stage")) else None), "All of the above (at least 2 tighter steps), in Stage 2, with a base no deeper than 35%. Not a decision rule."),
            ("Pivot", fmt_price(row.get("VCP_Pivot")), "Highest high of the 50 sessions before the last."),
            ("To pivot", "Above it" if to_pivot < 0 else fmt_pct(to_pivot), "How far the price has to rise."),
            ("ATR (14-day)", fmt_pct(row.get("ATR_Pct"), signed=False), "Average true range: the usual daily move, as a % of the price."),
            ("Stage 1 readiness", "Stage 1 only" if math.isnan(readiness) else f"{int(readiness)} of 5", "Even 5 of 5 keeps the Stage 1 label."),
        ]])
    if health:
        met, early = ui.met_count(health)
        cards.append([f"Trend health (our own count): {met} of {len(health) - early}", [(label, _yes(passed), "") for label, passed in health]])
    return [[title, [list(r) for r in rows]] for title, rows in cards]


def chart(symbol: str, panel) -> dict | None:
    """A year of closes with the site's own two averages. None when the stock has traded for fewer than 40 sessions."""
    history = None if panel is None else panel.series(symbol)
    if history is None or len(history) < 40:
        return None
    frame = pd.DataFrame({"c": history, "a": ma_10w_series(history), "b": ma_30w_series(history)}).tail(CHART_SESSIONS)
    return {"d": [f"{d:%Y-%m-%d}" for d in frame.index]} | {k: [num(v, 2) for v in frame[k]] for k in "cab"}


def stock(data: pd.DataFrame, symbol: str, panel) -> dict:
    """Everything only the page of one stock needs. `data` is the snapshot with the 200-DMA age marked."""
    found = data[data["Symbol"] == symbol]
    if found.empty:
        return {"s": symbol, "missing": [
            f"{symbol} is not covered here" if symbol else "No stock to show",
            f"This site has pages for the {len(data):,} stocks of the Nifty Total Market index that have prices, and {symbol} is not one of them. It may be a smaller company, or have left "
            "the index or changed its symbol. Use the search box at the top to find another." if symbol else "Use the search box at the top to find one.",
        ]}
    row = found.iloc[0]
    action = str(row.get("Action"))
    conditions = [(label, signal_card.answer(row, field)) for field, label in TREND_TEMPLATE_CONDITIONS if field in row.index]
    authors = []
    for name, question, checks, line in (
        ("Weinstein", "Is the trend healthy?", signal_card.weinstein_checklist(row), signal_card.weinstein_line(row)),
        ("O’Neil", "Is it a leader, with buyers behind it?", signal_card.oneil_checklist(row), signal_card.oneil_line(row)),
        ("Minervini", "Is it in a strong, steady rise?", conditions, signal_card.minervini_line(row)),
    ):
        if not checks:
            continue
        met, early = ui.met_count(checks)
        said = ". ".join(p[:1].upper() + p[1:] for p in (re.sub(r"^[^:]+: ?", "", part) for part in plain(line.replace(" · ", "\n")).split("\n")) if p)
        authors.append([name, question, f"{met} of {len(checks) - early}" + (f", {early} too early to tell" if early else ""), [[plain(label), None if passed is None else int(passed)] for label, passed in checks], said and said.rstrip(".") + "."])
    wait = signal_card.wait_note(row, action)
    notes = [f"It is waiting for: {plain(wait)}" if wait else "", plain(signal_card.conflict_note(row)), plain(signal_card.caution_note(row))]
    get = lambda key, digits=1, by=1.0: num(to_float(row.get(key)) * by, digits)
    return {
        "s": symbol, "reason": plain(row.get("Action_Reason", "")), "date": f"{pd.Timestamp(row['Date']):%-d %b %Y}" if pd.notna(row.get("Date")) else "", "authors": authors,
        "notes": [n.rstrip(". ") + "." for n in notes if n], "fall": list(sudden_fall(symbol, action, panel)), "chart": chart(symbol, panel), "numbers": all_numbers(row),
        "m6": get("R6M", 1, 100), "m9": get("R9M", 1, 100), "high": get("High_52W", 2), "low": get("Low_52W", 2), "turnover": get("AvgValue20", 1, 1e-7), "ud": get("U_D", 2),
        "pivot": get("Pct_To_Pivot", 1), "atr": get("ATR_Pct", 1),
    }


# --- what changed -------------------------------------------------------------
def changes(data: pd.DataFrame, previous: pd.DataFrame | None) -> list[list]:
    """Every group of movers as [name, explanation, [[symbol, before, now], …]], the RS changes last."""
    if previous is None:
        return []
    groups = transitions(data, previous)
    breakout, confirmed = groups.get("New breakout"), groups.get("Newly confirmed breakout")
    if breakout and confirmed and list(breakout["rows"]["Symbol"]) == list(confirmed["rows"]["Symbol"]):
        groups.pop("Newly confirmed breakout")
        breakout["description"] += " All of them also have up/down volume above 1.3, which confirms it."
    text = lambda value: None if value is None or value != value else str(value).split(" — ")[0]
    out = [[words.CHANGE_NAMES.get(key, key), group["description"], [[r["Symbol"], text(r.get("Stage_From", r.get("Action_From"))), text(r.get("Stage_To", r.get("Action_To")))]
            for r in group["rows"].to_dict("records")]] for key, group in groups.items()]
    movers = rs_movers(data, previous, count=20)
    if len(movers):
        out.append(["Largest RS changes", "RS is a rank against all other stocks, so this is a change in place, not a return.",
                    [[r.Symbol, num(r.RS_Previous, 0), num(r.RS_Score, 0)] for r in movers.itertuples()]])
    return out


def left_the_high(data: pd.DataFrame, previous: pd.DataFrame | None) -> set[str]:
    """Stocks that were within 3% of their 52-week high at the last close and no longer are."""
    if previous is None or "Near_52W_High" not in data.columns or "Near_52W_High" not in previous.columns:
        return set()
    near = lambda frame: set(frame.loc[words.flag(frame, "Near_52W_High"), "Symbol"])
    return (near(previous) - near(data)) & set(data["Symbol"])


# --- the portfolios -----------------------------------------------------------
def session_after(day: pd.Timestamp) -> pd.Timestamp:
    """NSE's next trading day."""
    return pd.bdate_range(day + pd.Timedelta(days=1), day + pd.Timedelta(days=20)).difference(climb._closed())[0]


def trade_line(day: pd.Timestamp) -> tuple[str, str]:
    """(is a trade due, when the next one is) for Surge at the close of `day`."""
    _, traded = climb.next_review(day)
    if traded == session_after(day):
        return "A trade is due.", f"Surge, a paper portfolio, trades at the close on {long_date(traded)}."
    return "No trade is due.", f"Surge, a paper portfolio, next trades on {long_date(traded)}."


def sales(data: dict) -> str:
    """What Surge would sell if it traded on the latest weekly scores."""
    held, scores = data["holdings"], data["scores"]
    mine = set(held.loc[held["book"] == "monthly", "symbol"]) - {climb.CASH}
    if scores is None or not mine:
        return ""
    gone = sorted(mine - climb.choose(scores.set_index("symbol"), "monthly", mine)[0])
    return f"At the latest weekly ranks it would sell {f'{len(gone)} of its {len(mine)}: {joined(gone)}' if gone else f'none of its {len(mine)}'}."


def days_text(n: int) -> str:
    return "one trading day" if n == 1 else f"{n:,} trading days"


def too_early(n: int) -> str:
    """Said beside a live result until it has a few months behind it."""
    return f" {days_text(n)[0].upper()}{days_text(n)[1:]} {'is' if n == 1 else 'are'} too early to judge." if n < EARLY else ""


SHOWN = {"Surge": "Surge", "Surge weekly": "Surge, weekly rebalance", "Half cash": "Surge with 200-DMA cash filter", books.BUYS: "BUY portfolio"}


def holdings() -> tuple[dict[str, list], dict[str, list]]:
    """For each portfolio: [[symbol, weight in %, return in %, bought]], and its closed trades [[symbol, bought, sold, return in %]]."""
    held, done = {}, {}
    surge, buys = climb.load(), buy_list.load()
    def rows(frame, total):
        return [[r.symbol, num(r.value / total * 100, 2), num((r.value / r.amount - 1) * 100, 3), f"{r.bought:%-d %b %Y}"] for r in frame[frame["symbol"] != climb.CASH].sort_values("value", ascending=False).itertuples()]
    def closed(frame):
        return [[r.symbol, f"{r.bought:%-d %b %Y}", f"{r.sold:%-d %b %Y}", num(r.gain * 100, 1)] for r in frame.sort_values("sold", ascending=False).itertuples()]
    if surge["track"] is not None and len(surge["track"]) > 1:
        for name, book in (("Surge", "monthly"), ("Surge weekly", "weekly")):
            held[name] = rows(surge["holdings"][surge["holdings"]["book"] == book], surge["track"][book].iloc[-1])
            done[name] = closed(surge["trades"][surge["trades"]["book"] == book])
    if buys["track"] is not None and len(buys["track"]) > 1:
        held[books.BUYS], done[books.BUYS] = rows(buys["holdings"], buys["track"][buy_list.BOOK].iloc[-1]), closed(buys["trades"])
    picks, _, grown = live_test.load()
    for name in live_test.RULES:
        symbols = picks.loc[picks["strategy"] == name, "symbol"]
        grew = [(s, 1.0 if grown is None else float(grown.get(s, 1.0))) for s in symbols]
        total = sum(g for _, g in grew) or 1
        held[name] = sorted([[s, num(g / total * 100, 2), num((g - 1) * 100, 3), "31 Dec 2026"] for s, g in grew], key=lambda r: -r[2])
    return held, done


def how_it_works(book: str, day: pd.Timestamp | None, held: dict[str, list], tests: dict) -> list[str]:
    """What a portfolio does and when it next trades, as paragraphs. The backtest's own text stands beside the backtest."""
    if book == "Surge":
        when = f"It next ranks at the close on {long_date(climb.next_review(day)[0])} and trades at the close on {long_date(climb.next_review(day)[1])}. {sales(climb.load())}" if day is not None else ""
        return [("It holds up to 20 of the stocks with the highest surge scores, in equal amounts when bought. Once a month, stocks that have weakened are sold and stronger ones take their place. " + when).strip(),
                "Results are after trading costs. Prices are adjusted for splits, not for dividends."]
    if book == "Surge weekly":
        return [books.VARIANTS[book][2] + (f" {books.next_check(day)}" if day is not None else "")]
    if book == "Half cash":
        return [books.VARIANTS[book][2]]
    if book == books.BUYS:
        both = {r[0] for r in held.get(book, [])} & {r[0] for r in held.get("Surge", [])}
        shared = f" {len(both)} of its {len(held[book])} stocks are also in Surge, so expect the two to rise and fall together." if both else ""
        return [f"It holds 20 stocks with our BUY label, each kept until its RS falls below {buy_list.SELL_RS}. Every week’s last close decides, and trades are made at the next session’s close. "
                f"Empty places go to the BUY stocks with the highest RS, about 5% each. Nothing else triggers a sale: not a stop-loss, and not a BUY that turns to HOLD." + (f" {books.next_check(day)}" if day is not None else ""),
                f"Each trade costs 0.15%.{shared}"]
    out = [f"{live_test.RULES[book][1]} The list was fixed on 24 December 2026 and is held unchanged to 31 December 2027."]
    if tests:
        out.append(f"The middle 90 of 100 random 20-stock portfolios are between {pct(tests['low'])} and {pct(tests['high'])}. Beating 95 of 100 at the end would be encouraging, not proof: with six lists, "
                   "one gets there by luck about one time in four.")
    return out


PAST_NOTES = {
    "Surge": "In 1999 to 2009 the same rule fell 61%. Trading on another day of the month gave a CAGR of 24% to 37%, with a max drawdown of up to 42%, so much of the figure is luck.",
    books.BUYS: "Luck matters a lot with 20 stocks: taking BUY stocks in a random order gave 16% to 26% in eight tries. In 1999 to 2009, buying this list did not clearly beat holding every stock.",
}


def _lines(frame: pd.DataFrame, book: str, step: int = 1) -> dict:
    """A portfolio and its benchmarks as chart lines. `step` 5 keeps one day a week and always the last."""
    picked = frame.iloc[sorted(set(range(0, len(frame), step)) | {len(frame) - 1})]
    column = lambda name: [num(v, 2) for v in picked[name]] if name in picked else []
    return {"d": [f"{d:%Y-%m-%d}" for d in picked.index], "v": column(book), "eq": column(books.ALL), "n": column(books.N500), "tr": column(books.TRI)}


def portfolios() -> dict[str, dict]:
    """Every paper portfolio: its live record and, apart from it, its backtest. A part that does not exist yet is None."""
    kept, (held, done) = books.records(), holdings()
    lists = live_test.load()[1]
    out = {}
    for book in books.BOOKS:
        live, past = kept[books.LIVE][books.group(book)], kept[books.PAST][books.group(book)]
        entry: dict[str, Any] = {"t": SHOWN.get(book, books.book_title(book)), "live": None, "past": None, "hold": held.get(book, []), "done": done.get(book, [])}
        tests = {}
        if len(live) > 1 and book in live:
            now, before = live.iloc[-1], live.iloc[-2]
            n, bought = len(live) - 2, books.since_bought(live)
            entry["live"] = {"r": num(now[book] - 100, 3), "eq": num(now[books.ALL] - 100, 3), "n": num(now[books.N500] - 100, 3), "days": n, "line": _lines(live, book),
                             **{f"d{k}": num((now[c] / before[c] - 1) * 100, 3) if n else None for k, c in (("r", book), ("eq", books.ALL), ("n", books.N500))}}
            if n:
                entry["live"]["dd"] = num(record.worst_fall(bought[book])["fall"], 1)
            if lists is not None and book in live_test.RULES and n:
                entry["live"]["rank"] = num(lists[f"{book}_rank"].iloc[-1], 0)
                tests = {"low": float(lists["random_5"].iloc[-1]) - 100, "high": float(lists["random_95"].iloc[-1]) - 100}
        entry["how"] = how_it_works(book, live.index[-1] if len(live) else None, held, tests)
        if len(past) and book in past:
            entry["past"] = _past(past, book)
            band = record.usual_range(past[book], entry["live"]["days"]) if entry["live"] and entry["live"]["days"] else None
            entry["band"] = None if band is None else [num(v, 1) for v in band]
        out[book] = entry
    return out


def _past(frame: pd.DataFrame, book: str) -> dict:
    track = frame[[book, books.ALL, books.N500, books.TRI]].dropna(axis=1, how="all").dropna()
    against = books.TRI if books.TRI in track else books.N500
    yearly, fall, months = record.summary(track)["CAGR"], record.worst_fall(track[book]), record.by_period(track, "Monthly")
    check, risk, calendar = record.lead_check(track, book, against), record.risk(track, book, against), record.calendar(track, book)
    day = lambda value: None if value is None or pd.isna(value) else f"{pd.Timestamp(value):%-d %b %Y}"
    need = check.get("needed", math.nan)
    shown = frame.iloc[sorted(set(range(0, len(frame), 5)) | {len(frame) - 1})].index
    if book == "S6":
        flattered = "the idea was chosen after seeing these years"
    else:
        flattered = "the rule was chosen after seeing these years"
    return {
        "cagr": {k: num(yearly.get(c), 2) for k, c in (("r", book), ("eq", books.ALL), ("n", books.N500), ("t", books.TRI))},
        "end": num(frame[book].iloc[-1] / frame[book].iloc[0] * 100, 1), "dd": num(fall["fall"], 1),
        "ddeq": num(record.worst_fall(track[books.ALL])["fall"], 1), "ddt": num(record.worst_fall(track[against])["fall"], 1),
        "fell": f"The deepest drawdown ran from {day(fall['peak'])} to {day(fall['low'])}" + (f", recovered by {day(fall['back'])}." if day(fall["back"]) else " and has not been recovered.") + (f" {PAST_NOTES[book]}" if book in PAST_NOTES else ""),
        "beat": [int((months[book] > months[against]).sum()), len(months)], "vol": num(risk["swing"], 0), "beta": num(risk["beta"], 2), "te": num(risk["stray"], 0), "wd": num(risk["worst_day"], 1),
        "how": books.how_chosen(book),
        "luck": f"Over {len(months)} months it beat the Nifty 500 TRI by {check['average']:.2f} percentage points a month on average. That does not prove skill: {flattered}, which flatters any test "
                f"(t-statistic {check['t']:.2f}, where 2 is the usual bar). Only the live record can settle it" + (f", and at this pace that would take about {need:.0f} months." if need == need else "."),
        "cols": [str(c) for c in calendar.columns], "cal": [[str(y)] + [num(v, 1) for v in row] for y, row in zip(calendar.index, calendar.values.tolist())],
        "line": {**_lines(frame, book, 5), "fall": [num(v, 2) for v in record.falls(frame[book]).reindex(shown)]},
    }


# --- the sentences ------------------------------------------------------------
def today_words(rows: list[dict], day: pd.Timestamp, surge_live: dict | None, held: set[str]) -> dict:
    """The three headlines of the Today page: by trend, by the last day and by three months."""
    placed = [r for r in rows if r["ext"] is not None]
    up, down = sum(r["ext"] > 0 for r in placed), sum(r["ext"] <= 0 for r in placed)
    rose, fell = sum((r["d"] or 0) > 0 for r in rows), sum((r["d"] or 0) < 0 for r in rows)
    more, less = sum((r["m3"] or 0) > 0 for r in rows), sum((r["m3"] or 0) < 0 for r in rows)
    mine = [r for r in rows if r["s"] in held]
    share, n = up / max(1, up + down), len(mine)
    good = sum((r["ext"] or 0) > 0 for r in mine)
    weekday = f"{day:%A}"
    if 0.45 < share < 0.55:
        trend, tail = "About half of all stocks are strong.", f" In Surge, {good} of {n} are."
    elif share <= 0.45:
        trend, tail = f"{fraction(1 - share)} stocks are weak.", f" Surge holds {n} that are not." if good == n else f" In Surge, {good} of {n} are strong."
    else:
        trend, tail = f"{fraction(share)} stocks are strong.", f" So are all {n} in Surge." if good == n else f" In Surge, {good} of {n} are."
    last = f"More stocks {'rose than fell' if rose > fell else 'fell than rose'} on {weekday}." if rose != fell else f"As many stocks rose as fell on {weekday}."
    if surge_live and surge_live["dr"] is not None:
        moved = half(surge_live["dr"])
        last += f" Surge {'gained' if moved > 0 else 'slipped'} {abs(moved):.1f}%." if moved else " Surge did not move."
    quarter = "Over three months, as many stocks are up as down." if more == less else f"Over three months, more stocks are {'up than down' if more > less else 'down than up'}."
    if n:
        quarter += f" In Surge, {sum((r['m3'] or 0) > 0 for r in mine)} of {n} are up."
    return {
        "date": f"{long_date(day)}, after the close", "weekday": weekday, "h": [trend + (tail if n else ""), last, quarter], "counts": [[up, down], [rose, fell], [more, less]],
        "rose": f"{sum((r['d'] or 0) > 0 for r in mine)} of {n} rose" if n else "", "mapsay": f"Today {up:,} stocks are green or teal and {down:,} are red or orange.",
    }


def breadth_words(history: pd.DataFrame | None) -> dict:
    """How the share of strong stocks moved since its last turning point, and the index over the same time."""
    if history is None or len(history) < 2:
        return {"h": "Market breadth", "since": ""}
    share = history["Pct_Above_MA_30W"].reset_index(drop=True)
    days, now, last = pd.to_datetime(history["Date"]).reset_index(drop=True), float(share.iloc[-1]), len(share) - 1
    turns = [i for i in (int(share.idxmax()), int(share.idxmin())) if i != last]
    turn = max(turns) if turns else 0
    then, month = float(share[turn]), f"{days[turn]:%B}" + (f" {days[turn]:%Y}" if (days[last] - days[turn]).days > 330 else "")
    moved = now - then
    first = f"{now:.0f}% of stocks are strong" + (f", {'up' if moved > 0 else 'down'} from {then:.0f}% in {month}" if abs(moved) >= 5 else f", much as in {month}")
    index = pd.to_numeric(history["Benchmark_Close"], errors="coerce").reset_index(drop=True) if "Benchmark_Close" in history.columns else pd.Series(dtype=float)
    since = f"The Nifty 500 is {pct(index[last] / index[turn] * 100 - 100)} over the same time. " if len(index) and pd.notna(index[last]) and pd.notna(index[turn]) else ""
    return {"h": first, "since": since, "peak": [turn, round(then)]}


STAGE_SAYS = {1: "Stage 1, flat after a fall", 2: "Stage 2, rising", 3: "Stage 3, stalling", 4: "Stage 4, falling"}


def stage_headline(stages: dict[int, int]) -> str:
    total = sum(stages.values())
    if not total:
        return "No stock has a stage yet."
    top = max(stages, key=lambda k: stages[k])
    share = stages[top] / total
    said = "More than half of all" if 0.505 <= share < 0.6 else "Nearly half of all" if 0.45 <= share < 0.495 else "Half of all" if 0.495 <= share < 0.505 else f"{share * 100:.0f}% of"
    return f"{said} stocks are in {STAGE_SAYS[top]}."


def surge_changes(groups: list[list], lost_high: set[str], held: set[str], names: dict[str, str], weekday: str) -> str:
    """What crossed a line among Surge's own stocks, in one sentence each."""
    members = {g[0]: [r[0] for r in g[2]] for g in groups}
    parts = []
    for symbols, text in (
        (members.get("Left Stage 2", []), "left Stage 2"), (members.get("Below 10-week MA", []), "fell below {its} 10-week MA"), (members.get("Back above 10-week MA", []), "moved back above {its} 10-week MA"),
        (members.get("Entered Stage 2", []), "entered Stage 2"), (members.get("Near 52-week high", []), "came within 3% of {its} 52-week high"), (sorted(lost_high), "moved away from {its} 52-week high"),
    ):
        mine = [short_name(names.get(s, s)) for s in symbols if s in held]
        if mine:
            parts.append(f"{joined(mine)} {text.format(its='its' if len(mine) == 1 else 'their')}{'' if len(mine) == 1 or 'high' not in text else 's'}.")
    return " ".join(parts) or f"None of its stocks crossed a line on {weekday}."


# --- the whole page -----------------------------------------------------------
COLUMNS = ("s", "n", "i", "st", "a", "rs", "p", "d", "m3", "y", "ext", "hi", "pl", "sc", "sch", "sg", "buy", "liq", "set", "sp")


def store(snap, panel, days: dict[str, float]) -> dict:
    """Everything that is the same on every page for one day's data. Sent to a visitor once."""
    data, day = snap.research, pd.Timestamp(snap.decision_date)
    surge = climb.load()
    books_now = portfolios()
    in_surge, in_buys = {r[0] for r in books_now["Surge"]["hold"]}, {r[0] for r in books_now[books.BUYS]["hold"]}
    lists = setups(data)
    table = stock_rows(data, days, sparks(panel), lists, in_surge, in_buys, surge["scores"])
    rows = [dict(zip(COLUMNS, r)) for r in table]
    names = {r["s"]: r["n"] for r in rows}
    groups, lost = changes(data, snap.previous), left_the_high(data, snap.previous)
    sizes = {g[0]: len(g[2]) for g in groups}
    industries = industry_leadership(data)
    ranked = [] if industries.empty else [[industry_name(r.Industry), int(r.Stocks), num(r.Median_RS, 1), num(r.Participation_Pct, 1), num(r.Median_R3M * 100, 1)] for r in industries.itertuples()]
    fair = [r for r in ranked if r[1] >= MIN_INDUSTRY]
    breadth = snap.breadth if snap.breadth is not None and len(snap.breadth) else None
    now = today_words(rows, day, books_now["Surge"]["live"], in_surge)
    live = books_now["Surge"]["live"]
    weekday = now["weekday"]
    stages = {k: sum(r["st"] == k for r in rows) for k in (1, 2, 3, 4)}
    placed, universe = sum(stages.values()), len(snap.universe)
    new, unpriced = len(rows) - placed, universe - len(rows)
    gap = f"{placed:,} of the {universe:,} stocks in the Nifty Total Market index have a stage."
    rest = ([f"{new:,} are too new to have one"] if new else []) + ([f"{unpriced:,} have no usable prices"] if unpriced else [])
    gap += f" Of the rest, {' and '.join(rest)}." if rest else ""
    due = trade_line(surge["track"].index[-1]) if live else ("The paper portfolios start at the close on 31 December 2026.", "")
    updated = session_after(day) + pd.Timedelta(days=1)
    past = books_now["Surge"]["past"]
    sessions = session_words(live, weekday)
    return {
        "day": f"{day:%Y-%m-%d}", "columns": list(COLUMNS), "S": table, "I": ranked, "B": breadth_lines(breadth), "CH": groups, "P": books_now,
        "high": [sizes.get("Near 52-week high", 0), len(lost)], "stage2": [sizes.get("Entered Stage 2", 0), sizes.get("Left Stage 2", 0)], "hasprev": snap.previous is not None,
        "setups": {name: [words.SETUPS[name][0], *words.EXPECT[name]] for name in words.SETUPS}, "average": words.AVERAGE_STOCK, "surgeis": words.SURGE_IS,
        "rules": [list(r) for r in words.ACTION_RULES], "terms": [list(t) for t in (*words.PERFORMANCE_TERMS, *words.CHART_TERMS)],
        "sections": [[title, body.format(universe=universe, priced=len(rows), staged=placed) if "{universe" in body else body] for title, body in words.SECTIONS],
        "w": {
            **now, "due": list(due), "gap": gap, "breadth": breadth_words(breadth), "stages": stage_headline(stages), "changes": surge_changes(groups, lost, in_surge, names, weekday),
            "between": "" if snap.previous_date is None else f"Stocks that crossed a line between the closes of {long_date(snap.previous_date)} and {long_date(day)}.",
            "industries": f"{fair[0][0]} and {industry_lower(fair[1][0])} are the strongest industries" if len(fair) > 1 else "Industries",
            "surge": sessions, "sales": sales(surge) if live else "", "scoreweek": "" if surge["scores"] is None or surge["scores"].empty else f"{pd.Timestamp(surge['scores']['week'].iloc[0]):%-d %B %Y}",
            "live": f"Surge is at {pct(live['r'])} after {days_text(live['days'])}." if live and live["days"] else "Surge has just been bought." if live else "The paper portfolios have not started yet.",
            "livesub": "Every portfolio here is on paper, with no real money, and began at the close of 31 December 2026." + (too_early(live["days"]) if live and live["days"] else f" {books.ONLY_BOUGHT}" if live else ""),
            "past": f"In the backtest, Surge grew {past['cagr']['r']:.0f}% CAGR and fell {abs(past['dd']):.0f}% at worst. In 1999 to 2009 it fell 61%." if past else "No backtest yet.",
            "foot": f"Prices are NSE closes of {long_date(day)} {day:%Y}. Next update: {long_date(updated)}, by 5 AM.",
        },
    }


def industry_lower(name: str) -> str:
    """An industry inside a sentence. Abbreviations keep their capitals."""
    return name if name[:2].isupper() else name[:1].lower() + name[1:]


def session_words(live: dict | None, weekday: str) -> list[str]:
    """The heading and the note of Surge's live result on the Today page."""
    if not live:
        return ["Surge starts at the close on 31 December 2026", "On paper, with no real money."]
    head = f"Surge {pct(live['r'])}, the average stock {pct(live['eq'])}"
    if not live["days"]:
        return [head, f"Since 31 December, on paper with no real money. {books.ONLY_BOUGHT}"]
    moved = half(live["dr"])
    day = f" It {'gained' if moved > 0 else 'lost'} {abs(moved):.1f}% on {weekday}." if moved else f" It did not move on {weekday}."
    return [head, f"Since 31 December, after costs, on paper with no real money.{day}{too_early(live['days'])}"]


def breadth_lines(history: pd.DataFrame | None) -> list | None:
    if history is None:
        return None
    column = lambda name, digits=1: [num(v, digits) for v in history[name]] if name in history.columns else []
    return [[f"{d:%Y-%m-%d}" for d in pd.to_datetime(history["Date"])], column("Pct_Above_MA_30W"), column("Pct_Above_MA_10W"), column("Benchmark_Close", 0)]


# --- addresses ----------------------------------------------------------------
#: Every address the site has ever used, and the page it opens now. Saved links keep working.
VIEWS = {
    "Today": "today", "Dashboard": "today", "Stocks": "stocks", "Screener": "stocks", "Setups": "stocks", "Surge": "stocks", "Clean Climb": "stocks", "Stock": "stock",
    "Market": "market", "Industries": "market", "Movers": "market", "Portfolios": "portfolios", "Surge portfolio": "portfolios", "Climb portfolio": "portfolios", "BUY portfolio": "portfolios",
    "Live test": "portfolios", "Track record": "record", "Guide": "guide", "Methodology": "guide",
}
KEYS = ("view", "symbol", "industry", "stage", "list", "record")


def route(params: dict[str, str], known: set[str], industries: list[str]) -> dict:
    """The page an address asks for. Anything it does not understand is left out, never shown."""
    view, wanted = params.get("view"), params.get("list") or ""
    out: dict[str, Any] = {"page": VIEWS.get(view, "today")}
    symbol = (params.get("symbol") or "").strip().upper()
    if out["page"] == "stock":
        out["symbol"] = symbol if symbol in known or re.fullmatch(r"[\w&-]{1,20}", symbol) else ""
    short = industry_name(params.get("industry")) if params.get("industry") else ""
    if short in map(industry_name, industries) and out["page"] in ("stocks", "market"):
        out |= {"page": "stocks", "industry": short}
    if out["page"] == "stocks":
        stage = stage_number(params.get("stage"))
        out |= ({"stage": stage} if stage else {}) | ({"list": "scores"} if view in ("Surge", "Clean Climb") else {"list": wanted} if wanted in ("BUY", "SELL", "surge", "high", "scores", *words.SETUPS) else {})
        if view == "Setups" and "list" not in out:
            out["list"] = "Trend template"
    if view == "Movers":
        out["at"] = "changes"
    if out["page"] in ("portfolios", "record"):
        book = wanted if wanted in books.BOOKS else {"BUY portfolio": books.BUYS, "Live test": "S1", "Surge portfolio": "Surge", "Climb portfolio": "Surge"}.get(view)
        out |= ({"book": book} if book else {}) | ({"kind": params["record"]} if params.get("record") in ("live", "past") else {})
    return out


@lru_cache(maxsize=1)
def assets() -> dict[str, str]:
    """The component's own files."""
    return {"js": (HERE / "site.js").read_text("utf-8"), "css": (HERE / "site.css").read_text("utf-8")}
