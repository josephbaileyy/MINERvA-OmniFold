#!/usr/bin/env python3
"""Mutants of make_config_u1c.py, fill_connect_u1.py's uc phase and uc_schedule.py, each run against
test_make_config_u1c.py.

The builder needs a clean, committed checkout, so each mutant is one anchored replacement (exactly one occurrence)
committed on a throwaway clone of HEAD; the clone's own test file then re-clones that commit and builds. The live
tree is never edited. The unmutated clone must pass first (the baseline). A mutant is KILLED when a named test, or
the module setup (the builder refusing to build), fails; a loader error is BROKEN and counts against the run.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT)
B, F, S = "make_config_u1c.py", "fill_connect_u1.py", "uc_schedule.py"

MUTANTS = {
    "NUMERICS_AT_U_A_PIN": (B, 'PINS = {"s5p_numerics.py": S1_PIN,', 'PINS = {"s5p_numerics.py": "abdc88c5",'),
    "NO_ABSENT_DENOM": (B, "            absent.append(f\"{mu1.BANK}/{tag}_denom_nd.npy\")", "            pass"),
    "DETECTOR_AS_BANK_KEYS": (B, 'files += [f"{mu1.DET}/{tag}_{k}.npy" for k in ("wt", "wr", "denom_nd", "bkgw")]',
                              'files += [f"{mu1.DET}/{tag}_{k}.npy" for k in ("wt", "wr", "tdw", "bkgw")]'),
    "BKG_TOOL_UNDER_U_A": (B, "    st.update(tool=f\"{hd}/nd-unfolding/s5c_dump_bkg.py\", tool_cwd=hd)\n", ""),
    "SEED_HALVES_SWAPPED": (B, "for s in (45, 48, 51, 54) for h in (0, 1)]", "for s in (45, 48, 51, 54) for h in (1, 0)]"),
    "SEED_OUTPUT_NAME": (B, 'outs = [f"{od}/{tag}_b{b}_j{j}.npz"', 'outs = [f"{od}/{tag}_b{j}_j{b}.npz"'),
    "TASKS_SHA_UNCHECKED": (B, "        if want != [got]:\n", "        if False:\n"),
    "JOB_LOG_UNCHECKED": (B, '        if f" deploy={DEPLOY_HIST} pin={head} " not in first:\n', "        if False:\n"),
    "ROOT_UNDER_U_A": (B, 'ROOT_C = f"{P}/eav139-u1c"', 'ROOT_C = f"{P}/eav139-u1a"'),
    "LANE_NS_SHARED": (B, '    ns = f"{root}/lane{k}"', '    ns = f"{root}/lane0"'),
    "WAVES_UNBOUNDED": (F, 'int(v["PAR"]) * int(v.get("WAVES", "1"))', 'int(v["PAR"]) * 100'),
    "FILL_REGEX_ONE_DIGIT": (F, 'rf"config-{phase}-lane\\d+\\.json"', 'rf"config-{phase}-lane\\d\\.json"'),
    "UC_LIMIT_SHORT": (F, '"LIMIT": "12:00:00",', '"LIMIT": "04:00:00",'),
    # read uc-r1 MAJOR 1: the exact lane set, the family/ns binding and the launch order
    "FILL_SET_UNCHECKED": (F, "    if sorted(found) != sorted(configs):\n", "    if False:\n"),
    "FILL_FAMILY_UNCHECKED": (F, '        if c.get("family") != f"lane{k}" or c.get("ns") != f"{v[\'ROOT\']}/lane{k}":\n',
                              "        if False:\n"),
    "FILL_LEXICAL_ORDER": (F, 'configs = [f"config-{phase}-lane{k}.json" for k in range(n_lanes)]',
                           'configs = sorted(f"config-{phase}-lane{k}.json" for k in range(n_lanes))'),
    # read uc-r1 MAJOR 2: the schedule's headroom gate and its unit costs
    "SCHEDULE_ALWAYS_OK": (S, "    ok = span * HEADROOM <= limit\n", "    ok = True\n"),
    "SCHEDULE_NO_HEADROOM": (S, "    ok = span * HEADROOM <= limit\n", "    ok = span <= limit\n"),
    "SCHEDULE_UNIVERSE_AT_UNFOLD_COST": (S, '    unit = uni if rr[0]["tool"].endswith("/s5p_universe.py") else unf\n',
                                         "    unit = unf\n"),
}


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, **kw)


def run_tests(clone: Path) -> tuple[int, str]:
    p = subprocess.run([sys.executable, "-B", "-m", "unittest", "-f", "test_make_config_u1c"], cwd=clone / REL,
                       capture_output=True, text=True, timeout=1800)
    first = next((l for l in p.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))), "")
    return p.returncode, first


def main() -> int:
    head = git(WT, "rev-parse", "HEAD", check=True).stdout.strip()
    with tempfile.TemporaryDirectory(prefix="u1c-mut-") as tmp:
        clone = Path(tmp) / "repo"
        subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
        git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
        rc, first = run_tests(clone)
        print(f"BASELINE head={head} rc={rc} {first}", flush=True)
        if rc != 0:
            return 1
        bad = 0
        for name, (fn, old, new) in MUTANTS.items():
            p = clone / REL / fn
            text = p.read_text()
            n = text.count(old)
            if n != 1:
                print(f"{name} ANCHOR count={n}", flush=True)
                bad += 1
                continue
            p.write_text(text.replace(old, new))
            git(clone, "-c", "user.name=mutant", "-c", "user.email=m@m", "commit", "-q", "-am", name, check=True)
            rc, first = run_tests(clone)
            git(clone, "-c", "advice.detachedHead=false", "checkout", "-q", head, check=True)
            loader = "_FailedTest" in first
            state = ("KILLED" if first and not loader else "BROKEN") if rc != 0 else "SURVIVED"
            bad += state != "KILLED"
            print(f"{name} {state} {first}", flush=True)
        print(f"{len(MUTANTS) - bad}/{len(MUTANTS)} killed", flush=True)
        return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
