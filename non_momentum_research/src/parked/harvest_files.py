"""Downloads the filings the study needs. usage: harvest_files.py RAW PRICE_PACK annual|quarterly"""
import sys
from pathlib import Path
import pandas as pd
import fetch, filings

raw, pack, what = sys.argv[1:4]
OUT = Path(raw) / "files"; OUT.mkdir(exist_ok=True)


def liquid_span(pack):
    """First and last month each company traded at least 70% of the plan's liquidity floor."""
    r = pd.read_parquet(pack, columns=["date", "series", "symbol", "value"])
    r = r[r.series.isin(["EQ", "BE", "BZ"])]
    r["date"] = pd.to_datetime(r.date)
    g = r.groupby(["symbol", r.date.dt.to_period("M")]).value.median().rename("v").reset_index()
    g = g[g.v >= 0.7 * 5e6 * 1.1 ** (g.date.dt.year - 2008)]
    return g.groupby("symbol").date.agg(["min", "max"])


def select(raw, pack, what):
    d = filings.load(raw)
    old, known = filings.old_symbols(raw), set(d.symbol)
    fwd = {o: n for n, os in old.items() for o in os}
    sp = liquid_span(pack)
    sp.index = [s if s in known else fwd.get(s, s) for s in sp.index]
    sp = sp.groupby(level=0).agg({"min": "min", "max": "max"})
    d = d[d.url.notna() & d.symbol.isin(sp.index)].copy()
    e = d.end.dt.to_period("M")
    d = d[(e >= d.symbol.map(sp["min"]) - 50) & (e <= d.symbol.map(sp["max"]) + 3)]
    d = d.sort_values(["seen", "seq"]).drop_duplicates(["symbol", "end", "basis", "period", "start"])
    if what == "annual":
        x = d[d.period.eq("Annual") | (d.period.eq("Integrated") & d.end.dt.month.isin([3, 12, 6]))]
        # consolidated where it exists; standalone where it does not, this year or a neighbouring one
        c = set(zip(x[x.basis == "C"].symbol, x[x.basis == "C"].end.dt.year))
        keep = (x.basis == "C") | [any((s, y + k) not in c for k in (-1, 0, 1)) for s, y in zip(x.symbol, x.end.dt.year)]
        return x[keep], old
    x = d[~d.period.eq("Annual")]
    late = x.end >= "2019-06-30"
    c = set(zip(x[x.basis == "C"].symbol, x[x.basis == "C"].end))
    keep = (~late & (x.basis == "S")) | (late & ((x.basis == "C") | [(s, y) not in c for s, y in zip(x.symbol, x.end)]))
    return x[keep], old


def name(url):
    return url.rsplit("/", 1)[1] + ".gz"


if __name__ == "__main__":
    x, old = select(raw, pack, what)
    x = x.sort_values("end", ascending=False)
    print(what, len(x), x.groupby(x.end.dt.year).size().to_dict(), flush=True)
    fetch.run([(u, OUT / name(u)) for u in x.url.unique()], workers=6, gap=0.35, every=2000)
    # old files keep the symbol of their day: retry the misses under earlier names, saved under the listed name
    alt = []
    for r in x.itertuples():
        p = OUT / name(r.url)
        if not p.exists():
            alt += [(u, OUT / name(u)) for u in filings.alt_urls(r.url, r.symbol, old.get(r.symbol, []))]
    fetch.run(alt, workers=6, gap=0.35, every=500)
