"""Turns the raw listings into one table of filings: first filing per company, period and basis."""
from __future__ import annotations
import glob, gzip, json, re
import pandas as pd


def load(raw: str) -> pd.DataFrame:
    rows = []
    for f in sorted(glob.glob(f"{raw}/listings/*.gz")):
        for r in json.loads(gzip.open(f).read()):
            x = r["xbrl"] if r["xbrl"] and r["xbrl"].endswith(".xml") else None
            rows.append((r["symbol"], r["isin"], r["companyName"], r["period"], r["relatingTo"], r["fromDate"], r["toDate"],
                         r["consolidated"], r["cumulative"], r["bank"], r["broadCastDate"] or r["filingDate"],
                         r["resultDetailedDataLink"] or x, "legacy", r["reInd"], r["seqNumber"]))
    for f in sorted(glob.glob(f"{raw}/integrated/*.gz")):
        for r in json.loads(gzip.open(f).read())["data"]:
            if "Financial" not in r["type"]:
                continue
            rows.append((r["symbol"], None, r["cmName"], "Integrated", r["type_Sub"], None, r["qe_Date"], r["consolidated"], None, None,
                         r["broadcast_Date"], r["xbrl"], "integrated", None, r["seq_Id"]))
    d = pd.DataFrame(rows, columns="symbol isin name period relating start end basis cumulative bank seen url source reind seq".split())
    d["end"] = pd.to_datetime(d.end.str.title(), format="%d-%b-%Y", errors="coerce")
    d["start"] = pd.to_datetime(d.start.str.title(), format="%d-%b-%Y", errors="coerce")
    d["seen"] = pd.to_datetime(d.seen.replace("-", None), format="mixed", dayfirst=True, errors="coerce")
    d["basis"] = d.basis.map(lambda s: "C" if s == "Consolidated" else "S")
    return d.drop_duplicates(["url", "seq", "period", "end"])


def old_symbols(raw: str) -> dict[str, list[str]]:
    """today's symbol -> every earlier symbol."""
    t = gzip.open(f"{raw}/ref/symbolchange.csv.gz").read().decode("latin1").splitlines()[1:]
    prev = {}
    for line in t:
        p = [x.strip() for x in line.rsplit(",", 3)]
        prev.setdefault(p[2], []).append(p[1])
    out = {}
    for s in prev:
        seen, todo = [], list(prev[s])
        while todo:
            x = todo.pop(0)
            if x not in seen and x != s:
                seen.append(x)
                todo += prev.get(x, [])
        out[s] = seen
    return out


def alt_urls(url: str, symbol: str, olds: list[str]) -> list[str]:
    """Old HTML files kept the symbol of their day in the file name."""
    m = re.match(r"(.*financial_res_)(.+)(_\d+\.html)$", url or "")
    return [m[1] + o + m[3] for o in olds] if m else []
