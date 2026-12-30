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
STAGE_NAMES = {
    "Stage 1": "Basing",
    "Stage 2": "Advancing",
    "Stage 3": "Topping",
    "Stage 4": "Declining",
}

#: Action text colour and chip background, following docs/UI_SPEC.md's visual
#: language: green buy, blue hold, amber wait/watch, orange reduce, red exit.
ACTION_STYLES = {
    "BUY★": ("#0b7350", "var(--up-bg)"),
    "BUY": ("#0b7350", "var(--up-bg)"),
    "HOLD": ("#3d54b4", "var(--blue-bg)"),
    "WAIT": ("#8a5800", "var(--amber-bg)"),
    "WATCH★": ("#8a5800", "var(--amber-bg)"),
    "WATCH": ("#8a5800", "var(--amber-bg)"),
    "REDUCE": ("#a4441d", "var(--down-bg)"),
    "SELL": ("#bf352b", "var(--down-bg)"),
    "AVOID": ("#bf352b", "var(--down-bg)"),
}

POSITIVE = "#0b7350"
NEGATIVE = "#bf352b"
CAUTION = "#8a5800"
NEUTRAL = "#3d54b4"

#: RS bands are the locked v2 interpretation, not the retired 85/70 thresholds.
RS_BANDS = ((80, "Leadership", POSITIVE), (50, "Adequate", NEUTRAL), (0, "Lagging", "#69717c"))


def stage_key(value: Any) -> str:
    """Reduce a locked Stage label to its bare 'Stage N' key."""
    text = str(value) if value is not None else ""
    return text.split(" — ", 1)[0].strip()


def stage_color(value: Any) -> str:
    return STAGE_COLORS.get(stage_key(value), "#69717c")


def stage_display(value: Any) -> str:
    """Render a Stage as 'Stage 2 · Advancing', keeping our locked wording."""
    key = stage_key(value)
    name = STAGE_NAMES.get(key)
    if not name:
        return "Unavailable"
    return f"{key} · {name}"


def action_style(action: Any) -> tuple[str, str]:
    return ACTION_STYLES.get(str(action), ("#555d68", "var(--track)"))


def rs_band(rs: Any) -> tuple[str, str]:
    """Return the (band name, colour) for an RS score."""
    value = to_float(rs)
    if not math.isfinite(value):
        return "Unavailable", "#69717c"
    for threshold, name, color in RS_BANDS:
        if value >= threshold:
            return name, color
    return "Unavailable", "#69717c"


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


def fmt_return(value: Any, digits: int = 1) -> str:
    """Format a decimal return (0.12) as a percentage (+12.0%)."""
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"{value * 100.0:+.{digits}f}%"


def fmt_ratio(value: Any, digits: int = 2) -> str:
    value = to_float(value)
    if math.isnan(value):
        return DASH
    if math.isinf(value):
        return "∞"
    return f"{value:.{digits}f}×"


def fmt_rs(value: Any) -> str:
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"{value:.0f}"


def fmt_price(value: Any) -> str:
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    return f"₹{value:,.2f}"


def fmt_inr(value: Any) -> str:
    """Format a rupee amount in Indian Cr/L notation."""
    value = to_float(value)
    if not math.isfinite(value):
        return DASH
    magnitude = abs(value)
    if magnitude >= 1e7:
        return f"₹{value / 1e7:,.2f} Cr"
    if magnitude >= 1e5:
        return f"₹{value / 1e5:,.2f} L"
    return f"₹{value:,.0f}"


def fmt_date(value: Any) -> str:
    stamp = pd.to_datetime(value, errors="coerce")
    return DASH if pd.isna(stamp) else stamp.strftime("%d %b %Y")


def signed_color(value: Any) -> str:
    value = to_float(value)
    if not math.isfinite(value) or value == 0:
        return "var(--sub)"
    return POSITIVE if value > 0 else NEGATIVE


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
:root{
  --ink:#14181f;--sub:#555d68;--faint:#69717c;
  --rule:#e6e8eb;--rule-strong:#c9cdd3;--track:#eceef0;--wash:#f5f6f7;--row-hover:#f8f9fa;
  --up:#0b7350;--down:#bf352b;--warn:#8a5800;--info:#3d54b4;
  --up-bg:#e0f2ea;--down-bg:#fbe8e6;--amber-bg:#fdf0d0;--blue-bg:#e8ebf8;
}
/* --- streamlit chrome --------------------------------------------------- */
.stApp{background:#fff;color:var(--ink);-webkit-font-smoothing:antialiased}
.block-container{max-width:1240px;padding:0 24px 40px}
.st-key-address,[data-testid="stSidebar"],[data-testid="stToolbar"],header[data-testid="stHeader"],[data-testid="stDecoration"]{display:none}
[data-testid="stMarkdownContainer"] a,[data-testid="stMarkdownContainer"] a:visited{color:inherit !important;text-decoration:none !important}
[data-testid="stMarkdownContainer"] a:hover .sym,[data-testid="stMarkdownContainer"] a.ws-more:hover,[data-testid="stMarkdownContainer"] a.ws-name:hover{text-decoration:underline !important;text-underline-offset:3px}
a:focus-visible,summary:focus-visible,button:focus-visible,[tabindex]:focus-visible{outline:2px solid var(--ink) !important;outline-offset:2px;border-radius:4px}
.num{font-variant-numeric:tabular-nums}
.up{color:var(--up)}.down{color:var(--down)}.warn{color:var(--warn)}.dim{color:var(--faint)}
/* --- top bar ------------------------------------------------------------ */
.st-key-top{border-bottom:1px solid var(--rule);padding-top:8px;gap:0 36px !important;align-items:center !important;flex-wrap:nowrap !important}
.st-key-top>*{flex:none !important;width:auto !important;height:auto !important;min-height:0 !important}
.st-key-top [data-testid="stMarkdownContainer"]{margin:0 !important}
.st-key-top p:has(>.ws-brand){margin:0 !important;line-height:0}
.st-key-top [data-testid="stMarkdown"]{display:flex;align-items:center}
.ws-brand{line-height:1.4;display:inline-flex;align-items:center;gap:10px;color:var(--ink)}
.ws-brand svg{display:block}
.ws-wordmark{font-weight:700;font-size:1.1875rem;line-height:1.1;letter-spacing:-.02em;white-space:nowrap}
.ws-wordmark small{display:block;margin-top:2px;font-size:.75rem;font-weight:500;letter-spacing:0;color:var(--sub)}
.st-key-top>.st-key-nav_section{flex:1 1 auto !important;min-width:0}
.st-key-top .st-key-nav_section [role="radiogroup"]{gap:28px;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none}
.st-key-top .st-key-nav_section button{position:relative;border:0 !important;background:none !important;padding:20px 0 18px !important;min-height:44px;border-radius:0 !important;color:var(--sub) !important;flex:none}
.st-key-top .st-key-nav_section button p{font-size:.9375rem !important;font-weight:550}
.st-key-top .st-key-nav_section button:hover,.st-key-top .st-key-nav_section button[aria-checked="true"]{color:var(--ink) !important;background:none !important}
.st-key-top .st-key-nav_section button[aria-checked="true"]::after{content:"";position:absolute;inset:auto 0 0;border-bottom:3px solid var(--ink)}
.st-key-top>.st-key-find{width:280px !important}
.st-key-top>:has(.st-key-find){width:280px !important}
/* --- choice chips -------------------------------------------------------- */
[data-testid="stButtonGroup"] [role="radiogroup"],[data-testid="stButtonGroup"] [role="group"]{gap:6px}
[data-testid="stButtonGroup"] button{border:1px solid var(--rule) !important;border-radius:999px !important;margin:0 !important;padding:6px 14px !important;min-height:36px;background:#fff !important;color:var(--sub) !important}
[data-testid="stButtonGroup"] button p{font-size:.8125rem !important;font-weight:550}
[data-testid="stButtonGroup"] button:hover{border-color:var(--rule-strong) !important;color:var(--ink) !important}
[data-testid="stButtonGroup"] button[aria-checked="true"],[data-testid="stButtonGroup"] button[aria-pressed="true"]{background:var(--ink) !important;border-color:var(--ink) !important;color:#fff !important}
.st-key-nav_page{margin:-4px 0 6px}
.st-key-nav_page [role="radiogroup"]{gap:0 24px !important}
.st-key-nav_page button,.st-key-nav_page button:hover{position:relative;border:0 !important;border-radius:0 !important;padding:6px 0 !important}
.st-key-nav_page button p{font-size:.875rem !important}
.st-key-nav_page [data-testid="stButtonGroup"] button[aria-checked="true"],.st-key-nav_page[data-testid] button[aria-checked="true"]{background:none !important;color:var(--ink) !important}
.st-key-nav_page button[aria-checked="true"]::after{content:"";position:absolute;inset:auto 0 4px;border-bottom:2px solid var(--ink)}
@media (min-width:761px){.st-key-screener_columns [role="radiogroup"]{justify-content:flex-end}.st-key-screener_columns{width:100% !important}.st-key-screener_columns>*{width:100% !important}}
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
.ws-card{border-top:1px solid var(--rule);padding:16px 0 4px}
.ws-dot{width:9px;height:9px;border-radius:50%;display:inline-block;flex:none}
/* --- today: headline ----------------------------------------------------- */
h1.ws-lead{padding:0 !important;font-size:clamp(2rem,1.1rem + 3vw,3.25rem) !important;font-weight:700 !important;letter-spacing:-.038em !important;line-height:1.04 !important;text-wrap:balance;margin:18px 0 0}
.ws-lead-sub{font-size:1.0625rem;line-height:1.5;color:var(--sub);margin-top:16px;max-width:44ch;text-wrap:pretty}
/* --- stage bar ------------------------------------------------------------ */
.ws-stages{display:flex;gap:2px;margin:6px 0 0}
.ws-stages>div{min-width:0}
.ws-stages .fill{height:44px;display:flex;align-items:center;padding:0 12px;color:#fff;font-weight:680;font-size:1.0625rem;overflow:hidden}
.ws-stages>div:first-child .fill{border-radius:6px 0 0 6px}.ws-stages>div:last-child .fill{border-radius:0 6px 6px 0}
.ws-stage-key{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px 24px;margin-top:14px}
.ws-stage-key a,.ws-stage-key>div{display:block;font-size:.8125rem;color:var(--sub);line-height:1.45}
.ws-stage-key b{display:flex;align-items:center;gap:7px;color:var(--ink);font-size:.9375rem;font-weight:640}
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
.ws-rs{display:inline-flex;align-items:center;gap:9px;font-weight:640}
.ws-rs i{width:44px;height:5px;border-radius:3px;background:var(--track);overflow:hidden;display:block}
.ws-rs i i{height:100%;width:auto;background:var(--ink);border-radius:3px}
.ws-chip{font-size:.8125rem;font-weight:680;padding:3px 10px;border-radius:5px;white-space:nowrap;display:inline-block}
.ws-clip{display:block;max-width:190px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ws-stage{display:inline-flex;align-items:center;gap:7px;white-space:nowrap}
.ws-range{display:inline-block;width:92px;vertical-align:middle}
.ws-range-track{position:relative;display:block;height:4px;border-radius:3px;background:var(--track)}
.ws-range-dot{position:absolute;top:50%;width:9px;height:9px;border-radius:50%;background:var(--ink);transform:translate(-50%,-50%);box-shadow:0 0 0 2px #fff}
.ws-marks{display:inline-flex;gap:3px;vertical-align:middle;margin-right:7px}
.ws-marks i{width:7px;height:7px;border-radius:50%;background:#d5d8dc}.ws-marks i.on{background:var(--up)}
/* --- bars ------------------------------------------------------------------ */
.ws-bar{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr) 34px;gap:14px;align-items:center;padding:7px 0;font-size:.875rem;color:var(--ink)}
.ws-bar .t{height:10px;background:var(--track);border-radius:0 4px 4px 0}.ws-bar .t i{display:block;height:100%;background:var(--ink);border-radius:0 4px 4px 0}
.ws-bar .v{text-align:right;font-weight:640;font-variant-numeric:tabular-nums}
.ws-bar .sym{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ws-bar.low .t i{background:#9aa1ab}
/* --- change list ------------------------------------------------------------ */
.ws-change{display:grid;grid-template-columns:38px minmax(0,1fr);gap:2px 10px;padding:11px 0;border-bottom:1px solid var(--rule)}
.ws-change .n{font-size:1.25rem;font-weight:680;line-height:1.2;letter-spacing:-.02em}
.ws-change .l{font-size:.9375rem;font-weight:600;line-height:1.45}
.ws-change .s{grid-column:2;font-size:.8125rem;color:var(--sub);line-height:1.6}
.ws-change .s a{white-space:nowrap;margin-right:10px}
.ws-chips{display:flex;flex-wrap:wrap;gap:6px 18px}
.ws-pill-link{display:inline-flex;align-items:baseline;gap:6px;color:var(--ink);font-size:.875rem;padding:3px 0}
.ws-pill-link .sym{font-weight:600}.ws-pill-link .meta{font-size:.8125rem;color:var(--sub);font-variant-numeric:tabular-nums}
/* --- stock page -------------------------------------------------------------- */
.ws-stock{display:flex;justify-content:space-between;align-items:flex-start;gap:20px 40px;flex-wrap:wrap;margin-top:8px}
.ws-price{font-size:1.75rem;font-weight:680;letter-spacing:-.03em;line-height:1.1}
.ws-price small{font-size:.9375rem;font-weight:600;letter-spacing:0;margin-left:8px}
.ws-verdict{display:flex;gap:14px;align-items:baseline;border-radius:8px;padding:13px 16px;margin:14px 0 12px;font-size:.9375rem;line-height:1.5}
.ws-verdict b{font-size:1.0625rem;font-weight:720;white-space:nowrap}
.ws-box{border-top:2px solid var(--ink);padding-top:12px;margin-bottom:18px}
.ws-card-title{font-size:1rem;font-weight:660;display:flex;justify-content:space-between;gap:8px;margin-bottom:4px}
.ws-check{display:flex;gap:10px;padding:8px 0;border-bottom:1px solid var(--rule);font-size:.875rem;line-height:1.45}
.ws-check-mark{flex:none;width:16px;font-weight:720}
.ws-check.off{color:var(--sub)}
.ws-ev{display:flex;align-items:baseline;justify-content:space-between;gap:14px;padding:9px 0;border-bottom:1px solid var(--rule)}
.ws-ev-label{font-size:.875rem;min-width:0}.ws-ev-note{font-size:.8125rem;color:var(--sub);line-height:1.45;margin-top:1px}
.ws-ev-value{font-size:.875rem;font-weight:640;text-align:right;white-space:nowrap}
.ws-ev-grid{display:grid;grid-template-columns:1fr 1fr;gap:8px 40px;align-items:start}
.ws-ev-grid .ws-card,.ws-box .ws-card{border-top:0;padding-top:4px}
.ws-state{display:inline-block;font-size:.8125rem;font-weight:640;padding:1px 9px;border-radius:5px;white-space:nowrap}
.ws-tag{background:var(--ink);color:#fff;letter-spacing:0;line-height:1.45;vertical-align:middle}
table.ws-table tr.ws-group th{font-size:.8125rem;font-weight:640;color:var(--sub);padding-top:18px !important}
.ws-signote{padding:10px 0;border-bottom:1px solid var(--rule);font-size:.875rem;line-height:1.55;max-width:84ch}
.ws-signote b{margin-right:8px}
[data-testid="stExpander"] details{border-radius:8px}
[data-testid="stExpander"] summary p{font-size:.9375rem;font-weight:600}
/* --- phone -------------------------------------------------------------------- */
@media (max-width:760px){
  .block-container{padding:0 16px 32px}
  .col-hide-sm{display:none !important}
  .st-key-top{padding-top:10px;gap:0 14px !important;flex-wrap:wrap !important}
  .st-key-top>:has(.st-key-find),.st-key-top>.st-key-find{order:2;flex:1 1 140px !important;width:auto !important}
  .st-key-top>:first-child{order:1}
  .st-key-top>.st-key-nav_section{order:3;flex:1 0 100% !important}
  .st-key-top .st-key-nav_section [role="radiogroup"]{gap:22px}
  .st-key-top .st-key-nav_section button{padding:12px 0 !important}
  .st-key-nav_page [role="radiogroup"]{gap:0 18px !important}
  .ws-lead{margin-top:6px}
  .ws-stage-key{grid-template-columns:repeat(2,minmax(0,1fr))}
  .ws-stages .fill{padding:0 6px;font-size:.875rem}
  .ws-ev-grid{grid-template-columns:minmax(0,1fr)}
  .ws-facts{grid-template-columns:repeat(2,minmax(0,1fr));gap:0 20px}
  .ws-facts>div{flex-direction:column;gap:0;padding:8px 0}.ws-facts>div>span:last-child{text-align:left}
  .st-key-filters [data-testid="stHorizontalBlock"]{gap:10px 12px !important}
  .st-key-filters [data-testid="stColumn"]{flex:1 1 calc(50% - 6px) !important;min-width:calc(50% - 6px) !important;width:auto !important}
  .ws-stat-row{grid-template-columns:repeat(2,minmax(0,1fr))}
  .ws-name .co{max-width:128px}
  table.ws-table th,table.ws-table td{padding:10px 7px !important}
  table.ws-table thead th{white-space:normal !important;line-height:1.25;vertical-align:bottom}
  table.ws-table thead th.right{min-width:66px}
  .ws-rs i{display:none}
  [data-testid="stButtonGroup"] button{min-height:40px}
  .ws-verdict{flex-direction:column;gap:2px}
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
