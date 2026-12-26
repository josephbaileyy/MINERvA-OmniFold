#!/usr/bin/env python3
"""Does the sparse deploy (login_t1.sh's CONE block) hold every repository file the pilot and the main chain import or
open? A missing file would stop a job on the cluster, so each check fails on the first one outside the cone.

    python3 -B cone_check.py static             (about 10 s; test_t1_fleet.Cone runs it)
    python3 -B cone_check.py trace              (Linux with strace, a few minutes; its receipt is in receipts/)
    python3 -B cone_check.py compare <old>      the sha256 at <old> and at DEPLOY_M of every file the jobs use, and which differ

Both make a real sparse checkout of DEPLOY_M from this checkout's objects, with the login's own cone, in a temporary
directory that is removed at the end. Run with an interpreter that has numpy.

static:
  bound    every bound file is there;
  import   every module the job's programs import, at any depth and also inside functions, is there or is not a repo file;
  name     every str, Path, tuple, dict and default argument in those modules, after import (so joined paths too), and
           every string in their code: what names a file or folder of DEPLOY_M is there, or is in NOT_OPENED with a reason;
  queue    fs4_t1_queue.py runs there and writes the committed queue; every relative path in a queue row is there;
  read     the committed records the rows, the manifest and the readout read are read there by the programs' own functions
           (code_digests hashes a file of 2d-unfolding while a row runs; the test suites replace that function).
trace:
  the T1 suites run in the checkout (plus the tests' own folders) under strace: no file of DEPLOY_M under it was sought and
  not found, and no folder that a program listed lacks an entry.
Paths under s5p state are counted, never printed (the director, 2026-12-17).
"""
from __future__ import annotations

import ast
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import make_t1_fleet as mk  # noqa: E402

M = mk.DEPLOY_M
#: what the two jobs run: the pilot's and the runner's programs, and the runner's own `import s5c_coverage, s1_assemble`
ENTRIES = ("fs4_t1_queue", "fs4_t1_pilot", "fs4_t1_entry", "fs4_t1_members", "fs4_t0_entry", "fs4_t0_queue",
           "estimator_stability_probe", "s5e_candidate", "fs4t1_manifest", "fs4t1_readout", "fs4t1_tie_check", "s5c_coverage", "s1_assemble")
#: where a module of the repo may lie: the programs' sys.path entries, and the other code folders, so that a name found
#: only in one of those is reported
CODE_DIRS = ("nd-unfolding", "2d-unfolding", "unbinned_unfolding/python", "nd-unfolding/pv-ladder", "nd-unfolding/tests",
             "nd-unfolding/ensemble", "3d-unfolding", "lib", "scripts", "")
#: imported only by a module that imports ROOT first, which no lane environment has: read as text, never imported here
NEEDS_ROOT = {"omnifold", "unfold_nd_omnifold_unbinned", "unfold_2d_omnifold_unbinned"}
NOT_OPENED = {
    "3d-unfolding": "xsec_nd's own self-test reads xsec_3d.py there; no T1 program calls it",
    "publication": "the word (project_cov_nd's run class), not the folder",
    "nd-unfolding/products": "the word: the pilot's and the queue's products/ is a folder under their own root",
    "nd-unfolding/active_universe_5d/standard/candidate": "a P4 product folder p4_lib names; no T1 program calls that code",
    f"{mk.STATE}/s5p/stage3/f4": "the help text of fd_f0_regrade's --d16-dir; T1 imports that module and never runs its main",
}
#: folders only the tests read (never part of the deploy)
TEST_ONLY = ("nd-unfolding/tests", f"{mk.ENS}/fs4-t1-fleet-20261220/receipts/fetch-main-20261222T104714Z",
             f"{mk.ENS}/fs4-t1-fleet-20261220/receipts/fetch-pilot-20261223T052137Z")
SUITES = ("test_fs4_t1_entry", "test_fs4_t1_members", "test_fs4_t1_pilot", "test_fs4_t1_runner.T2Queue",
          "test_fs4_t1_runner.T2Build", "test_fs4t1_readout.L9Cli", "test_fs4t1_readout.L5Reading")


class Absent(SystemExit):
    pass


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)


def shown(p: str) -> str:
    return "<a path under s5p state>" if "/s5p/" in p else p


def checkout(dest: Path, cone) -> Path:
    """The login's deploy sequence on this checkout's objects."""
    for cmd, inp in ((["git", "clone", "-q", "--shared", "--no-checkout", mk.REPO, dest], None),
                     (["git", "-C", dest, "sparse-checkout", "set", "--cone", "--no-sparse-index", "--stdin"], "\n".join(cone) + "\n"),
                     (["git", "-C", dest, "-c", "advice.detachedHead=false", "checkout", "-q", "--detach", M], None)):
        r = run(cmd, input=inp)
        if r.returncode:
            raise SystemExit(f"cone_check: {cmd[1:4]}: {r.stderr.strip()[-300:]}")
    return dest


class Objects:
    """blobs and types at DEPLOY_M, by exact path (no tree listing)"""

    def __init__(self):
        self.p = subprocess.Popen(["git", "-C", str(mk.REPO), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.got = {"": ("tree", b"")}

    def __call__(self, path: str):
        if path not in self.got:
            self.p.stdin.write(f"{M}:{path}\n".encode())
            self.p.stdin.flush()
            h = self.p.stdout.readline()
            if h.endswith(b" missing\n"):
                self.got[path] = None
            else:
                _, kind, n = h.split()
                self.got[path] = (kind.decode(), self.p.stdout.read(int(n) + 1)[:-1])
        return self.got[path]

    def close(self):
        self.p.stdin.close()
        self.p.stdout.close()
        self.p.wait()


def closure(obj) -> dict:
    """{module: its path at DEPLOY_M} of ENTRIES and everything they import, at module level or inside a function"""
    mods, todo = {}, list(ENTRIES)
    while todo:
        m = todo.pop()
        if m in mods:
            continue
        rel = next((r for d in CODE_DIRS for r in (f"{d}/{m}.py".lstrip("/"), f"{d}/{m}/__init__.py".lstrip("/")) if obj(r)), None)
        mods[m] = rel
        if rel is None:
            continue
        for n in ast.walk(ast.parse(obj(rel)[1].decode())):
            if isinstance(n, ast.Import):
                todo += [a.name.split(".")[0] for a in n.names]
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                todo.append(n.module.split(".")[0])
    lost = [m for m in ENTRIES if mods[m] is None]
    if lost:
        raise SystemExit(f"cone_check: no module {lost} at DEPLOY_M")
    return {m: r for m, r in mods.items() if r}


#: run inside the checkout: import each module, print every string it holds that could be a repo path
NAMES = r'''
import importlib, json, os, sys, types
from pathlib import Path
top = Path(sys.argv[1]).resolve(); mods = json.loads(sys.argv[2])
sys.path[:0] = [str(top / d) for d in ("nd-unfolding", "nd-unfolding/pv-ladder", "2d-unfolding", "unbinned_unfolding/python")]
found, failed = {}, {}
def add(s, m):
    s = str(s).strip()
    if not s or len(s) > 400 or "\n" in s: return
    if s.startswith(str(top) + "/"): s = os.path.relpath(s, top)
    s = os.path.normpath(s)
    if s.startswith(("/", "..")) or s == ".": return
    for c in (s, "nd-unfolding/" + s): found.setdefault(c, set()).add(m)
def walk(o, m, d=0):
    if d > 6: return
    if isinstance(o, (str, Path)): add(o, m)
    elif isinstance(o, dict):
        for k, v in list(o.items()): walk(k, m, d + 1); walk(v, m, d + 1)
    elif isinstance(o, (list, tuple, set, frozenset)):
        for v in list(o): walk(v, m, d + 1)
    elif isinstance(o, types.FunctionType):
        for v in (o.__defaults__ or ()) + tuple((o.__kwdefaults__ or {}).values()): walk(v, m, d + 1)
        code(o.__code__, m)
    elif isinstance(o, (staticmethod, classmethod)): walk(o.__func__, m, d + 1)
    elif isinstance(o, type) and getattr(o, "__module__", "") == m:
        for v in vars(o).values(): walk(v, m, d + 1)
def code(c, m):
    for k in c.co_consts:
        if isinstance(k, types.CodeType): code(k, m)
        else: walk(k, m, 1)
for m in mods:
    try: mod = importlib.import_module(m)
    except Exception as e: failed[m] = "%s: %s" % (type(e).__name__, e); continue
    if not str(getattr(mod, "__file__", "")).startswith(str(top) + "/"): failed[m] = "imported from outside the checkout"; continue
    for k, v in list(vars(mod).items()):
        if not k.startswith("__"): walk(v, m)
json.dump({"found": {k: sorted(v) for k, v in found.items()}, "failed": failed}, sys.stdout)
'''

#: run inside the checkout: the programs' own reads of committed records
READS = r'''
import sys
from pathlib import Path
top = Path(sys.argv[1]).resolve(); sys.path.insert(0, str(top / "nd-unfolding"))
import estimator_stability_analyze as esa, fs4_manifest as M, fs4_readout as R, fs4_t0_entry as E, fs4t1_manifest as T
import fs4t1_readout as Rd, s5n_pseudo
n = 0
for what in (lambda: s5n_pseudo.code_digests(), lambda: E.roots(top), lambda: T.step3_pins(top), lambda: M.reused_pins(top),
             lambda: R.readout_staged(top), lambda: Rd.bound_code(top), lambda: Rd.o3_record(top),
             lambda: R.read_pinned(top, R.S5C_CONTRACT, R.S5C_CONTRACT_SHA256),
             lambda: R.read_pinned(top, R.H2_DEFINITION, R.H2_DEFINITION_SHA256),
             lambda: esa.cell_matrix(str(top / R.H2_DEFINITION)),
             lambda: R.read_pinned(top, R.SIGMA_RECEIPT, esa.SIGMA_RECEIPT_SHA256),
             lambda: R.read_pinned(top, R.DIAG_RECEIPT, R.DIAG_RECEIPT_SHA256),
             lambda: R.read_pinned(top, Rd.AMENDMENT3, Rd.AMENDMENT3_SHA256),
             lambda: R.read_pinned(top, Rd.STEP3_READ, Rd.STEP3_READ_SHA256)):
    got = what()
    assert got is not None and len(got), "an empty record"
    n += 1
print(n)
'''


def static(cone=None, out=print, used=None) -> list:
    """the problems; none is a pass. ``used``: a set that receives every file the jobs use, by path"""
    cone, bad, used = mk.CONE if cone is None else cone, [], set() if used is None else used
    base = Path(tempfile.mkdtemp(prefix="t1-cone-")).resolve()
    obj = Objects()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1")
    try:
        top = checkout(base / "deploy", cone)
        n = sum(1 for _ in top.rglob("*") if ".git" not in _.relative_to(top).parts)
        out(f"deploy commit {M}: {len(cone)} folders, {n} files and folders beside .git")
        here = lambda rel: os.path.lexists(top / rel)  # noqa: E731
        lost = [f for f in mk.BOUND if not here(f)]
        bad += [f"bound: {shown(f)}" for f in lost]
        out(f"bound: {len(mk.BOUND) - len(lost)} of {len(mk.BOUND)} there")
        mods = closure(obj)
        lost = {m: r for m, r in mods.items() if not here(r)}
        bad += [f"import: {m} is {r}" for m, r in sorted(lost.items())]
        out(f"import: {len(mods) - len(lost)} of {len(mods)} repo modules there")
        r = run([sys.executable, "-B", "-c", NAMES, top, json.dumps(sorted(set(mods) - NEEDS_ROOT))], env=env, cwd=base)
        if r.returncode:
            return bad + [f"name: {r.stderr.strip()[-300:]}"]
        doc = json.loads(r.stdout)
        bad += [f"import: {m} does not import there: {w}" for m, w in sorted(doc["failed"].items())]
        named = doc["found"]
        for m in sorted(NEEDS_ROOT & set(mods)):   # as text
            for x in ast.walk(ast.parse(obj(mods[m])[1].decode())):
                if isinstance(x, ast.Constant) and isinstance(x.value, str) and re.fullmatch(r"[\w./+-]{2,300}", x.value):
                    for c in (os.path.normpath(x.value), "nd-unfolding/" + os.path.normpath(x.value)):
                        if not c.startswith(("/", "..")):
                            named.setdefault(c, []).append(m)
        at_m = sorted(k for k in named if obj(k))
        used |= set(mk.BOUND) | set(mods.values()) | {k for k in at_m if obj(k)[0] == "blob"}
        absent = [k for k in at_m if not here(k)]
        bad += [f"name: {shown(k)} ({', '.join(sorted(set(named[k])))})" for k in absent if k not in NOT_OPENED]
        bad += [f"name: NOT_OPENED lists {k}, which is there or is not named" for k in NOT_OPENED
                if k not in absent and cone is mk.CONE]
        out(f"name: {len(at_m)} files and folders of the commit named; {len(absent)} not there, "
            f"{sum(k in NOT_OPENED for k in absent)} of them never opened (NOT_OPENED)")
        q = base / "queue"
        r = run([sys.executable, "-B", "nd-unfolding/fs4_t1_queue.py", "--root", root(), "--out", q], env=env, cwd=top)
        if r.returncode:
            miss = re.search(re.escape(str(top)) + r"/([^'\"]+)", r.stderr)
            bad.append(f"queue: rc {r.returncode}, {shown(miss[1]) if miss else r.stderr.strip()[-200:]}")
        else:
            c = run(["sha256sum", "--strict", "-c", top / "nd-unfolding/fs4_t1_queue.sha256"], cwd=q)
            toks = {t for f in q.glob("*.tsv") for line in f.read_text().splitlines() for t in re.split(r"[\t =]", line)
                    if t and not t.startswith(("/", "-", ".")) and len(t) < 300 and obj(t)}
            used |= {t for t in toks if obj(t)[0] == "blob"}
            lost = sorted(t for t in toks if not here(t))
            bad += [f"queue: a row names {shown(t)}" for t in lost]
            if c.returncode:
                bad.append("queue: not the committed queue")
            out(f"queue: {len(c.stdout.splitlines())} files, rc {c.returncode}; the rows name {len(toks)} repo paths, {len(lost)} not there")
        r = run([sys.executable, "-B", "-c", READS, top], env=env, cwd=base)
        if r.returncode:
            miss = re.search(re.escape(str(top)) + r"/([^'\"]+)", r.stderr.strip().splitlines()[-1])
            bad.append(f"read: {shown(miss[1]) if miss else r.stderr.strip()[-200:]}")
        else:
            out(f"read: {r.stdout.strip()} reads of committed records by the programs' own functions")
    finally:
        obj.close()
        shutil.rmtree(base, ignore_errors=True)
    return bad


def root() -> str:
    return re.search(r"^OUT=(/\S+)$", mk.LOGIN.read_text(), re.M)[1]


def trace(out=print) -> list:
    bad, base = [], Path(tempfile.mkdtemp(prefix="t1-cone-")).resolve()
    obj = Objects()
    try:
        top = checkout(base / "deploy", sorted(set(mk.CONE) | set(TEST_ONLY)))
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", TMPDIR=str(base))
        jobs = []
        for s in SUITES:
            log = open(base / f"{s}.log", "w")
            jobs.append((s, subprocess.Popen(
                ["strace", "-f", "-qq", "-y", "--seccomp-bpf", "-s", "1000", "-e", "trace=%file", "-o", str(base / f"{s}.st"),
                 sys.executable, "-B", "-m", "unittest", s], cwd=top / "nd-unfolding/tests", env=env, stdin=subprocess.DEVNULL,
                stdout=log, stderr=log)))
        named, listed = collections.defaultdict(set), set()
        for s, p in jobs:
            rc, last = p.wait(), (base / f"{s}.log").read_text().strip().splitlines()
            ran = next((x for x in last if x.startswith("Ran ")), "no test ran")
            out(f"suite {s}: rc {rc}, {ran.split(' in ')[0]}, {last[-1]}")
            if rc or ran.startswith(("no", "Ran 0")):
                bad.append(f"trace: {s} rc {rc}")
            with open(base / f"{s}.st", "rb") as fh:
                for line in fh:
                    for g in re.findall(rb'"((?:[^"\\]|\\.)*)"', line)[:2]:
                        p_ = os.path.normpath(g.decode("utf8", "replace"))
                        if p_.startswith(str(top) + "/") and not p_.startswith(str(top) + "/.git"):
                            named[p_[len(str(top)) + 1:]].add(s)
                            if b"O_DIRECTORY" in line:
                                listed.add(p_[len(str(top)) + 1:])
        at_m = [k for k in named if obj(k)]
        lost = sorted(k for k in at_m if not os.path.lexists(top / k))
        bad += [f"trace: {shown(k)} was sought and is not there ({', '.join(sorted(named[k]))})" for k in lost]
        out(f"trace: {len(at_m)} files and folders of the commit touched, {len(lost)} not there")
        code = 0
        for d in sorted(listed):
            r = run(["git", "-C", mk.REPO, "cat-file", "-p", f"{M}:{d}"])
            gone = [x for x in (y.split("\t")[1] for y in r.stdout.splitlines()) if not os.path.lexists(top / d / x)] \
                if r.returncode == 0 and (obj(d) or ("",))[0] == "tree" else []
            if gone and d == "nd-unfolding" and not any(g.endswith(".py") for g in gone):
                code = len(gone)   # python's import system lists a sys.path folder; only subfolders are absent
            elif gone:
                bad.append(f"trace: {shown(d)} was listed and lacks {len(gone)} entries")
        out(f"trace: {len(listed)} folders listed; nd-unfolding, on sys.path, lacks {code} subfolders and no module")
    finally:
        obj.close()
        shutil.rmtree(base, ignore_errors=True)
    return bad


def compare(old: str, out=print) -> list:
    """every file the jobs use, at ``old`` and at DEPLOY_M: the bound files, the import closure, the files the modules
    name and the files the queue's rows name"""
    used, diff = set(), []
    bad = static(out=lambda *_: None, used=used)
    out(f"# old {old}")
    out(f"# new {M}")
    out("state\tsha256_old\tsha256_new\tpath")
    hidden = [0, 0]
    for f in sorted(used):
        a, b = (subprocess.run(["git", "-C", str(mk.REPO), "cat-file", "blob", f"{c}:{f}"], capture_output=True) for c in (old, M))
        a, b = (hashlib.sha256(x.stdout).hexdigest() if x.returncode == 0 else "-" for x in (a, b))
        if a != b:
            diff.append(f)
        if "/s5p/" in f:
            hidden[a != b] += 1
        else:
            out(f"{'same' if a == b else 'DIFFERS'}\t{a}\t{b}\t{f}")
    out(f"# files under s5p state, not listed: {hidden[0]} same, {hidden[1]} differ")
    out(f"# {len(used)} files used: {len(used) - len(diff)} same, {len(diff)} differ")
    return bad


def main(argv) -> int:
    if len(argv) == 2 and argv[0] == "compare" and re.fullmatch(r"[0-9a-f]{40}", argv[1]):
        bad = compare(argv[1])
        for b in bad:
            print("PROBLEM", b)
        return 1 if bad else 0
    if argv not in (["static"], ["trace"]):
        raise SystemExit("usage: cone_check.py static|trace|compare <40-hex commit>")
    bad = static() if argv == ["static"] else trace()
    for b in bad:
        print("PROBLEM", b)
    print(f"cone_check {argv[0]}: {'FAIL, ' + str(len(bad)) + ' problems' if bad else 'PASS'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
