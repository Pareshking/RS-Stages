"""Records that the full expert audit (docs/EXPERT_AUDIT.md) covered the formula files as they are now.

    python scripts/record_audit.py 2026-12-28       # the session whose data was audited
"""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.data_checks import AUDITED, FORMULAS, ROOT, digest  # noqa: E402

files = {f: digest((ROOT / f).read_text(encoding="utf-8")) for f in FORMULAS}
(ROOT / AUDITED).write_text(json.dumps({"session": f"{pd.Timestamp(sys.argv[1]):%Y-%m-%d}", "files": files}, indent=1) + "\n", encoding="utf-8")
