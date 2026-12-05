#!/usr/bin/env python3
"""Verification steps for COVFIX PG's private slot-1 product and its traced runs
(state/2d-closeout/covfix-20261122/pg/PLAN-SLOT1-PROBE.md, approved; RULINGS-A2.md). Standard library only.

Every problem is "<reason code>: <detail>", so a test can require the reason it expects. An unexpected exception in
any check is the single reason "internal-error: <exception type>", which is a failure and which no other test expects.

  members-check --root P --members M.json
      P/genie_xsec (a container directory, not itself a member) must hold exactly M's members: each file with its
      sha256, each link with its target, each directory, and nothing else, none writable; P/.upsfiles must hold only
      a read-only dbconfig. No link is followed.
  tool-check (--fd N | --path T) --sha256 H [--self-test]
      the tool's sha256 is read through one descriptor: an inherited descriptor N (as pg_generate.sh passes strace;
      /proc/self/fd/N is a magic link that O_NOFOLLOW refuses, so no path is opened), or T opened once without
      following a link. It must equal H. With --self-test, that descriptor is executed, tracing one open of a file
      this step creates, and the trace must show it and be complete (trace_problems).
  trace-check --trace F --rc N --role {reduce,graphs,gevgen,gntpc,coverage} --tune T --spline S --spline-sha256 H
              --cwd D --record PG-RECORD.json --manifest genie-manifest.json --private-members G2111a-members.json
              --w-root W [--pin PATH=SHA ...] [--system-pin REALPATH=SHA ...] [--gxmlpath V --xsec-data DIR] --out J
      one traced run (TRACE_SET: the open, access, stat, readlink, chdir, exec, rename, link and unlink families),
      against the rules (RULINGS-A2.md, rounds 1-4):
      - complete: strace's rc 0, a whole last line, no killed process, every unfinished call resumed by the same
        syscall, an exit record for every pid, every exit 0, no undecodable line, no openat2 with a resolve flag;
      - every successful exec: a genie-manifest file with its bytes and real path, or a pinned system tool; one that
        cannot be resolved fails; the initial process's first is the role's own program (awk, gspl2root, gevgen,
        gntpc), so an exit-only trace fails; ROOT's interpreter family (--compat-pins' interpreter_tools) binds only
        in a child process, in a ROOT program's role, with B3 run 3's command line (interp_shape), and only ldd's
        32-bit loader probe (ld-linux.so.2 --verify) may exit 1;
      - the initial process read S (O_PATH is not a read), whose bytes are H; nothing else under a genie_xsec data
        directory, and no other spline, is read (gntpc's role reads none);
      - every gated file read (.xml or .xml.gz, a path with genie, a genie library's name) matches its pin at its own
        path: an exact --pin, the genie manifest or the private members, its real path the manifest's resolution; an
        output is an O_TRUNC or O_EXCL creation under W that no loader could read as config or code, or ROOT's
        RECREATE (O_CREAT alone) of the role's own output after the same process found it absent or unlinked it;
      - coverage reads its --messenger, pinned here to MESSENGER_SHA256 (no other role may name one); gntpc reads its
        task's GHEP and writes genie_v3.gst.root;
      - every write (a write-capable open, a rename, link, symlink or unlink) stays in W, /dev/null aside;
      - a config-type file from outside CVMFS, the private product and W fails, and so does an unpinned one in W;
        ROOT's on CVMFS are hashed, with their real path under the repository;
      - a shared library's real path is under CVMFS, a system library directory or the manifest, ROOT's and GENIE's
        under CVMFS; each is hashed and recorded;
      - paths: relative ones against the launch cwd until any process changes directory (then unknown; a chdir to
        the launch cwd itself, with no '..', changes nothing); fchdir, and any read, write or watched name that cannot
        be resolved (a directory descriptor, after a chdir) fail; a '..' path is resolved on the node now (its whole
        realpath, or its directory's if it is gone), must stay under an allowed root (or be a probe or a directory
        open of one of DOTDOT_SYSTEM_DIRS), and is recorded raw and resolved;
      - for graphs, gevgen and coverage, GXMLPATH is exactly the tune's genie_xsec data directory, each config
        basename is read at the first existing path of GXMLPATH then the record's search_dirs (the tune's own
        directory only if the manifest has it, as GENIE adds it only when it exists); the access probes
        before each searched read walk GENIE's own list (GetXMLPathList) from its start to the path read; every
        defining file is read by the initial process at its expected path, with no link on it (realpath(p) == p).
      Probes of watched names outside W are recorded (W's own names may carry the seed).
  exe-check --manifest genie-manifest.json --path P [--path P ...] [--ld-library-path VALUE] [--system-path S ...]
      each P a genie-product file with the manifest's sha256 and real path; LD_LIBRARY_PATH's entries non-empty and
      under CVMFS, a system library directory or the manifest; each S (awk), itself and its real path, a root-owned
      file under /usr/bin or /bin that only root can write.
  shape-check, host-check
      the real-shape checks on the node (the member listing, the /proc/self/fd magic link, a directory open of
      $GENIE/lib by the gevgen's initial process, slot 2's reduce at its real path), and the three this laptop cannot
      run (a final directory on another mount, no mount inside a walked root, the real strace line for a path holding
      ') = -1').
  revision --repo R; reduce-check --source S --reduced R --script run_gevgen_v3.sh; messenger --laconic L --out M;
  coverage-log --log L --err E --script S --reduced R;
  coverage-keep --log L --out K [--err E --script S --reduced R];
  argv-check --script run_gevgen_v3.sh
      the CVMFS revision and root hash; the reduce's completeness for F1's argv pairs (tune, key and every knot, no
      duplicate); the coverage messenger (laconic with only GEVGDriver and XSecSplLst at DEBUG, pinned); the coverage
      log (D3′(ii) as adopted, DESIGN-D3PRIME-II.md §3: for each argv pair, one driver whose UseSplines lookups, all
      found, are its inventory, every key a full key of the reduced spline in its tune; one sum spline of N knot
      blocks, N from its own record, each looking up and evaluating exactly that inventory, every found lookup
      followed by its Getting-spline record, every label interpolated; none of GENIE's missing-spline messages; no
      damaged record inside a sum spline; no CreateXSecSumSpline record that is not create's (round 12); read as raw
      bytes, hashed; stderr, E, apart: hashed and its lines counted, never parsed, as GENIE's records all go to cout);
      coverage-keep writes the recognized records, every GEVGDriver and XSecSplLst record that none of them reads,
      whole (round 12), the other records' counts, the raw log's and stderr's hash and size and stderr's line counts,
      O_EXCL (§4); that gevgen runs only through gevgen_cmd, sealed and coverage argv differing in N, the seed and the
      messenger, with no other XML path.
  revision-compare --start S --end E [--trace-check J ...]; node-record
      a changed revision passes only if every CVMFS file the run read re-hashes to its pin now; /proc's options,
      the Slurm job and its CPUs, and other users' processes, recorded (never a gate).

Exit 0 on pass, 1 on a failed check, 2 on bad arguments.

MEASURES: byte identity and trace completeness. CANNOT AUTHORIZE: anything.
"""
import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile

O_NOATIME = getattr(os, "O_NOATIME", 0)
O_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
O_DIRECTORY = getattr(os, "O_DIRECTORY", 0)
FD_DIR = "/proc/self/fd" if os.path.isdir("/proc/self/fd") else "/dev/fd"
TRACE_SET = ("trace=open,openat,openat2,access,faccessat,faccessat2,stat,lstat,newfstatat,statx,readlink,readlinkat,"
             "chdir,fchdir,execve,execveat,rename,renameat,renameat2,link,linkat,symlink,symlinkat,unlink,unlinkat,"
             "mkdir,mkdirat,mknod,mknodat,truncate")
GENIE_ROOT = "/cvmfs/larsoft.opensciencegrid.org/products/genie/v3_04_00"
CVMFS_REPO = "/cvmfs/larsoft.opensciencegrid.org"
PRIVATE_PRODUCTS = "/pscratch/sd/j/josephrb/covfix-pg/products"
SYSTEM_LIBS = ("/lib", "/lib64", "/usr/lib", "/usr/lib64")


class Fail(Exception):
    pass


def _open(path, flags=os.O_RDONLY):
    try:
        return os.open(path, flags | O_NOFOLLOW | O_NOATIME)
    except PermissionError:
        if not O_NOATIME:
            raise
        return os.open(path, flags | O_NOFOLLOW)       # O_NOATIME needs ownership; the read is still unfollowed


def sha_fd(fd):
    h = hashlib.sha256()
    os.lseek(fd, 0, os.SEEK_SET)
    for b in iter(lambda: os.read(fd, 1 << 20), b""):
        h.update(b)
    os.lseek(fd, 0, os.SEEK_SET)        # /dev/fd shares the offset with what later executes this descriptor
    return h.hexdigest()


def sha_path(path):
    fd = _open(path)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise Fail(f"{path} is not a regular file")
        return sha_fd(fd)
    finally:
        os.close(fd)


def _under(p, root):
    return p == root or p.startswith(root.rstrip("/") + "/")


# ------------------------------------------------------------------------------------------------------- members

def _walk(top, only=None):
    """([(path, lstat)], [problems]): every entry under top, no link followed, never onto another device (a mount
    inside the walked root is refused, not walked); only, if given, limits top's own entries to those names."""
    dev, out, probs, stack = os.lstat(top).st_dev, [], [], [top]
    while stack:
        d = stack.pop()
        for e in os.scandir(d):
            if d == top and only is not None and e.name not in only:
                continue
            s = os.lstat(e.path)
            if s.st_dev != dev:
                probs.append(f"members-device: {os.path.relpath(e.path, top)} is on another device")
                continue
            out.append((e.path, s))
            if stat.S_ISDIR(s.st_mode):
                stack.append(e.path)
    return out, probs


def device_walk_problems(top, only=None):
    return _walk(top, only)[1]


def members_check(root, members):
    """[problems]: root/genie_xsec holds exactly the pinned members, read-only; root/.upsfiles only a read-only dbconfig."""
    probs, seen = [], {}
    top = os.path.join(root, "genie_xsec")
    st = os.lstat(top)
    if not stat.S_ISDIR(st.st_mode) or st.st_mode & 0o222:
        probs.append("members-type: genie_xsec is not a read-only directory")
    entries, dprobs = _walk(top)
    probs += dprobs
    for path, s in entries:
        seen[os.path.relpath(path, root)] = s
    want = {k: v for k, v in members.items() if k.startswith("genie_xsec/")}
    probs += [f"members-extra: {r}" for r in sorted(set(seen) - set(want))]
    probs += [f"members-missing: {r}" for r in sorted(set(want) - set(seen))]
    for rel in sorted(set(want) & set(seen)):
        m, s, p = want[rel], seen[rel], os.path.join(root, rel)
        kind = ("dir" if stat.S_ISDIR(s.st_mode) else "file" if stat.S_ISREG(s.st_mode)
                else "symlink" if stat.S_ISLNK(s.st_mode) else "other")
        if kind != m["type"]:
            probs.append(f"members-type: {rel} is a {kind}, pinned as a {m['type']}")
            continue
        if kind != "symlink" and s.st_mode & 0o222:
            probs.append(f"members-writable: {rel}")
        if kind == "file" and sha_path(p) != m["sha256"]:
            probs.append(f"members-sha: {rel}")
        if kind == "symlink" and os.readlink(p) != m["target"]:
            probs.append(f"members-link: {rel}")
    top_names = sorted(os.listdir(root))
    if top_names != [".upsfiles", "genie_xsec"]:
        probs.append(f"members-top: the products directory holds {top_names}, not exactly .upsfiles and genie_xsec")
    up = os.path.join(root, ".upsfiles")
    try:
        ust, names = os.lstat(up), sorted(os.listdir(up))
        dst = os.lstat(os.path.join(up, "dbconfig"))
        if (not stat.S_ISDIR(ust.st_mode) or ust.st_mode & 0o222 or names != ["dbconfig"]
                or not stat.S_ISREG(dst.st_mode) or dst.st_mode & 0o222):
            probs.append(f"upsfiles: .upsfiles is not a read-only directory holding only a read-only dbconfig ({names})")
    except OSError as e:
        probs.append(f"upsfiles: {e.strerror}")
    return probs


# ---------------------------------------------------------------------------------------------------------- traces

LINE = re.compile(r"^(\d+) +(.*)$")
SYSCALL = re.compile(r"^([a-z0-9_]+)\((.*)$")
RESUMED = re.compile(r"^<\.\.\. ([a-z0-9_]+) resumed>(.*)$")
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
RESULT = re.compile(r"\)\s+=\s+(-?\d+|\?)(?:\s+([A-Z][A-Z0-9_]+))?(?:\s+\(.*\))?\s*$")
PATH_ARG = {"open": 0, "access": 0, "stat": 0, "lstat": 0, "readlink": 0, "chdir": 0, "execve": 0, "openat": 1,
            "openat2": 1, "faccessat": 1, "faccessat2": 1, "newfstatat": 1, "statx": 1, "readlinkat": 1, "execveat": 1}
# the calls that change a name: [(index of its dirfd among the fields or None, index of the path among the quoted)];
# symlink's first string is the link's content, not a name it touches
MUTATE = {"rename": [(None, 0), (None, 1)], "renameat": [(0, 0), (2, 1)], "renameat2": [(0, 0), (2, 1)],
          "link": [(None, 0), (None, 1)], "linkat": [(0, 0), (2, 1)], "symlink": [(None, 1)], "symlinkat": [(1, 1)],
          "unlink": [(None, 0)], "unlinkat": [(0, 0)], "mkdir": [(None, 0)], "mkdirat": [(0, 0)],
          "mknod": [(None, 0)], "mknodat": [(0, 0)], "truncate": [(None, 0)]}
LINKS = ("link", "linkat", "symlink", "symlinkat")
EXECS = ("execve", "execveat")
PROBE_CALLS = ("access", "faccessat", "faccessat2", "stat", "lstat", "newfstatat", "statx")
ROLE_PROGRAM = {"reduce": "awk", "graphs": "gspl2root", "gevgen": "gevgen", "coverage": "gevgen", "gntpc": "gntpc"}
# ROOT 6.22's interpreter under a GENIE program (B3 run 3, b3-run3-diag2.out; RULINGS-A2.md round 9): child processes
# only, in the ROOT programs' roles, each a pinned file (pg_pins.json interpreter_tools) run with one of these shapes.
# strace's 32-character string limit cuts sh -c's command, so it is matched on that cut.
ROOT_ROLES = ("graphs", "gevgen", "coverage", "gntpc")
# trace_check's words for how a gated read was pinned ("pinned_by") and how an exec was bound ("bound_by"). Every
# record carries only these, and trace_check assigns them only from here. The replay runner and launcher
# (pg/install) keep their own typed copies, and a source test fails if any copy differs, either way (round 14).
PIN_EXACT, PIN_LIBRARY, PIN_GENIE, PIN_PRIVATE = TRACE_PINNED_BY = ("exact pin", "library pin", "genie manifest",
                                                                    "private members")
BOUND_GENIE, BOUND_SYSTEM, BOUND_INTERP = TRACE_BOUND_BY = ("genie manifest", "system pin", "interpreter pin")
GCC = "/cvmfs/larsoft.opensciencegrid.org/products/gcc/v9_3_0/Linux64bit+3.10-2.17"
STRACE_STRLEN = 32
SH_PREFIXES = ("LD_DEBUG=libs LD_PRELOAD=DOESNOT", "LC_ALL=C g++  -O3  -xc++ -E -v /")     # as the trace shows them
SED_ARGV = ["sed", "-n", "-e", "/^.include/,${", "-e", "/^ \\/.*++/p", "-e", "}"]
GXX_ARGV = ["g++", "-O3", "-xc++", "-E", "-v", "/dev/null"]
# a '..' path resolving outside the roots, allowed only for metadata or a directory open: round 9, item iv
DOTDOT_SYSTEM_DIRS = ("/", "/usr/include/bits", "/usr/x86_64-suse-linux/lib")
ROLE_OUTPUTS = {"gevgen": r"gntp\.\d+\.ghep\.root|input-flux\.root", "coverage": r"gntp\.\d+\.ghep\.root|input-flux\.root",
                "gntpc": r"genie_v3\.gst\.root"}
ROOT_GENIE_LIB = re.compile(r"^lib(G(Fw|Ph|Tl|Rw)[A-Za-z0-9]*|Core|RIO|Tree[A-Za-z]*|Hist[A-Za-z]*|Math[A-Za-z]*|Matrix|"
                            r"Net[A-Za-z]*|Graf[A-Za-z0-9]*|Gpad|Physics|Thread|Imt|EG[A-Za-z]*|Geom[A-Za-z]*|XMLIO|"
                            r"XMLParser|Cling|Minuit2?|Rint|ROOT[A-Za-z]*|MultiProc|Postscript|Gui[A-Za-z]*|Smatrix|Foam|"
                            r"log4cpp|Pythia6|LHAPDF)([-.][0-9.]+)?\.so(\.[0-9]+)*$")
CONFIG_SUFFIX = (".rootmap", ".pcm", ".xml", ".xml.gz")
PROF = "Linux64bit+3.10-2.17-e20-prof"


def trace_problems(text, rc):
    """[problems] with a trace's completeness: strace's rc, a complete last line, a pid on every line, every unfinished
    call resumed by the same syscall, no orphan resumption, a terminal record for every pid, every exit 0."""
    probs = []
    if rc != 0:
        probs.append(f"strace-rc: strace exited {rc}")
    if not text:
        return probs + ["empty: the trace is empty"]
    if not text.endswith("\n"):
        probs.append("truncated: the trace's last line is truncated")
    ms = [LINE.match(ln) for ln in text.splitlines()]
    if not all(ms):
        return probs + ["no-pid: a trace line has no pid"]
    first = ms[0].group(1)
    pending, exits, seen, killed = {}, {}, set(), set()
    for m in ms:
        pid, rest = m.group(1), m.group(2)
        seen.add(pid)
        if pid in exits or pid in killed:
            probs.append(f"after-terminal: process {pid} has a record after its exit")
        if rest.startswith("+++ ") and not (re.fullmatch(r"\+\+\+ exited with \d+ \+\+\+", rest) or
                                            re.fullmatch(r"\+\+\+ killed by SIG[A-Z0-9]+( \(core dumped\))? \+\+\+", rest)):
            probs.append(f"terminal-malformed: process {pid}'s exit record does not parse")
        r = RESUMED.match(rest)
        if r:
            if pending.pop(pid, None) != r.group(1):
                probs.append(f"resume-mismatch: process {pid} resumed {r.group(1)} without its unfinished call")
        elif rest.endswith("<unfinished ...>"):
            if pid in pending:
                probs.append(f"unfinished-overwritten: process {pid} began a call before its last one resumed")
            sm = SYSCALL.match(rest)
            pending[pid] = sm.group(1) if sm else "?"
        elif pid in pending and SYSCALL.match(rest):         # one thread, one syscall at a time
            probs.append(f"resume-mismatch: process {pid} completed a call while its {pending[pid]} was unfinished")
        x = re.fullmatch(r"\+\+\+ exited with (\d+) \+\+\+", rest)
        if x:
            exits[pid] = int(x.group(1))                     # an exit does not complete a call left unfinished
        if rest.startswith("+++ killed by"):
            probs.append(f"killed: process {pid} was killed")
            killed.add(pid)
    if exits.get(first) != 0:
        probs.append("initial-exit: the initial process did not exit 0")
    probs += [f"child-exit: process {p} exited {x}" for p, x in sorted(exits.items()) if p != first and x != 0]
    if pending:
        probs.append(f"unresumed: calls left unfinished in processes {sorted(pending)}")
    open_ended = sorted(seen - set(exits) - killed)
    if open_ended:
        probs.append(f"no-terminal: processes {open_ended} have no exit record")
    return probs


def _unescape(s):
    """strace's escapes, decoded as bytes (an octal sequence may be one byte of a UTF-8 character)."""
    out, i = bytearray(), 0
    while i < len(s):
        c = s[i]
        if c != "\\":
            out += c.encode()
            i += 1
            continue
        n = s[i + 1] if i + 1 < len(s) else ""
        if n == "x":
            out.append(int(s[i + 2:i + 4], 16))
            i += 4
        elif n in "01234567" and n:
            j = i + 1
            while j < len(s) and j < i + 4 and s[j] in "01234567":
                j += 1
            out.append(int(s[i + 1:j], 8))
            i = j
        else:
            out += {"n": "\n", "t": "\t", "r": "\r", "v": "\v", "f": "\f"}.get(n, n).encode()
            i += 2
    return os.fsdecode(bytes(out))


def parse_trace(text):
    """([event], [problems]): each traced call as {pid, call, path, dirfd, ok, errno, flags...}, unfinished calls joined
    to their resumption. A line that is neither a decodable traced call, a signal, nor an exit record is a problem."""
    events, probs, pending = [], [], {}
    for ln in text.splitlines():
        m = LINE.match(ln)
        if not m:
            continue
        pid, rest = m.group(1), m.group(2)
        if rest.startswith(("+++ ", "--- ")):
            continue
        r = RESUMED.match(rest)
        if r:
            if pid not in pending:
                continue                                        # trace_problems reports the orphan
            rest = pending.pop(pid) + r.group(2)
        elif rest.endswith("<unfinished ...>"):
            pending[pid] = rest[: -len("<unfinished ...>")].rstrip()
            continue
        sm = SYSCALL.match(rest)
        if not sm or (sm.group(1) not in PATH_ARG and sm.group(1) not in MUTATE and sm.group(1) != "fchdir"):
            probs.append(f"undecodable: {ln[:200]!r}")
            continue
        call, args = sm.group(1), sm.group(2)
        bare = QUOTED.sub('""', args)
        rm = RESULT.search(bare)
        if not rm:
            probs.append(f"undecodable: {ln[:200]!r}")
            continue
        ok = rm.group(1) not in ("-1", "?")
        if call == "fchdir":
            events.append({"pid": pid, "call": call, "path": None, "dirfd": None, "ok": ok, "errno": None})
            continue
        quoted = QUOTED.findall(args)
        if not quoted:
            probs.append(f"undecodable: {ln[:200]!r}")
            continue
        parts = [x.strip() for x in bare.split(",")]
        if call in MUTATE:
            spec = MUTATE[call]
            if len(quoted) <= max(q for _, q in spec):
                probs.append(f"undecodable: {ln[:200]!r}")
                continue
            for di, qi in spec:
                events.append({"pid": pid, "call": call, "path": _unescape(quoted[qi]), "ok": ok, "mut": True,
                               "dirfd": parts[di] if di is not None else "AT_FDCWD",
                               "errno": rm.group(2) if not ok else None})
            continue
        flags = ""
        if call in ("open", "openat"):
            k = PATH_ARG[call] + 1
            flags = parts[k].split(")")[0].strip() if len(parts) > k else ""      # the last field carries ") = N"
        elif call == "openat2":
            fm = re.search(r"flags=([A-Z_|0-9]+)", bare)
            flags = fm.group(1) if fm else ""
            res = re.search(r"resolve=([A-Z_|0-9x]+)", bare)
            if res and res.group(1) != "0":
                probs.append(f"openat2-resolve: {ln[:200]!r}")
        fl = set(flags.split("|"))
        events.append({"pid": pid, "call": call, "path": _unescape(quoted[0]),
                       "dirfd": parts[0] if PATH_ARG[call] == 1 else "AT_FDCWD", "ok": ok,
                       "errno": rm.group(2) if not ok else None, "write_only": "O_WRONLY" in fl, "rdwr": "O_RDWR" in fl,
                       "creat": "O_CREAT" in fl, "trunc": "O_TRUNC" in fl, "excl": "O_EXCL" in fl,
                       "directory": "O_DIRECTORY" in fl, "opath": "O_PATH" in fl})
        if call in EXECS:
            events[-1]["argv"] = exec_argv(args)      # None if it does not parse: only the interpreter family needs it
            pm = ARG.match(args, QUOTED.search(args).start())    # round 18b (A1): strace cut the pathname itself
            events[-1]["path_cut"] = pm is None or pm.group(2) is not None
    return events, probs


ARG = re.compile(r'"((?:[^"\\]|\\.)*)"(\.\.\.)?')


def exec_argv(args):
    """An exec's argv as [(text, cut)], cut when strace's string limit ended it ("..." after the quote); None when the
    array does not parse or strace elided elements of it."""
    m = QUOTED.search(args)                                 # the program's path
    i = args.find("[", m.end()) if m else -1
    if i < 0:
        return None
    out, i = [], i + 1
    while i < len(args):
        c = args[i]
        if c in " ,":
            i += 1
        elif c == "]":
            return out
        elif c == '"':
            a = ARG.match(args, i)
            if not a:
                return None
            out.append((_unescape(a.group(1)), a.group(2) is not None))
            i = a.end()
        else:                                               # "...]": elements elided
            return None
    return None


def interp_shape(tool, path, argv, exe):
    """Whether an interpreter-family exec has the shape B3 run 3 showed: tool is the pinned file's basename, path the
    exec's resolved path, argv [(text, cut)], exe the initial process's program (ldd's and the loaders' argument)."""
    if not argv or any(c and len(t) != STRACE_STRLEN for t, c in argv):
        return False
    texts = [t for t, _ in argv]
    cut = [c for _, c in argv]

    def is_exe(k, prefix=""):     # argv[k] names the initial program (strace may have cut it)
        want = prefix + exe
        return k < len(argv) and (want.startswith(texts[k]) if cut[k] else texts[k] == want)
    if tool == "bash":
        return (path == "/bin/sh" and texts[:3] == ["sh", "-c", "--"] and not any(cut[:3]) and len(argv) == 4
                and cut[3] and texts[3] in SH_PREFIXES + (("ldd '" + exe)[:STRACE_STRLEN],))
    if tool == "ls":
        return path == "/usr/bin/ls" and argv == [("ls", False)]
    if tool == "sed":
        return path == "/usr/bin/sed" and texts == SED_ARGV and not any(cut)
    if tool == "g++":
        return path == GCC + "/bin/g++" and texts == GXX_ARGV and not any(cut)
    if tool == "cc1plus":    # strace cuts its own path and the -iprefix directory: each must lead into gcc's tree
        cuts_ok = all(not c or ((k == 0 or texts[k - 1] == "-iprefix") and GCC.startswith(texts[k]))
                      for k, c in enumerate(cut))
        return (path == GCC + "/libexec/gcc/x86_64-pc-linux-gnu/9.3.0/cc1plus" and texts[1:4] == ["-E", "-quiet", "-v"]
                and cuts_ok and "/dev/null" in texts and "-o" not in texts)
    if tool == "ldd":
        return path == "/usr/bin/ldd" and len(argv) == 2 and argv[0] == ("ldd", False) and is_exe(1)
    if tool == "ld-linux.so.2":
        return (path == "/lib/ld-linux.so.2" and len(argv) == 3 and texts[:2] == [path, "--verify"]
                and not any(cut[:2]) and is_exe(2))
    if tool == "ld-linux-x86-64.so.2":
        return (path == "/lib64/ld-linux-x86-64.so.2" and texts[0] == path and not cut[0]
                and ((len(argv) == 3 and argv[1] == ("--verify", False) and is_exe(2)) or (len(argv) == 2 and is_exe(1))))
    return False


def interp_pins(pins_json):
    """{real path: sha256} from pg_pins.json's interpreter_tools; Fail("interp-pins: ...") on a bad shape."""
    d = json.load(open(pins_json)).get("interpreter_tools")
    if not isinstance(d, dict) or not d or not all(
            isinstance(k, str) and k.startswith("/") and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v)
            for k, v in d.items()):
        raise Fail("interp-pins: pg_pins.json's interpreter_tools is not a map of real paths to sha256")
    return {os.path.normpath(k): v for k, v in d.items()}


def config_type(p):
    b = os.path.basename(p)
    return (b in (".rootrc", "system.rootrc") or b.startswith(("rootlogon", "rootlogoff", "rootalias"))
            or b.endswith(CONFIG_SUFFIX) or ("/etc/" in "/" + p and not p.startswith("/etc/")))


def _manifest_file(members, rel, depth=0):
    """(rel of the regular file a member resolves to inside the manifest, its record), following in-manifest links."""
    rel = os.path.normpath(rel)
    m = members.get(rel)
    if m is None or depth > 8:
        return None, None
    if m["type"] == "symlink":
        return _manifest_file(members, os.path.join(os.path.dirname(rel), m["target"]), depth + 1)
    return rel, m


_LIB_SHA = {}


def _lib_sha(real, sha):
    st = os.stat(real)
    k = (real, st.st_size, st.st_mtime_ns)
    if k not in _LIB_SHA:
        _LIB_SHA[k] = sha(real)
    return _LIB_SHA[k]


def _is_so(p):
    return re.search(r"\.so(\.\d+)*$", os.path.basename(p)) is not None      # libX.so, libX.so.10; not ld.so.cache


def _xsec_data(p):
    parts = p.split("/")
    return "genie_xsec" in parts and "data" in parts[parts.index("genie_xsec"):-1]


def trace_check(text, rc, role, tune, spline, spline_sha, cwd, record, manifest, private, w_root, pins,
                genie_root=GENIE_ROOT, repo=CVMFS_REPO, private_root=PRIVATE_PRODUCTS, sha=None, system_pins=None,
                gxmlpath=None, xsec_data=None, messenger=None, outputs=None, ghep_in=None, lib_pins=None,
                interp_pins=None):
    """The check's record: pass, problems (each "<code>: <detail>"), the gated files read, the programs executed,
    ROOT's config files, every watched probe."""
    try:
        return _trace_check(text, rc, role, tune, spline, spline_sha, cwd, record, manifest, private, w_root, pins,
                            genie_root, repo, private_root, sha or sha_path, system_pins or {}, gxmlpath, xsec_data,
                            messenger, outputs or [], ghep_in, lib_pins or {}, interp_pins or {})
    except Exception as e:                                  # fail closed, with a reason no other test expects
        return {"role": role, "tune": tune, "pass": False, "problems": [f"internal-error: {type(e).__name__}"]}


def _trace_check(text, rc, role, tune, spline, spline_sha, cwd, record, manifest, private, w_root, pins, genie_root,
                 repo, private_root, sha, system_pins, gxmlpath, xsec_data, messenger, outputs, ghep_in, lib_pins,
                 interp_pins):
    probs = trace_problems(text, rc)
    events, pprobs = parse_trace(text)
    probs += pprobs
    lines = text.splitlines()
    first = LINE.match(lines[0]).group(1) if lines and LINE.match(lines[0]) else None
    w_root = os.path.normpath(w_root)
    real_genie = os.path.realpath(genie_root)
    pins = {os.path.normpath(k): v for k, v in pins.items()}
    if messenger is not None and role != "coverage":
        probs.append(f"messenger-role: a messenger is pinned only for the coverage run, not {role}")
    elif role == "coverage" and messenger is None:
        probs.append("messenger-none: the coverage run's messenger is not given")
    elif messenger is not None:
        pins[os.path.normpath(messenger)] = MESSENGER_SHA256            # its bytes are fixed here, not by the caller
    libnames = {os.path.basename(k) for k, v in manifest.items() if k.split("/")[-2:-1] == ["lib"]}
    allowed = (repo, private_root, w_root) + SYSTEM_LIBS

    def watched(raw):
        b = os.path.basename(raw)
        return (config_type(raw) or "genie" in raw.lower() or b in libnames or _is_so(raw) or raw.startswith("etc/")
                or "/etc/" in raw)

    # paths: relative ones against the launch cwd until any process changes directory, after which they are unknown;
    # a '..' path is resolved on the node now, while W is unchanged (realpath of its directory), and must stay inside
    # an allowed root
    rec = {"role": role, "tune": tune, "spline": os.path.normpath(spline) if spline else None, "n_events": len(events),
           "gated": [], "root_config": [], "probes": [], "execs": [], "dotdot": [], "directories": []}
    chdir_seen = False
    for e in events:
        if e["call"] == "fchdir":
            e["abs"] = None
            if e["ok"]:
                probs.append("fchdir: a traced process changed directory by descriptor")
                chdir_seen = True
            continue
        raw = e["path"]
        if raw.startswith("/"):
            joined = raw
        elif not raw or e["dirfd"] != "AT_FDCWD" or chdir_seen:
            joined = None
        else:
            joined = os.path.join(cwd, raw)
        if joined is None:
            e["abs"] = None
            used = e["ok"] and ((e["call"].startswith("open") and not e.get("opath")) or e.get("mut"))
            if e["call"] not in EXECS and (watched(raw) or used):          # an exec is reported with the execs
                code = "dirfd-relative" if e["dirfd"] not in (None, "AT_FDCWD") else "cwd-unknown"
                probs.append(f"{code}: {e['call']} of {raw!r} cannot be resolved")
        elif ".." in joined.split("/"):
            e["abs"] = os.path.normpath(joined)            # lexical, for a failed probe only
            if e["ok"]:
                try:
                    res = os.path.realpath(joined, strict=True)          # the whole path, a final link included
                except OSError:
                    try:                                                 # a file since removed: its directory
                        d, b = os.path.split(joined)
                        res = os.path.realpath(joined if b == ".." else d, strict=True)
                        res = res if b == ".." else os.path.join(res, b)
                    except OSError:
                        res = None
                rec["dotdot"].append({"raw": raw, "resolved": res})
                if res is None:
                    probs.append(f"resolve-failed: {raw!r}")
                    e["abs"] = None
                elif not any(_under(res, r) for r in allowed):
                    meta = e["call"] in PROBE_CALLS or (e["call"].startswith("open") and e.get("directory") and not (
                        e.get("write_only") or e.get("rdwr") or e.get("creat") or e.get("trunc")))
                    if res in DOTDOT_SYSTEM_DIRS and meta:              # a system directory looked at, not read from
                        rec["dotdot"][-1]["allowed"] = "system directory"
                        e["abs"] = res
                    else:
                        probs.append(f"dotdot-outside-roots: {raw!r} -> {res}")
                        e["abs"] = None
                else:
                    e["abs"] = res
        else:
            e["abs"] = os.path.normpath(joined)
        if e["call"] == "chdir" and e["ok"] and not (           # a chdir to the known cwd changes no process's cwd
                ".." not in raw.split("/") and os.path.normpath(raw) == os.path.normpath(cwd)):
            chdir_seen = True
        if watched(raw) and e.get("abs") and not _under(e["abs"], w_root):     # W's own names may hold the seed
            rec["probes"].append({"call": e["call"], "path": e["abs"], "ok": e["ok"], "errno": e["errno"],
                                  "initial": e["pid"] == first})

    for i, e in enumerate(events):
        e["i"] = i
    cwd_n = os.path.normpath(cwd)
    out_re = ROLE_OUTPUTS.get(role)
    outs = {os.path.normpath(x) for x in outputs}

    def expected_output(p):  # the role's own output: ROOT's RECREATE opens it O_RDWR|O_CREAT, after an unlink
        return p in outs or (out_re is not None and os.path.dirname(p) == cwd_n
                             and re.fullmatch(out_re, os.path.basename(p)) is not None)

    def fresh(e):            # the same process's last word on that name: absent (ENOENT) or just unlinked
        last = None
        for q in events[:e["i"]]:
            if q["pid"] == e["pid"] and q.get("abs") == e["abs"] and (q["call"] in PROBE_CALLS or q.get("mut")
                                                                     or q["call"].startswith("open")):
                last = q
        return last is not None and ((last["call"] in PROBE_CALLS and not last["ok"] and last["errno"] == "ENOENT")
                                     or (last["call"] in ("unlink", "unlinkat") and last["ok"]))

    def output(e):           # an output: created or truncated under W, and never a name that could be loaded
        p = e["abs"]
        return (e["creat"] and (e["trunc"] or e["excl"] or (expected_output(p) and fresh(e))) and _under(p, w_root)
                and not config_type(p) and not p.endswith((".xml", ".xml.gz")) and not _is_so(p))
    w_real = os.path.realpath(w_root)

    def in_w(e):             # lexically in W, and in W once links are resolved: an open or truncate follows the
        p = e["abs"]         # last component, a mkdir, mknod, unlink or rename only the directories to it
        if p == w_root:
            return True
        follows = e["call"].startswith("open") or e["call"] in ("truncate",)
        return _under(p, w_root) and _under(os.path.realpath(p if follows else os.path.dirname(p)), w_real)
    opens = [e for e in events if e["call"].startswith("open") and e["ok"] and e["abs"]]
    for e in opens:          # every write stays in W
        if (e["write_only"] or e["rdwr"] or e["creat"] or e["trunc"]) and not in_w(e) and e["abs"] != "/dev/null":
            probs.append(f"write-outside-w: {e['call']} of {e['abs']} for writing")
    for e in events:
        if e.get("mut") and e["ok"] and e["abs"] and not in_w(e):
            probs.append(f"write-outside-w: {e['call']} of {e['abs']}")
        if e.get("mut") and e["ok"] and e["call"] in LINKS:     # no role makes a link: one in W could lead out of it
            probs.append(f"link-made: {e['call']} of {e['path']!r}")
    reads = [e for e in opens if not e["write_only"] and not e["directory"] and not e["opath"] and not output(e)]
    rec["directories"] = [{"path": e["abs"], "initial": e["pid"] == first} for e in opens if e["directory"]]
    rec["directories_opened"] = len(rec["directories"])

    # the programs executed: each a genie-product file with the manifest's bytes, or a pinned system tool
    initial = None
    exe = next((e["abs"] for e in events if e["call"] in EXECS and e["ok"] and e["pid"] == first and e["abs"]), "")
    verify_pids = set()      # ldd's 32-bit loader probes, whose exit 1 is expected: round 9, item iii
    for e in events:
        if e["call"] not in EXECS or not e["ok"]:
            continue
        if not e["abs"]:
            probs.append(f"exec-unresolved: {e['call']} of {e['path']!r} cannot be resolved")
            continue
        real = os.path.realpath(e["abs"])
        got, bound = None, None
        try:
            if _under(real, real_genie):
                rel, m = _manifest_file(manifest, "genie/v3_04_00/" + os.path.relpath(e["abs"], genie_root))
                want_real = os.path.join(real_genie, rel[len("genie/v3_04_00/"):]) if rel else None
                got = sha(real)
                if want_real == real and m and got == m.get("sha256"):
                    bound = BOUND_GENIE
            elif real in system_pins:
                got = sha(real)
                if got == system_pins[real]:
                    bound = BOUND_SYSTEM
            elif real in interp_pins:
                got = sha(real)
                tool = os.path.basename(real)
                if got != interp_pins[real]:
                    pass
                elif role not in ROOT_ROLES:
                    bound = False
                    probs.append(f"interp-role: {tool} ran in the {role} role, which runs no ROOT program")
                elif e["pid"] == first:
                    bound = False
                    probs.append(f"interp-initial: {tool} ran as the initial process")
                elif not interp_shape(tool, e["abs"], e.get("argv"), exe):
                    bound = False
                    probs.append(f"interp-shape: {tool} ran with a command line B3 run 3 did not show: "
                                 f"{[t for t, _ in (e.get('argv') or [])][:6]!r}"[:300])
                else:
                    bound = BOUND_INTERP
                    if tool == "ld-linux.so.2" and e["argv"][1][0] == "--verify":
                        verify_pids.add(e["pid"])
        except (OSError, Fail):
            got = None
        rec["execs"].append({"path": e["abs"], "real": real, "sha256": got, "bound_by": bound or None})
        if bound is None:
            probs.append(f"exec-unbound: {e['abs']} -> {real}")
        if initial is None and e["pid"] == first:
            initial = (os.path.basename(e["abs"]), bound)
    probs = [p for p in probs if p not in {f"child-exit: process {q} exited 1" for q in verify_pids}]
    want_prog = ROLE_PROGRAM[role]
    if initial is None or initial[0] != want_prog or initial[1] is None:
        probs.append(f"initial-program: the initial process did not run the {role} role's own {want_prog} first")

    spl = os.path.normpath(spline) if spline else None
    if spl:
        rec["initial_opened_spline"] = any(e["pid"] == first and e["abs"] == spl for e in reads)
        if not rec["initial_opened_spline"]:
            probs.append("spline-not-opened: the initial process did not read the expected spline")
        else:
            try:
                got = sha(spl)
            except (OSError, Fail):
                got = None
            if got != spline_sha:
                probs.append("spline-sha: the spline read differs from its pin")
    for e in reads:
        b = os.path.basename(e["abs"])
        if e["abs"] != spl and (b.startswith("gxspl-") or b.endswith("_CH.xml.gz") or _xsec_data(e["abs"])):
            probs.append(f"other-spline: {e['abs']}")
    if messenger is not None and role == "coverage" and not any(
            e["pid"] == first and e["abs"] == os.path.normpath(messenger) for e in reads):
        probs.append("messenger-not-opened: the initial process did not read the coverage messenger")
    if role == "gntpc":      # its one input, the task's GHEP, and its one output, the gst
        read_gheps = {e["abs"] for e in reads if e["abs"].endswith(".ghep.root")}
        ghep = (ghep_in is not None and read_gheps == {os.path.normpath(ghep_in)} and any(
            e["pid"] == first and e["abs"] == os.path.normpath(ghep_in) for e in reads))
        if ghep_in is None:
            probs.append("gntpc-input-unbound: no GHEP from the task's gevgen trace is given")
        gst = any(e["pid"] == first and e["abs"] == os.path.join(cwd_n, "genie_v3.gst.root") and output(e) for e in opens)
        if not (ghep and gst):
            probs.append(f"gntpc-io: the initial process {'read' if ghep else 'did not read'} the task's GHEP and "
                         f"{'wrote' if gst else 'did not write'} genie_v3.gst.root")

    gated_paths, libs = {}, {}
    for e in reads:
        p = e["abs"]
        name = os.path.relpath(p, w_root) if _under(p, w_root) else p      # W's own path does not gate its files
        gated = p.endswith((".xml", ".xml.gz")) or "genie" in name.lower() or os.path.basename(p) in libnames
        if gated and p not in gated_paths:
            pin, where, want_real = None, None, p
            if p in pins:
                pin, where = pins[p], PIN_EXACT
            elif os.path.realpath(p) in lib_pins:                         # a compat-shim library, at its real path
                want_real = os.path.realpath(p)
                pin, where = lib_pins[want_real], PIN_LIBRARY
            elif _under(p, genie_root):
                rel, m = _manifest_file(manifest, "genie/v3_04_00/" + os.path.relpath(p, genie_root))
                pin, where = (m or {}).get("sha256"), PIN_GENIE
                want_real = os.path.join(real_genie, rel[len("genie/v3_04_00/"):]) if rel else None
            elif _under(p, private_root):
                rel, m = _manifest_file(private, os.path.relpath(p, private_root))
                pin, where = (m or {}).get("sha256"), PIN_PRIVATE
                want_real = os.path.join(os.path.realpath(private_root), rel) if rel else None
            try:
                got = sha(want_real) if want_real and os.path.realpath(p) == want_real else None
            except (OSError, Fail):
                got = None
            gated_paths[p] = {"path": p, "sha256": got, "pinned_by": where, "match": got is not None and got == pin}
            if not gated_paths[p]["match"]:
                probs.append(f"gated-mismatch: {p} ({where or 'no pin'})")
        if _is_so(p):
            real = os.path.realpath(p)
            pinned_lib = False
            if real in lib_pins:                                          # allowed only at its pinned real path
                try:
                    pinned_lib = _lib_sha(real, sha) == lib_pins[real]
                except (OSError, Fail):
                    pinned_lib = False
                if not pinned_lib:
                    probs.append(f"so-pin-mismatch: {p} -> {real} does not match its pin")
            if not (any(_under(real, r) for r in (repo,) + SYSTEM_LIBS) or gated_paths.get(p, {}).get("match")
                    or pinned_lib):
                probs.append(f"so-outside-roots: {p} -> {real}")
            elif not _under(real, repo) and (ROOT_GENIE_LIB.match(os.path.basename(p))
                                             or ROOT_GENIE_LIB.match(os.path.basename(real))):
                probs.append(f"so-not-cvmfs: ROOT's or GENIE's {os.path.basename(p)} loaded from {real}")
            if p not in libs:
                try:
                    libs[p] = {"path": p, "real": real, "sha256": _lib_sha(real, sha)}
                except (OSError, Fail):
                    libs[p] = {"path": p, "real": real, "sha256": None}
                    if _under(real, repo):
                        probs.append(f"so-unhashed: {p}")
        if config_type(p):
            if not (_under(p, repo) or _under(p, private_root) or _under(p, w_root)):
                probs.append(f"config-outside-roots: {p}")
            elif not gated and (_under(p, private_root) or _under(p, w_root)):   # a .rootrc in W is read by ROOT
                probs.append(f"config-unpinned: {p}")
            elif not gated:
                real = os.path.realpath(p)
                try:
                    got = sha(real)
                except (OSError, Fail):
                    got = None
                rec["root_config"].append({"path": p, "real": real, "sha256": got})
                if not _under(real, repo):
                    probs.append(f"config-outside-roots: {p} -> {real}")
                elif got is None:
                    probs.append(f"root-config-unhashed: {p}")
    rec["gated"] = sorted(gated_paths.values(), key=lambda x: x["path"])
    rec["libraries"] = sorted(libs.values(), key=lambda x: x["path"])

    if role in ("graphs", "gevgen", "coverage"):
        t = record["tunes"][tune]
        # the search order (GENIE's XmlParserUtils): GXMLPATH's entries, then the tune's search_dirs
        entries = [x for x in (gxmlpath or "").split(":")]
        if gxmlpath is None or any(not x for x in entries) or entries != [os.path.normpath(xsec_data or "")]:
            probs.append(f"gxmlpath: {gxmlpath!r} is not exactly the tune's genie_xsec data directory")
        gx = [os.path.normpath(x) for x in entries if x]
        # GENIE adds the tune's own directory only when it exists (a custom tune): B3 run 3's walks for
        # G21_11a_00_000 go GXMLPATH, config/G21_11a, config (b3-run3-diag2.out); the manifest says what exists
        sd = t["search_dirs"]
        own = (manifest.get(os.path.normpath("genie/v3_04_00/" + sd[0])) or {}).get("type") == "dir"
        order = gx + [os.path.join(genie_root, d) for i, d in enumerate(sd) if i > 0 or own]

        def exists(d, b):
            p = os.path.join(d, b)
            if _under(p, genie_root):
                return _manifest_file(manifest, "genie/v3_04_00/" + os.path.relpath(p, genie_root))[1] is not None
            if _under(p, private_root):
                return _manifest_file(private, os.path.relpath(p, private_root))[1] is not None
            return os.path.lexists(p)
        cfg_root = os.path.join(genie_root, t["search_dirs"][-1])
        gnumi = os.path.join(os.path.dirname(cfg_root), "src/Tools/Flux/GNuMINtuple")
        # GENIE's lists (XmlParserUtils GetXMLPathList): GXMLPATH, then the tune's and its CMC directory once the tune
        # is configured, then $GENIE/config and $GENIE/src/Tools/Flux/GNuMINtuple. Before the tune is configured (the
        # messenger's lookups) the two tune directories are absent. GetXMLFilePath probes the list in order and
        # returns the first path access() finds; AlgConfigPool then probes that path again before parsing it.
        lists = {"tuned": [os.path.normpath(x) for x in order] + [gnumi], "untuned": gx + [cfg_root, gnumi]}
        dirs = set(lists["tuned"])
        searched = lambda p: (p.endswith(".xml") and p != spl and (_under(p, cfg_root) or _under(p, gnumi) or any(
            _under(p, d) for d in gx)))
        read_ids = {e["i"] for e in reads}
        pend, tuned_pids = {}, set()

        def phase(pid, fit, b, p):   # once a process's tune is configured, every list it walks is the tuned one
            if fit == {"tuned"}:
                tuned_pids.add(pid)
            elif pid in tuned_pids and "tuned" not in fit:
                probs.append(f"search-phase: {b} read at {p} on the list without the tune, after the tune was configured")
                return False
            return True

        def walks(probes):     # split a basename's probes into searches: each begins at the list's head
            out = []
            for q in probes:
                if not out or os.path.dirname(q["abs"]) == lists["tuned"][0]:
                    out.append([])
                out[-1].append(q)
            return out

        def walk_lists(w):     # the lists this one search follows, from its start to its first success
            k = next((i for i, q in enumerate(w) if q["ok"]), None)
            head, tail = (w, []) if k is None else (w[:k + 1], w[k + 1:])
            if any(not q["ok"] or q["abs"] != head[-1]["abs"] for q in tail):   # only re-probes of the path found
                return set(), None
            got = [os.path.dirname(q["abs"]) for q in head]
            ok = {n for n, L in lists.items() if got == L[:len(got)] and (k is not None or len(got) == len(L))}
            return ok, (head[-1]["abs"] if k is not None else None)

        for e in events:
            if e["call"] in ("access", "faccessat", "faccessat2") and e.get("abs"):
                pend.setdefault((e["pid"], os.path.basename(e["abs"])), []).append(e)
            elif e["i"] in read_ids and searched(e["abs"]):
                p, b = e["abs"], os.path.basename(e["abs"])
                probes = pend.pop((e["pid"], b), [])
                # an explicit path (GetXMLFilePath of "/x/y.xml") is tried as "<dir>//x/y.xml" in each directory,
                # all absent, and then used as given: AlgConfigPool's re-probe of it may follow
                expl = [q for q in probes if any(q["abs"] == os.path.normpath(d + "/" + p) for d in dirs)]
                walk = [q for q in probes if q not in expl and os.path.dirname(q["abs"]) in dirs]
                odd = [q["abs"] for q in probes if q not in walk and q not in expl]
                if odd:
                    probs.append(f"search-path: {b} probed at {odd[0]}, outside GENIE's lists")
                if expl:
                    tried = [next(d for d in lists["tuned"] if q["abs"] == os.path.normpath(d + "/" + p)) for q in expl]
                    if any(q["ok"] for q in expl) or tried not in lists.values():
                        probs.append(f"search-probes: {b} read at {p} as an explicit path GENIE did not try in full")
                        continue
                    phase(e["pid"], {n for n, L in lists.items() if tried == L}, b, p)
                    if all(q["ok"] and q["abs"] == p for q in walk):   # none, or AlgConfigPool's re-probes of p
                        continue
                    # Messenger (Messenger.cxx:103, :132): a basename search found p, then GetXMLFilePath of p itself
                ws = walks(walk)
                if not ws:
                    probs.append(f"search-probes: {b} read at {p} with no search before it")
                    continue
                fits = [walk_lists(w) for w in ws]
                if any(not f[0] for f in fits) or fits[-1][1] != p:
                    probs.append(f"search-probes: {b} read at {p} after probes that do not walk GENIE's lists to it")
                    continue
                if not phase(e["pid"], fits[-1][0], b, p):
                    continue
                wants = {next((os.path.join(d, b) for d in lists[n] if exists(d, b)), None) for n in fits[-1][0]}
                if p not in wants:
                    probs.append(f"search-order: {b} read at {p}, but the search order gives {sorted(map(str, wants))}")

        want = {t["model_configuration"], t["event_generator"], t["tune_generator_list"],
                t["model_configuration"].rsplit("/config/", 1)[0] + "/config/master_config.xml"}
        for s in ("ccqe", "2p2h"):
            x = t[s]
            want |= ({x["hybrid"]["file"]} | {z["file"] for z in x["leaves"]}) if "hybrid" in x else {x["registry"]["file"]}
        rec["defining_files"] = sorted(want)
        first_reads = {e["abs"] for e in reads if e["pid"] == first}
        for rel in sorted(want):
            p = os.path.normpath(os.path.join(genie_root, rel))
            if p not in first_reads or p not in gated_paths:
                probs.append(f"defining-not-opened: {rel}")
            if os.path.realpath(p) != p:
                probs.append(f"defining-link: {rel}")
    rec["problems"], rec["pass"] = probs, not probs
    return rec


# ------------------------------------------------------------------------------------------------------------ exe

def system_tool_problems(paths):
    """[problems]: each path itself and its real path under /usr/bin or /bin, a root-owned file only root can write."""
    probs = []
    for p in paths:
        p = os.path.normpath(p) if p else p
        real = os.path.realpath(p) if p else ""
        try:
            st = os.stat(real)
            ok = (bool(p) and all(any(_under(x, r) for r in ("/usr/bin", "/bin")) for x in (p, real))
                  and stat.S_ISREG(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022)
        except OSError:
            ok = False
        if not ok:
            probs.append(f"system-tool: {p} -> {real} is not a root-owned file under /usr/bin or /bin")
    return probs


def compat_pins(pins_json):
    """(dir, {name: (real, sha256)}) from pg_pins.json's compat_libs (the director, 2026-11-26): the compat-lib shim
    directory's real path, and each library name GENIE loads from it with its pinned real target and sha256."""
    c = json.load(open(pins_json)).get("compat_libs") or {}
    d, libs = c.get("dir"), c.get("libs") or {}
    if not (type(d) is str and os.path.isabs(d) and type(libs) is dict and libs and all(
            type(n) is str and n and "/" not in n and type(v) is dict and type(v.get("real")) is str
            and os.path.isabs(v["real"]) and type(v.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", v["sha256"])
            for n, v in libs.items())):
        raise Fail("compat-pins: pg_pins.json's compat_libs is not a directory with pinned libraries")
    return os.path.normpath(d), {n: (os.path.normpath(v["real"]), v["sha256"]) for n, v in libs.items()}


def compat_problems(entry, compat, sha=None):
    """[problems] with the compat shim as an LD_LIBRARY_PATH entry: each pinned name in it resolves to its pinned real
    path, whose bytes equal its pin. A name it holds that is not pinned may not load (trace-check: so-outside-roots)."""
    sha = sha or sha_path
    probs = []
    for name, (real, pin) in sorted(compat[1].items()):
        p = os.path.join(entry, name)
        if os.path.realpath(p) != real:
            probs.append(f"compat-target: {p} -> {os.path.realpath(p)} is not its pinned {real}")
            continue
        try:
            got = sha(real)
        except (OSError, Fail):
            got = None
        if got != pin:
            probs.append(f"compat-sha: {real} does not match its pin")
    return probs


def exe_problems(paths, manifest, genie_root=GENIE_ROOT, ld_library_path=None, compat=None):
    """[problems]: each program a genie-product file with the manifest's bytes and real path; LD_LIBRARY_PATH's entries
    under CVMFS, the system library directories or a manifest directory, and none empty (an empty entry is the cwd)."""
    probs, real_genie = [], os.path.realpath(genie_root)
    for p in paths:          # a path outside the product has no manifest key, and a non-file member cannot be hashed
        p = os.path.normpath(p)
        key = os.path.normpath("genie/v3_04_00/" + os.path.relpath(p, genie_root)) if p.startswith("/") else None
        rel, m = _manifest_file(manifest, key) if key else (None, None)
        want_real = os.path.join(real_genie, rel[len("genie/v3_04_00/"):]) if m is not None else None
        try:
            ok = (want_real is not None and os.path.realpath(p) == want_real
                  and sha_path(want_real) == m.get("sha256"))
        except (OSError, Fail):
            ok = False
        if not ok:
            probs.append(f"exe-not-manifest: {p} is not a genie-product file with the manifest's sha256 and real path")
    if ld_library_path:
        dirs = {os.path.normpath("genie/v3_04_00/" + k[len("genie/v3_04_00/"):]) for k, v in manifest.items()
                if v.get("type") == "dir"}
        for entry in ld_library_path.split(":"):
            if not entry:
                probs.append("ld-library-path-empty: an empty LD_LIBRARY_PATH entry searches the working directory")
                continue
            real = os.path.realpath(entry)
            in_manifest = _under(real, real_genie) and os.path.normpath(
                "genie/v3_04_00/" + os.path.relpath(real, real_genie)) in dirs
            if in_manifest or any(_under(real, r) for r in (CVMFS_REPO,) + SYSTEM_LIBS):
                continue
            if compat is not None and real == os.path.realpath(compat[0]):    # the pinned shim, and only it
                probs += compat_problems(entry, compat)
            else:
                probs.append(f"ld-library-path: {entry} -> {real} is outside CVMFS and the system library directories")
    return probs


# --------------------------------------------------------------------------------------- the spline coverage (D3')

MESSENGER_LINES = (           # D3′(ii) as adopted (DESIGN-D3PRIME-II.md §3): GEVGDriver and XSecSplLst raised to DEBUG
    (b'  <priority msgstream="GEVGDriver">                    WARN   </priority>',
     b'  <priority msgstream="GEVGDriver">                    DEBUG  </priority>'),
    (b'  <priority msgstream="XSecSplLst">                    WARN   </priority>',
     b'  <priority msgstream="XSecSplLst">                    DEBUG  </priority>'))
LACONIC_SHA256 = "13169e5b5b3f1d9a78a632982c70fbb47eb6f7f44451cbe006d6959e63e58129"     # = the genie manifest's
MESSENGER_SHA256 = "eaf9f27655b0117b14f5398dd400705f9ec0f15db0a45dba9bd1a7b6c5431479"


def messenger(laconic_bytes):
    """The coverage run's messenger: Messenger_laconic.xml with only GEVGDriver and XSecSplLst raised to DEBUG, or a
    Fail."""
    if hashlib.sha256(laconic_bytes).hexdigest() != LACONIC_SHA256:
        raise Fail("messenger-laconic: Messenger_laconic.xml differs from its pin")
    out = laconic_bytes
    for old, new in MESSENGER_LINES:
        if out.count(old) != 1:
            raise Fail("messenger-line: a raised stream's line is not there exactly once")
        out = out.replace(old, new)
    if hashlib.sha256(out).hexdigest() != MESSENGER_SHA256:
        raise Fail("messenger-sha: the coverage messenger differs from its pin")
    return out


# A GENIE log record (log4cpp's BasicLayout, Messenger.cxx:62-68, unless GMSGLAYOUT=SIMPLE, which no script of this lane
# sets and whose records would match nothing here, a STOP; GENIE's LOG and SLOG macros, Messenger.h:84-99; on real
# bytes in b3-run4-diag3.out):
# "<seconds> <PRIORITY> <stream> <ndc>: [n] <File.cxx::Function (line)> : <text>", or "[s] <Function (line)> : <text>";
# each newline in the message continues the record on its own line. Each pattern below cites the line that writes it
# and every helper that line calls, opened to its literal text (pg/round11/PATTERNS.md has the full table):
# - a key K is BuildSplineKey's alg->Id().Name() + "/" + Config() + "/" + Interaction::AsString()
#   (XSecSplineList.cxx:541-545); AsString (Interaction.cxx:246-285) is "nu:N;tgt:N;" [+ "N:N;"] [+ "q:N(s|v);"] +
#   "proc:" + InteractionType::AsString + "," + ScatteringType::AsString + ";" [+ XclsTag::AsString + ";"]; none of
#   those holds a space except ScatteringType's "Uknown to GENIE" (ScatteringType.h:68), which \S+ refuses;
# - "Spline found?...." << utils::print::BoolAsYNString(exists) (XSecSplineList.cxx:115-116), and BoolAsYNString
#   returns "YES" or "NO" (PrintUtils.cxx:108-112), not Y or N: B3 run 5's STOP (receipt 107d93c9);
# - Configure's NOTICE is PrintFramedMesg(mesg, 0, '*') (GEVGDriver.cxx:149-156): "\n" + a frame of '*' + "\n" +
#   "  " + mesg + "  " + "\n" + the frame (PrintUtils.cxx:164-177), mesg holding InitialState::AsString,
#   "nu-pdg:N;tgt-pdg:N;" (InitialState.cxx:408-425);
# - XSecSum's records (GEVGDriver.cxx:378-434) and CreateXSecSumSpline's (:449-451) write numbers through ostream
#   (\S+) and SumXSec's particle names through PDGLibrary's GetName (.*);
# - CreateXSecSumSpline writes "f(" << "logE" << ") in E = [" (:450-451): ONE ')' after logE, so GENIE's parentheses
#   do not balance. Round 12's pattern had two, and B3 run 7's real records (b3-run7-kept.out) were refused (round 13).
GENIE_RECORD = re.compile(r"\d+ (FATAL|ALERT|CRIT|ERROR|WARN|NOTICE|INFO|DEBUG) (\S+) \S*: \[[ns]\] <(.+?) \((\d+)\)> : (.*)\Z")
COVERAGE_TYPES = (    # (type, stream, priority, function, first line, continuation lines): GENIE R-3_04_00's own text
    ("configure", "GEVGDriver", "NOTICE", "Configure", None, None),                       # GEVGDriver.cxx:146-156
    ("check", "XSecSplLst", "DEBUG", "SplineExists", re.compile(r"Checking for spline: (\S+) in tune: (\S+)\Z"), 0),
    ("found", "XSecSplLst", "DEBUG", "SplineExists", re.compile(r"Spline found\?\.\.\.\.(YES|NO)\Z"), 0),   # :115-116
    ("get", "XSecSplLst", "DEBUG", "GetSpline", re.compile(r"Getting spline: (\S+) in tune: (\S+)\Z"), 0),  # :135-136
    ("create", "GEVGDriver", "INFO", "CreateXSecSumSpline",
     re.compile(r"Creating spline \(sum-xsec = f\(logE\) in E = \[\S+, \S+\] using (\d+) knots\Z"), 0),  # :449-451
    ("sum", "GEVGDriver", "DEBUG", "XSecSum", re.compile(r"Computing the cross section sum\Z"), 0),       # :378
    ("compute", "GEVGDriver", "DEBUG", "XSecSum", re.compile(r"Compute cross section for interaction: ?\Z"), 1),  # :398
    ("xsec", "GEVGDriver", "DEBUG", "XSecSum", re.compile(r"\Z"), 2),                                     # :419-423
    ("sumxsec", "GEVGDriver", "INFO", "XSecSum",
     re.compile(r"SumXSec\(.*GeV\)(\*interpolated\*|\*computed\*) = \S+ cm2\Z"), 0))                     # :429-435
XSEC_LINES = (re.compile(r"Interaction   = (\S+)\Z"), re.compile(r"Cross Section (\*interpolated\*|\*computed\*) = \S+ cm2\Z"))
CONFIGURED = re.compile(r"Configuring event generation driver for initial state: `nu-pdg:(-?\d+);tgt-pdg:(\d+);'")
COVERAGE_MARKERS = (  # anywhere in the log, each a STOP (§3 P3)
    ("Reverting back to not using splines", "coverage-revert"),                 # GEVGDriver.cxx:566-570
    ("You haven't loaded any splines", "coverage-unloaded"),                     # :453-455
    ("Couldn't find spline: ", "coverage-missing"),                              # XSecSplineList.cxx:149-150
    ("No splines for tune ", "coverage-tune"),                                   # :109-110, :141-142
    ("Spline requested while CurrentTune not set", "coverage-tune"),             # :99, :131
    ("*computed*", "coverage-computed"),                                         # GEVGDriver.cxx:422, :434
    ("Need xsec spline for ", "coverage-path"),                                  # CreateSplines (:646, :652, :656), a
    ("The spline wasn't loaded at initialization", "coverage-path"),             # path this design does not model
    ("Spline was found", "coverage-path"))
# an absolute path in kept text: a '/' that starts a token (the line's start, or after whitespace or one of ` ' " ( [
# = : ,), to the next whitespace, quote, bracket, comma or ';'. coverage-keep keeps it only if it is --reduced itself
# (the director, round 13: XSecSplLst's "Loading splines from: <the run's reduced spline>", LoadFromXml :395).
ABS_PATH = re.compile(r"(?:^|(?<=[\s`'\"(\[=:,]))/[^\s`'\"()\[\],;]*")
KNOT_FLOOR = 3        # CreateXSecSumSpline's own precondition, nk > 2 (GEVGDriver.cxx:457)
COVERAGE_CAP = 200    # problems reported in full; the rest counted


def _fields(code):
    """{field: value} of an interaction string, "nu:14;tgt:1000060120;N:2112;proc:..." (Interaction.cxx:246-284)."""
    return dict(x.split(":", 1) for x in code.split(";") if ":" in x)


class CoverageScan:
    """D3′(ii) as adopted (DESIGN-D3PRIME-II.md §3): one pass over a coverage run's gevgen.log, as raw bytes.

    GMCJDriver::Configure (GMCJDriver.cxx:399-447) makes exactly one driver per (nu, target) (:575-595), whose
    Configure phase ends with UseSplines' lookup of every interaction it needs (GEVGDriver.cxx:524-571): those keys
    are the driver's required inventory. Then it builds each driver's sum spline once (:636-662): N knot blocks, N from
    the driver's own "using N knots" record, each looking every interaction up again and evaluating its spline
    (:386-434). The scan checks the bootstrap only; lookups after the last sum spline (event time) are not checked."""

    def __init__(self, pairs, keys, tune, keep=None):
        self.pairs, self.keys, self.tune, self.keep = set(pairs), keys, tune, keep
        self.h, self.size, self.probs, self.more = hashlib.sha256(), 0, [], 0
        self.configs, self.sums = [], []          # each driver's pair and inventory; each sum spline's blocks
        self.state, self.cur, self.wait_found, self.records, self.other = "pre", None, None, 0, {}
        self.rec = None

    def problem(self, p):
        if p in self.probs:
            return
        if len(self.probs) < COVERAGE_CAP:
            self.probs.append(p)
        else:
            self.more += 1

    def feed(self, raw):
        self.h.update(raw)
        self.size += len(raw)
        line = raw.rstrip(b"\n").decode("utf-8", "replace")
        for text, code in COVERAGE_MARKERS:
            if text in line:
                self.problem(f"{code}: the log has {text.strip()!r}")
        m = GENIE_RECORD.match(line)
        if m:
            self.close()
            self.rec = {"p": m.group(1), "s": m.group(2), "w": m.group(3).split("::")[-1], "l": int(m.group(4)),
                        "x": [m.group(5)]}
        elif self.rec is not None:                          # a continuation line; any line before the first
            self.rec["x"].append(line)                      # record (the banner) belongs to none

    def kind(self, r):
        """(type, groups) of a recognized record, ("damaged", None) of a GEVGDriver or XSecSplLst record whose text is
        not its type's, or (None, None)."""
        for t, stream, prio, fn, first, cont in COVERAGE_TYPES:
            if r["s"] != stream or r["p"] != prio or r["w"] != fn:
                continue
            if t == "configure":
                m = CONFIGURED.search(" ".join(r["x"]))
                return (t, m.groups()) if m else (None, None)
            m = first.match(r["x"][0])
            if not m:
                continue
            if len(r["x"]) - 1 != cont:
                return "damaged", None
            if t == "compute":
                return t, (r["x"][1],)
            if t == "xsec":
                a, b = (rx.match(x) for rx, x in zip(XSEC_LINES, r["x"][1:]))
                return (t, (a.group(1), b.group(1))) if a and b else ("damaged", None)
            return t, m.groups()
        return ("damaged", None) if r["s"] in ("GEVGDriver", "XSecSplLst") else (None, None)

    def close(self):
        r, self.rec = self.rec, None
        if r is None:
            return
        self.records += 1
        t, g = self.kind(r)
        if t == "damaged" and r["s"] == "GEVGDriver" and r["w"] == "CreateXSecSumSpline":   # round 12 (B3 run 6):
            # create's own record that is not create's text or shape, named here, not left to the phase count
            self.problem(f"coverage-create: a GEVGDriver CreateXSecSumSpline record that is not create's text or shape "
                         f"({r['p']}, line {r['l']}, {len(r['x'])} lines)")
        if self.keep is not None:
            marked = [x for x in r["x"] if any(m in x for m, _ in COVERAGE_MARKERS)]
            if t not in (None, "damaged"):
                self.keep(dict(r, t=t))
            elif t == "damaged":                            # round 12: a GEVGDriver or XSecSplLst record that no
                self.keep(dict(r, t="unrecognized"))        # type reads is kept whole, so a STOP carries its bytes
            elif marked:                                    # only the lines that carry a marker
                self.keep(dict(r, t="marker", x=marked))
            if t == "damaged" or (t is None and not marked):
                k = f'{r["s"]} {r["p"]}{" damaged" if t == "damaged" else ""}'
                self.other[k] = self.other.get(k, 0) + 1
        if self.wait_found is not None and t != "found":      # a lookup's two records are adjacent (:103-116)
            self.problem(f"coverage-damage: a spline lookup with no 'Spline found?' after it ({self.wait_found})")
            self.wait_found = None
        if self.state == "sum" and t in ("create", "configure"):   # the next phase closes this one, and the count
            self.state = "after"                                # below finds a sum spline cut short
        if self.state == "sum":
            return self.in_sum(t, g, r)
        if t == "configure":                                # a second one for a pair is counted in finish()
            self.state, self.cur = "config", {"pair": g, "inv": []}
            self.configs.append(self.cur)
        elif t == "create":
            n = int(g[0])
            if n < KNOT_FLOOR:
                self.problem(f"coverage-knots: a sum spline of {n} knots")
            self.state, self.cur = "sum", {"n": n, "blocks": 0, "pair": None, "block": None, "step": None}
            self.sums.append(self.cur)
        elif self.state == "config" and t == "check":
            self.cur["inv"].append([g[0], g[1], None])
            self.wait_found = g[0]
        elif self.state == "config" and t == "found":
            if not self.cur["inv"] or self.cur["inv"][-1][2] is not None:
                self.problem("coverage-damage: a 'Spline found?' with no lookup before it")
            else:
                self.cur["inv"][-1][2] = g[0]
            self.wait_found = None
        elif self.state == "config" and t == "get":
            self.problem("coverage-phase: a spline evaluated while a driver was being configured")
        elif self.state == "after" and t == "sum":
            self.problem("coverage-blocks: a knot block after its sum spline closed")
        elif t == "found":
            self.wait_found = None

    def in_sum(self, t, g, r):
        s = self.cur
        b, step = s["block"], s["step"]
        if t is None or t == "damaged":
            self.problem(f"coverage-damage: a {r['s']} {r['p']} record ({r['w']}) inside a sum spline"
                         if t is None else f"coverage-damage: a {r['s']} {r['w']} record of the wrong shape")
            return
        if b is None:                                       # between blocks: a block opens
            if t != "sum":
                return self.problem(f"coverage-blocks: a {t} record where a knot block should open")
            s["block"], s["step"] = {"keys": []}, "compute"
            return
        order = {"compute": ("compute", "sumxsec"), "check": ("check",), "found": ("found",), "get": ("get",),
                 "xsec": ("xsec",)}
        if t not in order[step]:                            # reported once; the scan then follows the record seen
            self.problem(f"coverage-order: a {t} record where {' or '.join(order[step])} should be")
        if t == "compute":
            b["x"] = g[0]
            f = _fields(g[0])
            pair = (f.get("nu"), f.get("tgt"))
            if s["pair"] is None:
                s["pair"] = pair
            elif s["pair"] != pair:
                self.problem(f"coverage-pair: one sum spline evaluates nu {pair[0]} on {pair[1]} and {s['pair']}")
            s["step"] = "check"
        elif t == "check":
            if g[0].split("/", 2)[-1] != b.get("x") or g[1] != self.tune:
                self.problem(f"coverage-key: {g[0]} in tune {g[1]} looked up for {b.get('x')}")
            b["k"] = g[0]
            b["keys"].append(g[0])
            s["step"] = "found"
        elif t == "found":
            if g[0] != "YES":
                self.problem(f"coverage-lookup: {b.get('k')} not found in a knot block")
            s["step"] = "get"
        elif t == "get":
            if g[0] != b.get("k") or g[1] != self.tune:
                self.problem(f"coverage-lookup: {b.get('k')} found but {g[0]} (tune {g[1]}) evaluated")
            s["step"] = "xsec"
        elif t == "xsec":
            if g[0] != b.get("x"):                          # a "*computed*" label is a marker (P3), on any line
                self.problem(f"coverage-order: {g[0]} reported after {b.get('x')} was evaluated")
            s["step"] = "compute"
        elif t == "sumxsec":                                # the block closes
            s.setdefault("block_keys", []).append(b["keys"])
            s["blocks"] += 1
            s["block"] = None
            if s["blocks"] == s["n"]:
                self.state = "after"

    def finish(self):
        self.close()
        if self.state == "sum":
            self.problem("coverage-truncated: the log ends inside a sum spline")
        if not self.configs and not self.sums:
            self.problem("coverage-none: the log has no driver configuration and no sum spline "
                         "(are GEVGDriver and XSecSplLst at DEBUG?)")
        for c in self.configs:
            if c["pair"] not in self.pairs:
                self.problem(f"coverage-phase: a driver configured for nu {c['pair'][0]} on {c['pair'][1]}")
        for s in self.sums:
            if s["pair"] is not None and s["pair"] not in self.pairs:
                self.problem(f"coverage-phase: a sum spline for nu {s['pair'][0]} on {s['pair'][1]}")
        for pair in sorted(self.pairs):
            nu, tgt = pair
            cs = [c for c in self.configs if c["pair"] == pair]
            ss = [s for s in self.sums if s["pair"] == pair]
            if len(cs) != 1 or len(ss) != 1:
                self.problem(f"coverage-phase: nu {nu} on {tgt} has {len(cs)} driver configurations and {len(ss)} "
                             "sum splines, not one of each")
                continue
            inv, s = cs[0]["inv"], ss[0]
            ks = [k for k, _, _ in inv]
            if not inv:
                self.problem(f"coverage-inventory: nu {nu} on {tgt}'s driver looked up no spline")
            if len(set(ks)) != len(ks):
                self.problem(f"coverage-inventory: nu {nu} on {tgt}'s driver looked a spline up twice")
            for k, t, found in inv:
                f = _fields(k.split("/", 2)[-1])
                if found != "YES":
                    self.problem(f"coverage-lookup: {k} not found when nu {nu} on {tgt}'s driver was configured")
                if t != self.tune:
                    self.problem(f"coverage-key: {k} looked up in tune {t}, not {self.tune}")
                if (f.get("nu"), f.get("tgt")) != pair:
                    self.problem(f"coverage-key: {k} in nu {nu} on {tgt}'s inventory")
                if (self.tune, k) not in self.keys:
                    self.problem(f"coverage-key: {k} is not in the reduced spline")
            if s["blocks"] != s["n"]:
                self.problem(f"coverage-blocks: nu {nu} on {tgt}'s sum spline has {s['blocks']} knot blocks, "
                             f"not its {s['n']}")
            if any(bk != ks for bk in s.get("block_keys", [])):
                self.problem(f"coverage-blocks: a knot block of nu {nu} on {tgt} evaluates other splines than its "
                             "driver's inventory")
        if self.more:
            self.probs.append(f"coverage-more: {self.more} further problems")
        return self.probs


def coverage_inputs(script, reduced):
    """(pairs, {(tune, key)}, tune) for a coverage check: F1's argv pairs, the reduced spline's full keys for them,
    and its one tune."""
    pairs = argv_pairs(open(script).read())
    keys = {k for d in _spline_keys(reduced, pairs)[0].values() for k in d}
    tunes = {t for t, _ in keys}
    if len(tunes) != 1:
        raise Fail(f"coverage-tune: the reduced spline holds {len(tunes)} tunes for F1's pairs, not one")
    return pairs, keys, tunes.pop()


ERR_KINDS = (b"Warning in <", b"Error in <", b"Info in <", b"Fatal in <", b"Break in <")   # ROOT's message forms


def stderr_summary(path):
    """{sha256, bytes, lines, counts}: a coverage run's stderr (gevgen.err), hashed as raw bytes and its lines counted
    by ROOT's message forms. It is non-record text and never parsed for records: GENIE's one log appender writes to
    cout (Messenger.cxx:62, added to the root category at :74), so every GENIE record is in the stdout log."""
    h, size, n, counts = hashlib.sha256(), 0, 0, {}
    fd = _open(path)
    with os.fdopen(fd, "rb") as f:
        for raw in f:
            h.update(raw)
            size, n = size + len(raw), n + 1
            k = next((x.decode().split(" in")[0] for x in ERR_KINDS if raw.startswith(x)), "other")
            counts[k] = counts.get(k, 0) + 1
    return {"sha256": h.hexdigest(), "bytes": size, "lines": n, "counts": counts}


def coverage_scan(log_path, pairs, keys, tune, keep=None):
    """The CoverageScan of a log, read once as raw bytes through one descriptor."""
    sc = CoverageScan(pairs, keys, tune, keep)
    fd = _open(log_path)
    with os.fdopen(fd, "rb") as f:
        for raw in f:
            sc.feed(raw)
    sc.finish()
    return sc


def argv_pairs(script_text):
    """{(probe pdg, target pdg)}: F1's gevgen argv in run_gevgen_v3.sh (gevgen_cmd's -p and -t)."""
    body = re.search(r"^gevgen_cmd\(\) \{(.*?)^\}", script_text, re.S | re.M)
    if not body:
        raise Fail("argv-none: run_gevgen_v3.sh has no gevgen_cmd")
    p = re.search(r"^\s*-p (\S+) \\$", body.group(1), re.M)
    t = re.search(r"^\s*-t '([^']+)' \\$", body.group(1), re.M)
    if not (p and t):
        raise Fail("argv-none: gevgen_cmd has no -p or -t")
    probes = p.group(1).split(",")
    targets = [re.sub(r"\[.*\]$", "", x) for x in t.group(1).split(",")]
    return {(a, b) for a in probes for b in targets}


def argv_problems(script_text):
    """[problems]: gevgen runs only through gevgen_cmd (F1's argv, from N, SEED and MSG); the genie and coverage modes
    each call it once with no arguments, and coverage sets exactly N=1, the public seed and its messenger file: so their
    argv differ in the event count, the seed and the messenger only."""
    probs = []
    calls = re.findall(r"^[ \t]*(?:\"\$\{PG_TRACE\[@\]\}\" )?gevgen\b(?!_cmd)", script_text, re.M)
    if len(calls) != 1:
        probs.append(f"argv-gevgen: gevgen is invoked {len(calls)} times, not once inside gevgen_cmd")
    uses = re.findall(r"^[ \t]+gevgen_cmd(.*)$", script_text, re.M)            # the calls, indented; not the definition
    if uses != [" > gevgen.log 2>&1", " > gevgen.log 2> gevgen.err"]:     # F1's genie mode; coverage's split
        probs.append(f"argv-modes: gevgen_cmd is called as {uses}")
    cov = re.search(r"^  coverage\)(.*?)^    ;;$", script_text, re.M | re.S)
    gen = re.search(r"^  genie\)(.*?)^    ;;$", script_text, re.M | re.S)
    body = re.search(r"^gevgen_cmd\(\) \{(.*?)^\}", script_text, re.S | re.M)
    if not body or "--xml-path" in body.group(1) or re.search(r"GXMLPATHS|GALGCONF", script_text):
        probs.append("argv-xmlpath: gevgen_cmd or the script sets GENIE's XML path other than by GXMLPATH")
    tail = ["    pg_trace coverage", '    N=1; SEED=123456789; MSG="$MSGFILE"', "    gevgen_cmd > gevgen.log 2> gevgen.err"]
    cl = cov.group(1).splitlines() if cov else []
    inputs = {"TUNE", "FLUX", "N", "SEED", "MSG", "GENIE_SPLINES_V3", "GENIE", "PG_TRACE", "GXMLPATH"}
    sets = [ln for ln in cl if inputs & set(re.findall(r"(?:^|[;\s])([A-Z_][A-Z0-9_]*)(?:\[[^\]]*\])?\+?=", ln))]
    if not (cov and gen) or not any(cl[i:i + 3] == tail for i in range(len(cl))) or sets != [
            "    TUNE=$1; SPLDIR=$2; WORK=$3; FLUX=$4; MSGFILE=$5", tail[1]]:
        probs.append("argv-coverage: the coverage mode does not set exactly N=1, the public seed and its messenger")
    elif [ln for ln in gen.group(1).splitlines() if not ln.lstrip().startswith("echo ")
          and inputs & set(re.findall(r"(?:^|[;\s])([A-Z_][A-Z0-9_]*)(?:\[[^\]]*\])?\+?=", ln))] != [
            "    TUNE=$1; SPLDIR=$2; N=$3; SEED=$4; WORK=$5; FLUX=$6", '    MSG="$GENIE/config/Messenger_laconic.xml"']:
        probs.append("argv-genie: the genie mode's N, SEED or MSG is not F1's")
    return probs


def _spline_keys(path, pairs=None):
    """({(nu, tgt): {(tune, spline name): (nknots, knots counted, the knots' (E, xsec) values)}}, [duplicated
    (tune, name)]) of a GENIE spline XML (gzipped or not), parsed as an XML document the way GENIE's libxml2 reads it,
    so a spline inside a comment is not one; with pairs, only those (nu, tgt) are kept."""
    import gzip
    import xml.etree.ElementTree as ET
    op = gzip.open if path.endswith(".gz") else open
    out, dups, tune = {}, [], None
    norm = lambda x: " ".join((x or "").split())
    with op(path, "rb") as f:
      try:
        for ev, el in ET.iterparse(f, events=("start", "end")):
            if ev == "start" and el.tag == "genie_tune":
                tune = el.get("name")
            if ev != "end" or el.tag != "spline":
                continue
            name = el.get("name") or ""
            fields = dict(re.findall(r"(?:^|[;/])(nu|tgt):([^;]+)", name))   # genie::Alg/Cfg/nu:14;tgt:...
            pair, key = (fields.get("nu"), fields.get("tgt")), (tune, name)
            knots = tuple((norm(k.findtext("E")), norm(k.findtext("xsec"))) if k.find("E") is not None
                          else (norm(k.text), "") for k in el.findall("knot"))
            if name and (pairs is None or pair in pairs):
                d = out.setdefault(pair, {})
                if key in d:
                    dups.append(key)
                d[key] = (el.get("nknots"), len(knots), knots)
            el.clear()
      except (ET.ParseError, EOFError) as e:
        raise Fail(f"spline-unparsable: {os.path.basename(path)} is not a well-formed XML document") from e
    return out, dups


def reduce_problems(source, reduced, pairs):
    """[problems]: for every (nu, target) in F1's argv, the reduced spline holds exactly the source's splines, with
    the same tune, knot count and knot values, and neither names one spline twice."""
    (src, sd), (red, rd) = _spline_keys(source, pairs), _spline_keys(reduced, pairs)
    probs = [f"reduce-duplicate: {w} names {k[1]} twice (tune {k[0]})" for w, ds in (("source", sd), ("reduced", rd))
             for k in sorted(set(ds), key=str)]
    probs += [f"reduce-knots: {w} {k[1]} declares {v[0]} knots and has {v[1]}" for w, d in (("source", src), ("reduced", red))
              for kv in d.values() for k, v in sorted(kv.items(), key=str) if v[0] != str(v[1])]
    for pair in sorted(pairs):
        s, r = src.get(pair, {}), red.get(pair, {})
        if not s:
            probs.append(f"reduce-pair-absent: the source has no spline for nu {pair[0]} on {pair[1]}")
        if s != r:
            probs.append(f"reduce-incomplete: nu {pair[0]} on {pair[1]}: {len(s)} source splines, {len(r)} kept, "
                         f"{len(set(s) ^ set(r))} differ by name, "
                         f"{sum(1 for k in set(s) & set(r) if s[k] != r[k])} by knots")
    return probs


# ----------------------------------------------------------------------------------------------------------- CLIs

def _out(rec):
    print(json.dumps(rec))
    return 0 if rec["pass"] else 1


def cmd_members(a):
    n = None
    try:
        members = json.load(open(a.members))["members"]
        n = len(members)
        probs = members_check(a.root, members)
    except OSError as e:
        probs = [f"members-unreadable: {e.strerror}"]
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    return _out({"check": "members", "pass": not probs, "n_pinned": n, "problems": probs})


def _self_test(fd):
    probs = []
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as td:
        probe, out = os.path.join(td, "pg-self-test.txt"), os.path.join(td, "trace.txt")
        with open(probe, "w") as f:
            f.write("pg\n")
        p = subprocess.run([f"{FD_DIR}/{fd}", "-f", "-q", "-e", TRACE_SET, "-o", out, "/bin/cat", probe],
                           pass_fds=(fd,), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
        text = ""
        if os.path.exists(out):
            with open(out) as f:
                text = f.read()
        probs += trace_problems(text, p.returncode)
        if not re.search(r'open(at)?\((AT_FDCWD, )?"' + re.escape(probe) + r'", .*\) = \d+$', text, re.M):
            probs.append("self-test-open: the self-test's open is not in the trace")
    return probs


def cmd_tool(a):
    rec = {"check": "tool", "fd" if a.fd is not None else "path": a.fd if a.fd is not None else a.path, "pass": False,
           "problems": []}
    own = a.fd is None
    try:
        if own:
            try:
                fd = _open(a.path)
            except OSError as e:
                rec["problems"].append(f"tool-open: {e.strerror}")
                return _out(rec)
        else:
            fd = a.fd
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                rec["problems"].append("tool-not-regular: not a regular file")
            else:
                rec["sha256"] = sha_fd(fd)
                if rec["sha256"] != a.sha256:
                    rec["problems"].append("tool-sha: the sha256 differs from the pin")
                elif a.self_test:
                    rec["problems"] += _self_test(fd)
        finally:
            if own:
                os.close(fd)
    except OSError as e:
        rec["problems"].append(f"tool-open: {e.strerror}")
    except Exception as e:
        rec["problems"].append(f"internal-error: {type(e).__name__}")
    rec["pass"] = not rec["problems"]
    return _out(rec)


def _kv(xs):
    out = {}
    for x in xs or []:
        k, _, v = x.partition("=")
        out[os.path.normpath(k)] = v
    return out


def created_ghep(text, cwd):
    """The one GHEP a gevgen trace's initial process created (an O_CREAT open of gntp.<run>.ghep.root, resolved
    against cwd), or None."""
    events, _ = parse_trace(text)
    m = LINE.match(text.split("\n", 1)[0])
    first = m.group(1) if m else None                       # gevgen itself: the trace's first process
    got = {os.path.normpath(os.path.join(cwd, e["path"])) for e in events if e["pid"] == first
           and e["call"].startswith("open") and e["ok"]
           and e.get("creat") and re.fullmatch(r"gntp\.\d+\.ghep\.root", os.path.basename(e["path"]))
           and e["dirfd"] == "AT_FDCWD"}
    return got.pop() if len(got) == 1 else None


def cmd_trace(a):
    try:
        text = open(a.trace).read() if os.path.exists(a.trace) else ""
        ghep = None
        if a.ghep_from_trace:
            ghep = created_ghep(open(a.ghep_from_trace).read(), a.cwd)
        pins = _kv((a.pin or []) + (a.w_pin or []))
        rec = trace_check(text, a.rc, a.role, a.tune, a.spline or None, a.spline_sha256, a.cwd, json.load(open(a.record)),
                          json.load(open(a.manifest))["members"], json.load(open(a.private_members))["members"],
                          os.path.normpath(a.w_root), pins, system_pins=_kv(a.system_pin), gxmlpath=a.gxmlpath,
                          xsec_data=a.xsec_data, messenger=a.messenger, outputs=a.output, ghep_in=ghep,
                          lib_pins=dict(compat_pins(a.compat_pins)[1].values()) if a.compat_pins else {},
                          interp_pins=interp_pins(a.compat_pins) if a.compat_pins else {})
    except Exception as e:
        rec = {"role": a.role, "tune": a.tune, "pass": False, "problems": [f"internal-error: {type(e).__name__}"]}
    if os.path.exists(a.out):
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return 2
    with open(a.out, "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({"check": "trace", "role": a.role, "tune": a.tune, "pass": rec["pass"],
                      "n_problems": len(rec["problems"])}))
    return 0 if rec["pass"] else 1


# ------------------------------------------------------------------------------------------------ reads-check (r16)
# Round 16 (RULINGS-A2.md, after the FLUXU incident): every path a traced step opens or stats must be in the committed
# read list (pg/record/REPLAY-READS.tsv for the replay, PG-READS.tsv for pg_generate.sh) or under the run's own
# directory. A row is "path<TAB>scope<TAB>mode<TAB>by<TAB>note": scope "exact" (the path itself) or "tree" (it and
# everything under it); mode "read" (opened read-only, executed, or looked at), "stat" (looked at only: stat, access,
# readlink, chdir, an O_PATH open) or "named" (named by the code, never touched: no traced call may match it).
READS_HEADER = ("path", "scope", "mode", "by", "note")
READS_SCOPES = ("exact", "tree")
READS_MODES = ("read", "stat", "named")
# round 18: ldd's 32-bit RTLDLIST probe, as B3 run 12's trace shows it (b3-diag/b3-run12-argv0.out, 31992f04): the
# loader run by its full path, argv[0] that same path, argv[1] --verify. Round 17 keyed argv[0] on "ld-linux.so.2",
# which run 11's fetches printed as a basename only; no reading shows that form, so it is not accepted.
RTLDLIST_32 = frozenset({"/lib/ld-linux.so.2"})
VERIFY_ARG = "--verify"
READS_PSEUDO = ("/proc", "/dev", "/sys")       # held lexically: their links name the checker's own process
# round 17b (A2): below these a pseudo name reaches another tree (a process's root or cwd, a mapped file, a directory
# descriptor); such a name is refused, never held lexically
READS_PSEUDO_ALIAS = re.compile(r"^/proc/[^/]+(?:/task/[^/]+)?/(?:(?:root|cwd|map_files)/|fd/[^/]+/)|^/dev/fd/[^/]+/")
READS_WRITE_OK = ("/dev/null",)
READS_CAP = 100
# round 18: the summary line's closed vocabulary (reads_check's, code_root_problem's and trace_problems' classes,
# and the summary's own out-refused); any other token, or one glued to more text, counts as "other"
READS_CLASSES = frozenset({
    "child-exit", "code-root", "fchdir", "pseudo-alias", "reads-program", "resolve-failed", "symlink", "unlisted",
    "unlisted-more", "unresolved", "internal-error", "out-refused",
    "empty", "initial-exit", "no-pid", "truncated", "after-terminal", "killed", "no-terminal", "resume-mismatch",
    "strace-rc", "terminal-malformed", "unfinished-overwritten", "unresumed"})
READS_SUMMARY_MODES = ("read", "stat", "write")
READS_SUMMARY_TAGS = ("replay", "pg")
# round 18b (A2): the names the line may print, each the set's own string, never the input object
READS_SUMMARY_NAMES = {k: k for k in sorted(READS_CLASSES) + ["other", *READS_SUMMARY_TAGS]}
READS_SUMMARY_NAMES.update({m: "unlisted-" + m for m in READS_SUMMARY_MODES})


def load_reads(text):
    """[(path, scope, mode)] of a read list's rows; Fail on a header, row, path, scope or mode not as specified."""
    rows, seen = [], set()
    lines = [ln for ln in text.splitlines() if ln and not ln.startswith("#")]
    if not lines or tuple(lines[0].split("\t")) != READS_HEADER:
        raise Fail("reads-header: the read list's first row is not its header")
    for ln in lines[1:]:
        f = ln.split("\t")
        if len(f) != len(READS_HEADER) or not all(x and x.strip() == x for x in f[:4]):
            raise Fail(f"reads-row: {ln[:120]!r}")
        path, scope, mode = f[:3]
        if not path.startswith("/") or os.path.normpath(path) != path or path.startswith("//"):
            raise Fail(f"reads-path: {path!r} is not an absolute normal path")
        if scope not in READS_SCOPES or mode not in READS_MODES:
            raise Fail(f"reads-kind: {path!r} has scope {scope!r} and mode {mode!r}")
        if path in seen:
            raise Fail(f"reads-duplicate: {path!r}")
        seen.add(path)
        rows.append((path, scope, mode))
    return rows


def reads_allowed(rows, p, kind):
    """True if a row allows a call of this kind ("read" or "stat") on path p. A "named" row allows nothing; a stat of
    a directory above a row that is not "named" is allowed (resolving that row's path looks at each directory on it)."""
    for path, scope, mode in rows:
        if mode == "named":
            continue
        if (p == path or (scope == "tree" and _under(p, path))) and (kind == "stat" or mode == "read"):
            return True
        if kind == "stat" and _under(path, p):
            return True
    return False


def _reads_kind(e):
    if e.get("mut") or (e["call"].startswith("open") and (e["rdwr"] or e["write_only"] or e["creat"] or e["trunc"])):
        return "write"
    if e["call"].startswith("open"):
        return "stat" if e["opath"] else "read"
    return "read" if e["call"] in EXECS else "stat"     # probes, readlink and chdir look at a name only


def _reads_real(p):
    """The path with every link resolved, or its directory's if it is gone; None if neither resolves."""
    try:
        return os.path.realpath(p, strict=True)
    except OSError:
        try:
            d, b = os.path.split(p)
            return os.path.join(os.path.realpath(d, strict=True), b)
        except OSError:
            return None


def reads_check(text, rc, cwd, w_root, rows, program="python3", real=_reads_real, code_root=None):
    """The check's record: pass, problems, and every traced call's path held against the rows, W or the code root. A
    call that succeeded must be allowed both by its path as named and by that path with links resolved; a write must
    stay in W. Under code_root (round 17: the deploy the run itself verified, which its own code is read from) reads
    and stats are allowed and writes are not; a stat of a directory above W or the code root is allowed too. A failed
    call is not a read: it opened nothing and moved no atime (ENOENT, ENOTDIR, EACCES and the like); those outside the
    rows are counted and sampled, not stopped on. A child's exit of 1 is not a problem only for a pid whose sole exec
    is ldd's 32-bit probe (round 18: its path in RTLDLIST_32, argv[0] that same path, argv[1] --verify), which answers
    1 for a 64-bit file (B3 runs 11 and 12, RULINGS-A2.md); every other non-zero child exit still is. Round 17b (the
    two-family read of round 17): a chdir is a no-op only as trace_check's is (no "..", the cwd itself); a /proc, /dev
    or /sys name is held lexically only if it is absolute with no "..", and one below a process's root, cwd, map_files
    or a descriptor is refused; the probe's path must be RTLDLIST_32's as written; the code root must still resolve to
    itself; and a symlink made in the trace is a problem (links are resolved after the run, when one made and removed is
    gone)."""
    try:
        return _reads_check(text, rc, cwd, w_root, rows, program, real, code_root)
    except Exception as e:                                  # fail closed, with a reason no other test expects
        return {"pass": False, "problems": [f"internal-error: {type(e).__name__}"]}


def _reads_check(text, rc, cwd, w_root, rows, program, real, code_root=None):
    probs = trace_problems(text, rc)
    events, pprobs = parse_trace(text)
    probs += pprobs
    w_root = os.path.normpath(w_root)
    w_real = real(w_root) or w_root
    code = os.path.normpath(code_root) if code_root else None
    codes = [code, real(code) or code] if code else []
    if code and real(code) != code:                         # round 17b (A4): resolved again here, not only at entry
        probs.append("code-root: it resolves to another path")
    above = [w_root, w_real] + codes                         # a stat of a directory above these is allowed
    cwd = os.path.normpath(cwd)
    bad, failed, chdir_seen, first_exec = set(), set(), False, None

    def ok_path(p, kind):
        if _under(p, w_root) or _under(p, w_real):
            return True
        if kind != "write" and any(_under(p, c) for c in codes):
            return True
        if kind == "write":
            return p in READS_WRITE_OK
        if kind == "stat" and any(_under(r, p) for r in above):
            return True
        return reads_allowed(rows, p, kind)

    for e in events:
        if e["call"] == "fchdir":
            if e["ok"]:
                probs.append("fchdir: a traced process changed its directory by descriptor")
                chdir_seen = True
            continue
        raw = e["path"]
        if raw.startswith("/"):
            p = os.path.normpath(raw)
        elif raw and e["dirfd"] == "AT_FDCWD" and not chdir_seen:
            p = os.path.normpath(os.path.join(cwd, raw))
        else:
            p = None
        if e["call"] == "chdir" and e["ok"] and not (           # round 17b (A1): trace_check's rule
                ".." not in raw.split("/") and os.path.normpath(raw) == cwd):
            chdir_seen = True
        if e["call"] in EXECS and e["ok"] and first_exec is None:
            first_exec = p
        kind = _reads_kind(e)
        if e["call"] in ("symlink", "symlinkat") and e["ok"]:     # round 17b (B6): resolved later, a link may be gone
            probs.append(f"symlink: {e['call']} made {p or raw}")
        if not e["ok"]:
            if p is None or not ok_path(p, "stat"):
                failed.add(p or raw)
            continue
        if p is None:
            probs.append(f"unresolved: {e['call']} of {raw!r}")
            continue
        lexical = raw.startswith("/") and ".." not in raw.split("/") and any(_under(p, x) for x in READS_PSEUDO)
        if lexical and READS_PSEUDO_ALIAS.match(p):            # round 17b (A2)
            probs.append(f"pseudo-alias: {e['call']} of {p}")
            continue
        names = [p]
        if not lexical:
            r = real(raw if raw.startswith("/") else os.path.join(cwd, raw))     # '..' resolved on the node
            if r is None:
                probs.append(f"resolve-failed: {e['call']} of {p}")
                continue
            names.append(r)
        for n in names:
            if not ok_path(n, kind):
                bad.add(f"{kind} {n}")
    if first_exec is None or not os.path.basename(first_exec).startswith(program):
        probs.append(f"reads-program: the trace's first program is not {program} ({first_exec})")
    by_pid = {}
    for e in events:
        if e["call"] in EXECS:
            by_pid.setdefault(e["pid"], []).append(e)
    probe = {q for q, es in by_pid.items() if len(es) == 1 and _verify_probe(es[0])}
    probs = [x for x in probs if x not in {f"child-exit: process {q} exited 1" for q in probe}]
    probs += [f"unlisted: {x}" for x in sorted(bad)[:READS_CAP]]
    if len(bad) > READS_CAP:
        probs.append(f"unlisted-more: {len(bad) - READS_CAP} more")
    return {"pass": not probs, "problems": probs, "n_events": len(events), "n_rows": len(rows), "n_unlisted": len(bad),
            "failed_outside": len(failed), "failed_outside_sample": sorted(failed)[:50]}


def _verify_probe(e):
    """True for exactly ldd's 32-bit probe (round 18): a successful exec whose path, as written, is in RTLDLIST_32,
    whose argv[0] is that same path and whose argv[1] is --verify, none of the three cut (round 18b: the pathname
    too). ldd runs it as `${rtld} --verify FILE`, so argv[0] is the loader's full path (B3 run 12's trace,
    b3-diag/b3-run12-argv0.out)."""
    argv = e.get("argv") or []
    return (e["ok"] and e.get("path_cut") is False and e["path"] in RTLDLIST_32 and len(argv) >= 2
            and tuple(argv[0]) == (e["path"], False) and tuple(argv[1]) == (VERIFY_ARG, False))


def code_root_problem(d, w_root):
    """None, or why d cannot be the code root: it must be absolute, a directory that is no link, with no link on its
    path, and neither inside W nor holding it (the drivers pass the deploy they verified: round 17)."""
    if not d.startswith("/") or os.path.normpath(d) != d.rstrip("/"):
        return "code-root: not an absolute, normal path"
    try:
        st = os.lstat(d)
    except OSError:
        return "code-root: does not exist"
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        return "code-root: not a directory (or a link)"
    if os.path.realpath(d) != os.path.normpath(d):
        return "code-root: a link on its path"
    w = os.path.normpath(w_root)
    for x in {w, os.path.realpath(w)}:
        if _under(x, os.path.normpath(d)) or _under(os.path.normpath(d), x):
            return "code-root: inside W or holding it"
    return None


def cmd_reads(a):
    """The check, its record at --out, and (round 18) the summary line on stdout on every exit path, an exception or
    an interrupt included; the record's own one-line JSON goes to stderr (the driver's reads_check.log)."""
    rec, rc = None, 1
    try:
        rec, rc = _cmd_reads(a)
    except Exception as e:                                  # fail closed, with a reason no other test expects
        rec, rc = {"pass": False, "problems": [f"internal-error: {type(e).__name__}"]}, 1
    finally:
        line = reads_summary(rec, a.tag, rc)
        if sys.stdout is None:                              # round 18b (A3): no stdout, so no line: fail closed
            rc = 1
        else:
            print(line, flush=True)
    return rc


def _cmd_reads(a):
    try:
        text = open(a.trace).read() if os.path.exists(a.trace) else ""
        with open(a.reads, "rb") as f:
            data = f.read()
        bad_root = code_root_problem(a.code_root, a.w_root) if a.code_root is not None else None
        if bad_root:
            rec = {"pass": False, "problems": [bad_root]}
        else:
            rec = reads_check(text, a.rc, a.cwd, a.w_root, load_reads(data.decode()), code_root=a.code_root)
        rec["reads_sha256"] = hashlib.sha256(data).hexdigest()
    except Exception as e:
        rec = {"pass": False, "problems": [f"internal-error: {type(e).__name__}"]}
    if os.path.exists(a.out):
        print(f"refusing to overwrite {a.out}", file=sys.stderr)
        return rec, 2
    with open(a.out, "w") as f:
        json.dump(rec, f, indent=1, sort_keys=True)
        f.write("\n")
    print(json.dumps({"check": "reads", "pass": rec["pass"], "n_problems": len(rec["problems"])}), file=sys.stderr)
    return rec, (0 if rec["pass"] else 1)


def _problem_class(x):
    """A problem's class for the summary line: its token before ": " if that token is in READS_CLASSES (unlisted split
    by its mode word, from READS_SUMMARY_MODES only), else "other". Nothing of the problem's text is kept."""
    if type(x) is not str:                                  # round 18b (A2): a str subclass is not a problem string
        return "other"
    head, sep, rest = x.partition(": ")
    if not sep or head not in READS_CLASSES:
        return "other"
    if head == "unlisted":
        mode = rest.split(" ", 1)[0]
        return READS_SUMMARY_NAMES[mode] if mode in READS_SUMMARY_MODES else "other"
    return READS_SUMMARY_NAMES[head]


def reads_summary(rec, tag, rc):
    """Round 18: one path-free line for the driver's log (so a STOP's receipt names the problem's kind): pass, the
    number of problems, each class's count, and the record's n_unlisted and failed_outside when they are integers.
    pass=true only for rc 0 and a passing record with no problem; an output refused is the class out-refused; no
    record at all (an interrupt) is internal-error. Never a path, a pid, a name or other text."""
    tag = READS_SUMMARY_NAMES[tag] if type(tag) is str and tag in READS_SUMMARY_TAGS else "pg"
    try:
        if not isinstance(rec, dict):
            rec = {"pass": False, "problems": ["internal-error: no record"]}
        probs = rec.get("problems")
        probs = probs if isinstance(probs, list) else ["internal-error: no problems list"]
        counts = {}
        for x in probs + (["out-refused: the record's output exists"] if rc == 2 else []):
            k = _problem_class(x)
            counts[k] = counts.get(k, 0) + 1
        ok = rc == 0 and rec.get("pass") is True and not counts
        n = sum(counts.values()) if counts or ok else 1
        if not ok and not counts:
            counts = {"internal-error": 1}
        parts = [f"[{tag}] reads-check: pass={'true' if ok else 'false'} problems={n} classes"]
        parts += [f"{k}={counts[k]}" for k in sorted(counts)]
        for k in ("n_unlisted", "failed_outside"):
            v = rec.get(k)
            if type(v) is int and v >= 0:
                parts.append(f"{k}={v}")
        return " ".join(parts)
    except Exception:                                       # the line itself must never be what fails
        return f"[{tag}] reads-check: pass=false problems=1 classes internal-error=1"


def cmd_exe(a):
    try:
        probs = exe_problems(a.path or [], json.load(open(a.manifest))["members"], ld_library_path=a.ld_library_path,
                             compat=compat_pins(a.compat_pins) if a.compat_pins else None)
        probs += system_tool_problems(a.system_path or [])
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    if not a.path:
        probs.append("exe-none: no program given")
    return _out({"check": "exe", "pass": not probs, "paths": a.path or [], "ld_library_path": a.ld_library_path,
                 "system_paths": a.system_path or [], "problems": probs})


def cmd_revision(a):
    """Each --repo's revision and root hash (larsoft first: its values are the record's own; minerva's, for the
    compat shim's libraries, under repos)."""
    repos, probs = {}, []
    for repo in a.repo:
        try:
            r = {k: os.getxattr(repo, "user." + k).decode() for k in ("revision", "root_hash")}
            probs += [f"revision-empty: {k}" + ("" if repo == a.repo[0] else f" ({repo})") for k, v in r.items()
                      if not v.strip()]
        except (OSError, AttributeError) as e:
            r = {}
            probs.append(f"revision-unreadable: {type(e).__name__}" + ("" if repo == a.repo[0] else f" ({repo})"))
        except Exception as e:
            r = {}
            probs.append(f"internal-error: {type(e).__name__}")
        repos[repo] = r
    return _out(dict(repos[a.repo[0]], check="revision", repo=a.repo[0], repos=repos, problems=probs,
                     **{"pass": not probs}))


def revision_problems(start, end, records, repo=CVMFS_REPO, sha=None):
    """[problems]: the CVMFS revision and root hash at the run's end equal its start's; if not, every CVMFS file the
    run read (each trace-check record's gated files, ROOT configs, libraries and programs) re-hashes to its pin now."""
    sha = sha or sha_path
    probs = [f"revision-empty: {w} {k}" for w, r in (("start", start), ("end", end)) for k in ("revision", "root_hash")
             if not str(r.get(k) or "").strip()]
    if probs or all(start[k] == end[k] for k in ("revision", "root_hash")):
        return probs
    files = []
    for r in records:
        files += [(os.path.realpath(x["path"]), x.get("sha256"), x.get("match") is True) for x in r.get("gated") or []]
        files += [(x["real"], x.get("sha256"), x.get("sha256") is not None)
                  for k in ("root_config", "libraries", "execs") for x in r.get(k) or []]
    files = [f for f in files if _under(os.path.normpath(f[0]), repo)]
    if not files:
        return ["revision-unverified: the revision changed and no CVMFS file the run read is recorded"]
    for path, want, ok in sorted(set(files)):
        try:
            got = sha(path)
        except (OSError, Fail):
            got = None
        if not ok or got != want:
            probs.append(f"revision-rehash: {path} no longer matches its pin")
    return probs


def pin_hash(manifest, products, pins, sha=None):
    """{files, links, hashes, problems}: every regular file of the genie manifest under products (CVMFS's products
    directory) and every extra pin (path -> sha256) re-hashed now, and each manifest link's target read; all must
    equal the pins (the director's Q1, 2026-11-25: at the run's start and its end)."""
    sha = sha or sha_path
    hashes, probs, links = {}, [], 0
    want = {os.path.join(products, rel): (v.get("type"), v.get("sha256") or v.get("target")) for rel, v in manifest.items()}
    want.update({os.path.normpath(k): ("file", v) for k, v in pins.items()})
    for path, (typ, pin) in sorted(want.items()):
        if typ == "symlink":
            links += 1
            try:
                ok = os.readlink(path) == pin
            except OSError:
                ok = False
            if not ok:
                probs.append(f"pin-link: {path} does not point where the manifest says")
            continue
        if typ != "file":
            continue
        try:
            got = sha(path)
        except (OSError, Fail):
            got = None
        hashes[path] = got
        if got != pin:
            probs.append(f"pin-mismatch: {path} does not match its pin")
    return {"check": "pin-hash", "files": len(hashes), "links": links, "hashes": hashes, "problems": probs,
            "pass": bool(hashes) and not probs}


def cmd_pin_hash(a):
    try:
        rec = pin_hash(json.load(open(a.manifest))["members"], a.products, _kv(a.pin or []))
    except Exception as e:
        rec = {"check": "pin-hash", "pass": False, "problems": [f"internal-error: {type(e).__name__}"]}
    _out(rec)
    return 0 if rec["pass"] else 1


def cmd_revision_compare(a):
    try:
        start, end = json.load(open(a.start)), json.load(open(a.end))
        recs = [json.load(open(x)) for x in a.trace_check or []]
        probs = revision_problems(start, end, recs)
        rec = {"start": {k: start.get(k) for k in ("revision", "root_hash")},
               "end": {k: end.get(k) for k in ("revision", "root_hash")}}
        rec["changed"] = rec["start"] != rec["end"]
        rec["repos"] = {}
        for repo in a.repo or []:                     # each further repository, as larsoft's own (minerva's shim libs)
            s, e = ((x.get("repos") or {}).get(repo) for x in (start, end))
            if not (isinstance(s, dict) and isinstance(e, dict)):
                probs.append(f"revision-repo-missing: {repo} is not in both the start and the end record")
                continue
            probs += [f"{p} ({repo})" for p in revision_problems(s, e, recs, repo=repo)]
            rec["repos"][repo] = {"start": s, "end": e, "changed": s != e}
    except Exception as e:
        rec, probs = {}, [f"internal-error: {type(e).__name__}"]
    return _out(dict(rec, check="revision-compare", problems=probs, **{"pass": not probs}))


def cmd_reduce(a):
    try:
        probs = reduce_problems(a.source, a.reduced, argv_pairs(open(a.script).read()))
    except Fail as e:
        probs = [str(e)]
    except OSError as e:
        probs = [f"reduce-unreadable: {e.strerror}"]
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    return _out({"check": "reduce", "pass": not probs, "problems": probs})


def cmd_messenger(a):
    try:
        if os.path.lexists(a.out):
            raise Fail(f"messenger-exists: {a.out} already exists")
        fd = _open(a.laconic)
        try:
            data = b"".join(iter(lambda: os.read(fd, 1 << 20), b""))
        finally:
            os.close(fd)
        out = messenger(data)
        with open(a.out, "xb") as f:
            f.write(out)
        probs = []
    except Fail as e:
        probs = [str(e)]
    except OSError as e:
        probs = [f"messenger-io: {e.strerror}"]
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    return _out({"check": "messenger", "pass": not probs, "sha256": None if probs else MESSENGER_SHA256,
                 "problems": probs})


def cmd_coverage(a):
    h = size = err = None
    try:
        sc = coverage_scan(a.log, *coverage_inputs(a.script, a.reduced))
        probs, h, size = sc.probs, sc.h.hexdigest(), sc.size
        err = stderr_summary(a.err)
    except Fail as e:
        probs = [str(e)]
    except OSError as e:
        probs = [f"coverage-unreadable: {os.path.basename(e.filename or '')} {e.strerror}"]
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    return _out({"check": "coverage", "pass": not probs, "log_sha256": h, "log_size": size, "err": err,
                 "problems": probs})


def cmd_coverage_keep(a):
    """D3′(ii)'s retention (DESIGN-D3PRIME-II.md §4): from a coverage run's gevgen.log, written once to --out (O_EXCL,
    0600), the recognized records (their type, priority, stream, function, line and text); every GEVGDriver and
    XSecSplLst record that no type reads, whole, as type "unrecognized" (round 12, after B3 run 6: so a STOP on one
    carries its bytes); a marker's lines from any other record; counts, by stream and priority, of every record of no
    recognized type except those kept for a marker; the raw log's sha256 and size; and the scan's problems. No other
    text is kept. Round 13: a record whose text holds an absolute path (ABS_PATH) that is not --reduced itself, or any
    absolute path without --reduced, is not written; keeping stops there, the problems name its stream, priority and
    line but not the path, and the command fails (1)."""
    try:
        fd = os.open(a.out, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    except OSError as e:
        return _out({"check": "coverage-keep", "pass": False, "problems": [f"keep-exists: {e.strerror}"]})
    probs, sc = [], None
    with os.fdopen(fd, "w") as f:
        f.write('{"check": "coverage-keep", "records": [')
        n, stopped = [0], []

        def keep(r):
            if stopped:
                return
            if any(q != a.reduced for x in r["x"] for q in ABS_PATH.findall(x)):
                stopped.append(f"keep-path: an absolute path that is not the run's reduced spline ({r['s']} {r['p']}, "
                               f"line {r['l']}); nothing from it on was kept")
                return
            f.write((", " if n[0] else "") + json.dumps(r, sort_keys=True))
            n[0] += 1
        inputs, why = (set(), set(), None), None             # without its inputs the scan still recognizes records
        if a.script and a.reduced:
            try:
                inputs = coverage_inputs(a.script, a.reduced)
            except (Fail, OSError) as e:
                why = str(e) if isinstance(e, Fail) else f"keep-inputs: {e.strerror}"
        try:
            sc = coverage_scan(a.log, *inputs, keep=keep)
        except (Fail, OSError) as e:
            probs = [str(e) if isinstance(e, Fail) else f"keep-unreadable: {e.strerror}"]
        except Exception as e:
            probs = [f"internal-error: {type(e).__name__}"]
        found = (sc.probs if inputs[2] else [why or "keep-inputs: no --script and --reduced"]) if sc else probs
        found = found + stopped
        try:
            err = stderr_summary(a.err) if a.err else None
        except OSError as e:
            err = {"error": e.strerror}
        tail = {"n_records": n[0], "other": sc.other if sc else {}, "log_sha256": sc.h.hexdigest() if sc else None,
                "log_size": sc.size if sc else None, "err": err, "problems": found}
        f.write("], " + json.dumps(tail, sort_keys=True)[1:])
    print(json.dumps({"check": "coverage-keep", "pass": sc is not None and not stopped, "out": a.out,
                      "n_records": n[0], "problems": probs + stopped}))
    return 0 if sc is not None and not stopped else 1


def cmd_argv(a):
    try:
        probs = argv_problems(open(a.script).read())
    except Exception as e:
        probs = [f"internal-error: {type(e).__name__}"]
    return _out({"check": "argv", "pass": not probs, "problems": probs})


SLOT2_SPLINE = ("/cvmfs/larsoft.opensciencegrid.org/products/genie_xsec/v3_04_00/NULL/G1802a00000-k250-e1000/data/"
                "gxspl-NUsmall.xml")
GENIE_LIB = f"{GENIE_ROOT}/{PROF}/lib"


def shape_checks(fd, members, mcheck, tcheck, traces, slot2, fd_dir=FD_DIR, genie_lib=GENIE_LIB):
    """{name: bool}, {name: reason}: the real-shape checks the director added to slot 1's replay."""
    c, why = {}, {}
    no_container = bool(members) and all(k.startswith("genie_xsec/") for k in members)
    c["real_members_listing"] = (no_container and mcheck.get("pass") is True
                                 and mcheck.get("n_pinned") == len(members))
    if fd_dir != "/proc/self/fd":
        c["proc_fd_magic_link"], why["proc_fd_magic_link"] = False, "untested-host: no /proc/self/fd"
    else:
        try:
            os.close(os.open(f"{fd_dir}/{fd}", os.O_RDONLY | O_NOFOLLOW))
            eloop = False
        except OSError as e:
            eloop = e.errno == 40           # ELOOP on Linux
        c["proc_fd_magic_link"] = eloop and tcheck.get("pass") is True and tcheck.get("fd") == fd
    gev = [t for t in traces if t.get("role") == "gevgen"]
    c["directory_open_recorded"] = (bool(traces) and all(t.get("pass") is True for t in traces) and len(gev) == 1
                                    and any(d.get("path") == genie_lib and d.get("initial") is True
                                            for d in gev[0].get("directories", [])))
    g = [x for x in slot2.get("gated", []) if x.get("path") == SLOT2_SPLINE]
    c["slot2_reduce_real_path"] = (slot2.get("pass") is True and slot2.get("spline") == SLOT2_SPLINE
                                   and slot2.get("initial_opened_spline") is True and len(g) == 1
                                   and g[0].get("pinned_by") == PIN_EXACT and g[0].get("match") is True)
    for k, v in c.items():
        if not v and k not in why:
            why[k] = f"shape-{k.replace('_', '-')}: failed"
    return c, why


def submounts(mountinfo_text, roots):
    """The mount points (mountinfo's fifth field, octal-escaped) that lie strictly inside a root."""
    points = [_unescape(ln.split()[4]) for ln in mountinfo_text.splitlines() if len(ln.split()) > 4]
    return sorted({p for p in points for r in roots if p != r and _under(p, r)})


def host_checks(fd, tmp, roots, mountinfo_text=None, fd_dir=FD_DIR, run=subprocess.run):
    """{name: bool}, {name: reason}: the three checks this laptop cannot run, recorded on the node before slot 2.
    st_dev_final_dir: a walk from / into proc (another mount) refuses at the final directory (a positive control);
    no_submounts: no mount point lies inside a walked root (from /proc/self/mountinfo);
    result_anchor_real_strace: the pinned strace's own line for a path holding ') = -1' parses to that path, read."""
    c, why = {}, {}
    if not os.path.isdir("/proc/self"):
        return {k: False for k in ("st_dev_final_dir", "no_submounts", "result_anchor_real_strace")}, {
            k: "untested-host: no /proc" for k in ("st_dev_final_dir", "no_submounts", "result_anchor_real_strace")}
    # the members walker itself, from / onto /proc (another mount): it must refuse
    c["st_dev_final_dir"] = any(p.startswith("members-device:") for p in device_walk_problems("/", only={"proc"}))
    text = mountinfo_text if mountinfo_text is not None else open("/proc/self/mountinfo").read()
    inside = submounts(text, roots)
    c["no_submounts"] = not inside
    if inside:
        why["no_submounts"] = f"host-submount: mount points inside the walked roots: {inside}"
    name = os.path.join(tmp, "pg) = -1 ENOENT.xml")
    with open(name, "w") as f:
        f.write("x")
    out = os.path.join(tmp, "anchor.trace")
    p = run([f"{fd_dir}/{fd}", "-f", "-q", "-e", TRACE_SET, "-o", out, "/bin/cat", name], pass_fds=(fd,),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    ev, pp = parse_trace(open(out).read() if os.path.exists(out) else "")
    hit = [e for e in ev if e["call"].startswith("open") and e["path"] == name]
    c["result_anchor_real_strace"] = p.returncode == 0 and not pp and len(hit) == 1 and hit[0]["ok"]
    for k, v in c.items():
        if not v and k not in why:
            why[k] = f"host-{k.replace('_', '-')}: failed"
    return c, why


def survivor_scan(w, sid, skip, proc="/proc", run=subprocess.run):
    """(own, foreign): the live pids (zombies aside, and skip, this scan and its parent) in the generation's session
    sid, and those outside it whose cwd lies under w. GNU timeout puts each task in a process group of its own, but a
    setsid session survives it and any reparenting. A process list that cannot be read is a Fail."""
    skip = set(skip) | {os.getpid(), os.getppid()}
    w = os.path.realpath(w)                  # the kernel reports cwds by their real path
    if os.path.isdir(os.path.join(proc, "self")):
        try:
            pids = [int(d) for d in os.listdir(proc) if d.isdigit()]
        except OSError as e:
            raise Fail(f"survivors-unlisted: {proc} cannot be listed ({e.strerror})")

        def state(p):
            try:
                with open(os.path.join(proc, str(p), "stat"), "rb") as f:   # the name is raw bytes: parse after it
                    return f.read().rsplit(b")", 1)[1].split()[0].decode("ascii", "replace")
            except (OSError, IndexError):
                return None

        def cwd(p):
            try:
                return os.readlink(os.path.join(proc, str(p), "cwd"))
            except OSError:
                return None
    else:                                    # macOS, for the tests: ps for the states, lsof for the cwds
        r = run(["ps", "-A", "-o", "pid=,stat="], capture_output=True, text=True)
        if r.returncode != 0:
            raise Fail("survivors-unlisted: ps failed")
        st = {int(a): b for a, b in (ln.split()[:2] for ln in r.stdout.splitlines() if len(ln.split()) >= 2)}
        pids, state = list(st), st.get
        r = run(["lsof", "-d", "cwd", "-Fpn"], capture_output=True, text=True)
        cw, cur = {}, None
        for ln in r.stdout.splitlines():
            if ln.startswith("p"):
                cur = int(ln[1:])
            elif ln.startswith("n") and cur is not None:
                cw[cur] = ln[1:]
        cwd = cw.get
    own, foreign = [], []
    for p in sorted(pids):
        st = state(p)
        if p in skip or (st or "").startswith("Z"):        # unreadable: getsid says whether it is still there
            continue
        try:
            s = os.getsid(p)
        except ProcessLookupError:
            continue
        except PermissionError:
            s = None
        c = cwd(p)
        if sid and s == sid:
            own.append(p)
        elif c and (os.path.normpath(c) == w or os.path.normpath(c).startswith(w + "/")):
            foreign.append(p)
    return own, foreign


def drain(w, sid, skip, seconds=30.0, scan=survivor_scan, kill=os.kill, clock=None, sleep=None):
    """({own, foreign, polls, left, quiet}, rc): every survivor in the generation's session is KILLed, again at each
    poll, until two scans in a row find none (quiet) or `seconds` (monotonic) have passed; a process outside it with
    a cwd in W is reported, not killed. rc: 0 quiet, 1 not quiet by the deadline, 3 quiet with a foreign process in
    W; a list that cannot be read raises Fail."""
    import signal
    import time
    clock, sleep = clock or time.monotonic, sleep or time.sleep
    own, foreign = scan(w, sid, skip)
    rec = {"own": len(own), "foreign": len(foreign), "polls": 0, "left": 0, "quiet": False}
    end, empties = clock() + seconds, 0
    while True:
        empties = 0 if own else empties + 1
        for q in own:
            try:
                kill(q, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if empties >= 2 or clock() >= end:       # quiet: two scans in a row, 0.5 s apart, found none
            break
        sleep(0.5)
        rec["polls"] += 1
        own, more = scan(w, sid, skip)
        rec["foreign"] = max(rec["foreign"], len(more))
    rec["left"], rec["quiet"] = len(own), empties >= 2
    return rec, (1 if not rec["quiet"] else 3 if rec["foreign"] else 0)


def cmd_drain(a):
    try:
        rec, rc = drain(a.w, a.sid, [int(x) for x in (a.skip or "").split()], a.seconds)
    except Fail as e:
        rec, rc = {"problems": [str(e)]}, 2
    _out(dict(rec, check="drain", **{"pass": rc == 0}))
    return rc


def node_record(mounts_text=None, environ=None, proc="/proc"):
    """{...}: C3's boundary, recorded and never a gate (the director: other users are excluded by the exclusive
    allocation; same-account processes are out of scope): /proc's mount options and hidepid, whether this runs in a
    Slurm job, its CPUs against the node's, and how many processes of other human users (uid >= 1000) are visible."""
    env = os.environ if environ is None else environ
    rec = {"check": "node", "pass": True}
    try:
        text = mounts_text if mounts_text is not None else open(os.path.join(proc, "self/mounts")).read()
    except OSError:
        return dict(rec, untested="untested-host: no /proc")
    opts = [ln.split()[3] for ln in text.splitlines() if len(ln.split()) > 3 and ln.split()[1] == "/proc"]
    rec["proc_options"] = opts[-1] if opts else None
    rec["hidepid"] = next((o.split("=", 1)[1] for o in (opts[-1].split(",") if opts else []) if o.startswith("hidepid=")), "0")
    try:
        rec["core_pattern"] = open(os.path.join(proc, "sys/kernel/core_pattern")).read().strip()
    except OSError:
        rec["core_pattern"] = None
    import resource
    rec["core_limit"] = list(resource.getrlimit(resource.RLIMIT_CORE))       # the job's: pg_generate sets 0 first
    rec["slurm_job"] = bool(env.get("SLURM_JOB_ID"))
    rec["cpus_on_node"], rec["cpu_count"] = env.get("SLURM_CPUS_ON_NODE"), os.cpu_count()
    rec["all_cpus_allocated"] = rec["cpus_on_node"] == str(rec["cpu_count"])
    me, n = os.getuid(), 0
    for d in os.listdir(proc):
        if not d.isdigit():
            continue
        try:
            uid = next(int(ln.split()[1]) for ln in open(os.path.join(proc, d, "status")) if ln.startswith("Uid:"))
        except (OSError, StopIteration, ValueError):
            continue
        n += uid != me and uid >= 1000
    rec["other_user_processes"] = n
    return rec


def cmd_node(a):
    try:
        rec = node_record()
    except Exception as e:
        rec = {"check": "node", "pass": True, "error": f"internal-error: {type(e).__name__}"}
    print(json.dumps(rec, sort_keys=True))
    return 0


def cmd_host(a):
    try:
        c, why = host_checks(a.fd, a.tmp, [os.path.normpath(r) for r in a.root])
        probs = sorted(why.values())
    except Exception as e:
        c, probs = {}, [f"internal-error: {type(e).__name__}"]
    return _out({"check": "host", "checks": c, "pass": bool(c) and all(c.values()) and not probs, "problems": probs})


def cmd_shape(a):
    try:
        load = lambda f: json.load(open(f))
        c, why = shape_checks(a.fd, load(a.members)["members"], load(a.members_check), load(a.tool_check),
                              [load(t) for t in a.traces], load(a.slot2_reduce))
        probs = sorted(why.values())
    except Exception as e:
        c, probs = {}, [f"internal-error: {type(e).__name__}"]
    return _out({"check": "shape", "checks": c, "pass": bool(c) and all(c.values()) and not probs, "problems": probs})


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("members-check")
    m.add_argument("--root", required=True)
    m.add_argument("--members", required=True)
    t = sub.add_parser("tool-check")
    g = t.add_mutually_exclusive_group(required=True)
    g.add_argument("--fd", type=int)
    g.add_argument("--path")
    t.add_argument("--sha256", required=True)
    t.add_argument("--self-test", action="store_true")
    r = sub.add_parser("trace-check")
    for k in ("trace", "tune", "spline", "spline-sha256", "cwd", "record", "manifest", "private-members", "w-root",
              "out"):
        r.add_argument("--" + k, required=True)
    r.add_argument("--role", required=True, choices=("reduce", "graphs", "gevgen", "gntpc", "coverage"))
    r.add_argument("--rc", type=int, required=True)
    r.add_argument("--pin", action="append")
    r.add_argument("--w-pin", action="append")
    r.add_argument("--system-pin", action="append")
    r.add_argument("--gxmlpath")
    r.add_argument("--xsec-data")
    r.add_argument("--messenger")
    r.add_argument("--output", action="append")
    r.add_argument("--ghep-from-trace")
    r.add_argument("--compat-pins")
    rd = sub.add_parser("reads-check")
    for k in ("trace", "reads", "w-root", "cwd", "out"):
        rd.add_argument("--" + k, required=True)
    rd.add_argument("--rc", type=int, required=True)
    rd.add_argument("--code-root")                  # round 17: the deploy the run verified (both drivers pass "$D")
    rd.add_argument("--tag", choices=READS_SUMMARY_TAGS, default="pg")   # round 18: the summary line's driver tag
    e = sub.add_parser("exe-check")
    e.add_argument("--manifest", required=True)
    e.add_argument("--path", action="append")
    e.add_argument("--ld-library-path")
    e.add_argument("--system-path", action="append")
    e.add_argument("--compat-pins")
    s = sub.add_parser("shape-check")
    s.add_argument("--fd", type=int, required=True)
    for k in ("members", "members-check", "tool-check", "slot2-reduce"):
        s.add_argument("--" + k, required=True)
    s.add_argument("--traces", nargs="+", required=True)
    v = sub.add_parser("revision")
    v.add_argument("--repo", action="append", required=True)
    d = sub.add_parser("reduce-check")
    for k in ("source", "reduced", "script"):
        d.add_argument("--" + k, required=True)
    g2 = sub.add_parser("messenger")
    g2.add_argument("--laconic", required=True)
    g2.add_argument("--out", required=True)
    c = sub.add_parser("coverage-log")
    for k in ("log", "err", "script", "reduced"):
        c.add_argument("--" + k, required=True)
    ck = sub.add_parser("coverage-keep")
    for k in ("log", "out"):
        ck.add_argument("--" + k, required=True)
    for k in ("err", "script", "reduced"):                       # for the scan's problems; records are recognized without
        ck.add_argument("--" + k)
    sub.add_parser("node-record")
    dr = sub.add_parser("drain")
    dr.add_argument("--w", required=True)
    dr.add_argument("--sid", type=int, default=0)
    dr.add_argument("--skip", default="")
    dr.add_argument("--seconds", type=float, default=30.0)
    ph = sub.add_parser("pin-hash")
    ph.add_argument("--manifest", required=True)
    ph.add_argument("--products", required=True)
    ph.add_argument("--pin", action="append")
    rv = sub.add_parser("revision-compare")
    rv.add_argument("--start", required=True)
    rv.add_argument("--end", required=True)
    rv.add_argument("--trace-check", action="append")
    rv.add_argument("--repo", action="append")
    w = sub.add_parser("argv-check")
    w.add_argument("--script", required=True)
    h = sub.add_parser("host-check")
    h.add_argument("--fd", type=int, required=True)
    h.add_argument("--tmp", required=True)
    h.add_argument("--root", action="append", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "tool-check" and a.fd is not None and a.fd < 3:
        ap.error("--fd must be 3 or more")
    return {"members-check": cmd_members, "tool-check": cmd_tool, "trace-check": cmd_trace, "exe-check": cmd_exe,
            "shape-check": cmd_shape, "revision": cmd_revision, "reduce-check": cmd_reduce,
            "messenger": cmd_messenger, "coverage-log": cmd_coverage, "coverage-keep": cmd_coverage_keep,
            "argv-check": cmd_argv,
            "host-check": cmd_host, "revision-compare": cmd_revision_compare, "node-record": cmd_node,
            "pin-hash": cmd_pin_hash, "drain": cmd_drain, "reads-check": cmd_reads}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
