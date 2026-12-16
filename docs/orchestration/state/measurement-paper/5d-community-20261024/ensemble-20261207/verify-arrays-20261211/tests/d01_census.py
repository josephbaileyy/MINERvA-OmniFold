"""D01 for the verify-arrays mutant runners: the mirror carries fleet-power/ whole, and every baseline is censused.

DIR-RULING-MIRROR-FLEETPOWER-20261214: since #2167 a copy-built mutant mirror that lacks docs/orchestration/fleet-power/
can crash before any mutant (fill_verify_pins.py loads fleet-power/render_power.py). Fix: copy fleet-power/ whole.
fleet_power_whole() checks that the extracted mirror holds exactly the files `git ls-tree` lists there at the rev.

DIR-RULING-POWER-SKIP-20261214: a skipped test passes, so a baseline whose tests skip proves nothing. gate() runs each
suite directly in the mirror (its "Ran N"), then loads it with unittest's loader in the mirror and in the live package
dir. The baseline is BAD if the direct run's "Ran N" is not the loader's count, if any skip is the fleet power
predicate's, or if the mirror's skips (test id, reason) differ from the live dir's. The form is the copy runner's
(copy-20261209/mutants_ensemble_copy.py, f328a465), shared here by the four harnesses of this package's 7 runners.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

FLEET_POWER = "docs/orchestration/fleet-power"
POWER_SKIP = "power predicate refuses"
CENSUS_CODE = """
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
t = __import__(sys.argv[2])
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
n = len(flat(suite))
with open(os.devnull, "w") as dn:
    sys.stdout = dn
    r = unittest.TextTestRunner(stream=dn, verbosity=0).run(suite)
    sys.stdout = sys.__stdout__
print(json.dumps({"loader": n, "skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ok": r.wasSuccessful()}))
"""


def fleet_power_whole(repo: Path, rev: str, root: Path):
    """None when root holds exactly the fleet-power/ files of rev; else why not."""
    out = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", rev, FLEET_POWER + "/"],
                         capture_output=True, text=True)
    want = set(out.stdout.split("\n")) - {""}
    if out.returncode != 0 or not want:
        return f"rev {rev[:12]} lists no {FLEET_POWER}/ files"
    base = root / FLEET_POWER
    have = {p.relative_to(root).as_posix() for p in base.rglob("*") if p.is_file() or p.is_symlink()} \
        if base.is_dir() else set()
    if have != want:
        return (f"the mirror's {FLEET_POWER}/ is not rev's: missing {sorted(want - have)[:3]}, "
                f"extra {sorted(have - want)[:3]}")
    return None


def census(pkg: Path, test_rel: str, env, timeout: int):
    """(loader count, {(test id, reason)}) for one suite (test_rel from pkg), or None if its run failed."""
    test = pkg / test_rel
    try:
        r = subprocess.run([sys.executable, "-B", "-c", CENSUS_CODE, str(test.parent), test.stem],
                           capture_output=True, text=True, timeout=timeout, env=env, cwd=str(pkg))
    except subprocess.TimeoutExpired:
        return None
    try:
        d = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return None
    if r.returncode != 0 or not isinstance(d, dict) or not d.get("ok"):
        return None
    return d["loader"], {tuple(x) for x in d["skipped"]}


def direct_ran(pkg: Path, test_rel: str, env, timeout: int):
    """The "Ran N" counts of one direct run of the suite (no -f), or None if it failed or timed out."""
    try:
        r = subprocess.run([sys.executable, "-B", str(pkg / test_rel)], capture_output=True, text=True,
                           timeout=timeout, env=env, cwd=str(pkg))
    except subprocess.TimeoutExpired:
        return None
    return re.findall(r"(?m)^Ran (\d+) tests? in ", r.stderr) if r.returncode == 0 else None


def gate(copy_pkg: Path, live_pkg: Path, tests, env, timeout: int):
    """(None, lines) when every suite's baseline is a real one; else (why it is BAD, lines so far)."""
    lines = []
    for test_rel in tests:
        name = Path(test_rel).name
        ran = direct_ran(copy_pkg, test_rel, env, timeout)
        copy, live = census(copy_pkg, test_rel, env, timeout), census(live_pkg, test_rel, env, timeout)
        if ran is None or copy is None or live is None:
            return (f"{name}: a census run failed (direct {ran is not None}, mirror {copy is not None}, "
                    f"live {live is not None})"), lines
        if ran != [str(copy[0])]:
            return f"{name}: the direct run ran {ran} tests, the loader finds {copy[0]}", lines
        power = sorted(t for t, m in copy[1] | live[1] if POWER_SKIP in m)
        if power:
            return f"{name}: {len(power)} test(s) skip on the power predicate: {power[:3]}", lines
        if copy[1] != live[1]:
            return (f"{name}: the mirror's skips differ from the live dir's: extra {sorted(copy[1] - live[1])[:3]}, "
                    f"missing {sorted(live[1] - copy[1])[:3]}"), lines
        reasons = sorted({m for _, m in copy[1]})
        lines.append(f"BASELINE CENSUS {name}: Ran {copy[0]} = loader, {len(copy[1])} skip(s), mirror = live dir"
                     + (f"; skip reasons {reasons}" if reasons else ""))
    return None, lines
