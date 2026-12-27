"""Adds list S6 to the live test: eligible stocks removed from the Nifty 500 in the past five years, 24 Dec 2026 close.
usage: freeze_dropped.py PANEL INDEX_PARQUET RAW_PACK MEMBERSHIP_JSON PICKS_CSV"""
import sys
import numpy as np, pandas as pd
from fiveyear import D, N, changed

t = N - 1; j = changed("nifty_500", "removed", t, 5); j = np.array(sorted(j[D.elig[t, j]], key=lambda k: D.cos[k]))
p = pd.read_csv(sys.argv[5]); p = p[p.strategy != "S6"]
new = pd.DataFrame({"strategy": "S6", "symbol": D.cos[j], "tier": D.tier[t, j], "signal_close": D.close[t, j]})
pd.concat([p, new]).round({"signal_close": 2}).to_csv(sys.argv[5], index=False); print(D.dates[t].date(), len(new))
