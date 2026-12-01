# nd-unfolding/pet/source_audit_runs

This directory held the 2026-09-10 typed-descriptor source-audit runs (`20260910/`, `20260910-repaired/` and
`20260910-repaired-preservation/`). It left `main` on 2026-12-01 under Lane A, round 4 (family A4c,
[`DECISION-20261201-lane-a4-compaction.md`](../../../docs/orchestration/DECISION-20261201-lane-a4-compaction.md)). The files were
removed unchanged and are preserved at the evidence tag `evidence/lane-a4-2026-12-01-6717315f`. The exact paths are in
[`docs/POST_PUBLICATION_REORG_A4_PATHS.txt`](../../../docs/POST_PUBLICATION_REORG_A4_PATHS.txt).

    git show evidence/lane-a4-2026-12-01-6717315f:nd-unfolding/pet/source_audit_runs/<path>

The dated `SOURCE_AUDIT_*.md` records in `nd-unfolding/pet/` cite these runs and keep their bytes.
`../direct_token_comparison/reproduce_evidence.py` reads `20260910-repaired/` with `git show` at a pinned commit, not
from this directory.
