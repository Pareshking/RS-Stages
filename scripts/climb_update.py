"""Refreshes the Clean Climb scores after each week and moves its paper portfolios on by a session. Safe to run any number of times."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages import climb  # noqa: E402
from rs_stages.data import INDEX_TICKERS, yfinance_symbol  # noqa: E402

UNIVERSE = climb.ROOT.parent / "data" / "ind_niftytotalmarket_list.csv"


def download(symbols: list[str], start: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    import yfinance as yf

    tickers = {yfinance_symbol(s): s for s in symbols} | {INDEX_TICKERS["NIFTY_500"]: "NIFTY_500"}
    close = yf.download(list(tickers), start=start, end=last + pd.Timedelta(days=1), auto_adjust=False, progress=False, threads=8)["Close"]
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    return close.rename(columns=tickers)


def main() -> None:
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    last = (now if now.hour >= 16 else now - pd.Timedelta(days=1)).tz_localize(None).normalize()     # a session counts once it has closed
    old = climb.load()
    members = sorted(s for s in pd.read_csv(UNIVERSE)["Symbol"].astype(str) if not s.startswith("DUMMY"))
    held, trades, track = climb.begin() if old["track"] is None else (old["holdings"], old["trades"], old["track"])
    owned = set(held["symbol"]) - {climb.CASH}
    close = download(sorted(set(members) | owned), min(held["bought"].min(), last) - pd.Timedelta(days=560), last)
    index = close.pop("NIFTY_500").dropna()
    close = close.loc[close.index.isin(index.index)]
    held, trades, track = climb.advance(held, trades, track, close, index, members, new := [])

    whole = climb.complete(close, members)
    done = whole.index[[climb.friday(d) <= last for d in whole.index]]          # the week in progress has no score yet
    week = done[-1]
    table = climb.scores(whole, week).reindex(members)
    earlier = done[[climb.friday(d) < climb.friday(week) for d in done]][-1]
    table["score_before"] = climb.scores(whole, earlier)["score"].reindex(members)
    table = table[table["score"].notna()].sort_values("score", ascending=False, kind="stable")
    table.insert(0, "week", f"{week:%Y-%m-%d}")
    climb.ROOT.mkdir(exist_ok=True)
    table.round(4).rename_axis("symbol").to_csv(climb.ROOT / "scores.csv")
    held.to_csv(climb.ROOT / "holdings.csv", index=False, float_format="%.6f")
    trades.to_csv(climb.ROOT / "trades.csv", index=False, float_format="%.6f")
    track.round(4).to_csv(climb.ROOT / "track.csv")
    if new:                                                                     # only ever added to
        diary = climb.ROOT / "diary.csv"
        pd.DataFrame(new).to_csv(diary, mode="a", header=not diary.exists(), index=False, float_format="%.6f", date_format="%Y-%m-%d")
    print(f"scores for {week.date()}: {len(table)} of {len(members)}; portfolios up to {track.index[-1].date()}")
    print(track.tail(3).round(2).to_string())


if __name__ == "__main__":
    main()
