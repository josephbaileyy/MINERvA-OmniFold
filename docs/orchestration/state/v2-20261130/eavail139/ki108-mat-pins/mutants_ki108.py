#!/usr/bin/env python3
"""Mutation run for the KI-108 connect (connect_ki108.sh, ki108_remote.sh) against test_connect_ki108.py.

DIR-OK-KI108-DRIVER-1220 (a): each gate neutered must fail a test. Run on an ops slot, in a copy:
    python3 -I -B mutants_ki108.py --rev <commit> [--check] [--only NAME ...] [--out results.tsv]

Fail-closed rules (mutants_scripts_second_reader.py's):
- every case runs in ONE `git archive <rev>` copy of this directory, never in the live tree;
- each mutation must apply exactly as declared (count of `old` == n), or the run stops before any suite runs;
- the unmutated copy must pass before and after the loop;
- a mutant is KILLED when the suite exits non-zero (a timeout counts as killed, marked). Any survivor is a gap (exit 1).

A remote mutant (`repin=True`) also re-pins the launcher's PIN to the mutated ki108_remote.sh, so the pin gate does
not kill it for free: only the read-only test can.

Not declared: sending "$SCRIPT" instead of the snapshot "$SNAP" (the pin gate makes the two byte-equal at send time;
the difference is a change between the copy and the send, which no local test can stage without racing the launcher).
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

PKG_REL = "docs/orchestration/state/v2-20261130/eavail139/ki108-mat-pins"
TEST = "test_connect_ki108.py"
C, R = "connect_ki108.sh", "ki108_remote.sh"
FILES = (C, R)
M = []


def mut(name, f, old, new, n=1, repin=False):
    M.append((name, f, old, new, n, repin))


# 1. usage and the GO sha
mut("usage-count-any", C, '{ [ "$#" -eq 2 ] || { [ "$#" -eq 3 ]', '{ [ "$#" -ge 2 ] || { [ "$#" -eq 3 ]')
mut("usage-flag-any", C, '{ [ "$#" -eq 3 ] && [ "$CHECK" = --check-only ]; }; }', '{ [ "$#" -eq 3 ]; }; }')
mut("gosha-hex-unchecked", C, '[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || { echo "REFUSED: the GO sha',
    'true || { echo "REFUSED: the GO sha')
mut("gosha-compare-dropped", C, '[ "${me%% *}" = "$GOSHA" ] || { echo', 'true || { echo')
# 2. EAV139_EXEMPT_JOBS
mut("exempt-empty-allowed", C, '[ -z "${EAV139_EXEMPT_JOBS+x}" ]', '[ -z "${EAV139_EXEMPT_JOBS:-}" ]')
mut("exempt-unchecked", C, '[ -z "${EAV139_EXEMPT_JOBS+x}" ] || { echo', 'true || { echo')
# 3. the token and the lock
mut("token-form-unchecked", C, '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || { echo', 'true || { echo')
mut("token-form-lowercase", C, "^ACK-COV2D-[A-Z0-9-]+$", "^ACK-[A-Za-z0-9-]+$")
mut("lock-prefix-match", C, '/usr/bin/grep -qx "token=$TOKEN"', '/usr/bin/grep -q "token=$TOKEN"')
mut("lock-link-allowed", C, '[ -f "$LOCK" ] && [ ! -L "$LOCK" ] && ', '[ -f "$LOCK" ] && ')
mut("lock-unchecked", C, '  || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }', "  || true")
# 4. the remote snapshot and its pin
mut("pin-compare-dropped", C, '[ "${s%% *}" = "$PIN" ] || { echo', 'true || { echo')
mut("remote-link-allowed", C, '[ -f "$SCRIPT" ] && [ ! -L "$SCRIPT" ] || { echo', '[ -f "$SCRIPT" ] || { echo')
mut("snaproot-perm-unchecked", C,
    '[ -d "$d" ] && [ ! -L "$d" ] && [ "$(stat -c \'%u %a\' -- "$d")" = "$(id -u) 700" ]', '[ -d "$d" ] && [ ! -L "$d" ]')
mut("snapshot-kept", C, "trap 'rm -rf -- \"${SNAPDIR:?}\"' EXIT\n", "\n")
# 5. the cert validity
mut("cert-margin-wall-only", C, '[ "$left" -ge $(( WALL + 900 )) ]', '[ "$left" -ge $(( WALL )) ]')
mut("cert-regex-any-separator", C, "[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2})Z", "[0-9]{4}-[0-9]{2}-[0-9]{2}.[0-9]{2}:[0-9]{2})Z?")
mut("cert-unreadable-ok", C, '|| { echo "REFUSED: cannot read the cert end from $VALIDITY"; exit 4; }', "|| true")
mut("cert-gate-dropped", C, '  || { echo "REFUSED: the cert has', '  || true || { echo "REFUSED: the cert has')
# 6. check-only and the run
mut("check-only-connects", C, '[ "$CHECK" = --check-only ] && { echo "check-only: no connect made"; exit 0; }\n', "")
mut("rcmd-no-nice", C, 'timeout -k 10 300 nice -n 19 bash -s"', 'timeout -k 10 300 bash -s"')
mut("rcmd-env-kept", C, 'RCMD="exec env -i PATH=/usr/bin:/bin HOME=/tmp ', 'RCMD="exec env PATH=/usr/bin:/bin HOME=/tmp ')
mut("ssh-config-read", C, '"$SSH" -F /dev/null -T ', '"$SSH" -T ')
mut("ssh-not-batch", C, "-o ControlPath=none -o BatchMode=yes \\", "-o ControlPath=none \\")
mut("ssh-controlpath-kept", C, "-o ControlPath=none -o BatchMode=yes \\", "-o BatchMode=yes \\")
mut("window-record-bare", C, 'echo "token $TOKEN" > "$OUT/window.txt"', 'echo "$TOKEN" > "$OUT/window.txt"')
mut("rc-record-zero", C, 'echo "$rc" > "$OUT/s-rc.txt"', 'echo 0 > "$OUT/s-rc.txt"')
mut("rc-not-passed", C, 'exit "$rc"\n', "exit 0\n")
mut("output-shown", C, 'echo "OUT $OUT ssh_rc=$rc', 'cat -- "$OUT/s.out"; echo "OUT $OUT ssh_rc=$rc')
mut("refusal-still-makes-out", C, 'echo "gates passed: launcher', 'mkdir -p -- "$OUTROOT/refused"; echo "gates passed: launcher')
# 7. the remote script stays read-only (re-pinned, so only the read-only test can kill these)
mut("remote-writes-hashes", R, 'sha256sum -- "$O"/*.so; echo', 'sha256sum -- "$O"/*.so > /tmp/ki108.sha; echo', repin=True)
mut("remote-touches-binary", R, '  md5sum -- "$b"; sha256sum -- "$b"\n', '  md5sum -- "$b"; sha256sum -- "$b"; touch "$b"\n', repin=True)
mut("remote-copies-binary", R, '  md5sum -- "$b"; sha256sum -- "$b"\n', '  md5sum -- "$b"; cp -- "$b" /tmp/\n', repin=True)
mut("remote-reads-cfs", R, "O=/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib",
    "O=/global/cfs/cdirs/m3246/MINERvA101/opt/lib", repin=True)
mut("remote-submits", R, 'echo "end=$(date -u +%FT%TZ)"', 'sbatch --wrap true; echo "end=$(date -u +%FT%TZ)"', repin=True)


def run_suite(d: Path, timeout: int):
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-I", "-B", "-m", "unittest", "discover", "-s", str(d), "-p", TEST],
                           capture_output=True, text=True, timeout=timeout, cwd=str(d))
        first = next((l for l in r.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
        ran = next((l for l in r.stderr.splitlines() if l.startswith("Ran ")), "")
        return r.returncode, time.time() - t0, first or ran
    except subprocess.TimeoutExpired:
        return 124, time.time() - t0, "TIMEOUT"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--only", nargs="*")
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
    bad = [(n, src[f].count(o), k) for n, f, o, _, k, _ in todo if src[f].count(o) != k]
    pin_line = [l for l in src[C].splitlines() if l.startswith("PIN=")]
    if len(pin_line) != 1 or pin_line[0] != "PIN=" + hashlib.sha256(src[R].encode()).hexdigest():
        bad.append(("PIN line is not exactly one PIN=<sha256 of ki108_remote.sh>", len(pin_line), 1))
    if bad:
        print(f"STOP: mutations that do not apply as declared (name, found, expected): {bad}", file=sys.stderr)
        return 2
    if a.check:
        print(f"OK: {len(todo)} mutations apply at {rev}")
        return 0
    with tempfile.TemporaryDirectory(prefix="ki108mut-") as td:
        root = Path(td)
        arc = root / "a.tar"
        with open(arc, "wb") as fh:
            subprocess.run(["git", "-C", str(repo), "archive", rev, PKG_REL], stdout=fh, check=True)
        with tarfile.open(arc) as tf:
            tf.extractall(root, filter="tar")
        arc.unlink()
        d = root / PKG_REL
        for f in FILES:
            if (d / f).read_text() != src[f]:
                print(f"STOP: the archived {f} is not the one at rev", file=sys.stderr)
                return 2
        rc, secs, first = run_suite(d, a.timeout)
        print(f"baseline\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if rc != 0:
            print("STOP: the unmutated copy does not pass", file=sys.stderr)
            return 2
        rows, survivors = [], []
        for name, f, old, new, _, repin in todo:
            text = {g: src[g] for g in FILES}
            text[f] = text[f].replace(old, new)
            if repin:
                text[C] = text[C].replace(pin_line[0], "PIN=" + hashlib.sha256(text[R].encode()).hexdigest())
            for g in FILES:
                (d / g).write_text(text[g])
            rc, secs, first = run_suite(d, a.timeout)
            verdict = "KILLED" if rc != 0 else "SURVIVED"
            if rc == 124:
                verdict = "KILLED(timeout)"
            if rc == 0:
                survivors.append(name)
            rows.append((name, f, verdict, rc, f"{secs:.1f}", first))
            print(f"{name}\t{f}\t{verdict}\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        for g in FILES:
            (d / g).write_text(src[g])
        rc, secs, first = run_suite(d, a.timeout)
        print(f"baseline-after\trc={rc}\t{secs:.1f}s\t{first}", flush=True)
        if a.out:
            with open(a.out, "w") as fh:
                fh.write(f"# rev {rev}\tmutants {len(todo)}\n")
                fh.write("name\tfile\tverdict\trc\tsecs\tfirst\n")
                for r_ in rows:
                    fh.write("\t".join(str(x) for x in r_) + "\n")
                fh.write(f"# baseline-after rc={rc}\n")
        if rc != 0:
            print("STOP: the unmutated copy does not pass after the loop", file=sys.stderr)
            return 2
        killed = len(rows) - len(survivors)
        print(f"TOTAL {killed}/{len(rows)} killed; survivors: {survivors or 'none'}")
        return 1 if survivors else 0


if __name__ == "__main__":
    sys.exit(main())
