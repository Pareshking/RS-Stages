"""Adds the latest completed sessions to live_test/track.csv. Safe to run any number of times."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages import live_test as lt  # noqa: E402
from rs_stages.prices import closes, fill_from_nse  # noqa: E402


def main() -> None:
    last = (pd.Timestamp.now(tz="Asia/Kolkata") - pd.Timedelta(days=1)).tz_localize(None).normalize()     # a session's prices are published overnight
    if last < lt.ENTRY:
        print("The first session's prices are not published yet; nothing to do.")
        return
    universe = pd.read_csv(lt.ROOT / "universe.csv")
    picks, old, grown = lt.load()
    frame = closes(list(universe["symbol"]), lt.ENTRY - pd.Timedelta(days=10), min(last, lt.END))
    frame = fill_from_nse(frame, list(universe["symbol"]), lt.ENTRY)
    g = lt.growth(frame.drop(columns="NIFTY_500"), universe["symbol"], grown)
    if g.empty:
        raise SystemExit("No complete entry session from the provider yet.")
    result = lt.append(old, lt.track(g, universe, picks, frame["NIFTY_500"]))
    result.round(4).to_csv(lt.ROOT / "track.csv")
    g.iloc[-1].rename("growth").rename_axis("symbol").round(6).to_csv(lt.ROOT / "stocks.csv")
    daily = lt.ROOT / "daily.csv"           # every listed stock, every session; recorded days never change
    before = pd.read_csv(daily, index_col=0, parse_dates=True) if daily.exists() else None
    lt.append(before, lt.stock_days(g, picks)).to_csv(daily)
    print(result.tail(3).round(2).T.to_string())


if __name__ == "__main__":
    main()
