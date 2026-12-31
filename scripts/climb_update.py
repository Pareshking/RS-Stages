"""Refreshes the Clean Climb scores after each week and moves its paper portfolios on by a session. Safe to run any number of times."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages import climb  # noqa: E402
from rs_stages.prices import closes, index_close, renamed  # noqa: E402

UNIVERSE = climb.ROOT.parent / "data" / "ind_niftytotalmarket_list.csv"

HISTORY = 1500      # days of prices; with much less, the 200-day average is not settled and a borderline stock is sold in the wrong month


def check_first_purchase(new: list[dict], close: pd.DataFrame, new_names: dict[str, str]) -> None:
    """Stop, before anything is saved, when the first purchase is not the published first list. Stocks without a price that day give way to the next."""
    first = pd.read_csv(climb.ROOT / "first_list.csv", index_col="symbol").rename(index=new_names)
    day = min(row["date"] for row in new)
    for book in ("monthly", "weekly"):
        due = [s for s in climb.choose(first, book, set())[1] if s in close and pd.notna(close.at[day, s])][:climb.SIZE]
        got = {row["symbol"] for row in new if row["date"] == day and row["book"] == book} - {climb.CASH, climb.COSTS}
        if got != set(due):
            raise SystemExit(f"The first purchase of {book} is not the published list: {sorted(got ^ set(due))}. Nothing was saved.")


def main() -> None:
    last = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=1)).tz_localize(None).normalize()     # a session's prices are published overnight
    old = climb.load()
    members = sorted(s for s in pd.read_csv(UNIVERSE)["Symbol"].astype(str) if not s.startswith("DUMMY"))
    held, trades, track = climb.begin() if old["track"] is None else (old["holdings"], old["trades"], old["track"])
    held = held.assign(symbol=held["symbol"].replace(renamed(held["symbol"], members)))           # a new symbol is not a new company
    owned = set(held["symbol"]) - {climb.CASH, climb.FUND}
    close = closes(sorted(set(members) | owned), min(held["bought"].min(), last) - pd.Timedelta(days=HISTORY), last)
    close = close.drop(columns="NIFTY_500")
    if climb.START not in close.index:
        print(f"The portfolios need the close of {climb.START.date()}; nothing to do yet.")
        return
    if not (climb.ROOT / "first_list.csv").exists():            # published before the market opens and the portfolios buy
        table = climb.scores(climb.complete(close, members), climb.START).reindex(members)
        table[table["score"].notna()].sort_values("score", ascending=False, kind="stable").round(4).rename_axis("symbol").to_csv(climb.ROOT / "first_list.csv")
    index = index_close().dropna()[:last]                       # its whole history: the 200-day average needs it
    held, trades, track = climb.advance(held, trades, track, close, index, members, new := [])
    if new and old["diary"] is None:
        first = pd.read_csv(climb.ROOT / "first_list.csv")["symbol"]
        check_first_purchase(new, close, renamed(first, members))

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
