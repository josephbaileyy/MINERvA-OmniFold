#!/usr/bin/env python3
"""Draw v1's committed figure sets with fd_g_figures.py from before --without-f0b and from after it, on this machine.

    python3 -B figures_without_f0b_proof.py --old DIR --s1-npz F --cresp-npz F --work NEWDIR

DIR holds the earlier code (nd-unfolding/ and publication/release/figs/). For each set:
  off   old and new code, with F0b's readout: the PDFs' bytes are equal, and so are the sidecars but fd_g_figures.py's
        sha256, the commit fields and argv[0].
  on    new code with --without-f0b: the same PDFs and the same plotted model, and the sidecar gives the reason.
  the independent checker passes on each; the old checker passes on the new code's figures with F0b.
  a wrong block, and an S1 product with one changed variance: the new code stops at control S and writes nothing.
Exit 0 when all hold."""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[4]
FD = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
sys.path.insert(0, str(REPO / "nd-unfolding"))
import fd_vf_addition as V  # noqa: E402
import fd_cpl_addition as A  # noqa: E402

BOOT = ("import json, sys\nnd, pins, preds, argv = sys.argv[1], *map(json.loads, sys.argv[2:5])\nsys.path.insert(0, nd)\n"
        "import fd_g_figures as T\nsys.argv = [T.__file__, *argv]\nsys.exit(T.run(T.build_args(argv), pins=pins, predictions=preds))")
WHY = "proof: this set's F0b readout exists and is left out on purpose"
FILES = {"g_readout": "fd_g_readout.json", "g_diag_readout": "fd_g_diag_readout.json",
         "g_followup_readout": "fd_g_followup_readout.json", "g_sens2_readout": "fd_g_sens2_readout.json"}


def main() -> int:
    ap = argparse.ArgumentParser()
    for k in ("--old", "--s1-npz", "--cresp-npz", "--work"):
        ap.add_argument(k, type=Path, required=True)
    a = ap.parse_args()
    a.work.mkdir()
    chdefs = json.loads((REPO / V.CHDEFS_SPEC).read_text())
    cpl, vf = FD / "with-cpl", FD / "with-vf"
    sets = {  # name: (readouts, F0b's readout, block file, block name, chdefs)
        "C_resp": (FD / "readout", FD / "readout", a.cresp_npz, "C_resp", False),
        "with C_PL5D": (cpl / "readout", cpl / "readout", cpl / "block/cpl_block.npz", A.NAME, False),
        "with C_PL5D, chdefs": (FD / "gencmp-e/rerun1/chain/chdefs/with/readout", cpl / "readout", cpl / "block/cpl_block.npz",
                                A.NAME, True),
        "with C_PL5D and V_F, chdefs": (vf / "readout/vf-with-E", vf / "readout/vf-with-S", vf / "block/vf_block.npz",
                                        V.BLOCKS[V.SIDE_KEY["with"]], True)}
    bad, n = [], 0

    def ok(what, good, detail=""):
        nonlocal n
        n += 1
        print(f"{'ok  ' if good else 'FAIL'} {what}{'' if good else ': ' + str(detail)[-600:]}", flush=True)
        bad.extend([] if good else [what])

    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    for i, (name, (rd, f0b, block, bname, ch)) in enumerate(sets.items()):
        paths = {**{k: rd / f for k, f in FILES.items()}, "definition": A.Paths(REPO, Path("/pscratch"), a.work).definition}
        pins = {k: A.sha256(p) for k, p in {**paths, "f0b_readout": f0b / "fd_f0b_readout.json"}.items()}
        common = [x for k, p in paths.items() for x in ("--" + k.replace("_", "-"), str(p))]
        pset = ["--prediction-set", "gencmp-chdefs"] if ch else []
        withf = ["--f0b-readout", str(f0b / "fd_f0b_readout.json")]
        without = ["--without-f0b", WHY, "--s1-npz", str(a.s1_npz), "--extra-block-npz", str(block)]

        def draw(code, tag, extra):
            cwd = a.work / f"{i}-{tag}"
            cwd.mkdir()
            argv = [*common, *extra, *pset, "--figures", "ratio", "modes", "sens", "--reported-block-name", bname, "--out-dir", "out"]
            r = subprocess.run([sys.executable, "-I", "-B", "-c", BOOT, str(code / "nd-unfolding"), json.dumps(pins),
                                json.dumps(chdefs if ch else None), json.dumps(argv)], cwd=cwd, env=env, capture_output=True, text=True)
            return r, cwd / "out"

        def check(code, extra, out):
            return subprocess.run([sys.executable, "-I", "-B", str(code / "nd-unfolding/fd_g_figures_check.py"), *common, *extra,
                                   *pset, "--figures-dir", str(out)], env=env, capture_output=True, text=True)

        runs = {"old": draw(a.old, "old", withf), "new": draw(REPO, "new", withf), "on": draw(REPO, "on", without)}
        for tag, (r, _) in runs.items():
            ok(f"{name}: {tag} draws", r.returncode == 0, r.stdout + r.stderr)
        if any(r.returncode for r, _ in runs.values()):
            continue
        for stem in A.FIG_NAMES:
            pdf = {t: (o / f"{stem}.pdf").read_bytes() for t, (_, o) in runs.items()}
            side = {t: json.loads((o / f"{stem}.json").read_text()) for t, (_, o) in runs.items()}
            ok(f"{name}: {stem}.pdf has the same bytes three times", pdf["old"] == pdf["new"] == pdf["on"])
            ok(f"{name}: {stem} plots the same model without F0b", side["old"]["plotted"] == side["on"]["plotted"])
            opt = side["on"]["options"].get("without_f0b", {})
            ok(f"{name}: {stem} without F0b says why", opt.get("reason") == WHY and "f0b_readout" not in side["on"]["inputs_sha256"])
            for t in ("old", "new"):
                s = side[t]
                s["argv"], code = s["argv"][1:], s["code"]
                ran = code["sha256"].pop("fd_g_figures.py")
                ok(f"{name}: {stem} {t} ran its own code", ran == A.sha256((a.old if t == "old" else REPO) / "nd-unfolding/fd_g_figures.py"))
                code.pop("commit"), code.pop("clean")
            ok(f"{name}: {stem}.json is equal but the code's sha256, commit and argv[0]", side["old"] == side["new"])
        for what, r in (("new checker, with F0b", check(REPO, withf, runs["new"][1])),
                        ("old checker, with F0b", check(a.old, withf, runs["new"][1])),
                        ("new checker, without F0b", check(REPO, without, runs["on"][1]))):
            ok(f"{name}: {what}", r.returncode == 0 and "0 failed, 3 sidecars" in r.stdout, r.stdout + r.stderr)
        other = vf / "block/vf_block.npz" if block.name == "cpl_block.npz" else cpl / "block/cpl_block.npz"
        near = a.work / f"{i}-s1.npz"
        with np.load(a.s1_npz, allow_pickle=False) as z:
            arrays = {k: z[k] for k in z.files}
        arrays["C_total"][7, 7] *= 1 + 1e-9
        np.savez(near, **arrays)
        for what, extra in (("another block", [*without[:-1], str(other)]), ("a changed S1 product", [*without[:3], str(near), *without[4:]])):
            r, out = draw(REPO, what.replace(" ", "-"), extra)
            ok(f"{name}: {what} stops at control S", r.returncode == 1 and "FAIL control S" in r.stdout + r.stderr and not out.exists(),
               r.stdout + r.stderr)
    print(f"{n} checks, {len(bad)} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
