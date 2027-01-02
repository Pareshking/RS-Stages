"""Checks what is published on main, after each nightly update. Reads only. Exits 1 when something is wrong, so GitHub reports it.

    python scripts/data_checks.py

The formulas themselves are checked by the experts of docs/EXPERT_AUDIT.md whenever they change; this says when that is due.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rs_stages import actions, buy_list, climb, live_test, prices  # noqa: E402
from rs_stages.ui.loaders import PANEL_URL  # noqa: E402

FORMULAS = [f"rs_stages/{n}.py" for n in ("actions", "buy_list", "climb", "data", "live_test", "market", "movers", "pipeline", "prices", "quant", "record", "screener",
                                         "signal_card")] + [f"scripts/{n}_update.py" for n in ("climb", "buy_list", "live_test")]
AUDITED = "docs/expert_audit.json"          # the formula files as the experts last saw them
APPENDED = ("live_test/track.csv", "live_test/daily.csv", "clean_climb/track.csv", "clean_climb/diary.csv", "clean_climb/trades.csv", "buy_list/track.csv", "buy_list/diary.csv",
            "buy_list/trades.csv", "data/nifty500_tri.csv", "clean_climb/first_list.csv", "buy_list/first_list.csv")
RESTARTED = "2026-12-30T03:00:00Z"          # the owner's restart of every portfolio; what was saved before it is not compared
FROZEN = {"data/nse_holidays.csv": "40b0ea4ec12d870be60fd3bd4ea18895fbfd0f357db371a382f2fb0a0944c16c",         # moves the monthly trade; new hash when a year is added
          "clean_climb/first_list.csv": "9b5fafb2f6dc0226b5c802c4b2283e144fe66352d95d5198273b1a84fe59752d",
          "buy_list/first_list.csv": "11c6a17022b0e031924536731467834e6ac2da23591a79926be12cffc9452d24",
          "clean_climb/past.csv": "d86b1a6b17966a5bbeb249f8409c2d0610d7b0af4b3d69ab67022b1fd4ba7edd", "buy_list/past.csv": "ce5c19b35991806119c66b405082884d9acb94765a7968c1ae8a022b7c074a5d", "live_test/past.csv": "ab0caa04ea71eb009be9672adb75db9e6ada299adf5e60e3f10010f6b5e20631",
          "live_test/picks.csv": "afb19c27abc7f2dd8e4682c0f46fef3f845f2887d6f6b64b2630a0cf978d0322", "live_test/universe.csv": "ef9ac66f3bc9072c239a0d8da8353fb700139f2c8fcf3453f4e7e5cb7116f81e"}
BIG_MOVE = 0.25         # a day's move past this is either real news or a split that was not adjusted for
LIST = "data/ind_niftytotalmarket_list.csv"
MANY_CHANGED = 0.25     # share of stocks whose Action changed in a day
HISTORY = 1500          # days of prices behind a choice, as in scripts/climb_update.py
TRI_LATE = 3            # sessions the Nifty 500 with dividends may be behind


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True, cwd=ROOT).stdout


def some(names) -> str:
    names = list(map(str, names))
    return ", ".join(names[:8]) + (f" and {len(names) - 8} more" if len(names) > 8 else "")


def members(text: str) -> list[str]:
    """The stocks of NSE's index file, without the rows it keeps for corporate actions."""
    return [s for s in pd.read_csv(io.StringIO(text))["Symbol"].astype(str) if not s.startswith("DUMMY")]


def check_list(then: list[str], now: list[str]) -> list[str]:
    """The index file is renewed on Friday nights, after the week's last update. Until the next one the tables rightly follow the older file."""
    joined, left = set(now) - set(then), set(then) - set(now)
    return [f"The index list was renewed after the last update. Joined: {some(sorted(joined)) or 'none'}. Left: {some(sorted(left)) or 'none'}."] if joined or left else []


def check_research(now: pd.DataFrame, before: pd.DataFrame, universe: list[str], printed: pd.Series, session: pd.Timestamp) -> tuple[list[str], list[str]]:
    """The main table: every stock once, on the right day, at NSE's own close, with possible values."""
    wrong, look = [], []
    names = now["Symbol"]
    if names.duplicated().any() or set(names) != set(universe):
        wrong.append(f"The main table and the index list differ: {some(sorted(set(names) ^ set(universe)) or names[names.duplicated()])}.")
    if still := list(names[(pd.to_datetime(now["Date"]) < session) & ~names.isin(printed.index)]):          # suspended: it keeps its last day
        look.append(f"Did not trade on {session.date()}, so the last close is shown: {some(still)}.")
    if late := list(names[(pd.to_datetime(now["Date"]) != session) & ~names.isin(still)]):
        wrong.append(f"{len(late)} stocks are not on {session.date()}: {some(late)}.")
    t = now.drop_duplicates("Symbol").set_index("Symbol")
    nse = printed.reindex(t.index)
    if absent := [s for s in t.index[nse.isna()] if s not in still]:
        look.append(f"Not in NSE's file for {session.date()}: {some(absent)}.")
    if off := list(t.index[(t["Close"] / nse - 1).abs() > 0.0005]):
        wrong.append(f"The close differs from NSE's for {len(off)} stocks: {some(off)}.")
    impossible = (t["Close"] > t["High_52W"] * 1.0001) | (t["Close"] < t["Low_52W"] * 0.9999) | ~t["RS_Score"].dropna().between(1, 99).reindex(t.index, fill_value=True)
    if impossible.any():
        wrong.append(f"Impossible 52-week high, low or RS: {some(t.index[impossible])}.")
    if t["Action"].isna().any():
        wrong.append(f"No Action for {some(t.index[t['Action'].isna()])}.")
    changed = (t["Action"] != before.set_index("Symbol")["Action"].reindex(t.index)).mean()
    if changed > MANY_CHANGED:
        look.append(f"{changed:.0%} of stocks changed Action in one day.")
    return wrong, look


def check_panel(dates: pd.DatetimeIndex, symbols: list[str], close: np.ndarray, now: pd.DataFrame, session: pd.Timestamp) -> tuple[list[str], list[str]]:
    """The chart prices: same day and same closes as the main table."""
    if dates[-1] != session:
        return [f"The chart prices end on {dates[-1].date()}, not {session.date()}."], []
    wrong, look = [], []
    last = pd.Series(close[-1], symbols, dtype=float)
    table = now.set_index("Symbol")["Close"]
    idle = last.reindex(table.index).isna() & (pd.to_datetime(now.set_index("Symbol")["Date"]) < session)
    if off := list(table.index[~((last.reindex(table.index) / table - 1).abs() < 1e-5) & ~idle]):
        wrong.append(f"The chart prices and the main table differ for {some(off)}.")
    move = pd.Series(close[-1] / close[-2] - 1, symbols, dtype=float).dropna()
    if len(big := move[move.abs() > BIG_MOVE]):
        look.append("Moved over 25% in a day, so check for a split or bonus: " + some(f"{s} {m:+.0%}" for s, m in big.items()) + ".")
    return wrong, look


def check_breadth(breadth: pd.DataFrame, now: pd.DataFrame, session: pd.Timestamp) -> list[str]:
    row = breadth.iloc[-1]
    known = now["MA_30W"].notna()
    above = int((now["Close"] > now["MA_30W"])[known].sum())
    if pd.Timestamp(row["Date"]) != session or int(row["Above_MA_30W"]) != above or int(row["Symbols"]) != int(known.sum()):
        return [f"The share of stocks above the 30-week line does not add up: {above} of {int(known.sum())} in the main table, {row.to_dict()} published."]
    return []


def corrected(bad: list[str], seen: pd.Series) -> tuple[list[str], list[str]]:
    """Split the stocks that do not fit today's prices: (wrong, those that do fit the prices `seen` when they were recorded, so the price was corrected since)."""
    fits = [s for s in bad if s in seen and abs(seen[s]) < 0.0005]
    return [s for s in bad if s not in fits], fits


CORRECTED = "the price of {} was corrected after it was recorded. The next session puts it right."


def check_surge(held: pd.DataFrame, track: pd.DataFrame, diary: pd.DataFrame, close: pd.DataFrame, session: pd.Timestamp, name: str = "Surge",
                panel: pd.DataFrame | None = None, look: list[str] | None = None) -> list[str]:
    """Holdings add up to the published value, are priced at the close, and the day's gains add up to the day's change.

    `panel`: the chart prices as published that night. A holding that fits them but not `close` goes to `look`."""
    if track.index[-1] != session:
        return [f"The {name} portfolio ends on {track.index[-1].date()}, not {session.date()}."]
    wrong = []
    for book, total in held.groupby("book")["value"].sum().items():
        if abs(total - track[book].iloc[-1]) > 0.001:
            wrong.append(f"{name}: the holdings of '{book}' add up to {total:.4f}, the record says {track[book].iloc[-1]:.4f}.")
    today = diary[diary["date"] == session].groupby("book")["gain"].sum()
    for book, gain in today.items():
        change = track[book].iloc[-1] - track[book].iloc[-2]
        if abs(gain - change) > 0.001:
            wrong.append(f"{name}: the day's gains of '{book}' add up to {gain:.4f}, the record moved {change:.4f}.")
    for book in held["book"].unique():
        if book in ("all", climb.HALF):
            continue
        if (n := (held.loc[held["book"] == book, "symbol"] != climb.CASH).sum()) > climb.SIZE:
            wrong.append(f"{name}: '{book}' holds {n} stocks.")
    stocks = held[held["symbol"].isin(close.columns)]
    paid = np.array([close.at[r.bought, r.symbol] if r.bought in close.index else np.nan for r in stocks.itertuples()])
    due = stocks["amount"] * close.loc[session].reindex(stocks["symbol"]).to_numpy() / paid
    if (bad := (stocks["value"] / due - 1).abs() > 0.0005).any():
        seen = pd.Series(dtype=float)
        if panel is not None and session in panel.index:
            was = {r.symbol: r.value / r.amount / (panel.at[session, r.symbol] / panel.at[r.bought, r.symbol]) - 1
                   for r in stocks[bad].itertuples() if r.symbol in panel and r.bought in panel.index}
            seen = pd.Series(was, dtype=float)
        off, fits = corrected(sorted(set(stocks.loc[bad, "symbol"])), seen)
        if off:
            wrong.append(f"{name}: not valued at the close: {some(off)}.")
        if fits and look is not None:
            look.append(f"{name}: " + CORRECTED.format(some(fits)))
    return wrong


def check_trades(diary: pd.DataFrame, trades: pd.DataFrame, held: pd.DataFrame, track: pd.DataFrame, trade_days: dict[str, set], cost: float, name: str) -> list[str]:
    """Every purchase and sale so far, worked out again from the diary alone: on a day for trading, in equal amounts, paid for with costs, and written in the trades file."""
    wrong = [f"{name}, '{book}': the diary does not have every recorded day." for book in trade_days
             if set(diary.loc[diary["book"] == book, "date"]) != set(track.index[1:])]
    if wrong:
        return wrong
    for book, rows in diary.groupby("book"):
        value, gain = (rows.pivot(index="date", columns="symbol", values=k).fillna(0.0) for k in ("value", "gain"))
        before = value.shift().fillna(0.0)
        before.loc[before.index[0], climb.CASH] = track[book].iloc[0]
        flow = (value - before - gain).drop(columns=[climb.CASH, climb.COSTS])          # + bought, - sold or trimmed
        for day, moved in flow.iterrows():
            where = f"{name}, '{book}' on {day.date()}"
            moved = moved[moved.abs() > 1e-4]
            bought, left = moved[moved > 0], moved[moved < 0]
            if len(moved) and day not in trade_days[book]:
                wrong.append(f"{where}: {some(moved.index)} traded on a day that is not for trading.")
            due = -cost * moved.abs().sum()
            if abs(gain.at[day, climb.COSTS] - due) > 0.001:
                wrong.append(f"{where}: trading costs should be {due:.4f}, the diary says {gain.at[day, climb.COSTS]:.4f}.")
            if abs(before.at[day, climb.CASH] - moved.sum() + due - value.at[day, climb.CASH]) > 0.001:
                wrong.append(f"{where}: the cash left does not fit what was bought and sold.")
            whole = value.loc[day].sum()
            if abs(whole - track.at[day, book]) > 0.001:
                wrong.append(f"{where}: the diary adds up to {whole:.4f}, the record says {track.at[day, book]:.4f}.")
            if len(bought) and (bought.max() - bought.min() > 1e-3 or bought.max() > whole / climb.SIZE * 1.01):
                wrong.append(f"{where}: the purchases are not equal parts of about one in {climb.SIZE}: {some(f'{s} {v:.3f}' for s, v in bought.items())}.")
            sold = {s for s in left.index if value.at[day, s] == 0}
            if cut := [s for s in left.index if s not in sold and not (name == "Surge" and abs(value.at[day, s] / (climb.CAP * whole) - 1) < 0.005)]:
                wrong.append(f"{where}: {some(cut)} sold in part, and not down to {climb.CAP:.0%} of the portfolio.")
            written = trades[(trades["book"] == book) & (trades["sold"] == day)]
            if sold != set(written["symbol"]):
                wrong.append(f"{where}: sold in the diary and in the trades file differ: {some(sorted(sold ^ set(written['symbol'])))}.")
        mine = trades[trades["book"] == book]
        if mine.duplicated(["symbol", "sold"]).any():
            wrong.append(f"{name}, '{book}': the same sale is written twice: {some(mine.loc[mine.duplicated(['symbol', 'sold']), 'symbol'])}.")
        owned = held[(held["book"] == book) & (held["symbol"] != climb.CASH)]
        if (early := ~owned["bought"].isin(track.index[1:])).any():
            wrong.append(f"{name}, '{book}': bought on a day that is not in the record: {some(owned.loc[early, 'symbol'])}.")
        if extra := sorted({f"{d:%Y-%m-%d}" for d in trades.loc[trades["book"] == book, "sold"]} - {f"{d:%Y-%m-%d}" for d in value.index}):
            wrong.append(f"{name}, '{book}': trades on days the diary does not have: {some(extra)}.")
        last = value.iloc[-1]
        now = held[held["book"] == book].set_index("symbol")["value"]
        if (gap := (now.subtract(last[last > 0], fill_value=0.0)).abs() > 0.001).any():
            wrong.append(f"{name}, '{book}': holdings and diary differ for {some(gap.index[gap])}.")
    return wrong


def check_gains(trades: pd.DataFrame, close: pd.DataFrame, cost: float, name: str, fresh: set, look: list[str]) -> list[str]:
    """Each closed trade's return, from the closes of its two days. An older one was right when it was saved, so a gap now means a corrected price."""
    if trades.empty:
        return []
    real = trades[[r.symbol in close and r.bought in close.index and r.sold in close.index for r in trades.itertuples()]]
    due = np.array([close.at[r.sold, r.symbol] / close.at[r.bought, r.symbol] for r in real.itertuples()]) * (1 - cost) / (1 + cost) - 1
    bad = real[np.abs(real["gain"].to_numpy(float) - due) > 0.001]
    off = bad.loc[bad["sold"].isin(fresh), "symbol"]
    if len(old := bad.loc[~bad["sold"].isin(fresh), "symbol"]):
        look.append(f"{name}: prices behind closed trades were corrected after the sale: {some(old)}. The recorded returns stay.")
    return [f"{name}: the return of closed trades does not match the closes: {some(off)}."] if len(off) else []


def check_choice(held_before: set[str], held_now: set[str], keep: set[str], order: list[str], close: pd.Series, where: str) -> list[str]:
    """After a day for trading, the portfolio holds what the rule keeps and then the best that had a price, in order, up to its size."""
    stay = held_before & keep
    gone = held_before - keep
    due = stay | set([s for s in order if s not in stay and s not in gone and pd.notna(close.get(s))][:climb.SIZE - len(stay)])
    return [] if held_now == due else [f"{where}: holds {some(sorted(held_now - due)) or 'nothing extra'} instead of {some(sorted(due - held_now)) or 'nothing'}."]


def holdings_on(diary: pd.DataFrame, book: str, day: pd.Timestamp) -> set[str]:
    rows = diary[(diary["book"] == book) & (diary["date"] == day) & (diary["value"] > 0)]
    return set(rows["symbol"]) - {climb.CASH, climb.COSTS}


def check_benchmarks(track: pd.DataFrame, index: pd.Series, close: pd.DataFrame, names: list[str] | None, cost: float, name: str, fresh: list) -> list[str]:
    """The lines a portfolio is compared with: the Nifty 500 from the day of the purchase, and `names` bought once in equal amounts."""
    wrong, bought, px = [], track.index[1], close.ffill()
    for now in fresh:
        due = {"nifty500": 100 * index[now] / index[bought]}
        if names is not None:
            there = [s for s in names if s in px]
            due["all"] = 100 / (1 + cost) * (px.loc[now, there] / px.loc[bought, there]).mean()
        for line, value in due.items():
            if abs(value - track.at[now, line]) > 0.02:
                wrong.append(f"{name}: '{line}' should be {value:.4f} on {now.date()}, the record says {track.at[now, line]:.4f}.")
    return wrong


def check_blank(name: str, table: pd.DataFrame) -> list[str]:
    """An empty cell passes every comparison, so it is looked for by itself."""
    empty = table.isna()
    return [f"{name}: empty values in {some(table.columns[empty.any()])}."] if empty.any().any() else []


def check_scores(table: pd.DataFrame, past: pd.DataFrame, listed: list[str], session: pd.Timestamp) -> tuple[list[str], list[str]]:
    """The published Surge scores: of the last finished week, and the same when worked out again. When Friday is a holiday the week
    ends with Thursday's prices, but the update counts it only once the Friday has passed, so then either week is right."""
    whole, end, week = climb.complete(past.loc[:session], sorted(listed)), climb.friday(session), pd.Timestamp(table["week"].iloc[0])
    due = {whole.index[-1]} if session == end else {whole.index[[climb.friday(d) < end for d in whole.index]][-1]}
    if not len(pd.bdate_range(session + pd.Timedelta(days=1), end).difference(climb._closed())):
        due.add(whole.index[-1])
    if week not in due or table["week"].nunique() != 1:
        return [f"The Surge scores are for the week to {week.date()}, not {max(due).date()}."], []
    again = climb.scores(whole, week).reindex(sorted(listed))["score"].dropna()
    gap = (table.set_index("symbol")["score"] - again).abs()
    off = list(gap.index[~(gap < 0.001)])
    if len(off) > 0.01 * len(again):
        return [f"The Surge scores differ for {len(off)} stocks when worked out again: {some(off)}."], []
    return [], [f"The Surge scores of {some(off)} differ when worked out again: a corrected price, or a change in the index?"] if off else []


def check_labels(now: pd.DataFrame, past: pd.DataFrame, session: pd.Timestamp) -> list[str]:
    """RS from the closes again, and each Action from the row it stands in."""
    wrong, t = [], now.drop_duplicates("Symbol").set_index("Symbol")
    rs = buy_list.signals(past, sorted(t.index), session)["rs"].reindex(t.index)
    known = rs.notna() & t["RS_Score"].notna()
    if (off := (rs - t["RS_Score"])[known].abs() > 1).any():
        wrong.append(f"RS differs when worked out again for {some(off.index[off])}.")
    due = t.apply(actions.action_for, axis=1)
    if (off := due != t["Action"]).any():
        wrong.append(f"The Action does not follow from the stage and RS beside it: {some(t.index[off])}.")
    return wrong


def check_tri(tri: pd.Series, index: pd.Series) -> list[str]:
    """Dividends add a little on some days; on no day do the two indices part by half a percent."""
    days = tri.index.intersection(index.index)[-30:]
    gap = (tri[days].pct_change() - index[days].pct_change()).dropna()
    bad = gap.index[(gap.abs() > 0.005)]
    return [f"The Nifty 500 with dividends does not move with the Nifty 500 on {some(d.date() for d in bad)}."] if len(bad) else []


def check_half(track: pd.DataFrame, index: pd.Series) -> list[str]:
    """The half-in-cash line, worked out again from Surge's own line and the Nifty 500."""
    soft = climb.weak(index).reindex(track.index, method="ffill")
    fund, spare = 100.0, 0.0
    for before, day in zip(track.index, track.index[1:]):
        weekly = before == climb.START or climb.friday(before) < climb.friday(day)
        fund, spare = climb.half_step(fund, spare, track.at[day, "monthly"] / track.at[before, "monthly"], bool(soft[before]) if weekly else None)
        if abs(fund + spare - track.at[day, climb.HALF]) > 0.02:
            return [f"Surge: '{climb.HALF}' should be {fund + spare:.4f} on {day.date()}, the record says {track.at[day, climb.HALF]:.4f}."]
    return []


def check_live(grown: pd.Series, track: pd.DataFrame, picks: pd.DataFrame, universe: pd.DataFrame, close: pd.DataFrame, session: pd.Timestamp,
               index: pd.Series | None = None, panel: pd.DataFrame | None = None, look: list[str] | None = None) -> list[str]:
    """Each list's value from its own stocks' growth, that growth from the closes, and the lines beside them."""
    due = min(session, live_test.END)
    if track.index[-1] != due:
        return [f"The Live test ends on {track.index[-1].date()}, not {due.date()}."]
    wrong = []
    cost = pd.Series(live_test.COST[universe["tier"]], universe["symbol"])
    net = 100 * grown.reindex(cost.index) * (1 - cost) / (1 + cost)
    values = {"universe": net.mean()} | {k: net[rows["symbol"]].mean() for k, rows in picks.groupby("strategy")}
    for name, value in values.items():
        if abs(value - track[name].iloc[-1]) > 0.001:
            wrong.append(f"Live test: {name} should be {value:.4f}, the record says {track[name].iloc[-1]:.4f}.")
    traded = [s for s in grown.index if s in close and close.loc[[live_test.ENTRY, due], s].notna().all()]
    real = close.loc[due, traded] / close.loc[live_test.ENTRY, traded]
    if off := list(real.index[(grown[traded] / real - 1).abs() > 0.0005]):
        seen = pd.Series(dtype=float)
        if panel is not None and {live_test.ENTRY, due} <= set(panel.index):
            there = [s for s in off if s in panel]
            seen = grown[there] / (panel.loc[due, there] / panel.loc[live_test.ENTRY, there]) - 1
        off, fits = corrected(off, seen)
        if off:
            wrong.append(f"Live test: growth does not match the closes for {some(off)}.")
        if fits and look is not None:
            look.append("Live test: " + CORRECTED.format(some(fits)))
    if "S1_rank" in track:                          # the random lists are drawn from a fixed seed, so they can be drawn again
        again = live_test.track(grown.to_frame(due).T, universe, picks).iloc[0]
        if off := [k for k in again.index if abs(again[k] - track[k].iloc[-1]) > (0.15 if k.endswith("_rank") else 0.001)]:
            wrong.append(f"Live test: worked out again, {some(off)} differ from the record.")
    if index is not None and abs((value := 100 * index[due] / index[live_test.ENTRY]) - track["nifty500"].iloc[-1]) > 0.02:
        wrong.append(f"Live test: 'nifty500' should be {value:.4f}, the record says {track['nifty500'].iloc[-1]:.4f}.")
    return wrong


def check_daily(daily: pd.DataFrame, grown: pd.Series, picks: pd.DataFrame, track: pd.DataFrame) -> list[str]:
    """The listed stocks' own file: every listed stock, the same days as the record, and the same growth as the holdings file."""
    wrong = []
    if set(daily.columns) != set(picks["symbol"]) or not daily.index.equals(track.index):
        wrong.append("Live test: daily.csv does not have the listed stocks and the recorded days.")
    elif (off := (daily.iloc[-1] - grown.reindex(daily.columns)).abs() > 0.00002).any():
        wrong.append(f"Live test: daily.csv and stocks.csv differ for {some(off.index[off])}.")
    return wrong


def check_printed(grown: pd.Series, others: list[str], rows: pd.DataFrame, due: pd.Timestamp) -> list[str]:
    """The Live test stocks Paresh's file leaves out, against NSE's printed closes. A split explains a gap, so this is only worth a look."""
    rows = rows[rows["symbol"].isin(others)].assign(rank=lambda d: d["series"].map(prices.SERIES)).sort_values("rank", kind="stable").drop_duplicates(["date", "symbol"])
    table = rows.pivot(index="date", columns="symbol", values="close").reindex([live_test.ENTRY, due]).astype(float)
    real = (table.iloc[-1] / table.iloc[0]).dropna()
    off = real.index[(grown.reindex(real.index) / real - 1).abs() > 0.002]
    unseen = sorted(set(others) - set(real.index))
    return ([f"Live test: growth differs from NSE's printed closes, so check for a split or bonus: {some(off)}."] if len(off) else []) + (
        [f"Live test: no printed close on both days for {some(unseen)}."] if unseen else [])


def check_sessions(name: str, days: pd.DatetimeIndex, sessions: pd.DatetimeIndex) -> list[str]:
    """No session missing, doubled or invented in a daily record."""
    due = sessions[(sessions >= days[0]) & (sessions <= days[-1])]
    return [] if days.equals(due) else [f"{name}: wrong days: {some(d.date() for d in days.symmetric_difference(due)) or 'out of order or doubled'}."]


def check_unchanged(name: str, old: str, new: str) -> list[str]:
    """Recorded days are only ever added to."""
    return [] if new.startswith(old) else [f"{name}: a recorded day was changed."]


def check_formulas(record: dict[str, str], current: dict[str, str]) -> list[str]:
    changed = sorted(f for f in {*record, *current} if record.get(f) != current.get(f))
    return [f"Formulas changed since the last full expert audit, so one is due (docs/EXPERT_AUDIT.md): {', '.join(changed)}."] if changed else []


def nse_closes(session: pd.Timestamp, close: pd.DataFrame) -> tuple[pd.Series, list[str]]:
    """NSE's closes for the session, and a note when NSE refuses its file, as it does to GitHub now and then: `close`, Paresh's copy, is used then."""
    try:
        raw = prices.bhavcopy(session)
    except OSError as problem:
        return close.loc[session].dropna(), [f"NSE did not give its file for {session.date()} ({problem}), so closes were checked against Paresh's copy of it."]
    raw = raw[raw["series"].isin(list(prices.SERIES))].assign(rank=lambda d: d["series"].map(prices.SERIES)).sort_values("rank", kind="stable")
    return raw.drop_duplicates("symbol").set_index("symbol")["close"].astype(float), []


def one_name(table: pd.DataFrame, now: dict[str, str]) -> pd.DataFrame:
    """A company keeps its old symbol on old days; here it has today's on every day."""
    return table.assign(symbol=table["symbol"].replace(now))


def check_portfolio(name: str, held: pd.DataFrame, track: pd.DataFrame, diary: pd.DataFrame, trades: pd.DataFrame, first: pd.DataFrame, past: pd.DataFrame,
                    index: pd.Series, listed: list[str], fresh: list | None = None, look: list[str] | None = None) -> list[str]:
    """Purchases, sales, costs and comparison lines of Surge or BUY. The stocks chosen are worked out again for the first day and for the `fresh` ones,
    the days added by the newest save (the last day when not given)."""
    fresh, look = [track.index[-1]] if fresh is None else fresh, [] if look is None else look
    surge, days = name == "Surge", track.index
    cost = climb.COST if surge else buy_list.COST
    pairs = list(zip(days, days[1:]))
    weekly = {days[1]} | {day for before, day in pairs if climb.friday(before) < climb.friday(day)}
    monthly = {days[1]} | {day for before, day in pairs if climb.is_review(before, day)}
    trade_days = {"monthly": monthly, "weekly": weekly} if surge else {buy_list.BOOK: weekly}
    wrong = check_trades(diary, trades, held, track, trade_days, cost, name) + check_gains(trades, past, cost, name, set(fresh), look)
    wrong += check_benchmarks(track, index, past, None if surge else list(first.index), cost, name, fresh)
    for file, t in (("track", track), ("holdings", held), ("diary", diary), ("trades", trades)):
        wrong += check_blank(f"{name}, {file}.csv", t)
    if surge:
        wrong += check_half(track, index)
        if gone := {*climb.BOOKS, climb.HALF} - set(held["book"]):
            wrong.append(f"Surge: no holdings for {some(sorted(gone))}.")
        rows = held[(held["book"] == "all") & (held["symbol"] != climb.CASH)]
        if (rows["bought"] != days[1]).any() or rows["amount"].max() - rows["amount"].min() > 1e-4 or len(rows) < climb.MIN_COVERAGE * len(first):
            wrong.append("Surge: the equal-weight universe is not every stock, bought once in equal amounts.")
    members = sorted(listed)
    for book, allowed in trade_days.items():
        for day in sorted({days[1], *fresh} & allowed):
            before = days[days.get_loc(day) - 1]
            had = holdings_on(diary, book, before) if day != days[1] else set()
            if surge:
                ranked = first if day == days[1] else climb.scores(climb.complete(past.loc[:day], members), before).reindex(members)
                keep, order = climb.choose(ranked, book, had)
            else:
                ranked = first if day == days[1] else buy_list.signals(past.loc[:day], members, before)
                keep, order = set(ranked.index[ranked["rs"] >= buy_list.SELL_RS]), list(ranked.index[ranked["buy"]])
            wrong += check_choice(had, holdings_on(diary, book, day), keep, order, past.loc[day], f"{name}, '{book}' on {day.date()}")
    return wrong


def run() -> tuple[list[str], list[str]]:
    git("fetch", "--quiet", "--depth=60", "origin", "main")
    main = git("rev-parse", "FETCH_HEAD").strip()

    def text(path: str, at: str = main) -> str:
        return git("show", f"{at}:{path}")

    def table(path: str, **kw) -> pd.DataFrame:
        return pd.read_csv(io.StringIO(text(path)), **kw)

    by_day = dict(index_col=0, parse_dates=True)
    now, before = table("data/latest_research.csv"), table("data/previous_research.csv")
    session = pd.to_datetime(now["Date"]).max()
    lists = {path: members(text(LIST, git("log", "-1", "--format=%H", main, "--", path).strip() or main))
             for path in ("data/latest_research.csv", "clean_climb/track.csv", "buy_list/track.csv", "clean_climb/scores.csv")}
    index = prices.index_close()
    close = pd.read_parquet(prices.fetch(prices.NSE)).loc[climb.START:session]
    printed, refused = nse_closes(session, close)
    wrong, look = check_research(now, before, lists["data/latest_research.csv"], printed, session)
    look += refused + check_list(lists["data/latest_research.csv"], members(text(LIST)))
    if session != index.index[-1]:
        wrong.append(f"The main table is for {session.date()}, but prices reach {index.index[-1].date()}.")
    with np.load(prices.fetch(PANEL_URL), allow_pickle=False) as p:
        panel = pd.DataFrame(p["close"].astype(float), pd.DatetimeIndex(p["dates"]), [str(s) for s in p["symbols"]])
    more = check_panel(panel.index, list(panel.columns), panel.to_numpy(), now, session)
    wrong, look = wrong + more[0], look + more[1]
    wrong += check_breadth(table("data/breadth_history.csv"), now, session)

    tri = table("data/nifty500_tri.csv", **by_day)
    records = {"Nifty 500 with dividends": tri.index}
    for name, folder in (("Surge", "clean_climb"), ("BUY", "buy_list")):
        if session < climb.START:
            continue
        track = table(f"{folder}/track.csv", **by_day)
        records[name], listed = track.index, lists[f"{folder}/track.csv"]
        if session > climb.START:                      # on the first evening there is a list, and nothing bought
            held, diary = table(f"{folder}/holdings.csv", parse_dates=["bought"]), table(f"{folder}/diary.csv", parse_dates=["date"])
            wrong += check_surge(held, track, diary, close, session, name, panel, look)
            trades = table(f"{folder}/trades.csv", parse_dates=["bought", "sold"]) if git("ls-tree", main, "--", f"{folder}/trades.csv") else None
            first = table(f"{folder}/first_list.csv", index_col="symbol")
            if trades is not None:                      # a missing file is reported below
                now_named = {s: n for s, n in prices.renames().items() if s not in listed}
                held, diary, trades, first = one_name(held, now_named), one_name(diary, now_named), one_name(trades, now_named), first.rename(index=now_named)
                names = {*listed, *held["symbol"], *diary["symbol"], *first.index}
                past = prices.closes(sorted(names), session - pd.Timedelta(days=HISTORY), session).drop(columns="NIFTY_500")
                saves = git("log", f"--since={RESTARTED}", "-2", "--format=%H", main, "--", f"{folder}/track.csv").split()
                known = pd.read_csv(io.StringIO(text(f"{folder}/track.csv", saves[1])), **by_day).index if len(saves) == 2 else track.index[:1]
                wrong += check_portfolio(name, held, track, diary, trades, first, past, index, listed, list(track.index.difference(known)) or [session], look)
                if name == "Surge":
                    more = check_scores(table("clean_climb/scores.csv"), past, lists["clean_climb/scores.csv"], session)
                    wrong, look = wrong + more[0] + check_labels(now, past, session), look + more[1]
    if session >= live_test.ENTRY:
        live = table("live_test/track.csv", **by_day)
        records["Live test"] = live.index
        grown, picks, universe = table("live_test/stocks.csv", index_col=0)["growth"], table("live_test/picks.csv"), table("live_test/universe.csv")
        wrong += check_live(grown, live, picks, universe, close, session, index, panel, look)
        daily = table("live_test/daily.csv", **by_day)
        wrong += check_daily(daily, grown, picks, live)
        for file, t in (("track", live), ("daily", daily), ("stocks", grown.to_frame())):
            wrong += check_blank(f"Live test, {file}.csv", t)
        due = min(session, live_test.END)
        others = [s for s in grown.index if s not in close or close.loc[[live_test.ENTRY, due], s].isna().any()]
        if due > live_test.ENTRY:
            try:
                look += check_printed(grown, others, prices.as_printed(pd.DatetimeIndex([live_test.ENTRY, due])), due)
            except OSError as problem:
                look.append(f"{len(others)} Live test stocks outside Paresh's file were not checked: NSE did not give its file ({problem}).")
    for name, days in records.items():
        wrong += check_sessions(name, days, index.index)
    if session + pd.Timedelta(days=45) > pd.read_csv(io.StringIO(text("data/nse_holidays.csv")), parse_dates=["date"])["date"].max().to_period("Y").end_time:
        look.append("data/nse_holidays.csv has no list for next year yet; the monthly trade day needs it.")
    wrong += check_tri(tri["tri"], index)
    if (late := int((index.index > tri.index[-1]).sum())) > TRI_LATE:
        wrong.append(f"The Nifty 500 with dividends is {late} sessions behind.")

    for path in APPENDED:
        if not git("ls-tree", main, "--", path):
            if session > climb.START:                   # until then the portfolios have not bought anything
                wrong.append(f"{path} is missing.")
            continue
        commits = git("log", f"--since={RESTARTED}", "--format=%H", main, "--", path).split()        # newest first, as far back as was fetched
        saved = [text(path, c) for c in commits if git("ls-tree", c, "--", path)]
        wrong += next(filter(None, (check_unchanged(path, old, new) for new, old in zip(saved, saved[1:]))), [])
    wrong += [f"{path} was frozen before its first trade and has changed." for path, known in FROZEN.items() if digest(text(path)) != known]
    wrong += check_formulas(json.loads(text(AUDITED))["files"], {f: digest(text(f)) for f in FORMULAS})
    return wrong, look


def main(tries: int = 1) -> None:
    """`tries`: the chart prices are published a few seconds after the main table, and are missing while they are replaced,
    so the nightly run looks again before it complains."""
    for left in range(tries - 1, -1, -1):
        try:
            wrong, look = run()
        except OSError as problem:              # a file that could not be read, HTTP errors included
            wrong, look = [f"A file could not be read, so the checks did not finish: {problem} {getattr(problem, 'url', '')}".rstrip()], []
        if not wrong or not left:
            break
        time.sleep(60)
    lines = [f"WRONG: {w}" for w in wrong] + [f"Worth a look: {x}" for x in look] or ["All data checks passed."]
    print("\n".join(lines), flush=True)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## Data checks\n" + "\n".join(f"- {x}" for x in lines) + "\n")
    if wrong:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
