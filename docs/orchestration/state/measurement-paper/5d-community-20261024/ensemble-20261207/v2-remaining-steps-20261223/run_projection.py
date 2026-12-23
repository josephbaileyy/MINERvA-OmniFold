#!/usr/bin/env python3
"""Part 3 alone, on the REAL files, in a new closed folder: the projection, its check, the comparisons, their check and the figure.

    run_projection.py --inflation NPZ SHA --go PATH_ON_MAIN

It reads the outputs of parts 1 and 2 from the first closed folder and changes nothing there. After the figure it compares the new ``measure`` with the
stopped run's (compare_measures.py): only the shares may differ. It prints names, exit codes, times and sha256, and no value.
The folder is three levels above the assembly's inputs file, like the first (run_added.py). Start it with run_added.ONE set, from a clean worktree."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_added as ra  # noqa: E402
from added_steps import Steps, sha  # noqa: E402

D, OLD = Path("/home/agent/ens-build-closed-2"), Path("/home/agent/ens-build-closed")
BEFORE = {"cresp-inputs.json.txt": "91ca6829dc60c70b7ea5d7b0a6eade40b4713886ee5b43398062446d5e6aa827",
          "cresp/cresp.npz": "aff31b77096f9e88870fa5dbfc303c9b7da4f3b01270112c0709d465580737e0",
          "cresp/run.json": "6c898616d391f4df15c46dc5b9a47804121f7ab468454f61b11a176108e6aa44",
          "periods-inputs.json.txt": "275baf45d122e34993d57f0a4b5701c9be551c153a319cb873f7e9a94ae636c3",
          "run-periods.json": "9d468ca31026af138d90a4ed73ffb5711e7c53d17df7d5b7420f52044476199c"}
MEASURE = "docs/orchestration/state/v2-5d-20261222/projection/projection"
REPLAY = ra.E + "v2-projection-20261222/run-139-3/replay.json.txt"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--inflation", nargs=2, required=True)
    ap.add_argument("--go", required=True)
    a = ap.parse_args()
    os.umask(0o077)
    if any(os.environ.get(k) != v for k, v in ra.ONE.items()):
        raise SystemExit("STOP: set " + " ".join(f"{k}={v}" for k, v in ra.ONE.items()))
    for f, want in ((ra.A / "assembly.npz", ra.NPZ), (ra.A / "inputs.json.txt", ra.INP), *((OLD / "runs" / k, v) for k, v in BEFORE.items())):
        if sha(f) != want:
            raise SystemExit(f"STOP: {f} is not the accepted one")
    ra.sub("git", "-C", ra.W, "fetch", "-q", "origin", "main")
    main_now = ra.sub("git", "-C", ra.W, "rev-parse", "origin/main")
    if ra.sub("git", "-C", ra.W, "status", "--porcelain") or ra.sub("git", "-C", ra.W, "rev-parse", "HEAD") != main_now:
        raise SystemExit("STOP: the worktree isn't clean at the newest main")
    given = {}
    for k, p in (("go", a.go), ("replay", REPLAY)):
        r = subprocess.run(["git", "-C", str(ra.W), "show", f"{main_now}:{p}"], capture_output=True)
        if r.returncode:
            raise SystemExit(f"STOP: {p} is not on main")
        given[k] = r.stdout
    if "V2-PROJ FIRST NUMBER GO" not in [x.strip() for x in given["go"].decode().splitlines()]:
        raise SystemExit(f"STOP: {a.go} on main has no line V2-PROJ FIRST NUMBER GO")

    print(ra.sub(sys.executable, "-I", "-B", ra.W / "nd-unfolding/v2_closed.py", "make", D, main_now, "--source", ra.W, "--sparse", HERE / "sparse.txt"))
    st = Steps(D)
    v, was = str(st.v2.relative_to(st.repo)), OLD / "runs"
    go = st.place(f"{v}/GO.md", given["go"], "the line of the director, from main")
    rep = st.place(f"{v}/replay.json.txt", given["replay"], "the replay record, from main")
    inp = st.place("docs/v2-assembly-inputs.json.txt", (ra.A / "inputs.json.txt").read_bytes(), "inputs file of the assembly")
    out = st.v2 / "inputs.json.txt"
    ra.maker("mk_projection_inputs.py", "--repo", st.repo, "--out", out, "--go", go, "--replay", rep, "--assembly-inputs", inp, "--assembly", ra.A / "assembly.npz", ra.NPZ,
             "--cresp-inputs", was / "cresp-inputs.json.txt", "--cresp", was / "cresp", "--periods-inputs", was / "periods-inputs.json.txt",
             "--periods-readout", was / "run-periods.json", BEFORE["run-periods.json"], "--inflation", *a.inflation)
    st.projection(out)
    r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "compare_measures.py"), str(OLD / "repo" / MEASURE), str(D / "repo" / MEASURE)], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode:
        raise SystemExit(f"STOP compare_measures ended with {r.returncode}")
    print("PART 3 DONE. The figure is looked at only after V2-OPEN")
    return 0


if __name__ == "__main__":
    sys.exit(main())
