"""Writes clean_climb/past.csv: the Surge rules on the past, for the Track record page. Run by hand; not part of the daily job.

    python scripts/surge_past.py PARESH_REPO PRICE_DIR

Nifty Total Market members as of each date, next-session closes, 0.15% a side, no dividends, before tax. The rule was chosen
after seeing this history (docs/research/IMPROVE_4S_2026-12-27.md), so it flatters the rule.
"""
import sys
from pathlib import Path

sys.argv = [sys.argv[0], *sys.argv[1:3], "nifty_total_market", "-"]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import improve_4s as im  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from rs_stages import climb  # noqa: E402
from rs_stages.prices import index_close  # noqa: E402

lab = im.lab
month = lab.dates.to_period("M")
reviews = np.flatnonzero(np.r_[month[1:] != month[:-1], False]) - 1                  # ranked on the month's second-last session, traded on its last
reviews = np.r_[lab.start - 1, reviews[(reviews >= lab.start) & (reviews < len(lab.dates) - 1)]]
for i in reviews:                                                                    # im.S is only filled on the last session of each week
    weeks = lab.px[np.r_[im.week[im.week < i][-52:], i]]
    whole, gain = np.isfinite(weeks).all(0) & (lab.silent[i] <= 5), weeks[-1] / weeks[0] - 1
    im.S[i] = np.where(whole, np.clip(gain * np.abs(weeks[-1] - weeks[0]) / np.abs(np.diff(weeks, axis=0)).sum(0), 0, None), np.nan)
    im.R52[i] = np.where(whole, gain, np.nan)
monthly = lab.run(im.book("4S", "monthly, sell below 90 or trend break", False)[0], reviews, n=20, cap=.15)[0]
weekly = lab.run(*im.book("4S", "weekly, top 20", False), n=20, cap=.15)[0]
track = pd.DataFrame({"monthly": monthly, "weekly": weekly, "all": im.st.held_universe(lab, climb.COST)}).dropna()
index = index_close()             # Paresh's index history file is not kept up to date: it once ended 13 sessions early and drew a flat line
assert track.index.isin(index.index).all(), "the index lacks some sessions"
soft = climb.weak(index).reindex(track.index)
fund, cash, half = 100.0, 0.0, [100.0]                  # the same daily step as the live record
for before, day in zip(track.index[:-1], track.index[1:]):
    review = bool(soft[before]) if climb.friday(before) < climb.friday(day) else None
    fund, cash = climb.half_step(fund, cash, track["monthly"][day] / track["monthly"][before], review)
    half.append(fund + cash)
track.insert(2, "half", half)
track["nifty500"] = index.reindex(track.index)
track = (100 * track / track.iloc[0])[:climb.BACKTEST_END]
track.round(4).rename_axis("date").to_csv(Path(__file__).resolve().parents[1] / "clean_climb" / "past.csv")
years = (track.index[-1] - track.index[0]).days / 365.25
print(track.index[0].date(), track.index[-1].date(), len(track))
print(((track.iloc[-1] / 100) ** (1 / years) * 100 - 100).round(1).to_dict(), ((track / track.cummax()).min() * 100 - 100).round(1).to_dict())
