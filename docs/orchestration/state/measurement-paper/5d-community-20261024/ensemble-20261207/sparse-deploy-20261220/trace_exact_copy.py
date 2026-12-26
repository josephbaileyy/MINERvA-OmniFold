#!/usr/bin/env python3
"""Run the F0 re-validation's code in a real exact copy (make_exact_copy.py) under strace, and list what it looks for there.

    python3 -B trace_exact_copy.py [--without <copy>:<path>]     commit first; needs strace and a python with numpy

It builds the copy as login_f.sh does (wrapper and four producers, the committed patterns) at HEAD and runs, inside it:
  - each writer's load_modules on its own producer copy, which scans and imports what the member imports;
  - the table step's producer modules and its reporting grid;
  - the login's two table checks and the driver's preflight on the two modes' tables (they stop at the inputs on pscratch);
  - test_ensemble_data.py's DataTests: whole attempts of the data writer, compared with a reference, on made-up data. (Its two
    other classes test the reference-free mode and the 139.57 receipts, which these two modes don't use. They need a clone
    with git objects of its own, and this copy borrows them.)
ROOT, lightgbm, xgboost and tensorflow are empty stand-ins, so nothing is unfolded.

FAIL if a program looked for a path that git holds at that copy's commit and that is not in the copy, or if a step did not
end as expected; the names are printed. --without takes one file out of the copy first: that must be found.
Traced is the program itself, not the git commands it starts (git looks at every tracked file of its index, copied or not).
What it doesn't show: the steps after the inputs are read, which need pscratch. For those, make_exact_copy.py's list follows
the imports, and the re-validation package's VERDICTS.tsv has every place where the code tolerates a missing file."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_exact_copy as mx  # noqa: E402
import sparse_deploy as sd  # noqa: E402

STUBS = ("ROOT", "lightgbm", "xgboost", "tensorflow")
#: CLOCK_REALTIME_COARSE, the clock Linux stamps files with. test_ensemble_data.py writes a file right after it reads the time,
#: and the file's time was seen up to 0.6 ms earlier than time.time_ns(); then C-FRESH refuses it. With this clock it can't be.
COARSE = 5
#: folders that are copied in part, and what the code looks for when it lists them: every such file is there
LISTED = {"nd-unfolding": "*.py", "2d-unfolding": "*.py"}
CALL = re.compile(r'^(\w+)\((?:AT_FDCWD(?:<[^>]*>)?, )?"([^"]*)"(.*)$')
WRITERS = {"m5": ("ens_s5p_nullexp", "s5p_nullexp"), "m6": ("ens_s5n_pseudo", "s5n_pseudo"), "m7": ("ens_pvl_unfold", "pvl_unfold"),
           "m4e": ("ens_s5p_nullexp", "s5p_nullexp")}
LOAD = """import sys
from pathlib import Path
sys.path[:0] = [{stub!r}, {ens!r}]
import {wrapper} as w
mods = w.load_modules(Path({prod!r}))
assert "{writer}" in sys.modules and sys.modules["{writer}"].__file__.startswith({prod!r}), "not the producer's"
print("loaded", len([m for m in sys.modules.values() if (getattr(m, "__file__", None) or "").startswith({prod!r})]))"""
TABLE = """import sys
sys.path[:0] = [{stub!r}, {ens!r}]
import numpy as np
import ensemble_data as d
sys.path[:0] = [{prod!r} + "/nd-unfolding", {prod!r} + "/2d-unfolding"]
import s5p_numerics, s5e_trace, s5c_unfold, s5p_stage1_inspect as s1, xsec_nd
vol, fm = d.reporting_grid([np.asarray(s1.FINE[a], float) for a in s1.AXES])
print("grid", len(vol))"""


def exact(d: Path, pats: list[str]) -> None:
    env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **sd.GIT_ENV}
    subprocess.run(["git", "-C", str(d), "sparse-checkout", "set", "--no-cone", "--no-sparse-index", "--stdin"],
                   input="".join(p + "\n" for p in pats), text=True, check=True, env=env, capture_output=True)


class ExactDeploy(sd.Deploy):
    set_cone = staticmethod(lambda where, dirs, sparse_index=False: exact(where, dirs))


def copy(rev: str) -> tuple[sd.Deploy, dict[str, Path]]:
    """(the deploy, {copy: its folder}), built as login_f.sh builds it in smoke-r and submit-r."""
    pats: dict[str, list[str]] = {}
    for row in sd.show(rev, mx.PATTERNS).splitlines():
        c, p = row.split("\t")
        pats.setdefault(c, []).append(p)
    with mock.patch.object(sd, "cone", lambda _rev, _name: pats["wrapper"]):
        d = ExactDeploy(rev, "final-wrapper")
    return d, {"wrapper": d.w, **{c: d.add_producer(c, p) for c, p in pats.items() if c != "wrapper"}}


def missed(trace: str, cwd: Path, roots: dict[str, Path], rev: str) -> tuple[set[str], set[str]]:
    """({copy:path} looked for, absent, but held by git at that commit; {copy:folder} opened though copied only in part)."""
    absent: dict[str, set[str]] = {}
    listed: dict[str, set[str]] = {}
    for line in trace.splitlines():
        m = CALL.match(line)
        if not m:
            continue
        p = os.path.normpath(os.path.join(cwd, m[2]))
        for c, root in roots.items():
            if p.startswith(f"{root}/") and not p.startswith(f"{root}/.git"):
                rel = p[len(str(root)) + 1:]
                if "ENOENT" in m[3] or "ENOTDIR" in m[3]:
                    absent.setdefault(c, set()).add(rel)
                elif "O_DIRECTORY" in m[3]:
                    listed.setdefault(c, set()).add(rel)
    out = {f"{c}:{p}" for c, ps in absent.items() for p in sd.types(rev if c == "wrapper" else c, ps) if not (roots[c] / p).exists()}
    part = set()
    for c, ps in listed.items():
        for p in ps:
            r = sd.git("ls-tree", "--name-only", rev if c == "wrapper" else c, "--", p + "/", cwd=sd.REPO).split("\n")
            names = {x.rsplit("/", 1)[1] for x in r if x}
            gone = {n for n in names if not (roots[c] / p / n).exists() and Path(n).match(LISTED.get(p, "*"))}
            part |= {f"{c}:{p}/{n}" for n in gone}
    return out, part


def main(argv: list[str]) -> int:
    if argv and (len(argv) != 2 or argv[0] != "--without"):
        raise SystemExit(__doc__)
    rev = sd.git("rev-parse", "HEAD", cwd=sd.REPO).strip()
    tabs = mx.mode_tables(rev)
    d, roots = copy(rev)
    try:
        if argv:
            c, p = argv[1].split(":", 1)
            (roots[c] / p).unlink()
            print(f"without {argv[1]}")
        w, stub = roots["wrapper"], d.tmp / "stub"
        stub.mkdir()
        for m in STUBS:
            (stub / f"{m}.py").write_text("def __getattr__(name):\n    if name.startswith('__'):\n        raise AttributeError(name)\n    return object\n")
        ens, fm = str(w / "nd-unfolding/ensemble"), w / sd.FPKG
        specs = [str(w / t) for t in tabs]
        steps = []
        for t in tabs.values():
            for a in t["attempts"]:
                wrapper, writer = WRITERS[a["attempt"]]
                steps.append((f"load {a['attempt']}", ["-c", LOAD.format(stub=str(stub), ens=ens, wrapper=wrapper, writer=writer, prod=str(roots[a["producer_commit"]]))], w, 0))
            if t.get("table"):
                steps.append(("table step", ["-c", TABLE.format(stub=str(stub), ens=ens, prod=str(roots[t["table"]["producer_commit"]]))], w, 0))
        pc = w / sd.E / "pilot-c-20261209"
        roster = ",".join(a["attempt"] for t in tabs.values() for a in t["attempts"])
        pins = [x for t in tabs for x in ("--tables", f"{w / t}:{hashlib.sha256((w / t).read_bytes()).hexdigest()}")]
        steps += [("input roots", ["-I", str(fm / "check_input_roots_f.py"), *specs], w, 0),
                  ("presubmit", ["-I", str(fm / "check_presubmit_f.py"), str(w), str(pc / "run_pilot_c.py"), roster, *specs], w, None),
                  ("preflight", ["-I", str(pc / "run_pilot_c.py"), "--pass", "preflight", "--wrapper", str(w), "--producers", str(d.dd), "--roster", roster,
                                 "--refs", str(d.tmp / "refs"), *pins], w, None),
                  ("test_ensemble_data DataTests", ["-c", f"import sys, runpy, time; time.time_ns = lambda: time.clock_gettime_ns({COARSE}); sys.path[:0] = [{str(stub)!r}, {ens!r}, {str(w / 'nd-unfolding')!r}, {str(w / '2d-unfolding')!r}]; "
                                          f"sys.argv = ['t', 'DataTests']; runpy.run_path({ens + '/test_ensemble_data.py'!r}, run_name='__main__')"], w, 0)]
        bad = 0
        env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **sd.GIT_ENV, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
        for name, cmd, cwd, want in steps:
            log = d.tmp / "strace.txt"
            r = subprocess.run(["strace", "-qq", "-e", "trace=%file", "-s", "4096", "-o", str(log), sys.executable, "-B", *cmd], cwd=cwd, env=env,
                               capture_output=True, text=True, timeout=600)
            gone, part = missed(log.read_text(errors="replace"), cwd, roots, rev)
            ok = (r.returncode == want if want is not None else r.returncode in (0, 1, 2)) and not gone and not part
            bad += not ok
            last = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
            if want is not None and r.returncode != want:
                print("\n".join(x[:300] for x in (r.stdout + r.stderr).splitlines()[-60:]), file=sys.stderr)
            print(json.dumps({"step": name, "rc": r.returncode, "ok": ok, "looked for, in git, not in the copy": sorted(gone),
                              "folder listed, part of it not in the copy": sorted(part), "last line": last[0][:300]}), flush=True)
    finally:
        d.close()
    print(f"{'FAIL' if bad else 'PASS'} at {rev}: {len(steps)} steps, {bad} with a finding")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
