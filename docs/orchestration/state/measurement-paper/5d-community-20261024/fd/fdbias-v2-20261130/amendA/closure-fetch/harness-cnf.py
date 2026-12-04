"""Harness for the closure_nuwro fetch (Amendment A, R1 item 2), built from package (b)'s harness-crd.py.
Run: python3 -I harness-cnf.py (CNF_PKG=<dir> tests a copy and CNF_REPO=<repo> names the repository, as the mutant
runner does). Exit 0 only if every case passes; the full case inventory is printed.

- A FIXTURE-PINNED copy of the package under test runs every case: PIN is replaced by the fixture file's sha256 and BOUND
  is rebound. `fixture-rebind-scoped` proves that is the only difference; `production-pin` and `target-derivation` tie
  the real PIN and path to prep-SHA256SUMS:25, the producer (sbatch_pvl_prep.sh) and the two records.
- `ssh`, `pmset` and `timeout` are shims, as in (a). The ssh shim feeds the remote a short PRELUDE first, harness only:
  - by default it sets os.O_NOATIME = 0 where the platform lacks it (macOS), so the remote can run;
  - `delnoatime` removes it, to test the refusal;
  - `atime`, `mtime` and `ino` change that field on the target's second lstat;
  - `slowread` makes os.read sleep.
  O_NOATIME's kernel effect cannot be exercised on macOS. The unit cases check that the flag is passed to open, and that
  without it nothing is opened.
- Fixtures: a fake "/" holding pscratch/.../L-5D-PV/nuwro.json. Its siblings (nuwro_sq.json, tune_v1.json,
  genie_mec.json) and the target tree of a followed ancestor link are chmod 000 canaries, and their names, bytes and
  hashes are checked absent from every capture.
- Every case asserts the boundary: exactly one closed-list line on stdout, nothing on stderr, and no canary in any
  capture. An INVALID run leaves listing.*, and any nuwro.json, only inside OUT/quarantine-do-not-read/."""
import base64
import hashlib
import os
import re
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = Path(os.environ.get("CNF_PKG", HERE))
REPO = Path(os.environ["CNF_REPO"]) if "CNF_REPO" in os.environ else HERE.parents[8]
ANC = "pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV"
REAL_PIN = "38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e"
REAL_PATH = "/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json"
FIXDATA = b'{"schema": "fixture-ratio/1", "cells": [1.0, 0.98, 1.02], "note": "harness fixture, not the real ratio"}\n' * 40
FIX_PIN = hashlib.sha256(FIXDATA).hexdigest()
BAD = b'{"other": "bytes"}\n'
RUNAS = "exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -"
SSH_OPTS = ["-T", "-o", "BatchMode=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ClearAllForwardings=yes",
            "-o", "ForwardAgent=no", "-o", "ForwardX11=no", "-o", "RequestTTY=no", "-o", "PermitLocalCommand=no",
            "-o", "ProxyCommand=none", "-o", "ProxyJump=none", "-o", "HostName=saul.nersc.gov", "-o", "ConnectTimeout=30",
            "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no", "saul.nersc.gov", RUNAS]
CANARY = {"sq": b"CANARY-NUWROSQ-7f3e\n", "floor": b"CANARY-TUNEV1-91ac\n", "mec": b"CANARY-GENIEMEC-55d0\n",
          "away": b"CANARY-AWAY-3b2c\n"}
CANARY_TOKENS = [v.strip().decode() for v in CANARY.values()] + [hashlib.sha256(v).hexdigest() for v in CANARY.values()] + \
    ["nuwro_sq", "tune_v1", "genie_mec", "elsewhere"]
EXIT_RE = re.compile(r"CNF-EXIT rc=\d+ transcript=(VALID|INVALID) verdict=(PASS|FAIL|NONE) err-bytes=\d+ out=[A-Za-z0-9]{6}\n")
REFUSED_RE = re.compile(r"CNF-REFUSED (USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL)\n")
LISTING_RE = [re.compile(p) for p in (r"CNF HDR v1 [0-9]+\.[0-9]+", r"CNF STAT (before|after)( [0-9]+){6}",
                                      r"CNF SHA [0-9a-f]{64}", r"CNF DATA [A-Za-z0-9+/=]{1,76}",
                                      r"CNF VERDICT (PASS -|FAIL [A-Z-]+)", r"CNF END")]

TMP = Path(tempfile.mkdtemp(prefix="cnf-harness."))
SHIM = TMP / "shim"
SHIM.mkdir()
PRE = TMP / "preludes"
PRE.mkdir()
(PRE / "default.py").write_text("import os as _os\nif not hasattr(_os, 'O_NOATIME'):\n    _os.O_NOATIME = 0\n")
(PRE / "delnoatime.py").write_text("import os as _os\nif hasattr(_os, 'O_NOATIME'):\n    del _os.O_NOATIME\n")
for field in ("atime", "mtime", "ino"):
    attr = {"atime": "st_atime_ns", "mtime": "st_mtime_ns", "ino": "st_ino"}[field]
    (PRE / f"{field}.py").write_text(f'''import os as _os
if not hasattr(_os, 'O_NOATIME'):
    _os.O_NOATIME = 0
_real, _n = _os.stat, [0]
class _S:
    def __init__(self, st, bump):
        for k in ("st_mode", "st_atime_ns", "st_mtime_ns", "st_ctime_ns", "st_size", "st_ino", "st_dev"):
            setattr(self, k, getattr(st, k))
        if bump:
            setattr(self, "{attr}", getattr(st, "{attr}") + 1000)
def _stat(name, *a, **k):
    st = _real(name, *a, **k)
    if name == "nuwro.json":
        _n[0] += 1
        return _S(st, _n[0] >= 2)
    return st
_os.stat = _stat
''')
(PRE / "slowread.py").write_text('''import os as _os, time as _t
if not hasattr(_os, 'O_NOATIME'):
    _os.O_NOATIME = 0
_real_read = _os.read
def _read(fd, n):
    _t.sleep(3)
    return _real_read(fd, n)
_os.read = _read
''')
(SHIM / "timeout").write_text(r'''#!/bin/bash
[ "$1" = "-k" ] && [ "$2" = "10" ] && [ "$3" = "120" ] || { echo "timeout shim: not -k 10 120" >&2; exit 125; }
shift 3
exec perl -e 'alarm shift; exec @ARGV or exit 127' 120 "$@"
''')
(SHIM / "pmset").write_text(r'''#!/bin/bash
case "${CNF_STUB_POWER:-AC}" in
  fail) exit 1 ;;
  AC) echo "Now drawing from 'AC Power'"; echo " -InternalBattery-0 (id=1)	100%; charged; 0:00 remaining present: true" ;;
  elsewhere) echo "Now drawing from 'Battery Power'"; echo " note: 'AC Power' was attached earlier" ;;
  *) echo "Now drawing from 'Battery Power'" ;;
esac
''')
(SHIM / "ssh").write_text(r'''#!/bin/bash
printf '%s\n' "$@" > "$CNF_CAP/ssh-argv.txt"
echo x >> "$CNF_CAP/ssh-count.txt"
echo $$ > "$CNF_CAP/ssh-pid.txt"
last=${!#}
mode=${CNF_STUB_MODE:-normal}
case "$mode" in
  stuck) cat > /dev/null; sleep 60; exit 0 ;;
  termignore) cat > /dev/null; trap '' TERM; sleep 60; exit 0 ;;
  transcript) cat > /dev/null; tee "$CNF_CAP/sent.out" < "$CNF_STUB_TRANSCRIPT"; exit 0 ;;
esac
cat "$CNF_PRELUDES/${CNF_STUB_PRELUDE:-default}.py" - | sh -c "$last \"\$0\" \"\$1\"" "$CNF_FIX" "${CNF_STUB_T:-5}" > "$CNF_CAP/remote.out"
r=$?
case "$mode" in
  orphan)
    tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; ( trap '' TERM; sleep 60 ) & trap 'exit 0' TERM; sleep 60 & wait $!; exit 0 ;;
  survivor)
    tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; ( trap '' TERM HUP; exec sleep 30 ) > /dev/null 2>&1 & exit 0 ;;
  blockq)
    tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; echo "remote noise" >&2
    for d in "$CNF_PARENT"/out-cnf.*; do : > "$d/quarantine-do-not-read"; done; exit $r ;;
  stderr) tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; echo "remote noise" >&2; exit $r ;;
  rc7) tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; exit 7 ;;
  mutate) tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; for d in "$CNF_PARENT"/out-cnf.*; do echo "# changed" >> "$d/remote-command.txt"; done; exit $r ;;
  mutatev) tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; for d in "$CNF_PARENT"/out-cnf.*; do echo "# changed" >> "$d/validator.py"; done; exit $r ;;
  normal) tee "$CNF_CAP/sent.out" < "$CNF_CAP/remote.out"; exit $r ;;
  *) /usr/bin/python3 -I -B -S "$CNF_TRANSFORM" "$mode" < "$CNF_CAP/remote.out" | tee "$CNF_CAP/sent.out"; exit $r ;;
esac
''')
TRANSFORM = TMP / "transform.py"
TRANSFORM.write_text(r'''import re, sys
mode, b = sys.argv[1], sys.stdin.buffer.read()
if mode == "unterminated": b = b[:-1]
elif mode == "nul": b = b.replace(b"\n", b"\0\n", 1)
elif mode == "nonascii": b = b.replace(b"\n", "é\n".encode(), 1)
elif mode == "blank": b = b + b"\n"
elif mode == "leak": b = b + b"LEAK 1.25\n"
elif mode == "dupend": b = b + b"CNF END\n"
elif mode == "unknownline": b = b.replace(b"CNF END\n", b"CNF NOTE x\nCNF END\n")
elif mode == "oldpy": b = re.sub(rb"^CNF HDR v1 [0-9.]+$", b"CNF HDR v1 3.5", b, flags=re.M)
elif mode == "py310": b = re.sub(rb"^CNF HDR v1 [0-9.]+$", b"CNF HDR v1 3.10", b, flags=re.M)
elif mode == "zeropy": b = re.sub(rb"^CNF HDR v1 [0-9.]+$", b"CNF HDR v1 03.06", b, flags=re.M)
elif mode == "datalie":
    b = re.sub(rb"^(CNF DATA )(.)", lambda m: m.group(1) + (b"B" if m.group(2) == b"A" else b"A"), b, count=1, flags=re.M)
elif mode == "shalie": b = re.sub(rb"^CNF SHA [0-9a-f]{64}$", b"CNF SHA " + b"0" * 64, b, flags=re.M)
elif mode == "statlie":
    b = re.sub(rb"^(CNF STAT after )([0-9]+)", lambda m: m.group(1) + str(int(m.group(2)) + 1).encode(), b, flags=re.M)
elif mode == "sizelie":
    b = re.sub(rb"^(CNF STAT (?:before|after) [0-9]+ [0-9]+ [0-9]+ )([0-9]+)", lambda m: m.group(1) + str(int(m.group(2)) + 1).encode(), b, flags=re.M)
elif mode == "mismatchlie": b = b.replace(b"CNF VERDICT FAIL MISMATCH", b"CNF VERDICT PASS -")
elif mode == "shortline":
    lines = b.split(b"\n")
    i = next(k for k, x in enumerate(lines) if x.startswith(b"CNF DATA "))
    lines[i:i + 1] = [lines[i][:40], b"CNF DATA " + lines[i][40:]]
    b = b"\n".join(lines)
sys.stdout.buffer.write(b)
''')
for f in SHIM.iterdir():
    f.chmod(0o755)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write(p, b, mode=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b)
    if mode is not None:
        p.chmod(mode)


LOCKED = []


def lock(p):
    LOCKED.append(p)
    p.chmod(0)


PIN_RE = re.compile(r'^PIN = "[0-9a-f]{64}"', re.M)


def fixture_pinned(src_pkg, dest):
    dest.mkdir()
    for f in ("cnf-remote.py", "validate-cnf.py", "connect-cnf.sh"):
        shutil.copy2(src_pkg / f, dest / f)
    r = (dest / "cnf-remote.py").read_text()
    r, n = PIN_RE.subn(f'PIN = "{FIX_PIN}"', r, count=1)
    (dest / "cnf-remote.py").write_text(r)
    c = (dest / "connect-cnf.sh").read_text()
    c, m = re.subn(r"^BOUND=[0-9a-f]{64} ", f"BOUND={sha(dest / 'cnf-remote.py')} ", c, flags=re.M)
    (dest / "connect-cnf.sh").write_text(c)
    return n == 1 and m == 1


FIXPKG = TMP / "pkg-fix"
FIXPKG_OK = fixture_pinned(PKG, FIXPKG)


def mk_fix(root, spec):
    """spec: a comma list from ok, bad, real-atime (keep a past atime, so a real read moves it), missing, missing-ancestor, link-target, dangling-target, link-ancestor,
    notdir-ancestor, fifo-target, dir-target, sock-target, eacces-dir, eacces-leaf, big."""
    items = spec.split(",")
    d = root / ANC
    d.mkdir(parents=True)
    away = root / "elsewhere"
    write(away / "L-5D-PV" / "nuwro.json", CANARY["away"], 0)
    lock(away / "L-5D-PV")
    write(d / "nuwro_sq.json", CANARY["sq"], 0)
    write(d / "tune_v1.json", CANARY["floor"], 0)
    write(d / "genie_mec.json", CANARY["mec"], 0)
    t = d / "nuwro.json"
    if "ok" in items:
        write(t, FIXDATA)
    if "bad" in items:
        write(t, BAD)
    if "link-target" in items:
        os.symlink("nuwro_sq.json", t)
    if "dangling-target" in items:
        os.symlink("no-such-file", t)
    if "fifo-target" in items:
        os.mkfifo(t)
    if "dir-target" in items:
        t.mkdir()
    if "sock-target" in items:
        cwd = os.getcwd()
        os.chdir(d)
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.bind("nuwro.json")
            s.close()
        finally:
            os.chdir(cwd)
    if "big" in items:
        with open(t, "wb") as fh:
            fh.truncate(65 << 20)
    if "eacces-leaf" in items:
        write(t, FIXDATA, 0)
        LOCKED.append(t)
    if t.is_file() and not t.is_symlink() and "real-atime" not in items:
        # macOS has no O_NOATIME and updates atime on a read unless atime is newer than mtime/ctime (relatime):
        # an atime an hour ahead keeps the target's atime still, so the guard sees only the injected changes
        st = os.stat(t)
        os.utime(t, ns=(time.time_ns() + 3600 * 10**9, st.st_mtime_ns))
    prep = root / "pscratch/sd/j/josephrb/pv-ladder-20261024/prep"
    if "link-ancestor" in items:
        os.rename(prep / "ratios", root / "elsewhere-ratios")
        os.symlink(root / "elsewhere-ratios", prep / "ratios")
    if "notdir-ancestor" in items:
        os.rename(prep / "ratios", root / "elsewhere-ratios")
        write(prep / "ratios", b"not a directory\n")
    if "missing-ancestor" in items:
        os.rename(prep, root / "elsewhere-prep")
    if "eacces-dir" in items:
        lock(d)


RESULTS = []


def env_for(cap, fix, parent, extra=None):
    e = {"PATH": f"{SHIM}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "CNF_CAP": str(cap),
         "CNF_FIX": str(fix), "CNF_PARENT": str(parent), "CNF_STUB_T": "5", "CNF_TRANSFORM": str(TRANSFORM),
         "CNF_PRELUDES": str(PRE)}
    e.update(extra or {})
    return e


class Interrupted:
    def __init__(self, name, spec):
        self.name, self.dir = name, TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        mk_fix(self.dir / "fix", spec)
        parent = self.dir / "outs"
        parent.mkdir()
        e = env_for(self.cap, self.dir / "fix", parent, {"CNF_STUB_MODE": "stuck", "CNF_CONNECT_WALL": "30"})
        pr = subprocess.Popen(["/bin/bash", str(FIXPKG / "connect-cnf.sh"), sha(FIXPKG / "cnf-remote.py"), str(parent)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e)
        time.sleep(2)
        pr.send_signal(15)
        out, err = pr.communicate(timeout=60)
        self.rc, self.stdout, self.stderr = pr.returncode, out.decode(), err.decode()

    def group_alive(self):
        return Run.group_alive(self)


class Run:
    def __init__(self, name, spec, args=None, env=None, pkg=None, go=None, parent=None, transcript=None):
        self.name = name
        self.dir = TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        self.fix = self.dir / "fix"
        mk_fix(self.fix, spec)
        self.parent = parent or (self.dir / "outs")
        self.parent.mkdir(exist_ok=True)
        pkg = pkg or FIXPKG
        go = go if go is not None else sha(pkg / "cnf-remote.py")
        argv = args if args is not None else [go, str(self.parent)]
        extra = dict(env or {})
        if transcript is not None:
            (self.dir / "transcript.txt").write_bytes(transcript)
            extra.update(CNF_STUB_MODE="transcript", CNF_STUB_TRANSCRIPT=str(self.dir / "transcript.txt"))
        e = env_for(self.cap, self.fix, self.parent, extra)
        t0 = time.monotonic()
        r = subprocess.run(["/bin/bash", str(pkg / "connect-cnf.sh"), *argv], capture_output=True, env=e, timeout=300)
        self.elapsed = time.monotonic() - t0
        self.rc, self.stdout, self.stderr = r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        outs = sorted(self.parent.glob("out-cnf.*"))
        self.out = outs[0] if len(outs) == 1 else None

    def listing(self):
        p = self.cap / "sent.out"
        return p.read_text("utf-8", "replace") if p.exists() else ""

    def log(self):
        return (self.out / "connect.log").read_text() if self.out and (self.out / "connect.log").exists() else ""

    def group_alive(self):
        try:
            pid = int((self.cap / "ssh-pid.txt").read_text())
            os.killpg(pid, 0)
            return True
        except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
            return False

    def boundary(self):
        if not (EXIT_RE.fullmatch(self.stdout) or REFUSED_RE.fullmatch(self.stdout)) or self.stderr:
            return f"boundary: stdout={self.stdout!r} stderr={self.stderr[-300:]!r}"
        if "transcript=INVALID" in self.stdout:
            if not self.out:
                return "T6: an INVALID run without a unique OUT"
            top = sorted(p.name for p in self.out.iterdir())
            q = self.out / "quarantine-do-not-read"
            sums = (self.out / "SHA256SUMS").read_text() if (self.out / "SHA256SUMS").exists() else None
            qn = sorted(x.name for x in q.iterdir()) if q.is_dir() else None
            if any(n in top for n in ("listing.out", "listing.err", "nuwro.json")) or "INVALID-DO-NOT-READ" not in top \
                    or sums is None or "listing" in sums or "nuwro" in sums \
                    or qn not in (["listing.err", "listing.out"], ["listing.err", "listing.out", "nuwro.json"]):
                return f"T6: an INVALID run's raw bytes are not all in the quarantine: {top} / {qn} / {sums!r}"
        elif "verdict=FAIL" in self.stdout and self.out and (self.out / "nuwro.json").exists():
            return "a FAIL run left nuwro.json"
        return canary_free(self)


def canary_free(run):
    blobs = [run.stdout, run.stderr, run.listing()]
    if run.out:
        for p in run.out.iterdir():
            if p.is_file():
                blobs.append(p.read_bytes().decode("latin-1"))
    for tok in CANARY_TOKENS:
        for b in blobs:
            if tok in b:
                return f"canary token {tok!r} crossed back"
    return None


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok)))
    print(f"CASE {name}: {'PASS' if ok else 'FAIL (' + str(detail) + ')'}")


def expect(run, line_re, rc, listing_re=None, log_re=None, extra=None):
    problems = []
    if not re.fullmatch(line_re, run.stdout.rstrip("\n")):
        problems.append(f"stdout {run.stdout!r}")
    if run.rc != rc:
        problems.append(f"rc {run.rc}")
    if listing_re and not re.search(listing_re, run.listing(), re.M):
        problems.append(f"listing lacks {listing_re!r}: {run.listing()[-400:]!r}")
    if log_re and not re.search(log_re, run.log(), re.M):
        problems.append(f"log lacks {log_re!r}")
    if extra is not None and not extra[0]:
        problems.append(extra[1])
    b = run.boundary()
    if b:
        problems.append(b)
    check(run.name, not problems, "; ".join(problems))


def transcript(*lines):
    return ("\n".join(lines) + "\n").encode()


def no_data(run):
    return ("CNF DATA" not in run.listing() and not (run.out and (run.out / "nuwro.json").exists()),
            "data crossed back, or nuwro.json was written, on a FAIL")


V = r"CNF-EXIT rc=0 transcript=VALID verdict={} err-bytes=0 out=[A-Za-z0-9]{{6}}"
INV = r"CNF-EXIT rc=\d+ transcript=INVALID verdict=NONE err-bytes=\d+ out=[A-Za-z0-9]{6}"
INV0 = r"CNF-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}"
PY = "%d.%d" % tuple(map(int, subprocess.run(["/usr/bin/python3", "-c", "import sys; print(*sys.version_info[:2])"],
                                             capture_output=True, text=True).stdout.split()))
HDRL = f"CNF HDR v1 {PY}"
ENC = base64.b64encode(FIXDATA).decode()
DATA = [f"CNF DATA {ENC[i:i + 76]}" for i in range(0, len(ENC), 76)]
S1 = "CNF STAT before 1 2 3 %d 5 6" % len(FIXDATA)
S2 = "CNF STAT after 1 2 3 %d 5 6" % len(FIXDATA)
S2A = "CNF STAT after 9 2 3 %d 5 6" % len(FIXDATA)
S2M = "CNF STAT after 1 9 3 %d 5 6" % len(FIXDATA)
try:
    check("fixture-pinned-copy", FIXPKG_OK, "the fixture copy's PIN or BOUND line was not rebound exactly once")
    r = Run("pass", "ok")
    expect(r, V.format("PASS"), 0)
    ls = r.listing().splitlines()
    check("pass-exact-lines", len(ls) >= 6 and ls[0] == HDRL and ls[1].startswith("CNF STAT before ") and
          ls[2] == ls[1].replace("before", "after") and ls[3] == f"CNF SHA {FIX_PIN}" and ls[4:-2] == DATA and
          ls[-2:] == ["CNF VERDICT PASS -", "CNF END"] and ls[1].split()[6] == str(len(FIXDATA)), r.listing()[:400])
    check("pass-file-written", r.out is not None and (r.out / "nuwro.json").exists() and
          (r.out / "nuwro.json").read_bytes() == FIXDATA and stat.S_IMODE((r.out / "nuwro.json").stat().st_mode) == 0o600
          and f"{FIX_PIN}  nuwro.json" in (r.out / "SHA256SUMS").read_text(), "OUT/nuwro.json missing, wrong or unlisted")
    check("listing-closed-formats", r.listing() != "" and all(any(p.fullmatch(x) for p in LISTING_RE) for x in ls), r.listing()[:300])

    def text(p):
        return p.read_text() if p.exists() else ""

    def data(p):
        return p.read_bytes() if p.exists() else b""
    check("ssh-once-exact-argv", text(r.cap / "ssh-count.txt") == "x\n" and
          text(r.cap / "ssh-argv.txt").splitlines() == SSH_OPTS, text(r.cap / "ssh-argv.txt"))
    check("remote-bytes-exact", r.out is not None and data(r.out / "listing.out") == data(r.cap / "remote.out")
          and data(r.cap / "remote.out").endswith(b"CNF END\n"), "the remote's bytes did not reach OUT unchanged")
    check("out-private", r.out is not None and stat.S_IMODE(r.out.stat().st_mode) == 0o700 and
          all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in r.out.iterdir()) and
          r.stdout.rstrip("\n").endswith("out=" + r.out.name.split("out-cnf.")[1]), r.stdout)
    check("log-local-only", re.search(r"^local-utc-start .* host saul\.nersc\.gov wall 180s$", r.log(), re.M) is not None
          and not re.search(r"utc|saul|/|python", r.stdout), r.log())
    check("remote-python-recorded", f"{HDRL}\n" in r.listing() and
          re.search(rf"^judged transcript=VALID verdict=PASS remote-python {re.escape(PY)} err-bytes 0$", r.log(), re.M)
          is not None, r.log())
    # ---- the guards: atime, the other fields, the sha ----
    r = Run("atime-moved", "ok", env={"CNF_STUB_PRELUDE": "atime"})
    expect(r, V.format("FAIL"), 1, r"^CNF VERDICT FAIL ATIME-MOVED$", extra=no_data(r))
    check("atime-moved-no-sha", "CNF SHA" not in r.listing(), "a SHA line was written after an atime move")
    r = Run("real-atime-update-caught", "ok,real-atime")
    expect(r, V.format("FAIL"), 1, r"^CNF VERDICT FAIL ATIME-MOVED$", extra=no_data(r))
    r = Run("mtime-changed", "ok", env={"CNF_STUB_PRELUDE": "mtime"})
    expect(r, V.format("FAIL"), 1, r"^CNF VERDICT FAIL GUARD-CHANGED$", extra=no_data(r))
    r = Run("ino-changed", "ok", env={"CNF_STUB_PRELUDE": "ino"})
    expect(r, V.format("FAIL"), 1, r"^CNF VERDICT FAIL GUARD-CHANGED$", extra=no_data(r))
    r = Run("sha-mismatch", "bad")
    expect(r, V.format("FAIL"), 1, rf"^CNF SHA {hashlib.sha256(BAD).hexdigest()}\nCNF VERDICT FAIL MISMATCH$", extra=no_data(r))
    r = Run("no-noatime", "ok", env={"CNF_STUB_PRELUDE": "delnoatime"})
    expect(r, V.format("FAIL"), 1, r"^CNF VERDICT FAIL NO-NOATIME$", extra=no_data(r))
    # ---- the walk ----
    expect(Run("missing", "none"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL MISSING$")
    expect(Run("missing-ancestor", "ok,missing-ancestor"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL MISSING$")
    expect(Run("link-target", "link-target"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL LINK$")
    expect(Run("link-dangling", "dangling-target"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL LINK$")
    expect(Run("link-ancestor", "ok,link-ancestor"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL LINK$")
    expect(Run("not-dir-ancestor", "ok,notdir-ancestor"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL NOT-DIR$")
    expect(Run("fifo-target", "fifo-target"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL NOT-REGULAR$")
    expect(Run("dir-target", "dir-target"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL NOT-REGULAR$")
    expect(Run("socket-target", "sock-target"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL NOT-REGULAR$")
    expect(Run("eacces-dir-not-missing", "ok,eacces-dir"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL ACCESS-ERROR$")
    expect(Run("eacces-leaf", "eacces-leaf"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL ACCESS-ERROR$")
    expect(Run("too-large", "big"), V.format("FAIL"), 1, r"^CNF VERDICT FAIL TOO-LARGE$")
    expect(Run("slow-op", "ok", env={"CNF_STUB_PRELUDE": "slowread", "CNF_STUB_T": "1"}), V.format("FAIL"), 1,
           r"^CNF VERDICT FAIL TIMEOUT$")
    # ---- the wall ----
    r = Run("wall-term", "ok", env={"CNF_STUB_MODE": "stuck", "CNF_CONNECT_WALL": "2"})
    expect(r, r"CNF-EXIT rc=143 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill term ",
           extra=("wall-kill kill" not in r.log() and r.elapsed < 9 and not r.group_alive(),
                  f"TERM sufficed, yet: kill logged={'wall-kill kill' in r.log()} elapsed={r.elapsed:.1f}s alive={r.group_alive()}"))
    r = Run("wall-kill", "ok", env={"CNF_STUB_MODE": "termignore", "CNF_CONNECT_WALL": "2"})
    expect(r, r"CNF-EXIT rc=137 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill kill ",
           extra=(not r.group_alive(), "a member of ssh's process group survived"))
    r = Run("wall-orphan", "ok", env={"CNF_STUB_MODE": "orphan", "CNF_CONNECT_WALL": "3"})
    expect(r, INV0, 1, log_re=r"^wall-kill kill ", extra=(not r.group_alive() and "wall-expired" in r.log(),
                                                          "a complete transcript after expiry was accepted"))
    r = Run("group-survivor", "ok", env={"CNF_STUB_MODE": "survivor"})
    expect(r, INV0, 1, log_re=r"^group-survivor ", extra=(not r.group_alive(), "a member of ssh's group outlived the run"))
    r = Interrupted("interrupted", "ok")
    check("interrupted", r.stdout == "CNF-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and not r.group_alive(),
          f"{r.stdout!r} {r.stderr!r} rc {r.rc} alive {r.group_alive()}")
    r = Run("quarantine-blocked", "ok", env={"CNF_STUB_MODE": "blockq"})
    check("quarantine-blocked", r.stdout == "CNF-REFUSED INTERNAL\n" and r.stderr == "" and r.out is not None
          and (r.out / "INVALID-DO-NOT-READ").exists(), f"{r.stdout!r}")
    # ---- forged, lying or damaged transcripts ----
    expect(Run("forged-pass", "ok", transcript=b"CNF VERDICT PASS -\nCNF END\n"), INV0, 1)
    expect(Run("data-lie", "ok", env={"CNF_STUB_MODE": "datalie"}), INV0, 1)
    expect(Run("sha-line-lie", "ok", env={"CNF_STUB_MODE": "shalie"}), INV0, 1, r"^CNF SHA 0{64}$")
    expect(Run("stat-lie", "ok", env={"CNF_STUB_MODE": "statlie"}), INV0, 1)
    expect(Run("size-lie", "ok", env={"CNF_STUB_MODE": "sizelie"}), INV0, 1)
    expect(Run("mismatch-lie", "bad", env={"CNF_STUB_MODE": "mismatchlie"}), INV0, 1, r"^CNF VERDICT PASS -$")
    expect(Run("short-data-line", "ok", env={"CNF_STUB_MODE": "shortline"}), INV0, 1)
    expect(Run("data-on-mismatch", "ok", transcript=transcript(HDRL, S1, S2, "CNF SHA " + "1" * 64, DATA[0],
                                                              "CNF VERDICT FAIL MISMATCH", "CNF END")), INV0, 1)
    expect(Run("old-python", "ok", env={"CNF_STUB_MODE": "oldpy"}), INV0, 1, r"^CNF HDR v1 3\.5$")
    expect(Run("noncanonical-python", "ok", env={"CNF_STUB_MODE": "zeropy"}), INV0, 1, r"^CNF HDR v1 03\.06$")
    expect(Run("python-3-10", "ok", env={"CNF_STUB_MODE": "py310"}), V.format("PASS"), 0,
           log_re=r"^judged transcript=VALID verdict=PASS remote-python 3\.10 ")
    expect(Run("stderr-with-valid-stdout", "ok", env={"CNF_STUB_MODE": "stderr"}),
           r"CNF-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=13 out=[A-Za-z0-9]{6}", 1)
    for mode in ("unterminated", "nul", "nonascii", "blank", "leak", "dupend", "unknownline"):
        expect(Run(f"damaged-{mode}", "ok", env={"CNF_STUB_MODE": mode}), INV0, 1)
    expect(Run("ssh-rc-nonzero", "ok", env={"CNF_STUB_MODE": "rc7"}),
           r"CNF-EXIT rc=7 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1)
    expect(Run("sent-changed", "ok", env={"CNF_STUB_MODE": "mutate"}), INV, 1, log_re=r"^sent-copy-changed$")
    expect(Run("validator-copy-changed", "ok", env={"CNF_STUB_MODE": "mutatev"}), INV, 1, log_re=r"^sent-copy-changed$")
    # ---- cut-short FAILs: allowed only where the remote can raise them ----
    cut = {"cut-walk-missing": ([HDRL, "CNF VERDICT FAIL MISSING"], True),
           "cut-walk-no-noatime": ([HDRL, "CNF VERDICT FAIL NO-NOATIME"], True),
           "cut-walk-atime": ([HDRL, "CNF VERDICT FAIL ATIME-MOVED"], False),
           "cut-walk-mismatch": ([HDRL, "CNF VERDICT FAIL MISMATCH"], False),
           "cut-stat-atime-moved": ([HDRL, S1, S2A, "CNF VERDICT FAIL ATIME-MOVED"], True),
           "cut-stat-atime-equal": ([HDRL, S1, S2, "CNF VERDICT FAIL ATIME-MOVED"], False),
           "cut-stat-guard": ([HDRL, S1, S2M, "CNF VERDICT FAIL GUARD-CHANGED"], True),
           "cut-stat-guard-atime-differs": ([HDRL, S1, S2A, "CNF VERDICT FAIL GUARD-CHANGED"], False),
           "cut-stat-internal": ([HDRL, S1, S2, "CNF VERDICT FAIL INTERNAL"], True),
           "cut-stat-mismatch": ([HDRL, S1, S2, "CNF VERDICT FAIL MISMATCH"], False),
           "cut-stat-unequal-sha": ([HDRL, S1, S2M, f"CNF SHA {FIX_PIN}", *DATA, "CNF VERDICT PASS -"], False),
           "cut-sha-internal": ([HDRL, S1, S2, f"CNF SHA {FIX_PIN}", "CNF VERDICT FAIL INTERNAL"], True),
           "cut-data-internal": ([HDRL, S1, S2, f"CNF SHA {FIX_PIN}", DATA[0], "CNF VERDICT FAIL INTERNAL"], True)}
    for name, (lines, ok) in cut.items():
        expect(Run(name, "ok", transcript=transcript(*lines, "CNF END")), V.format("FAIL") if ok else INV0, 1)
    # ---- refusals (no ssh) ----
    for name, kw, want in (
            ("usage-args", {"args": ["x"]}, "USAGE"),
            ("usage-go-format", {"args": ["zz", "/tmp"]}, "USAGE"),
            ("usage-parent-missing", {"args": [sha(FIXPKG / "cnf-remote.py"), "/nonexistent-parent"]}, "USAGE"),
            ("go-mismatch", {"go": "0" * 64}, "GO-MISMATCH"),
            ("no-ac", {"env": {"CNF_STUB_POWER": "Battery"}}, "NO-AC"),
            ("no-ac-elsewhere", {"env": {"CNF_STUB_POWER": "elsewhere"}}, "NO-AC"),
            ("pmset-fails", {"env": {"CNF_STUB_POWER": "fail"}}, "NO-AC"),
            ("wall-not-integer", {"env": {"CNF_CONNECT_WALL": "2s"}}, "USAGE"),
            ("wall-too-long", {"env": {"CNF_CONNECT_WALL": "181"}}, "USAGE"),
            ("wall-zero", {"env": {"CNF_CONNECT_WALL": "0"}}, "USAGE"),
            ("wall-leading-zero", {"env": {"CNF_CONNECT_WALL": "05"}}, "USAGE"),
            ("wall-empty", {"env": {"CNF_CONNECT_WALL": ""}}, "USAGE")):
        r = Run(name, "ok", **kw)
        ok = r.stdout == f"CNF-REFUSED {want}\n" and r.rc == 3 and not (r.cap / "ssh-count.txt").exists()
        b = r.boundary()
        check(name, ok and not b, f"{r.stdout!r} rc {r.rc} {b or ''}")
    up = TMP / "unwritable-parent"
    up.mkdir()
    up.chmod(0o500)
    LOCKED.append(up)
    r = Run("unwritable-parent", "ok", parent=up)
    check("unwritable-parent", r.stdout == "CNF-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r} rc {r.rc}")

    def pkg_copy(name):
        d = TMP / name
        shutil.copytree(FIXPKG, d)
        return d
    bm = pkg_copy("pkg-bound")
    with open(bm / "cnf-remote.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("bound-mismatch", "ok", pkg=bm)
    check("bound-mismatch", r.stdout == "CNF-REFUSED BOUND-MISMATCH\n" and not (r.cap / "ssh-count.txt").exists()
          and not r.boundary(), r.stdout)
    vm = pkg_copy("pkg-vbound")
    with open(vm / "validate-cnf.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("validator-bound-mismatch", "ok", pkg=vm)
    check("validator-bound-mismatch", r.stdout == "CNF-REFUSED BOUND-MISMATCH\n" and
          not (r.cap / "ssh-count.txt").exists() and not r.boundary(), r.stdout)
    ro = pkg_copy("pkg-readonly")
    (ro / "cnf-remote.py").chmod(0o400)
    (ro / "validate-cnf.py").chmod(0o400)
    r = Run("copies-0600-from-0400", "ok", pkg=ro)
    check("copies-0600-from-0400", r.out is not None and r.rc == 0 and
          all(stat.S_IMODE((r.out / f).stat().st_mode) == 0o600 for f in ("remote-command.txt", "validator.py")), r.stdout)
    ur = pkg_copy("pkg-unreadable")
    go = sha(ur / "cnf-remote.py")
    (ur / "cnf-remote.py").chmod(0)
    LOCKED.append(ur / "cnf-remote.py")
    r = Run("unreadable-remote", "ok", pkg=ur, go=go)
    check("unreadable-remote", r.stdout == "CNF-REFUSED INTERNAL\n" and r.stderr == "" and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r}")

    def rebound_copy(name, validator_src, conn_edit=None):
        d = pkg_copy(name)
        (d / "validate-cnf.py").write_text(validator_src)
        c = (d / "connect-cnf.sh").read_text()
        c, n = re.subn(r"^VBOUND=[0-9a-f]{64} ", f"VBOUND={sha(d / 'validate-cnf.py')} ", c, flags=re.M)
        m = 1
        if conn_edit is not None:
            c, m = conn_edit(c)
        (d / "connect-cnf.sh").write_text(c)
        return d, n == 1 and m == 1
    vf, ok = rebound_copy("pkg-validator-fails",
                          'import sys\nprint("transcript=VALID verdict=PASS remote-python=3.6")\nsys.exit(1)\n')
    expect(Run("validator-fails-after-valid-line", "ok", pkg=vf), INV0, 1, extra=(ok, "the copy's VBOUND was not rebound"))
    vw, ok = rebound_copy("pkg-validator-writes-then-fails",
                          'import sys\nopen(sys.argv[1] + "/nuwro.json", "w").write("x")\nsys.exit(1)\n')
    r = Run("invalid-quarantines-nuwro", "ok", pkg=vw)
    expect(r, INV0, 1, extra=(ok and r.out is not None and (r.out / "quarantine-do-not-read" / "nuwro.json").exists(),
                              "an INVALID run's nuwro.json was not quarantined"))
    alarm_re = r"'alarm 60; exec @ARGV or exit 127' /usr/bin/python3"
    vh, ok = rebound_copy("pkg-validator-hangs", "import time\ntime.sleep(600)\n",
                          lambda c: re.subn(alarm_re, "'alarm 2; exec @ARGV or exit 127' /usr/bin/python3", c))
    if not ok:
        check("validator-hangs", False, "the connector has no single 60 s alarm on the validator")
    else:
        r = Run("validator-hangs", "ok", pkg=vh)
        expect(r, INV0, 1, extra=(r.elapsed < 60, f"the hung validator was not stopped ({r.elapsed:.0f} s)"))
    vd = TMP / "validator-out"
    vd.mkdir()
    (vd / "ssh-rc.txt").write_text("7\n")
    (vd / "listing.err").write_bytes(b"")
    os.mkfifo(vd / "listing.out")
    shutil.copy(PKG / "cnf-remote.py", vd / "remote-command.txt")
    try:
        vr = subprocess.run(["/usr/bin/python3", "-I", "-B", "-S", str(PKG / "validate-cnf.py"), str(vd)],
                            capture_output=True, text=True, timeout=10)
        vout = vr.stdout
    except subprocess.TimeoutExpired:
        vout = "TIMEOUT (it opened the raw capture)"
    check("validator-skips-raw-on-bad-rc", vout == "transcript=INVALID verdict=NONE remote-python=NONE\n" and
          not (vd / "nuwro.json").exists(), vout)
    # ---- fault injection on the remote's own functions (the package under test) ----
    import importlib.util
    spec = importlib.util.spec_from_file_location("cnf_remote_under_test", PKG / "cnf-remote.py")
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)
    ud = TMP / "unit"
    (ud / "sub").mkdir(parents=True)
    (ud / "nuwro.json").write_bytes(FIXDATA)
    dfd = os.open(ud, os.O_RDONLY | os.O_DIRECTORY)
    had = hasattr(os, "O_NOATIME")
    if not had:
        os.O_NOATIME = 0

    def fault(name, attr, call, when=None, want="Stop ACCESS-ERROR"):
        real = getattr(os, attr)

        def eio(*a, **k):
            if when is None or when(*a, **k):
                raise OSError(5, "Input/output error")
            return real(*a, **k)
        setattr(os, attr, eio)
        try:
            call()
            got = "no error"
        except tr.Stop as e:
            got = f"Stop {e}"
        except BaseException as e:  # noqa: BLE001
            got = f"{type(e).__name__} {e}"
        finally:
            setattr(os, attr, real)
        check(name, got == want, got)
    fault("unit-fstat-leaf-eio", "fstat", lambda: tr.read_target(dfd, 5))
    fault("unit-fstat-dir-eio", "fstat", lambda: tr.open_dir(dfd, "sub", 5))
    fault("unit-read-eio", "read", lambda: tr.read_target(dfd, 5))
    fault("unit-close-eio", "close", lambda: tr.close(os.open(ud / "nuwro.json", os.O_RDONLY)))
    n_stat = [0]

    def second_target_stat(name, *a, **k):
        if name == "nuwro.json":
            n_stat[0] += 1
            return n_stat[0] >= 2
        return False
    fault("unit-lstat-after-eio", "stat", lambda: tr.read_target(dfd, 5), when=second_target_stat)
    flags = []
    real_open, sentinel = os.open, 1 << 30
    os.O_NOATIME = sentinel

    def rec_open(path, fl, *a, **k):
        flags.append(fl)
        raise OSError(5, "Input/output error")
    os.open = rec_open
    try:
        tr.read_target(dfd, 5)
        got = "no error"
    except tr.Stop as e:
        got = f"Stop {e}"
    finally:
        os.open = real_open
        os.O_NOATIME = 0
    check("unit-open-has-noatime", got == "Stop ACCESS-ERROR" and len(flags) == 1 and flags[0] & sentinel and
          flags[0] & os.O_NOFOLLOW and not flags[0] & (os.O_WRONLY | os.O_RDWR), f"{got} flags {flags}")
    opened = []
    del os.O_NOATIME

    def rec_open2(path, fl, *a, **k):
        opened.append(path)
        return real_open(path, fl, *a, **k)
    os.open = rec_open2
    try:
        tr.read_target(dfd, 5)
        got = "no error"
    except tr.Stop as e:
        got = f"Stop {e}"
    finally:
        os.open = real_open
        os.O_NOATIME = 0
    check("unit-no-noatime-opens-nothing", got == "Stop NO-NOATIME" and opened == [], f"{got} opened {opened}")
    if not had:
        del os.O_NOATIME
    os.close(dfd)
    # ---- the package under test itself ----
    prod_remote = (PKG / "cnf-remote.py").read_text()
    prod_conn = (PKG / "connect-cnf.sh").read_text()

    def repo_text(rel):
        p = REPO / rel
        return p.read_text() if p.exists() else ""
    sums = repo_text("nd-unfolding/pv-ladder/prep-SHA256SUMS").splitlines()
    check("production-pin", re.search(rf'^PIN = "{REAL_PIN}" ', prod_remote, re.M) is not None and len(sums) >= 25
          and sums[24] == f"{REAL_PIN}  ./ratios/L-5D-PV/nuwro.json", "PIN is not prep-SHA256SUMS:25's nuwro.json")
    ns = {}
    for line in prod_remote.splitlines():
        if line.startswith(("ANCESTORS = ", "TARGET = ")):
            exec(line, ns)
    path = "/" + "/".join(ns.get("ANCESTORS", ())) + "/" + ns.get("TARGET", "")
    prr = repo_text("docs/orchestration/state/measurement-paper/5d-community-20261024/FD-PRR-DECLARATION.md").splitlines()
    gen = repo_text("docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp-e2/INPUTS.sha256").splitlines()
    prod = repo_text("nd-unfolding/pv-ladder/sbatch_pvl_prep.sh")
    check("target-derivation", path == REAL_PATH and len(prr) >= 583 and f"`{REAL_PATH}`" in prr[582] and "`38e47eb6" in prr[582]
          and len(gen) >= 15 and gen[14] == f"{REAL_PIN}  {REAL_PATH}"
          and 'args=(--rung "$rung" --out "$OUT/prep/ratios")' in prod
          and "(cd \"$OUT/prep\" && find . -type f -name '*.json' | sort | xargs sha256sum)" in prod,
          f"the remote's path {path} is not the producer's and the two records'")
    check("production-bound", re.search(rf"^BOUND={sha(PKG / 'cnf-remote.py')} ", prod_conn, re.M) is not None and
          re.search(rf"^VBOUND={sha(PKG / 'validate-cnf.py')} ", prod_conn, re.M) is not None,
          "BOUND/VBOUND are not the production files' sha256")
    check("production-runas", f"RUNAS='{RUNAS}'\n" in prod_conn, "the run-as string differs")
    fr = (FIXPKG / "cnf-remote.py").read_text()
    fc = (FIXPKG / "connect-cnf.sh").read_text()
    check("fixture-rebind-scoped", PIN_RE.sub("", fr) == PIN_RE.sub("", prod_remote) and
          re.sub(r"^BOUND=\S+ ", "", fc, flags=re.M) == re.sub(r"^BOUND=\S+ ", "", prod_conn, flags=re.M) and
          (FIXPKG / "validate-cnf.py").read_bytes() == (PKG / "validate-cnf.py").read_bytes(),
          "the fixture copy differs from the package under test outside PIN and BOUND")
finally:
    for p in reversed(LOCKED):
        try:
            p.chmod(0o700)
        except OSError:
            pass
    shutil.rmtree(TMP, ignore_errors=True)

n_pass = sum(ok for _, ok in RESULTS)
print("INVENTORY " + " ".join(n for n, _ in RESULTS))
print(f"CASES {len(RESULTS)} PASS {n_pass} FAIL {len(RESULTS) - n_pass}")
sys.exit(0 if n_pass == len(RESULTS) else 1)
