"""The BUY portfolio: 20 stocks from the site's own BUY list, each kept until its RS falls below 50. On paper, beside Surge.

Every week's last close decides and the next session's close trades. The first list was fixed at the 28 Dec 2026 close, in
`buy_list/first_list.csv`, before the market opened again. Closes are adjusted for splits, not for dividends.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pandas as pd

from . import quant
from .climb import CASH, COSTS, STALE, complete, friday

ROOT = Path(__file__).resolve().parents[1] / "buy_list"
START = pd.Timestamp("2026-12-28")              # the first list; bought at the next session's close
SIZE, COST = 20, 0.0015
BUY_RS, SELL_RS = 80, 50
BOOK = "buy"


def signals(close: pd.DataFrame, members: list[str], day: pd.Timestamp) -> pd.DataFrame:
    """RS and the BUY label of every member at the close of `day`, strongest first, by the site's own formulas."""
    seen = close.loc[:day]
    fresh = seen.iloc[-(STALE + 1):].notna().any()
    out = {}
    for s in members:
        if s not in seen or not fresh[s]:
            continue
        c = seen[s].dropna()
        t = c.index[-1]
        try:
            blend = quant.rs_blend(quant.rs_returns(c, t))
        except (ValueError, KeyError):
            continue
        try:
            line = quant.ma_30w_series(c.iloc[-250:])
            up = quant.classify_stage(c[t], line[t], quant.ma_slope_pct(line, t), None) == quant.STAGE_2 and c[t] >= quant.sma(c, t, 50)
        except (ValueError, KeyError):
            up = False
        out[s] = (blend, up)
    table = pd.DataFrame.from_dict(out, orient="index", columns=["blend", "up"])
    table["rs"] = quant.rs_score(table["blend"])
    table["buy"] = table.pop("up").astype(bool) & (table["rs"] >= BUY_RS)
    return table.sort_values("blend", ascending=False, kind="stable").rename_axis("symbol")


def begin(start: pd.Timestamp = START) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Holdings, closed trades and daily values before the first purchase: 100 in cash."""
    held = pd.DataFrame([dict(book=BOOK, symbol=CASH, bought=start, amount=100.0, value=100.0)])
    trades = pd.DataFrame(columns=["book", "symbol", "bought", "sold", "gain"])
    return held, trades, pd.DataFrame({BOOK: 100.0, "all": 100.0, "nifty500": 100.0}, index=pd.DatetimeIndex([start], name="date"))


def _trade(rows: dict, cash: float, table: pd.DataFrame, price: pd.Series, day: pd.Timestamp, sold: list) -> float:
    """Sell what fell below the line and fill the empty places, at the close of `day`. rows: symbol -> [bought, amount, value]."""
    strong = set(table.index[table["rs"] >= SELL_RS])
    gone = sorted(set(rows) - strong)
    for s in gone:
        bought, amount, value = rows.pop(s)
        cash += value * (1 - COST)
        sold.append(dict(book=BOOK, symbol=s, bought=bought, sold=day, gain=value * (1 - COST) / (amount * (1 + COST)) - 1))
    buys = [s for s in table.index[table["buy"]] if s not in rows and pd.notna(price.get(s))][:SIZE - len(rows)]
    if buys:
        each = min((cash + sum(r[2] for r in rows.values())) / SIZE, cash / (len(buys) * (1 + COST)))
        rows |= {s: [day, each, each] for s in buys}
        cash -= each * (1 + COST) * len(buys)
    return cash


def advance(held: pd.DataFrame, trades: pd.DataFrame, track: pd.DataFrame, close: pd.DataFrame, index: pd.Series, universe: list[str],
            choose: Callable[[pd.Timestamp], pd.DataFrame], diary: list | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Add every session after the last recorded one. Recorded days are never changed.

    `choose(day)` gives that day's `signals`. `universe` is the stocks that could be picked at the start: held in equal amounts, bought
    when the portfolio was and never changed, they are its benchmark. A stock's value is recomputed from its purchase day each time,
    so a split the provider corrects later heals itself. `diary` collects what each stock was worth and earned each day.
    """
    close = complete(close, universe)
    px, index = close.ffill(), index.reindex(close.index).ffill()
    rows = {r.symbol: [r.bought, r.amount, r.value] for r in held.itertuples()}
    cash, start = rows.pop(CASH)[2], track.index[0]
    base = next((d for d in close.index if d > start), None)
    names, sold, days = [s for s in universe if s in px], [], []
    for day in close.index[close.index > track.index[-1]]:
        before = close.index[close.index < day][-1]
        opened, spare = {s: r[2] for s, r in rows.items()}, cash
        for s, r in rows.items():
            if s in px and r[0] in px.index and pd.notna(px.at[day, s]) and pd.notna(px.at[r[0], s]):
                r[2] = r[1] * px.at[day, s] / px.at[r[0], s]
        gain = {s: r[2] - opened[s] for s, r in rows.items()}
        if day == base or friday(before) < friday(day):
            cash = _trade(rows, cash, choose(before), close.loc[day], day, sold)
        value = {s: r[2] for s, r in rows.items()} | {CASH: cash}
        total = sum(value.values())
        if diary is not None:
            gain[COSTS] = total - spare - sum(opened.values()) - sum(gain.values())
            diary += [dict(date=day, book=BOOK, symbol=s, value=value.get(s, 0.0), gain=gain.get(s, 0.0)) for s in dict.fromkeys([*value, *gain])]
        days.append(pd.Series({BOOK: total, "all": 100 / (1 + COST) * (px.loc[day, names] / px.loc[base, names]).mean(), "nifty500": 100 * index[day] / index[base]}, name=day))
    if not days:
        return held, trades, track
    held = pd.DataFrame([dict(book=BOOK, symbol=s, bought=r[0], amount=r[1], value=r[2]) for s, r in rows.items()]
                        + [dict(book=BOOK, symbol=CASH, bought=start, amount=cash, value=cash)])
    trades = pd.concat([trades, pd.DataFrame(sold)], ignore_index=True) if sold and len(trades) else pd.DataFrame(sold) if sold else trades
    return held, trades, pd.concat([track, pd.DataFrame(days)]).rename_axis("date")


def load(root: Path = ROOT) -> dict[str, pd.DataFrame | None]:
    out = {k: pd.read_csv(root / f"{k}.csv", parse_dates=d) if (root / f"{k}.csv").exists() else None
           for k, d in {"holdings": ["bought"], "trades": ["bought", "sold"], "diary": ["date"]}.items()}
    for name in ("track", "past"):
        out[name] = pd.read_csv(root / f"{name}.csv", index_col=0, parse_dates=True) if (root / f"{name}.csv").exists() else None
    out["first"] = pd.read_csv(root / "first_list.csv", index_col="symbol") if (root / "first_list.csv").exists() else None
    return out
