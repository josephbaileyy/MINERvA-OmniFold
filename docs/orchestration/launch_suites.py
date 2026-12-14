#!/usr/bin/env python3
"""Run every ACTIVE launch package's unit-test suites (the director, 2026-12-14).

WHY. #2167 merged with test_arrays_a_scripts.py red: hosted record-checks ran check_login_pins.py (the pins) but no
package's own tests, so a launcher change that broke a package test was invisible until a lane ran it by hand. This
runner makes the package tests part of record-checks.

WHAT RUNS. For every ``ACTIVE <connect script>`` row of docs/orchestration/login-pins.txt, the package directory is the
connect script's directory, and every tracked ``test_*.py`` under it (at any depth) is a suite. EXTRA_PACKAGES adds
packages that launch but are not login-pins rows. Each suite is a standalone unittest script, run as
``python3 -B <file>`` from the repo root, alone, with a fresh private TMPDIR.

FAIL CLOSED. Exit 1 when: login-pins.txt has no ACTIVE row; an ACTIVE or extra package has no test file; a suite
exits non-zero, times out, prints no "Ran N tests" line, ran 0 tests, or its last status line is not OK; an EXCLUDED
entry is not a tracked test file of a covered package (a stale exclusion). A suite that cannot pass on Linux goes in
EXCLUDED with its reason, which is printed on every run; it is never dropped silently. Skipped tests inside a suite
are counted and printed per suite.

    python3 docs/orchestration/launch_suites.py                # run all (what record-checks runs)
    python3 docs/orchestration/launch_suites.py --list         # the plan only
    python3 docs/orchestration/launch_suites.py --jobs 4       # suites in parallel (each suite stays serial)
    python3 docs/orchestration/launch_suites.py --self-test    # planted cases for the planner and the parser
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
PINS = "docs/orchestration/login-pins.txt"

# launch packages that are not login-pins rows (director 2026-12-14: F0 stage and order3, if they pass on Linux)
EXTRA_PACKAGES = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213":
        "F0 stage + gates (eav139)",
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3":
        "order3 binding (eav139)",
}

# test file -> why it cannot pass on a hosted ubuntu runner (printed on every run; never silently skipped)
EXCLUDED = {
}

SUITE_TIMEOUT = 900
RAN = re.compile(r"^Ran (\d+) tests? in [0-9.]+s$")
STATUS = re.compile(r"^(OK|FAILED)(?: \((.*)\))?$")


def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout


def active_dirs(pins_text):
    out = []
    for line in pins_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[0] == "ACTIVE":
            out.append(parts[1].rsplit("/", 1)[0])
    return out


def plan(actives, extras, tracked, excluded):
    """-> (packages [(dir, label, [suites])], excluded rows [(file, reason)], fails)"""
    fails, packages = [], []
    if not actives:
        fails.append(f"{PINS}: no ACTIVE row (refusing to pass on an empty plan)")
    seen = set()
    rows = [(d, "ACTIVE") for d in actives] + [(d, f"EXTRA: {why}") for d, why in extras.items()]
    for d, label in rows:
        if d in seen:
            continue
        seen.add(d)
        tests = sorted(f for f in tracked if f.startswith(d + "/") and re.fullmatch(r"test_[^/]*\.py", f.rsplit("/", 1)[1]))
        if not tests:
            fails.append(f"{d}: {label} package has no tracked test_*.py")
        packages.append((d, label, [t for t in tests if t not in excluded]))
    exrows = []
    for f, why in sorted(excluded.items()):
        if not any(f.startswith(d + "/") for d in seen) or f not in tracked:
            fails.append(f"EXCLUDED {f}: not a tracked test file of a covered package (stale exclusion)")
        elif not why.strip():
            fails.append(f"EXCLUDED {f}: no reason given")
        else:
            exrows.append((f, why))
    return packages, exrows, fails


def parse(output, rc):
    """-> (tests, skipped, ok, why)"""
    lines = [l.rstrip() for l in output.splitlines()]
    ran = [int(m.group(1)) for l in lines if (m := RAN.match(l))]
    st = [m for l in lines if (m := STATUS.match(l))]
    if not ran:
        return 0, 0, False, "no 'Ran N tests' line"
    if not st:
        return ran[-1], 0, False, "no OK/FAILED status line"
    n, s = ran[-1], st[-1]
    skipped = 0
    for kv in (s.group(2) or "").split(","):
        k, _, v = kv.strip().partition("=")
        if k == "skipped" and v.isdigit():
            skipped = int(v)
    if rc != 0:
        return n, skipped, False, f"exit {rc}"
    if s.group(1) != "OK":
        return n, skipped, False, s.group(0)
    if n == 0:
        return n, skipped, False, "ran 0 tests"
    return n, skipped, True, ""


def private_base():
    run = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    try:
        st = os.stat(run)
        if st.st_uid == os.getuid() and st.st_mode & 0o077 == 0:
            return run
    except OSError:
        pass
    base = Path.home() / ".lst"
    base.mkdir(mode=0o700, exist_ok=True)
    os.chmod(base, 0o700)
    return str(base)


def run_suite(f, base):
    tmp = tempfile.mkdtemp(prefix="s", dir=base)
    os.chmod(tmp, 0o700)
    env = dict(os.environ, TMPDIR=tmp, PYTHONDONTWRITEBYTECODE="1")
    t0 = time.monotonic()
    try:
        r = subprocess.run([sys.executable, "-B", f], cwd=REPO, env=env, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=SUITE_TIMEOUT)
        out, rc = r.stdout, r.returncode
    except subprocess.TimeoutExpired as e:
        out, rc = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "timeout"
    dt = time.monotonic() - t0
    subprocess.run(["rm", "-rf", "--", tmp], check=False)
    if rc == "timeout":
        return f, 0, 0, False, f"timeout after {SUITE_TIMEOUT}s", dt, out
    n, sk, ok, why = parse(out, rc)
    return (f, n, sk, ok, why, dt, out)


def self_test():
    bad = []

    def expect(name, cond):
        if not cond:
            bad.append(name)

    A, B = "p/a", "p/b"
    tr = {"p/a/test_x.py", "p/a/sub/test_y.py", "p/a/helper.py", "p/b/test_z.py", "p/a/mutants_x.py"}
    pk, ex, f = plan([A], {B: "b"}, tr, {})
    expect("plan-clean", not f and [t for _, _, ts in pk for t in ts] == ["p/a/sub/test_y.py", "p/a/test_x.py", "p/b/test_z.py"])
    expect("plan-empty-actives", plan([], {}, tr, {})[2])
    expect("plan-active-without-tests", plan(["p/c"], {}, tr, {})[2])
    expect("plan-extra-without-tests", plan([A], {"p/c": "c"}, tr, {})[2])
    expect("plan-stale-exclusion-untracked", plan([A], {}, tr, {"p/a/test_gone.py": "r"})[2])
    expect("plan-stale-exclusion-uncovered", plan([A], {}, tr, {"p/b/test_z.py": "r"})[2])
    expect("plan-exclusion-without-reason", plan([A], {}, tr, {"p/a/test_x.py": " "})[2])
    pk, ex, f = plan([A], {}, tr, {"p/a/test_x.py": "macOS only"})
    expect("plan-exclusion-ok", not f and ex == [("p/a/test_x.py", "macOS only")]
           and "p/a/test_x.py" not in [t for _, _, ts in pk for t in ts])
    expect("pins-parse", active_dirs("# c\nACTIVE d/e/connect.sh\nFROZEN x y\nACTIVE  \n") == ["d/e"])
    ok = "....\n----------------------------------------------------------------------\nRan 4 tests in 0.1s\n\nOK\n"
    expect("parse-ok", parse(ok, 0) == (4, 0, True, ""))
    expect("parse-skips", parse(ok.replace("\nOK\n", "\nOK (skipped=2)\n"), 0) == (4, 2, True, ""))
    expect("parse-failed", not parse(ok.replace("\nOK\n", "\nFAILED (failures=1, skipped=1)\n"), 1)[2])
    expect("parse-rc-nonzero-but-ok-line", not parse(ok, 1)[2])
    expect("parse-no-ran", not parse("OK\n", 0)[2])
    expect("parse-no-status", not parse("Ran 3 tests in 0.1s\n", 0)[2])
    expect("parse-zero", not parse(ok.replace("Ran 4", "Ran 0"), 0)[2])
    expect("parse-last-wins", not parse(ok + "Ran 2 tests in 0.1s\n\nFAILED (errors=1)\n", 0)[2])
    if bad:
        print("LAUNCH-SUITES SELF-TEST :: FAIL ::", ", ".join(bad))
        return 1
    print("LAUNCH-SUITES SELF-TEST :: OK :: 17 planted cases")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    tracked = set(git("ls-files", "-z").split("\0")) - {""}
    pk, ex, fails = plan(active_dirs((REPO / PINS).read_text()), EXTRA_PACKAGES, tracked, EXCLUDED)
    suites = [t for _, _, ts in pk for t in ts]
    for d, label, ts in pk:
        print(f"PACKAGE {d} [{label}] suites={len(ts)}")
    for f, why in ex:
        print(f"EXCLUDED {f} :: {why}")
    if a.list:
        for s in suites:
            print(f"SUITE {s}")
        print(f"PLAN :: packages={len(pk)} suites={len(suites)} excluded={len(ex)} fails={len(fails)}")
        for x in fails:
            print(f"FAIL {x}")
        return 1 if fails else 0
    base = private_base()
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        results = list(pool.map(lambda f: run_suite(f, base), suites))
    wall = time.monotonic() - t0
    tests = skipped = 0
    for f, n, sk, ok, why, dt, out in results:
        tests += n
        skipped += sk
        print(f"{'OK  ' if ok else 'FAIL'} {n:4d} tests {sk:3d} skipped {dt:7.1f}s  {f}" + (f"  :: {why}" if why else ""))
        if not ok:
            fails.append(f"{f}: {why}")
            print("  | " + "\n  | ".join(out.splitlines()[-40:]))
    for x in fails:
        print(f"FAIL {x}")
    cpu = sum(r[5] for r in results)
    verdict = "FAIL" if fails else "OK"
    print(f"LAUNCH-SUITES :: {verdict} :: packages={len(pk)} suites={len(suites)} tests={tests} skipped={skipped} "
          f"excluded={len(ex)} wall={wall:.0f}s suite-seconds={cpu:.0f} jobs={a.jobs}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
