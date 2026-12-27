"""Raw NSE file + corporate actions -> aligned panels (dates x company). usage: build.py RAW PACK OUT"""
import glob, gzip, json, re, sys
import numpy as np, pandas as pd
import filings

RAW, PACK, OUT = sys.argv[1:4]
N = r"(\d+(?:\.\d+)?)"


def terms(s: str, face, prev: float):
    """(price divisor, cash dividend, flags) of one action line. prev = last close before the ex-date."""
    t = re.sub(r"\s+", " ", s.lower())
    f, cash, fl = 1.0, 0.0, set()
    m = re.search(r"(?:split|spl|sub-?div)[^:]*?(?:from )?r[se]\.? ?" + N + r"[^0-9]*?(?:to|-) ?(?:r[se])?\.? ?" + N, t)
    if m and float(m[1]) > float(m[2]) > 0:
        f *= float(m[1]) / float(m[2]); fl.add("split")
    m = re.search(r"bon(?:us)?[^0-9]{0,14}(\d+) ?: ?(\d+)", t)
    if m and not re.search(r"deb|ncrps|pref|ncd", t):
        f *= (float(m[1]) + float(m[2])) / float(m[2]); fl.add("bonus")
    m = re.search(r"right[^0-9]*(\d+) ?: ?(\d+)", t)
    if m:
        fl.add("rights")
        p = re.search(r"prem\w*\.? ?@? ?(?:of )?(?:r[se])?\.? ?" + N, t)
        fv = float(face) if re.fullmatch(N, str(face)) else 10.0
        if p and prev > 0:
            sub, a, b = float(p[1]) + fv, float(m[1]), float(m[2])
            if sub < prev:
                f *= prev / ((b * prev + a * sub) / (a + b))
    if "div" in t:
        u = re.sub(r"(?:split|sub-?division).*?(?:/ |$)", " ", re.sub(r"right.*", " ", t))
        got = [float(x) for x in re.findall(r"r[se]\.? ?" + N, u)]
        if not got:
            fv = float(face) if re.fullmatch(N, str(face)) else 0
            got = [float(x) * fv / 100 for x in re.findall(N + r" ?%", u)]
        if "revised" not in t or got:
            cash = sum(got)
    if re.search(r"buy ?-?back", t):
        fl.add("buyback")
    if re.search(r"scheme|sch of|demerg|amalg|arr?ang|merger|capital reduction|consolidation", t):
        fl.add("scheme")
    return f, cash, fl


def main():
    known = set(filings.load(RAW).symbol)
    chain = {}
    for n, os in filings.old_symbols(RAW).items():
        for o in os:
            chain[o] = n
    r = pd.read_parquet(PACK)
    r = r[r.series.isin(["EQ", "BE", "BZ"]) & (r.close > 0)]
    r = r.assign(date=pd.to_datetime(r.date).astype("datetime64[ns]"))
    # the source multiplied turnover by 100,000 on most days from Jun 2010 to May 2019; price x volume shows which
    q = r.value / ((r.high + r.low + r.close) / 3 * r.volume)
    print("turnover rows rescaled", int((q > 1000).sum()), "still off by over 2x", int(((q < 0.5) | ((q > 2) & (q <= 1000))).sum()))
    r["value"] = r.value.where(~(q > 1000), r.value / 1e5)
    r["pri"] = r.series.map({"EQ": 0, "BE": 1, "BZ": 2}) + 3 * r.mkt.eq("G")      # G = surveillance market: priced, not bought
    r = r.sort_values(["symbol", "date", "pri"]).drop_duplicates(["symbol", "date"])
    span = r.groupby("symbol").agg(a=("date", "min"), b=("date", "max"), p0=("close", "first"), p1=("close", "last"))
    # join a renamed ticker to its successor only if one starts where the other ends, at a sensible price
    rows = [l.rsplit(",", 3) for l in gzip.open(f"{RAW}/ref/symbolchange.csv.gz").read().decode("latin1").splitlines()[1:]]
    nxt, skipped = {}, []
    for _, o, n, _d in ([x.strip() for x in q] for q in rows):
        if o in span.index and n in span.index and o != n:
            gap, ratio = (span.a[n] - span.b[o]).days, span.p0[n] / span.p1[o]
            if 0 <= gap <= 45 and 0.4 < ratio < 2.5:
                nxt[o] = n
            else:
                skipped.append((o, n, gap, round(ratio, 2)))

    def last(s):
        seen = set()
        while s in nxt and s not in seen:
            seen.add(s); s = nxt[s]
        return s
    r["co"] = r.symbol.map({s: last(s) for s in span.index})
    ok = {s for s in r.co.unique() if s in known or chain.get(s) in known}
    drop = sorted(set(r.co) - ok)
    r = r[r.co.isin(ok)].sort_values(["co", "date", "pri"]).drop_duplicates(["co", "date"])
    print("symbols", len(span), "joined", len(nxt), "not joined", len(skipped), "companies", len(ok), "dropped (funds etc.)", len(drop))
    piv = lambda c: r.pivot(index="date", columns="co", values=c)
    close, high, low, value = piv("close"), piv("high"), piv("low"), piv("value")
    eq = piv("pri").eq(0)
    n = close.notna().sum(axis=1)
    # holidays on which the source repeats the previous session: nearly every company repeats its close and previous close
    pc = piv("prev_close")
    same = ((close == close.shift(1)) & (pc == pc.shift(1))).sum(axis=1) / n
    good = same < 0.5
    print("sessions", len(n), "repeated holiday sessions dropped", int((~good).sum()))
    close, high, low, value, eq = (x[good] for x in (close, high, low, value, eq))
    prev = close.ffill().shift(1)
    acts, seen, bad = [], set(), []
    for f in sorted(glob.glob(f"{RAW}/actions/*.gz")):
        acts += json.loads(gzip.open(f).read())
    pos = {c: i for i, c in enumerate(close.columns)}
    byold = r.groupby("symbol").co.first().to_dict()
    back = {}
    for o, n_ in chain.items():
        back.setdefault(n_, []).append(o)
    dates, C, P = close.index, close.to_numpy(), prev.to_numpy()
    F, D = np.ones(C.shape), np.zeros(C.shape)
    E = {k: np.zeros(C.shape, bool) for k in ("bonus", "rights", "buyback", "scheme")}
    steps = {}                                      # (session, company) -> combined divisor of that day's actions
    for a in acts:
        if a["series"] not in ("EQ", "BE", "BZ") or a["exDate"] in (None, "-"):
            continue
        key = (a["isin"], a["exDate"], re.sub(r"\W+", "", a["subject"].lower()))
        if key in seen:
            continue
        seen.add(key)
        i0 = dates.searchsorted(pd.to_datetime(a["exDate"], format="%d-%b-%Y"))
        if not 0 < i0 < len(dates):
            continue
        for s in [a["symbol"], chain.get(a["symbol"])] + back.get(a["symbol"], []):   # today's ticker or an old one
            j = pos.get(byold.get(s, s))
            if j is not None and np.isfinite(P[i0, j]) and np.isfinite(C[i0:i0 + 10, j]).any():
                break
        else:
            continue
        i = i0 + int(np.argmax(np.isfinite(C[i0:i0 + 10, j])))
        f, cash, fl = terms(a["subject"], a["faceVal"], P[i, j])
        if f != 1:
            g = steps.setdefault((i, j), [1.0, []]); g[0] *= f; g[1].append(a["subject"].strip()[:45])
        if 0 < cash < 0.5 * P[i, j]:
            D[i, j] += cash
        for k_ in fl:
            E["bonus" if k_ in ("split", "bonus") else k_][i, j] = True
    moved = 0
    for (i, j), (f, why) in steps.items():          # the price must show the step; else look a few sessions either side
        gap = {k: abs(np.log(C[k, j] / P[k, j] * f)) for k in range(max(1, i - 3), min(len(dates), i + 6))
               if np.isfinite(C[k, j]) and np.isfinite(P[k, j])}
        k = i if gap.get(i, 9) < 0.23 else min(gap, key=gap.get, default=i)
        if gap.get(k, 9) < 0.3:
            F[k, j] *= f; moved += k != i
        else:
            bad.append((close.columns[j], str(dates[i].date()), why, round(float(C[i, j] / P[i, j]), 3), round(1 / f, 3)))
    pd.DataFrame([(dates[i], close.columns[j], f, "; ".join(w)) for (i, j), (f, w) in steps.items()],
                 columns=["date", "co", "divisor", "why"]).to_csv(f"{OUT}/steps.csv", index=False)
    ret = (close * F + D) / prev - 1
    div = pd.DataFrame(D, dates, close.columns)
    ev = {k: pd.DataFrame(v, dates, close.columns) for k, v in E.items()}
    print("steps applied", len(steps) - len(bad), "of them moved to the day the price shows", moved)
    # demergers: the parent drops by the value handed to holders. No terms are published, so that day earns nothing.
    dem = ev["scheme"] & (ret < -0.12); ret = ret.mask(dem, 0.0)
    # Moves NSE's price bands do not allow in a day, with the whole day's range at the new level, are share-count changes
    # with no published terms. They earn nothing. Real crashes (Satyam, Yes Bank) traded near the old price that day.
    mech = ((ret < -0.45) & (high * F < 0.6 * prev)) | (ret > 0.9)
    print("unexplained level changes zeroed", int(mech.to_numpy().sum())); ret = ret.mask(mech, 0.0)
    odd = ret[(ret < -0.45) | (ret > 0.9)].stack().dropna()
    print("steps not seen in price:", len(bad), bad[:12]); print("demerger days zeroed", int(dem.to_numpy().sum()), "odd moves left", len(odd))
    print(odd.sort_values().head(25).to_string()); print(odd.sort_values().tail(15).to_string())
    for k, v in dict(close=close, high=high, low=low, value=value, ret=ret, div=div, eq=eq, **ev).items():
        v.astype("float32" if v.dtypes.iloc[0] == float else bool).to_parquet(f"{OUT}/{k}.parquet")
    odd.rename("ret").reset_index().to_csv(f"{OUT}/odd.csv", index=False)


main()
