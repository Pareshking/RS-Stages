"""Panels, universe, factors and the portfolio simulator. Dates past the open limit raise unless the lockbox is unlocked."""
from __future__ import annotations
import csv, datetime, warnings
from pathlib import Path
import numpy as np, pandas as pd

HERE = Path(__file__).resolve().parent.parent
DISCOVERY_END, VALID_END = pd.Timestamp("2018-12-31"), pd.Timestamp("2022-06-30")
CHARGE, SLIP = 0.0012, np.array([0.0010, 0.0020, 0.0040, 0.0075])
MOMENTUM_CHECK = "MOM"      # diagnostic only, never offered as a factor

GOOD = {  # direction fixed in PLAN.md: +1 buy high, -1 buy low
    "VOL": -1, "VOL60": -1, "VOLCHG": -1, "BETA": -1, "DBETA": -1, "IVOL": -1, "TAIL": -1, "MAXR": -1, "SKEW": -1, "RANGE": -1,
    "SYNC": -1, "AMI": 1, "SIZE": -1, "ABV": 1, "ABV120": -1, "VCV": -1, "ZERO": -1, "REV1": -1, "REV5": -1, "REV3": -1,
    "CLV": 1, "VPC": -1, "AC1": -1, "UPV": 1, "SEAS": 1, "PRICE": -1, "AGE": 1, "DY": 1, "DCON": 1, "DGR": 1, "BUYB": 1,
    "BON": 1, "RIGHT": -1}


class Data:
    def __init__(self, panel: str, unlock: str | None = None):
        P = {k: pd.read_parquet(f"{panel}/{k}.parquet") for k in
             ("close", "high", "low", "value", "ret", "div", "eq", "bonus", "rights", "buyback", "scheme")}
        end = pd.Timestamp("2100-01-01") if unlock else VALID_END
        if unlock:
            with open(HERE / "results" / "LOCKBOX_LOG.md", "a") as f:
                f.write(f"- {datetime.datetime.now(datetime.UTC):%Y-%m-%d %H:%M} UTC: opened for: {unlock}\n")
        last = P["close"].apply(lambda s: s.last_valid_index())
        keep = P["close"].index <= end
        self.dates, self.cos = P["close"].index[keep], np.array(P["close"].columns)
        for k, v in P.items():
            setattr(self, k, v.to_numpy()[keep].astype("float64" if v.dtypes.iloc[0] != bool else bool))
        self.r0 = np.nan_to_num(self.ret)
        self.tr = np.cumprod(1 + self.r0, axis=0)
        self.has = np.isfinite(self.close)
        # session on which each company's trading ended, if it ended inside the open window
        full = P["close"].index
        lastpos = np.array([full.get_loc(d) for d in last])
        self.dead = np.where((lastpos < len(full) - 25) & (lastpos < len(self.dates) - 1), lastpos, 10**9)
        self.loss = np.zeros(len(self.cos))
        mk = np.cumprod(1 + np.nan_to_num(np.nanmedian(np.where(self.has, self.ret, np.nan), axis=1)))
        for j in np.flatnonzero(self.dead < 10**9):
            d = self.dead[j]; w = slice(max(0, d - 120), d + 1)
            calm = self.eq[max(0, d - 20):d + 1, j].mean() > 0.5 and self.tr[d, j] / self.tr[max(0, d - 60), j] > 0.75 * mk[d] / mk[max(0, d - 60)]
            self.loss[j] = 0.0 if (self.scheme[w, j].any() or calm) else 0.30
        s = pd.Series(self.dates)
        self.month_ends = s.groupby(s.dt.to_period("M")).idxmax().to_numpy()
        self.month_ends = self.month_ends[self.month_ends >= 250]
        med = pd.DataFrame(np.where(self.has, self.value, np.nan)).rolling(60, min_periods=45).median().to_numpy()
        years = np.array([d.year + (d.dayofyear - 1) / 365.25 - 2008 for d in self.dates])
        self.floor = 5e6 * 1.1 ** years
        traded = pd.DataFrame(self.has.astype(float)).rolling(260, min_periods=240).sum().to_numpy()
        px = pd.DataFrame(self.close).ffill(limit=5).to_numpy()
        self.elig = self.eq & self.has & (traded >= 240) & (px >= 10) & (med >= self.floor[:, None])
        rank = pd.DataFrame(np.where(self.elig, med, np.nan)).rank(axis=1, ascending=False).to_numpy()
        self.tier = np.where(rank <= 100, 0, np.where(rank <= 250, 1, np.where(rank <= 500, 2, 3)))
        self.med = med

    def at(self, date) -> int:
        """Last session on or before the date."""
        return int(self.dates.searchsorted(pd.Timestamp(date), side="right") - 1)


def factors(D: Data, t: int) -> dict[str, np.ndarray]:
    """Raw factor values on session t, using sessions up to t only."""
    ok = D.elig[t]
    f, W = {}, slice(t - 249, t + 1)
    R = np.where(D.has[W], D.ret[W], np.nan)[:, ok]
    V = np.where(D.has[W], D.value[W], np.nan)[:, ok]
    H, L, C = (x[W][:, ok] for x in (D.high, D.low, D.close))
    mkt = np.nanmean(R, axis=1)
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        def beta(rows):
            r, m = R[rows], mkt[rows][:, None] * np.ones((1, R.shape[1]))
            m = np.where(np.isfinite(r), m, np.nan)
            rc, mc = r - np.nanmean(r, 0), m - np.nanmean(m, 0)
            return np.nansum(rc * mc, 0) / np.nansum(mc**2, 0)
        sd = np.nanstd(R, 0)
        f["VOL"], f["VOL60"] = sd, np.nanstd(R[-60:], 0)
        f["VOLCHG"] = f["VOL60"] / sd
        b = beta(np.ones(250, bool)); f["BETA"] = b
        f["DBETA"] = beta(mkt < 0)
        res = R - np.nanmean(R, 0) - b * (mkt - mkt.mean())[:, None]
        f["IVOL"] = np.nanstd(res, 0); f["SYNC"] = 1 - f["IVOL"] ** 2 / sd**2
        S = np.sort(np.where(np.isfinite(R), R, np.inf), 0); f["TAIL"] = -S[:12].mean(0)
        f["MAXR"] = np.sort(np.nan_to_num(R[-20:], nan=-9), 0)[-5:].mean(0)
        f["SKEW"] = np.nanmean((R - np.nanmean(R, 0)) ** 3, 0) / sd**3
        f["RANGE"] = np.nanmean(np.log(H[-60:] / L[-60:]), 0)
        f["AMI"] = np.nanmean(np.abs(R) / np.maximum(V, 1), 0)
        f["SIZE"] = np.nanmedian(V, 0)
        mv = np.nanmean(V, 0)
        f["ABV"], f["ABV120"] = np.nanmean(V[-20:], 0) / mv, np.nanmean(V[-60:], 0) / mv
        f["VCV"] = np.nanstd(V, 0) / mv
        f["ZERO"] = np.nanmean(np.where(np.isfinite(R), np.abs(R) < 1e-9, np.nan), 0)
        tr = D.tr[:, ok]
        born = np.argmax(D.has[:, ok], 0)
        past = lambda a, b_: np.where(born <= t - a, tr[t - b_] / tr[t - a] - 1, np.nan) if t - a >= 0 else np.full(ok.sum(), np.nan)
        f["REV1"] = past(20, 0); f["REV5"], f["REV3"] = past(1250, 250), past(750, 250)
        f["MOM"] = past(249, 20)
        rng = H[-60:] - L[-60:]
        f["CLV"] = np.nanmean(np.where(rng > 0, (C[-60:] - L[-60:]) / rng, np.nan), 0)
        r, dv = R[-120:], np.diff(np.log(np.maximum(V[-121:], 1)), axis=0)
        rc, vc = r - np.nanmean(r, 0), dv - np.nanmean(dv, 0)
        f["VPC"] = np.nansum(rc * vc, 0) / np.sqrt(np.nansum(rc**2, 0) * np.nansum(vc**2, 0))
        x = R - np.nanmean(R, 0); f["AC1"] = np.nansum(x[1:] * x[:-1], 0) / np.nansum(x**2, 0)
        up = R[-120:] > 0; f["UPV"] = np.nansum(V[-120:] * up, 0) / np.nansum(V[-120:], 0) - up.mean(0)
        nm = (D.dates[t] + pd.offsets.MonthBegin(1)); seas = []
        for k in range(2, 6):
            a, z = D.dates.searchsorted(nm - pd.DateOffset(years=k)) - 1, D.dates.searchsorted(nm + pd.offsets.MonthBegin(1) - pd.DateOffset(years=k)) - 1
            if a >= 0:
                seas.append(np.where(born <= a, tr[z] / tr[a] - 1, np.nan))
        f["SEAS"] = np.nanmean(np.vstack(seas), 0) if len(seas) >= 2 else np.full(ok.sum(), np.nan)
        p = C[-1]; f["PRICE"] = p; f["AGE"] = (t - born).astype(float)
        # yield on today's price: sum of dividend/previous price scaled by growth since, so splits cannot distort it
        def dy(a, z):
            a = max(a, 1); days, js = np.nonzero(D.div[a:z][:, ok]); out = np.zeros(ok.sum()); I = np.flatnonzero(ok)
            for d_, j in zip(days + a, js):
                k = I[j]; q = d_ - 1
                while q > 0 and not D.has[q, k]:
                    q -= 1
                y = D.div[d_, k] / D.close[q, k]
                g = D.tr[t, k] / D.tr[q, k]
                out[j] += y / max(g, 0.05)
            return out
        now = dy(t - 249, t + 1); f["DY"] = now
        yrs = [D.div[max(t - 250 * (k + 1), 0) + 1:t - 250 * k + 1][:, ok].sum(0) > 0 if t - 250 * k > 0 else None for k in range(5)]
        yrs = [y for y in yrs if y is not None]; f["DCON"] = np.mean(yrs, 0) * 1.0
        if t >= 1000:
            old = dy(t - 999, t - 749); f["DGR"] = np.where((old > 0) & (born <= t - 1000), np.minimum(now / old, 5), np.nan)
        else:
            f["DGR"] = np.full(ok.sum(), np.nan)
        f["BUYB"] = D.buyback[W][:, ok].any(0) * 1.0
        f["BON"] = D.bonus[W][:, ok].any(0) * 1.0
        f["RIGHT"] = D.rights[max(0, t - 499):t + 1][:, ok].any(0) * 1.0
    out = {}
    for k, v in f.items():
        z = np.full(len(D.cos), np.nan); z[ok] = np.where(np.isfinite(v), v, np.nan); out[k] = z
    return out


def ranks(D: Data, t: int, raw: dict) -> dict[str, np.ndarray]:
    """Percentile ranks 0-1 with 1 = attractive. A missing value takes the middle rank."""
    out = {}
    for k, v in raw.items():
        r = pd.Series(v * GOOD.get(k, 1)).rank(pct=True).to_numpy()
        out[k] = np.where(D.elig[t], np.where(np.isfinite(r), r, 0.5), np.nan) if np.isfinite(r).any() else np.full(len(v), np.nan)
    return out


def fills(D: Data, t: int, j: int, side: int) -> int | None:
    """First session after t on which j can be traded (some range that day). side: 1 buy, -1 sell."""
    for k in range(t + 1, min(t + 21, len(D.dates))):
        if D.has[k, j] and D.high[k, j] > D.low[k, j]:
            return k
    return None


def simulate(D: Data, picks: dict[int, np.ndarray], start: int, end: int, weights: dict | None = None, cost: float = 1.0,
             loss_scale: float | None = None):
    """picks: session -> company indices to hold from the next session. Returns daily net returns, yearly one-way turnover."""
    val, cash = {}, 1.0
    nav, hist, traded = 1.0, np.zeros(end - start), 0.0
    orders: dict[int, list] = {}
    c1 = lambda j, t: cost * (CHARGE + SLIP[D.tier[t, j] if D.elig[t, j] else 3])
    for d in range(start, end):
        # today's returns on what was held at yesterday's close
        for j in list(val):
            if d > D.dead[j]:
                h = D.loss[j] if loss_scale is None else loss_scale * (D.loss[j] > 0)
                cash += val.pop(j) * (1 - h)
                continue
            val[j] *= 1 + D.r0[d, j]
        total = cash + sum(val.values())
        # fills at today's close: sells first
        todo = orders.pop(d, [])
        for side in (-1, 1):
            for s, j, w in todo:
                if s != side:
                    continue
                cur = val.get(j, 0.0); goal = w * total
                if side == -1 and goal < cur:
                    x = cur - goal; cash += x * (1 - c1(j, d)); traded += x / total
                    if goal <= 1e-9:
                        val.pop(j)
                    else:
                        val[j] = goal
                elif side == 1 and goal > cur:
                    x = min(goal - cur, max(cash, 0) / (1 + c1(j, d)))
                    if x > 1e-9:
                        cash -= x * (1 + c1(j, d)); val[j] = cur + x; traded += x / total
        total = cash + sum(val.values())
        hist[d - start] = total / nav - 1; nav = total
        if d in picks:
            orders = {}
            P = [j for j in picks[d]]
            W = weights[d] if weights else np.full(len(P), 1 / max(len(P), 1))
            want = dict(zip(P, W))
            for j in set(want) | set(val):
                w = want.get(j, 0.0); cur = val.get(j, 0.0) / total
                if abs(w - cur) < 0.1 * max(w, cur):      # leave small drifts alone
                    continue
                k = fills(D, d, j, 1)
                if k is not None:
                    orders.setdefault(k, []).append((1 if w > cur else -1, j, w))
    yrs = (end - start) / 248
    return hist, traded / 2 / yrs


def universe_picks(D: Data, sched):
    return {t: np.flatnonzero(D.elig[t]) for t in sched}


def schedule(D: Data, start, end, months):
    """Sessions at the month-ends just before the given calendar months start."""
    first = [int(D.month_ends[0])] if pd.Timestamp(start) <= D.dates[D.month_ends[0]] else []      # Jan 2009: start at once
    return first + [int(t) for t in D.month_ends[len(first):] if pd.Timestamp(start) <= D.dates[t] + pd.Timedelta(days=6) and D.dates[t] < pd.Timestamp(end)
            and (D.dates[t] + pd.offsets.MonthBegin(1)).month in months]


def buffered(score: np.ndarray, held: set, n: int, keep: int):
    """Hold what still ranks within keep, then fill to n from the top."""
    order = np.argsort(-np.nan_to_num(score, nan=-1), kind="stable")
    order = order[np.isfinite(score[order])]
    out = [j for j in order[:keep] if j in held][:n]
    for j in order:
        if len(out) >= n:
            break
        if j not in out:
            out.append(int(j))
    return np.array(out, int)


def stats(r: np.ndarray, b: np.ndarray | None = None) -> dict:
    n = len(r) / 248; e = np.cumprod(1 + r); dd = e / np.maximum.accumulate(np.r_[1, e])[1:] - 1
    o = {"cagr": e[-1] ** (1 / n) - 1, "vol": r.std() * 248**0.5, "sharpe": r.mean() / r.std() * 248**0.5, "maxdd": dd.min()}
    if b is not None:
        x = r - b; eb = np.cumprod(1 + b)
        o |= {"excess": o["cagr"] - (eb[-1] ** (1 / n) - 1), "ir": x.mean() / x.std() * 248**0.5}
    return o


def log_trial(stage: str, name: str, setting: str, block: str, s: dict, turnover=np.nan):
    p = HERE / "results" / "trials.csv"; new = not p.exists()
    with open(p, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow("stage name setting block cagr excess ir sharpe vol maxdd turnover".split())
        w.writerow([stage, name, setting, block] + [f"{s.get(k, float('nan')):.4f}" for k in ("cagr", "excess", "ir", "sharpe", "vol", "maxdd")] + [f"{turnover:.2f}"])


def newey_west_t(x, lag):
    x = np.asarray(x, float); x = x[np.isfinite(x)]; n = len(x); e = x - x.mean(); s = e @ e / n
    for k in range(1, lag + 1):
        s += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return x.mean() / np.sqrt(s / n)
