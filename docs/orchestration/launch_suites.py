#!/usr/bin/env python3
"""Run every ACTIVE launch package's unit-test suites (the director, 2026-12-14).

WHY. #2167 merged with test_arrays_a_scripts.py red: hosted record-checks ran check_login_pins.py (the pins) but no
package's own tests, so a launcher change that broke a package test was invisible until a lane ran it by hand. This
runner makes the package tests part of record-checks (two named steps).

WHAT RUNS. For every ``ACTIVE <connect script>`` row of docs/orchestration/login-pins.txt, the package directory is the
connect script's directory, and every tracked ``test_*.py`` under it (at any depth) is a discovered suite.
EXTRA_PACKAGES adds packages that launch but are not login-pins rows. Each suite is a standalone unittest script, run
as ``python3 -B <file>`` from the repo root, alone, with a fresh private TMPDIR.

FAIL CLOSED. Exit 1 when:
- login-pins.txt has no ACTIVE row, or an ACTIVE or extra package has no test file;
- an EXCLUDED row is not a tracked test file of a covered package (stale), or lacks a reason, an owner or a date
  (YYYY-MM-DD: when the owner fixes or reviews it; rule D02);
- a discovered suite is neither run nor EXCLUDED (the reconciliation after the run);
- a suite exits non-zero, times out, prints no "Ran N tests" line, ran 0 tests, or its last status line is not OK.
Every run prints each EXCLUDED row with its reason, owner and date, and each suite's test, skip and time counts.

    python3 docs/orchestration/launch_suites.py                # run all (what record-checks runs)
    python3 docs/orchestration/launch_suites.py --list         # the plan only
    python3 docs/orchestration/launch_suites.py --jobs 4       # suites in parallel (each suite stays serial)
    python3 docs/orchestration/launch_suites.py --self-test    # planted cases, including end-to-end planted repos
    python3 docs/orchestration/launch_suites.py --root D --no-extras   # judge another checkout (the planted repos)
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

REPO = Path(__file__).resolve().parents[2]   # --root replaces it
PINS = "docs/orchestration/login-pins.txt"

# launch packages that are not login-pins rows (director 2026-12-14: F0 stage and order3, if they pass on Linux)
EXTRA_PACKAGES = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213":
        "F0 stage + gates (eav139)",
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3":
        "order3 binding (eav139)",
    "docs/orchestration/state/v2-20261130/gen5d-refs-cfs-20261215":
        "gen5d validation refs CFS copy (login route)",
}

# test file -> (why it cannot pass on a hosted ubuntu runner, owner, YYYY-MM-DD the owner fixes or reviews it).
# Printed on every run; never silently skipped. Re-measured on omni-fleet (Linux) after #2170 merged (main 41db1e34),
# 2026-12-14T10:3xZ: stage0fetch went green and left; a suite that goes green leaves this table in the same PR.
# 2026-12-15 (main 026685c4): period-stage test_stage_periods.py left: 29 tests OK on Linux, its 9 Driver tests skip
# off macOS by design (#2180, TEST-FIX-20261214.txt: the already-run one-shot macOS connect is not ported).
# 2026-12-15 (#2201): ll5d test_ll5d_scripts.py left: 52 tests OK on Linux, 0 skips (the TERM test accepts the
# SIGPIPE stop on Linux only, KI 127 test side; the login script is unchanged).
_E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
EXCLUDED = {
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3/test_connect_order3.py": (
        "macOS-only by design: it refuses at import on any other OS ('the connects run on macOS only (caffeinate, "
        "pmset, ioreg)')", "limitation-resolver", "2026-12-21"),
}

SUITE_TIMEOUT = 900
RAN = re.compile(r"^Ran (\d+) tests? in [0-9.]+s$")
STATUS = re.compile(r"^(OK|FAILED)(?: \((.*)\))?$")
DATE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")
# unittest -v: "test_x (m.C.test_x) ... skipped 'why'". The reason is printed with repr(), so a reason holding an
# apostrophe comes double-quoted ("... skipped \"the launcher's power predicate ...\""): match both quotings.
SKIP = re.compile(r"""(?: \.\.\. |^)skipped (?:'(.*)'|"(.*)")$""")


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
    """-> (packages [(dir, label, [suites to run])], discovered [all suites], excluded rows, fails)"""
    fails, packages, discovered = [], [], []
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
        tests = [t for t in tests if t not in discovered]   # nested packages (ACTIVE f0-20261213/launch inside EXTRA
        discovered += tests                                 # f0-20261213): a suite runs once, under the first row
        packages.append((d, label, [t for t in tests if t not in excluded]))
    exrows = []
    for f, row in sorted(excluded.items()):
        why, owner, date = (tuple(row) + ("", "", ""))[:3] if isinstance(row, (tuple, list)) else (row, "", "")
        if f not in discovered:
            fails.append(f"EXCLUDED {f}: not a tracked test file of a covered package (stale exclusion)")
        elif not str(why).strip() or not str(owner).strip() or not DATE.match(str(date)):
            fails.append(f"EXCLUDED {f}: needs a reason, an owner and a YYYY-MM-DD date (D02); got {row!r}")
        else:
            exrows.append((f, why, owner, date))
    return packages, discovered, exrows, fails


def reconcile(discovered, ran, excluded):
    """every discovered suite is run or EXCLUDED, never neither"""
    return [f"{f}: discovered but neither run nor EXCLUDED" for f in discovered if f not in ran and f not in excluded]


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


def skip_reasons(output):
    """-> [(count, reason)] from unittest -v's per-test "... skipped 'why'" lines, most frequent first."""
    seen = {}
    for line in output.splitlines():
        m = SKIP.search(line.rstrip())
        if m:
            why = m.group(1) if m.group(1) is not None else m.group(2)
            seen[why] = seen.get(why, 0) + 1
    return sorted(((c, r) for r, c in seen.items()), key=lambda x: (-x[0], x[1]))


def skip_mismatch(output, skipped):
    """'' when the per-test skip reasons add up to the summary's skipped=N, else why not (a reason line the pattern
    missed would otherwise hide a skip's cause: DIR-RULING-POWER-SKIP-20261214)."""
    got = sum(c for c, _ in skip_reasons(output))
    return "" if got == skipped else f"skip reasons parsed {got} != summary skipped={skipped}"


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
        r = subprocess.run([sys.executable, "-B", f, "-v"], cwd=REPO, env=env, stdin=subprocess.DEVNULL,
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


def _plant(d, tests):
    """a git repo with one ACTIVE login-pins row and test files {name: body of one test method}"""
    root = Path(d)
    (root / "docs/orchestration").mkdir(parents=True)
    (root / PINS).write_text("ACTIVE pkg/connect.sh\n")
    (root / "pkg").mkdir()
    (root / "pkg/connect.sh").write_text("#!/bin/bash\n")
    for name, body in tests.items():
        (root / "pkg" / name).write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test_it(self):\n"
                                         f"        {body}\n\n\nunittest.main()\n")
    subprocess.run(["git", "-C", d, "init", "-q"], check=True)
    subprocess.run(["git", "-C", d, "add", "-A"], check=True)


def _run_planted(tests):
    with tempfile.TemporaryDirectory(prefix="lsp", dir=private_base()) as d:
        _plant(d, tests)
        return subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--root", d, "--no-extras"],
                              capture_output=True, text=True, stdin=subprocess.DEVNULL)


def self_test():
    bad = []

    count = [0]

    def expect(name, cond):
        count[0] += 1
        if not cond:
            bad.append(name)

    A, B = "p/a", "p/b"
    tr = {"p/a/test_x.py", "p/a/sub/test_y.py", "p/a/helper.py", "p/b/test_z.py", "p/a/mutants_x.py"}
    row = ("macOS only", "owner-lane", "2026-12-21")
    pk, disc, ex, f = plan([A], {B: "b"}, tr, {})
    expect("plan-clean", not f and [t for _, _, ts in pk for t in ts] == ["p/a/sub/test_y.py", "p/a/test_x.py", "p/b/test_z.py"])
    expect("plan-empty-actives", plan([], {}, tr, {})[3])
    pk, disc, ex, f = plan(["p/a/sub"], {"p/a": "nested"}, tr, {})
    ran = [t for _, _, ts in pk for t in ts]
    expect("plan-nested-packages-run-each-suite-once", not f and sorted(ran) == ["p/a/sub/test_y.py", "p/a/test_x.py"]
           and len(ran) == len(set(ran)) and sorted(disc) == sorted(set(disc)))
    expect("plan-active-without-tests", plan(["p/c"], {}, tr, {})[3])
    expect("plan-extra-without-tests", plan([A], {"p/c": "c"}, tr, {})[3])
    expect("plan-stale-exclusion-untracked", plan([A], {}, tr, {"p/a/test_gone.py": row})[3])
    expect("plan-stale-exclusion-uncovered", plan([A], {}, tr, {"p/b/test_z.py": row})[3])
    expect("plan-exclusion-without-reason", plan([A], {}, tr, {"p/a/test_x.py": (" ", "o", "2026-12-21")})[3])
    expect("plan-exclusion-without-owner", plan([A], {}, tr, {"p/a/test_x.py": ("r", " ", "2026-12-21")})[3])
    expect("plan-exclusion-without-date", plan([A], {}, tr, {"p/a/test_x.py": ("r", "o", "")})[3])
    expect("plan-exclusion-bad-date", plan([A], {}, tr, {"p/a/test_x.py": ("r", "o", "next week")})[3])
    expect("plan-exclusion-bare-string", plan([A], {}, tr, {"p/a/test_x.py": "macOS only"})[3])
    pk, disc, ex, f = plan([A], {}, tr, {"p/a/test_x.py": row})
    expect("plan-exclusion-ok", not f and ex == [("p/a/test_x.py",) + row]
           and "p/a/test_x.py" not in [t for _, _, ts in pk for t in ts] and "p/a/test_x.py" in disc)
    expect("reconcile-clean", reconcile(["a", "b", "c"], {"a", "b"}, {"c": row}) == [])
    expect("reconcile-unlisted-suite-not-run", reconcile(["a", "b", "new"], {"a", "b"}, {}) != [])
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
    # end to end: a planted checkout run by this file as a subprocess, the way record-checks runs it
    r = _run_planted({"test_green.py": "self.assertTrue(True)", "test_red.py": "self.assertTrue(False)"})
    expect("e2e-red-suite-turns-the-run-red", r.returncode == 1 and "FAIL pkg/test_red.py" in r.stdout
           and re.search(r"(?m)^LAUNCH-SUITES :: FAIL :: ", r.stdout)
           and re.search(r"(?m)^OK +1 tests +0 skipped .* pkg/test_green\.py$", r.stdout))
    r = _run_planted({"test_green.py": "self.assertTrue(True)"})
    expect("e2e-green-package-passes", r.returncode == 0 and re.search(r"(?m)^LAUNCH-SUITES :: OK :: ", r.stdout))
    skv = "test_a (m.T.test_a) ... skipped 'no tool'\ntest_b (m.T.test_b) ... ok\ntest_c (m.T.test_c) ... skipped 'no tool'\n"
    expect("skip-reasons-counted", skip_reasons(skv + "test_d (m.T.test_d) ... skipped 'other'\n")
           == [(2, "no tool"), (1, "other")])
    expect("skip-reason-double-quoted", skip_reasons("test_e (m.T.test_e) ... skipped \"the launcher's power\"\n")
           == [(1, "the launcher's power")])
    expect("skip-reason-docstring-line", skip_reasons("test_f (m.T.test_f)\nwhy it skips ... skipped 'doc'\n")
           == [(1, "doc")])
    expect("skip-count-matches", skip_mismatch(skv, 2) == "")
    expect("skip-count-mismatch-reported", skip_mismatch(skv, 3) != "")
    r = _run_planted({"test_skip.py": "self.skipTest('planted reason')"})
    expect("e2e-skip-reason-printed", r.returncode == 0
           and re.search(r"(?m)^OK +1 tests +1 skipped .* pkg/test_skip\.py$", r.stdout)
           and re.search(r"(?m)^ +skip 1x: planted reason$", r.stdout))
    r = _run_planted({"test_skip.py": "self.skipTest(\"the planter's reason\")"})
    expect("e2e-apostrophe-skip-reason-printed", r.returncode == 0
           and re.search(r"(?m)^ +skip 1x: the planter's reason$", r.stdout))
    r = _run_planted({"test_skip.py": "import sys; sys.stderr.write(\"test_z (m.T.test_z) ... skipped 'echo'\\n\"); "
                                      "self.skipTest('real')"})
    expect("e2e-skip-count-mismatch-turns-the-run-red", r.returncode == 1
           and "skip reasons parsed 2 != summary skipped=1" in r.stdout)
    n = count[0]
    if bad:
        print(f"LAUNCH-SUITES SELF-TEST :: FAIL :: {len(bad)} of {n} :: " + ", ".join(bad))
        return 1
    print(f"LAUNCH-SUITES SELF-TEST :: OK :: {n} planted cases")
    return 0


def main():
    global REPO
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--root", help="judge this checkout instead of the one holding this file (planted repos)")
    ap.add_argument("--no-extras", action="store_true", help="EXTRA_PACKAGES and EXCLUDED off (planted repos)")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if a.root:
        REPO = Path(a.root).resolve()
    extras, excluded = ({}, {}) if a.no_extras else (EXTRA_PACKAGES, EXCLUDED)
    tracked = set(git("ls-files", "-z").split("\0")) - {""}
    pk, discovered, ex, fails = plan(active_dirs((REPO / PINS).read_text()), extras, tracked, excluded)
    suites = [t for _, _, ts in pk for t in ts]
    for d, label, ts in pk:
        print(f"PACKAGE {d} [{label}] suites={len(ts)}")
    for f, why, owner, date in ex:
        print(f"EXCLUDED {f} :: owner {owner} :: by {date} :: {why}")
    if a.list:
        for s in suites:
            print(f"SUITE {s}")
        print(f"PLAN :: packages={len(pk)} discovered={len(discovered)} suites={len(suites)} excluded={len(ex)} "
              f"fails={len(fails)}")
        for x in fails:
            print(f"FAIL {x}")
        return 1 if fails else 0
    base = private_base()
    t0 = time.monotonic()
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as pool:
        results = list(pool.map(lambda f: run_suite(f, base), suites))
    wall = time.monotonic() - t0
    fails += reconcile(discovered, {r[0] for r in results}, excluded)
    tests = skipped = 0
    for f, n, sk, ok, why, dt, out in results:
        tests += n
        skipped += sk
        print(f"{'OK  ' if ok else 'FAIL'} {n:4d} tests {sk:3d} skipped {dt:7.1f}s  {f}" + (f"  :: {why}" if why else ""))
        for c, reason in skip_reasons(out):
            print(f"       skip {c}x: {reason[:200]}")
        if ok and skip_mismatch(out, sk):
            ok, why = False, skip_mismatch(out, sk)
            print(f"FAIL {n:4d} tests {sk:3d} skipped {dt:7.1f}s  {f}  :: {why}")
        if not ok:
            fails.append(f"{f}: {why}")
            print("  | " + "\n  | ".join(out.splitlines()[-40:]))
    for x in fails:
        print(f"FAIL {x}")
    cpu = sum(r[5] for r in results)
    verdict = "FAIL" if fails else "OK"
    print(f"LAUNCH-SUITES :: {verdict} :: packages={len(pk)} discovered={len(discovered)} suites={len(suites)} "
          f"tests={tests} skipped={skipped} excluded={len(ex)} wall={wall:.0f}s suite-seconds={cpu:.0f} jobs={a.jobs}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
