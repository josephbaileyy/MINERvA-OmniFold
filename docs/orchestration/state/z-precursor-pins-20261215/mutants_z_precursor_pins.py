#!/usr/bin/env python3
"""Mutants of the two guards the 2026-12-15 stale-pin fix added to nd-unfolding/tests/test_z_precursor.py.

    python3 -B mutants_z_precursor_pins.py --head SHA [--only ID,...] [--baseline-only]

Run it with an interpreter that has numpy: on omni-fleet /home/agent/miniconda3/bin/python3, never the bare python3.

Each mutant edits the test file's guard (``receipt_listing`` for the RECEIPT class, ``idiom_violation`` /
``temp_writers`` for the narrowed invisibility check) in ONE shared clone (``git clone --shared``) of a committed head
in a private temporary directory, never the live tree, and runs the whole test file there. The baseline (no mutant)
must pass first, with the same test count and skips in the clone as in the live tree, and no skips at all. A mutant is
KILLED when the tests fail, INVALID when its text does not occur exactly once, SURVIVED when they pass. The clone is
reset after each mutant and removed in a finally. Exit 0 only if every mutant is killed; 2 on a failed baseline; 3 if
any mutant survived or was invalid.

Not mutated, stated so the boundary is read: the pin assertions (the RECEIPT launcher set, the IDIOM_CALLERS set, the
counts 13/15). At the measured tree they hold, so removing one is equivalent until the population moves; that is what
a pin is.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
TEST = "nd-unfolding/tests/test_z_precursor.py"

MUTANTS = [
    ("rnohash", "RECEIPT: the last stage need not be a sha256sum",
     'return bool(re.fullmatch(r"(xargs(\\s+-0)?\\s+)?sha256sum", stages[-1]))', "return True"),
    ("rmid", "RECEIPT: any middle stage accepted",
     'if not all(re.fullmatch(r"sort(\\s+-[a-z]+)*", x) for x in stages[1:-1]):', "if False:"),
    ("rtarget", "RECEIPT: any redirect target accepted",
     'if not m or ">" in m.group(1) or not cls._RECEIPT_TARGET.match(m.group(2)):',
     'if not m or ">" in m.group(1):'),
    ("rsubst", "RECEIPT: substitutions and second commands accepted",
     'if "$(" in head or "`" in head or ";" in head or "&&" in head:', "if False:"),
    ("rexec", "RECEIPT: find -exec accepted",
     """f"-name '{pattern}'" not in stages[0] or "-exec" in stages[0]:""",
     """f"-name '{pattern}'" not in stages[0]:"""),
    ("rfind", "RECEIPT: the first stage need not be a find",
     'if len(stages) < 2 or not re.fullmatch(r"find\\s.*", stages[0]) or \\',
     "if len(stages) < 2 or \\"),
    ("iimport", "idiom: an import of a temp-writer is not contact",
     'contact += [f"imports {a.name}" for a in node.names if a.name.split(".")[0] in writers]', "pass"),
    ("ifrom", "idiom: a from-import of a temp-writer is not contact",
     'elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in writers:',
     "elif False:"),
    ("islab", "idiom: a slab stem in a string is not contact",
     "isinstance(node, ast.Constant) and isinstance(node.value, str) and \\", "False and \\"),
    ("iwriter", "idiom: a temp-writer's own listing is not contact",
     "if stem in writers:", "if False:"),
    ("iderive", "idiom: the temp-writer derivation finds nothing",
     "found.add(module.stem)", "pass"),
    ("iidioms", "idiom: rglob no longer counts as an idiom that sees temps",
     'EXCLUDED_IDIOMS = frozenset({"iterdir", "rglob", "scandir"})',
     'EXCLUDED_IDIOMS = frozenset({"iterdir", "scandir"})'),
]


def run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, **kw)


def suite(root, py):
    env = {k: v for k, v in os.environ.items()}
    t = tempfile.mkdtemp(prefix="zpm-t-", dir=os.environ.get("TMPDIR"))
    env.update(TMPDIR=t, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    try:
        r = run([py, "-B", "-m", "unittest", "-v", "tests.test_z_precursor"], cwd=Path(root) / "nd-unfolding",
                env=env, timeout=1200)
    finally:
        shutil.rmtree(t, ignore_errors=True)
    out = r.stdout + r.stderr
    m = re.search(r"^Ran (\d+) tests?", out, re.M)
    skips = sorted(set(re.findall(r"^(\S+ \([^)]*\)).*\.\.\. skipped", out, re.M)))
    failed = sorted(set(re.findall(r"^(?:FAIL|ERROR): (\S+)", out, re.M)))
    return r.returncode, int(m.group(1)) if m else -1, skips, failed


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--head", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--baseline-only", action="store_true")
    a = ap.parse_args(argv)
    py = sys.executable
    head = run(["git", "rev-parse", a.head], REPO).stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", head):
        print(f"BAD head {a.head!r}")
        return 2
    only = set(filter(None, a.only.split(",")))
    unknown = only - {m[0] for m in MUTANTS}
    if unknown:
        print(f"BAD --only {sorted(unknown)}")
        return 2
    base = tempfile.mkdtemp(prefix="mut-zp-", dir=os.environ.get("TMPDIR"))
    try:
        clone = Path(base) / "c"
        r = run(["git", "clone", "-q", "--shared", "--no-checkout", str(REPO), str(clone)], base)
        if r.returncode:
            print("BAD clone", r.stderr[-300:])
            return 2
        r = run(["git", "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", head], clone)
        if r.returncode:
            print("BAD checkout", r.stderr[-300:])
            return 2
        rc, n, skips, failed = suite(clone, py)
        lrc, ln, lskips, _ = suite(REPO, py)
        print(f"baseline head={head} rc={rc} tests={n} failed={failed}")
        print(f"baseline census: clone ({n}, {skips}), live ({ln}, {lskips})")
        if rc != 0 or n <= 0 or (n, skips) != (ln, lskips) or skips:
            print("BASELINE BAD")
            return 2
        print("BASELINE PASS")
        if a.baseline_only:
            return 0
        path = clone / TEST
        orig = path.read_text()
        killed = survived = invalid = 0
        for mid, what, old, new in MUTANTS:
            if only and mid not in only:
                continue
            if orig.count(old) != 1:
                print(f"{mid}\tINVALID\tthe text occurs {orig.count(old)} times\t{what}")
                invalid += 1
                continue
            path.write_text(orig.replace(old, new))
            try:
                rc, n, _, failed = suite(clone, py)
            finally:
                path.write_text(orig)
            if rc != 0:
                print(f"{mid}\tKILLED\trc={rc} by={','.join(f.split('.')[-1] for f in failed) or '(rc only)'}\t{what}")
                killed += 1
            else:
                print(f"{mid}\tSURVIVED\ttests passed ({n})\t{what}")
                survived += 1
        total = killed + survived + invalid
        print(f"mutants: {killed} killed, {survived} survived, {invalid} invalid, of {total}")
        return 0 if survived == invalid == 0 and total else 3
    finally:
        shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
