"""Harness for package (a) v2 (DESIGN-v2-20261202.md section 4): capture plus loud access. Run: python3 -I harness-tid.py
(TID_PKG=<dir> tests a copy: the mutant runner). Exit 0 only if every case passes; the full case inventory is printed.

- The real connect-tid.sh runs with `ssh`, `pmset` and `timeout` replaced by shims on PATH. The ssh shim checks the exact
  option list, host and run-as string, records its invocation, and then runs the PRODUCTION run-as string locally with
  the fixture root and a short alarm appended (the timeout shim keeps -k).
- The real pins cannot be met by fixture bytes, so the cases run a TEST COPY of the package in which only the remote's
  two pin literals are fixture pins and the connector's BOUND and VBOUND are rebound to the copy's shas. Separate cases
  check the production package's own pins, BOUND, VBOUND, run-as string and ssh options.
- Fixtures: a fake "/" holding the CVMFS release. The canaries (config/G18_02a and config/G18_02b with their files, and
  non-candidate siblings beside the real candidates) are chmod 000, so any open of them is EACCES (ACCESS-ERROR) and no
  passing case can have touched them. Their names, bytes and hashes are also checked absent from every capture.
- Every case asserts the boundary: exactly one closed-list line on stdout, nothing on stderr, no canary anywhere."""
import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PKG = Path(os.environ.get("TID_PKG", HERE))
FL = ("Linux64bit+3.10-2.17-c2-prof", "Linux64bit+3.10-2.17-e17-prof")
REL = "cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a"
SRC_H, INC_H, CXX = ("GENIE-Generator/src/Framework/Utils/TuneId.h", "include/GENIE/Framework/Utils/TuneId.h",
                     "GENIE-Generator/src/Framework/Utils/TuneId.cxx")
HDR, CXXB, BAD = b"fixture TuneId.h\n", b"fixture TuneId.cxx\n", b"other bytes\n"
HPIN, CPIN = hashlib.sha256(HDR).hexdigest(), hashlib.sha256(CXXB).hexdigest()
REAL_H = "61e3704dddb23ad021e36c6595ff4e1517db1a33c11de63dcf0aece8e679e3af"
REAL_C = "269d6395de1c7bb5f4688c7fee4eeadafd58dffae1d86097c70170170bbc93d2"
RUNAS = "exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -"
SSH_OPTS = ["-T", "-o", "BatchMode=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ClearAllForwardings=yes",
            "-o", "ForwardAgent=no", "-o", "ForwardX11=no", "-o", "RequestTTY=no", "-o", "PermitLocalCommand=no",
            "-o", "ProxyCommand=none", "-o", "ProxyJump=none", "-o", "HostName=saul.nersc.gov", "-o", "ConnectTimeout=30",
            "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "saul.nersc.gov", RUNAS]
CANARY = {"g18a": b"CANARY-G1802A-7f3e\n", "g18b": b"CANARY-G1802B-91ac\n", "noncand": b"CANARY-NONCAND-55d0\n"}
CANARY_TOKENS = [v.strip().decode() for v in CANARY.values()] + [hashlib.sha256(v).hexdigest() for v in CANARY.values()] + \
    ["G18_02", "TuneId.h.orig", "Other/TuneId", "elsewhere"]
EXIT_RE = re.compile(r"TID-EXIT rc=\d+ transcript=(VALID|INVALID) verdict=(PASS|HEADER-ONLY|FAIL|NONE) err-bytes=\d+ "
                     r"out=[A-Za-z0-9]{6}")
REFUSED_RE = re.compile(r"TID-REFUSED (USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL)")

TMP = Path(tempfile.mkdtemp(prefix="tid-harness."))
SHIM = TMP / "shim"
SHIM.mkdir()
(SHIM / "timeout").write_text(r'''#!/bin/bash
# timeout -k <kill> <secs> cmd...: the -k form is required (as on saul); perl alarm stands in for coreutils
[ "$1" = "-k" ] || { echo "timeout shim: -k missing" >&2; exit 125; }
shift 2; n=$1; shift
exec perl -e 'alarm shift; exec @ARGV or exit 127' "$n" "$@"
''')
(SHIM / "pmset").write_text(r'''#!/bin/bash
[ "${TID_STUB_POWER:-AC}" = fail ] && exit 1
[ "${TID_STUB_POWER:-AC}" = AC ] && echo "Now drawing from 'AC Power'" || echo "Now drawing from 'Battery Power'"
''')
(SHIM / "ssh").write_text(r'''#!/bin/bash
printf '%s\n' "$@" > "$TID_CAP/ssh-argv.txt"
echo x >> "$TID_CAP/ssh-count.txt"
last=${!#}
mode=${TID_STUB_MODE:-normal}
case "$mode" in
  stuck) cat > /dev/null; sleep 60; exit 0 ;;
  termignore) cat > /dev/null; trap '' TERM; sleep 60; exit 0 ;;
  forged) cat > /dev/null; printf 'TID VERDICT PASS -\nTID END\n'; exit 0 ;;
esac
out=$(sh -c "$last \"\$0\" \"\$1\"" "$TID_FIX" "${TID_STUB_T:-5}")
r=$?
case "$mode" in
  unterminated) printf '%s' "$out" ;;
  nul) printf '%s\n' "$out" | { IFS= read -r first; printf '%s\000\n' "$first"; cat; } ;;
  nonascii) printf '%s\n' "$out" | { IFS= read -r first; printf '%s\xc3\xa9\n' "$first"; cat; } ;;
  stderr) printf '%s\n' "$out"; echo "remote noise" >&2 ;;
  rc7) printf '%s\n' "$out"; exit 7 ;;
  blank) printf '%s\n\n' "$out" ;;
  leak) printf '%s\nLEAK 1.25\n' "$out" ;;
  oldpy) printf '%s\n' "$out" | sed -e 's/^TID HDR v2 [0-9.]*$/TID HDR v2 3.5/' ;;
  lie) printf '%s\n' "$out" | sed -e 's/^TID MATCH \(.*\) no$/TID MATCH \1 yes/' -e 's/^TID VERDICT FAIL MISMATCH$/TID VERDICT PASS -/' ;;
  mutate) printf '%s\n' "$out"; for d in "$TID_PARENT"/out-tid.*; do echo "# changed" >> "$d/remote-command.txt"; done ;;
  *) printf '%s\n' "$out" ;;
esac
exit $r
''')
for f in SHIM.iterdir():
    f.chmod(0o755)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_copy(pkg):
    """The package under test with fixture pins in the remote and BOUND/VBOUND rebound to the copy."""
    d = TMP / "pkg-test"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir()
    remote = (pkg / "tid-remote.py").read_text()
    for real, fake in ((REAL_H, HPIN), (REAL_C, CPIN)):
        remote = remote.replace(real, fake)      # production-pins checks the literals themselves
    (d / "tid-remote.py").write_text(remote)
    shutil.copy(pkg / "validate-tid.py", d / "validate-tid.py")
    conn = (pkg / "connect-tid.sh").read_text()
    conn = re.sub(r"^BOUND=[0-9a-f]{64}", f"BOUND={sha(d / 'tid-remote.py')}", conn, count=1, flags=re.M)
    conn = re.sub(r"^VBOUND=[0-9a-f]{64}", f"VBOUND={sha(d / 'validate-tid.py')}", conn, count=1, flags=re.M)
    (d / "connect-tid.sh").write_text(conn)
    return d


def write(p, b, mode=None):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b)
    if mode is not None:
        p.chmod(mode)


LOCKED = []   # paths chmod 000 by the fixtures, restored before cleanup


def lock(p):
    LOCKED.append(p)
    p.chmod(0)


def mk_fix(root, specs):
    """specs: one comma list per flavour, from src-h, inc-h, cxx, bad-h, bad-cxx, link-cand, link-inc, fifo-cxx,
    dir-cxx, eacces, slow-cxx, none; or missing (no flavour dir) or flink (the flavour dir is a link). Extra root-level
    specs: no-release, link-genie, link-release."""
    rel = root / REL
    rel.mkdir(parents=True)
    canary_tree = root / "elsewhere"     # a copy of a release with canary bytes, the target of every link
    for f in FL:
        write(canary_tree / f / SRC_H, CANARY["g18b"])
    for f, spec in zip(FL, specs[:2]):
        items = spec.split(",")
        b = rel / f
        if "missing" in items:
            continue
        if "flink" in items:
            os.symlink(canary_tree / f, b)
            continue
        utils = b / "GENIE-Generator/src/Framework/Utils"
        (utils / "Other").mkdir(parents=True)
        write(utils / "Other/TuneId.h", CANARY["noncand"], 0)
        write(utils / "TuneId.h.orig", CANARY["noncand"], 0)
        for g, key in (("G18_02a", "g18a"), ("G18_02b", "g18b")):
            cfg = b / "GENIE-Generator/config" / g
            write(cfg / "TuneId.h", CANARY[key], 0)
            write(cfg / "Framework/Utils/TuneId.h", CANARY[key], 0)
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
            elif it == "fifo-cxx":
                os.mkfifo(b / CXX)
            elif it == "dir-cxx":
                (b / CXX).mkdir()
            elif it == "slow-cxx":
                with open(b / CXX, "wb") as fh:
                    fh.truncate(64 << 30)      # sparse: hashing it outlives a 1 s alarm
            elif it == "eacces":
                pass
        for g in ("G18_02a", "G18_02b"):
            for sub in ("Framework/Utils", "Framework"):
                lock(b / "GENIE-Generator/config" / g / sub)
            lock(b / "GENIE-Generator/config" / g)
        lock(utils / "Other")
        if "eacces" in items:
            lock(b / "include/GENIE/Framework/Utils")
    extra = specs[2:] if len(specs) > 2 else []
    if "no-release" in extra:
        os.rename(rel, root / "elsewhere-norelease")
    if "link-genie" in extra:
        genie = root / "cvmfs/larsoft.opensciencegrid.org/products/genie"
        os.rename(genie, root / "elsewhere-genie")
        os.symlink(root / "elsewhere-genie", genie)
    if "link-release" in extra:
        os.rename(rel, root / "elsewhere-release")
        os.symlink(root / "elsewhere-release", rel)


RESULTS = []


class Run:
    def __init__(self, name, specs, args=None, env=None, pkg=None, go=None, parent=None):
        self.name = name
        self.dir = TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        self.fix = self.dir / "fix"
        mk_fix(self.fix, specs)
        self.parent = parent or (self.dir / "outs")
        self.parent.mkdir(exist_ok=True)
        pkg = pkg or TESTPKG
        go = go if go is not None else sha(pkg / "tid-remote.py")
        argv = args if args is not None else [go, str(self.parent)]
        e = {"PATH": f"{SHIM}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "TID_CAP": str(self.cap),
             "TID_FIX": str(self.fix), "TID_PARENT": str(self.parent), "TID_STUB_T": "5", **(env or {})}
        r = subprocess.run(["/bin/bash", str(pkg / "connect-tid.sh"), *argv], capture_output=True, env=e, timeout=300)
        self.rc, self.stdout, self.stderr = r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        outs = sorted(self.parent.glob("out-tid.*"))
        self.out = outs[0] if len(outs) == 1 else None

    def listing(self):
        return (self.out / "listing.out").read_text("utf-8", "replace") if self.out and (self.out / "listing.out").exists() else ""

    def log(self):
        return (self.out / "connect.log").read_text() if self.out and (self.out / "connect.log").exists() else ""

    def boundary(self):
        """Exactly one closed-list line on stdout, nothing on stderr, no canary in any capture."""
        lines = self.stdout.splitlines()
        if len(lines) != 1 or not (EXIT_RE.fullmatch(lines[0]) or REFUSED_RE.fullmatch(lines[0])) or self.stderr:
            return f"boundary: stdout={self.stdout!r} stderr={self.stderr[-300:]!r}"
        return canary_free(self)


def canary_free(run):
    blobs = [run.stdout, run.stderr]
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


def expect(run, line_re, rc, listing_re=None, log_re=None):
    """The one stdout line (a full-match regex), the exit status, an optional listing line and log line, and the
    boundary."""
    problems = []
    if not re.fullmatch(line_re, run.stdout.strip()):
        problems.append(f"stdout {run.stdout.strip()!r}")
    if run.rc != rc:
        problems.append(f"rc {run.rc}")
    if listing_re and not re.search(listing_re, run.listing(), re.M):
        problems.append(f"listing lacks {listing_re!r}: {run.listing()[-400:]!r}")
    if log_re and not re.search(log_re, run.log(), re.M):
        problems.append(f"log lacks {log_re!r}")
    b = run.boundary()
    if b:
        problems.append(b)
    check(run.name, not problems, "; ".join(problems))


V = r"TID-EXIT rc=0 transcript=VALID verdict={} err-bytes=0 out=[A-Za-z0-9]{{6}}"
INV = r"TID-EXIT rc=\d+ transcript=INVALID verdict=NONE err-bytes=\d+ out=[A-Za-z0-9]{6}"
TESTPKG = test_copy(PKG)
ALL = "src-h,inc-h,cxx"
try:
    # ---- verdicts ----
    r = Run("pass", [ALL, ALL])
    expect(r, V.format("PASS"), 0)
    check("pass-six-files", len(re.findall(r"^TID FILE ", r.listing(), re.M)) == 6 and
          f"TID FILE {FL[0]} {SRC_H} {HPIN}" in r.listing(), r.listing()[-300:])
    check("ssh-once-exact-argv", (r.cap / "ssh-count.txt").read_text() == "x\n" and
          (r.cap / "ssh-argv.txt").read_text().splitlines() == SSH_OPTS, (r.cap / "ssh-argv.txt").read_text())
    check("out-private", r.out is not None and stat.S_IMODE(r.out.stat().st_mode) == 0o700 and
          all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in r.out.iterdir()) and
          r.stdout.strip().endswith("out=" + r.out.name.split("out-tid.")[1]), r.stdout)
    check("log-local-only", re.search(r"^local-utc-start .* host saul\.nersc\.gov wall 180s$", r.log(), re.M) is not None
          and not re.search(r"utc|saul|/|python", r.stdout), r.log())
    py = "%d.%d" % tuple(map(int, subprocess.run(["/usr/bin/python3", "-c", "import sys; print(*sys.version_info[:2])"],
                                                 capture_output=True, text=True).stdout.split()))
    check("remote-python-recorded", f"TID HDR v2 {py}\n" in r.listing() and
          re.search(rf"^judged transcript=VALID verdict=PASS remote-python {re.escape(py)} err-bytes 0$", r.log(), re.M)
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
    expect(Run("link-ancestor-genie", [ALL, ALL, "link-genie"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-ancestor-release", [ALL, ALL, "link-release"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-flavour", [ALL, "flink"]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-intermediate", ["src-h,link-inc,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    expect(Run("link-candidate", ["link-cand,inc-h,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL LINK$")
    # ---- leaves and access ----
    expect(Run("fifo-leaf", ["src-h,fifo-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-REGULAR$")
    expect(Run("dir-leaf", ["src-h,dir-cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-REGULAR$")
    expect(Run("not-dir", ["src-h,file-inc,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL NOT-DIR$")
    expect(Run("eacces-not-absent", ["src-h,eacces,cxx", ALL]), V.format("FAIL"), 1, r"^TID VERDICT FAIL ACCESS-ERROR$")
    expect(Run("slow-op", ["src-h,slow-cxx", ALL], env={"TID_STUB_T": "1"}), V.format("FAIL"), 1, r"^TID VERDICT FAIL TIMEOUT$")
    # ---- the wall ----
    expect(Run("wall-term", [ALL, ALL], env={"TID_STUB_MODE": "stuck", "TID_CONNECT_WALL": "2"}),
           r"TID-EXIT rc=143 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill term ")
    expect(Run("wall-kill", [ALL, ALL], env={"TID_STUB_MODE": "termignore", "TID_CONNECT_WALL": "2"}),
           r"TID-EXIT rc=137 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill kill ")
    # ---- forged or damaged transcripts ----
    expect(Run("forged-pass", [ALL, ALL], env={"TID_STUB_MODE": "forged"}), INV, 1)
    expect(Run("old-python", [ALL, ALL], env={"TID_STUB_MODE": "oldpy"}), INV, 1, r"^TID HDR v2 3\.5$",
           log_re=r"^judged transcript=INVALID verdict=NONE remote-python NONE ")
    expect(Run("lie-recomputed", ["bad-h,inc-h,cxx", ALL], env={"TID_STUB_MODE": "lie"}), INV, 1, r"^TID VERDICT PASS -$")
    expect(Run("stderr-with-valid-stdout", [ALL, ALL], env={"TID_STUB_MODE": "stderr"}),
           r"TID-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=13 out=[A-Za-z0-9]{6}", 1)
    expect(Run("unterminated", [ALL, ALL], env={"TID_STUB_MODE": "unterminated"}), INV, 1)
    expect(Run("nul-byte", [ALL, ALL], env={"TID_STUB_MODE": "nul"}), INV, 1)
    expect(Run("non-ascii", [ALL, ALL], env={"TID_STUB_MODE": "nonascii"}), INV, 1)
    expect(Run("ssh-rc-nonzero", [ALL, ALL], env={"TID_STUB_MODE": "rc7"}),
           r"TID-EXIT rc=7 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1)
    expect(Run("blank-lines", [ALL, ALL], env={"TID_STUB_MODE": "blank"}), INV, 1)
    expect(Run("off-list-line", [ALL, ALL], env={"TID_STUB_MODE": "leak"}), INV, 1)
    expect(Run("sent-changed", [ALL, ALL], env={"TID_STUB_MODE": "mutate"}), INV, 1, log_re=r"^sent-copy-changed$")
    # ---- refusals (no ssh) ----
    for name, kw, want in (
            ("usage-args", {"args": ["x"]}, "USAGE"),
            ("usage-go-format", {"args": ["zz", "/tmp"]}, "USAGE"),
            ("go-mismatch", {"go": "0" * 64}, "GO-MISMATCH"),
            ("no-ac", {"env": {"TID_STUB_POWER": "Battery"}}, "NO-AC"),
            ("pmset-fails", {"env": {"TID_STUB_POWER": "fail"}}, "NO-AC"),
            ("wall-not-integer", {"env": {"TID_CONNECT_WALL": "2s"}}, "USAGE"),
            ("wall-too-long", {"env": {"TID_CONNECT_WALL": "181"}}, "USAGE"),
            ("wall-empty", {"env": {"TID_CONNECT_WALL": ""}}, "USAGE")):
        r = Run(name, [ALL, ALL], **kw)
        ok = r.stdout.strip() == f"TID-REFUSED {want}" and r.rc == 3 and not (r.cap / "ssh-count.txt").exists()
        b = r.boundary()
        check(name, ok and not b, f"{r.stdout!r} rc {r.rc} {b or ''}")
    bm = TMP / "pkg-bound"
    shutil.copytree(TESTPKG, bm)
    with open(bm / "tid-remote.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("bound-mismatch", [ALL, ALL], pkg=bm)
    check("bound-mismatch", r.stdout.strip() == "TID-REFUSED BOUND-MISMATCH" and not (r.cap / "ssh-count.txt").exists()
          and not r.boundary(), r.stdout)
    vm = TMP / "pkg-vbound"
    shutil.copytree(TESTPKG, vm)
    with open(vm / "validate-tid.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("validator-bound-mismatch", [ALL, ALL], pkg=vm)
    check("validator-bound-mismatch", r.stdout.strip() == "TID-REFUSED BOUND-MISMATCH" and
          not (r.cap / "ssh-count.txt").exists() and not r.boundary(), r.stdout)
    # ---- the production package itself ----
    prod_remote = (PKG / "tid-remote.py").read_text()
    prod_conn = (PKG / "connect-tid.sh").read_text()
    check("production-pins", re.search(rf'^H_PIN = "{REAL_H}" ', prod_remote, re.M) is not None and
          re.search(rf'^C_PIN = "{REAL_C}" ', prod_remote, re.M) is not None,
          "the remote's pins are not GENIE R-3_00_04's TuneId.h/.cxx sha256")
    check("production-bound", re.search(rf"^BOUND={sha(PKG / 'tid-remote.py')} ", prod_conn, re.M) is not None and
          re.search(rf"^VBOUND={sha(PKG / 'validate-tid.py')} ", prod_conn, re.M) is not None,
          "BOUND/VBOUND are not the production files' sha256")
    check("production-runas", f"RUNAS='{RUNAS}'\n" in prod_conn, "the run-as string differs")
    test_conn = (TESTPKG / "connect-tid.sh").read_text()
    strip = lambda t: [l for l in t.splitlines() if not re.match(r"V?BOUND=", l)]  # noqa: E731
    check("production-connector-is-tested-copy", strip(prod_conn) == strip(test_conn) and
          len(prod_conn.splitlines()) == len(test_conn.splitlines()), "the tested connector differs beyond BOUND/VBOUND")
    test_remote = (TESTPKG / "tid-remote.py").read_text()
    check("production-remote-is-tested-copy", test_remote.replace(HPIN, REAL_H).replace(CPIN, REAL_C) == prod_remote,
          "the tested remote differs beyond its two pins")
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
