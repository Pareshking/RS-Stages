"""What the site's pages are given to show.

The browser draws every page except the full record (`rs_stages/ui/site.js`), so a test reads what Python hands over:
the day's data, which is the same on every page, and the open page with its notices and its stock.
"""
import json
import pathlib
import re

SITE_JS = (pathlib.Path(__file__).resolve().parents[1] / "rs_stages" / "ui" / "site.js").read_text("utf-8")


def _given(at) -> dict[str, dict]:
    return {e.proto.component_name: json.loads(e.proto.json) for e in at.get("bidi_component")}


def store(at) -> dict:
    """The day's data. `rows` is added: one dict per stock."""
    data = _given(at)["surge_store"]["data"]
    return data | {"rows": [dict(zip(data["columns"], r)) for r in data["S"]]}


def page(at) -> dict:
    """The open page: `route`, `notes` and, on a stock's page, `detail`."""
    return _given(at)["surge_site"]


def texts(value) -> list[str]:
    """Every string inside nested lists and dicts."""
    if isinstance(value, str):
        return [value]
    return [t for v in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()) for t in texts(v)]


def words(at) -> str:
    """Everything a visitor of this address can read, except the fixed words of `site.js`. The full record has its own text only."""
    own = [m.value for m in at.markdown]
    return " ".join(own if page(at)["route"]["page"] == "record" else own + texts(page(at)) + texts(store(at)))


def fixed_words() -> list[str]:
    """The pieces of text written in `site.js`, between its tags and expressions."""
    source = "\n".join(line for line in SITE_JS.split("\n") if not line.lstrip().startswith("//"))
    return [t for t in (p.strip() for p in re.split(r"<[^<>]*>|[`{}<>]|(?<!\w)'|'(?!\w)|\"", source)) if re.search(r"[A-Za-z]{2}", t)]
