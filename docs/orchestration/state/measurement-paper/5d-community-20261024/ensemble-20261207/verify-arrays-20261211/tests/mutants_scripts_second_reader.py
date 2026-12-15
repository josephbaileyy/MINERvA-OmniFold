#!/usr/bin/env python3
"""Mutation run for the second-reader shell code (login_verify.sh, sbatch_verify.sh, connect_verify.sh) against
tests/test_scripts_second_reader.py.

Run:  python3 -B tests/mutants_scripts_second_reader.py --rev <commit> [--check] [--baseline-only] [--only NAME ...]
      [--out results.tsv]

mutants_scripts_verify.py's fail-closed rules, for three files (that runner is fixed to login and fetch):
- every case runs in ONE `git archive <rev>` copy of this package, never in the live tree;
- each mutation must apply exactly as declared, or the run stops before any suite runs;
- the unmutated copy must pass before and after the loop;
- D01 (d01_census.py): the copy carries docs/orchestration/fleet-power/ whole, and the baseline is censused (BAD, exit 2,
  if "Ran N" is not the loader's count, a test skips on the power predicate, or the copy's skips differ from the live
  package's); --baseline-only stops after the baseline (exit 0 on PASS);
- a mutant is KILLED when the suite exits non-zero (a timeout counts as killed, marked). Any survivor is a gap (exit 1).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

import d01_census

PKG_REL = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211"
TEST_REL = PKG_REL + "/tests/test_scripts_second_reader.py"
LOGIN, SBATCH, CONNECT = "login_verify.sh", "sbatch_verify.sh", "connect_verify.sh"
FILES = (LOGIN, SBATCH, CONNECT)
ARCHIVE = (PKG_REL,)        # the paths archived for the suite (an importing runner may add its test's inputs)
M = []


def mut(name, f, old, new, n=1):
    M.append((name, f, old, new, n))


# login: the arguments
mut("login-sr-count-unchecked", LOGIN, '[ "$MODE" = second-reader ] && [ "$#" -eq 8 ]; }', '[ "$MODE" = second-reader ]; }')
mut("login-mv-shape-dropped", LOGIN, '  [[ $MV =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP the earlier VDIR',
    '  true || { echo "STOP the earlier VDIR')
mut("login-sha-shape-dropped", LOGIN, '  [[ $MSHA =~ ^[0-9a-f]{64}$ && $TSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a pinned',
    '  true || { echo "STOP a pinned')
mut("login-table-shape-dropped", LOGIN, '  [[ $TN =~ ^[A-Za-z0-9_.-]+\\.table\\.npz$ ]] || { echo "STOP the table name',
    '  true || { echo "STOP the table name')
# login: the inputs before the mkdir
mut("login-dir-symlink-allowed", LOGIN, '    [ -d "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a plain directory"',
    '    [ -d "$f" ] || { echo "STOP $f is not a plain directory"')
mut("login-file-symlink-allowed", LOGIN, '    [ -f "$f" ] && [ ! -L "$f" ] && [ "$(stat -c %h -- "$f")" = 1 ]',
    '    [ -f "$f" ] && [ "$(stat -c %h -- "$f")" = 1 ]')
mut("login-file-links-allowed", LOGIN, '    [ -f "$f" ] && [ ! -L "$f" ] && [ "$(stat -c %h -- "$f")" = 1 ]',
    '    [ -f "$f" ] && [ ! -L "$f" ]')
mut("login-manifest-sha-unchecked", LOGIN, '  [ "$got" = "$MSHA" ] || { echo "STOP $MANP has sha256',
    '  true || { echo "STOP $MANP has sha256')
mut("login-job-name-not-sr", LOGIN, 'SRARGS=(second-reader "$MV" "$MSHA" "$TN" "$TSHA"); JN=${J}_sr',
    'SRARGS=(second-reader "$MV" "$MSHA" "$TN" "$TSHA")')
mut("login-sbatch-args-swapped", LOGIN, 'SRARGS=(second-reader "$MV" "$MSHA" "$TN" "$TSHA")',
    'SRARGS=(second-reader "$MV" "$TSHA" "$TN" "$MSHA")')
# sbatch
mut("sbatch-own-vdir-allowed", SBATCH, ' && [ "$PW/$MV" != "$VDIR" ] || stop "the earlier', ' || stop "the earlier')
mut("sbatch-sha-shape-dropped", SBATCH, '  [[ $MSHA =~ ^[0-9a-f]{64}$ && $TSHA =~ ^[0-9a-f]{64}$ ]] || stop',
    '  true || stop')
mut("sbatch-table-shape-dropped", SBATCH, '  [[ $TN =~ ^[A-Za-z0-9_.-]+\\.table\\.npz$ ]] || stop', '  true || stop')
mut("sbatch-table-path", SBATCH, '--table "$PW/first/table/$TN"', '--table "$PW/$TN"')
mut("sbatch-count-loose", SBATCH, 'if [ "$#" -eq 9 ] && [ "$GMODE" = second-reader ]; then',
    'if [ "$GMODE" = second-reader ]; then')
# connect
mut("connect-count-loose", CONNECT, '          [ "$#" -eq 10 ] || { [ "$#" -eq 11 ] && [ "${11}" = --check-only ]; }',
    '          [ "$#" -ge 10 ] || { [ "$#" -eq 11 ] && [ "${11}" = --check-only ]; }')
mut("connect-mv-shape-dropped", CONNECT, '          [[ "$MV" =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || {', '          true || {')
mut("connect-sha-shape-dropped", CONNECT,
    '          [[ "$MSHA" =~ ^[0-9a-f]{64}$ && "$TSHA" =~ ^[0-9a-f]{64}$ ]] || {', '          true || {')
mut("connect-table-shape-dropped", CONNECT, '          [[ "$TN" =~ ^[A-Za-z0-9_.-]+\\.table\\.npz$ ]] || {',
    '          true || {')
mut("connect-rcmd-order", CONNECT, "second-reader $CLS $PWN $MV $MSHA $TN $TSHA", "second-reader $CLS $PWN $MV $TN $MSHA $TSHA")


def run_suite(root: Path, timeout: int):
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(root / TEST_REL), "-f"], capture_output=True, text=True,
                           timeout=timeout)
        first = next((l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
        return r.returncode, time.time() - t0, first
    except subprocess.TimeoutExpired:
        return 124, time.time() - t0, "TIMEOUT"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--baseline-only", action="store_true", help="stop after the censused baseline (exit 0 on PASS)")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    repo = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                               check=True).stdout.strip())
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", a.rev + "^{commit}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    src = {f: subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{PKG_REL}/{f}"], capture_output=True,
                             text=True, check=True).stdout for f in FILES}
    names = [m[0] for m in M]
    if len(set(names)) != len(names):
        print("STOP: duplicate mutant names", file=sys.stderr)
        return 2
    todo = [m for m in M if not a.only or m[0] in a.only]
    if a.only and len(todo) != len(a.only):
        print(f"STOP: unknown --only names: {sorted(set(a.only) - set(names))}", file=sys.stderr)
        return 2
    bad = [(n, src[f].count(o), k) for n, f, o, _, k in todo if src[f].count(o) != k]
    if bad:
        print(f"STOP: mutations that do not apply as declared (name, found, expected): {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(todo)} mutations apply at {rev}")
        return 0
    with tempfile.TemporaryDirectory(prefix="srsmut-") as td:
        root = Path(td)
        arc = root / "a.tar"
        with open(arc, "wb") as fh:
            subprocess.run(["git", "-C", str(repo), "archive", rev, *ARCHIVE, d01_census.FLEET_POWER], stdout=fh,
                           check=True)
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        for f in FILES:
            if (root / PKG_REL / f).read_text() != src[f]:
                print(f"STOP: the archived {f} is not the one at rev", file=sys.stderr)
                return 2
        why = d01_census.fleet_power_whole(repo, rev, root)
        if why:
            print(f"STOP: {why}", file=sys.stderr)
            return 2
        rc, secs, first = run_suite(root, a.timeout)
        print(f"baseline\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the unmutated copy does not pass", file=sys.stderr)
            return 2
        bad, lines = d01_census.gate(root / PKG_REL, repo / PKG_REL, [TEST_REL[len(PKG_REL) + 1:]], None, a.timeout)
        for l in lines:
            print(l, flush=True)
        if bad:
            print(f"STOP: BASELINE BAD: {bad}", file=sys.stderr)
            return 2
        print("BASELINE PASS", flush=True)
        if a.baseline_only:
            return 0
        rows, gaps = [], []
        for name, f, old, new, _ in todo:
            p = root / PKG_REL / f
            p.write_text(src[f].replace(old, new))
            try:
                rc, secs, first = run_suite(root, a.timeout)
            finally:
                p.write_text(src[f])
            verdict = "KILLED" if rc != 0 else "SURVIVED"
            if rc == 0:
                gaps.append(name)
            rows.append(f"{name}\t{verdict}\t{rc}\t{secs:.1f}\t{first}")
            print(rows[-1], flush=True)
        rc, secs, first = run_suite(root, a.timeout)
        print(f"baseline-after\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the restored copy does not pass", file=sys.stderr)
            return 2
        summary = (f"# rev {rev}; {len(rows)} mutants; killed {sum('KILLED' in r for r in rows)}; "
                   f"gaps {len(gaps)} {gaps}")
        print(summary)
        if a.out:
            Path(a.out).write_text(summary + "\nname\tverdict\trc\tseconds\tfirst failure\n" + "\n".join(rows) + "\n")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
