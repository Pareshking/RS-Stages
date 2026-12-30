"""Has the site updated before 5 AM IST: waits for the session's prices, starts the three updates, sees that each one published, and
checks the data (scripts/data_checks.py).

GitHub starts scheduled runs hours late, by an amount that changes daily, but starts a run asked for by another run at once. So
.github/workflows/nightly.yml is scheduled for the evening, long before the prices are due, and this script does the waiting.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from rs_stages import climb, live_test, prices  # noqa: E402
from scripts import data_checks  # noqa: E402

DAY = pd.Timedelta(days=1)
CLOSED = 16                             # by this hour in India the day's session is over
GIVE_UP = pd.Timedelta(hours=4)         # after midnight in India; no prices by then usually means a market holiday
LONGEST_WAIT = pd.Timedelta(hours=5)    # GitHub stops a job after 6 hours; the next scheduled run takes over
PUBLISH_WAIT = pd.Timedelta(minutes=30)
UPDATES = {                             # workflow: the file on main whose newest date shows it has run
    "real_data_audit.yml": ("data/latest_research.csv", "Date"),
    "live_test.yml": (f"{live_test.ROOT.name}/track.csv", "date"),
    "climb.yml": (f"{climb.ROOT.name}/track.csv", "date"),
}


def now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None)


def session(at: pd.Timestamp) -> pd.Timestamp:
    """The newest weekday whose session is over at this time in India."""
    day = at.normalize() - (0 if at.hour >= CLOSED else 1) * DAY
    return day - max(day.weekday() - 4, 0) * DAY


def ready() -> pd.Timestamp:
    """The newest session with both the stocks' closes and the index's."""
    return min(pd.Timestamp(json.load(prices.fetch(prices.REPORT))["last_session"]), prices.index_close().index[-1])


def decide(at: pd.Timestamp, want: pd.Timestamp, newest: pd.Timestamp) -> str:
    """'go', 'wait', or 'stop waiting' for the session `want` when prices reach `newest`."""
    midnight = want + DAY
    if at >= midnight and newest >= want:       # before midnight the updates would leave the session out
        return "go"
    return "stop waiting" if at >= midnight + GIVE_UP else "wait"


def published() -> dict[str, pd.Timestamp | None]:
    """The newest date each update has put on main."""
    subprocess.run(["git", "fetch", "--quiet", "--depth=1", "origin", "main"], check=True)
    out = {}
    for workflow, (path, column) in UPDATES.items():
        shown = subprocess.run(["git", "show", f"FETCH_HEAD:{path}"], capture_output=True, text=True)
        out[workflow] = pd.to_datetime(pd.read_csv(io.StringIO(shown.stdout), usecols=[column])[column]).max() if shown.returncode == 0 else None
    return out


def behind(have: dict[str, pd.Timestamp | None], newest: pd.Timestamp) -> list[str]:
    """The updates that have not published `newest`. The live test does not go past its last day."""
    due = {w: min(newest, live_test.END) if w == "live_test.yml" else newest for w in UPDATES}
    first = {"live_test.yml": live_test.ENTRY, "climb.yml": climb.START}           # before that day there is nothing to record
    return [w for w in UPDATES if newest >= first.get(w, newest) and (have[w] is None or have[w] < due[w])]


def main() -> None:
    began = now()
    want = session(began)
    print(f"Waiting for {want.date()}.", flush=True)
    if not behind(published(), want):
        print("Already published.")
        return data_checks.main()
    while True:
        try:
            newest = ready()
        except (OSError, ValueError, KeyError) as problem:
            print(f"Could not read the price source: {problem}", flush=True)
            newest = pd.Timestamp.min
        step = decide(now(), want, newest)
        if step != "wait":
            break
        if now() - began > LONGEST_WAIT:
            print("Waited as long as one job may. The next run takes over.")
            return
        time.sleep(300)
    if newest == pd.Timestamp.min:
        raise SystemExit("The price source could not be read.")
    if step == "stop waiting":
        print(f"No prices for {want.date()}; the newest are for {newest.date()}. Normal on a market holiday.", flush=True)

    late = behind(published(), newest)
    for workflow in late:
        print(f"Starting {workflow} for {newest.date()}.", flush=True)
        subprocess.run(["gh", "workflow", "run", workflow, "--ref", "main"], check=True)
    started = now()
    while late:
        if now() - started > PUBLISH_WAIT:
            raise SystemExit(f"Not published for {newest.date()}: {', '.join(late)}.")
        time.sleep(30)
        late = behind(published(), newest)
    print(f"Everything is published up to {newest.date()}, at {now():%H:%M} IST.", flush=True)
    data_checks.main(tries=5)


if __name__ == "__main__":
    main()
