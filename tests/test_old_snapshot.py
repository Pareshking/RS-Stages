"""Between merging v2.4 and the next audit the site reads a snapshot from the old formulas."""
from pathlib import Path

import pandas as pd

from rs_stages.ui import loaders

ROOT = Path(__file__).resolve().parents[1]


def _snapshot(tmp_path, monkeypatch, columns) -> loaders.Snapshot:
    frame = pd.read_csv(ROOT / "data" / "latest_research.csv").drop(
        columns=list(loaders.V24_FIELDS), errors="ignore"
    )
    path = tmp_path / "latest_research.csv"
    frame.assign(Action="SELL", Action_Reason="stored", **columns).to_csv(path, index=False)
    monkeypatch.setattr(loaders, "RESEARCH_PATH", path)
    return loaders.load_snapshot()


def test_an_old_snapshot_keeps_its_own_labels_and_says_so(tmp_path, monkeypatch):
    snap = _snapshot(tmp_path, monkeypatch, {})
    assert "v24_fields" in snap.missing
    assert set(snap.research["Action"]) == {"SELL"}


def test_a_corrected_snapshot_is_relabelled_and_carries_no_notice(tmp_path, monkeypatch):
    snap = _snapshot(tmp_path, monkeypatch, {"Breakout_Pivot": 1.0, "In_Buy_Range": False})
    assert "v24_fields" not in snap.missing
    assert len(set(snap.research["Action"])) > 1
