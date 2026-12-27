"""Writes clean_climb/past.csv: the Surge rules on the past, for the Track record page. Run by hand; not part of the daily job.

    python scripts/surge_past.py PARESH_REPO PRICE_DIR

Nifty Total Market members as of each date, next-session closes, 0.15% a side, no dividends, before tax. The rule was chosen
after seeing this history (docs/research/IMPROVE_4S_2026-12-27.md), so it flatters the rule.
"""
import sys
from pathlib import Path

sys.argv = [sys.argv[0], *sys.argv[1:3], "nifty_total_market", "-"]
import improve_4s as im  # noqa: E402
import pandas as pd  # noqa: E402

lab = im.lab
monthly = lab.run(*im.book("4S", "monthly, sell below 90 or trend break", False), n=20, cap=.15)[0]
weekly = lab.run(*im.book("4S", "weekly, top 20", False), n=20, cap=.15)[0]
track = pd.DataFrame({"monthly": monthly, "weekly": weekly, "all": im.st.equal_weight(lab)}).dropna()
track["nifty500"] = im.n5.reindex(track.index)
track = 100 * track / track.iloc[0]
track.round(4).rename_axis("date").to_csv(Path(__file__).resolve().parents[1] / "clean_climb" / "past.csv")
years = (track.index[-1] - track.index[0]).days / 365.25
print(track.index[0].date(), track.index[-1].date(), len(track))
print(((track.iloc[-1] / 100) ** (1 / years) * 100 - 100).round(1).to_dict(), ((track / track.cummax()).min() * 100 - 100).round(1).to_dict())
