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
