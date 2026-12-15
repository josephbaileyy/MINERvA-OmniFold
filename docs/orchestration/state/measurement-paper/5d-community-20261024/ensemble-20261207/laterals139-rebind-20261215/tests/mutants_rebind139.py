#!/usr/bin/env python3
"""Mutants of laterals139 stage 1 (laterals139-rebind-20261215), run on a COPY, never the live tree.

    python3 -B tests/mutants_rebind139.py [--rev REV] [--baseline-only | NAME ...]

The copy is `git archive REV` of the package and what its tests read, unpacked into a fresh temporary directory in the
repository's layout: make_pilot_tables (the table generator imports it), arrays-a's connect and login (the diff and
the SB line), verify-arrays' login_verify.sh (the verbatim ranges), binding-u1's top-level files (the rebind tool and
the U1 pins), the fence, and fleet-power (fill_rebind_pins imports render_power). The Table tests read committed
history, so they get REBIND139_HISTORY_REPO=<this checkout>. REV defaults to HEAD, and uncommitted edits are NOT in
the copy.

BASELINE: each test selection runs once, with -v, on the unmutated copy. It must print no FAIL/ERROR line, reach
"Ran N tests" and "OK", and skip nothing (each skip is counted by reason in both of unittest's quotings and checked
against the summary's skipped=N). Otherwise the gate is BAD and no mutant runs (exit 3). Each mutant is an exact
one-occurrence substitution in one file, scored on the selection that drives that file only (a changed pinned script
fails Pins for no behavioural reason). It is KILLED only if the selection prints a FAIL/ERROR line or does not reach
"OK". A pattern that does not occur exactly once is INVALID, never scored killed. Exit 0 only if every mutant is
KILLED.
"""
from __future__ import annotations

import argparse
import io
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ENS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
PKG = f"{ENS}/laterals139-rebind-20261215"
U1 = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
COPY_PATHS = [
    PKG,
    f"{ENS}/pilot-20261208/make_pilot_tables.py",
    f"{ENS}/arrays-a-20261210/connect_arrays_a.sh",
    f"{ENS}/arrays-a-20261210/login_arrays_a.sh",
    f"{ENS}/verify-arrays-20261211/login_verify.sh",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json",
    "docs/orchestration/fleet-power",
    "docs/orchestration/fleet-hosts.txt",
]                                                   # plus every top-level blob of binding-u1 (u1_blobs)
T = "test_rebind139"
SEL = {"Driver": [f"{T}.Driver"], "Table": [f"{T}.Table"], "Scripts": [f"{T}.Scripts"],
       "Pins": [f"{T}.Pins", f"{T}.U1Untouched"]}
RB, MT, SB, LG, FT = "rebind_139.py", "make_rebind_table.py", "sbatch_rebind.sh", "login_rebind.sh", "fetch_rebind.sh"
DRIVES = {RB: "Driver", MT: "Table", SB: "Scripts", LG: "Scripts", FT: "Scripts"}

MUTANTS = {
    # --- the driver
    "RB-table-sha": ("if hashlib.sha256(raw).hexdigest() != want:", "if False:", RB),
    "RB-table-order": ("for r in rows] != list(ENDPOINTS):", "for r in rows] != list(ENDPOINTS) and False:", RB),
    "RB-row-prefix": ('b["path"].startswith(PS) and b["path"].endswith', 'b["path"].endswith', RB),
    "RB-row-out": ('and r.get("out") == f"{E}/lat_{E}_bkg.npz")', ")", RB),
    "RB-tool-blob": ("if sha_file(tool) != TOOL_SHA:", "if False:", RB),
    "RB-fence": ("            if fenced(p, roots):", "            if False:", RB),
    "RB-root-exists": ("if os.path.lexists(a.root):", "if False:", RB),
    "RB-symlink-dir": ("if not stat.S_ISDIR(st.st_mode):", "if False:", RB),
    "RB-nlink": ("elif not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:", "elif not stat.S_ISREG(st.st_mode):", RB),
    "RB-rc": ("    if rc != 0:\n", "    if False:\n", RB),
    "RB-record-extra": ('if got != want or set(body) != set(want) | {"out_sha256"}:', "if got != want:", RB),
    "RB-record-fields": ('if got != want or set(body)', 'if set(body)', RB),
    "RB-out-digest": ('if digest != body.get("out_sha256"):', "if False:", RB),
    "RB-meta-npz": ('meta.get("npz_sha256") == r["patched"]["sha256"]', "True", RB),
    "RB-meta-from": ('meta.get("eavail139_rebound_from") == r["bkg"]["sha256"]', "True", RB),
    "RB-root-not-exclusive": ("a.root.mkdir(mode=0o700)", "a.root.mkdir(mode=0o700, exist_ok=True)", RB),
    "RB-sums-first-only": ("for x in done))", "for x in done[:1]))", RB),
    # --- the table generator
    "MT-steps-pin": ("if sha(raw) != STEPS_SHA[E]:", "if False:", MT),
    "MT-readback": ('and s.get("readback_sha256") == s.get("sha256")', "", MT),
    "MT-source-path": ('s.get("source") == src', "True", MT),
    "MT-cnull-expect": ('cn.get("sha256") == cn.get("expect") == src', 'cn.get("sha256") == src', MT),
    "MT-latunf": ("if src != expect[E]:", "if False:", MT),
    "MT-patch-rc": ('st[f"patch-{E}"].get("rc") == 0', "True", MT),
    "MT-ledger-state": ('if state is None or state[0] != "RELEASED":', "if state is None:", MT),
    "MT-minos-differ": ('ce.get("rc") == 3', "True", MT),
    "MT-pins-path": ("if pins != {v2_path: state[1]}:", "if set(pins.values()) != {state[1]}:", MT),
    "MT-pins-digest": ("if pins != {v2_path: state[1]}:", "if set(pins) != {v2_path}:", MT),
    "MT-cexact-rc": ('st[k].get("rc") == 0)', "True)", MT),
    "MT-result-ok": ('if not any(l.startswith(f"RESULT ok verify-{E} ") for l in log):', "if False:", MT),
    "MT-pilot2": ('if job[1:4] != ["eav139_b2pil", "COMPLETED", "0:0"]:', "if False:", MT),
    "MT-sums": ('if (s.get(f"lat_{E}.npz"), s.get(f"lat_{E}_bkg.npz")) != (src, bkg):', "if False:", MT),
    "MT-tool": ("    if sha(raw) != TOOL_SHA:", "    if False:", MT),
    "MT-ub-config": ("code.get(UB_DEPLOY_TOOL) != TOOL_SHA", "False", MT),
    "MT-fence": ("            if mpt.fenced(p, roots):", "            if False:", MT),
    "MT-exists": ("    if target.exists():", "    if False:", MT),
    # --- the job script
    "SB-qos-regular": ('[[ $kv == *" QOS=debug "* || $kv == *" QOS=gpu_debug "* ]]',
                       '[[ $kv == *" QOS=debug "* || $kv == *" QOS=gpu_debug "* || $kv == *" QOS=regular "* ]]', SB),
    "SB-qos-prefix": ('$kv == *" QOS=debug "*', '$kv == *" QOS=debug"*', SB),
    "SB-qos-gpu-prefix": ('$kv == *" QOS=gpu_debug "*', '$kv == *" QOS=gpu_"*', SB),
    "SB-pw-name": ("^$P/ensemble-rebind139-[0-9]{8}", "^$P/ensemble-[a-z0-9-]+-[0-9]{8}", SB),
    # --- the login
    "LG-tspec-zero": ("[ \"${TSPEC##*:}\" != \"$(printf '0%.0s' {1..64})\" ]", "true", LG),
    "LG-queued": ('[ "$nq" = 0 ] ||', "true ||", LG),
    "LG-cov2d": ('[ -z "$cv" ] || { echo "STOP a cov2d', 'true || { echo "STOP a cov2d', LG),
    "LG-qos-regular": ('"${SB[@]}" -q debug -t', '"${SB[@]}" -q regular -t', LG),
    "LG-jobcheck-regular": ('jobcheck "$vj" debug "$TL"', 'jobcheck "$vj" regular "$TL"', LG),
    "LG-usage": ('{ [ "$MODE" = run ] && [ "$#" -eq 2 ]; }', '{ [ "$#" -ge 0 ]; }', LG),
    # --- the fetch
    "FT-deploy": ("find . -path ./deploy -prune -o ! -type d", "find . ! -type d", FT),
    "FT-npz-content": ('"$PW"/out/*/rebind.err; do', '"$PW"/out/*/rebind.err "$PW"/out/*/*.npz; do', FT),
    "FT-name": ("^ensemble-rebind139-[0-9]{8}T", "^ensemble-[a-z0-9-]+-[0-9]{8}T", FT),
}

FAILLINE = re.compile(r"^(FAIL|ERROR): ", re.M)
SKIP_V = re.compile(r"\.\.\. skipped (?:'([^']*)'|\"([^\"]*)\")$", re.M)


def git(repo, *a, binary=False):
    p = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True)
    return p.stdout if binary else p.stdout.decode()


def u1_blobs(repo, rev):
    out = []
    for line in git(repo, "ls-tree", rev, U1 + "/").splitlines():
        meta, path = line.split("\t", 1)
        if meta.split()[1] == "blob":
            out.append(path)
    return out


def make_copy(repo, rev, dest: Path):
    paths = COPY_PATHS + u1_blobs(repo, rev)
    raw = git(repo, "archive", "--format=tar", rev, "--", *paths, binary=True)
    with tarfile.open(fileobj=io.BytesIO(raw)) as tf:
        tf.extractall(dest, filter="data")
    for p in paths:
        if not (dest / p).exists():
            raise SystemExit(f"COPY-MISSING {p}")


def run_sel(copy: Path, repo: Path, sel: str):
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("HOME", "/tmp"),
           "TMPDIR": os.environ.get("TMPDIR", "/tmp"), "REBIND139_HISTORY_REPO": str(repo),
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", *SEL[sel]], cwd=copy / PKG / "tests",
                       capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=900)
    return p.returncode, p.stdout + p.stderr


def census(out: str):
    """(ran, skipped by reason, summary skipped=N or 0, ok)"""
    m = re.search(r"^Ran (\d+) tests? in ", out, re.M)
    reasons = {}
    for a, b in SKIP_V.findall(out):
        reasons[a or b] = reasons.get(a or b, 0) + 1
    s = re.search(r"skipped=(\d+)", out)
    ok = re.search(r"^OK(?: \(skipped=\d+\))?$", out, re.M) is not None
    return (int(m.group(1)) if m else None), reasons, (int(s.group(1)) if s else 0), ok


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="HEAD")
    ap.add_argument("--baseline-only", action="store_true")
    ap.add_argument("names", nargs="*")
    a = ap.parse_args(argv)
    repo = Path(git(Path(__file__).resolve().parent, "rev-parse", "--show-toplevel").strip())
    rev = git(repo, "rev-parse", "--verify", a.rev + "^{commit}").strip()
    unknown = [n for n in a.names if n not in MUTANTS]
    if unknown:
        raise SystemExit(f"unknown mutants {unknown}")
    with tempfile.TemporaryDirectory(prefix="rb139m-") as d:
        copy = Path(d)
        make_copy(repo, rev, copy)
        print(f"copy of {rev} in {copy}", flush=True)
        bad = False
        for sel in SEL:
            rc, out = run_sel(copy, repo, sel)
            ran, reasons, sk, ok = census(out)
            fails = FAILLINE.findall(out)
            print(f"BASELINE {sel}: rc={rc} ran={ran} ok={ok} fail_lines={len(fails)} skipped={sum(reasons.values())} "
                  f"summary_skipped={sk} reasons={reasons}", flush=True)
            if rc != 0 or not ok or fails or ran is None or ran == 0 or reasons or sk:
                bad = True
                print(out[-3000:])
        if bad:
            print("GATE BAD: no mutant runs")
            return 3
        print("GATE OK")
        if a.baseline_only:
            return 0
        names = a.names or list(MUTANTS)
        tally = {"KILLED": 0, "SURVIVED": 0, "INVALID": 0}
        for n in names:
            old, new, f = MUTANTS[n]
            path = copy / PKG / f
            text = path.read_text()
            if text.count(old) != 1:
                tally["INVALID"] += 1
                print(f"INVALID {n}: pattern occurs {text.count(old)} times in {f}", flush=True)
                continue
            path.write_text(text.replace(old, new))
            try:
                rc, out = run_sel(copy, repo, DRIVES[f])
            finally:
                path.write_text(text)
            ran, _, _, ok = census(out)
            killed = bool(FAILLINE.search(out)) or not ok or ran is None
            v = "KILLED" if killed else "SURVIVED"
            tally[v] += 1
            first = (FAILLINE.search(out) and out[FAILLINE.search(out).start():].splitlines()[0]) or f"rc={rc} ok={ok}"
            print(f"{v} {n} ({f}, {DRIVES[f]}): {first}", flush=True)
        print(f"RESULT {tally['KILLED']}/{len(names)} killed; survived={tally['SURVIVED']} invalid={tally['INVALID']} "
              f"rev={rev}")
        return 0 if tally["KILLED"] == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
