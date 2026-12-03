"""Harness for package (a) v2 (DESIGN-v2-20261202.md section 4): capture plus loud access. Run: python3 -I harness-tid.py
(TID_PKG=<dir> tests a copy: the mutant runner). Exit 0 only if every case passes; the full case inventory is printed.

- The PRODUCTION package runs (the director's ruling (A) option 2, 2026-12-03): the fixtures hold GENIE R-3_00_04's real
  TuneId.h/TuneId.cxx bytes (fixtures/genie-R-3_00_04/, PROVENANCE.txt), so the production pins are met by real bytes.
- `ssh`, `pmset` and `timeout` are shims on PATH. The ssh shim records its argv and invocation, then runs the PRODUCTION
  run-as string locally with the fixture root and a short alarm appended (the timeout shim requires exactly
  `-k 10 120`). The remote's stdout goes to a file and reaches the connector byte for byte; damage modes are applied by
  a Python transform of those exact bytes (no shell normalization).
- Fixtures: a fake "/" holding the CVMFS release. The canaries (config/G18_02a and config/G18_02b with their files, at
  the targets a followed link would reach, and non-candidate siblings beside the real candidates) are chmod 000, so any
  open of them is EACCES (ACCESS-ERROR) and no passing case can have touched them. Their names, bytes and hashes are
  also checked absent from every capture.
- Every case asserts the boundary: exactly one newline-terminated closed-list line on stdout, nothing on stderr, no
  canary anywhere; an INVALID run leaves no listing.* outside OUT/quarantine-do-not-read/ (T6)."""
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
PKG = Path(os.environ.get("TID_PKG", HERE))
# TID_FIXTURES: the mutant runner points its copies back at the committed fixtures
FIXTURES = Path(os.environ.get("TID_FIXTURES", HERE / "fixtures" / "genie-R-3_00_04"))
FL = ("Linux64bit+3.10-2.17-c2-prof", "Linux64bit+3.10-2.17-e17-prof")
REL = "cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a"
SRC_H, INC_H, CXX = ("GENIE-Generator/src/Framework/Utils/TuneId.h", "include/GENIE/Framework/Utils/TuneId.h",
                     "GENIE-Generator/src/Framework/Utils/TuneId.cxx")
HDR, CXXB, BAD = (FIXTURES / "TuneId.h").read_bytes(), (FIXTURES / "TuneId.cxx").read_bytes(), b"other bytes\n"
REAL_H = "61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af"
REAL_C = "269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2"
RUNAS = "exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -"
SSH_OPTS = ["-T", "-o", "BatchMode=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ClearAllForwardings=yes",
            "-o", "ForwardAgent=no", "-o", "ForwardX11=no", "-o", "RequestTTY=no", "-o", "PermitLocalCommand=no",
            "-o", "ProxyCommand=none", "-o", "ProxyJump=none", "-o", "HostName=saul.nersc.gov", "-o", "ConnectTimeout=30",
            "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no", "saul.nersc.gov", RUNAS]
CANARY = {"g18a": b"CANARY-G1802A-7f3e\n", "g18b": b"CANARY-G1802B-91ac\n", "noncand": b"CANARY-NONCAND-55d0\n"}
CANARY_TOKENS = [v.strip().decode() for v in CANARY.values()] + [hashlib.sha256(v).hexdigest() for v in CANARY.values()] + \
    ["G18_02", "TuneId.h.orig", "Other/TuneId", "elsewhere"]
EXIT_RE = re.compile(r"TID-EXIT rc=\d+ transcript=(VALID|INVALID) verdict=(PASS|HEADER-ONLY|FAIL|NONE) err-bytes=\d+ "
                     r"out=[A-Za-z0-9]{6}\n")
REFUSED_RE = re.compile(r"TID-REFUSED (USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL)\n")

TMP = Path(tempfile.mkdtemp(prefix="tid-harness."))
SHIM = TMP / "shim"
SHIM.mkdir()
(SHIM / "timeout").write_text(r'''#!/bin/bash
# exactly `timeout -k 10 120 cmd...` (as the run-as string); perl alarm stands in for coreutils
[ "$1" = "-k" ] && [ "$2" = "10" ] && [ "$3" = "120" ] || { echo "timeout shim: not -k 10 120" >&2; exit 125; }
shift 3
exec perl -e 'alarm shift; exec @ARGV or exit 127' 120 "$@"
''')
(SHIM / "pmset").write_text(r'''#!/bin/bash
case "${TID_STUB_POWER:-AC}" in
  fail) exit 1 ;;
  AC) echo "Now drawing from 'AC Power'"; echo " -InternalBattery-0 (id=1)	100%; charged; 0:00 remaining present: true" ;;
  elsewhere) echo "Now drawing from 'Battery Power'"; echo " note: 'AC Power' was attached earlier" ;;
  *) echo "Now drawing from 'Battery Power'" ;;
esac
''')
(SHIM / "ssh").write_text(r'''#!/bin/bash
printf '%s\n' "$@" > "$TID_CAP/ssh-argv.txt"
echo x >> "$TID_CAP/ssh-count.txt"
echo $$ > "$TID_CAP/ssh-pid.txt"
last=${!#}
mode=${TID_STUB_MODE:-normal}
case "$mode" in
  stuck) cat > /dev/null; sleep 60; exit 0 ;;
  termignore) cat > /dev/null; trap '' TERM; sleep 60; exit 0 ;;
  transcript) cat > /dev/null; tee "$TID_CAP/sent.out" < "$TID_STUB_TRANSCRIPT"; exit 0 ;;
esac
sh -c "$last \"\$0\" \"\$1\"" "$TID_FIX" "${TID_STUB_T:-5}" > "$TID_CAP/remote.out"
r=$?
case "$mode" in
  orphan)   # a complete valid transcript, then the leader exits 0 on TERM while a TERM-ignoring child survives
    tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; ( trap '' TERM; sleep 60 ) & trap 'exit 0' TERM; sleep 60 & wait $!; exit 0 ;;
  survivor)   # a complete valid transcript and rc 0, but a TERM-ignoring child of ssh lives on after ssh exits
    tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; ( trap '' TERM HUP; exec sleep 30 ) > /dev/null 2>&1 & exit 0 ;;
  blockq)   # stderr noise makes the run INVALID; a file where the quarantine directory goes makes the quarantine fail
    tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; echo "remote noise" >&2
    for d in "$TID_PARENT"/out-tid.*; do : > "$d/quarantine-do-not-read"; done; exit $r ;;
  stderr) tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; echo "remote noise" >&2; exit $r ;;
  rc7) tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; exit 7 ;;
  mutate) tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; for d in "$TID_PARENT"/out-tid.*; do echo "# changed" >> "$d/remote-command.txt"; done; exit $r ;;
  mutatev) tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; for d in "$TID_PARENT"/out-tid.*; do echo "# changed" >> "$d/validator.py"; done; exit $r ;;
  normal) tee "$TID_CAP/sent.out" < "$TID_CAP/remote.out"; exit $r ;;
  *) /usr/bin/python3 -I -B -S "$TID_TRANSFORM" "$mode" < "$TID_CAP/remote.out" | tee "$TID_CAP/sent.out"; exit $r ;;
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
elif mode == "dupend": b = b + b"TID END\n"
elif mode == "unknownline": b = b.replace(b"TID END\n", b"TID NOTE x\nTID END\n")
elif mode == "oldpy": b = re.sub(rb"^TID HDR v2 [0-9.]+$", b"TID HDR v2 3.5", b, flags=re.M)
elif mode == "py310": b = re.sub(rb"^TID HDR v2 [0-9.]+$", b"TID HDR v2 3.10", b, flags=re.M)
elif mode == "zeropy": b = re.sub(rb"^TID HDR v2 [0-9.]+$", b"TID HDR v2 03.06", b, flags=re.M)
elif mode == "lie":
    b = re.sub(rb"^(TID MATCH .*) no$", rb"\1 yes", b, flags=re.M).replace(b"TID VERDICT FAIL MISMATCH", b"TID VERDICT PASS -")
elif mode == "verdictlie":   # honest MATCH lines, a lying verdict
    b = b.replace(b"TID VERDICT FAIL MISMATCH", b"TID VERDICT PASS -")
elif mode == "matchlie":   # one MATCH line altered, the verdict left as the remote gave it
    b = re.sub(rb"^(TID MATCH \S+ cxx) yes$", rb"\1 absent", b, count=1, flags=re.M)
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


LOCKED = []   # paths chmod 000 by the fixtures, restored before cleanup


def lock(p):
    LOCKED.append(p)
    p.chmod(0)


def relink(root, rel):
    """Move the directory at root/rel aside and put a symlink to it in its place."""
    target = root / ("elsewhere-" + rel.replace("/", "-"))
    os.rename(root / rel, target)
    os.symlink(target, root / rel)


def mk_fix(root, specs):
    """specs: one comma list per flavour, from src-h, inc-h, cxx, bad-h, bad-cxx, link-cand, link-cxx, dangling-h,
    link-inc, file-inc, fifo-cxx, dir-cxx, sock-cxx, eacces-dir, eacces-leaf, slow-cxx, none; or missing (no flavour
    dir), flink (the flavour dir is a link) or fnotdir (the flavour path is a file). Extra root-level specs: no-release,
    release-notdir, link-cvmfs, link-larsoft, link-products, link-genie, link-release."""
    rel = root / REL
    rel.mkdir(parents=True)
    canary_tree = root / "elsewhere"     # the target of a link-flavour: a release copy with canary bytes, locked
    for f in FL:
        write(canary_tree / f / SRC_H, CANARY["g18b"], 0)
    for f, spec in zip(FL, specs[:2]):
        items = spec.split(",")
        b = rel / f
        if "missing" in items:
            continue
        if "flink" in items:
            os.symlink(canary_tree / f, b)
            continue
        if "fnotdir" in items:
            write(b, b"not a directory\n")
            continue
        utils = b / "GENIE-Generator/src/Framework/Utils"
        (utils / "Other").mkdir(parents=True)
        write(utils / "Other/TuneId.h", CANARY["noncand"], 0)
        write(utils / "TuneId.h.orig", CANARY["noncand"], 0)
        for g, key in (("G18_02a", "g18a"), ("G18_02b", "g18b")):
            cfg = b / "GENIE-Generator/config" / g
            write(cfg / "TuneId.h", CANARY[key], 0)
            write(cfg / "Framework/Utils/TuneId.h", CANARY[key], 0)
            write(cfg / "Framework/Utils/TuneId.cxx", CANARY[key], 0)
        (b / "include").mkdir()
        if "link-inc" in items:
            os.symlink("../GENIE-Generator/config/G18_02b", b / "include/GENIE")
        elif "file-inc" in items:
            write(b / "include/GENIE", b"not a directory\n")
        else:
            (b / "include/GENIE/Framework/Utils").mkdir(parents=True)
        for it in items:
            if it == "src-h":
                write(b / SRC_H, HDR)
            elif it == "inc-h":
                write(b / INC_H, HDR)
            elif it == "cxx":
                write(b / CXX, CXXB)
            elif it == "bad-h":
                write(b / SRC_H, BAD)
            elif it == "bad-cxx":
                write(b / CXX, BAD)
            elif it == "link-cand":
                os.symlink("../../../config/G18_02b/TuneId.h", b / SRC_H)
            elif it == "link-cxx":
                os.symlink("../../../config/G18_02b/Framework/Utils/TuneId.cxx", b / CXX)
            elif it == "dangling-h":
                os.symlink("no-such-file", b / SRC_H)
            elif it == "fifo-cxx":
                os.mkfifo(b / CXX)
            elif it == "dir-cxx":
                (b / CXX).mkdir()
            elif it == "sock-cxx":
                cwd = os.getcwd()
                os.chdir(b / CXX.rsplit("/", 1)[0])        # AF_UNIX paths are length-limited: bind relative
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.bind("TuneId.cxx")
                    s.close()
                finally:
                    os.chdir(cwd)
            elif it == "slow-cxx":
                with open(b / CXX, "wb") as fh:
                    fh.truncate(64 << 30)      # sparse: hashing it outlives a 1 s alarm
            elif it == "eacces-leaf":
                write(b / SRC_H, HDR, 0)
                LOCKED.append(b / SRC_H)
        for g in ("G18_02a", "G18_02b"):
            for sub in ("Framework/Utils", "Framework"):
                lock(b / "GENIE-Generator/config" / g / sub)
            lock(b / "GENIE-Generator/config" / g)
        lock(utils / "Other")
        if "eacces-dir" in items:
            lock(b / "include/GENIE/Framework/Utils")
    lock(canary_tree)
    extra = specs[2:] if len(specs) > 2 else []
    if "no-release" in extra:
        os.rename(rel, root / "elsewhere-norelease")
    if "release-notdir" in extra:
        os.rename(rel, root / "elsewhere-norelease")
        write(rel, b"not a directory\n")
    for name, part in (("link-cvmfs", "cvmfs"), ("link-larsoft", "cvmfs/larsoft.opensciencegrid.org"),
                       ("link-products", "cvmfs/larsoft.opensciencegrid.org/products"),
                       ("link-genie", "cvmfs/larsoft.opensciencegrid.org/products/genie"), ("link-release", REL)):
        if name in extra:
            relink(root, part)


RESULTS = []


class Interrupted:
    """The connector with a stuck ssh, sent SIGTERM after 2 s: its trap must kill ssh's group and refuse."""

    def __init__(self, name, specs):
        self.name, self.dir = name, TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        mk_fix(self.dir / "fix", specs)
        parent = self.dir / "outs"
        parent.mkdir()
        e = {"PATH": f"{SHIM}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "TID_CAP": str(self.cap),
             "TID_FIX": str(self.dir / "fix"), "TID_PARENT": str(parent), "TID_STUB_MODE": "stuck",
             "TID_CONNECT_WALL": "30", "TID_TRANSFORM": str(TRANSFORM)}
        pr = subprocess.Popen(["/bin/bash", str(PKG / "connect-tid.sh"), sha(PKG / "tid-remote.py"), str(parent)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=e)
        time.sleep(2)
        pr.send_signal(15)
        out, err = pr.communicate(timeout=60)
        self.rc, self.stdout, self.stderr = pr.returncode, out.decode(), err.decode()

    def group_alive(self):
        return Run.group_alive(self)


class Run:
    def __init__(self, name, specs, args=None, env=None, pkg=None, go=None, parent=None, transcript=None):
        self.name = name
        self.dir = TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        self.fix = self.dir / "fix"
        mk_fix(self.fix, specs)
        self.parent = parent or (self.dir / "outs")
        self.parent.mkdir(exist_ok=True)
        pkg = pkg or PKG
        go = go if go is not None else sha(pkg / "tid-remote.py")
        argv = args if args is not None else [go, str(self.parent)]
        e = {"PATH": f"{SHIM}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "TID_CAP": str(self.cap),
             "TID_FIX": str(self.fix), "TID_PARENT": str(self.parent), "TID_STUB_T": "5", "TID_TRANSFORM": str(TRANSFORM)}
        if transcript is not None:
            (self.dir / "transcript.txt").write_bytes(transcript)
            e.update(TID_STUB_MODE="transcript", TID_STUB_TRANSCRIPT=str(self.dir / "transcript.txt"))
        e.update(env or {})
        t0 = time.monotonic()
        r = subprocess.run(["/bin/bash", str(pkg / "connect-tid.sh"), *argv], capture_output=True, env=e, timeout=300)
        self.elapsed = time.monotonic() - t0
        self.rc, self.stdout, self.stderr = r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        outs = sorted(self.parent.glob("out-tid.*"))
        self.out = outs[0] if len(outs) == 1 else None

    def listing(self):
        """What the ssh shim sent (its own copy): the harness never reads an INVALID run's quarantine."""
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
        """Exactly one newline-terminated closed-list line on stdout, nothing on stderr, no canary in any capture, and
        on an INVALID run no listing.* outside the quarantine (T6)."""
        if not (EXIT_RE.fullmatch(self.stdout) or REFUSED_RE.fullmatch(self.stdout)) or self.stderr:
            return f"boundary: stdout={self.stdout!r} stderr={self.stderr[-300:]!r}"
        if "transcript=INVALID" in self.stdout:
            if not self.out:
                return "T6: an INVALID run without a unique OUT"
            top = sorted(p.name for p in self.out.iterdir())
            q = self.out / "quarantine-do-not-read"
            sums = (self.out / "SHA256SUMS").read_text() if (self.out / "SHA256SUMS").exists() else None
            if "listing.out" in top or "listing.err" in top or "INVALID-DO-NOT-READ" not in top or sums is None \
                    or "listing" in sums or not q.is_dir() or sorted(x.name for x in q.iterdir()) != ["listing.err", "listing.out"]:
                return f"T6: an INVALID run's raw bytes are not all in the quarantine: {top} / {sums!r}"
        return canary_free(self)


def canary_free(run):
    blobs = [run.stdout, run.stderr, run.listing()]
    if run.out:
        for p in run.out.iterdir():          # top-level files only: the quarantine is never read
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
    """The one stdout line (a full-match regex), the exit status, an optional listing line and log line, an optional
    extra condition (a (bool, detail) pair), and the boundary."""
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


V = r"TID-EXIT rc=0 transcript=VALID verdict={} err-bytes=0 out=[A-Za-z0-9]{{6}}"
INV = r"TID-EXIT rc=\d+ transcript=INVALID verdict=NONE err-bytes=\d+ out=[A-Za-z0-9]{6}"
INV0 = r"TID-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}"
ALL = "src-h,inc-h,cxx"
PY = "%d.%d" % tuple(map(int, subprocess.run(["/usr/bin/python3", "-c", "import sys; print(*sys.version_info[:2])"],
                                             capture_output=True, text=True).stdout.split()))
HDRL, F1, F2 = f"TID HDR v2 {PY}", f"TID FLAVOUR {FL[0]}", f"TID FLAVOUR {FL[1]}"
C6 = [f"TID FILE {f} {r} {REAL_H if r.endswith('.h') else REAL_C}" for f in FL for r in (SRC_H, INC_H, CXX)]
M4 = [f"TID MATCH {f} {k} yes" for f in FL for k in ("h", "cxx")]
try:
    # ---- verdicts, on the production package and GENIE's real bytes ----
    r = Run("pass", [ALL, ALL])
    expect(r, V.format("PASS"), 0)
    check("pass-six-files", r.listing().splitlines() == [HDRL, F1, F2, *C6, *M4, "TID VERDICT PASS -", "TID END"],
          r.listing()[-300:])
    def text(p):
        return p.read_text() if p.exists() else ""

    def data(p):
        return p.read_bytes() if p.exists() else b""
    check("ssh-once-exact-argv", text(r.cap / "ssh-count.txt") == "x\n" and
          text(r.cap / "ssh-argv.txt").splitlines() == SSH_OPTS, text(r.cap / "ssh-argv.txt"))
    check("remote-bytes-exact", r.out is not None and data(r.out / "listing.out") == data(r.cap / "remote.out")
          and data(r.cap / "remote.out").endswith(b"TID END\n"), "the remote's bytes did not reach OUT unchanged")
    check("out-private", r.out is not None and stat.S_IMODE(r.out.stat().st_mode) == 0o700 and
          all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in r.out.iterdir()) and
          r.stdout.rstrip("\n").endswith("out=" + r.out.name.split("out-tid.")[1]), r.stdout)
    check("log-local-only", re.search(r"^local-utc-start .* host saul\.nersc\.gov wall 180s$", r.log(), re.M) is not None
          and not re.search(r"utc|saul|/|python", r.stdout), r.log())
    check("remote-python-recorded", f"{HDRL}\n" in r.listing() and
          re.search(rf"^judged transcript=VALID verdict=PASS remote-python {re.escape(PY)} err-bytes 0$", r.log(), re.M)
          is not None, r.log())
    expect(Run("header-only", ["src-h,inc-h", "src-h,inc-h"]), V.format("HEADER-ONLY"), 0, r"^TID VERDICT HEADER-ONLY -$")
    expect(Run("include-only", ["inc-h", "inc-h"]), V.format("HEADER-ONLY"), 0, r"^TID VERDICT HEADER-ONLY -$")
    expect(Run("mismatch-h", ["bad-h,inc-h,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL MISMATCH$")
    expect(Run("mismatch-cxx", ["src-h,bad-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL MISMATCH$")
    expect(Run("cxx-partial", [ALL, "src-h"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL CXX-PARTIAL$")
    expect(Run("flavours", [ALL, "missing"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL FLAVOURS$")
    expect(Run("no-candidate", [ALL, "cxx"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NO-CANDIDATE$")
    expect(Run("missing-release", [ALL, ALL, "no-release"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL MISSING-RELEASE$")
    # ---- links, never followed ----
    for name, spec in (("link-ancestor-cvmfs", "link-cvmfs"), ("link-ancestor-larsoft", "link-larsoft"),
                       ("link-ancestor-products", "link-products"), ("link-ancestor-genie", "link-genie"),
                       ("link-ancestor-release", "link-release")):
        expect(Run(name, [ALL, ALL, spec]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-flavour", [ALL, "flink"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-intermediate", ["src-h,link-inc,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-candidate", ["link-cand,inc-h,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-cxx", ["src-h,link-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-dangling", ["dangling-h,inc-h,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    # ---- leaves, directories and access ----
    expect(Run("fifo-leaf", ["src-h,fifo-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-REGULAR$")
    expect(Run("dir-leaf", ["src-h,dir-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-REGULAR$")
    expect(Run("socket-leaf", ["src-h,sock-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-REGULAR$")
    expect(Run("not-dir", ["src-h,file-inc,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-DIR$")
    expect(Run("not-dir-release", [ALL, ALL, "release-notdir"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-DIR$")
    expect(Run("not-dir-flavour", [ALL, "fnotdir"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-DIR$")
    expect(Run("eacces-dir-not-absent", ["src-h,eacces-dir,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL ACCESS-ERROR$")
    expect(Run("eacces-leaf", ["eacces-leaf,inc-h,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL ACCESS-ERROR$")
    expect(Run("slow-op", ["src-h,slow-cxx", ALL], env={"TID_STUB_T": "1"}), V.format("FAIL"), 1, r"^TID VERDICT FAIL TIMEOUT$")
    # ---- the wall ----
    r = Run("wall-term", [ALL, ALL], env={"TID_STUB_MODE": "stuck", "TID_CONNECT_WALL": "2"})
    expect(r, r"TID-EXIT rc=143 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill term ",
           extra=("wall-kill kill" not in r.log() and r.elapsed < 9 and not r.group_alive(),
                  f"TERM sufficed, yet: kill logged={'wall-kill kill' in r.log()} elapsed={r.elapsed:.1f}s alive={r.group_alive()}"))
    r = Run("wall-kill", [ALL, ALL], env={"TID_STUB_MODE": "termignore", "TID_CONNECT_WALL": "2"})
    expect(r, r"TID-EXIT rc=137 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill kill ",
           extra=(not r.group_alive(), "a member of ssh's process group survived"))
    r = Run("wall-orphan", [ALL, ALL], env={"TID_STUB_MODE": "orphan", "TID_CONNECT_WALL": "3"})
    expect(r, INV0, 1, log_re=r"^wall-kill kill ",
           extra=(not r.group_alive() and "wall-expired" in r.log(),
                  "a complete transcript after expiry, or a surviving group member, was accepted"))
    r = Run("group-survivor", [ALL, ALL], env={"TID_STUB_MODE": "survivor"})
    expect(r, INV0, 1, log_re=r"^group-survivor ",
           extra=(not r.group_alive(), "a member of ssh's group outlived the run"))
    r = Interrupted("interrupted", [ALL, ALL])
    check("interrupted", r.stdout == "TID-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and not r.group_alive(),
          f"{r.stdout!r} {r.stderr!r} rc {r.rc} alive {r.group_alive()}")
    r = Run("quarantine-blocked", [ALL, ALL], env={"TID_STUB_MODE": "blockq"})
    check("quarantine-blocked", r.stdout == "TID-REFUSED INTERNAL\n" and r.stderr == "" and r.out is not None
          and (r.out / "INVALID-DO-NOT-READ").exists(), f"{r.stdout!r} marker {(r.out / 'INVALID-DO-NOT-READ').exists() if r.out else None}")
    # ---- forged, lying or damaged transcripts ----
    expect(Run("forged-pass", [ALL, ALL], transcript=b"TID VERDICT PASS -\nTID END\n"), INV0, 1)
    expect(Run("lie-recomputed", ["bad-h,inc-h,cxx", ALL], env={"TID_STUB_MODE": "lie"}), INV0, 1, r"^TID VERDICT PASS -$")
    expect(Run("match-lie-only", [ALL, ALL], env={"TID_STUB_MODE": "matchlie"}), INV0, 1, r"^TID MATCH \S+ cxx absent$")
    expect(Run("verdict-lie-only", ["bad-h,inc-h,cxx", ALL], env={"TID_STUB_MODE": "verdictlie"}), INV0, 1,
           r"^TID MATCH \S+ h no$\n(?:.*\n)*TID VERDICT PASS -$")
    expect(Run("old-python", [ALL, ALL], env={"TID_STUB_MODE": "oldpy"}), INV0, 1, r"^TID HDR v2 3\.5$",
           log_re=r"^judged transcript=INVALID verdict=NONE remote-python NONE ")
    expect(Run("noncanonical-python", [ALL, ALL], env={"TID_STUB_MODE": "zeropy"}), INV0, 1, r"^TID HDR v2 03\.06$")
    expect(Run("python-3-10", [ALL, ALL], env={"TID_STUB_MODE": "py310"}), V.format("PASS"), 0,
           log_re=r"^judged transcript=VALID verdict=PASS remote-python 3\.10 ")
    expect(Run("stderr-with-valid-stdout", [ALL, ALL], env={"TID_STUB_MODE": "stderr"}),
           r"TID-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=13 out=[A-Za-z0-9]{6}", 1)
    for mode in ("unterminated", "nul", "nonascii", "blank", "leak", "dupend", "unknownline"):
        expect(Run(f"damaged-{mode}", [ALL, ALL], env={"TID_STUB_MODE": mode}), INV0, 1)
    expect(Run("ssh-rc-nonzero", [ALL, ALL], env={"TID_STUB_MODE": "rc7"}),
           r"TID-EXIT rc=7 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1)
    expect(Run("sent-changed", [ALL, ALL], env={"TID_STUB_MODE": "mutate"}), INV, 1, log_re=r"^sent-copy-changed$")
    expect(Run("validator-copy-changed", [ALL, ALL], env={"TID_STUB_MODE": "mutatev"}), INV, 1, log_re=r"^sent-copy-changed$")
    # ---- cut-short FAILs: allowed only where the remote can raise them ----
    cut = {"cut-release-missing-release": ([HDRL, "TID VERDICT FAIL MISSING-RELEASE"], True),
           "cut-release-link": ([HDRL, "TID VERDICT FAIL LINK"], True),
           "cut-release-not-regular": ([HDRL, "TID VERDICT FAIL NOT-REGULAR"], False),
           "cut-flavour-missing-release": ([HDRL, F1, "TID VERDICT FAIL MISSING-RELEASE"], False),
           "cut-flavour-flavours": ([HDRL, F1, "TID VERDICT FAIL FLAVOURS"], True),
           "cut-candidates-flavours": ([HDRL, F1, F2, C6[0], "TID VERDICT FAIL FLAVOURS"], False),
           "cut-candidates-not-regular": ([HDRL, F1, F2, C6[0], "TID VERDICT FAIL NOT-REGULAR"], True),
           "cut-candidates-no-candidate": ([HDRL, F1, F2, C6[0], "TID VERDICT FAIL NO-CANDIDATE"], False),
           "cut-match-internal": ([HDRL, F1, F2, *C6, M4[0], "TID VERDICT FAIL INTERNAL"], True),
           "cut-match-link": ([HDRL, F1, F2, *C6, M4[0], "TID VERDICT FAIL LINK"], False),
           "cut-after-match-internal": ([HDRL, F1, F2, *C6, *M4, "TID VERDICT FAIL INTERNAL"], True)}
    for name, (lines, ok) in cut.items():
        expect(Run(name, [ALL, ALL], transcript=transcript(*lines, "TID END")), V.format("FAIL") if ok else INV0, 1)
    # ---- refusals (no ssh) ----
    for name, kw, want in (
            ("usage-args", {"args": ["x"]}, "USAGE"),
            ("usage-go-format", {"args": ["zz", "/tmp"]}, "USAGE"),
            ("usage-parent-missing", {"args": [sha(PKG / "tid-remote.py"), "/nonexistent-parent"]}, "USAGE"),
            ("go-mismatch", {"go": "0" * 64}, "GO-MISMATCH"),
            ("no-ac", {"env": {"TID_STUB_POWER": "Battery"}}, "NO-AC"),
            ("no-ac-elsewhere", {"env": {"TID_STUB_POWER": "elsewhere"}}, "NO-AC"),
            ("pmset-fails", {"env": {"TID_STUB_POWER": "fail"}}, "NO-AC"),
            ("wall-not-integer", {"env": {"TID_CONNECT_WALL": "2s"}}, "USAGE"),
            ("wall-too-long", {"env": {"TID_CONNECT_WALL": "181"}}, "USAGE"),
            ("wall-zero", {"env": {"TID_CONNECT_WALL": "0"}}, "USAGE"),
            ("wall-leading-zero", {"env": {"TID_CONNECT_WALL": "05"}}, "USAGE"),
            ("wall-empty", {"env": {"TID_CONNECT_WALL": ""}}, "USAGE")):
        r = Run(name, [ALL, ALL], **kw)
        ok = r.stdout == f"TID-REFUSED {want}\n" and r.rc == 3 and not (r.cap / "ssh-count.txt").exists()
        b = r.boundary()
        check(name, ok and not b, f"{r.stdout!r} rc {r.rc} {b or ''}")
    up = TMP / "unwritable-parent"
    up.mkdir()
    up.chmod(0o500)
    LOCKED.append(up)
    r = Run("unwritable-parent", [ALL, ALL], parent=up)
    check("unwritable-parent", r.stdout == "TID-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r} rc {r.rc}")
    bm = TMP / "pkg-bound"
    shutil.copytree(PKG, bm, ignore=shutil.ignore_patterns("receipts", "reads", "fixtures"))
    with open(bm / "tid-remote.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("bound-mismatch", [ALL, ALL], pkg=bm)
    check("bound-mismatch", r.stdout == "TID-REFUSED BOUND-MISMATCH\n" and not (r.cap / "ssh-count.txt").exists()
          and not r.boundary(), r.stdout)
    vm = TMP / "pkg-vbound"
    shutil.copytree(PKG, vm, ignore=shutil.ignore_patterns("receipts", "reads", "fixtures"))
    with open(vm / "validate-tid.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("validator-bound-mismatch", [ALL, ALL], pkg=vm)
    check("validator-bound-mismatch", r.stdout == "TID-REFUSED BOUND-MISMATCH\n" and
          not (r.cap / "ssh-count.txt").exists() and not r.boundary(), r.stdout)
    ro = TMP / "pkg-readonly"
    shutil.copytree(PKG, ro, ignore=shutil.ignore_patterns("receipts", "reads", "fixtures"))
    (ro / "tid-remote.py").chmod(0o400)
    (ro / "validate-tid.py").chmod(0o400)
    r = Run("copies-0600-from-0400", [ALL, ALL], pkg=ro)
    check("copies-0600-from-0400", r.out is not None and r.rc == 0 and
          all(stat.S_IMODE((r.out / f).stat().st_mode) == 0o600 for f in ("remote-command.txt", "validator.py")),
          r.stdout)
    ur = TMP / "pkg-unreadable"
    shutil.copytree(PKG, ur, ignore=shutil.ignore_patterns("receipts", "reads", "fixtures"))
    go = sha(ur / "tid-remote.py")
    (ur / "tid-remote.py").chmod(0)
    LOCKED.append(ur / "tid-remote.py")
    r = Run("unreadable-remote", [ALL, ALL], pkg=ur, go=go)
    check("unreadable-remote", r.stdout == "TID-REFUSED INTERNAL\n" and r.stderr == "" and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r}")
    # P3: the validator's own failure is INVALID even after a VALID line, and a hung validator is stopped by its alarm
    def rebound_copy(name, validator_src, conn_edit=None):
        d = TMP / name
        shutil.copytree(PKG, d, ignore=shutil.ignore_patterns("receipts", "reads", "fixtures"))
        (d / "validate-tid.py").write_text(validator_src)
        c = (d / "connect-tid.sh").read_text()
        c, n = re.subn(r"^VBOUND=[0-9a-f]{64} ", f"VBOUND={sha(d / 'validate-tid.py')} ", c, flags=re.M)
        m = 1
        if conn_edit is not None:
            c, m = conn_edit(c)
        (d / "connect-tid.sh").write_text(c)
        return d, n == 1 and m == 1
    vf, ok = rebound_copy("pkg-validator-fails",
                          'import sys\nprint("transcript=VALID verdict=PASS remote-python=3.6")\nsys.exit(1)\n')
    expect(Run("validator-fails-after-valid-line", [ALL, ALL], pkg=vf), INV0, 1,
           extra=(ok, "the copy's VBOUND was not rebound"))
    alarm_re = r"'alarm 60; exec @ARGV or exit 127' /usr/bin/python3"
    vh, ok = rebound_copy("pkg-validator-hangs", "import time\ntime.sleep(600)\n",
                          lambda c: re.subn(alarm_re, "'alarm 2; exec @ARGV or exit 127' /usr/bin/python3", c))
    if not ok:
        check("validator-hangs", False, "the connector has no single 60 s alarm on the validator")
    else:
        r = Run("validator-hangs", [ALL, ALL], pkg=vh)
        expect(r, INV0, 1, extra=(r.elapsed < 60, f"the hung validator was not stopped ({r.elapsed:.0f} s)"))
    # the validator judges an INVALID run without reading it: listing.out is a FIFO no one writes
    vd = TMP / "validator-out"
    vd.mkdir()
    (vd / "ssh-rc.txt").write_text("7\n")
    (vd / "listing.err").write_bytes(b"")
    os.mkfifo(vd / "listing.out")
    shutil.copy(PKG / "tid-remote.py", vd / "remote-command.txt")
    try:
        vr = subprocess.run(["/usr/bin/python3", "-I", "-B", "-S", str(PKG / "validate-tid.py"), str(vd)],
                            capture_output=True, text=True, timeout=10)
        vout = vr.stdout
    except subprocess.TimeoutExpired:
        vout = "TIMEOUT (it opened the raw capture)"
    check("validator-skips-raw-on-bad-rc", vout == "transcript=INVALID verdict=NONE remote-python=NONE\n", vout)
    # fault injection on the remote's own functions: an errno from fstat, read or close is ACCESS-ERROR
    import importlib.util
    spec = importlib.util.spec_from_file_location("tid_remote_under_test", PKG / "tid-remote.py")
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)
    ud = TMP / "unit"
    (ud / "sub").mkdir(parents=True)
    (ud / "leaf").write_bytes(HDR)
    dfd = os.open(ud, os.O_RDONLY | os.O_DIRECTORY)

    def fault(name, attr, call):
        real = getattr(os, attr)

        def eio(*a, **k):
            raise OSError(5, "Input/output error")
        setattr(os, attr, eio)
        try:
            call()
            got = "no error"
        except tr.Stop as e:
            got = f"Stop {e}"
        except BaseException as e:  # noqa: BLE001  (anything else is a failure of the mapping)
            got = f"{type(e).__name__} {e}"
        finally:
            setattr(os, attr, real)
        check(name, got == "Stop ACCESS-ERROR", got)
    fault("unit-fstat-leaf-eio", "fstat", lambda: tr.hash_leaf(dfd, "leaf", 5))
    fault("unit-fstat-dir-eio", "fstat", lambda: tr.open_dir(dfd, "sub", 5, "ABSENT"))
    fault("unit-read-eio", "read", lambda: tr.hash_leaf(dfd, "leaf", 5))
    fault("unit-close-eio", "close", lambda: tr.close(os.open(ud / "leaf", os.O_RDONLY)))
    os.close(dfd)
    # ---- the production package itself ----
    prod_remote = (PKG / "tid-remote.py").read_text()
    prod_conn = (PKG / "connect-tid.sh").read_text()
    check("production-pins", re.search(rf'^H_PIN = "{REAL_H}" ', prod_remote, re.M) is not None and
          re.search(rf'^C_PIN = "{REAL_C}" ', prod_remote, re.M) is not None and
          sha(FIXTURES / "TuneId.h") == REAL_H and sha(FIXTURES / "TuneId.cxx") == REAL_C,
          "the remote's pins, or the fixtures, are not GENIE R-3_00_04's TuneId.h/.cxx")
    check("production-bound", re.search(rf"^BOUND={sha(PKG / 'tid-remote.py')} ", prod_conn, re.M) is not None and
          re.search(rf"^VBOUND={sha(PKG / 'validate-tid.py')} ", prod_conn, re.M) is not None,
          "BOUND/VBOUND are not the production files' sha256")
    check("production-runas", f"RUNAS='{RUNAS}'\n" in prod_conn, "the run-as string differs")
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
