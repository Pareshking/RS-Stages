"""Writes live_test/past.csv: the rules behind S1 to S6 on the past, for the Track record page. Run by hand; not part of the daily job.

    python scripts/lists_past.py PANEL MEMBERSHIP_JSON

Same first day as Surge's past test (clean_climb/past.csv). Each list is chosen at that close, bought at the next session's
close, held for a year and then chosen again, as the live test holds for a year. S1 to S5 are the best of 3,886 rules chosen
after seeing these very years, so this flatters them a great deal. Costs as in the live test (0.22% to 0.87% a side by size),
no dividends in the returns, before tax. PANEL is what non_momentum_research/src/build.py and lucky.py leave.
"""
import json
import pickle
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "non_momentum_research" / "src"))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from core import Data, buffered, factors, ranks, simulate, universe_picks  # noqa: E402

D = Data(sys.argv[1], unlock="past record of the live-test lists for the Track record page; no claim is made from it")
MEMBERS = json.load(open(sys.argv[2]))["indices"]["nifty_500"]
surge = pd.read_csv(ROOT / "clean_climb" / "past.csv", index_col=0, parse_dates=True)
N, DAYS = len(D.dates), D.dates
COL = {c: i for i, c in enumerate(D.cos)}

tried = pickle.load(open(Path(sys.argv[1]) / "lucky.pkl", "rb"))
RULES = []                                   # chosen exactly as in freeze_live.py
for r in tried[tried.worst > 0].sort_values("score", ascending=False).itertuples():
    if len(RULES) < 5 and all(len({k for k, _ in r.m} & {k for k, _ in c}) <= 1 for c in RULES):
        RULES.append(r.m)


def dropped(t: int) -> np.ndarray:
    """Tradable stocks removed from the Nifty 500 in the five years to session t and not back in it."""
    inside, out = set(MEMBERS["baseline"]["symbols"]), set()
    for c in MEMBERS["changes"]:
        day = pd.Timestamp(c["date"])
        if day <= DAYS[t]:
            inside = (inside - set(c["removed"])) | set(c["added"])
            out |= set(c["removed"]) if day > DAYS[t] - pd.DateOffset(years=5) else set()
    return np.array(sorted(j for j in (COL[s] for s in out - inside if s in COL) if D.elig[t, j]), int)


def lists(t: int) -> dict[str, np.ndarray]:
    R = ranks(D, t, factors(D, t))
    out = {f"S{i}": buffered(np.mean([R[k] if g > 0 else 1 - R[k] for k, g in m], axis=0), set(), 20, 20) for i, m in enumerate(RULES, 1)}
    return out | {"S6": dropped(t)}


# the same code must give the lists that were frozen for the live test
frozen = pd.read_csv(ROOT / "live_test" / "picks.csv").groupby("strategy")["symbol"].agg(set)
for name, picked in lists(N - 1).items():
    assert set(D.cos[picked]) == frozen[name], name

START = D.at(surge.index[0])


def past(first: int, last: int = N) -> pd.DataFrame:
    """Daily values of 100 put in at session `first`."""
    reviews = [t for t in (D.at(DAYS[first] + pd.DateOffset(years=k)) for k in range(30) if DAYS[first] + pd.DateOffset(years=k) < DAYS[-1])]
    chosen = {t: lists(t) for t in reviews}
    books = {k: {t: chosen[t][k] for t in reviews} for k in (f"S{i}" for i in range(1, 7))} | {"universe": universe_picks(D, reviews)}
    out = {}
    for k, picks in books.items():
        out[k] = 100 * np.cumprod(1 + simulate(D, picks, first, last)[0])
    return pd.DataFrame(out, DAYS[first:last]).rename_axis("date")


# choosing used returns with dividends, as the live lists did; the money is counted without them, as everywhere on that page
before = pd.DataFrame(D.close).ffill().shift(1).to_numpy()
cash = np.nan_to_num(D.div / before)
whole = D.r0.copy()
D.r0 = np.where(D.r0 == 0, 0.0, D.r0 - cash)

if __name__ == "__main__":
    track = past(START)
    assert track.index.equals(surge.index) and (track.iloc[0] == 100).all()
    track["nifty500"] = surge["nifty500"]
    track.round(4).to_csv(ROOT / "live_test" / "past.csv")
    a_year = lambda t: ((t.iloc[-1] / t.iloc[0]) ** (365.25 / (t.index[-1] - t.index[0]).days) * 100 - 100)  # noqa: E731
    print(pd.DataFrame({"a year": a_year(track), "fall": (track / track.cummax()).min() * 100 - 100, "stocks": pd.Series({k: len(v) for k, v in lists(START).items()})}).round(1))
    months = [t for t in D.month_ends if START <= t < START + 248]           # does the month in which the lists are renewed matter?
    other = pd.DataFrame({DAYS[t]: a_year(past(t)) for t in months})
    print("start in each of 12 months, a year since:\n", other.T.round(1).to_string())
    print("ahead of all stocks:", (other.sub(other.loc["universe"]) > 0).sum(axis=1).to_dict())
