"""Every file that the one run reads outside the reruns, at its sum, before the run is started. Prints names and counts, never a value.

    python3 preflight.py <nd-unfolding of the run's checkout> <s1-assembly> <inputs139> <central139>

A sparse checkout is clean for git even when files are missing, so the run could stop on one after it has used up its one start.
The sums are the program's own. The files that the closed lists name are tried by try_terms.py, in the same checkout."""
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import v2_muon_joint_run as N  # noqa: E402

R, H, v = N.R, N.H, N.v
want = {v.REPO / path: sha for path, sha in (*R.PINS.values(), *N.PINS.values(), (v.STATS, v.STATS_SHA256))}
want |= {v.REPO / path: sha for path, sha, _ in R.VERDICTS.values()}
want |= {Path(sys.argv[2]): R.S1_ASSEMBLY, Path(sys.argv[3]): N.INPUTS139, Path(sys.argv[4]): N.P.CENTRAL_UNION}
bad = []
for path, sha in want.items():
    if not path.is_file():
        bad.append(f"missing: {path.name}")
    elif R.sha(path.read_bytes()) != sha:
        bad.append(f"another sum: {path.name}")
more = 0
if not bad:                                                    # these two need files that were just checked
    files = R.Files()
    try:
        rows = {r["file_name"]: r for r in R.rows_of(files.repo("f2d_inputs")) if r["ensemble"] == "laterals"}
        for b in v.s1.LATERAL_BANDS:
            for i in (0, 1):
                r = rows[f"lat_{b}_{i}_b-_j-.npz"]
                files.raw(v.REPO / r["location"].removeprefix("repo:"), r["sha256"], r["location"])
                more += 1
        H.committed_list(files)
        more += 1
    except (N.Stop, KeyError, OSError) as e:
        bad.append(str(e) if isinstance(e, N.Stop) else f"{type(e).__name__}: {e}"[:120])
for x in bad:
    print("NOT READY", x)
if not bad:
    print(f"{len(want) + more} files at their sums")
sys.exit(1 if bad else 0)
