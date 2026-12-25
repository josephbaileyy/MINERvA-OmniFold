#!/usr/bin/env python3
"""Runs make_values_projection.py --claims with version 2's data product and Stage G readout.

    python3 -B run_claims.py REPO DP_PATH DP_SHA256 G_PATH G_SHA256        (paths from the repository root, full sha256)

--claims takes those two from make_values_fived16.READOUTS, which stays on version 1 until all of its pins move together. This gives them for
one run, in memory; no approved file is changed. Both must be committed at HEAD with these bytes. It changes no rule and words nothing."""
import hashlib
import re
import subprocess
import sys
from pathlib import Path


def committed(repo: Path, path: str, sha: str) -> tuple[str, str]:
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        sys.exit(f"{path}: give the full sha256")
    raw = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", f"HEAD:{path}"], capture_output=True)
    if raw.returncode or hashlib.sha256(raw.stdout).hexdigest() != sha:
        sys.exit(f"{path}: not committed at HEAD with sha256 {sha}")
    return path, sha


def main(argv: list[str]) -> int:
    if len(argv) != 5:
        print(__doc__)
        return 2
    repo = Path(argv[0]).resolve()
    own = {"dp": committed(repo, *argv[1:3]), "g": committed(repo, *argv[3:5])}
    sys.path.insert(0, str(repo / "docs/analysis-note"))
    import make_values_fived16 as mvf
    import make_values_projection as mvp
    if not mvp.PINS:
        sys.exit("no readout is pinned")
    for path, sha in mvp.PINS.values():
        committed(repo, path, sha)
    mvf.ROOT = repo
    mvf.READOUTS.update(own)
    return mvp.main(["--claims"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
