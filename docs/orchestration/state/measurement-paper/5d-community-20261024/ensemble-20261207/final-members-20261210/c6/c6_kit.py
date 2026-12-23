"""C6 testkit helpers (post-v2 cleanup; C6-TESTKIT-DESIGN.md on lane/launcher-inventory-20261211). TEST-ONLY.

Each live package's ``c6/`` holds its own copy of this file (design R6: nothing shared under ``nd-unfolding/``
until ``launchlib/v1``); the copies are byte-identical.

* ``bound_pins`` / ``assert_bound``: every blob the package's login pins (its ``<<'SUMS'`` heredocs) and the login
  and fetch scripts its connect pins (``SL_SHA`` / ``SF_SHA``) must equal those pins in the tree under test, so a
  C6 run proves it exercised the bytes the job will run (design R3).
* ``write_srun_shim``: K1, a recording ``srun`` placed first on PATH at run time (no tracked shell file, design R1).
* ``write_gnu_shims``: ``stat -c`` / ``find -printf`` for a non-GNU host, only the forms the fetch scripts use;
  anything else exits 97. On a GNU host they are not installed.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = next(p for p in PKG.parents if (p / "nd-unfolding").is_dir() and (p / "docs").is_dir())
PIN = re.compile(r"^([0-9a-f]{64})  (\S+)$")


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sums_pins(login: Path) -> dict[str, str]:
    """The ``<sha256>  <repo path>`` lines of every ``<<'SUMS'`` heredoc in ``login`` (as check_login_pins reads)."""
    pins, inside = {}, False
    for line in Path(login).read_text().splitlines():
        if re.search(r"<<\s*'?SUMS'?\s*$", line):
            inside = True
            continue
        if inside and line == "SUMS":
            inside = False
            continue
        if inside:
            m = PIN.match(line)
            if not m:
                raise AssertionError(f"{login.name}: a SUMS line is not '<sha256>  <path>': {line!r}")
            if m.group(2) in pins:
                raise AssertionError(f"{login.name}: {m.group(2)} is pinned twice")
            pins[m.group(2)] = m.group(1)
    if not pins:
        raise AssertionError(f"{login.name}: no SUMS block")
    return pins


def connect_pins(connect: Path) -> dict[str, str]:
    """{repo path of the login, repo path of the fetch: sha256} from ``SL=$HERE/x``/``SL_SHA=`` and ``SF``."""
    text = Path(connect).read_text()
    out = {}
    for k in ("SL", "SF"):
        names = re.findall(rf"^{k}=\$HERE/(\S+)$", text, re.M)
        shas = re.findall(rf"^{k}_SHA=([0-9a-f]{{64}})$", text, re.M)
        if len(names) != 1 or len(shas) != 1:
            raise AssertionError(f"{connect.name}: expected one {k}= and one {k}_SHA= line")
        out[(PKG / names[0]).relative_to(REPO).as_posix()] = shas[0]
    return out


def bound_pins(connect: str, login: str) -> dict[str, str]:
    return {**sums_pins(PKG / login), **connect_pins(PKG / connect)}


def assert_bound(connect: str, login: str, reads: tuple[str, ...] = ()) -> dict[str, str]:
    """Every pinned blob equals its pin; every repo path in ``reads`` is pinned. Raises AssertionError naming all."""
    pins = bound_pins(connect, login)
    bad = [f"{p}: {sha256(REPO / p) if (REPO / p).is_file() else 'missing'} != pin {s}"
           for p, s in sorted(pins.items()) if not (REPO / p).is_file() or sha256(REPO / p) != s]
    bad += [f"{p}: read by the test but not bound" for p in reads if p not in pins]
    if bad:
        raise AssertionError("C6 bound-file guard (design R3):\n  " + "\n  ".join(bad))
    return pins


SRUN_SHIM = r'''#!@PY@
"""C6 K1 recording srun (design §1 K1): parse the options against the drivers' grammar (unknown: exit 97); on
SHIM_GPU_NODE=1 a step without --gres=none exits 98; append one JSON line to SHIM_LOG; sleep SHIM_SLEEP; exit SHIM_RC,
or exec the payload when SHIM_EXEC=1."""
import json, os, re, sys, time
FLAGS = {"--exact", "--exclusive"}
VALUE = {"-c", "--mem", "--job-name", "-n", "-N"}
JOINED = re.compile(r"^(-n\d+|-c\d+|--(gres|cpu-bind|nodelist|nodes|ntasks|cpus-per-task|mem|job-name|exact)=.+)$")
t0 = time.time()
args, opts = sys.argv[1:], []
while args and args[0].startswith("-"):
    a = args.pop(0)
    if a in FLAGS or JOINED.match(a):
        opts.append(a)
    elif a in VALUE and args:
        opts += [a, args.pop(0)]
    else:
        sys.stderr.write(f"srun-shim: unknown option {a}\n"); sys.exit(97)
gpu = os.environ.get("SHIM_GPU_NODE") == "1"
refused = gpu and "--gres=none" not in opts
time.sleep(0 if refused else float(os.environ.get("SHIM_SLEEP", "0.5")))
with open(os.environ["SHIM_LOG"], "a") as fh:
    fh.write(json.dumps({"opts": opts, "payload": args, "t0": t0, "t1": time.time(), "pid": os.getpid(),
                         "refused": refused}) + "\n")
if refused:
    sys.stderr.write("srun-shim: a GPU-node step without --gres=none would take all the job's GPUs\n"); sys.exit(98)
if os.environ.get("SHIM_EXEC") == "1":
    os.execvp(args[0], args)
sys.exit(int(os.environ.get("SHIM_RC", "0")))
'''


def write_srun_shim(bindir: Path) -> Path:
    bindir.mkdir(parents=True, exist_ok=True)
    p = bindir / "srun"
    p.write_text(SRUN_SHIM.replace("@PY@", sys.executable))
    p.chmod(0o755)
    return p


def shim_rows(log: Path) -> list[dict]:
    return [json.loads(line) for line in Path(log).read_text().splitlines()] if Path(log).is_file() else []


def overlapping(rows: list[dict]) -> bool:
    """True iff every step of ``rows`` was running at one common instant (a wave launched concurrently)."""
    return bool(rows) and max(r["t0"] for r in rows) < min(r["t1"] for r in rows)


STAT_SHIM = r'''#!@PY@
"""GNU ``stat -c %h|%s FILE`` only (C6 tool shim for a non-GNU host); anything else exits 97."""
import os, sys
a = sys.argv[1:]
if len(a) != 3 or a[0] != "-c" or a[1] not in ("%h", "%s"):
    sys.stderr.write(f"stat-shim: unsupported {a}\n"); sys.exit(97)
st = os.lstat(a[2])
print(st.st_nlink if a[1] == "%h" else st.st_size)
'''

FIND_SHIM = r'''#!@PY@
"""GNU ``find ROOT -path ROOT/X -prune -o -type f -printf '%P\t%s\n'`` only (C6 tool shim); else exits 97."""
import os, sys
a = sys.argv[1:]
if len(a) != 9 or a[1] != "-path" or a[3:8] != ["-prune", "-o", "-type", "f", "-printf"] or a[8] != "%P\\t%s\\n":
    sys.stderr.write(f"find-shim: unsupported {a}\n"); sys.exit(97)
root, prune = a[0], a[2]
for d, dirs, files in os.walk(root):
    dirs[:] = [x for x in dirs if os.path.join(d, x) != prune]
    for f in files:
        p = os.path.join(d, f)
        if os.path.isfile(p) and not os.path.islink(p):
            print(f"{os.path.relpath(p, root)}\t{os.lstat(p).st_size}")
'''


def gnu_host() -> bool:
    r = subprocess.run(["stat", "-c", "%h", "/"], capture_output=True, text=True)
    return r.returncode == 0 and shutil.which("sha256sum") is not None


def write_gnu_shims(bindir: Path) -> bool:
    """Install the stat/find shims unless this host is GNU. Returns True if installed."""
    if gnu_host():
        return False
    bindir.mkdir(parents=True, exist_ok=True)
    for name, body in (("stat", STAT_SHIM), ("find", FIND_SHIM)):
        p = bindir / name
        p.write_text(body.replace("@PY@", sys.executable))
        p.chmod(0o755)
    return True


# ------------------------------------------------------------------------------------------------ the mutant runner
# A C6 test starts with the bound-file guard, so an edit to a bound blob is killed by the guard alone and proves
# nothing about the behaviour test. Each mutation therefore RE-PINS what it edits in the scratch tree (the login's
# SUMS line; the connect's SL/SF_SHA for a login or fetch, and for a login whose SUMS changed): it plays a bad change
# that was merged with its pins updated, the 12-10/11 failure class. A GUARD mutation (repin=False) checks the guard.
# The runner never touches the tree it lives in: it works in a separate clean worktree at an expected head (made by
# new_wt.sh), restores it with ``git checkout -- .`` after every mutation, and refuses to start or end dirty.
LOGINS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/ll5d_login.sh",
          "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/login_f.sh")
CONNECTS = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/connect_ll5d.sh",
            "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/connect_f.sh")


def _git(tree: Path, *args) -> str:
    r = subprocess.run(["git", "-C", str(tree), *args], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} rc {r.returncode}: {r.stderr.strip()}")
    return r.stdout


def _clean(tree: Path) -> bool:
    return _git(tree, "status", "--porcelain", "--untracked-files=all") == ""


def repin(tree: Path, rel: str, old: str, new: str) -> int:
    """Re-pin ``rel`` from ``old`` to ``new`` in the tree's ACTIVE logins and connects; returns the pins changed."""
    n = 0
    for login in LOGINS:
        p = tree / login
        text = p.read_text()
        line = f"{old}  {rel}\n"
        if line in text:
            before = sha256(p)
            p.write_text(text.replace(line, f"{new}  {rel}\n"))
            n += 1 + repin(tree, login, before, sha256(p))
    for connect in CONNECTS:
        p = tree / connect
        text = p.read_text()
        for k in ("SL", "SF"):
            m = re.search(rf"^{k}=\$HERE/(\S+)$", text, re.M)
            if m and (Path(connect).parent / m.group(1)).as_posix() == rel and f"{k}_SHA={old}\n" in text:
                text = text.replace(f"{k}_SHA={old}\n", f"{k}_SHA={new}\n")
                p.write_text(text)
                n += 1
    return n


def run_mutants(argv: list[str], mutations: list[tuple], test_files: tuple[str, ...]) -> int:
    """``--tree <clean worktree> --head <40 hex>``. Each mutation: (label, [(repo path, old, new), ...], repin,
    test file, test id or None). Exit 0 only if the baseline passes, every mutant is killed (its test exits nonzero),
    and the tree ends clean at the head. Prints one line per mutant and a summary."""
    import argparse
    import os
    import time
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", type=Path, required=True)
    ap.add_argument("--head", required=True)
    a = ap.parse_args(argv)
    tree = a.tree.resolve()
    if tree == REPO.resolve():
        raise SystemExit("REFUSED: the mutant tree is the tree this runner lives in")
    if _git(tree, "rev-parse", "HEAD").strip() != a.head or not re.fullmatch(r"[0-9a-f]{40}", a.head):
        raise SystemExit(f"REFUSED: {tree} is not at {a.head}")
    if not _clean(tree):
        raise SystemExit(f"REFUSED: {tree} is not clean")
    pkg = PKG.relative_to(REPO)
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
           "MKL_NUM_THREADS": "1"}

    def run(test, ident=None):
        cmd = [sys.executable, "-I", "-B", f"c6/{test}", *([ident] if ident else [])]
        return subprocess.run(cmd, cwd=tree / pkg, capture_output=True, text=True, env=env,
                              stdin=subprocess.DEVNULL, timeout=900)

    print(f"tree={tree} head={a.head} utc={time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}")
    ok = True
    for t in test_files:
        r = run(t)
        print(f"BASELINE {t} rc={r.returncode} {[x for x in r.stderr.splitlines() if x.startswith('Ran ')]}")
        ok &= r.returncode == 0
    if not ok:
        print("RESULT FAIL: the unmutated suite does not pass")
        return 1
    killed = 0
    try:
        for label, edits, do_repin, test, ident in mutations:
            try:
                for rel, old, new in edits:
                    p = tree / rel
                    text = p.read_text()
                    if text.count(old) != 1:
                        raise SystemExit(f"MUTANT CONFIG {label}: {rel} holds the old text {text.count(old)} times")
                    before = sha256(p)
                    p.write_text(text.replace(old, new))
                    if do_repin and repin(tree, rel, before, sha256(p)) == 0:
                        raise SystemExit(f"MUTANT CONFIG {label}: {rel} is pinned by no ACTIVE login or connect")
                r = run(test, ident)
                dead = r.returncode != 0
                killed += dead
                print(f"{'KILLED' if dead else 'SURVIVED'} rc={r.returncode} {test} {ident or '(whole file)'} :: {label}")
                ok &= dead
            finally:
                _git(tree, "checkout", "--", ".")
                if not _clean(tree):
                    raise SystemExit(f"RESTORE FAILED after {label}")
    finally:
        end_ok = _clean(tree) and _git(tree, "rev-parse", "HEAD").strip() == a.head
        print(f"END tree clean at head: {end_ok}")
    print(f"RESULT {'PASS' if ok and end_ok else 'FAIL'}: {killed}/{len(mutations)} killed")
    return 0 if ok and end_ok else 1
