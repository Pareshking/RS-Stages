"""HTML parts of the full record page, the one page built from Streamlit's own widgets.

Each function returns a self-contained HTML fragment styled by ``theme.CSS``.
Every value that originates in data is escaped before it reaches the markup.
Components never invent a value: an unavailable number renders as an em dash.
"""
from __future__ import annotations

import html
import math
import re
from urllib.parse import quote
from typing import Any, Iterable, Sequence

import pandas as pd

from .theme import to_float


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value))


def query_href(**params: Any) -> str:
    """Build an in-app link from query parameters.

    Values are URL-encoded before being HTML-escaped. html.escape alone is not
    enough: it turns "&" into "&amp;" for the attribute but leaves it a
    parameter separator for the browser, so an industry named
    "Metals & Mining" would arrive truncated at the ampersand and match nothing.
    """
    query = "&".join(f"{k}={quote(str(v), safe='')}" for k, v in params.items() if v is not None)
    return html.escape(f"?{query}", quote=True)


def stock_href(symbol: Any) -> str:
    """Link into the Stock view for a symbol."""
    return query_href(view="Stock", symbol=symbol)


# --- small parts ------------------------------------------------------------


def dot(color: str, size: int = 8) -> str:
    return f'<span class="ws-dot" style="width:{size}px;height:{size}px;background:{color}"></span>'


def signed(text: str, value: Any) -> str:
    """A figure coloured by its sign. The sign is in the text too, never in colour alone."""
    value = to_float(value)
    tone = "" if not math.isfinite(value) or not re.search("[1-9]", str(text)) else (" up" if value > 0 else " down")
    return f'<span class="num{tone}">{esc(text)}</span>'


def symbol_cell(symbol: Any, company: Any = None, linked: bool = True) -> str:
    """Symbol over company name, linking to the stock's page. `linked`: whether it has one."""
    name = "" if company is None or str(company) == "nan" else str(company)
    name_html = f'<span class="co" title="{esc(name)}">{esc(name)}</span>' if name else ""
    inner = f'<span class="sym">{esc(symbol)}</span>{name_html}'
    return f'<a class="ws-name" target="_self" href="{stock_href(symbol)}">{inner}</a>' if linked else f'<span class="ws-name">{inner}</span>'


# --- cards and shelves ------------------------------------------------------


def calendar_table(grid: pd.DataFrame, label: str) -> str:
    """Years down, months across, each cell tinted by its sign and size. The figure carries its sign too."""
    top = max(float(grid.iloc[:, :12].abs().max().max() or 0), 1.0)

    def cell(value: Any, whole: bool) -> str:
        value = to_float(value)
        if not math.isfinite(value):
            return "<td></td>"
        share = 0 if whole else round(6 + 26 * min(abs(value) / top, 1))
        tint = f"color-mix(in srgb,var({'--up' if value > 0 else '--down'}) {share}%,#fff)" if share and value else "none"
        text = f"{value:+.1f}"
        return f'<td style="background:{tint}">{f"<b>{text}</b>" if whole else text}</td>'

    head = "".join(f'<th scope="col">{esc(c)}</th>' for c in grid.columns)
    body = "".join(f'<tr><th scope="row">{esc(year)}</th>' + "".join(cell(v, i == 12) for i, v in enumerate(row)) + "</tr>"
                   for year, row in zip(grid.index, grid.to_numpy()))
    return (f'<div class="ws-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table class="ws-cal"><thead><tr><th scope="col">%</th>{head}</tr></thead>'
            f"<tbody>{body}</tbody></table></div>")


def section_title(title: str, link: str = "", href: str = "") -> str:
    link_html = f'<a class="ws-more" target="_self" href="{href}">{esc(link)}</a>' if link else ""
    return f'<div class="ws-h2-row"><h2 class="ws-h2">{esc(title)}</h2>{link_html}</div>'


def stat_card(label: str, value: str, suffix: str = "", note: str = "", tone: str = "", swatch: str = "") -> str:
    """One headline figure. ``tone`` is "up", "down" or ""; ``swatch`` ties it to a chart line."""
    suffix_html = f"<small>{esc(suffix)}</small>" if suffix else ""
    note_html = f'<div class="ws-stat-note">{esc(note)}</div>' if note else ""
    return (
        f'<div><div class="ws-stat-label">{dot(swatch) if swatch else ""}{esc(label)}</div>'
        f'<div class="ws-stat-value {tone}">{esc(value)}{suffix_html}</div>{note_html}</div>'
    )


def stat_row(cards: Iterable[str]) -> str:
    return f'<div class="ws-stat-row">{"".join(cards)}</div>'


def fact_grid(items: Iterable[tuple[str, str]]) -> str:
    """Compact label / value pairs in columns. Values are ready HTML."""
    return '<div class="ws-facts">' + "".join(
        f"<div><span>{esc(label)}</span><span class=\"num\">{value}</span></div>" for label, value in items
    ) + "</div>"


def met_count(items: Sequence[tuple[str, bool | None]]) -> tuple[int, int]:
    """How many conditions are met, and how many cannot be told yet."""
    answers = [passed for _, passed in items]
    return answers.count(True), answers.count(None)


def tag(text: str) -> str:
    """A small dark label beside a name, for the one that matters most."""
    return f'<span class="ws-state ws-tag">{esc(text)}</span>'


def missing_notice(title: str, detail: str) -> str:
    """Explicit unavailability. Never a zero, never a placeholder number."""
    return f'<div class="ws-missing"><b>{esc(title)}</b><br>{esc(detail)}</div>'


# --- the table --------------------------------------------------------------


def table(columns: Sequence[tuple[str, bool]], rows: Iterable[Sequence[str] | str], label: str,
          hide: Sequence[int] = (), help: Sequence[str] = (), active: int | None = None) -> str:
    """The one table on the site. Columns are (title, right-aligned); cells are ready HTML.

    The first cell of a row is its header and stays put when the table scrolls
    sideways. ``hide`` lists the columns left out on a phone. A row that is only a
    string is a small heading over the rows after it.
    """
    def attrs(i: int, extra: str = "") -> str:
        names = " ".join(filter(None, ["right" if columns[i][1] else "", "col-hide-sm" if i in hide else "", extra]))
        return f' class="{names}"' if names else ""

    head = "".join(
        f'<th scope="col"{attrs(i, "active" if i == active else "")}'
        + (f' title="{esc(help[i])}"' if len(help) > i and help[i] else "") + f">{esc(title)}</th>"
        for i, (title, _) in enumerate(columns)
    )
    body = "".join(
        f'<tr class="ws-group"><th scope="rowgroup" colspan="{len(columns)}">{esc(row)}</th></tr>' if isinstance(row, str) else "<tr>" + "".join(
            f'<th scope="row"{attrs(i)}>{cell}</th>' if i == 0 else f"<td{attrs(i)}>{cell}</td>" for i, cell in enumerate(row)
        ) + "</tr>"
        for row in rows
    )
    return (
        f'<div class="ws-scroll" tabindex="0" role="region" aria-label="{esc(label)}"><table class="ws-table">'
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )
