#!/usr/bin/env python3
"""Mutants for nd-unfolding/tests/test_a2_real_writer.py (gate (b), DIR-RULING-S3-GATEB-20261217).

Each mutant is one exact text replacement (its old text must occur exactly once) in ONE ``git archive`` copy of the
checkout's HEAD (every tracked Python file, ~62 MB; the chain imports code outside ``nd-unfolding``), never in the
live tree. After each mutant the file's original bytes are written back, and before every mutant the file's git blob
id is checked against HEAD's. The baseline (no mutant) must pass first. A mutant is
KILLED when the copied test exits nonzero within the time limit; SURVIVED when it exits 0; TIMEOUT or INVALID (the
mutated file does not compile) count as failures of this run. Exit 0 only if the baseline passes and every mutant is
KILLED.

KILLED means a BEHAVIOURAL kill: the test's FAIL/ERROR lines are parsed, each mutant's failing test ids are recorded,
and at least one must be a test other than the bound-sha256 pin (``SHA_ONLY``), which fails by itself on any edit of
ll5d_b.py. A nonzero exit with only that test failing is SHA-ONLY, a failure of this run (limitation-resolver's
owner read, MINOR 3).

Scope: the A2 override path of ens_ll5d_b.py (a2_plan, a2_override) and the real writer's stat path in ll5d_b.py.
stat_meta_checks' negative cases are test_ens_ll5d_b.py's, not this file's.

    python3 -B mutants_a2_real_writer.py --repo <checkout> --out <new dir>
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import py_compile
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

TEST = "nd-unfolding/tests/test_a2_real_writer.py"
PATHSPECS = (":(glob)**/*.py",)
LIMIT_S = 120
ENS = "nd-unfolding/ensemble/ens_ll5d_b.py"
CAP = "nd-unfolding/ensemble/ens_capture.py"
SHA_ONLY = frozenset({"RealModules.test_ll5d_b_is_byte_equal_to_its_bound_sha256"})
FAILED_LINE = re.compile(r"^(?:FAIL|ERROR): (\S+) \((?:__main__\.)?([\w.]+)\)", re.M)
WRT = "nd-unfolding/ll5d_b.py"

MUTANTS = (
    ("M01", ENS, "restore dropped", "    finally:\n        ll5d_b_mod.STAT_REPLICAS = before", "    finally:\n        pass"),
    ("M02", ENS, "restored to an equal copy, not the object", "ll5d_b_mod.STAT_REPLICAS = before",
     "ll5d_b_mod.STAT_REPLICAS = tuple(list(before))"),
    ("M03", ENS, "ids 1..2,001", "A2_IDS = tuple(range(1, 2001))", "A2_IDS = tuple(range(1, 2002))"),
    ("M04", ENS, "ids 1..1,999", "A2_IDS = tuple(range(1, 2001))", "A2_IDS = tuple(range(1, 2000))"),
    ("M05", ENS, "plan ignores the role", 'if a.role != "stat":\n        return {"override": False}',
     'if False:\n        return {"override": False}'),
    ("M06", ENS, "plan ignores the truth", "if a.truth not in A2_TRUTHS:", "if False:"),
    ("M07", ENS, "plan ignores the id range", "if any(b not in A2_IDS for b in ids):", "if False:"),
    ("M08", ENS, "override from id 50", "above = [b for b in ids if b > max(LL5D_IDS)]",
     "above = [b for b in ids if b >= max(LL5D_IDS)]"),
    ("M09", ENS, "no set-A check before the override", "if tuple(before) != LL5D_IDS:", "if False:"),
    ("M10", ENS, "override not applied", "ll5d_b_mod.STAT_REPLICAS = A2_IDS", "pass"),
    ("M11", ENS, "override applied whatever the plan", 'if not plan.get("override"):\n        yield\n        return',
     'if False:\n        yield\n        return'),
    ("M12", WRT, "writer's id check removed", "if b not in STAT_REPLICAS:", "if False:"),
    ("M13", WRT, "writer reads fd_1b_mc's constant, not its own", "if b not in STAT_REPLICAS:",
     "if b not in mc.STAT_REPLICAS:"),
    ("M14", WRT, "stat writes a truth operand",
     'arrays = {"xsec_flat": np.asarray(xs, float).ravel(order="C")}\n        meta.update(ev, stat_seed',
     'arrays = {"xsec_flat": np.asarray(xs, float).ravel(order="C"), "xtrue_flat": np.zeros(3)}\n'
     '        meta.update(ev, stat_seed'),
    ("M15", WRT, "bootstrap id shifted", "exp = mc.stat_experiment(inputs, bkg, r, ll5d.STAT_SEED[t], b)",
     "exp = mc.stat_experiment(inputs, bkg, r, ll5d.STAT_SEED[t], b + 1)"),
    ("M16", CAP, "call_writer installs the capture before the override (ExitStack order)",
     "            for cm in contexts:\n                stack.enter_context(cm)\n            stack.enter_context(c.installed())",
     "            stack.enter_context(c.installed())\n            for cm in contexts:\n                stack.enter_context(cm)"),
    ("M17", ENS, "run does not pass the override to call_writer", '(a2_override(mods["ll5d_b"], plan),)', "()"),
)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(repo: Path, *a) -> str:
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


def fresh_copy(repo: Path, head: str, base: Path) -> Path:
    d = Path(tempfile.mkdtemp(prefix="m-", dir=base))
    tar = d / "nd.tar"
    subprocess.run(["git", "-C", str(repo), "archive", "--format=tar", "-o", str(tar), head, *PATHSPECS], check=True)
    with tarfile.open(tar) as t:
        t.extractall(d, filter="data")
    tar.unlink()
    return d


def run_test(copy: Path) -> tuple[int | None, float, str, list[str]]:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}
    env.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-B", str(copy / TEST)], cwd=copy, env=env, capture_output=True, text=True,
                           timeout=LIMIT_S)
        text = r.stdout + r.stderr
        rc, tail = r.returncode, text.strip().splitlines()[-1:]
        failed = sorted({m.group(2) for m in FAILED_LINE.finditer(text)})
    except subprocess.TimeoutExpired:
        rc, tail, failed = None, ["TIMEOUT"], []
    return rc, round(time.time() - t0, 2), (tail[0] if tail else ""), failed


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if sys.version_info < (3, 11):   # FAILED_LINE reads "(__main__.Class.test)", unittest's form from 3.11 on; on an
        # older python group 2 would be the class alone, never SHA_ONLY, and a sha-only kill would pass (LR's NIT)
        print(f"MUTANTS REFUSED: python {platform.python_version()} < 3.11", file=sys.stderr)
        return 2
    if a.out.exists():
        print(f"MUTANTS REFUSED: {a.out} exists", file=sys.stderr)
        return 2
    if git(a.repo, "status", "--porcelain", "--untracked-files=no"):
        print("MUTANTS REFUSED: the checkout has tracked changes; mutants run on HEAD only", file=sys.stderr)
        return 2
    head = git(a.repo, "rev-parse", "HEAD")
    a.out.mkdir(parents=True)
    base = Path(tempfile.mkdtemp(prefix="a2mut-", dir=os.environ.get("TMPDIR")))
    rec = {"schema": "a2-real-writer-mutants/1", "head": head, "test": TEST, "limit_s": LIMIT_S,
           "python": platform.python_version(), "start_utc": now(), "baseline": None, "mutants": []}
    print(f"START {rec['start_utc']} head={head}", flush=True)
    copy = fresh_copy(a.repo, head, base)
    rc, sec, tail, failed = run_test(copy)
    rec["baseline"] = {"rc": rc, "seconds": sec, "tail": tail, "failed_tests": failed, "pass": rc == 0 and not failed}
    print(f"baseline rc={rc} {sec}s {tail}", flush=True)
    ok = rec["baseline"]["pass"]
    for mid, rel, what, old, new in (MUTANTS if ok else ()):
        f = copy / rel
        orig = f.read_bytes()
        want = git(a.repo, "rev-parse", f"{head}:{rel}")
        if git(a.repo, "hash-object", str(f)) != want:
            print(f"MUTANTS REFUSED: {rel} in the copy is not HEAD's before {mid}", file=sys.stderr)
            return 2
        text = orig.decode()
        n = text.count(old)
        row = {"id": mid, "file": rel, "what": what, "anchor_count": n,
               "old_sha256": hashlib.sha256(old.encode()).hexdigest()[:16]}
        if n != 1:
            row.update(verdict="INVALID", why=f"anchor occurs {n} times")
        else:
            f.write_text(text.replace(old, new))
            try:
                py_compile.compile(str(f), doraise=True, cfile=str(base / "c.pyc"))
            except py_compile.PyCompileError as exc:
                row.update(verdict="INVALID", why=f"compile: {exc.msg[:200]}")
            else:
                rc, sec, tail, failed = run_test(copy)
                behavioural = sorted(set(failed) - SHA_ONLY)
                verdict = ("TIMEOUT" if rc is None else "SURVIVED" if rc == 0
                           else "KILLED" if behavioural else "SHA-ONLY")
                row.update(rc=rc, seconds=sec, tail=tail, failed_tests=failed, behavioural_kills=len(behavioural),
                           verdict=verdict)
        f.write_bytes(orig)
        ok &= row["verdict"] == "KILLED"
        rec["mutants"].append(row)
        print(f"{mid} {row['verdict']} rc={row.get('rc')} behavioural={row.get('behavioural_kills')} {what}",
              flush=True)
    rec["end_utc"] = now()
    rec["killed"] = sum(r["verdict"] == "KILLED" for r in rec["mutants"])
    rec["total"] = len(MUTANTS)
    rec["pass"] = bool(ok and rec["killed"] == len(MUTANTS))
    (a.out / "mutants.json").write_text(json.dumps(rec, indent=1) + "\n")
    shutil.rmtree(base)
    print(f"END {rec['end_utc']} killed={rec['killed']}/{rec['total']} baseline={rec['baseline']['pass']} "
          f"pass={rec['pass']}", flush=True)
    return 0 if rec["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
