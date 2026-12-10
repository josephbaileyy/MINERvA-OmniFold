#!/usr/bin/env python3
"""EAVAIL139 binding 2: the in-job driver (one compute job on /pscratch, in a fresh namespace).

Usage: eavail139_b2_job.py CONFIG          (CONFIG is the deploy's config; the job script checks its sha256 first)

It runs the config's steps in order (EAVAIL139-BINDING-2.md section 4), after binding 1's in-job PRE-FLIGHT (P1-P8,
carried over), and stops fail-closed after any step that is not clean. Step kinds:

  tool    one invocation of a JSON-contract tool (eavail139_patch.py npz/check, eavail139_cexact.py). Binding 1's
          STOP rules carry over: non-zero exit, any [ATIME] line, stdout one JSON object whose atime_changed is a list
          equal to the receipt's, the receipt checks, the printed digest equal to the receipt's. A moved atime is a
          STOP unless the read is EXEMPT: the step lists it in exempt_root_inputs (only a verified CFS omnifile, for
          the npz patch), through the configured root_opener, every GUARDED field unchanged.
  verify  binding 2 AMENDMENT 1 (in place; cov2d, 2026-12-09): the sha check of one CFS omnifile WHERE IT IS, with
          no copy. The source is opened by its literal path (O_RDONLY|O_NOFOLLOW; no listing, glob or walk anywhere)
          and hashed; its sha256 must be the configured one (SHA256SUMS.active.src). Its identity (ino, dev, size,
          mtime, ctime) must not change during the read, and every later read of that path (the patch, C-EXACT) must
          be of that same identity. Its atime is recorded, not gated (the file is unprotected).
  consume binding 2 AMENDMENT 1: one ENSEMBLE section 8 dump (lat_E.npz or lat_E_bkg.npz), opened by its literal path
          in the configured section 8 dump directory, copied O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW into NS/out and
          hashed in the same pass; the copy is read back, and the sha256 must be the one section 8's committed record
          measured. The source's identity must not change during the copy.
  cnull   C-NULL (R1): sha256 of the named npz equals the configured reference (s3-latunfold-tasks.tsv). A miss is a
          STOP; on the pilot it is the R2 STOP (report before any further work).
  bkgrec  R1's bkg record: the per-array sha256 of the named bkg npz (allow_pickle=False), written as JSON.

No step reads a protected path (AMENDMENT 1): the pre-flight refuses any step whose paths are related to one.

AMENDMENT 2 (the director, 2026-12-10, after pilot job 62948219 stopped in C-EXACT on a missing uproot): a tool step
may name its own interpreter ("python" with its "python_env_prefix"; C-EXACT runs under omnifold_py310, the driver
stays on root_6_28). Such a step runs without the driver's PYTHONPATH, its env's conda-meta names join P10's env sha,
and its python's realpath must sit inside its prefix. Every tool step lists the modules its tool imports
("probe_imports"); pre-flight P11 runs each interpreter on the compute node, before step 1, importing that list and
printing its versions and realpath. An import that fails, a realpath that is not the configured python's, or a
missing record refuses the job (exit 10) in seconds; the records go to preflight.json "tool_pythons".

Every STOP line is printed as "[STOP] ..." on stdout and written to NS/out/STOP.txt. A clean run prints one
"RESULT ok" line and writes SHA256SUMS of NS/out.

Config schema eavail139-b2/1. Exit codes: 0 every step clean; 10 pre-flight refused; 11 a STOP after a step; 15 exit
5 (STOP-COV2D); 13 an OSError exit (namespace listed); 2 usage or config.
"""
import hashlib
import json
import re
import os
import platform
import socket
import stat as stat_mod
import subprocess
import sys
import time

OK, USAGE, PREFLIGHT, STOP, OSERR, COV2D = 0, 2, 10, 11, 13, 15
GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")
INPUT_GUARDED = ("mtime_ns", "size", "ino", "dev")
KINDS = ("tool", "verify", "consume", "cnull", "bkgrec")
HEX = set("0123456789abcdef")


class Refused(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def is_sha(x):
    return isinstance(x, str) and len(x) == 64 and set(x) <= HEX


def sha256_ident(path, code=STOP):
    """The sha256 of one O_NOFOLLOW fd and that fd's fstat, so a caller can tie the digest to an identity"""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        if not stat_mod.S_ISREG(st.st_mode):
            raise Refused(code, f"{path}: not a regular file")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                break
            h.update(b)
        if ident(os.fstat(fd)) != ident(st):                   # read b2-a1-r2: no write during the hash
            raise Refused(code, f"{path}: changed while it was hashed")
        return h.hexdigest(), st
    finally:
        os.close(fd)


def sha256_nofollow(path, code=STOP):
    return sha256_ident(path, code)[0]


def write_new(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def lstat_row(p):
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        return {"path": p, "exists": False}
    kind = ("link" if stat_mod.S_ISLNK(st.st_mode) else "dir" if stat_mod.S_ISDIR(st.st_mode)
            else "file" if stat_mod.S_ISREG(st.st_mode) else "other")
    return {"path": p, "exists": True, "type": kind, "dev": st.st_dev, "ino": st.st_ino, "size": st.st_size,
            "mtime_ns": st.st_mtime_ns, "atime_ns": st.st_atime_ns, "ctime_ns": st.st_ctime_ns, "nlink": st.st_nlink}


def canonical(p, what):
    if not isinstance(p, str) or not os.path.isabs(p):
        raise Refused(PREFLIGHT, f"P2 {what} {p!r}: not an absolute path")
    if "//" in p:
        raise Refused(PREFLIGHT, f"P2 {what} {p}: contains '//'")
    if os.path.realpath(p) != p:
        raise Refused(PREFLIGHT, f"P2 {what} {p}: is not its realpath ({os.path.realpath(p)})")


def under(p, d):
    return p.startswith(d.rstrip("/") + "/")


def related(p, q):
    """p equals q, is under q, or contains q."""
    return p == q or under(p, q) or under(q, p)


def path_forms(w, cwd=None):
    """B1 (read b2-a1-r1): the lexical and resolved forms of a path word; a relative word resolves against cwd (a tool
    step's tool_cwd), else against the driver's own working directory, where an open of it would land."""
    if not isinstance(w, str) or not w:
        return []
    if not os.path.isabs(w):
        if not (isinstance(cwd, str) and os.path.isabs(cwd)):
            cwd = os.getcwd()
        w = os.path.join(cwd, w)
    n = re.sub(r"/+", "/", os.path.normpath(w))               # posix normpath keeps a leading '//'
    return sorted({os.path.normpath(w), n, os.path.realpath(w), os.path.realpath(n)})


def url_paths(w):
    """the path of every scheme://authority/path inside a word, its query and fragment cut off"""
    out = []
    for m in re.finditer(r"[A-Za-z][A-Za-z0-9+.-]*://[^/]*(/[^?#]*)", w):
        out.append(m.group(1))
    return out


def strings_in(x):
    """every string in a config value, dict keys included"""
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            yield from strings_in(k)
            yield from strings_in(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from strings_in(v)


def protected_hits(cfg, words, cwd=None):
    """B1: the words (whole, the part after a first '=', or each ':'-separated part) that equal, lie under or contain
    a protected path, lexically or resolved"""
    prot = sorted({f for q in cfg["protected"] for f in path_forms(q)})
    hits = set()
    for w in words:
        if not isinstance(w, str):
            continue
        parts = {w} | ({w.split("=", 1)[1]} if "=" in w else set()) | set(w.split(":"))
        parts |= set(url_paths(w))                             # read b2-a1-r2: root://h//a/./b?q is the path /a/b
        parts |= {x.split("?", 1)[0].split("#", 1)[0] for x in parts}
        if any(related(f, q) for x in parts for f in path_forms(x, cwd) for q in prot) or embeds(w, prot) or \
                globbed(w):
            hits.add(w)
    return sorted(hits)


NAME_CHARS = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._+~-")


def embeds(w, prot):
    """cov2d's fence review (2026-12-09): a protected path anywhere inside a word ('--in=Q,/x', '-IQ', 'root://h/Q',
    'Q?query', 'Q#member', 'Q)') is a hit unless the next character continues a file name (so 'Q.bak' is another file)"""
    for q in prot:
        j = w.find(q)
        while j >= 0:
            k = j + len(q)
            if k == len(w) or w[k] not in NAME_CHARS:
                return True
            j = w.find(q, j + 1)
    return False


def globbed(w):
    """cov2d's re-check (2026-12-09): a word holding a glob character could match a protected path without containing
    it (TChain::Add, glob), so binding 2 refuses every such word, with or without a '/': a bare '*' expands to the
    tool_cwd entries, and an entry can be a symlink into a protected directory, which no realpath sees before the
    expansion. A '?' is allowed only as a URL query, after '://' and after the path, which embeds() has already
    checked"""
    if "*" in w or "[" in w:
        return True
    if "?" in w:
        return not ("://" in w and w.index("?") > w.index("://") + 3 and not any(c in w.split("?", 1)[0] for c in "*["))
    return False


def preflight(cfg, env, host):
    rows = []
    if not env.get("SLURM_JOB_ID"):                           # P5 first: no config word is resolved off compute
        raise Refused(PREFLIGHT, "P5 not inside a Slurm job (SLURM_JOB_ID unset)")
    if not host.startswith(cfg["compute_host_prefix"]):
        raise Refused(PREFLIGHT, f"P5 host {host!r} is not a compute node ({cfg['compute_host_prefix']}*)")
    # read b2-a1-r2 (B1 PARTLY): every config string outside the steps (python, env_prefix, the protected-list file,
    # code keys, env values, ...) is scanned before ANY of them is resolved, hashed or read
    # (pscratch_root is an ancestor of protected pscratch paths by design: it is only ever compared lexically, never
    # resolved, opened or listed, so it is the one key left out)
    bad = protected_hits(cfg, list(strings_in({k: v for k, v in cfg.items()
                                               if k not in ("protected", "steps", "pscratch_root")})))
    if bad:
        raise Refused(PREFLIGHT, f"P3 config {bad} related to a protected path (or a path glob); binding 2 reads none")
    if platform.python_version() != cfg["python_version"]:
        raise Refused(PREFLIGHT, f"P8 python {platform.python_version()} is not {cfg['python_version']}")
    if os.path.realpath(sys.executable) != os.path.realpath(cfg["python"]):
        raise Refused(PREFLIGHT, f"P8 the driver runs under {sys.executable}, not {cfg['python']}")
    ns, out = cfg["ns"], cfg["out"]
    for p in cfg["protected"]:
        try:
            r = lstat_row(p)
        except OSError as e:
            raise Refused(PREFLIGHT, f"P1 protected {p}: lstat failed ({e})") from None
        if r.get("type") == "link":
            raise Refused(PREFLIGHT, f"P1 protected {p} is a symlink")
        rows.append(r)
        if related(ns, p):                                     # cov2d condition 2: unrelated to the 36
            raise Refused(PREFLIGHT, f"P4 the namespace {ns} is related to the protected path {p}")
        if r.get("type") == "file" and under(ns, os.path.dirname(p)):
            raise Refused(PREFLIGHT, f"P7 the namespace {ns} is under the directory that holds the listed file {p}")
    pl = cfg["protected_list_file"]
    canonical(pl, "protected-list file")
    if sha256_nofollow(pl, PREFLIGHT) != cfg["protected_list_sha256"]:
        raise Refused(PREFLIGHT, f"P6 {pl} is not at its configured sha256")
    with open(pl) as f:
        listed = [x.split("#", 1)[0].strip() for x in f]
        listed = [x for x in listed if x]
    if listed != cfg["protected"]:
        raise Refused(PREFLIGHT, "P6 the protected-list file does not name exactly the configured paths")
    for p, want in sorted(cfg["code"].items()):
        canonical(p, "code file")
        st = os.lstat(p)
        if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(PREFLIGHT, f"P3 code file {p}: not a regular file with one link")
        if sha256_nofollow(p, PREFLIGHT) != want:
            raise Refused(PREFLIGHT, f"P3 code file {p}: not at its configured sha256")
    canonical(ns, "namespace")
    if not under(ns, cfg["pscratch_root"]):
        raise Refused(PREFLIGHT, f"P4 the namespace {ns} is not under {cfg['pscratch_root']}")
    if "stage_dir" in cfg:                                     # AMENDMENT 1: nothing is staged
        raise Refused(PREFLIGHT, "P4 the config names a stage_dir; binding 2 AMENDMENT 1 stages nothing")
    s8 = cfg.get("s8_dump_dir")
    if not (isinstance(s8, str) and os.path.isabs(s8) and "//" not in s8 and ".." not in s8.split("/")):
        raise Refused(PREFLIGHT, f"P2 s8_dump_dir {s8!r} is not an absolute literal path")
    if related(s8, ns) or any(related(s8, p) for p in cfg["protected"]):
        raise Refused(PREFLIGHT, f"P4 s8_dump_dir {s8} is related to the namespace or to a protected path")
    for d in (out,):
        if not under(d, ns):
            raise Refused(PREFLIGHT, f"P4 {d} is not under the namespace {ns}")
        canonical(d, "namespace dir")
        if os.listdir(d):
            raise Refused(PREFLIGHT, f"P4 {d} is not empty")
    names = [s.get("name") for s in cfg["steps"]]
    if len(set(names)) != len(names) or not all(isinstance(n, str) and n for n in names):
        # read b2-a1-r2: a reused name would overwrite an earlier step's record (a verify's identity) in `produced`
        raise Refused(PREFLIGHT, f"P2 step names {names} are not distinct non-empty strings")
    for i, s in enumerate(cfg["steps"]):
        if s.get("kind") not in KINDS:
            raise Refused(PREFLIGHT, f"P2 step {s.get('name')!r}: kind {s.get('kind')!r} is not one of {KINDS}")
        for p in s.get("inputs", []):
            canonical(p, f"{s['name']} input")
        for p in s.get("outputs", []):
            canonical(p, f"{s['name']} output")
            if not under(p, out):
                raise Refused(PREFLIGHT, f"P4 {s['name']} output {p} is not under {out}")
            if os.path.lexists(p):
                raise Refused(PREFLIGHT, f"P4 {s['name']} output {p} already exists")
        if s.get("receipt"):
            canonical(s["receipt"], f"{s['name']} receipt")
            if not under(s["receipt"], out):
                raise Refused(PREFLIGHT, f"P4 {s['name']} receipt {s['receipt']} is not under {out}")
        if s.get("protected_reads"):                           # AMENDMENT 1: zero protected reads
            raise Refused(PREFLIGHT, f"P2 {s['name']}: declares protected_reads; binding 2 has none")
        # B1 (read b2-a1-r1): every string anywhere in the step, relative words resolved against its tool_cwd
        # read b2-a1-r2 (BLOCKER): a relative word is resolved against the tool's cwd AND the driver's own, since
        # the driver opens some step fields itself (cnull, bkgrec, verify, consume)
        bad = sorted(set(protected_hits(cfg, list(strings_in(s)), s.get("tool_cwd"))) |
                     set(protected_hits(cfg, list(strings_in(s)))))
        if bad:
            raise Refused(PREFLIGHT, f"P2 {s['name']}: {bad} related to a protected path (or a path glob); binding 2 "
                                     f"reads none")
        for k in {"cnull": ("npz",), "bkgrec": ("bkg", "npz", "out_json")}.get(s["kind"], ()):
            canonical(s.get(k), f"{s['name']} {k}")          # read b2-a1-r2 (BLOCKER): driver operands are literal
        if s.get("kind") == "verify":
            # M7 (read b2-r1), in place: the source is a literal file directly in cfs_dir, the endpoint's own
            src = s.get("src")
            if not (isinstance(src, str) and os.path.isabs(src) and "//" not in src
                    and ".." not in src.split("/") and os.path.dirname(src) == cfg["cfs_dir"]):
                raise Refused(PREFLIGHT, f"P2 {s['name']}: src {src!r} is not a literal file directly in {cfg['cfs_dir']}")
            canonical(src, f"{s['name']} src")       # MAJOR 1 (read b2-a1-r1): no symlinked or '.' ancestor
            want = f"runEventLoopOmniFold_5D_MEFHC_active_{cfg.get('endpoint')}.root"
            if os.path.basename(src) != want:
                raise Refused(PREFLIGHT, f"P2 {s['name']}: src must be the endpoint's {want}")
            if s.get("outputs"):
                raise Refused(PREFLIGHT, f"P2 {s['name']}: a verify step writes nothing")
        if s.get("kind") == "consume":
            src, dst, e = s.get("src"), s.get("dst"), cfg.get("endpoint")
            names = {"npz": f"lat_{e}.npz", "bkg": f"lat_{e}_bkg.npz"}
            if s.get("role") not in names:
                raise Refused(PREFLIGHT, f"P2 {s['name']}: role {s.get('role')!r} is not npz or bkg")
            if not (isinstance(src, str) and os.path.dirname(src) == s8 and os.path.basename(src) == names[s["role"]]
                    and "//" not in src and ".." not in src.split("/")):
                raise Refused(PREFLIGHT, f"P2 {s['name']}: src {src!r} is not {s8}/{names[s['role']]}")
            canonical(src, f"{s['name']} src")       # MAJOR 1 (read b2-a1-r1): no symlinked or '.' ancestor
            if dst != os.path.join(out, names[s["role"]]) or s.get("outputs") != [dst]:
                raise Refused(PREFLIGHT, f"P2 {s['name']}: dst {dst!r} must be {out}/{names[s['role']]}, its one output")
        verified = [v.get("src") for v in cfg["steps"][:i] if v.get("kind") == "verify"]   # B2: an EARLIER verify
        for p in s.get("exempt_root_inputs", []):
            if p not in verified:
                raise Refused(PREFLIGHT, f"P2 {s['name']} exempt ROOT input {p} is not a CFS omnifile verified by an "
                                         f"earlier step")
        if s.get("exempt_root_inputs") and not s.get("receipt"):
            raise Refused(PREFLIGHT, f"P2 {s['name']}: an exempt ROOT input needs a receipt that records its read")
    return rows


def mountinfo():
    """(mount point, fstype, options) rows of /proc/self/mountinfo; [] where there is none (not Linux)"""
    try:
        text = open("/proc/self/mountinfo").read()
    except OSError:
        return []
    rows = []
    for line in text.splitlines():
        a, _, b = line.partition(" - ")
        f, g = a.split(), b.split()
        if len(f) >= 6 and len(g) >= 1:
            rows.append((f[4].replace("\\040", " "), g[0], f[5]))
    return rows


def atime_visibility(rows, t0_ns, mounts=None):
    """cov2d's re-check (ii): per protected path, its mount and whether a read during the job would move its atime:
    noatime never, nor nodiratime for a directory; strict when the options do not show relatime (Linux prints
    relatime; neither relatime nor strictatime shown means strict); relatime (CFS on dtn01 is 'gpfs ... relatime')
    only if the atime at the pre-flight was not after both mtime and ctime, or was at least 24 h before the job's
    start"""
    mounts = mountinfo() if mounts is None else mounts
    out = {}
    for r in rows:
        p = r["path"]
        m = max((x for x in mounts if p == x[0] or p.startswith(x[0].rstrip("/") + "/")), key=lambda x: len(x[0]),
                default=None)
        v = {"mount": m[0] if m else None, "fstype": m[1] if m else None, "options": m[2] if m else None}
        opts = set((m[2] if m else "").split(","))
        if not m or "atime_ns" not in r:
            v["read_visible"] = None
        elif "noatime" in opts or (r.get("type") == "dir" and "nodiratime" in opts):
            v["read_visible"] = False
        elif "relatime" not in opts:                           # Linux prints relatime; neither shown = strict
            v["read_visible"] = True
        else:
            v["read_visible"] = bool(r["atime_ns"] <= max(r["mtime_ns"], r.get("ctime_ns", 0))
                                     or t0_ns - r["atime_ns"] >= 24 * 3600 * 10**9)
        out[p] = v
    return out


def ns_listing(ns):
    rows = []
    for top, dirs, files in os.walk(ns, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith("deploy"))
        for n in sorted(dirs + files):
            rows.append(lstat_row(os.path.join(top, n)))
    return rows


def exempt_root_read(cfg, s, r):
    p = r.get("path")
    if not isinstance(p, str) or p not in s.get("exempt_root_inputs", []):
        return False
    if any(related(p, q) for q in cfg["protected"]):
        return False
    if r.get("opener") != cfg["root_opener"]:
        return False
    b, a = r.get("before"), r.get("after")
    if not (isinstance(b, dict) and isinstance(a, dict)):
        return False
    return all(k in b and k in a and b[k] == a[k] for k in GUARDED)


def declared_reads(s):
    """the reads a tool step may record: its inputs, its pins file and the --protected-list it is given (the patch
    tool's receipt records those two besides its inputs: binding 3's fetched b5_PA receipt)"""
    a = [x for x in s.get("argv", []) if isinstance(x, str)]
    pl = {a[j + 1] for j in range(len(a) - 1) if a[j] == "--protected-list"}
    return set(s.get("inputs", [])) | ({s["pins_file"]} if isinstance(s.get("pins_file"), str) else set()) | pl


def receipt_checks(cfg, s, body):
    path, out_field = s["receipt"], s.get("out_field")
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise Refused(STOP, f"the receipt {path} is missing") from None
    if not stat_mod.S_ISREG(st.st_mode):
        raise Refused(STOP, f"the receipt {path} is not a regular file")
    digest = sha256_nofollow(path)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW)) as f:
        try:
            rec = json.load(f)
        except ValueError:
            raise Refused(STOP, f"the receipt {path} is not JSON") from None
    if not isinstance(rec, dict):
        raise Refused(STOP, f"the receipt {path} is not a JSON object")
    reads = rec.get("reads")
    if not isinstance(reads, list) or not reads:
        raise Refused(STOP, f"the receipt {path} has no reads")
    moved = []
    for r in reads:
        # M10 (read b2-r1): a read row is evidence only with its path and its before/after records
        if not (isinstance(r, dict) and isinstance(r.get("path"), str) and isinstance(r.get("before"), dict)
                and isinstance(r.get("after"), dict)):
            raise Refused(STOP, f"the receipt {path}: a read row lacks its path or before/after records: {r!r}")
        # M10 (read b2-r2): before/after must carry the identity fields, not be empty
        if not all(k in r["before"] and k in r["after"] for k in INPUT_GUARDED):
            raise Refused(STOP, f"the receipt {path}: the read of {r['path']} lacks {list(INPUT_GUARDED)} before/after")
        # B1 (read b2-a1-r1): whatever its atime, a read is never of a protected path and is always declared
        if protected_hits(cfg, [r["path"]], s.get("tool_cwd")):     # cov2d: relative to the step's tool_cwd
            raise Refused(STOP, f"the receipt {path}: a read of {r['path']}, related to a protected path")
        if r["path"] not in declared_reads(s):
            raise Refused(STOP, f"the receipt {path}: a read of {r['path']}, not one of the step's declared reads")
        if r.get("atime_changed") is False:
            continue
        if isinstance(r, dict) and r.get("atime_changed") is True and exempt_root_read(cfg, s, r):
            moved.append({"path": r["path"], "opener": r["opener"], "atime_ns_before": r["before"].get("atime_ns"),
                          "atime_ns_after": r["after"].get("atime_ns")})
            continue
        raise Refused(STOP, f"the receipt {path}: a read's atime_changed is "
                            f"{r.get('atime_changed') if isinstance(r, dict) else None!r} "
                            f"({r.get('path') if isinstance(r, dict) else r!r})")
    if rec.get("atime_changed") != [m["path"] for m in moved]:
        raise Refused(STOP, f"the receipt {path}: atime_changed is {rec.get('atime_changed')!r}, not its exempt ROOT "
                            f"reads {[m['path'] for m in moved]!r}")
    if out_field:
        if not isinstance(body.get(out_field), str) or rec.get(out_field) != body.get(out_field):
            raise Refused(STOP, f"the receipt {path}: {out_field} {rec.get(out_field)!r} is not the step's printed "
                                f"{body.get(out_field)!r}")
    return digest, rec, moved


def aux_write(path, text):
    """M14 (read b2-r2): an auxiliary STOP file whose write fails never hides the STOP line that names it."""
    try:
        write_new(path, text() if callable(text) else text)
        return ""
    except (OSError, ValueError) as e:
        return f" | (writing {os.path.basename(path)} failed: {e})"


def run_proc(cfg, s, argv, cwd):
    out = cfg["out"]
    so, se = os.path.join(out, f"{s['name']}.stdout.txt"), os.path.join(out, f"{s['name']}.stderr.txt")
    with open(os.open(so, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "w") as fo, \
            open(os.open(se, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "w") as fe:
        rc = subprocess.run(argv, stdout=fo, stderr=fe, cwd=cwd, env=tool_env(cfg, s)).returncode
    with open(se) as f:
        err = f.read()
    with open(so) as f:
        sout = f.read()
    return rc, sout, err


def step_tool(cfg, s, produced, log):
    out = cfg["out"]
    for dep in s.get("consumes", []):
        prev = produced.get(dep["step"])
        if prev is None:
            raise Refused(STOP, f"{s['name']}: needs {dep['step']}'s receipt, which no clean step produced")
        if sha256_nofollow(prev["receipt"]) != prev["receipt_sha256"]:
            raise Refused(STOP, f"{s['name']}: {prev['receipt']} changed since {dep['step']} wrote it")
        field = dep.get("field", "out")
        if prev["record"].get(field) != dep["out"]:
            raise Refused(STOP, f"{s['name']}: {prev['receipt']}'s {field} {prev['record'].get(field)!r} is not the "
                                f"planned {dep['out']}")
    if s.get("pins") is not None:
        pins = {}
        for k, v in s["pins"].items():
            if isinstance(v, dict) and set(v) == {"from_step", "field"}:
                prev = produced.get(v["from_step"])
                if prev is None or v["from_step"] not in [d["step"] for d in s.get("consumes", [])]:
                    raise Refused(STOP, f"{s['name']}: the pin for {k} needs {v['from_step']}'s checked receipt")
                got = prev["record"].get(v["field"])
                if not is_sha(got):
                    raise Refused(STOP, f"{s['name']}: {v['from_step']}'s {v['field']} {got!r} is not a sha256")
                v = got
            elif not is_sha(v):
                raise Refused(STOP, f"{s['name']}: the pin for {k} is {v!r}, not a sha256")
            pins[k] = v
        write_new(s["pins_file"], json.dumps(pins, indent=1, sort_keys=True) + "\n")
    rc, sout, err = run_proc(cfg, s, [tool_python(cfg, s), "-B", s["tool"]] + s["argv"], s["tool_cwd"])
    log[-1]["rc"] = rc
    # M14 (read b2-r1): the [ATIME] lines are collected first, so no exit path can drop a copy incident
    atime = [x for x in err.splitlines() if x.startswith("[ATIME]")]
    tail_atime = (" | ATIME: " + " | ".join(atime)) if atime else ""
    if rc == 5:
        lines = [x for x in err.splitlines() if x.startswith("[LEFT-IN-PLACE]") or x.startswith("[COV2D]")]
        aux = aux_write(os.path.join(out, "STOP-COV2D.txt"), "\n".join(lines) + "\n")
        raise Refused(COV2D, f"{s['name']}: exit 5; send STOP-COV2D.txt's lines to cov2d and the director verbatim, "
                             f"and touch none of those files: " + " | ".join(lines) + tail_atime + aux)
    if rc == 1:
        aux = aux_write(os.path.join(out, "NS-LISTING.json"), lambda: json.dumps(ns_listing(cfg["ns"]), indent=1) + "\n")
        raise Refused(OSERR, f"{s['name']}: exit 1: the outputs are unknown; the namespace is listed in NS-LISTING.json"
                             + tail_atime + aux)
    if atime:
        raise Refused(STOP, f"{s['name']}: " + " | ".join(atime))
    if rc not in s.get("ok_rc", [0]):
        raise Refused(STOP, f"{s['name']}: the tool exited {rc}: " + " | ".join((err or sout).splitlines()[-3:]))
    try:
        body = json.loads(sout)
    except ValueError:
        raise Refused(STOP, f"{s['name']}: stdout is not one JSON object") from None
    if not isinstance(body, dict) or not isinstance(body.get("atime_changed"), list):
        raise Refused(STOP, f"{s['name']}: stdout's atime_changed is "
                            f"{body.get('atime_changed') if isinstance(body, dict) else None!r}, not a list")
    if body["atime_changed"] and not s.get("receipt"):
        raise Refused(STOP, f"{s['name']}: stdout's atime_changed is {body['atime_changed']!r}, not [], and the step "
                            f"has no receipt to check it against")
    if s.get("receipt"):
        digest, rec, moved = receipt_checks(cfg, s, body)
        if body["atime_changed"] != rec["atime_changed"]:
            raise Refused(STOP, f"{s['name']}: stdout's atime_changed {body['atime_changed']!r} is not the receipt's "
                                f"{rec['atime_changed']!r}")
        produced[s["name"]] = {"receipt": s["receipt"], "receipt_sha256": digest, "record": rec}
        dst = rec.get("dst") if rec.get("mode") == "copy" else None
        if isinstance(dst, str) and os.path.isabs(dst):
            st = os.lstat(dst)
            produced[s["name"]].update({"copy_dst": dst, "copy_ino": st.st_ino, "copy_dev": st.st_dev,
                                        "copy_size": st.st_size, "copy_mtime_ns": st.st_mtime_ns,
                                        "copy_ctime_ns": st.st_ctime_ns, "copy_sha256": rec.get("sha256")})
        if moved:
            log[-1]["root_atime_moved"] = moved
    if s.get("receipt"):
        bind_source_reads(s, produced, rec)
        # read b3-p-r1 (ported): a receipt is evidence of a step only if it records reading every declared input
        got = {r.get("path") for r in rec.get("reads", [])}
        miss = [p for p in s.get("inputs", []) if p not in got]
        if miss:
            raise Refused(STOP, f"{s['name']}: the receipt records no read of its declared inputs {miss}")
    if s.get("require_verdict"):
        check_verdict(s, body, rec if s.get("receipt") else None)
    return body


def bind_source_reads(s, produced, rec):
    """M7 (read b2-r2), in place; B2 (read b2-a1-r1): every read of a verified or exempt CFS omnifile, whatever its
    atime, is of the identity an earlier verify step of this run hashed, both before and after; and every exempt
    input is read."""
    verified = {v["source"]: v for v in produced.values() if v.get("source")}
    exempt = s.get("exempt_root_inputs", [])
    seen = set()
    for r in rec.get("reads", []):
        p = r.get("path")
        if p not in verified and p not in exempt:
            continue
        v = verified.get(p)
        if v is None:
            raise Refused(STOP, f"{s['name']}: it read {p}, which no earlier verify step of this run hashed")
        want = (v["ino"], v["dev"], v["size"], v["mtime_ns"], v["ctime_ns"])
        for side in ("before", "after"):
            if tuple(r[side].get(k) for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns")) != want:
                raise Refused(STOP, f"{s['name']}: its read of {p} ({side}) is not of the file the verify step hashed")
        seen.add(p)
    miss = [p for p in exempt if p not in seen]
    if miss:
        raise Refused(STOP, f"{s['name']}: the receipt records no read of its exempt input(s) {miss}")


def check_verdict(s, body, rec):
    """M10 (read b2-r2): the verdict and digests come from the receipt as well as stdout, and they must agree."""
    want = s["require_verdict"]
    if rec is None:
        raise Refused(STOP, f"{s['name']}: a required verdict needs a receipt")
    if body.get("verdict") != want or rec.get("verdict") != want:
        raise Refused(STOP, f"{s['name']}: verdict {body.get('verdict')!r} (receipt {rec.get('verdict')!r}), "
                            f"not {want!r}")
    if rec.get("mode") != "cexact":                            # read b2-r4: binding 2's only verdict tool is C-EXACT
        raise Refused(STOP, f"{s['name']}: the receipt's mode is {rec.get('mode')!r}, not 'cexact'")
    trees = ("mc_signal_reco", "mc_truth_denom")
    for k in ("cv_digest", "lateral_digest"):
        d = rec.get(k)
        if not (isinstance(d, dict) and sorted(d) == sorted(trees) and d == body.get(k)
                and all(isinstance(d[t], dict) and is_sha(d[t].get("sha256")) and isinstance(d[t].get("rows"), int)
                        and d[t]["rows"] > 0 for t in trees)):
            raise Refused(STOP, f"{s['name']}: the receipt's {k} is not the printed one with both trees' digests")
    if (rec["cv_digest"] == rec["lateral_digest"]) != (want == "EQUAL"):     # read b2-r4: the verdict is the comparison
        raise Refused(STOP, f"{s['name']}: verdict {want!r} contradicts the CV and lateral digests")
    paths = sorted(r.get("path") for r in rec.get("reads", []))
    if paths != sorted(s.get("inputs", [])):
        raise Refused(STOP, f"{s['name']}: the receipt reads {paths}, not exactly its inputs {sorted(s.get('inputs', []))}")


IDENT = ("st_ino", "st_dev", "st_size", "st_mtime_ns", "st_ctime_ns")


def ident(st):
    return tuple(getattr(st, k) for k in IDENT)


ROW_IDENT = ("ino", "dev", "size", "mtime_ns", "ctime_ns")


def row_ident(row):
    return tuple(row.get(k) for k in ROW_IDENT)


def resolves_to_itself(src):
    """MAJOR 1 (read b2-a1-r1): O_NOFOLLOW guards only the leaf; the realpath also rules out a symlinked ancestor at
    the moment of the open and of the close (the pre-flight's canonical() checks it once, earlier)"""
    return os.path.realpath(src) == src


def open_source(s, src):
    """A literal source: O_RDONLY|O_NOFOLLOW, its own realpath, a regular file with one link. Returns (fd, lstat row
    before, the fstat at open); the lstat and the open must agree on ino, dev, size, mtime and ctime."""
    if not resolves_to_itself(src):
        raise Refused(STOP, f"{s['name']}: {src} is not its realpath at the open (a symlinked ancestor)")
    before = lstat_row(src)
    fi = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
    st = os.fstat(fi)
    if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1 or before.get("nlink") != 1:
        os.close(fi)
        raise Refused(STOP, f"{s['name']}: {src} is not a regular file with one link")
    if row_ident(before) != ident(st) or not resolves_to_itself(src):
        os.close(fi)
        raise Refused(STOP, f"{s['name']}: {src} changed between its lstat and its open")
    return fi, before, st


def close_source(s, src, fi, st0, before, log):
    """MAJOR 1 (read b2-a1-r1): the end of the bracket. With the fd still open, the path's lstat, then the fd's fstat:
    both must show the open's identity (ino, dev, size, mtime, ctime) and one link, and the path must still be its own
    realpath. Only then is the fd closed. atime is recorded only."""
    try:
        after = lstat_row(src)
        st1 = os.fstat(fi)
        real = resolves_to_itself(src)
    finally:
        os.close(fi)
    log[-1].update({"source": src, "source_lstat": {"before": before, "after": after},
                    "source_atime_moved": after.get("atime_ns") != before.get("atime_ns")})
    if ident(st1) != ident(st0) or row_ident(after) != ident(st0) or st1.st_nlink != 1 or after.get("nlink") != 1 \
            or not real:
        raise Refused(STOP, f"{s['name']}: {src} changed during the read")


def step_verify(cfg, s, log, produced=None):
    src, want = s["src"], s["sha256"]
    t0 = time.time()
    fi, before, st0 = open_source(s, src)
    h, n = hashlib.sha256(), 0
    try:
        while True:
            b = os.read(fi, 1 << 24)
            if not b:
                break
            h.update(b)
            n += len(b)
    except BaseException:
        os.close(fi)
        raise
    close_source(s, src, fi, st0, before, log)
    got = h.hexdigest()
    log[-1].update({"bytes": n, "sha256": got, "hash_seconds": round(time.time() - t0, 1)})
    if got != want:                                            # never deleted: it is not ours
        raise Refused(STOP, f"{s['name']}: {src} hashes to {got}, not the recorded {want}")
    if produced is not None:
        produced[s["name"]] = {"source": src, "ino": st0.st_ino, "dev": st0.st_dev, "size": st0.st_size,
                               "mtime_ns": st0.st_mtime_ns, "ctime_ns": st0.st_ctime_ns}
    return {"bytes": n, "sha256": got}


def drop_if_mine(dst, fo, mine):
    """MAJOR 2 (read b2-a1-r1): remove dst only while our fd `fo` is still open on the inode the path names, so the
    inode cannot be freed and reused under us. A same-namespace swap between this lstat and the unlink stays the
    accepted M12 residual (no other writer in our namespace)"""
    try:
        st = os.lstat(dst)
        if (st.st_ino, st.st_dev) == (mine.st_ino, mine.st_dev):
            os.unlink(dst)
            return True
    except OSError:
        pass
    return False


def step_consume(cfg, s, log, produced):
    src, dst, want = s["src"], s["dst"], s["sha256"]
    t0 = time.time()
    fi, before, st0 = open_source(s, src)
    try:
        fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except BaseException:
        os.close(fi)
        raise
    try:
        mine = os.fstat(fo)
    except BaseException:
        os.close(fi)
        os.close(fo)
        log[-1]["partial"] = "left in place (its fstat failed, so not provably ours)"
        raise
    h, n, fi_open = hashlib.sha256(), 0, True
    try:
        while True:
            b = os.read(fi, 1 << 24)
            if not b:
                break
            h.update(b)
            mv = memoryview(b)
            while mv:
                k = os.write(fo, mv)
                mv = mv[k:]
            n += len(b)
        os.fsync(fo)
        fi_open = False
        close_source(s, src, fi, st0, before, log)            # closes fi, whatever it finds
        got = h.hexdigest()
        back, bst = sha256_ident(dst)                          # MAJOR 2: the readback's fd must be our inode
        same = (bst.st_ino, bst.st_dev) == (mine.st_ino, mine.st_dev)
        log[-1].update({"bytes": n, "sha256": got, "readback_sha256": back, "readback_is_ours": same,
                        "copy_seconds": round(time.time() - t0, 1)})
        if not same or back != got or got != want:
            raise Refused(STOP, f"{s['name']}: {src} copied as {got} (read back {back} from "
                                f"{'our copy' if same else 'ANOTHER inode at the path'}), not section 8's recorded "
                                f"{want}")
        st = os.fstat(fo)                                      # MAJOR 2: the record is our fd's, not the path's
        if row_ident(lstat_row(dst)) != ident(st):             # read b2-a1-r2: and the final name is still it
            raise Refused(STOP, f"{s['name']}: {dst} no longer names the copy this step wrote and read back")
        rec = {"consumed": dst, "role": s["role"], "sha256": got, "ino": st.st_ino, "dev": st.st_dev,
               "size": st.st_size}
    except BaseException as e:
        if fi_open:
            os.close(fi)
        gone = drop_if_mine(dst, fo, mine)
        log[-1]["partial"] = "removed" if gone else "left in place (not provably ours)"
        if isinstance(e, Refused):
            raise Refused(e.code, f"{e}; the copy was {log[-1]['partial']}") from None
        raise
    finally:
        os.close(fo)
    if s["role"] == "bkg":
        rec.update({"dump_bkg": dst, "dump_bkg_sha256": got})
    produced[s["name"]] = rec
    return {"bytes": n, "sha256": got}


def step_cnull(cfg, s, log):
    got = sha256_nofollow(s["npz"])
    log[-1].update({"sha256": got, "expect": s["expect_sha256"]})
    if got != s["expect_sha256"]:
        extra = " PILOT C-NULL FAILED: STOP and report before any further staging (R2)" if cfg.get("pilot") else ""
        raise Refused(STOP, f"{s['name']}: C-NULL {s['npz']} is {got}, not the recorded {s['expect_sha256']}.{extra}")
    return {"c_null": "pass", "sha256": got}


def step_bkgrec(cfg, s, log, produced=None):
    import numpy as np
    made = [v for v in (produced or {}).values() if v.get("dump_bkg") == s["bkg"]]
    if len(made) != 1:
        raise Refused(STOP, f"{s['name']}: {s['bkg']} is not the bkg a clean consume step of this run copied")
    # MAJOR 2 (read b2-a1-r1): the digest and the arrays come from ONE O_NOFOLLOW fd, whose identity is the consume
    # step's copy (ino, dev, size), unchanged from the open to the end of the read
    fd = os.open(s["bkg"], os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat_mod.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev, st.st_size) != \
                (made[0]["ino"], made[0]["dev"], made[0]["size"]):
            raise Refused(STOP, f"{s['name']}: {s['bkg']} is not the inode the consume step wrote")
        h = hashlib.sha256()
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
        file_sha = h.hexdigest()
        if file_sha != made[0]["dump_bkg_sha256"]:
            raise Refused(STOP, f"{s['name']}: {s['bkg']} is not the bkg a clean consume step of this run copied")
        f.seek(0)
        try:
            with np.load(f, allow_pickle=False) as z:
                if len(z.files) != len(set(z.files)):       # M16 (read b2-r2): duplicate members would collapse
                    raise Refused(STOP, f"{s['name']}: {s['bkg']} has duplicate members {sorted(z.files)}")
                rec, meta_a = {}, None
                for k in sorted(z.files):
                    a = np.asarray(z[k])
                    rec[k] = {"dtype": str(a.dtype), "shape": list(a.shape),
                              "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}
                    if k == "meta":
                        meta_a = a
        except ValueError as e:                                # e.g. an object array that would need pickle
            raise Refused(STOP, f"{s['name']}: {s['bkg']} cannot be read without pickle: {e}") from None
        if ident(os.fstat(f.fileno())) != ident(st):
            raise Refused(STOP, f"{s['name']}: {s['bkg']} changed while it was read")
    if sorted(rec) != ["bkg_nd", "bkg_reco", "bkg_w", "meta"]:
        raise Refused(STOP, f"{s['name']}: {s['bkg']} holds {sorted(rec)}, not exactly bkg_nd, bkg_reco, bkg_w, meta")
    # M16 (read b2-r1): the bkg belongs to the C-NULL'd npz: its meta names that npz's sha
    if meta_a.shape != ():                                      # N4 (read b2-r2): one text, not an array of them
        raise Refused(STOP, f"{s['name']}: {s['bkg']}'s meta has shape {meta_a.shape}, not a single text")
    meta_text = str(meta_a.item())
    try:
        meta = json.loads(meta_text)
    except (ValueError, TypeError):
        raise Refused(STOP, f"{s['name']}: {s['bkg']}'s meta is not JSON") from None
    # G5 (read b2-r1, Grok): the meta's sha is of its UTF-8 JSON text, not of numpy's UCS-4 array bytes
    rec["meta"]["text_sha256_utf8"] = hashlib.sha256(meta_text.encode("utf-8")).hexdigest()
    if not isinstance(meta, dict) or meta.get("npz_sha256") != sha256_nofollow(s["npz"]):
        raise Refused(STOP, f"{s['name']}: {s['bkg']}'s meta npz_sha256 {meta.get('npz_sha256') if isinstance(meta, dict) else None!r}"
                            f" is not the sha of {s['npz']}")
    body = {"bkg": s["bkg"], "file_sha256": file_sha, "arrays": rec,
            "reason": "R1: the bkg meta embeds paths, the code sha and wall seconds; its arrays carry no truth E_avail "
                      "and come from the same omnifile read the npz's C-NULL proves"}
    write_new(s["out_json"], json.dumps(body, indent=1, sort_keys=True) + "\n")
    return body


def run_step(cfg, s, produced, log):
    log.append({"step": s["name"], "kind": s["kind"], "start": utc()})
    t0 = time.time()
    k = s["kind"]
    if k == "tool":
        body = step_tool(cfg, s, produced, log)
    elif k == "verify":
        body = step_verify(cfg, s, log, produced)
    elif k == "consume":
        body = step_consume(cfg, s, log, produced)
    elif k == "cnull":
        body = step_cnull(cfg, s, log)
    else:
        body = step_bkgrec(cfg, s, log, produced)
    log[-1].update({"seconds": round(time.time() - t0, 1), "end": utc()})
    return body


# B3 (read b2-r2): no startup hook, user site or foreign search path reaches a child Python
SCRUB = ("PYTHONSTARTUP", "PYTHONHOME", "PYTHONUSERBASE", "PYTHONINSPECT", "PYTHONEXECUTABLE", "PYTHONPLATLIBDIR",
         "PYTHONPYCACHEPREFIX", "PYTHONSAFEPATH")      # read b2-a2-r1: a bytecode cache elsewhere; the script-dir path


def env_prefix(cfg):
    """The job's conda env (config field env_prefix; make_config_b2.py writes the activated env's path)."""
    p = cfg.get("env_prefix")
    if not (isinstance(p, str) and os.path.isabs(p)):
        raise Refused(PREFLIGHT, f"P9 env_prefix {p!r} is not an absolute path")
    return p


def cfg_env(cfg):
    env = {k: v for k, v in os.environ.items() if k not in SCRUB}
    env.update(cfg.get("env", {}))
    env["PYTHONNOUSERSITE"] = "1"
    return env


# AMENDMENT 2 (the director, 2026-12-10; pilot 62948219 STOPped in C-EXACT on "No module named 'uproot'", the
# premise having been shown only in a local venv): a tool step may run under its own interpreter ("python", inside its
# own conda env "python_env_prefix"); EVERY tool step names the modules its interpreter must import ("probe_imports"),
# and P11 imports them on the compute node before step 1, so a missing module refuses in seconds, writing nothing.
PROBE = r'''
import sys
if sys.path[:1] != [""]:
    sys.exit("P11 probe: sys.path[0] is %r, not the -c working directory" % (sys.path[:1],))
sys.path[0] = sys.argv[1]           # read b2-a2-r1: the tool's script directory, as script mode puts first
import importlib, json, os, platform  # read b2-a2-r2: imported only after the path is the script's
got = {}
for m in sys.argv[2:]:
    mod = importlib.import_module(m)
    v = getattr(mod, "__version__", None)
    if v is None and m == "ROOT":
        v = mod.gROOT.GetVersion()
    got[m] = str(v)
print(json.dumps({"executable": os.path.realpath(sys.executable), "python": platform.python_version(), "modules": got}))
'''
MODNAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*")


def tool_python(cfg, s):
    """A foreign step runs the interpreter P11 resolved and probed (read b2-a2-r1: not its path, which may move)."""
    if "python" in s:
        return cfg.get("_p11_resolved", {}).get(s["name"], s["python"])
    return cfg["python"]


def tool_env(cfg, s):
    """A step with its own interpreter gets no PYTHON* variable but PYTHONNOUSERSITE (read b2-a2-r1): no search path,
    cache or startup setting of the driver's env reaches a foreign env."""
    env = cfg_env(cfg)
    if "python" in s:
        env = {k: v for k, v in env.items() if not k.startswith("PYTHON") or k == "PYTHONNOUSERSITE"}
    return env


def foreign_prefixes(cfg):
    return sorted({s["python_env_prefix"] for s in cfg["steps"] if s.get("kind") == "tool" and "python" in s})


def probe_tools(cfg):
    """P11: each tool interpreter, in each tool's cwd and env, imports the union of its steps' probe_imports and prints
    its real executable, its python version and each module's version. A foreign interpreter must lie inside its env;
    the driver's own is P8's. Any failure refuses (PREFLIGHT) before step 1."""
    groups = {}
    for s in cfg["steps"]:
        if s.get("kind") != "tool":
            continue
        key = (s.get("python", cfg["python"]), s.get("python_env_prefix"), s["tool_cwd"], "python" in s,
               os.path.dirname(os.path.realpath(s["tool"])))
        g = groups.setdefault(key, {"steps": [], "imports": []})
        g["steps"].append(s["name"])
        g["imports"] += [m for m in s["probe_imports"] if m not in g["imports"]]
    rows = []
    resolved = {}
    for (py, prefix, cwd, foreign, sdir), g in groups.items():
        run_py = os.path.realpath(py) if foreign else py        # resolved ONCE: the step runs this same file
        if foreign and not under(run_py, os.path.realpath(prefix)):
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: python {py} is not inside its env {prefix}")
        try:
            p = subprocess.run([run_py, "-B", "-c", PROBE, sdir] + g["imports"], cwd=cwd,
                               env=tool_env(cfg, {"python": py} if foreign else {}), capture_output=True, text=True,
                               timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: {py} could not run the import probe: {e}") from None
        if p.returncode != 0:
            last = (p.stderr.strip().splitlines() or [""])[-1]
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: {py} cannot import {g['imports']} (rc {p.returncode}): {last}")
        try:
            got = json.loads(p.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: {py}'s import probe printed no record") from None
        if not isinstance(got, dict) or got.get("executable") != os.path.realpath(run_py):
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: the probe ran {got.get('executable') if isinstance(got, dict) else got!r}, "
                                     f"not {os.path.realpath(run_py)}")
        if not isinstance(got.get("modules"), dict) or sorted(got["modules"]) != sorted(g["imports"]):
            raise Refused(PREFLIGHT, f"P11 {g['steps']}: the probe reports {got.get('modules')!r}, not {g['imports']}")
        rows.append({"python": py, "env_prefix": prefix, "cwd": cwd, "script_dir": sdir, "executable": run_py,
                     "steps": g["steps"], "python_version": got.get("python"), "modules": got["modules"]})
        if foreign:
            resolved.update({n: run_py for n in g["steps"]})
    cfg["_p11_resolved"] = resolved
    return rows


def check_pythonpath(cfg, env):
    """B3: a PYTHONPATH entry outside the job's conda env (or empty) refuses; the effective PYTHON* set is recorded."""
    prefix = env_prefix(cfg)
    back = sorted(set(cfg.get("env", {})) & set(SCRUB))      # read b2-r4: a config may not restore a scrubbed variable
    if back:
        raise Refused(PREFLIGHT, f"P9 the config sets scrubbed variable(s) {back}")
    for c in env.get("PYTHONPATH", "").split(":") if env.get("PYTHONPATH") else []:
        if not (c and os.path.isabs(c) and under(os.path.realpath(c), prefix)):
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c!r} is not inside the job's env {prefix}")
        try:                                       # read b2-r4: a hook may be a package, a .pyc or an extension module
            hooks = sorted(n for n in os.listdir(c) if n.split(".")[0] in ("sitecustomize", "usercustomize"))
        except FileNotFoundError:                  # an absent entry imports nothing
            hooks = []
        except OSError as e:
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c} cannot be listed: {e}") from None
        if hooks:                                  # read b3-p-r1 (ported): a startup hook would run before any tool
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c} holds {hooks}")
    return {k: v for k, v in sorted(env.items()) if k.startswith("PYTHON")}


def env_sha(cfg):
    """M15 (the director, 2026-12-04): the conda package set, as the sorted names of conda-meta/*.json."""
    meta = os.path.join(env_prefix(cfg), "conda-meta")
    names = sorted(n for n in os.listdir(meta) if n.endswith(".json"))
    if not names:
        raise Refused(PREFLIGHT, f"P10 {meta} lists no packages")
    text, count = "\n".join(names) + "\n", len(names)
    # AMENDMENT 2: each tool step's own env joins the set, under a header line (no foreign env: the same bytes as before)
    for prefix in foreign_prefixes(cfg):
        meta = os.path.join(prefix, "conda-meta")
        more = sorted(n for n in os.listdir(meta) if n.endswith(".json"))
        if not more:
            raise Refused(PREFLIGHT, f"P10 {meta} lists no packages")
        text += f"# {prefix}\n" + "\n".join(more) + "\n"
        count += len(more)
    return hashlib.sha256(text.encode()).hexdigest(), count


def load_config(path):
    with open(path) as f:
        cfg = json.load(f)
    # read b3-p-r1 (ported): a config that is not an object (or whose steps are not objects) is a config refusal
    if not isinstance(cfg, dict) or not isinstance(cfg.get("steps"), list) or \
            not all(isinstance(x, dict) for x in cfg["steps"]):
        raise ValueError("the config is not an object with a list of step objects")
    if cfg.get("schema") != "eavail139-b2/1":
        raise ValueError("schema")
    if not (isinstance(cfg.get("root_opener"), str) and cfg["root_opener"]):
        raise ValueError("root_opener is not a non-empty string")
    if not isinstance(cfg.get("pilot"), bool):
        raise ValueError("pilot is not a bool")
    for s in cfg.get("steps", []):
        if s.get("kind") in ("verify", "consume") and not is_sha(s.get("sha256")):
            raise ValueError(f"{s.get('kind')} step {s.get('name')}: sha256 is not 64 hex")
        if s.get("kind") == "cnull" and not is_sha(s.get("expect_sha256")):
            raise ValueError(f"cnull step {s.get('name')}: expect_sha256 is not 64 hex")
        if s.get("kind") == "tool":                     # AMENDMENT 2
            pi = s.get("probe_imports")
            if not (isinstance(pi, list) and pi and all(isinstance(m, str) and MODNAME.fullmatch(m) for m in pi)
                    and len(set(pi)) == len(pi)):
                raise ValueError(f"tool step {s.get('name')}: probe_imports is not a non-empty list of module names")
            if ("python" in s) != ("python_env_prefix" in s) or ("python" in s and not all(
                    isinstance(s[k], str) and os.path.isabs(s[k]) for k in ("python", "python_env_prefix"))):
                raise ValueError(f"tool step {s.get('name')}: python and python_env_prefix are not both absolute paths")
        elif "python" in s or "python_env_prefix" in s or "probe_imports" in s:
            raise ValueError(f"{s.get('kind')} step {s.get('name')}: only a tool step names an interpreter")
    return cfg


def main(argv=None, env=None, host=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    host = socket.gethostname() if host is None else host
    if len(argv) != 1:
        print("usage: eavail139_b2_job.py CONFIG")
        return USAGE
    try:
        cfg = load_config(argv[0])
    except (OSError, ValueError) as e:
        print(f"[STOP] the config: {e}")
        return USAGE
    print(f"[b2] start {utc()} host {host} job {env.get('SLURM_JOB_ID')} python {sys.version.split()[0]} "
          f"pilot {cfg['pilot']}", flush=True)
    log, produced, code = [], {}, OK
    out_ok = False                    # B1 (read b2-r1): write into out/ only after the pre-flight has validated it
    rows = None
    t_start_ns = time.time_ns()
    try:
        rows = preflight(cfg, env, host)
        pyenv = check_pythonpath(cfg, cfg_env(cfg))
        esha, npkg = env_sha(cfg)
        expect = env.get("EAV139_EXPECT_ENV_SHA256", "")
        # binding 3 has no pilot: its configs say env_check "record" (the set is recorded, as binding 2's pilot does)
        mode = cfg.get("env_check", "record" if cfg["pilot"] else "match")
        if mode not in ("record", "match") or (mode == "record") != (expect == "none") or \
                (mode == "match" and not is_sha(expect)):
            raise Refused(PREFLIGHT, f"P10 EAV139_EXPECT_ENV_SHA256 {expect!r} with env_check {mode!r}: 'record' "
                                     f"takes 'none', 'match' takes a sha")
        if mode == "match" and esha != expect:
            raise Refused(PREFLIGHT, f"P10 the conda package set is {esha}, not the pilot's {expect}")
        probes = probe_tools(cfg)
        out_ok = True
        import numpy as _np
        import zlib as _zlib
        runtime = {"python": sys.version.split()[0], "numpy": _np.__version__,
                   "zlib_runtime": _zlib.ZLIB_RUNTIME_VERSION, "zlib_compiled": _zlib.ZLIB_VERSION}
        write_new(os.path.join(cfg["out"], "preflight.json"), json.dumps(
            {"utc": utc(), "host": host, "job": env.get("SLURM_JOB_ID"), "runtime": runtime,
             "env_sha256": esha, "env_packages": npkg, "python_env": pyenv, "tool_pythons": probes,
             "protected_lstat": rows}, indent=1) + "\n")
        print(f"[b2] env-sha {esha} ({npkg} conda packages)", flush=True)
        for pr in probes:
            print(f"[b2] P11 {pr['python']} (python {pr['python_version']}) imports "
                  + ", ".join(f"{m} {v}" for m, v in pr["modules"].items()) + f" for {', '.join(pr['steps'])}", flush=True)
        print(f"[b2] pre-flight passed: {len(rows)} protected paths lstat'ed, none a symlink", flush=True)
        for s in cfg["steps"]:
            run_step(cfg, s, produced, log)
            print(f"[b2] {s['name']} clean ({log[-1]['seconds']} s)", flush=True)
    except Refused as e:
        code = e.code
        line = f"[STOP] {e}"
        print(line, flush=True)
        if out_ok:
            try:
                write_new(os.path.join(cfg["out"], "STOP.txt"), line + "\n")
            except OSError as e2:
                print(f"[STOP] STOP.txt could not be written: {e2}", flush=True)
    except OSError as e:
        code = OSERR
        print(f"[STOP] an OSError outside a tool: {e}", flush=True)
        if out_ok:
            aux = aux_write(os.path.join(cfg["out"], "STOP.txt"), f"[STOP] an OSError outside a tool: {e}\n")
            aux += aux_write(os.path.join(cfg["out"], "NS-LISTING.json"),
                             lambda: json.dumps(ns_listing(cfg["ns"]), indent=1) + "\n")   # M14: the promised listing
            if aux:
                print(f"[STOP] {aux.strip(' |')}", flush=True)
    except Exception as e:                                     # M14 (read b2-r2): nothing escapes without a STOP
        code = STOP
        print(f"[STOP] an unexpected {type(e).__name__}: {e}", flush=True)
        if out_ok:
            aux = aux_write(os.path.join(cfg["out"], "STOP.txt"), f"[STOP] an unexpected {type(e).__name__}: {e}\n")
            if aux:
                print(f"[STOP] {aux.strip(' |')}", flush=True)
    if rows is not None:
        # cov2d's fence review (2026-12-09): the only check that does not take a tool's word for what it read: every
        # protected path's lstat row (atime included) at the end, success or STOP, equals the pre-flight's
        after = []
        for r0 in rows:                                       # read b2-a1-r2: an lstat error never hides a change
            try:
                after.append(lstat_row(r0["path"]))
            except OSError as e:
                after.append({"path": r0["path"], "lstat_error": repr(e)})
        changed = [(a["path"], sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)))
                   for a, b in zip(rows, after) if a != b]
        if out_ok:
            # cov2d's re-check (i): the record's ABSENCE is a STOP for every reader (the fetch, the fill); (ii) whether
            # a read during the job would have moved each atime at all, from its mount's atime mode
            vis = atime_visibility(rows, t_start_ns)
            rec_end = {"utc": utc(), "complete": True, "changed": changed, "before": rows, "after": after,
                       "atime_visibility": vis,
                       # cov2d (2026-12-09): the flags behind read_visible are this host's mount lines only; GPFS's
                       # own atime setting (mmlsfs -S) also governs atime and is not read here
                       "atime_flags_source": f"/proc/self/mountinfo on {socket.gethostname()} at the end of the job "
                                             f"(Linux mount options only; not GPFS mmlsfs -S)",
                       "not_visible": sorted(p for p, v in vis.items() if v.get("read_visible") is not True)}
            try:
                write_new(os.path.join(cfg["out"], "protected-end.json"), json.dumps(rec_end, indent=1) + "\n")
            except OSError as e:
                print(f"[STOP] protected-end.json could not be written: {e}", flush=True)
                code = code or STOP
            print(f"[b2] atime: {len(rec_end['not_visible'])} of {len(rows)} protected paths would not show a read "
                  f"(their mount's atime mode)", flush=True)
        if changed:
            code = COV2D
            line = (f"[STOP] COV2D: protected path(s) changed during the job: {changed}; send STOP-COV2D.txt to cov2d "
                    f"and the director verbatim")
            print(line, flush=True)
            if out_ok:
                aux = aux_write(os.path.join(cfg["out"], "STOP-COV2D.txt"), line + "\n")
                if aux:
                    print(f"[STOP] {aux.strip(' |')}", flush=True)
        else:
            print(f"[b2] protected paths unchanged at the end ({len(rows)} lstat rows)", flush=True)
    if out_ok:
        try:
            write_new(os.path.join(cfg["out"], "steps.json"), json.dumps(log, indent=1) + "\n")
        except OSError as e:
            print(f"[STOP] steps.json could not be written: {e}", flush=True)
            code = code or STOP
    if code == OK:
        try:                                                   # M14: the manifest is inside the error boundary
            names = sorted(n for n in os.listdir(cfg["out"]) if n != "SHA256SUMS")
            rows = [f"{sha256_nofollow(os.path.join(cfg['out'], n))}  {n}\n" for n in names
                    if stat_mod.S_ISREG(os.lstat(os.path.join(cfg["out"], n)).st_mode)]
            part = os.path.join(cfg["out"], "SHA256SUMS.eavail139-partial")     # read b3-p-r1 (ported): never a partial manifest
            write_new(part, "".join(rows))     # read b3-p-r2: a -partial name, which the fetch filters exclude
            os.link(part, os.path.join(cfg["out"], "SHA256SUMS"))     # read b3-p-r2: exclusive (EEXIST if one exists)
            os.unlink(part)
            print("RESULT ok " + " ".join(s["name"] for s in cfg["steps"]), flush=True)
        except (OSError, Refused, UnicodeError) as e:         # read b2-r4: an undecodable name is a STOP, not a crash
            code = STOP
            print(f"[STOP] SHA256SUMS could not be written: {e!r}", flush=True)
            aux = aux_write(os.path.join(cfg["out"], "STOP.txt"), f"[STOP] SHA256SUMS could not be written: {e}\n")
            if aux:
                print(f"[STOP] {aux.strip(' |')}", flush=True)
    print(f"[b2] end {utc()} exit {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
