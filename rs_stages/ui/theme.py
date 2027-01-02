"""Design tokens, semantic colour mapping and human number formatting.

White page, one typeface (Inter, served from static/), black for controls and
magnitude, and colour only where it carries a meaning: the four Stages, gains
and losses, and the Action labels. The Stage colours pass a colour-blindness
check in the order the Stage bar shows them (2, 3, 4, 1).

No function here reads market data or performs a quantitative calculation.
"""
from __future__ import annotations

import math
import re
from typing import Any

import pandas as pd

# --- semantic colours -------------------------------------------------------
# One colour per locked Stage, reused everywhere that Stage appears so a dot in
# a table row and a heading on the stock page always mean the same thing.
STAGE_COLORS = {
    "Stage 1": "#4a63c9",
    "Stage 2": "#12805c",
    "Stage 3": "#eaa800",
    "Stage 4": "#cf4337",
}
# --- number formatting ------------------------------------------------------
# Locked spec: RS as an integer, percentages as percentages, ratios with x,
# rupee values in Cr/L notation. Missing values render as an em dash and are
# never silently shown as zero.
DASH = "—"


def to_float(value: Any) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return math.nan
    return result


def fmt_number(value: Any, digits: int = 2) -> str:
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"{value:,.{digits}f}"


def fmt_pct(value: Any, digits: int = 1, signed: bool = True) -> str:
    """Format a value already expressed in percentage points."""
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"{value:+.{digits}f}%" if signed else f"{value:.{digits}f}%"


def fmt_ratio(value: Any, digits: int = 2) -> str:
    value = to_float(value)
    if math.isnan(value):
        return DASH
    if math.isinf(value):
        return "∞"
    return f"{value:.{digits}f}×"


def fmt_price(value: Any) -> str:
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"₹{value:,.2f}"


def fmt_date(value: Any) -> str:
    stamp = pd.to_datetime(value, errors="coerce")
    return DASH if pd.isna(stamp) else stamp.strftime("%d %b %Y")


# --- address ----------------------------------------------------------------
# Streamlit's hosting shows the app in a frame and adds every change of page to the browser's history twice: once for the frame and once
# for the page around it, so Back needed two presses. It also misses links followed inside the frame. Both are on our own address, so the
# outer page is told to rewrite its address instead of adding to the history, and to copy the frame's. Run on its own the app has no frame.
ADDRESS_JS = """<script>
(() => { try {
  const outer = window.parent;
  if (outer === window) return;
  outer.history.pushState = outer.history.replaceState;
  outer.history.replaceState(outer.history.state, "", outer.location.pathname + window.location.search);
} catch (e) {} })();
</script>"""

# --- stylesheet -------------------------------------------------------------
# White canvas, per docs/LOCKED_SPEC.md section 14.
CSS = """
<style>
@font-face{font-family:Mona;src:url(app/static/mona.woff2) format("woff2");font-weight:200 900;font-stretch:75% 125%;font-display:swap}
:root{
  --ink:#14181f;--sub:#555d68;--faint:#69717c;
  --rule:#e6e8eb;--rule-strong:#c9cdd3;--track:#eceef0;--wash:#f5f6f7;--row-hover:#f8f9fa;
  --up:#0b7350;--down:#bf352b;--warn:#8a5800;--info:#3d54b4;
  --up-bg:#e0f2ea;--down-bg:#fbe8e6;--amber-bg:#fdf0d0;--blue-bg:#e8ebf8;
}
/* --- streamlit chrome --------------------------------------------------- */
.stApp{background:#fff;color:var(--ink);-webkit-font-smoothing:antialiased}
.block-container{max-width:1228px;padding:0 24px 40px}
.st-key-address,.st-key-store,[data-testid="stSidebar"],[data-testid="stToolbar"],header[data-testid="stHeader"],[data-testid="stDecoration"]{display:none}
[data-testid="stMarkdownContainer"] a,[data-testid="stMarkdownContainer"] a:visited{color:inherit !important;text-decoration:none !important}
[data-testid="stMarkdownContainer"] a:hover .sym,[data-testid="stMarkdownContainer"] a.ws-more:hover,[data-testid="stMarkdownContainer"] a.ws-name:hover{text-decoration:underline !important;text-underline-offset:3px}
a:focus-visible,summary:focus-visible,button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--ink) !important;outline-offset:2px;border-radius:4px}
.num{font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.warn{color:var(--warn)}.dim{color:var(--faint)}
.stMainBlockContainer>[data-testid="stVerticalBlock"]{gap:0}
html[data-surge]:not([data-surge=record]) .st-key-record,html[data-surge]:not([data-surge=today]) .st-key-refresh{display:none}
.st-key-record .ws-page-title,.st-key-record .ws-h2{font-family:Mona,Inter,sans-serif;font-stretch:84%;letter-spacing:-.015em}
.st-key-record h1.ws-page-title{font-size:clamp(2.1rem,1.4rem + 2.6vw,3.375rem) !important;font-weight:820;line-height:1}.st-key-record .ws-h2{font-size:1.5rem !important;font-weight:780 !important}.st-key-record{padding-top:24px}
/* --- choice chips -------------------------------------------------------- */
[data-testid="stButtonGroup"] [role="radiogroup"],[data-testid="stButtonGroup"] [role="group"]{gap:6px}
[data-testid="stButtonGroup"] button{border:1px solid var(--rule) !important;border-radius:999px !important;margin:0 !important;padding:6px 14px !important;min-height:36px;background:#fff !important;color:var(--sub) !important}
[data-testid="stButtonGroup"] button p{font-size:.8125rem !important;font-weight:550}
[data-testid="stButtonGroup"] button:hover{border-color:var(--rule-strong) !important;color:var(--ink) !important}
[data-testid="stButtonGroup"] button[aria-checked="true"],[data-testid="stButtonGroup"] button[aria-pressed="true"]{background:var(--ink) !important;border-color:var(--ink) !important;color:#fff !important}
label[data-testid="stWidgetLabel"] p{font-size:.8125rem !important;font-weight:550 !important;color:var(--sub) !important}
/* --- page furniture ------------------------------------------------------ */
h1.ws-page-title{padding:0 !important;font-size:clamp(1.625rem,1.3rem + 1.2vw,2.125rem) !important;font-weight:680;letter-spacing:-.028em;line-height:1.12;text-wrap:balance}
.ws-page-sub{font-size:.9375rem;color:var(--sub);margin-top:8px;line-height:1.55;max-width:68ch;text-wrap:pretty;padding-bottom:8px}
.ws-h2{padding:0 !important;font-size:1.25rem !important;font-weight:670 !important;letter-spacing:-.02em !important;line-height:1.25 !important;margin:0}
.ws-h2-row{display:flex;align-items:baseline;justify-content:space-between;gap:16px;margin:34px 0 10px}
.ws-h3{font-size:.9375rem;font-weight:660;margin-bottom:6px}
.ws-more{font-size:.875rem;font-weight:600;white-space:nowrap;border-bottom:1px solid var(--rule-strong)}
.ws-note{font-size:.8125rem;color:var(--sub);line-height:1.6;max-width:84ch;text-wrap:pretty}
.ws-note{padding:4px 0 6px}
.ws-note b{color:var(--ink);font-weight:620}
.ws-foot{font-size:.8125rem;color:var(--sub);line-height:1.65;border-top:1px solid var(--rule);margin-top:44px;padding-top:18px;max-width:none}
.ws-foot b{color:var(--ink)}.ws-foot p{max-width:88ch;margin:0 0 6px;font-size:inherit}
.ws-foot a{border-bottom:1px solid var(--rule-strong)}
.ws-missing{background:var(--wash);border-radius:8px;padding:16px 18px;font-size:.875rem;color:var(--sub);line-height:1.6}
.ws-missing b{color:var(--ink)}
.ws-old{background:var(--amber-bg);color:var(--ink);margin:4px 0 18px}
.ws-dot{width:9px;height:9px;border-radius:50%;display:inline-block;flex:none}
/* --- figures -------------------------------------------------------------- */
.ws-stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:20px 28px;border-top:1px solid var(--rule);border-bottom:1px solid var(--rule);padding:18px 0;margin:10px 0 6px}
.ws-stat-label{display:flex;align-items:center;gap:7px;font-size:.8125rem;color:var(--sub);font-weight:550}
.ws-stat-value{font-size:1.875rem;font-weight:680;letter-spacing:-.03em;line-height:1.15;margin-top:4px}
.ws-stat-value small{font-size:1.0625rem;font-weight:600;color:var(--sub);letter-spacing:0}
.ws-stat-note{font-size:.8125rem;color:var(--sub);margin-top:2px}
.ws-facts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:0 32px;border-top:1px solid var(--rule)}
.ws-facts>div{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:10px 0;border-bottom:1px solid var(--rule);font-size:.875rem}
.ws-facts>div>span:first-child{color:var(--sub)}.ws-facts>div>span:last-child{font-weight:640;text-align:right}
/* --- tables ---------------------------------------------------------------- */
.ws-scroll{overflow-x:auto;overscroll-behavior-x:contain}
table.ws-cal{width:100%;min-width:720px;border-collapse:separate;border-spacing:2px;margin:0 !important;border:0;font-variant-numeric:tabular-nums}
table.ws-cal th,table.ws-cal td{border:0 !important;padding:8px 6px !important;font-size:.8125rem;text-align:right;color:var(--ink);border-radius:3px}
table.ws-cal thead th{font-weight:550;color:var(--sub)}
table.ws-cal th:first-child{position:sticky;left:0;background:#fff;text-align:left;font-weight:640;padding-left:0 !important}
table.ws-table{width:100%;border-collapse:separate;border-spacing:0;margin:0 !important;border:0}
table.ws-table th,table.ws-table td{border:0 !important;border-bottom:1px solid var(--rule) !important;padding:9px 12px !important;font-size:.875rem;vertical-align:middle;text-align:left;font-weight:400;color:var(--ink)}
table.ws-table thead th{font-size:.8125rem;font-weight:550;color:var(--sub);white-space:nowrap;border-bottom:1px solid var(--rule-strong) !important;padding-block:8px !important}
table.ws-table thead th[title]{cursor:help}
table.ws-table .right{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
table.ws-table thead th.active{color:var(--ink);font-weight:680}
table.ws-table tr>:first-child{padding-left:0 !important}table.ws-table tr>:last-child{padding-right:0 !important}
table.ws-table tbody tr:hover>*{background:var(--row-hover)}
table.ws-table tbody th{position:sticky;left:0;background:#fff;z-index:1}
.ws-name{display:block;color:var(--ink);min-width:0;line-height:1.3}
.ws-name .sym{font-weight:640;font-size:.875rem;display:block}
.ws-name .co{font-size:.8125rem;color:var(--sub);display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:230px}
/* --- labels ------------------------------------------------------------------ */
.ws-state{display:inline-block;font-size:.8125rem;font-weight:640;padding:1px 9px;border-radius:5px;white-space:nowrap}
.ws-tag{background:var(--ink);color:#fff;letter-spacing:0;line-height:1.45;vertical-align:middle}
table.ws-table tr.ws-group th{font-size:.8125rem;font-weight:640;color:var(--sub);padding-top:18px !important}
[data-testid="stExpander"] details{border-radius:8px}
[data-testid="stExpander"] summary p{font-size:.9375rem;font-weight:600}
/* --- phone -------------------------------------------------------------------- */
@media (max-width:760px){
  .block-container{padding:0 16px 32px}
  .col-hide-sm{display:none !important}
  .ws-facts{grid-template-columns:repeat(2,minmax(0,1fr));gap:0 20px}
  .ws-facts>div{flex-direction:column;gap:0;padding:8px 0}.ws-facts>div>span:last-child{text-align:left}
  .ws-stat-row{grid-template-columns:repeat(2,minmax(0,1fr))}
  .ws-name .co{max-width:128px}
  table.ws-table th,table.ws-table td{padding:10px 7px !important}
  table.ws-table thead th{white-space:normal !important;line-height:1.25;vertical-align:bottom}
  table.ws-table thead th.right{min-width:66px}
  [data-testid="stButtonGroup"] button{min-height:40px}
}
</style>
"""

def stylesheet() -> str:
    """Return the stylesheet as a single, uninterrupted HTML block.

    CommonMark terminates an HTML block at the first blank line, so a stylesheet
    with blank lines between its sections would be split and the remainder
    rendered as visible page text. The source keeps the blank lines for
    readability; they are removed here, at injection time.
    """
    return collapse_blank_lines(CSS)


def collapse_blank_lines(markup: str) -> str:
    """Remove blank lines so a multi-line fragment stays one HTML block."""
    return re.sub(r"\n\s*\n+", "\n", markup).strip()


FOOTER = (
    '<div class="ws-foot"><p><b>Research only. Not investment advice, and not a recommendation to buy or sell.</b> '
    "Everything here describes past prices; it does not predict future returns. Prices are NSE's end-of-day prices. "
    "Check them before you act.</p>"
    '<p>Charts use <a href="https://www.tradingview.com/" target="_blank" rel="noopener">TradingView</a> '
    "Lightweight Charts.</p></div>"
)
