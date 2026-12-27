"""One filing (HTML before 2018, XBRL after) -> plain numbers in Rs crore. Missing stays missing, never zero."""
from __future__ import annotations
import html, re

ROW = re.compile(r"(?i)<tr[^>]*>")
CELL = re.compile(r"(?i)<t[dh][^>]*>")
TAG = re.compile(r"(?s)<[^>]+>")


def _num(s):
    s = s.replace(",", "").strip()
    m = re.fullmatch(r"\(?(-?\d+(?:\.\d+)?)\)?", s)
    if not m:
        return None
    v = float(m[1])
    return -v if s.startswith("(") else v


# first match wins, in this order; pattern is searched in the lower-cased label
HTML_MAP = [
    ("sales", r"^net sales/income from operation|^\(a\) net sales/income from operations|^\(a\) revenue from operations"),
    ("other_op", r"^other operating income|^\(b\) other operating income"),
    ("sales_total", r"^total income from operations"),
    ("total_income", r"^total income$|^total income \("),
    ("raw", r"consum.* of raw materials|cost of materials consumed"),
    ("traded", r"purchase of traded goods|purchases of stock-in-trade"),
    ("stock_chg", r"increase/decrease in stock|changes in inventories"),
    ("staff", r"^employees cost|employee benefits expense|^payments? to and provisions? for employees|^employees? cost"),
    ("dep", r"^depreciation|depreciation and amorti[sz]ation"),
    ("total_exp", r"^total expend|^total expenses"),
    ("interest", r"^interest$|^\(?f?\)? ?finance costs$|^interest expended"),
    ("other_income", r"^other income$"),
    ("exceptional", r"^exceptional items"),
    ("pbt", r"before tax$"),
    ("tax", r"^tax expense$|^provision for tax"),
    ("pat_cons", r"^consolidated net profit|after taxes, minority interest"),
    ("pat", r"^net profit ?\(\+\) ?/ ?loss ?\(-\) for the period|^net profit / \(loss\) for the period|^net profit\(\+\)/loss\(-\) for the period"),
    ("minority", r"^minority interest"),
    ("dividend_pct", r"^dividend \(%\)"),
    ("face", r"^face value"),
    ("capital", r"^paid-up equity share capital"),
    ("reserves", r"^reserves? excluding revaluation"),
    ("eps", r"^basic eps after extra|^basic eps for continued and disc"),
    ("pledge_pct", r"pledged / encumbered \(as a % of total shareholding of promoter"),
    ("unpledged_pct", r"non-encumbered \(as a % of total shareholding of promoter"),
    ("public_pct", r"^public shareholding \(%\)|^- percentage of shareholding$"),
    ("int_earned", r"^interest earned"), ("op_exp", r"^operating expenses"),
    ("provisions", r"^provisions \(other than tax\) and contingencies|^provisions and contingencies"),
    ("gnpa", r"gross/net npa|^gross npa|\(i\) gross npa|^% of gross npa"), ("car", r"capital adequacy"),
]
HTML_MAP = [(k, re.compile(p)) for k, p in HTML_MAP]
MONEY = set("sales other_op sales_total total_income raw traded stock_chg staff dep total_exp interest other_income exceptional pbt "
            "tax pat_cons pat minority capital reserves int_earned op_exp provisions".split())


def parse_html(t: str) -> dict:
    t = re.sub(r"(?is)<(script|style).*?</\1>|<!--.*?-->", "", t)
    rows, head = [], {}
    for r in ROW.split(t):
        c = [re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", x))).strip() for x in CELL.split(r)[1:]]
        c = [x for x in c if x]
        if len(c) >= 2:
            rows.append(c)
    unit = 0.01
    m = re.search(r"Amount ?\(Rs\.? in (\w+)\)", t)
    if m and m[1].lower().startswith("crore"):
        unit = 1.0
    out = {"kind": "html", "banking": bool(re.search(r">\s*Banking\s*<", t))}
    last = ""
    for c in rows:
        lab, val = c[0].lower().strip(), _num(c[-1])
        if lab.startswith("period ended"):
            head["period_end"] = c[1]
        if lab.startswith("(a) basic") and "eps" not in out and val is not None:
            out["eps_first"] = val if "eps_first" not in out else out["eps_first"]
            out["eps_last"] = val
        for k, p in HTML_MAP:
            if p.search(lab):
                if val is not None and val != -999.0 and k not in out:
                    out[k] = val * unit if k in MONEY else val
                break
    out.update(head)
    if "eps" not in out and "eps_last" in out:
        out["eps"] = out["eps_last"]
    return out


XTAG = re.compile(r"<(?:[\w.-]+:)?(\w+)((?:\s+[\w:.-]+=(?:\"[^\"]*\"|'[^']*'))+)\s*>([^<]*)<")
CREF = re.compile(r"contextRef=[\"']([^\"']+)[\"']")
MAIN = {"OneD": "q", "FourD": "y", "OneI": "i"}


def parse_xbrl(t: str) -> dict:
    """Facts of the three undimensioned contexts. NSE files name them: OneD the quarter, FourD the year to date, OneI the
    closing balance. FourD often carries the quarter's dates by mistake, so the name is used, not the dates."""
    out = {"kind": "xbrl", "text": {}, "q": {}, "y": {}, "i": {}}
    for tag, attrs, v in XTAG.findall(t):
        m = CREF.search(attrs)
        k = MAIN.get(m[1]) if m else None
        if not k:
            continue
        x = _num(v)
        if x is None:
            out["text"].setdefault(tag, html.unescape(v).strip()[:80])
        else:
            out[k].setdefault(tag, x)
    return out


def parse(raw: bytes) -> dict:
    t = raw.decode("utf-8", "replace")
    return parse_xbrl(t) if "xbrl" in t[:3000].lower() and "<html" not in t[:300].lower() else parse_html(t)
