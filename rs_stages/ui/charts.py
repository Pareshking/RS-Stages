"""Chart components built on TradingView Lightweight Charts.

The library is vendored (see ``vendor/README.md``) and inlined into the
component, so a chart renders in deployments with restricted outbound network
access and cannot silently disappear because a third-party host is unreachable.
If the vendored file is absent the component falls back to the CDN, and if that
also fails it renders an explicit notice rather than an empty box.

Every chart carries its own legend, which doubles as the readout: it shows the
latest values, and the values under the pointer while there is one. Series in
different units go in separate panes that share the time axis, never on two
scales in one plot.

The library draws; it never calculates. Every series passed in was produced by
the locked quant functions.
"""
from __future__ import annotations

import base64
import json
from functools import lru_cache
from pathlib import Path
from typing import Sequence

VENDOR_SCRIPT = Path(__file__).with_name("vendor") / "lightweight-charts.standalone.production.js"
FONT = Path(__file__).resolve().parents[2] / "static" / "inter-latin-wght-normal.woff2"
CDN_URL = "https://unpkg.com/lightweight-charts@5.2.0/dist/lightweight-charts.standalone.production.js"

INK, MUTED, GRID_LINE, AXIS_LINE = "#14181f", "#555d68", "#eceef0", "#c9cdd3"
#: Fixed order for identity colours, checked for colour-blind separation between neighbours.
SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17")

#: Shared chart chrome. The library's logo is off; the page footer carries the attribution its licence asks for.
LAYOUT = {
    "background": {"type": "solid", "color": "#ffffff"},
    "textColor": MUTED,
    "fontFamily": "Inter,system-ui,-apple-system,sans-serif",
    "fontSize": 12,
    "attributionLogo": False,
    "panes": {"separatorColor": "#e6e8eb", "enableResize": False},
}
GRID = {"vertLines": {"visible": False}, "horzLines": {"color": GRID_LINE}}


@lru_cache(maxsize=1)
def library_source() -> str | None:
    """Return the vendored library source, or None if it is not present."""
    try:
        return VENDOR_SCRIPT.read_text(encoding="utf-8")
    except OSError:
        return None


@lru_cache(maxsize=1)
def _font_css() -> str:
    """The page's typeface, embedded because a chart frame cannot see the page's fonts."""
    try:
        data = base64.b64encode(FONT.read_bytes()).decode("ascii")
    except OSError:
        return ""
    return f"@font-face{{font-family:Inter;font-weight:100 900;src:url(data:font/woff2;base64,{data})}}"


def _loader() -> str:
    source = library_source()
    if source is not None:
        return f"<script>{source}</script>"
    return f'<script src="{CDN_URL}"></script>'


def _series_js(series: Sequence[dict]) -> str:
    """Build the addSeries calls for a list of series descriptors."""
    calls = []
    for index, spec in enumerate(series):
        color = spec.get("color", INK)
        area = spec.get("area", False)
        options = {
            ("lineColor" if area else "color"): color,
            "lineWidth": spec.get("width", 2),
            "priceLineVisible": False,
            "lastValueVisible": spec.get("last_value", False),
        }
        if area:
            options |= {"topColor": color + "2e", "bottomColor": color + "0a"}
        if spec.get("dashed"):
            options["lineStyle"] = 2
        kind = "AreaSeries" if area else "LineSeries"
        if spec.get("bars"):                 # each point may carry its own colour
            kind = "HistogramSeries"
            options.pop("lineWidth")
        calls.append(
            f"s.push(chart.addSeries(LightweightCharts.{kind},{json.dumps(options)},{int(spec.get('pane', 0))}));"
            f"s[{index}].setData(d[{index}]);"
        )
    return "".join(calls)


def line_chart(
    series: Sequence[dict],
    element_id: str,
    height: int = 320,
    unavailable: str = "The chart could not be drawn in this browser.",
) -> str:
    """Render one or more line series with a legend that reads out values.

    Each entry in ``series`` is ``{"data": [{"time","value"}, …], "name", "color", …}``.
    Optional: ``unit`` ("%", "₹" or ""), ``digits``, ``pane`` (0 on top), ``area``,
    ``dashed``, ``last_value``, ``bars`` (a bar from zero instead of a line). Series with no points are skipped rather than drawn
    as an empty line.
    """
    drawable = [spec for spec in series if spec.get("data")]
    payload = json.dumps([spec["data"] for spec in drawable])
    meta = json.dumps([
        {"n": spec.get("name", ""), "c": spec.get("color", INK), "u": spec.get("unit", ""),
         "g": spec.get("digits", 2), "x": bool(spec.get("dashed"))}
        for spec in drawable
    ])
    notice = json.dumps(unavailable)
    label = json.dumps("Line chart: " + ", ".join(str(spec.get("name", "")) for spec in drawable))
    return f"""
<style>{_font_css()}
html,body{{margin:0;background:#fff}}
.w{{height:{height}px;display:flex;flex-direction:column;font:13px/1.5 Inter,system-ui,sans-serif;color:{MUTED}}}
.k{{display:flex;flex-wrap:wrap;gap:2px 18px;padding:0 0 8px}}
.k span{{display:inline-flex;align-items:center;gap:7px}}
.k b{{color:{INK};font-weight:640;font-variant-numeric:tabular-nums}}
.k i{{width:14px;border-top:3px solid}}
.k .d{{margin-left:auto}}
.p{{flex:1;min-height:0}}
</style>
<div class="w"><div class="k" id="{element_id}-key"></div><div class="p" id="{element_id}" role="img"></div></div>
{_loader()}
<script>
(function() {{
  var el = document.getElementById({json.dumps(element_id)});
  var key = document.getElementById({json.dumps(element_id + "-key")});
  if (!el) return;
  el.setAttribute('aria-label', {label});
  if (!window.LightweightCharts) {{ el.textContent = {notice}; return; }}
  var d = {payload};
  var m = {meta};
  var s = [];
  var chart = LightweightCharts.createChart(el, {{
    autoSize: true,
    layout: {json.dumps(LAYOUT)},
    grid: {json.dumps(GRID)},
    rightPriceScale: {{borderVisible: false, entireTextOnly: true}},
    timeScale: {{borderColor: {json.dumps(AXIS_LINE)}, rightOffset: 2, fixLeftEdge: true, fixRightEdge: true}},
    localization: {{locale: 'en-IN', priceFormatter: function(v) {{
      return v.toLocaleString('en-IN', {{maximumFractionDigits: Math.abs(v) < 100 ? 1 : 0}}); }}}},
    handleScroll: {{mouseWheel: false, vertTouchDrag: false}},
    handleScale: {{mouseWheel: false}},
    crosshair: {{mode: LightweightCharts.CrosshairMode.Magnet}}
  }});
  {_series_js(drawable)}
  function show(value, unit, digits) {{
    if (value === undefined) return '\\u2014';
    var t = value.toLocaleString('en-IN', {{minimumFractionDigits: digits, maximumFractionDigits: digits}});
    return unit === '%' ? t + '%' : unit + t;
  }}
  function day(t) {{
    return new Date(t + 'T00:00:00Z').toLocaleDateString('en-GB',
      {{day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC'}});
  }}
  var cells = m.map(function(x) {{
    var row = document.createElement('span'), mark = document.createElement('i'), value = document.createElement('b');
    mark.style.borderColor = x.c; if (x.x) mark.style.borderTopStyle = 'dashed';
    row.append(mark, x.n, value); key.append(row); return value;
  }});
  var when = document.createElement('span'); when.className = 'd'; key.append(when);
  function read(e) {{
    var on = e && e.time && e.seriesData.size;
    m.forEach(function(x, i) {{
      var point = on ? e.seriesData.get(s[i]) : d[i][d[i].length - 1];
      cells[i].textContent = show(point && point.value, x.u, x.g);
    }});
    when.textContent = on ? day(e.time) : (d.length ? day(d[0][d[0].length - 1].time) : '');
  }}
  read(); chart.subscribeCrosshairMove(read);
  chart.timeScale().fitContent();
  new ResizeObserver(function() {{ chart.timeScale().fitContent(); }}).observe(el);
}})();
</script>"""
