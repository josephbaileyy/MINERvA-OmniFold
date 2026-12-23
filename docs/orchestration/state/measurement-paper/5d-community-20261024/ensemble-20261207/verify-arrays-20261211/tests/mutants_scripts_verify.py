#!/usr/bin/env python3
"""Mutation run for login_verify.sh and fetch_verify.sh against tests/test_scripts_verify.py.

Run:  python3 -B tests/mutants_scripts_verify.py --rev <commit> [--check] [--baseline-only] [--out results.tsv]

The same fail-closed rules as mutants_verify_guard.py:
- every case runs in ONE `git archive <rev>` copy of this package, never in the live tree;
- each mutation must apply exactly as often as declared, or the run stops before any suite runs;
- the unmutated copy must pass before the loop and again after it;
- D01 (d01_census.py): the copy carries docs/orchestration/fleet-power/ whole, and the baseline is censused (BAD, exit 2,
  if "Ran N" is not the loader's count, a test skips on the power predicate, or the copy's skips differ from the live
  package's); --baseline-only stops after the baseline (exit 0 on PASS);
- a mutant is KILLED when the suite exits non-zero (a timeout counts as killed, marked).
EXPECTED_SURVIVORS names the equivalent mutants, each with its reason; any other survivor is a gap (exit 1).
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
TEST_REL = PKG_REL + "/tests/test_scripts_verify.py"
LOGIN, FETCH = "login_verify.sh", "fetch_verify.sh"

M = []          # (name, file, old, new, expected count)


def mut(name, f, old, new, n=1):
    M.append((name, f, old, new, n))


# jobcheck's parse (reads 3-7)
mut("jc-tres-unchecked", LOGIN, 'assert kv["TresPerNode"] == "gres/gpu:4"', 'assert True')
mut("jc-free-extra-dropped", LOGIN, '"SystemComment", "Extra", "Container"', '"SystemComment", "Container"')
mut("jc-free-comment-dropped", LOGIN, 'FREE = {"Comment", ', 'FREE = {')
mut("jc-whole-whitespace-allowed", LOGIN, 'assert m.group(1) == "SubmitLine" or not re.search(r"\\s", m.group(2))',
    'assert True')
mut("jc-whole-line-tokens-parsed", LOGIN, '    if m and m.group(1) in WHOLE:', '    if False:')
mut("jc-whole-repeat-allowed", LOGIN, 'assert all(n == 1 for n in seen.values())', 'assert True')
mut("jc-checked-count-any", LOGIN, 'assert len(vals.get(k, [])) == 1', 'assert len(vals.get(k, [])) >= 1')
mut("jc-held-unchecked", LOGIN, 'kv["Reason"] in ("JobHeld", "JobHeldUser")', 'True')
mut("jc-state-unchecked", LOGIN, 'kv["JobState"] == "PENDING" and ', '')
mut("jc-jobid-unchecked", LOGIN, 'assert kv["JobId"] == jid', 'assert True')
mut("jc-numnodes-any", LOGIN, 'kv["NumNodes"] in ("1", "1-1")', 'True')
mut("jc-tl-unchecked", LOGIN, 'kv["TimeLimit"] == tl and ', '')
mut("jc-parse-status-ignored", LOGIN, '    || stop "job $1\'s parsed record', '    || true "job $1\'s parsed record')
mut("jc-records-unchecked", LOGIN, '  [ "$n" = 1 ] || stop "job $1 has $n records, not one"', '  true')
# the relock (reads 3, 4, 6)
mut("relock-wbits-unchecked", LOGIN, 'if chmod a-w "$PW" && [ "$(wbits "$PW")" = 0 ]; then', 'if chmod a-w "$PW"; then')
mut("relock-chmod-status-ignored", LOGIN, 'if chmod a-w "$PW" && [', 'if { chmod a-w "$PW" || true; } && [')
mut("stop-no-relock", LOGIN, "  trap '' PIPE; relock_pending; cancel_all", "  trap '' PIPE; cancel_all")
mut("term-trap-dropped", LOGIN, "trap 'stop \"signal TERM\"' TERM", "trap '' TERM")
mut("wbits-mask-dropped", LOGIN, 'echo $(( 8#$m & 8#222 ))', 'echo $(( 8#$m & 8#200 ))')
# the sbatch reply (reads 4-7)
mut("reply-cluster-loose", LOGIN, 'if [[ $vj =~ ^[0-9]+\\;[A-Za-z0-9_-]+$ ]]; then', 'if [[ $vj == *";"* ]]; then')
mut("reply-bare-check-loose", LOGIN, 'if [[ ! $vj =~ ^[0-9]+$ ]]; then', 'if [[ ! $vj =~ [0-9]+ ]]; then')
# fetch's plain() (reads 3, 4)
mut("plain-enoent-contains", FETCH, '[[ $k == *": No such file or directory" ]] && return 3',
    '[[ $k == *": No such file or directory"* ]] && return 3')
mut("plain-lookup-error-absent", FETCH, '      return 2\n    fi\n    [ "$k" = "symbolic link" ]',
    '      return 3\n    fi\n    [ "$k" = "symbolic link" ]')
mut("plain-symlink-followed", FETCH, '    [ "$k" = "symbolic link" ] && return 1\n', '')
mut("plain-nlink-unchecked", FETCH, '  [ "$n" = 1 ]\n}', '  true\n}')
mut("plain-newline-allowed", FETCH, "  [[ $rel == *$'\\n'* ]] && return 1", "  true")
mut("plain-deploy-allowed", FETCH, "/deploy/*|*/../*", "*/../*")
mut("plain-dotdot-allowed", FETCH, "/deploy/*|*/../*|", "/deploy/*|")
mut("plain-outside-allowed", FETCH, '  [ "$rel" != "$1" ] || return 1\n', '')
mut("plain-dir-allowed", FETCH, '  [ "$k" = "regular file" ] || [ "$k" = "regular empty file" ] || return 1',
    '  [ "$k" = "fifo" ] && return 1')


EXPECTED_SURVIVORS = {
    "jc-records-unchecked": "the parse requires JobId exactly once, so a second record always stops there too",
    "relock-chmod-status-ignored": "the relock is judged by wbits after the chmod: a failed chmod leaves the write "
                                   "bits (WARNING), and a root already without them is locked either way",
    "plain-outside-allowed": "a path outside VDIR keeps its leading / in rel, so \"/$rel/\" starts with // and the "
                             "*//* pattern skips it (1) anyway",
}


def run_suite(root: Path, timeout: int):
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(root / TEST_REL), "-f"], capture_output=True, text=True,
                           cwd=str(root / PKG_REL), timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", time.time() - t0, ""
    first = next((l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return r.returncode, time.time() - t0, first


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--baseline-only", action="store_true", help="stop after the censused baseline (exit 0 on PASS)")
    ap.add_argument("--out")
    ap.add_argument("--timeout", type=int, default=120)
    a = ap.parse_args()
    repo = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                               check=True).stdout.strip())
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", a.rev + "^{commit}"],
                         capture_output=True, text=True, check=True).stdout.strip()
    src = {f: subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{PKG_REL}/{f}"], capture_output=True,
                             text=True, check=True).stdout for f in (LOGIN, FETCH)}
    if len({m[0] for m in M}) != len(M):
        print("STOP: duplicate mutant names", file=sys.stderr)
        return 2
    bad = [(n, src[f].count(o), k) for n, f, o, _, k in M if src[f].count(o) != k]
    if bad:
        print(f"STOP: mutations that do not apply as declared (name, found, expected): {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(M)} mutations apply at {rev}")
        return 0
    with tempfile.TemporaryDirectory(prefix="vsmut-") as td:
        root = Path(td)
        arc = root / "a.tar"
        with open(arc, "wb") as fh:
            subprocess.run(["git", "-C", str(repo), "archive", rev, PKG_REL, d01_census.FLEET_POWER], stdout=fh,
                           check=True)
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        for f in (LOGIN, FETCH):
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
        for name, f, old, new, _ in M:
            p = root / PKG_REL / f
            p.write_text(src[f].replace(old, new))
            try:
                rc, secs, first = run_suite(root, a.timeout)
            finally:
                p.write_text(src[f])
            verdict = "KILLED" if rc != 0 else ("SURVIVED-EXPECTED" if name in EXPECTED_SURVIVORS else "SURVIVED")
            if verdict == "SURVIVED":
                gaps.append(name)
            rows.append(f"{name}\t{f}\t{verdict}\t{rc}\t{secs:.1f}\t{first}")
            print(rows[-1], flush=True)
        rc, secs, first = run_suite(root, a.timeout)
        print(f"baseline-after\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the restored copy does not pass", file=sys.stderr)
            return 2
        killed = sum("\tKILLED\t" in r for r in rows)
        summary = (f"# rev {rev}; {len(rows)} mutants; killed {killed}; expected survivors {len(rows) - killed - len(gaps)}; "
                   f"gaps {len(gaps)} {gaps}")
        print(summary)
        if a.out:
            Path(a.out).write_text(summary + "\nname\tfile\tverdict\trc\tseconds\tfirst\n" + "\n".join(rows) + "\n")
    return 1 if gaps else 0


if __name__ == "__main__":
    sys.exit(main())
