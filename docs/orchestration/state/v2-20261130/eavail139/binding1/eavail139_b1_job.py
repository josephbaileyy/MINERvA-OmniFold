#!/usr/bin/env python3
"""EAVAIL139 binding 1: the in-job driver (one compute job on /pscratch, in a fresh namespace).

Usage: eavail139_b1_job.py CONFIG          (CONFIG is NS/config.json; the job script checks its sha256 first)

It runs eavail139_patch.py's steps in the config's order (copy, A1 npz, A2 bank, A3 detector, size, check), after an
in-job PRE-FLIGHT, and stops fail-closed after any step that is not clean. It never opens a protected path: it only
lstats them. The tool itself reads the protected originals, under cov2d's terms.

PRE-FLIGHT (on the compute node, before the first tool step):
  P1 every one of cov2d's protected paths: lstat only, recorded; a symlink, or an lstat error other than ENOENT,
     refuses (the director, 12-01).
  P2 every planned path (outputs, ROOT inputs, npz inputs, receipts, and the clone's code files) is absolute, has no
     '//', and equals its own os.path.realpath: no symlink in any component, and its lexical ancestors are its real
     ones (the director, 12-02: V-a, V-j).
  P3 each of the clone's code files lstats as a regular file with nlink 1 and has its configured sha256 (V-c).
  P4 every output is under NS/out, NS is on /pscratch, and no output exists yet.
  P5 the node: SLURM_JOB_ID is set and the host is a compute node (the binding's pair is compute x pscratch).
  P6 the protected-list file has its configured sha256 and names exactly the configured paths.
  P7 no listed path that lstats as a file has the namespace under its directory (the tool's output fence would
     refuse every output there).
  P8 the interpreter is python 3.11.14 (cov2d, 12-02: f82440e2's measured interpreter) and is the configured python,
     which the tool steps also run under.

AFTER EACH STEP, a STOP (fail-closed) if any of these hold (cov2d, 12-01; the director, 12-02):
  - the tool exited non-zero. Exit 5 writes STOP-COV2D.txt with every [LEFT-IN-PLACE] and [COV2D] line verbatim and
    touches nothing. Exit 1 (an OSError or an uncaught error) lists the namespace (lstat only) before anything else
    and treats the outputs as unknown (V-d);
  - any [ATIME] line on stderr, whatever the receipt says;
  - stdout is not one JSON object whose atime_changed is a list; a non-empty one on a step without a receipt; or one
    that is not exactly the receipt's atime_changed;
  - a step with a receipt: the receipt is missing, not a regular file, not JSON, or has no reads; any read whose
    atime_changed is neither exactly false nor an exempt ROOT read (below); or its atime_changed list is not exactly
    the paths of its exempt ROOT reads, in order;
  - an EXEMPT ROOT read (amendment 2; the director, 12-02, after job 62433042 STOPped on one): atime_changed exactly
    true; its path EXACTLY one of the config's root_unprotected_inputs (binding 1's three declared ROOT-opened
    omnifiles, EAVAIL139-BINDING-1.md:66-68), neither a protected path nor under one; its opener exactly the config's
    root_opener (the patch tool's ROOT_OPENER); and every GUARDED field (mtime_ns, ctime_ns, size, ino, dev) present
    and equal before and after. Its move is RECORDED: the step's entry in steps.json carries root_atime_moved, and a
    "[b1] <step>: ROOT input atime moved (recorded)" line is printed. Anything else whose atime moved is a STOP;
  - the receipt's out_sha256 (or sha256) differs from the one the step printed on its own stdout (V-f).
Before a step consumes an earlier step's receipt: the receipt's sha256 now must equal the sha256 the driver took right
after the producing step (V-f), and its "out" (or "out_dir") must equal the planned absolute path (V-g). A pin given as
{"from_step", "field"} is that consumed receipt's recorded digest, which the driver writes into the pins file only after
those checks (the bank's v2 cv.npz, from A2's cv_sha256).

Every STOP line is printed as "[STOP] ..." on stdout and written to NS/out/STOP.txt. They go to cov2d and the
director verbatim at the fetch. A clean run prints one "RESULT ok" line and writes SHA256SUMS of NS/out.

Config schema eavail139-b1/2 (amendment 2), which requires root_unprotected_inputs (a list of absolute paths) and
root_opener (a string).

Exit codes: 0 every step clean; 10 pre-flight refused; 11 a STOP after a step; 15 exit 5 (STOP-COV2D);
13 an OSError exit (namespace listed); 2 usage or config.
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
GUARDED = ("mtime_ns", "ctime_ns", "size", "ino", "dev")   # as eavail139_patch.py:100; atime is the one field allowed to move


class Refused(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def utc():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_nofollow(path):
    """Our own files only (code, receipts, outputs): O_RDONLY|O_NOFOLLOW, a regular file."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat_mod.S_ISREG(os.fstat(fd).st_mode):
            raise Refused(PREFLIGHT, f"{path}: not a regular file")
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 22)
            if not b:
                return h.hexdigest()
            h.update(b)
    finally:
        os.close(fd)


def write_new(path, text):
    """Every file the driver writes: O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW, never through a link, never over a file."""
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
            "mtime_ns": st.st_mtime_ns, "nlink": st.st_nlink}


def canonical(p, what):
    """P2: absolute, no '//', and equal to its realpath (no symlink in any component)."""
    if not isinstance(p, str) or not os.path.isabs(p):
        raise Refused(PREFLIGHT, f"P2 {what} {p!r}: not an absolute path")
    if "//" in p:
        raise Refused(PREFLIGHT, f"P2 {what} {p}: contains '//'")
    if os.path.realpath(p) != p:
        raise Refused(PREFLIGHT, f"P2 {what} {p}: is not its realpath ({os.path.realpath(p)})")


def under(p, d):
    return p.startswith(d.rstrip("/") + "/")


def preflight(cfg, env, host):
    rows = []
    # P8 the interpreter (cov2d, 12-02): f82440e2 measured read_noatime under root_6_28's python 3.11.14; any other
    # version STOPs before step 1, and the tool runs under this same interpreter
    if platform.python_version() != cfg["python_version"]:
        raise Refused(PREFLIGHT, f"P8 python {platform.python_version()} is not {cfg['python_version']}")
    if os.path.realpath(sys.executable) != os.path.realpath(cfg["python"]):
        raise Refused(PREFLIGHT, f"P8 the driver runs under {sys.executable}, not {cfg['python']}")
    # P5 the node
    if not env.get("SLURM_JOB_ID"):
        raise Refused(PREFLIGHT, "P5 not inside a Slurm job (SLURM_JOB_ID unset)")
    if not host.startswith(cfg["compute_host_prefix"]):
        raise Refused(PREFLIGHT, f"P5 host {host!r} is not a compute node ({cfg['compute_host_prefix']}*)")
    # P1 cov2d's protected paths: lstat only
    for p in cfg["protected"]:
        try:
            r = lstat_row(p)
        except OSError as e:
            raise Refused(PREFLIGHT, f"P1 protected {p}: lstat failed ({e})") from None
        if r.get("type") == "link":
            raise Refused(PREFLIGHT, f"P1 protected {p} is a symlink")
        rows.append(r)
        # P7 the tool's output fence refuses every output under the directory that holds a listed file, at any depth:
        # refuse here, before any read, if the namespace is there
        if r.get("type") == "file" and under(cfg["ns"], os.path.dirname(p)):
            raise Refused(PREFLIGHT, f"P7 the namespace {cfg['ns']} is under the directory that holds the listed "
                                     f"file {p}")
    # P6 the protected-list file the tool is given
    pl = cfg["protected_list_file"]
    canonical(pl, "protected-list file")
    if sha256_nofollow(pl) != cfg["protected_list_sha256"]:
        raise Refused(PREFLIGHT, f"P6 {pl} is not at its configured sha256")
    with open(pl) as f:
        listed = [x.split("#", 1)[0].strip() for x in f]              # as the tool's load_protected parses it
        listed = [x for x in listed if x]
    if listed != cfg["protected"]:
        raise Refused(PREFLIGHT, "P6 the protected-list file does not name exactly the configured paths")
    # P3 the clone's code files
    for p, want in sorted(cfg["code"].items()):
        canonical(p, "code file")
        st = os.lstat(p)
        if not stat_mod.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise Refused(PREFLIGHT, f"P3 code file {p}: not a regular file with one link")
        if sha256_nofollow(p) != want:
            raise Refused(PREFLIGHT, f"P3 code file {p}: not at its configured sha256")
    # P2 and P4: every planned path
    ns, out = cfg["ns"], cfg["out"]
    canonical(ns, "namespace")
    if not under(ns, cfg["pscratch_root"]):
        raise Refused(PREFLIGHT, f"P4 the namespace {ns} is not under {cfg['pscratch_root']}")
    if not under(out, ns):
        raise Refused(PREFLIGHT, f"P4 the output dir {out} is not under the namespace {ns}")
    canonical(out, "output dir")
    if os.listdir(out):
        raise Refused(PREFLIGHT, f"P4 the output dir {out} is not empty")
    for s in cfg["steps"]:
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
    return rows


def ns_listing(ns):
    """V-d: what is in the namespace, by lstat only (never following a link), before anything else is done."""
    rows = []
    for top, dirs, files in os.walk(ns, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d != "deploy")
        for n in sorted(dirs + files):
            rows.append(lstat_row(os.path.join(top, n)))
    return rows


def exempt_root_read(cfg, r):
    """Amendment 2: a ROOT read of one of binding 1's declared unprotected omnifiles may move atime, and nothing else may.
    All must hold: the exact declared path, neither a protected path nor under a protected directory (cov2d, 12-02),
    the exact ROOT opener, every GUARDED field unchanged."""
    p = r.get("path")
    if not isinstance(p, str) or p not in cfg["root_unprotected_inputs"]:
        return False
    if any(p == q or p.startswith(q.rstrip("/") + "/") for q in cfg["protected"]):     # a protected path or under one
        return False
    if r.get("opener") != cfg["root_opener"]:
        return False
    b, a = r.get("before"), r.get("after")
    if not (isinstance(b, dict) and isinstance(a, dict)):
        return False
    return all(k in b and k in a and b[k] == a[k] for k in GUARDED)


def receipt_checks(cfg, path, body, out_field):
    """The step's receipt: present, a regular file, JSON, no atime moved in any read, and the digest it records equal
    to the one the step printed on stdout (V-f). Returns its sha256, taken here (the producer's own record of it)."""
    try:
        st = os.lstat(path)
    except FileNotFoundError:
        raise Refused(STOP, f"the receipt {path} is missing") from None
    if not stat_mod.S_ISREG(st.st_mode):
        raise Refused(STOP, f"the receipt {path} is not a regular file")
    digest = sha256_nofollow(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd) as f:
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
        if isinstance(r, dict) and r.get("atime_changed") is False:
            continue
        if isinstance(r, dict) and r.get("atime_changed") is True and exempt_root_read(cfg, r):
            moved.append({"path": r["path"], "opener": r["opener"], "atime_ns_before": r["before"].get("atime_ns"),
                          "atime_ns_after": r["after"].get("atime_ns")})
            continue
        raise Refused(STOP, f"the receipt {path}: a read's atime_changed is "
                            f"{r.get('atime_changed') if isinstance(r, dict) else None!r} ({r.get('path') if isinstance(r, dict) else r!r})")
    if rec.get("atime_changed") != [m["path"] for m in moved]:
        raise Refused(STOP, f"the receipt {path}: atime_changed is {rec.get('atime_changed')!r}, not its exempt ROOT "
                            f"reads {[m['path'] for m in moved]!r}")
    if out_field:
        if not isinstance(body.get(out_field), str) or rec.get(out_field) != body.get(out_field):
            raise Refused(STOP, f"the receipt {path}: {out_field} {rec.get(out_field)!r} is not the step's printed "
                                f"{body.get(out_field)!r}")
    return digest, rec, moved


def run_step(cfg, s, produced, log):
    """One tool invocation. Returns the stdout body. Raises Refused on every STOP condition."""
    out = cfg["out"]
    # before consuming an earlier receipt: unchanged since its producer ran (V-f), and for the planned path (V-g)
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
    # the pins file: the configured shas; {"receipt": path} for this job's own npz outputs; and a literal sha the driver
    # takes from an earlier step's checked receipt ({"from_step": name, "field": key}; the director, 12-02: the bank's
    # v2 cv.npz, from A2's cv_sha256)
    if s.get("pins") is not None:
        pins = {}
        for k, v in s["pins"].items():
            if isinstance(v, dict) and set(v) == {"from_step", "field"}:
                prev = produced.get(v["from_step"])
                if prev is None or v["from_step"] not in [d["step"] for d in s.get("consumes", [])]:
                    raise Refused(STOP, f"{s['name']}: the pin for {k} needs {v['from_step']}'s checked receipt")
                got = prev["record"].get(v["field"])
                if not (isinstance(got, str) and len(got) == 64 and all(c in "0123456789abcdef" for c in got)):
                    raise Refused(STOP, f"{s['name']}: {v['from_step']}'s {v['field']} {got!r} is not a sha256")
                v = got
            pins[k] = v
        write_new(s["pins_file"], json.dumps(pins, indent=1, sort_keys=True) + "\n")
    argv = [cfg["python"], "-B", cfg["tool"]] + s["argv"]
    so, se = os.path.join(out, f"{s['name']}.stdout.txt"), os.path.join(out, f"{s['name']}.stderr.txt")
    t0 = time.time()
    with open(os.open(so, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "w") as fo, \
            open(os.open(se, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644), "w") as fe:
        rc = subprocess.run(argv, stdout=fo, stderr=fe, cwd=cfg["tool_cwd"], env=cfg_env(cfg)).returncode
    log.append({"step": s["name"], "rc": rc, "seconds": round(time.time() - t0, 1), "end": utc()})
    with open(se) as f:
        err = f.read()
    with open(so) as f:
        sout = f.read()
    if rc == 5:
        lines = [x for x in err.splitlines() if x.startswith("[LEFT-IN-PLACE]") or x.startswith("[COV2D]")]
        write_new(os.path.join(out, "STOP-COV2D.txt"), "\n".join(lines) + "\n")
        raise Refused(COV2D, f"{s['name']}: exit 5; send STOP-COV2D.txt's lines to cov2d and the director verbatim, "
                             f"and touch none of those files: " + " | ".join(lines))
    if rc == 1:
        write_new(os.path.join(out, "NS-LISTING.json"), json.dumps(ns_listing(cfg["ns"]), indent=1) + "\n")
        raise Refused(OSERR, f"{s['name']}: exit 1 (an OSError or an uncaught error): the outputs are unknown; the "
                             f"namespace is listed in NS-LISTING.json")
    atime = [x for x in err.splitlines() if x.startswith("[ATIME]")]
    if atime:
        raise Refused(STOP, f"{s['name']}: " + " | ".join(atime))
    if rc != 0:
        raise Refused(STOP, f"{s['name']}: the tool exited {rc}: " + " | ".join(err.splitlines()[-3:]))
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
        digest, rec, moved = receipt_checks(cfg, s["receipt"], body, s.get("out_field"))
        if body["atime_changed"] != rec["atime_changed"]:
            raise Refused(STOP, f"{s['name']}: stdout's atime_changed {body['atime_changed']!r} is not the receipt's "
                                f"{rec['atime_changed']!r}")
        produced[s["name"]] = {"receipt": s["receipt"], "receipt_sha256": digest, "record": rec}
        if moved:
            log[-1]["root_atime_moved"] = moved
            for m in moved:
                print(f"[b1] {s['name']}: ROOT input atime moved (recorded; declared unprotected): {m['path']} "
                      f"{m['atime_ns_before']} -> {m['atime_ns_after']}", flush=True)
    return body


def cfg_env(cfg):
    env = dict(os.environ)
    env.update(cfg.get("env", {}))
    return env


def main(argv=None, env=None, host=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    env = os.environ if env is None else env
    host = socket.gethostname() if host is None else host
    if len(argv) != 1:
        print("usage: eavail139_b1_job.py CONFIG")
        return USAGE
    try:
        with open(argv[0]) as f:
            cfg = json.load(f)
        if cfg.get("schema") != "eavail139-b1/2":
            raise ValueError("schema")
        roots = cfg.get("root_unprotected_inputs")
        if not (isinstance(roots, list) and all(isinstance(x, str) and os.path.isabs(x) for x in roots)):
            raise ValueError("root_unprotected_inputs is not a list of absolute paths")
        if not (isinstance(cfg.get("root_opener"), str) and cfg["root_opener"]):
            raise ValueError("root_opener is not a non-empty string")
    except (OSError, ValueError) as e:
        print(f"[STOP] the config: {e}")
        return USAGE
    print(f"[b1] start {utc()} host {host} job {env.get('SLURM_JOB_ID')} python {sys.version.split()[0]}", flush=True)
    log, produced, code = [], {}, OK
    try:
        rows = preflight(cfg, env, host)
        write_new(os.path.join(cfg["out"], "preflight.json"), json.dumps(
            {"utc": utc(), "host": host, "protected_lstat": rows}, indent=1) + "\n")
        print(f"[b1] pre-flight passed: {len(rows)} protected paths lstat'ed, none a symlink", flush=True)
        for s in cfg["steps"]:
            run_step(cfg, s, produced, log)
            print(f"[b1] {s['name']} clean ({log[-1]['seconds']} s)", flush=True)
    except Refused as e:
        code = e.code
        line = f"[STOP] {e}"
        print(line, flush=True)
        try:
            write_new(os.path.join(cfg["out"], "STOP.txt"), line + "\n")
        except OSError as e2:
            print(f"[STOP] STOP.txt could not be written: {e2}", flush=True)
    try:
        write_new(os.path.join(cfg["out"], "steps.json"), json.dumps(log, indent=1) + "\n")
    except OSError as e:
        print(f"[STOP] steps.json could not be written: {e}", flush=True)
        code = code or STOP
    if code == OK:
        names = sorted(n for n in os.listdir(cfg["out"]) if n != "SHA256SUMS")
        rows = [f"{sha256_nofollow(os.path.join(cfg['out'], n))}  {n}\n" for n in names
                if stat_mod.S_ISREG(os.lstat(os.path.join(cfg["out"], n)).st_mode)]
        write_new(os.path.join(cfg["out"], "SHA256SUMS"), "".join(rows))
        print("RESULT ok " + " ".join(s["name"] for s in cfg["steps"]), flush=True)
    print(f"[b1] end {utc()} exit {code}", flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
