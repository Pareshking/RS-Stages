"""The nightly run waits for the right session and starts only the updates that are behind."""
import re
from pathlib import Path

import pandas as pd
import pytest

from rs_stages import live_test
from scripts import nightly

T = pd.Timestamp
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("at, day", [
    ("2026-12-28 20:07", "2026-12-28"),     # Monday evening
    ("2026-12-29 02:30", "2026-12-28"),     # the same run, started late
    ("2026-12-29 11:00", "2026-12-28"),     # Tuesday's session is still open
    ("2026-12-26 01:00", "2026-12-25"),     # Friday's run after midnight
    ("2026-12-27 18:00", "2026-12-25"),     # started by hand on a Sunday
    ("2026-12-28 09:00", "2026-12-25"),     # Monday morning
])
def test_the_session_waited_for(at, day):
    assert nightly.session(T(at)) == T(day)


@pytest.mark.parametrize("at, newest, step", [
    ("2026-12-28 23:55", "2026-12-28", "wait"),             # prices are in, but the updates only count yesterday's session
    ("2026-12-29 00:01", "2026-12-28", "go"),
    ("2026-12-29 02:00", "2026-12-24", "wait"),
    ("2026-12-29 04:00", "2026-12-24", "stop waiting"),     # a holiday
    ("2026-12-29 12:00", "2026-12-28", "go"),               # a very late start still updates
])
def test_when_to_start(at, newest, step):
    assert nightly.decide(T(at), T("2026-12-28"), T(newest)) == step


def test_only_updates_that_are_behind_are_started():
    new, old = T("2027-01-05"), T("2027-01-04")
    assert nightly.behind({"real_data_audit.yml": new, "live_test.yml": None, "climb.yml": old}, new) == ["live_test.yml", "climb.yml"]
    assert nightly.behind(dict.fromkeys(nightly.UPDATES, new), new) == []


def test_the_portfolios_are_not_waited_for_before_they_start():
    have = {"real_data_audit.yml": T("2026-12-29"), "live_test.yml": None, "climb.yml": None}
    assert nightly.behind(have, T("2026-12-29")) == []
    assert nightly.behind(have, T("2026-12-30")) == ["real_data_audit.yml", "climb.yml"]           # the first lists
    assert nightly.behind(have, T("2026-12-31")) == list(nightly.UPDATES)                          # the first purchase


def test_the_finished_live_test_is_not_waited_for():
    later = live_test.END + pd.Timedelta(days=10)
    have = dict.fromkeys(nightly.UPDATES, later) | {"live_test.yml": live_test.END}
    assert nightly.behind(have, later) == []


def test_the_updates_can_be_started_by_another_run():
    for name in nightly.UPDATES:
        assert "workflow_dispatch:" in (ROOT / ".github" / "workflows" / name).read_text()


def test_a_run_ends_before_github_stops_it():
    text = (ROOT / ".github" / "workflows" / "nightly.yml").read_text()
    limit = pd.Timedelta(minutes=int(re.search(r"timeout-minutes: (\d+)", text)[1]))
    assert nightly.LONGEST_WAIT + nightly.PUBLISH_WAIT + pd.Timedelta(minutes=15) < limit <= pd.Timedelta(hours=6)
