# RS-Stages

- Read `MEMORY.md` first: the project's standing instructions.
- **Changed a formula file** (`FORMULAS` in `scripts/data_checks.py`)? After the merge and the night's data, run the full expert audit in
  `docs/EXPERT_AUDIT.md` without being asked, then record it. The nightly update fails until that is done.
- `scripts/data_checks.py` checks the published data; the nightly update runs it. A new kind of data fault gets a new check there.
