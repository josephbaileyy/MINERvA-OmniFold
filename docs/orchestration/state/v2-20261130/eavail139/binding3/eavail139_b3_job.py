#!/usr/bin/env python3
"""EAVAIL139 binding 3: the in-job driver (binding 2's driver plus the verify and redump kinds).

Usage: eavail139_b2_job.py CONFIG          (CONFIG is the deploy's config; the job script checks its sha256 first)

It runs the config's steps in order (EAVAIL139-BINDING-2.md section 4), after binding 1's in-job PRE-FLIGHT (P1-P8,
carried over), and stops fail-closed after any step that is not clean. Step kinds:

  tool    one invocation of a JSON-contract tool (eavail139_patch.py copy/npz/check, eavail139_cexact.py). Binding
          1's STOP rules carry over: non-zero exit, any [ATIME] line, stdout one JSON object whose atime_changed is a
          list equal to the receipt's, the receipt checks, the printed digest equal to the receipt's. A moved atime is
          a STOP unless the read is EXEMPT: the step lists it in exempt_root_inputs (only the staged omnifile copies,
          for the npz patch), through the configured root_opener, every GUARDED field unchanged. A copy step has no
          exempt reads: any moved atime there is a STOP and a condition-(b) incident (cov2d, 2026-12-04, note 1).
  stage   the plain sha-checked copy of one CFS omnifile (V1 AMENDMENT 1): the source opened by its literal path
          (O_RDONLY|O_NOFOLLOW; no listing, glob or walk anywhere), the destination created O_WRONLY|O_CREAT|O_EXCL|
          O_NOFOLLOW under NS/stage, hashed in the same pass; a sha256 other than the configured one unlinks our copy
          and STOPs.
  dump    the historical s5p_input_dumps.py lateral (tree c1cba7bf). Before the exec: every path in its argv is under
          NS, and --cv-npz and --mcfile are both given (the protected defaults are never reached). The driver records
          an lstat of each input before and after; a changed mtime, size, ino or dev is a STOP. Its stdout must be one
          JSON object whose npz_sha256 equals the sha256 of the written npz.
  cnull   C-NULL (R1): sha256 of the named npz equals the configured reference (s3-latunfold-tasks.tsv). A miss is a
          STOP; on the pilot it is the R2 STOP (report before any further staging).
  bkgrec  R1's bkg record: the per-array sha256 of the named bkg npz (allow_pickle=False), written as JSON.
  verify  binding 3's condition (b) (the director, 2026-12-04): a REUSED pscratch input (an existing 135 dump or
          omnifile) is sha-checked in-job against its pin before any step uses it; a mismatch or a missing file
          refuses. Its identity is recorded so later steps may consume it.
  redump  an equivalence control unit's fresh re-dump (binding 3 section 1b): nn_dump_inputs.py --eavail-pion-mass-mev
          139.57 on a verified 135 source. Before the exec: --omnifile, --mcfile, --axes, --out and the mass flag are
          all given (the protected --mcfile default is never reached), each input is a file this run verified or
          produced (by identity), and --out is under NS/out. After: the output exists and its sha is recorded.
  unstage the pscratch rule (the director, 2026-12-04): delete one staged omnifile once its last reader (C-EXACT) is
          clean. Only the copy this run's stage step created is removed: its path, ino, dev and size must equal what
          the stage step recorded, else STOP. A missing copy is a STOP.

Every STOP line is printed as "[STOP] ..." on stdout and written to NS/out/STOP.txt. A clean run prints one
"RESULT ok" line and writes SHA256SUMS of NS/out.

Config schema eavail139-b2/1. Exit codes: 0 every step clean; 10 pre-flight refused; 11 a STOP after a step; 15 exit
5 (STOP-COV2D); 13 an OSError exit (namespace listed); 2 usage or config.
"""
import hashlib
import json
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
KINDS = ("tool", "stage", "dump", "cnull", "bkgrec", "unstage", "verify", "redump")
HEX = set("0123456789abcdef")


class Refused(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def is_sha(x):
    return isinstance(x, str) and len(x) == 64 and set(x) <= HEX


def sha256_nofollow(path, code=STOP):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat_mod.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(code, f"{path}: not a regular file")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                return h.hexdigest()
            h.update(b)
    finally:
        os.close(fd)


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
            "mtime_ns": st.st_mtime_ns, "atime_ns": st.st_atime_ns, "nlink": st.st_nlink}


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


def preflight(cfg, env, host):
    rows = []
    if platform.python_version() != cfg["python_version"]:
        raise Refused(PREFLIGHT, f"P8 python {platform.python_version()} is not {cfg['python_version']}")
    if os.path.realpath(sys.executable) != os.path.realpath(cfg["python"]):
        raise Refused(PREFLIGHT, f"P8 the driver runs under {sys.executable}, not {cfg['python']}")
    if not env.get("SLURM_JOB_ID"):
        raise Refused(PREFLIGHT, "P5 not inside a Slurm job (SLURM_JOB_ID unset)")
    if not host.startswith(cfg["compute_host_prefix"]):
        raise Refused(PREFLIGHT, f"P5 host {host!r} is not a compute node ({cfg['compute_host_prefix']}*)")
    ns, out = cfg["ns"], cfg["out"]
    for q in cfg.get("reused_unprotected", []):
        if any(related(q, p) for p in cfg["protected"]):
            raise Refused(PREFLIGHT, f"P1 the declared reused input {q} is related to a protected path")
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
    for d in (out, cfg["stage_dir"]):
        if not under(d, ns):
            raise Refused(PREFLIGHT, f"P4 {d} is not under the namespace {ns}")
        canonical(d, "namespace dir")
        if os.listdir(d):
            raise Refused(PREFLIGHT, f"P4 {d} is not empty")
    for s in cfg["steps"]:
        if s.get("kind") not in KINDS:
            raise Refused(PREFLIGHT, f"P2 step {s.get('name')!r}: kind {s.get('kind')!r} is not one of {KINDS}")
        for p in s.get("inputs", []):
            canonical(p, f"{s['name']} input")
        for p in s.get("outputs", []):
            canonical(p, f"{s['name']} output")
            if not (under(p, out) or under(p, cfg["stage_dir"])):
                raise Refused(PREFLIGHT, f"P4 {s['name']} output {p} is not under {out} or {cfg['stage_dir']}")
            if os.path.lexists(p):
                raise Refused(PREFLIGHT, f"P4 {s['name']} output {p} already exists")
        if s.get("receipt"):
            canonical(s["receipt"], f"{s['name']} receipt")
            if not (under(s["receipt"], out) or under(s["receipt"], cfg["stage_dir"])):
                raise Refused(PREFLIGHT, f"P4 {s['name']} receipt {s['receipt']} is not under {out} or "
                                         f"{cfg['stage_dir']}")
        if s.get("kind") == "stage":
            # M7 (read b2-r1): the stage opens src and dst, so both are validated here, not only inputs/outputs
            src, dst = s.get("src"), s.get("dst")
            if dst not in s.get("outputs", []):
                raise Refused(PREFLIGHT, f"P2 {s['name']}: dst {dst!r} is not one of its declared outputs")
            if not (isinstance(src, str) and os.path.isabs(src) and "//" not in src
                    and ".." not in src.split("/") and os.path.dirname(src) == cfg["cfs_dir"]):
                raise Refused(PREFLIGHT, f"P2 {s['name']}: src {src!r} is not a literal file directly in {cfg['cfs_dir']}")
            want = f"runEventLoopOmniFold_5D_MEFHC_active_{cfg.get('endpoint')}.root"
            if os.path.basename(src) != want or os.path.basename(dst) != want or os.path.dirname(dst) != cfg["stage_dir"]:
                raise Refused(PREFLIGHT, f"P2 {s['name']}: src and dst must both be the endpoint's {want} (dst in "
                                         f"{cfg['stage_dir']})")
        for p in s.get("exempt_root_inputs", []):
            # binding 3: a staged copy, or a REUSED unprotected input declared in cfg["reused_unprotected"] (each is
            # sha-checked in-job by a verify step before use, and never protected-related)
            if not (under(p, cfg["stage_dir"]) or p in cfg.get("reused_unprotected", [])):
                raise Refused(PREFLIGHT, f"P2 {s['name']} exempt ROOT input {p} is neither a staged copy nor a "
                                         f"declared reused unprotected input")
    return rows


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
        if r.get("atime_changed") is False:
            continue
        if isinstance(r, dict) and r.get("atime_changed") is True and exempt_root_read(cfg, s, r):
            moved.append({"path": r["path"], "opener": r["opener"], "atime_ns_before": r["before"].get("atime_ns"),
                          "atime_ns_after": r["after"].get("atime_ns")})
            continue
        incident = " (a condition-(b) INCIDENT: report to cov2d at once)" if s.get("protected_reads") else ""
        raise Refused(STOP, f"the receipt {path}: a read's atime_changed is "
                            f"{r.get('atime_changed') if isinstance(r, dict) else None!r} "
                            f"({r.get('path') if isinstance(r, dict) else r!r}){incident}")
    if rec.get("atime_changed") != [m["path"] for m in moved]:
        raise Refused(STOP, f"the receipt {path}: atime_changed is {rec.get('atime_changed')!r}, not its exempt ROOT "
                            f"reads {[m['path'] for m in moved]!r}")
    if out_field:
        if not isinstance(body.get(out_field), str) or rec.get(out_field) != body.get(out_field):
            raise Refused(STOP, f"the receipt {path}: {out_field} {rec.get(out_field)!r} is not the step's printed "
                                f"{body.get(out_field)!r}")
    return digest, rec, moved


def signal_stop(s, rc):
    """The director (2026-12-04): a step killed by a signal (an OOM kill is SIGKILL; rc < 0 from subprocess, or >= 128
    through a shell) is a refusal for its family, never a partial product."""
    if rc < 0 or rc >= 128:
        sig = -rc if rc < 0 else rc - 128
        raise Refused(STOP, f"{s['name']}: killed by signal {sig} (rc {rc}; an OOM kill is SIGKILL): the family's "
                            f"products from this run are not used")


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
        rc = subprocess.run(argv, stdout=fo, stderr=fe, cwd=cwd, env=cfg_env(cfg)).returncode
    with open(se) as f:
        err = f.read()
    with open(so) as f:
        sout = f.read()
    return rc, sout, err


def verified_idents(s, produced):
    """read b3-p-r3, item 1: the identity (ino, dev, size, mtime, ctime) each declared input had when this run verified
    it; a tool reading a verified file is bracketed by that identity, as the re-dump is."""
    ver = {r["verified"]: tuple(r[k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns"))
           for r in produced.values() if r.get("verified")}
    return {p: ver[p] for p in s.get("inputs", []) if p in ver}


def check_idents(s, want, when):
    for p, b in want.items():
        st = os.lstat(p) if os.path.lexists(p) else None
        if st is None or not stat_mod.S_ISREG(st.st_mode) or \
                (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != b:
            raise Refused(STOP, f"{s['name']}: the verified input {p} changed {when}")


def step_tool(cfg, s, produced, log):
    out = cfg["out"]
    held = verified_idents(s, produced)
    if held and not s.get("receipt"):          # the director's closure review: the read-identity check needs a receipt
        raise Refused(STOP, f"{s['name']}: it reads verified inputs {sorted(held)} but declares no receipt, so the "
                            f"identity it read cannot be checked")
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
    argv = list(s["argv"])
    if s.get("unit"):
        # an equivalence unit (binding 3 section 1b): the patched member's sha comes from its patch step's checked
        # receipt (or a literal pin, for binding 1's A1), and the re-dump's from this run's redump step; never typed
        u = s["unit"]
        ps = u["patched_sha"]
        if isinstance(ps, dict):
            prev = produced.get(ps["from_step"])
            ps = prev["record"].get(ps["field"]) if prev else None
        rd = produced.get(u["redump_from"], {}).get("sha256")
        if not (is_sha(ps) and is_sha(rd)):
            raise Refused(STOP, f"{s['name']}: the unit's patched sha {ps!r} or re-dump sha {rd!r} is not available")
        argv = [ps if x == "__PATCHED_SHA__" else rd if x == "__REDUMP_SHA__" else x for x in argv]
    check_idents(s, held, "since this run verified it")
    rc, sout, err = run_proc(cfg, s, [cfg["python"], "-B", s["tool"]] + argv, s["tool_cwd"])
    log[-1]["rc"] = rc
    signal_stop(s, rc)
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
    check_idents(s, held, "while the tool read it")     # after the cov2d and atime exits, which take precedence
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
        bind_staged_reads(s, produced, rec)
        # read b3-p-r1: a receipt is evidence of a step only if it records reading every declared input
        got = {r.get("path") for r in rec.get("reads", [])}
        miss = [p for p in s.get("inputs", []) if p not in got]
        if miss:
            raise Refused(STOP, f"{s['name']}: the receipt records no read of its declared inputs {miss}")
        # read b3-p-r4 (STOP rule a): the file the tool READ is the file this run verified (a directory swapped and
        # restored around the read passes both endpoint checks, but not the identity the tool recorded)
        keys = ("ino", "dev", "size", "mtime_ns", "ctime_ns")
        for r in rec.get("reads", []):
            want = held.get(r.get("path"))
            if want is None:
                continue
            for when in ("before", "after"):
                ident_r = r.get(when) if isinstance(r.get(when), dict) else {}
                if tuple(ident_r.get(k) for k in keys) != want:
                    raise Refused(STOP, f"{s['name']}: its receipt's {when}-read identity of {r['path']} is not the "
                                        f"file this run verified")
    if s.get("require_verdict"):
        check_verdict(s, body, rec if s.get("receipt") else None)
    return body


def bind_staged_reads(s, produced, rec):
    """M7 (read b2-r2): a read of a staged copy must be of the inode the stage step created."""
    staged = {v["staged"]: v for v in produced.values() if v.get("staged")}
    for r in rec.get("reads", []):
        v = staged.get(r.get("path"))
        if v is not None and (r["before"].get("ino"), r["before"].get("dev"), r["before"].get("size")) != \
                (v["ino"], v["dev"], v["size"]):
            raise Refused(STOP, f"{s['name']}: its read of {r['path']} is not of the file the stage step wrote")


def check_verdict(s, body, rec):
    """M10 (read b2-r2): the verdict and digests come from the receipt as well as stdout, and they must agree."""
    want = s["require_verdict"]
    if rec is None:
        raise Refused(STOP, f"{s['name']}: a required verdict needs a receipt")
    if body.get("verdict") != want or rec.get("verdict") != want:
        raise Refused(STOP, f"{s['name']}: verdict {body.get('verdict')!r} (receipt {rec.get('verdict')!r}), "
                            f"not {want!r}")
    if rec.get("mode") != "cexact":                            # binding 3's equivalence units carry their own schema
        return
    trees = ("mc_signal_reco", "mc_truth_denom")
    for k in ("cv_digest", "lateral_digest"):
        d = rec.get(k)
        if not (isinstance(d, dict) and sorted(d) == sorted(trees) and d == body.get(k)
                and all(isinstance(d[t], dict) and is_sha(d[t].get("sha256")) and isinstance(d[t].get("rows"), int)
                        and d[t]["rows"] > 0 for t in trees)):
            raise Refused(STOP, f"{s['name']}: the receipt's {k} is not the printed one with both trees' digests")
    if (rec["cv_digest"] == rec["lateral_digest"]) != (want == "EQUAL"):     # read b2-r4 (ported)
        raise Refused(STOP, f"{s['name']}: verdict {want!r} contradicts the CV and lateral digests")
    paths = sorted(r.get("path") for r in rec.get("reads", []))
    if paths != sorted(s.get("inputs", [])):
        raise Refused(STOP, f"{s['name']}: the receipt reads {paths}, not exactly its inputs {sorted(s.get('inputs', []))}")


def step_stage(cfg, s, log, produced=None):
    src, dst, want = s["src"], s["dst"], s["sha256"]
    t0 = time.time()
    fi = os.open(src, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat_mod.S_ISREG(os.fstat(fi).st_mode):
            raise Refused(STOP, f"{s['name']}: {src} is not a regular file")
        fo = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        ident = os.fstat(fo)
        h, n = hashlib.sha256(), 0
        copy_ok = False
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
            # B2 (read b2-r1): the patch tool reads an unmarked omnifile's mtime to know it predates the 139.57 switch
            # (eavail_pion_mass.loop_mass_from_tfile), so the copy carries the source's mtime, as cp -p does
            src_st = os.fstat(fi)
            os.utime(fo, ns=(time.time_ns(), src_st.st_mtime_ns))
            ident = os.fstat(fo)
            copy_ok = True
        finally:
            if not copy_ok:
                # M12 (reads b2-r1, b2-r2): an I/O error leaves a partial; it is removed only if the path is still the
                # inode we created, checked and unlinked WHILE our fd holds that inode (no reuse window)
                gone = False
                try:
                    st = os.lstat(dst)
                    if (st.st_ino, st.st_dev) == (os.fstat(fo).st_ino, os.fstat(fo).st_dev):
                        os.unlink(dst)
                        gone = True
                except OSError:
                    pass
                log[-1]["partial"] = "removed" if gone else "left in place (not provably ours)"
            os.close(fo)
    finally:
        os.close(fi)
    got = h.hexdigest()
    # G6 (read b2-r1, Grok): the copy is read back from disk; its own hash must equal the source stream's
    back = sha256_nofollow(dst)
    log[-1].update({"bytes": n, "sha256": got, "readback_sha256": back, "copy_seconds": round(time.time() - t0, 1),
                    "mtime_ns_carried": src_st.st_mtime_ns})
    if back != got:
        st = os.lstat(dst)
        ours = (st.st_ino, st.st_dev) == (ident.st_ino, ident.st_dev)
        if ours:
            os.unlink(dst)
        raise Refused(STOP, f"{s['name']}: the copy read back as {back}, not the streamed {got}; the copy was "
                            f"{'removed' if ours else 'left in place (not provably ours)'}")
    if got != want:
        st = os.lstat(dst)
        ours = (st.st_ino, st.st_dev, st.st_size) == (ident.st_ino, ident.st_dev, ident.st_size)
        if ours:
            os.unlink(dst)                                     # our own copy only
        raise Refused(STOP, f"{s['name']}: {src} copied as {got}, not the recorded {want}; the copy was "
                            f"{'removed' if ours else 'left in place (not provably ours)'}")
    if produced is not None:
        produced[s["name"]] = {"staged": dst, "ino": ident.st_ino, "dev": ident.st_dev, "size": n,
                               "mtime_ns": ident.st_mtime_ns, "ctime_ns": ident.st_ctime_ns}
    return {"bytes": n, "sha256": got}


def step_unstage(cfg, s, produced, log):
    rec = produced.get(s["of_step"])
    if rec is None or rec.get("staged") != s["path"]:
        raise Refused(STOP, f"{s['name']}: {s['path']} is not the copy a clean {s['of_step']} created in this run")
    # M12 (read b2-r2): its last reader, C-EXACT, must be clean and EQUAL on this very copy
    if not any(v.get("record", {}).get("mode") == "cexact" and v["record"].get("lateral") == s["path"]
               and v["record"].get("verdict") == "EQUAL" for v in produced.values()):
        raise Refused(STOP, f"{s['name']}: no clean, EQUAL C-EXACT of {s['path']} in this run")
    try:
        st = os.lstat(s["path"])
    except FileNotFoundError:
        raise Refused(STOP, f"{s['name']}: the staged copy {s['path']} is missing") from None
    want = (rec["ino"], rec["dev"], rec["size"], rec["mtime_ns"], rec["ctime_ns"])
    if not stat_mod.S_ISREG(st.st_mode) or (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != want:
        raise Refused(STOP, f"{s['name']}: {s['path']} is not the file {s['of_step']} wrote (ino/dev/size/mtime/ctime differ)")
    os.unlink(s["path"])
    log[-1].update({"removed": s["path"], "bytes": rec["size"]})
    return {"removed": s["path"]}


def step_verify(cfg, s, produced, log):
    """read b3-p-r1 (BLOCKER 2, MAJOR 1): a reused input is declared, is not (by inode) any protected file, has one
    link, and is hashed through ONE O_NOFOLLOW fd whose fstat is the identity recorded for its consumers (unchanged
    across the hash)."""
    p, want = s["path"], s["sha256"]
    if p not in cfg.get("reused_unprotected", []):
        raise Refused(STOP, f"{s['name']}: {p} is not a declared reused unprotected input")
    try:
        st = os.lstat(p)
    except FileNotFoundError:
        raise Refused(STOP, f"{s['name']}: the reused input {p} is missing (condition (b): never a fallback)") from None
    if os.path.realpath(p) != p or not stat_mod.S_ISREG(st.st_mode):
        raise Refused(STOP, f"{s['name']}: {p} is not a regular file at its realpath")
    if st.st_nlink != 1:
        raise Refused(STOP, f"{s['name']}: {p} has {st.st_nlink} links (a hard link could be a protected file's)")
    for q in cfg["protected"]:                                # before ANY open: never a protected inode
        try:
            qs = os.lstat(q)
        except OSError:
            continue
        if (qs.st_dev, qs.st_ino) == (st.st_dev, st.st_ino):
            raise Refused(STOP, f"{s['name']}: {p} is the protected file {q} (same inode); not opened")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        f0 = os.fstat(fd)
        if (f0.st_dev, f0.st_ino) != (st.st_dev, st.st_ino):
            raise Refused(STOP, f"{s['name']}: {p} changed between its lstat and its open")
        h = hashlib.sha256()
        for b in iter(lambda: os.read(fd, 1 << 22), b""):
            h.update(b)
        f1 = os.fstat(fd)
    finally:
        os.close(fd)
    ident = lambda x: (x.st_ino, x.st_dev, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    if ident(f0) != ident(f1):
        raise Refused(STOP, f"{s['name']}: {p} changed while it was hashed")
    got = h.hexdigest()
    log[-1].update({"path": p, "sha256": got, "expect": want, "size": f0.st_size})
    if got != want:
        raise Refused(STOP, f"{s['name']}: the reused input {p} is {got}, not its pinned {want}")
    produced[s["name"]] = {"verified": p, "ino": f0.st_ino, "dev": f0.st_dev, "size": f0.st_size,
                           "mtime_ns": f0.st_mtime_ns, "ctime_ns": f0.st_ctime_ns}
    return {"verified": p}


def step_redump(cfg, s, produced, log):
    argv = s["argv"]
    flags = {}
    i = 0
    while i < len(argv):
        if not argv[i].startswith("--") or i + 1 >= len(argv):
            raise Refused(STOP, f"{s['name']}: argv is not --flag value pairs: {argv!r}")
        flags[argv[i]] = argv[i + 1]
        i += 2
    need = ("--omnifile", "--mcfile", "--axes", "--out", "--eavail-pion-mass-mev")
    miss = [f for f in need if f not in flags]
    if miss or set(flags) != set(need):
        raise Refused(STOP, f"{s['name']}: argv must be exactly {need}; lacks {miss}, extra {sorted(set(flags) - set(need))}")
    if flags["--eavail-pion-mass-mev"] != "139.57":
        raise Refused(STOP, f"{s['name']}: the re-dump must be at 139.57")
    if not under(flags["--out"], cfg["out"]) or os.path.lexists(flags["--out"]):
        raise Refused(STOP, f"{s['name']}: --out {flags['--out']} is not a new file under {cfg['out']}")
    known = {}
    for rec in produced.values():
        for key, ik in (("verified", ""), ("staged", ""), ("copy_dst", "copy_")):
            if rec.get(key):
                known[rec[key]] = tuple(rec[ik + k] for k in ("ino", "dev", "size", "mtime_ns", "ctime_ns"))
    ident = lambda x: (x.st_ino, x.st_dev, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
    before = {}
    for f in ("--omnifile", "--mcfile"):          # read b3-p-r1 MAJOR 1: full identity (an in-place rewrite moves ctime)
        p = flags[f]
        st = os.lstat(p) if os.path.lexists(p) else None
        if p not in known or st is None or not stat_mod.S_ISREG(st.st_mode) or ident(st) != known[p]:
            raise Refused(STOP, f"{s['name']}: {f} {p} is not a file this run verified or produced")
        before[p] = ident(st)
    rc, sout, err = run_proc(cfg, s, [cfg["python"], "-B", s["tool"]] + argv, s["tool_cwd"])
    log[-1]["rc"] = rc
    signal_stop(s, rc)
    for p, b in before.items():                   # and unchanged across the re-dump's read
        st = os.lstat(p) if os.path.lexists(p) else None
        if st is None or ident(st) != b:
            raise Refused(STOP, f"{s['name']}: {p} changed during the re-dump")
    if rc != 0:
        raise Refused(STOP, f"{s['name']}: the re-dump exited {rc}: " + " | ".join(err.splitlines()[-3:]))
    if not os.path.isfile(flags["--out"]):
        raise Refused(STOP, f"{s['name']}: the re-dump wrote no {flags['--out']}")
    got = sha256_nofollow(flags["--out"])
    log[-1]["sha256"] = got
    produced[s["name"]] = {"redump": flags["--out"], "sha256": got}
    return {"redump": flags["--out"], "sha256": got}


def step_dump(cfg, s, log, produced):
    argv = s["argv"]
    if argv[:1] != ["lateral"]:
        raise Refused(STOP, f"{s['name']}: argv must start with 'lateral'")
    flags = {}
    i = 1
    while i < len(argv):
        if not argv[i].startswith("--") or i + 1 >= len(argv):
            raise Refused(STOP, f"{s['name']}: argv is not --flag value pairs: {argv!r}")
        flags[argv[i]] = argv[i + 1]
        i += 2
    need = ("--omnifile", "--cv-npz", "--mcfile", "--out", "--out-bkg")
    miss = [f for f in need if f not in flags]
    if miss:
        raise Refused(STOP, f"{s['name']}: argv lacks {miss}; the protected defaults must never be reached")
    extra = [f for f in flags if f not in need]
    if extra:
        raise Refused(STOP, f"{s['name']}: argv has unexpected flags {extra}")
    for f in need:
        if not under(flags[f], cfg["ns"]):
            raise Refused(STOP, f"{s['name']}: {f} {flags[f]} is not under the namespace {cfg['ns']}")
    inputs = [flags["--omnifile"], flags["--cv-npz"], flags["--mcfile"]]
    # B6 (read b2-r1): each input must be a regular, non-link file this run produced in a clean step, by identity
    produced_files, copy_sha = {}, {}
    for rec in produced.values():
        if rec.get("staged"):
            produced_files[rec["staged"]] = (rec["ino"], rec["dev"], rec["size"], rec["mtime_ns"], rec["ctime_ns"])
        if rec.get("copy_dst"):
            produced_files[rec["copy_dst"]] = (rec["copy_ino"], rec["copy_dev"], rec["copy_size"],
                                               rec["copy_mtime_ns"], rec["copy_ctime_ns"])
            copy_sha[rec["copy_dst"]] = rec.get("copy_sha256")
    for p in inputs:
        if os.path.realpath(p) != p or p not in produced_files:
            raise Refused(STOP, f"{s['name']}: input {p} is not a file a clean earlier step of this run produced")
        st = os.lstat(p)
        # B6 (read b2-r2): ino, dev, size, mtime AND ctime (an in-place rewrite moves ctime, which no user can reset)
        if not stat_mod.S_ISREG(st.st_mode) or \
                (st.st_ino, st.st_dev, st.st_size, st.st_mtime_ns, st.st_ctime_ns) != produced_files[p]:
            raise Refused(STOP, f"{s['name']}: input {p} is not the file its producing step wrote")
        if p in copy_sha and sha256_nofollow(p) != copy_sha[p]:    # the small copies are re-hashed just before
            raise Refused(STOP, f"{s['name']}: input {p} is not at its copy receipt's sha256")
    before = {p: lstat_row(p) for p in inputs}
    rc, sout, err = run_proc(cfg, s, [cfg["python"], "-B", s["tool"]] + argv, s["tool_cwd"])
    signal_stop(s, rc)
    after = {p: lstat_row(p) for p in inputs}
    log[-1].update({"rc": rc, "input_lstat": {p: {"before": before[p], "after": after[p]} for p in inputs}})
    for p in inputs:
        if not before[p].get("exists") or any(before[p].get(k) != after[p].get(k) for k in INPUT_GUARDED):
            raise Refused(STOP, f"{s['name']}: input {p} changed during the dump ({before[p]} -> {after[p]})")
    if rc != 0:
        raise Refused(STOP, f"{s['name']}: the dump exited {rc}: " + " | ".join(err.splitlines()[-3:]))
    try:
        body = json.loads(sout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise Refused(STOP, f"{s['name']}: the dump's last stdout line is not one JSON object") from None
    got = sha256_nofollow(flags["--out"])
    if not isinstance(body, dict) or body.get("npz_sha256") != got:
        raise Refused(STOP, f"{s['name']}: printed npz_sha256 {body.get('npz_sha256') if isinstance(body, dict) else None!r}"
                            f" is not the written file's {got}")
    bgot = sha256_nofollow(flags["--out-bkg"])
    if body.get("bkg_sha256") != bgot:                         # M16 (read b2-r2): the dump's own printed bkg sha
        raise Refused(STOP, f"{s['name']}: printed bkg_sha256 {body.get('bkg_sha256')!r} is not the written bkg's {bgot}")
    produced[s["name"]] = {"dump_bkg": flags["--out-bkg"], "dump_bkg_sha256": bgot}
    return body


def step_cnull(cfg, s, log):
    got = sha256_nofollow(s["npz"])
    log[-1].update({"sha256": got, "expect": s["expect_sha256"]})
    if got != s["expect_sha256"]:
        extra = " PILOT C-NULL FAILED: STOP and report before any further staging (R2)" if cfg.get("pilot") else ""
        raise Refused(STOP, f"{s['name']}: C-NULL {s['npz']} is {got}, not the recorded {s['expect_sha256']}.{extra}")
    return {"c_null": "pass", "sha256": got}


def step_bkgrec(cfg, s, log, produced=None):
    import numpy as np
    dumped = [v["dump_bkg_sha256"] for v in (produced or {}).values() if v.get("dump_bkg") == s["bkg"]]
    if len(dumped) != 1 or sha256_nofollow(s["bkg"]) != dumped[0]:
        raise Refused(STOP, f"{s['name']}: {s['bkg']} is not the bkg a clean dump step of this run printed")
    try:
        with np.load(s["bkg"], allow_pickle=False) as z:
            if len(z.files) != len(set(z.files)):           # M16 (read b2-r2): duplicate members would collapse
                raise Refused(STOP, f"{s['name']}: {s['bkg']} has duplicate members {sorted(z.files)}")
            rec = {}
            for k in sorted(z.files):
                a = np.asarray(z[k])
                rec[k] = {"dtype": str(a.dtype), "shape": list(a.shape),
                          "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}
    except ValueError as e:                                    # e.g. an object array that would need pickle
        raise Refused(STOP, f"{s['name']}: {s['bkg']} cannot be read without pickle: {e}") from None
    if sorted(rec) != ["bkg_nd", "bkg_reco", "bkg_w", "meta"]:
        raise Refused(STOP, f"{s['name']}: {s['bkg']} holds {sorted(rec)}, not exactly bkg_nd, bkg_reco, bkg_w, meta")
    # M16 (read b2-r1): the bkg belongs to the C-NULL'd npz: its meta names that npz's sha
    with np.load(s["bkg"], allow_pickle=False) as z:
        meta_a = np.asarray(z["meta"])
        if meta_a.shape != ():                                  # N4 (read b2-r2): one text, not an array of them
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
    body = {"bkg": s["bkg"], "file_sha256": sha256_nofollow(s["bkg"]), "arrays": rec,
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
    elif k == "stage":
        body = step_stage(cfg, s, log, produced)
    elif k == "unstage":
        body = step_unstage(cfg, s, produced, log)
    elif k == "verify":
        body = step_verify(cfg, s, produced, log)
    elif k == "redump":
        body = step_redump(cfg, s, produced, log)
    elif k == "dump":
        body = step_dump(cfg, s, log, produced)
    elif k == "cnull":
        body = step_cnull(cfg, s, log)
    else:
        body = step_bkgrec(cfg, s, log, produced)
    log[-1].update({"seconds": round(time.time() - t0, 1), "end": utc()})
    return body


# B3 (read b2-r2): no startup hook, user site or foreign search path reaches a child Python
SCRUB = ("PYTHONSTARTUP", "PYTHONHOME", "PYTHONUSERBASE", "PYTHONINSPECT", "PYTHONEXECUTABLE", "PYTHONPLATLIBDIR")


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


def check_pythonpath(cfg, env):
    """B3: a PYTHONPATH entry outside the job's conda env (or empty) refuses; the effective PYTHON* set is recorded."""
    prefix = env_prefix(cfg)
    back = sorted(set(cfg.get("env", {})) & set(SCRUB))      # read b2-r4: a config may not restore a scrubbed variable
    if back:
        raise Refused(PREFLIGHT, f"P9 the config sets scrubbed variable(s) {back}")
    for c in env.get("PYTHONPATH", "").split(":") if env.get("PYTHONPATH") else []:
        if not (c and os.path.isabs(c) and under(os.path.realpath(c), prefix)):
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c!r} is not inside the job's env {prefix}")
        try:                                       # read b2-r4 (ported): a hook may be a package, .pyc or extension
            hooks = sorted(n for n in os.listdir(c) if n.split(".")[0] in ("sitecustomize", "usercustomize"))
        except FileNotFoundError:                  # an absent entry imports nothing
            hooks = []
        except OSError as e:
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c} cannot be listed: {e}") from None
        if hooks:                                  # read b3-p-r1: a startup hook would run before any tool's own code
            raise Refused(PREFLIGHT, f"P9 PYTHONPATH entry {c} holds {hooks}")
    return {k: v for k, v in sorted(env.items()) if k.startswith("PYTHON")}


def env_sha(cfg):
    """M15 (the director, 2026-12-04): the conda package set, as the sorted names of conda-meta/*.json."""
    meta = os.path.join(env_prefix(cfg), "conda-meta")
    names = sorted(n for n in os.listdir(meta) if n.endswith(".json"))
    if not names:
        raise Refused(PREFLIGHT, f"P10 {meta} lists no packages")
    return hashlib.sha256(("\n".join(names) + "\n").encode()).hexdigest(), len(names)


def load_config(path):
    with open(path) as f:
        cfg = json.load(f)
    # read b3-p-r1: a config that is not an object (or whose steps are not objects) is a config refusal, not a traceback
    if not isinstance(cfg, dict) or not isinstance(cfg.get("steps"), list) or \
            not all(isinstance(x, dict) for x in cfg["steps"]):
        raise ValueError("the config is not an object with a list of step objects")
    if cfg.get("schema") != "eavail139-b3/1":
        raise ValueError("schema")
    if not (isinstance(cfg.get("root_opener"), str) and cfg["root_opener"]):
        raise ValueError("root_opener is not a non-empty string")
    if not isinstance(cfg.get("pilot"), bool):
        raise ValueError("pilot is not a bool")
    for s in cfg.get("steps", []):
        if s.get("kind") == "stage" and not is_sha(s.get("sha256")):
            raise ValueError(f"stage step {s.get('name')}: sha256 is not 64 hex")
        if s.get("kind") == "verify" and not is_sha(s.get("sha256")):
            raise ValueError(f"verify step {s.get('name')}: sha256 is not 64 hex")
        if s.get("kind") == "cnull" and not is_sha(s.get("expect_sha256")):
            raise ValueError(f"cnull step {s.get('name')}: expect_sha256 is not 64 hex")
    return cfg


def main(argv=None, env=None, host=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    host = socket.gethostname() if host is None else host
    if len(argv) != 1:
        print("usage: eavail139_b3_job.py CONFIG")
        return USAGE
    try:
        cfg = load_config(argv[0])
    except (OSError, ValueError) as e:
        print(f"[STOP] the config: {e}")
        return USAGE
    print(f"[b3] start {utc()} host {host} job {env.get('SLURM_JOB_ID')} python {sys.version.split()[0]} "
          f"pilot {cfg['pilot']}", flush=True)
    log, produced, code = [], {}, OK
    out_ok = False                    # B1 (read b2-r1): write into out/ only after the pre-flight has validated it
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
        out_ok = True
        import numpy as _np
        import zlib as _zlib
        runtime = {"python": sys.version.split()[0], "numpy": _np.__version__,
                   "zlib_runtime": _zlib.ZLIB_RUNTIME_VERSION, "zlib_compiled": _zlib.ZLIB_VERSION}
        write_new(os.path.join(cfg["out"], "preflight.json"), json.dumps(
            {"utc": utc(), "host": host, "job": env.get("SLURM_JOB_ID"), "runtime": runtime,
             "env_sha256": esha, "env_packages": npkg, "python_env": pyenv, "protected_lstat": rows}, indent=1) + "\n")
        print(f"[b3] env-sha {esha} ({npkg} conda packages)", flush=True)
        print(f"[b3] pre-flight passed: {len(rows)} protected paths lstat'ed, none a symlink", flush=True)
        for s in cfg["steps"]:
            run_step(cfg, s, produced, log)
            print(f"[b3] {s['name']} clean ({log[-1]['seconds']} s)", flush=True)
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
            part = os.path.join(cfg["out"], "SHA256SUMS.eavail139-partial")     # read b3-p-r1: never a partial manifest
            write_new(part, "".join(rows))     # read b3-p-r2: a -partial name, which the fetch filters exclude
            os.link(part, os.path.join(cfg["out"], "SHA256SUMS"))     # read b3-p-r2: exclusive (EEXIST if one exists)
            try:                                   # read b3-p-r3: the manifest is published; the leftover -partial
                os.unlink(part)                    # name is excluded by every fetch filter, so a failed unlink is no STOP
            except OSError as e:
                print(f"[b3] note: {part} left in place: {e}", flush=True)
            print("RESULT ok " + " ".join(s["name"] for s in cfg["steps"]), flush=True)
        except (OSError, Refused, UnicodeError) as e:         # read b2-r4 (ported): an undecodable name is a STOP
            code = STOP
            print(f"[STOP] SHA256SUMS could not be written: {e!r}", flush=True)
            aux = aux_write(os.path.join(cfg["out"], "STOP.txt"), f"[STOP] SHA256SUMS could not be written: {e}\n")
            if aux:
                print(f"[STOP] {aux.strip(' |')}", flush=True)
    print(f"[b3] end {utc()} exit {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
