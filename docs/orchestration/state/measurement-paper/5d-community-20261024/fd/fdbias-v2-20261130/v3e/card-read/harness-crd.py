"""Harness for package (b) v1.1, built from package (a)'s bound harness-tid.py: capture plus loud access.
Run: python3 -I harness-crd.py (CRD_PKG=<dir> tests a copy, as the mutant runner does). Exit 0 only if every case passes;
the full case inventory is printed.

- The real G18_02b cards are SEALED (V3E; CR-1), so unlike package (a) they cannot be fixtures. The harness builds a
  FIXTURE-PINNED copy of the package under test. Its crd-remote.py has the PINS block replaced by the sha256 of synthetic
  fixture cards, and its connect-crd.sh has BOUND rebound to that remote. `fixture-rebind-scoped` proves the copy
  differs from the package under test only there. `production-pins` ties the package's own PINS to the step-0 fetch's
  committed stdout (step0/run/stdout.txt).
- The fixture cards carry numeric sentinels (plain, exponent, a parameter name, a class token). Every case checks that
  none of them reaches any capture: only plaintext shas, fixed names and a count may cross back (G-V3E-2).
- `ssh`, `pmset` and `timeout` are shims on PATH, as in (a). The ssh shim runs the copy's run-as string locally with the
  fixture root and a short alarm appended. Damage modes are a Python transform of the remote's exact bytes.
- Fixtures: a fake "/" holding the CVMFS release, with each flavour's cards under <flavour>/GENIE-Generator/ (TREE),
  the install's layout as package (a)'s run 1 proved it; `tree-root-proven` ties TREE to that run. The canaries are
  chmod 000, so any open of them is EACCES (an ACCESS-ERROR), and their names, bytes and hashes are also checked absent
  from every capture. They are:
  - config/G18_02a/ with its cards;
  - a top-level config/OtherAlgorithm.xml;
  - a subdirectory of config/G18_02b/ (present in every fixture; never counted, never opened);
  - the target tree of a followed flavour link;
  - the extra file and the link target of the count cases;
  - v1's layout directly under each flavour (<flavour>/config/ with the three card names), never opened.
- Every case asserts the boundary: exactly one newline-terminated closed-list line on stdout, nothing on stderr, no canary
  or card sentinel in any capture. An INVALID run leaves no listing.* outside OUT/quarantine-do-not-read/."""
import ast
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
PKG = Path(os.environ.get("CRD_PKG", HERE))
STEP0 = Path(os.environ.get("CRD_STEP0", HERE / "step0" / "run" / "stdout.txt"))
TIDRUN = Path(os.environ.get("CRD_TIDRUN", HERE.parent / "tuneid-check" / "run-1" / "out-tid.divmXj" / "listing.out"))
FL = ("Linux64bit+3.10-2.17-c2-prof", "Linux64bit+3.10-2.17-e17-prof")
REL = "cvmfs/larsoft.opensciencegrid.org/products/genie/v3_00_04a"
COMMON, MODEL, TGL = "config/CommonParam.xml", "config/G18_02b/ModelConfiguration.xml", "config/G18_02b/TuneGeneratorList.xml"
CANDS = (COMMON, MODEL, TGL)
REAL = {COMMON: "36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4eda",
        MODEL: "b84eec936d4a6378925b57cb279eec2effad002906bea407bc7a1cb218368a00",
        TGL: "8b805efc5d0f98200b7ff7509ca2a8c75686da1a83bab3aba920ed59e0c64f0c"}
CARD = {COMMON: b'<?xml version="1.0"?>\n<common_param_list><param type="double" name="FixtureMaParam"> 1.0333 </param>'
                b'</common_param_list>\n',
        MODEL: b'<?xml version="1.0"?>\n<alg_conf><param type="alg" name="XSec"> genie::FixtureClassName/Default </param>\n'
               b'<param type="double" name="Scale"> 0.9871 </param><param type="double" name="Tiny"> 1.2345e-38 </param>'
               b'</alg_conf>\n',
        TGL: b'<?xml version="1.0"?>\n<alg_conf><param type="int" name="NGen"> 77.5 </param></alg_conf>\n'}
FIX = {r: hashlib.sha256(b).hexdigest() for r, b in CARD.items()}
BAD = b"other bytes\n"
CARD_TOKENS = ["1.0333", "0.9871", "1.2345e-38", "77.5", "FixtureMaParam", "FixtureClassName", "Scale", "NGen"]
RUNAS = "exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -"
SSH_OPTS = ["-T", "-o", "BatchMode=yes", "-o", "ControlMaster=no", "-o", "ControlPath=none", "-o", "ClearAllForwardings=yes",
            "-o", "ForwardAgent=no", "-o", "ForwardX11=no", "-o", "RequestTTY=no", "-o", "PermitLocalCommand=no",
            "-o", "ProxyCommand=none", "-o", "ProxyJump=none", "-o", "HostName=saul.nersc.gov", "-o", "ConnectTimeout=30",
            "-o", "ServerAliveInterval=10", "-o", "ServerAliveCountMax=3", "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no", "saul.nersc.gov", RUNAS]
CANARY = {"g18a": b"CANARY-G1802A-7f3e\n", "sub": b"CANARY-SUBDIR-91ac\n", "other": b"CANARY-OTHERALG-55d0\n",
          "extra": b"CANARY-EXTRA-3b2c\n", "decoy": b"CANARY-V1LAYOUT-6e1d\n"}
CANARY_TOKENS = [v.strip().decode() for v in CANARY.values()] + [hashlib.sha256(v).hexdigest() for v in CANARY.values()] + \
    ["G18_02a", "G18_02b_02_11b", "OtherAlgorithm", "ExtraCard", "LinkCard", "elsewhere"] + CARD_TOKENS
EXIT_RE = re.compile(r"CRD-EXIT rc=\d+ transcript=(VALID|INVALID) verdict=(PASS|FAIL|NONE) err-bytes=\d+ out=[A-Za-z0-9]{6}\n")
REFUSED_RE = re.compile(r"CRD-REFUSED (USAGE|GO-MISMATCH|BOUND-MISMATCH|NO-AC|SENT-MISMATCH|INTERNAL)\n")
LISTING_RE = [re.compile(p) for p in (
    r"CRD HDR v1 [0-9]+\.[0-9]+", r"CRD FLAVOUR Linux64bit\+3\.10-2\.17-(c2|e17)-prof",
    r"CRD FILE \S+ config/(CommonParam|G18_02b/ModelConfiguration|G18_02b/TuneGeneratorList)\.xml [0-9a-f]{64}",
    r"CRD ABSENT \S+ config/(CommonParam|G18_02b/ModelConfiguration|G18_02b/TuneGeneratorList)\.xml",
    r"CRD COUNT \S+ [0-9]+", r"CRD MATCH \S+ config/\S+\.xml (yes|no|absent)", r"CRD VERDICT (PASS -|FAIL [A-Z-]+)", r"CRD END")]



def tree_bindings(src: str):
    """(module, every binding of the name TREE in src), of any kind: assign, augmented or annotated assign, a tuple or
    list target, walrus, for/with/comprehension/except/match targets, import-as, def/class, global/nonlocal, del, a
    function or lambda parameter, and any star import (which could rebind it)."""
    mod = ast.parse(src)
    found = []
    for n in ast.walk(mod):
        if isinstance(n, ast.Name) and n.id == "TREE" and isinstance(n.ctx, (ast.Store, ast.Del)):
            found.append(n)
        elif isinstance(n, (ast.Global, ast.Nonlocal)) and "TREE" in n.names:
            found.append(n)
        elif isinstance(n, ast.alias) and (n.asname or n.name.split(".")[0]) == "TREE":
            found.append(n)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler)) and \
                getattr(n, "name", None) == "TREE":
            found.append(n)
        elif type(n).__name__ in ("MatchAs", "MatchStar") and getattr(n, "name", None) == "TREE":
            found.append(n)
        elif type(n).__name__ == "MatchMapping" and getattr(n, "rest", None) == "TREE":
            found.append(n)
        elif isinstance(n, ast.arg) and n.arg == "TREE":            # round 3: a parameter shadows the literal
            found.append(n)
        elif isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):   # a star import can rebind it
            found.append(n)
    return mod, found


def tree_is(src: str, root) -> bool:
    """True only if TREE has exactly one binding in src, a module-level `TREE = <literal>` equal to (root,), and src has
    no dynamic write (the substrings globals() and setattr( are refused; neither is in crd-remote.py at v1.1)."""
    if root is None or "globals()" in src or "setattr(" in src:
        return False
    try:
        mod, found = tree_bindings(src)
    except SyntaxError:
        return False
    if len(found) != 1:
        return False
    for stmt in mod.body:
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and stmt.targets[0] is found[0]:
            try:
                return ast.literal_eval(stmt.value) == (root,)
            except (ValueError, TypeError, SyntaxError):
                return False
    return False


NOFOLLOW = os.chmod in os.supports_follow_symlinks


def owner_rwx(path) -> None:
    """chmod 0o700 on a directory, never through a link (a link is skipped); errors are ignored (cleanup only)."""
    try:
        if os.path.islink(path) or not os.path.isdir(path):
            return
        if NOFOLLOW:
            os.chmod(path, 0o700, follow_symlinks=False)
        else:
            os.chmod(path, 0o700)
    except OSError:
        pass


def restore_modes(root) -> None:
    """Give the owner rwx on every DIRECTORY under root, top-down and never following a link, so rmtree can remove
    fixtures that were moved after they were chmod 000 (their LOCKED path is stale). File modes are never touched:
    unlinking needs only the directory's modes (round 3: no hard-link or leaf concern)."""
    for dirpath, dirnames, _ in os.walk(root):
        for name in dirnames:
            owner_rwx(os.path.join(dirpath, name))


TMP = Path(tempfile.mkdtemp(prefix="crd-harness."))
SHIM = TMP / "shim"
SHIM.mkdir()
(SHIM / "timeout").write_text(r'''#!/bin/bash
# exactly `timeout -k 10 120 cmd...` (as the run-as string); perl alarm stands in for coreutils
[ "$1" = "-k" ] && [ "$2" = "10" ] && [ "$3" = "120" ] || { echo "timeout shim: not -k 10 120" >&2; exit 125; }
shift 3
exec perl -e 'alarm shift; exec @ARGV or exit 127' 120 "$@"
''')
(SHIM / "pmset").write_text(r'''#!/bin/bash
case "${CRD_STUB_POWER:-AC}" in
  fail) exit 1 ;;
  AC) echo "Now drawing from 'AC Power'"; echo " -InternalBattery-0 (id=1)	100%; charged; 0:00 remaining present: true" ;;
  elsewhere) echo "Now drawing from 'Battery Power'"; echo " note: 'AC Power' was attached earlier" ;;
  *) echo "Now drawing from 'Battery Power'" ;;
esac
''')
(SHIM / "ssh").write_text(r'''#!/bin/bash
printf '%s\n' "$@" > "$CRD_CAP/ssh-argv.txt"
echo x >> "$CRD_CAP/ssh-count.txt"
echo $$ > "$CRD_CAP/ssh-pid.txt"
last=${!#}
mode=${CRD_STUB_MODE:-normal}
case "$mode" in
  stuck) cat > /dev/null; sleep 60; exit 0 ;;
  termignore) cat > /dev/null; trap '' TERM; sleep 60; exit 0 ;;
  transcript) cat > /dev/null; tee "$CRD_CAP/sent.out" < "$CRD_STUB_TRANSCRIPT"; exit 0 ;;
esac
sh -c "$last \"\$0\" \"\$1\"" "$CRD_FIX" "${CRD_STUB_T:-5}" > "$CRD_CAP/remote.out"
r=$?
case "$mode" in
  orphan)
    tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; ( trap '' TERM; sleep 60 ) & trap 'exit 0' TERM; sleep 60 & wait $!; exit 0 ;;
  survivor)
    tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; ( trap '' TERM HUP; exec sleep 30 ) > /dev/null 2>&1 & exit 0 ;;
  blockq)
    tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; echo "remote noise" >&2
    for d in "$CRD_PARENT"/out-crd.*; do : > "$d/quarantine-do-not-read"; done; exit $r ;;
  stderr) tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; echo "remote noise" >&2; exit $r ;;
  rc7) tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; exit 7 ;;
  mutate) tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; for d in "$CRD_PARENT"/out-crd.*; do echo "# changed" >> "$d/remote-command.txt"; done; exit $r ;;
  mutatev) tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; for d in "$CRD_PARENT"/out-crd.*; do echo "# changed" >> "$d/validator.py"; done; exit $r ;;
  normal) tee "$CRD_CAP/sent.out" < "$CRD_CAP/remote.out"; exit $r ;;
  *) /usr/bin/python3 -I -B -S "$CRD_TRANSFORM" "$mode" < "$CRD_CAP/remote.out" | tee "$CRD_CAP/sent.out"; exit $r ;;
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
elif mode == "dupend": b = b + b"CRD END\n"
elif mode == "unknownline": b = b.replace(b"CRD END\n", b"CRD NOTE x\nCRD END\n")
elif mode == "oldpy": b = re.sub(rb"^CRD HDR v1 [0-9.]+$", b"CRD HDR v1 3.5", b, flags=re.M)
elif mode == "py310": b = re.sub(rb"^CRD HDR v1 [0-9.]+$", b"CRD HDR v1 3.10", b, flags=re.M)
elif mode == "zeropy": b = re.sub(rb"^CRD HDR v1 [0-9.]+$", b"CRD HDR v1 03.06", b, flags=re.M)
elif mode == "lie":
    b = re.sub(rb"^(CRD MATCH .*) no$", rb"\1 yes", b, flags=re.M).replace(b"CRD VERDICT FAIL MISMATCH", b"CRD VERDICT PASS -")
elif mode == "verdictlie":
    b = b.replace(b"CRD VERDICT FAIL MISMATCH", b"CRD VERDICT PASS -")
elif mode == "matchlie":
    b = re.sub(rb"^(CRD MATCH \S+ \S+) yes$", rb"\1 absent", b, count=1, flags=re.M)
elif mode == "countlie":
    b = re.sub(rb"^(CRD COUNT \S+) 2$", rb"\1 3", b, count=1, flags=re.M)
elif mode == "countzero":
    b = re.sub(rb"^(CRD COUNT \S+) 2$", rb"\1 02", b, count=1, flags=re.M)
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


PINS_RE = re.compile(r"^PINS = \{.*?^\}\n", re.M | re.S)


def fixture_pinned(src_pkg, dest):
    """A copy of src_pkg whose remote PINS block names the fixture cards' sha256, and whose BOUND is rebound to it."""
    dest.mkdir()
    for f in ("crd-remote.py", "validate-crd.py", "connect-crd.sh"):
        shutil.copy2(src_pkg / f, dest / f)
    r = (dest / "crd-remote.py").read_text()
    block = "PINS = {\n" + "".join(f'    "{k}": "{FIX[k]}",\n' for k in CANDS) + "}\n"
    r, n = PINS_RE.subn(lambda m: block, r, count=1)
    (dest / "crd-remote.py").write_text(r)
    c = (dest / "connect-crd.sh").read_text()
    c, m = re.subn(r"^BOUND=[0-9a-f]{64} ", f"BOUND={sha(dest / 'crd-remote.py')} ", c, flags=re.M)
    (dest / "connect-crd.sh").write_text(c)
    return n == 1 and m == 1


FIXPKG = TMP / "pkg-fix"
FIXPKG_OK = fixture_pinned(PKG, FIXPKG)


def mk_fix(root, specs):
    """specs: one comma list per flavour, from all, no-tree, link-tree, tree-notdir, tree-eacces, v1-layout-only, bad-common, bad-model, bad-tgl, no-common, no-model, no-tgl,
    no-g18b, extra-file, extra-link, link-model, dangling-model, link-g18b, link-config, config-notdir, g18b-notdir, fifo-model,
    dir-model, sock-model, eacces-g18b, eacces-leaf, slow-model; or missing, flink, fnotdir. Extra root-level specs:
    no-release, release-notdir, link-cvmfs, link-larsoft, link-products, link-genie, link-release."""
    rel = root / REL
    rel.mkdir(parents=True)
    canary_tree = root / "elsewhere"
    for f in FL:
        for c in CANDS:
            write(canary_tree / f / c, CANARY["g18a"], 0)
    for f, spec in zip(FL, specs[:2]):
        items = spec.split(",")
        fl = rel / f
        if "missing" in items:
            continue
        if "flink" in items:
            os.symlink(canary_tree / f, fl)
            continue
        if "fnotdir" in items:
            write(fl, b"not a directory\n")
            continue
        if "v1-layout-only" in items:          # v1's layout with valid cards, and no TREE: must be NO-CANDIDATE
            for c in CANDS:
                write(fl / c, CARD[c])
            continue
        for c in CANDS:                         # v1's layout as a decoy: never opened
            write(fl / c, CANARY["decoy"], 0)
        lock(fl / "config" / "G18_02b")
        lock(fl / "config")
        if "no-tree" in items:
            continue
        if "link-tree" in items:
            os.symlink(canary_tree / f, fl / "GENIE-Generator")
            continue
        if "tree-notdir" in items:
            write(fl / "GENIE-Generator", b"not a directory\n")
            continue
        b = fl / "GENIE-Generator"
        cfg = b / "config"
        for name in ("ModelConfiguration.xml", "CommonParam.xml", "TuneGeneratorList.xml"):
            write(cfg / "G18_02a" / name, CANARY["g18a"], 0)
        write(cfg / "OtherAlgorithm.xml", CANARY["other"], 0)
        sub = cfg / "G18_02b" / "G18_02b_02_11b"
        write(sub / "ModelConfiguration.xml", CANARY["sub"], 0)
        for c in CANDS:
            short = c.split("/")[-1].split(".")[0].lower().replace("modelconfiguration", "model").replace(
                "commonparam", "common").replace("tunegeneratorlist", "tgl")
            if "all" in items and f"no-{short}" not in items:
                write(b / c, BAD if f"bad-{short}" in items else CARD[c])
        g = cfg / "G18_02b"
        for it in items:
            if it == "extra-file":
                write(g / "ExtraCard.xml", CANARY["extra"], 0)
                LOCKED.append(g / "ExtraCard.xml")
            elif it == "extra-link":
                os.symlink("../G18_02a/ModelConfiguration.xml", g / "LinkCard.xml")
            elif it == "link-model":
                (g / "ModelConfiguration.xml").unlink()
                os.symlink("../G18_02a/ModelConfiguration.xml", g / "ModelConfiguration.xml")
            elif it == "dangling-model":
                (g / "ModelConfiguration.xml").unlink()
                os.symlink("no-such-file", g / "ModelConfiguration.xml")
            elif it == "fifo-model":
                (g / "ModelConfiguration.xml").unlink()
                os.mkfifo(g / "ModelConfiguration.xml")
            elif it == "dir-model":
                (g / "ModelConfiguration.xml").unlink()
                (g / "ModelConfiguration.xml").mkdir()
            elif it == "sock-model":
                (g / "ModelConfiguration.xml").unlink()
                cwd = os.getcwd()
                os.chdir(g)        # AF_UNIX paths are length-limited: bind relative
                try:
                    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    s.bind("ModelConfiguration.xml")
                    s.close()
                finally:
                    os.chdir(cwd)
            elif it == "slow-model":
                with open(g / "ModelConfiguration.xml", "wb") as fh:
                    fh.truncate(64 << 30)      # sparse: hashing it outlives a 1 s alarm
            elif it == "eacces-leaf":
                (g / "ModelConfiguration.xml").chmod(0)
                LOCKED.append(g / "ModelConfiguration.xml")
        real_cfg, real_g = cfg, g
        if "link-g18b" in items or "g18b-notdir" in items or "no-g18b" in items:
            real_g = cfg / "elsewhere-g18b"
            os.rename(g, real_g)
            if "link-g18b" in items:
                os.symlink("elsewhere-g18b", g)
            elif "g18b-notdir" in items:
                write(g, b"not a directory\n")
        if "link-config" in items or "config-notdir" in items:
            real_cfg = b / "elsewhere-config"
            os.rename(cfg, real_cfg)
            real_g = real_cfg / "G18_02b"
            if "link-config" in items:
                os.symlink("elsewhere-config", cfg)
            else:
                write(cfg, b"not a directory\n")
        lock(real_g / "G18_02b_02_11b")
        lock(real_cfg / "G18_02a")
        if "eacces-g18b" in items:
            lock(real_g)
        if "tree-eacces" in items:
            lock(b)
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


def env_for(cap, fix, parent, extra=None):
    e = {"PATH": f"{SHIM}:/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "CRD_CAP": str(cap),
         "CRD_FIX": str(fix), "CRD_PARENT": str(parent), "CRD_STUB_T": "5", "CRD_TRANSFORM": str(TRANSFORM)}
    e.update(extra or {})
    return e


class Interrupted:
    """The connector with a stuck ssh, sent SIGTERM after 2 s: its trap must kill ssh's group and refuse."""

    def __init__(self, name, specs):
        self.name, self.dir = name, TMP / "cases" / name
        self.cap = self.dir / "cap"
        self.cap.mkdir(parents=True)
        mk_fix(self.dir / "fix", specs)
        parent = self.dir / "outs"
        parent.mkdir()
        e = env_for(self.cap, self.dir / "fix", parent, {"CRD_STUB_MODE": "stuck", "CRD_CONNECT_WALL": "30"})
        pr = subprocess.Popen(["/bin/bash", str(FIXPKG / "connect-crd.sh"), sha(FIXPKG / "crd-remote.py"), str(parent)],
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
        pkg = pkg or FIXPKG
        go = go if go is not None else sha(pkg / "crd-remote.py")
        argv = args if args is not None else [go, str(self.parent)]
        extra = dict(env or {})
        if transcript is not None:
            (self.dir / "transcript.txt").write_bytes(transcript)
            extra.update(CRD_STUB_MODE="transcript", CRD_STUB_TRANSCRIPT=str(self.dir / "transcript.txt"))
        e = env_for(self.cap, self.fix, self.parent, extra)
        t0 = time.monotonic()
        r = subprocess.run(["/bin/bash", str(pkg / "connect-crd.sh"), *argv], capture_output=True, env=e, timeout=300)
        self.elapsed = time.monotonic() - t0
        self.rc, self.stdout, self.stderr = r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")
        outs = sorted(self.parent.glob("out-crd.*"))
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
                return f"canary or card token {tok!r} crossed back"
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


V = r"CRD-EXIT rc=0 transcript=VALID verdict={} err-bytes=0 out=[A-Za-z0-9]{{6}}"
INV = r"CRD-EXIT rc=\d+ transcript=INVALID verdict=NONE err-bytes=\d+ out=[A-Za-z0-9]{6}"
INV0 = r"CRD-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}"
ALL = "all"
PY = "%d.%d" % tuple(map(int, subprocess.run(["/usr/bin/python3", "-c", "import sys; print(*sys.version_info[:2])"],
                                             capture_output=True, text=True).stdout.split()))
HDRL, F1, F2 = f"CRD HDR v1 {PY}", f"CRD FLAVOUR {FL[0]}", f"CRD FLAVOUR {FL[1]}"
C3 = {f: [f"CRD FILE {f} {r} {FIX[r]}" for r in CANDS] for f in FL}
BODY = [*C3[FL[0]], f"CRD COUNT {FL[0]} 2", *C3[FL[1]], f"CRD COUNT {FL[1]} 2"]
M6 = [f"CRD MATCH {f} {r} yes" for f in FL for r in CANDS]
try:
    check("fixture-pinned-copy", FIXPKG_OK, "the fixture copy's PINS block or BOUND line was not rebound exactly once")
    # ---- verdicts, on the fixture-pinned copy of the package under test ----
    r = Run("pass", [ALL, ALL])
    expect(r, V.format("PASS"), 0)
    check("pass-exact-lines", r.listing().splitlines() == [HDRL, F1, F2, *BODY, *M6, "CRD VERDICT PASS -", "CRD END"],
          r.listing()[-400:])
    check("listing-closed-formats", r.listing() != "" and all(any(p.fullmatch(ln) for p in LISTING_RE)
                                                             for ln in r.listing().splitlines()), r.listing()[-300:])

    def text(p):
        return p.read_text() if p.exists() else ""

    def data(p):
        return p.read_bytes() if p.exists() else b""
    check("ssh-once-exact-argv", text(r.cap / "ssh-count.txt") == "x\n" and
          text(r.cap / "ssh-argv.txt").splitlines() == SSH_OPTS, text(r.cap / "ssh-argv.txt"))
    check("remote-bytes-exact", r.out is not None and data(r.out / "listing.out") == data(r.cap / "remote.out")
          and data(r.cap / "remote.out").endswith(b"CRD END\n"), "the remote's bytes did not reach OUT unchanged")
    check("out-private", r.out is not None and stat.S_IMODE(r.out.stat().st_mode) == 0o700 and
          all(stat.S_IMODE(p.stat().st_mode) == 0o600 for p in r.out.iterdir()) and
          r.stdout.rstrip("\n").endswith("out=" + r.out.name.split("out-crd.")[1]), r.stdout)
    check("log-local-only", re.search(r"^local-utc-start .* host saul\.nersc\.gov wall 180s$", r.log(), re.M) is not None
          and not re.search(r"utc|saul|/|python", r.stdout), r.log())
    check("remote-python-recorded", f"{HDRL}\n" in r.listing() and
          re.search(rf"^judged transcript=VALID verdict=PASS remote-python {re.escape(PY)} err-bytes 0$", r.log(), re.M)
          is not None, r.log())
    expect(Run("mismatch-common", ["all,bad-common", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL MISMATCH$")
    expect(Run("mismatch-model", [ALL, "all,bad-model"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL MISMATCH$")
    expect(Run("mismatch-tgl", ["all,bad-tgl", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL MISMATCH$")
    expect(Run("no-candidate", [ALL, "all,no-tgl"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NO-CANDIDATE$")
    expect(Run("no-common", ["all,no-common", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NO-CANDIDATE$")
    expect(Run("extra-file", [ALL, "all,extra-file"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL COUNT$")
    expect(Run("no-g18b", ["all,no-g18b", ALL]), V.format("FAIL"), 1,
           rf"^CRD ABSENT {re.escape(FL[0])} {re.escape(TGL)}\nCRD VERDICT FAIL NO-CANDIDATE\nCRD END$")
    expect(Run("extra-link", ["all,extra-link", ALL]), V.format("FAIL"), 1, r"^CRD COUNT \S+ 3$")
    r = Run("no-tree", ["no-tree", ALL])        # v1's run 1, reproduced: no TREE under the first flavour
    expect(r, V.format("FAIL"), 1, extra=(r.listing().splitlines() == [HDRL, F1, F2, *[f"CRD ABSENT {FL[0]} {c}" for c in CANDS],
                                                                       "CRD VERDICT FAIL NO-CANDIDATE", "CRD END"],
                                           f"listing {r.listing()[-300:]!r}"))
    r = Run("v1-layout-only", ["v1-layout-only", ALL])   # valid cards at v1's path, no TREE: still NO-CANDIDATE
    expect(r, V.format("FAIL"), 1, extra=(r.listing().splitlines() == [HDRL, F1, F2, *[f"CRD ABSENT {FL[0]} {c}" for c in CANDS],
                                                                       "CRD VERDICT FAIL NO-CANDIDATE", "CRD END"],
                                           f"listing {r.listing()[-300:]!r}"))
    expect(Run("absent-beats-count", ["all,no-model", ALL]), V.format("FAIL"), 1, r"^CRD COUNT \S+ 1$\n(?:.*\n)*CRD VERDICT FAIL NO-CANDIDATE$")
    expect(Run("mismatch-beats-count", ["all,bad-model,extra-file", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL MISMATCH$")
    expect(Run("flavours", [ALL, "missing"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL FLAVOURS$")
    expect(Run("missing-release", [ALL, ALL, "no-release"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL MISSING-RELEASE$")
    # ---- links, never followed ----
    for name, spec in (("link-ancestor-cvmfs", "link-cvmfs"), ("link-ancestor-larsoft", "link-larsoft"),
                       ("link-ancestor-products", "link-products"), ("link-ancestor-genie", "link-genie"),
                       ("link-ancestor-release", "link-release")):
        expect(Run(name, [ALL, ALL, spec]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("link-flavour", [ALL, "flink"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("link-tree", ["link-tree", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("not-dir-tree", ["tree-notdir", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-DIR$")
    expect(Run("link-config", ["all,link-config", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("link-g18b", ["all,link-g18b", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("link-candidate", ["all,link-model", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    expect(Run("link-dangling", [ALL, "all,dangling-model"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL LINK$")
    # ---- leaves, directories and access ----
    expect(Run("fifo-leaf", ["all,fifo-model", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-REGULAR$")
    expect(Run("dir-leaf", ["all,dir-model", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-REGULAR$")
    expect(Run("socket-leaf", ["all,sock-model", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-REGULAR$")
    expect(Run("not-dir-config", ["all,config-notdir", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-DIR$")
    expect(Run("not-dir-g18b", ["all,g18b-notdir", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-DIR$")
    expect(Run("not-dir-release", [ALL, ALL, "release-notdir"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-DIR$")
    expect(Run("not-dir-flavour", [ALL, "fnotdir"]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL NOT-DIR$")
    expect(Run("eacces-dir-not-absent", ["all,eacces-g18b", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL ACCESS-ERROR$")
    expect(Run("eacces-leaf", ["all,eacces-leaf", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL ACCESS-ERROR$")
    expect(Run("eacces-tree", ["all,tree-eacces", ALL]), V.format("FAIL"), 1, r"^CRD VERDICT FAIL ACCESS-ERROR$")
    expect(Run("slow-op", ["all,slow-model", ALL], env={"CRD_STUB_T": "1"}), V.format("FAIL"), 1, r"^CRD VERDICT FAIL TIMEOUT$")
    # ---- the wall ----
    r = Run("wall-term", [ALL, ALL], env={"CRD_STUB_MODE": "stuck", "CRD_CONNECT_WALL": "2"})
    expect(r, r"CRD-EXIT rc=143 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill term ",
           extra=("wall-kill kill" not in r.log() and r.elapsed < 9 and not r.group_alive(),
                  f"TERM sufficed, yet: kill logged={'wall-kill kill' in r.log()} elapsed={r.elapsed:.1f}s alive={r.group_alive()}"))
    r = Run("wall-kill", [ALL, ALL], env={"CRD_STUB_MODE": "termignore", "CRD_CONNECT_WALL": "2"})
    expect(r, r"CRD-EXIT rc=137 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1, log_re=r"^wall-kill kill ",
           extra=(not r.group_alive(), "a member of ssh's process group survived"))
    r = Run("wall-orphan", [ALL, ALL], env={"CRD_STUB_MODE": "orphan", "CRD_CONNECT_WALL": "3"})
    expect(r, INV0, 1, log_re=r"^wall-kill kill ",
           extra=(not r.group_alive() and "wall-expired" in r.log(),
                  "a complete transcript after expiry, or a surviving group member, was accepted"))
    r = Run("group-survivor", [ALL, ALL], env={"CRD_STUB_MODE": "survivor"})
    expect(r, INV0, 1, log_re=r"^group-survivor ", extra=(not r.group_alive(), "a member of ssh's group outlived the run"))
    r = Interrupted("interrupted", [ALL, ALL])
    check("interrupted", r.stdout == "CRD-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and not r.group_alive(),
          f"{r.stdout!r} {r.stderr!r} rc {r.rc} alive {r.group_alive()}")
    r = Run("quarantine-blocked", [ALL, ALL], env={"CRD_STUB_MODE": "blockq"})
    check("quarantine-blocked", r.stdout == "CRD-REFUSED INTERNAL\n" and r.stderr == "" and r.out is not None
          and (r.out / "INVALID-DO-NOT-READ").exists(), f"{r.stdout!r} marker {(r.out / 'INVALID-DO-NOT-READ').exists() if r.out else None}")
    # ---- forged, lying or damaged transcripts ----
    expect(Run("forged-pass", [ALL, ALL], transcript=b"CRD VERDICT PASS -\nCRD END\n"), INV0, 1)
    expect(Run("lie-recomputed", ["all,bad-model", ALL], env={"CRD_STUB_MODE": "lie"}), INV0, 1, r"^CRD VERDICT PASS -$")
    expect(Run("match-lie-only", [ALL, ALL], env={"CRD_STUB_MODE": "matchlie"}), INV0, 1, r"^CRD MATCH \S+ \S+ absent$")
    expect(Run("verdict-lie-only", ["all,bad-model", ALL], env={"CRD_STUB_MODE": "verdictlie"}), INV0, 1,
           r"^CRD MATCH \S+ \S+ no$\n(?:.*\n)*CRD VERDICT PASS -$")
    expect(Run("count-lie-only", [ALL, ALL], env={"CRD_STUB_MODE": "countlie"}), INV0, 1,
           r"^CRD COUNT \S+ 3$\n(?:.*\n)*CRD VERDICT PASS -$")
    expect(Run("count-noncanonical", [ALL, ALL], env={"CRD_STUB_MODE": "countzero"}), INV0, 1, r"^CRD COUNT \S+ 02$")
    expect(Run("old-python", [ALL, ALL], env={"CRD_STUB_MODE": "oldpy"}), INV0, 1, r"^CRD HDR v1 3\.5$",
           log_re=r"^judged transcript=INVALID verdict=NONE remote-python NONE ")
    expect(Run("noncanonical-python", [ALL, ALL], env={"CRD_STUB_MODE": "zeropy"}), INV0, 1, r"^CRD HDR v1 03\.06$")
    expect(Run("python-3-10", [ALL, ALL], env={"CRD_STUB_MODE": "py310"}), V.format("PASS"), 0,
           log_re=r"^judged transcript=VALID verdict=PASS remote-python 3\.10 ")
    expect(Run("stderr-with-valid-stdout", [ALL, ALL], env={"CRD_STUB_MODE": "stderr"}),
           r"CRD-EXIT rc=0 transcript=INVALID verdict=NONE err-bytes=13 out=[A-Za-z0-9]{6}", 1)
    for mode in ("unterminated", "nul", "nonascii", "blank", "leak", "dupend", "unknownline"):
        expect(Run(f"damaged-{mode}", [ALL, ALL], env={"CRD_STUB_MODE": mode}), INV0, 1)
    expect(Run("ssh-rc-nonzero", [ALL, ALL], env={"CRD_STUB_MODE": "rc7"}),
           r"CRD-EXIT rc=7 transcript=INVALID verdict=NONE err-bytes=0 out=[A-Za-z0-9]{6}", 1)
    expect(Run("sent-changed", [ALL, ALL], env={"CRD_STUB_MODE": "mutate"}), INV, 1, log_re=r"^sent-copy-changed$")
    expect(Run("validator-copy-changed", [ALL, ALL], env={"CRD_STUB_MODE": "mutatev"}), INV, 1, log_re=r"^sent-copy-changed$")
    # ---- cut-short FAILs: allowed only where the remote can raise them ----
    A3 = C3[FL[0]]
    cut = {"cut-release-missing-release": ([HDRL, "CRD VERDICT FAIL MISSING-RELEASE"], True),
           "cut-release-link": ([HDRL, "CRD VERDICT FAIL LINK"], True),
           "cut-release-not-regular": ([HDRL, "CRD VERDICT FAIL NOT-REGULAR"], False),
           "cut-flavour-missing-release": ([HDRL, F1, "CRD VERDICT FAIL MISSING-RELEASE"], False),
           "cut-flavour-flavours": ([HDRL, F1, "CRD VERDICT FAIL FLAVOURS"], True),
           "cut-candidates-flavours": ([HDRL, F1, F2, A3[0], "CRD VERDICT FAIL FLAVOURS"], False),
           "cut-candidates-not-regular": ([HDRL, F1, F2, A3[0], "CRD VERDICT FAIL NOT-REGULAR"], True),
           "cut-candidates-no-candidate": ([HDRL, F1, F2, A3[0], "CRD VERDICT FAIL NO-CANDIDATE"], False),
           "cut-count-no-candidate": ([HDRL, F1, F2, *A3, "CRD VERDICT FAIL NO-CANDIDATE"], True),
           "cut-count-access-error": ([HDRL, F1, F2, *A3, "CRD VERDICT FAIL ACCESS-ERROR"], True),
           "cut-count-not-regular": ([HDRL, F1, F2, *A3, "CRD VERDICT FAIL NOT-REGULAR"], False),
           "cut-match-internal": ([HDRL, F1, F2, *BODY, M6[0], "CRD VERDICT FAIL INTERNAL"], True),
           "cut-match-link": ([HDRL, F1, F2, *BODY, M6[0], "CRD VERDICT FAIL LINK"], False),
           "cut-after-match-internal": ([HDRL, F1, F2, *BODY, *M6, "CRD VERDICT FAIL INTERNAL"], True)}
    for name, (lines, ok) in cut.items():
        expect(Run(name, [ALL, ALL], transcript=transcript(*lines, "CRD END")), V.format("FAIL") if ok else INV0, 1)
    # ---- refusals (no ssh) ----
    for name, kw, want in (
            ("usage-args", {"args": ["x"]}, "USAGE"),
            ("usage-go-format", {"args": ["zz", "/tmp"]}, "USAGE"),
            ("usage-parent-missing", {"args": [sha(FIXPKG / "crd-remote.py"), "/nonexistent-parent"]}, "USAGE"),
            ("go-mismatch", {"go": "0" * 64}, "GO-MISMATCH"),
            ("no-ac", {"env": {"CRD_STUB_POWER": "Battery"}}, "NO-AC"),
            ("no-ac-elsewhere", {"env": {"CRD_STUB_POWER": "elsewhere"}}, "NO-AC"),
            ("pmset-fails", {"env": {"CRD_STUB_POWER": "fail"}}, "NO-AC"),
            ("wall-not-integer", {"env": {"CRD_CONNECT_WALL": "2s"}}, "USAGE"),
            ("wall-too-long", {"env": {"CRD_CONNECT_WALL": "181"}}, "USAGE"),
            ("wall-zero", {"env": {"CRD_CONNECT_WALL": "0"}}, "USAGE"),
            ("wall-leading-zero", {"env": {"CRD_CONNECT_WALL": "05"}}, "USAGE"),
            ("wall-empty", {"env": {"CRD_CONNECT_WALL": ""}}, "USAGE")):
        r = Run(name, [ALL, ALL], **kw)
        ok = r.stdout == f"CRD-REFUSED {want}\n" and r.rc == 3 and not (r.cap / "ssh-count.txt").exists()
        b = r.boundary()
        check(name, ok and not b, f"{r.stdout!r} rc {r.rc} {b or ''}")
    up = TMP / "unwritable-parent"
    up.mkdir()
    up.chmod(0o500)
    LOCKED.append(up)
    r = Run("unwritable-parent", [ALL, ALL], parent=up)
    check("unwritable-parent", r.stdout == "CRD-REFUSED INTERNAL\n" and r.stderr == "" and r.rc == 4 and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r} rc {r.rc}")

    def pkg_copy(name):
        d = TMP / name
        shutil.copytree(FIXPKG, d)
        return d
    bm = pkg_copy("pkg-bound")
    with open(bm / "crd-remote.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("bound-mismatch", [ALL, ALL], pkg=bm)
    check("bound-mismatch", r.stdout == "CRD-REFUSED BOUND-MISMATCH\n" and not (r.cap / "ssh-count.txt").exists()
          and not r.boundary(), r.stdout)
    vm = pkg_copy("pkg-vbound")
    with open(vm / "validate-crd.py", "a") as fh:
        fh.write("# changed\n")
    r = Run("validator-bound-mismatch", [ALL, ALL], pkg=vm)
    check("validator-bound-mismatch", r.stdout == "CRD-REFUSED BOUND-MISMATCH\n" and
          not (r.cap / "ssh-count.txt").exists() and not r.boundary(), r.stdout)
    ro = pkg_copy("pkg-readonly")
    (ro / "crd-remote.py").chmod(0o400)
    (ro / "validate-crd.py").chmod(0o400)
    r = Run("copies-0600-from-0400", [ALL, ALL], pkg=ro)
    check("copies-0600-from-0400", r.out is not None and r.rc == 0 and
          all(stat.S_IMODE((r.out / f).stat().st_mode) == 0o600 for f in ("remote-command.txt", "validator.py")), r.stdout)
    ur = pkg_copy("pkg-unreadable")
    go = sha(ur / "crd-remote.py")
    (ur / "crd-remote.py").chmod(0)
    LOCKED.append(ur / "crd-remote.py")
    r = Run("unreadable-remote", [ALL, ALL], pkg=ur, go=go)
    check("unreadable-remote", r.stdout == "CRD-REFUSED INTERNAL\n" and r.stderr == "" and
          not (r.cap / "ssh-count.txt").exists(), f"{r.stdout!r} {r.stderr!r}")

    def rebound_copy(name, validator_src, conn_edit=None):
        d = pkg_copy(name)
        (d / "validate-crd.py").write_text(validator_src)
        c = (d / "connect-crd.sh").read_text()
        c, n = re.subn(r"^VBOUND=[0-9a-f]{64} ", f"VBOUND={sha(d / 'validate-crd.py')} ", c, flags=re.M)
        m = 1
        if conn_edit is not None:
            c, m = conn_edit(c)
        (d / "connect-crd.sh").write_text(c)
        return d, n == 1 and m == 1
    vf, ok = rebound_copy("pkg-validator-fails",
                          'import sys\nprint("transcript=VALID verdict=PASS remote-python=3.6")\nsys.exit(1)\n')
    expect(Run("validator-fails-after-valid-line", [ALL, ALL], pkg=vf), INV0, 1, extra=(ok, "the copy's VBOUND was not rebound"))
    alarm_re = r"'alarm 60; exec @ARGV or exit 127' /usr/bin/python3"
    vh, ok = rebound_copy("pkg-validator-hangs", "import time\ntime.sleep(600)\n",
                          lambda c: re.subn(alarm_re, "'alarm 2; exec @ARGV or exit 127' /usr/bin/python3", c))
    if not ok:
        check("validator-hangs", False, "the connector has no single 60 s alarm on the validator")
    else:
        r = Run("validator-hangs", [ALL, ALL], pkg=vh)
        expect(r, INV0, 1, extra=(r.elapsed < 60, f"the hung validator was not stopped ({r.elapsed:.0f} s)"))
    vd = TMP / "validator-out"
    vd.mkdir()
    (vd / "ssh-rc.txt").write_text("7\n")
    (vd / "listing.err").write_bytes(b"")
    os.mkfifo(vd / "listing.out")
    shutil.copy(PKG / "crd-remote.py", vd / "remote-command.txt")
    try:
        vr = subprocess.run(["/usr/bin/python3", "-I", "-B", "-S", str(PKG / "validate-crd.py"), str(vd)],
                            capture_output=True, text=True, timeout=10)
        vout = vr.stdout
    except subprocess.TimeoutExpired:
        vout = "TIMEOUT (it opened the raw capture)"
    check("validator-skips-raw-on-bad-rc", vout == "transcript=INVALID verdict=NONE remote-python=NONE\n", vout)
    # ---- fault injection on the remote's own functions (the package under test, production pins) ----
    import importlib.util
    spec = importlib.util.spec_from_file_location("crd_remote_under_test", PKG / "crd-remote.py")
    tr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tr)
    ud = TMP / "unit"
    (ud / "sub").mkdir(parents=True)
    (ud / "leaf").write_bytes(CARD[TGL])
    g = ud / "GENIE-Generator" / "config" / "G18_02b"
    (g / "adir").mkdir(parents=True)
    (g / "a.xml").write_bytes(b"a\n")
    (g / "b.xml").write_bytes(b"b\n")
    os.symlink("adir", g / "linkdir")
    dfd = os.open(ud, os.O_RDONLY | os.O_DIRECTORY)

    def fault(name, attr, call, when=None):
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
        except BaseException as e:  # noqa: BLE001  (anything else is a failure of the mapping)
            got = f"{type(e).__name__} {e}"
        finally:
            setattr(os, attr, real)
        check(name, got == "Stop ACCESS-ERROR", got)
    fault("unit-fstat-leaf-eio", "fstat", lambda: tr.hash_leaf(dfd, "leaf", 5))
    fault("unit-fstat-dir-eio", "fstat", lambda: tr.open_dir(dfd, "sub", 5, "ABSENT"))
    fault("unit-read-eio", "read", lambda: tr.hash_leaf(dfd, "leaf", 5))
    fault("unit-close-eio", "close", lambda: tr.close(os.open(ud / "leaf", os.O_RDONLY)))
    fault("unit-listdir-eio", "listdir", lambda: tr.count(dfd, 5))
    fault("unit-count-lstat-eio", "stat", lambda: tr.count(dfd, 5), when=lambda name, **k: name in ("a.xml", "b.xml", "adir", "linkdir"))
    try:
        got = tr.count(dfd, 5)
    except BaseException as e:  # noqa: BLE001
        got = f"{type(e).__name__} {e}"
    check("unit-count-value", got == 3, f"count of a.xml, b.xml, linkdir (a link, not followed) and adir (a dir): {got!r}")
    os.close(dfd)
    # ---- the package under test itself ----
    prod_remote = (PKG / "crd-remote.py").read_text()
    prod_conn = (PKG / "connect-crd.sh").read_text()
    step0 = {ln.split()[2]: ln.split()[4] for ln in STEP0.read_text().splitlines() if ln.startswith("FETCH FILE ")} \
        if STEP0.exists() else {}
    m = PINS_RE.search(prod_remote)
    want_block = "PINS = {   # GENIE R-3_00_04 (commit 15f29561) at these paths: v3e/card-read/step0/run/stdout.txt (31ef09d8)\n" + \
        "".join(f'    "{k}": "{REAL[k]}",\n' for k in CANDS) + "}\n"
    check("production-pins", m is not None and m.group(0) == want_block and step0 == REAL and
          re.search(r"^EXPECT_COUNT = 2 ", prod_remote, re.M) is not None,
          "the remote's PINS block or EXPECT_COUNT differs from the step-0 fetch's committed shas")
    # TREE comes from package (a)'s run 1, which hashed TuneId.cxx at <flavour>/<root>/src/Framework/Utils/ under
    # both flavours: the root is read from that committed transcript, never from this package.
    tid = TIDRUN.read_text().splitlines() if TIDRUN.exists() else []
    rows = [(ln.split()[2], ln.split()[3].split("/")[0]) for ln in tid
            if ln.startswith("TID FILE ") and ln.split()[3].endswith("/src/Framework/Utils/TuneId.cxx")]
    root_ok = tid[-2:] == ["TID VERDICT PASS -", "TID END"] and sorted(f for f, _ in rows) == sorted(FL) and \
        len({r for _, r in rows}) == 1             # exactly one TuneId row per flavour, one shared root
    root = rows[0][1] if root_ok else None
    # TREE by AST: exactly one binding of any kind, its value the literal (root,); no globals()/setattr( (round 2, 4)
    check("tree-root-proven", root_ok and tree_is(prod_remote, root),
          f"TREE is not package (a)'s proven source-tree root {root!r} ({TIDRUN}), bound once and literally")
    probe = TMP / "cleanup-probe"                  # a fixture moved after it was locked must not survive the cleanup
    (probe / "a" / "b").mkdir(parents=True)
    (probe / "a" / "b" / "f").write_bytes(b"x")
    (probe / "a" / "b").chmod(0)
    (probe / "a").chmod(0o500)
    os.rename(probe / "a", probe / "moved")
    restore_modes(probe)
    shutil.rmtree(probe, ignore_errors=True)
    check("cleanup-moved-lock", not probe.exists(), "a moved, locked fixture survived restore_modes and rmtree")
    check("production-bound", re.search(rf"^BOUND={sha(PKG / 'crd-remote.py')} ", prod_conn, re.M) is not None and
          re.search(rf"^VBOUND={sha(PKG / 'validate-crd.py')} ", prod_conn, re.M) is not None,
          "BOUND/VBOUND are not the production files' sha256")
    check("production-runas", f"RUNAS='{RUNAS}'\n" in prod_conn, "the run-as string differs")
    fr = (FIXPKG / "crd-remote.py").read_text()
    fc = (FIXPKG / "connect-crd.sh").read_text()
    check("fixture-rebind-scoped", PINS_RE.sub("", fr) == PINS_RE.sub("", prod_remote) and
          re.sub(r"^BOUND=\S+ ", "", fc, flags=re.M) == re.sub(r"^BOUND=\S+ ", "", prod_conn, flags=re.M) and
          (FIXPKG / "validate-crd.py").read_bytes() == (PKG / "validate-crd.py").read_bytes(),
          "the fixture copy differs from the package under test outside PINS and BOUND")
finally:
    for p in reversed(LOCKED):
        owner_rwx(p)                               # directories only, never through a link (round 3)
    restore_modes(TMP)                             # also fixtures moved after locking (their LOCKED path is stale)
    shutil.rmtree(TMP, ignore_errors=True)

n_pass = sum(ok for _, ok in RESULTS)
print("INVENTORY " + " ".join(n for n, _ in RESULTS))
print(f"CASES {len(RESULTS)} PASS {n_pass} FAIL {len(RESULTS) - n_pass}")
print("CLEANUP: removed" if not TMP.exists() else f"CLEANUP: LEFTOVER {TMP}")
sys.exit(0 if n_pass == len(RESULTS) and not TMP.exists() else 1)
