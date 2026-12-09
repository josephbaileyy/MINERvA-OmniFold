"""The §8 lateral re-dump's job driver: the ten endpoint dumps, then the ten re-unfolds under the data wrapper, then
their repeat on another node.

    python3 -I -B run_latredump.py --pass preflight --wrapper W --producer PROD --table T.json:SHA
    python3 -I -B run_latredump.py --pass dump     --wrapper W --producer PROD --table T.json:SHA --root PW/dump
    python3 -I -B run_latredump.py --pass dump-one --wrapper W --producer PROD --table T.json:SHA --root PW/dump \\
        --endpoint E                                     (one srun step of the dump pass)
    python3 -I -B run_latredump.py --pass main     --wrapper W --producer PROD --table T.json:SHA --dumps PW/dump \\
        --root PW/main
    python3 -I -B run_latredump.py --pass repeat   --wrapper W --producer PROD --table T.json:SHA --dumps PW/dump \\
        --main-root PW/main --root PW/repeat

PREFLIGHT (at login before any sbatch, and at the start of every pass): the table is the one named by its sha256 and
lists exactly the ten endpoints; the producer clone hashes to the table's dumper and code digests; every reference in
the wrapper checkout hashes to its pin; every absolute path an endpoint names (its argv with the placeholders filled
by inert names, its reads) is tested against the 36 cov2d protected paths of the pinned fence and for a `.tape`
component BEFORE anything is opened; the staged --cv-npz has its receipt's size and mtime_ns (lstat). The preflight
never touches CFS, not even by a metadata lookup: a path under /global/cfs, the table's CFS directory or the --mcfile
is fenced LEXICALLY only (no realpath, stat or open; codex read 1, BLOCKER 1). The CFS sources are resolved, fenced
and read only by the dump steps, on compute nodes (cov2d, 2026-12-09: the ten active files and the --mcfile copy are
not protected; login x CFS is never used).

DUMP-ONE (§8 (i)-(iii), on a compute node): the fence again, with realpath, on every path it will touch (its argv,
its inputs, its root); its argv must name exactly the table's source, --cv-npz, --mcfile and outputs (the argv it
runs is checked against the pins it hashes; codex read 1, MAJOR 5); stat the CFS source; hash it, the --mcfile and the
--cv-npz against their pins (a mismatch refuses before the dumper runs); run `s5p_input_dumps.py lateral` from the producer clone under its
own import guard (mnv_guarded_run.py, as s5c_array.sh ran it); stat the source again (recorded, not a gate: cov2d);
hash both outputs. (i) PASS when the dumper exits 0, which it does only after its own CV checks (measured and flux,
s5p_input_dumps.py:164-166), and its printed digests equal the measured ones. (ii) the new signal sha256 against the
latunf pin, MEASURED: `equal` is reported, never required. (iii) the background sha256 likewise; it is expected to
differ (its meta records the omnifile path and elapsed time) and is bound by (iv).

MAIN (§8 (iv), on a GPU node, at the production packing): the dump pass's record must be PASS; every dump output is
re-hashed against it. Each endpoint's argv.json is its committed latunf template with {DUMPS}, {NPZ_SHA} and
{BKG_SHA} filled from that record (written once, exclusively). One kinematics table per dump (declaration §3.1), then
the ten re-unfolds under ensemble_data.py at the producer's code set. Each dump output is lstat'd (a regular file,
not a symlink) and fenced with realpath before it is hashed. (iv) PASS when the wrapper's verdict is PASS, its C-BIND
passed with captured_equals_remade and captured_shape_equals_remade both true, its relaxed input pins are EXACTLY the
lateral pins whose measured digest differs from the committed one (input_npz_sha256, bkg_dump_sha256), each from that
committed digest to the measured one, AND this driver's own comparison finds the one product's xsec_flat and shape
equal to the committed reference's bit for bit, with dtype and shape (codex read 1, BLOCKER 2).

REPEAT (C-REPEAT, declaration §6, on ANOTHER node): the main pass's record must be a PASS (pass_all, and every
endpoint's step rc 0 and (iv) PASS) before any GPU work (codex read 1, MAJOR 4); its tables and argv files are
re-hashed against its record; the ten re-unfolds run again; each pair passes ensemble_common.check_rerun and every column and side file is
equal bit for bit.

Steps run in waves of LANES as `srun --exact` steps. A failed endpoint is reported, never repaired or retried. Exit 0
only if every endpoint passed; 2 on a refusal before work; 3 on a failed endpoint.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "ensemble-latredump-tables/1"
ENDPOINTS = ("BeamAngleX_0", "BeamAngleX_1", "BeamAngleY_0", "BeamAngleY_1", "MuonResolution_0", "MuonResolution_1",
             "Muon_Energy_MINERvA_0", "Muon_Energy_MINERvA_1", "Muon_Energy_MINOS_0", "Muon_Energy_MINOS_1")
LANES = 4
#: the original lateral dumps ran with 16 CPUs and 110G (s5p/queues/s3-cpu.q:2); four lanes fit one CPU node
SRUN_DUMP = ["srun", "--exact", "-n1", "-c", "64", "--mem", "110G"]
#: the pilot's production packing, 4 lanes x 32 CPUs on one GPU node (declaration §6)
SRUN_GPU = ["srun", "--exact", "-n1", "-c", "32", "--mem", "56G"]
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
PLACEHOLDER = re.compile(r"\{[A-Z_]+\}")
TAPE_COMPONENT = re.compile(r"(^|/)\.tape(/|$)")
CFS = "/global/cfs"
DUMP_FLAGS = ("--omnifile", "--cv-npz", "--mcfile", "--out", "--out-bkg")
DUMMIES = {"DUMPS": "/DUMPS", "NPZ_SHA": "0" * 64, "BKG_SHA": "0" * 64, "W": "/W"}


class Refused(Exception):
    pass


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


def write_x(path, obj):
    with open(path, "x") as fh:
        fh.write(json.dumps(obj, indent=1, sort_keys=True) + "\n")


def load_table(spec):
    path, sep, digest = spec.rpartition(":")
    if not sep or not HEX64.fullmatch(digest):
        raise Refused(f"--table {spec}: expected PATH:SHA256")
    raw = Path(path).read_bytes()                     # hashed and parsed from the same bytes
    if hashlib.sha256(raw).hexdigest() != digest:
        raise Refused(f"{path} is not {digest}")
    table = json.loads(raw)
    if table.get("schema") != SCHEMA:
        raise Refused(f"{path}: schema {table.get('schema')!r}")
    names = [e["endpoint"] for e in table["endpoints"]]
    if names != list(ENDPOINTS):
        raise Refused(f"the table's endpoints {names} are not the ten of §8, in order")
    if not HEX40.fullmatch(table["producer_commit"]):
        raise Refused("the table's producer commit is not 40 hex")
    return table, {"path": str(Path(path).resolve()), "sha256": digest}


def fill(tokens, values):
    out = []
    for tok in tokens:
        for key, value in values.items():
            tok = tok.replace("{" + key + "}", str(value))
        if PLACEHOLDER.search(tok):
            raise Refused(f"unfilled placeholder in {tok}")
        out.append(tok)
    return out


def fence_roots(wrapper, fence):
    raw = (Path(wrapper) / fence["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != fence["sha256"]:
        raise Refused(f"the fence {fence['path']} is not {fence['sha256']}")
    roots = [r.rstrip("/") for r in json.loads(raw)["cov2d_protected_paths"]]
    if len(roots) != 36:
        raise Refused(f"the fence lists {len(roots)} protected paths, not 36")
    return roots


def fenced(path, roots, touch=True):
    """Lexical (abspath) always; with ``touch``, the realpath too, which looks the path up on its filesystem."""
    for cand in {os.path.abspath(path), *([os.path.realpath(path)] if touch else [])}:
        cand = cand.rstrip("/")
        if any(cand == r or cand.startswith(r + "/") for r in roots):
            return True
    return False


def under(path, prefixes):
    v = os.path.abspath(path).rstrip("/")
    return any(v == p.rstrip("/") or v.startswith(p.rstrip("/") + "/") for p in prefixes)


def resolve_outside(name, path, lexical):
    """realpath one component at a time, never looking up a path spelled under ``lexical`` (codex delta read, BLOCKER 1):
    each component is checked by its spelling BEFORE it is lstat-ed, and a symbolic link is read (readlink, never
    followed) and its target walked the same way. Refuses the first time resolution would reach a lexical path. A
    component that does not exist ends the walk (nothing beyond it can be looked up)."""
    todo, cur, hops = list(Path(os.path.abspath(path)).parts[1:]), "/", 0
    while todo:
        comp = todo.pop(0)
        if comp in ("", "."):
            continue
        nxt = os.path.dirname(cur) if comp == ".." else os.path.join(cur, comp)
        if under(nxt, lexical):
            raise Refused(f"{name}: {path} resolves through {nxt}, which the login preflight never looks up (CFS)")
        try:
            st = os.lstat(nxt)
        except FileNotFoundError:
            return os.path.join(nxt, *todo)
        if stat.S_ISLNK(st.st_mode):
            hops += 1
            if hops > 40:
                raise Refused(f"{name}: {path}: too many symbolic links")
            target = os.readlink(nxt)
            todo = list(Path(target).parts[1:] if target.startswith("/") else Path(target).parts) + todo
            cur = "/" if target.startswith("/") else cur
        else:
            cur = nxt
    return cur


def check_path(name, path, roots, lexical=()):
    """The fence and the .tape rule for one token (or the value of ``--flag=value``). A path under one of ``lexical``
    is checked by its spelling only: nothing on its filesystem is looked up (login x CFS)."""
    for v in {path, path.split("=", 1)[-1]}:
        touch = v.startswith("/") and not under(v, lexical)
        if touch and lexical:
            resolve_outside(name, v, lexical)     # before realpath: a link into a lexical (CFS) path is refused unread
        if TAPE_COMPONENT.search(v) or (touch and TAPE_COMPONENT.search(os.path.realpath(v))):
            raise Refused(f"{name}: {v} names a .tape path (the blinding rule)")
        if v.startswith("/") and fenced(v, roots, touch):
            raise Refused(f"{name}: {v} lies under a cov2d protected path")


def cfs_prefixes(table):
    """The paths the login preflight never looks up: CFS, the table's CFS copy directory and the --mcfile copy."""
    return (CFS, table["cfs_dir"], table["mcfile"]["path"])


def preflight(table, a):
    for name, p in (("--wrapper", a.wrapper), ("--producer", a.producer)):
        resolve_outside(name, p, cfs_prefixes(table))       # before resolve(): neither checkout may lead into CFS
    wrapper, prod = Path(a.wrapper).resolve(), Path(a.producer).resolve()
    roots = fence_roots(wrapper, table["fence"])
    if sha256_file(prod / table["dumper"]["path"]) != table["dumper"]["sha256"]:
        raise Refused(f"the producer clone's {table['dumper']['path']} is not {table['dumper']['sha256']}")
    for rel, digest in sorted(table["code_sha256"].items()):
        if sha256_file(prod / rel) != digest:
            raise Refused(f"the producer clone's {rel} is not {digest}")
    for path in (prod / "nd-unfolding/mnv_guarded_run.py", wrapper / table["wrapper"]):
        if not path.is_file():
            raise Refused(f"no {path}")
    if sha256_file(wrapper / table["roster"]["path"]) != table["roster"]["sha256"]:
        raise Refused("the wrapper checkout's roster is not the pinned one")
    checked = 0
    for e in table["endpoints"]:
        name = e["endpoint"]
        if sha256_file(wrapper / e["reference"]["path"]) != e["reference"]["sha256"]:
            raise Refused(f"{name}: the reference in the wrapper checkout is not {e['reference']['sha256']}")
        for tok in [*fill(e["dump"]["argv"], DUMMIES), *fill(e["unfold"]["argv"], DUMMIES),
                    e["source"]["path"], table["mcfile"]["path"], table["cv_npz"]["path"]]:
            check_path(name, tok, roots, cfs_prefixes(table))
            checked += 1
        if not e["source"]["path"].startswith(table["cfs_dir"] + "/"):
            raise Refused(f"{name}: the source is not in the recorded CFS copy directory")
        dump_argv(e, table, Path("/DUMPS"))          # the argv names exactly the pinned paths (checked by spelling)
    for path in (a.root, getattr(a, "dumps", None), getattr(a, "main_root", None)):
        if path is not None:
            check_path("root", str(Path(path).resolve()), roots)
    cv = table["cv_npz"]
    resolve_outside("cv_npz", cv["path"], cfs_prefixes(table))    # checked above too; the lstat below follows links
    st = os.lstat(cv["path"])
    if (st.st_size, st.st_mtime_ns) != (cv["size"], cv["mtime_ns"]):
        raise Refused(f"{cv['path']} is not the receipted file (size or mtime_ns differs)")
    return roots, checked


def dump_argv(e, table, dumps):
    """The endpoint's dump argv, filled, after checking that it is ``lateral`` and exactly DUMP_FLAGS, once each, naming
    the table's source, --cv-npz, --mcfile and the two outputs under ``dumps``."""
    argv = fill(e["dump"]["argv"], {"DUMPS": dumps})
    flags, values = argv[1::2], argv[2::2]
    want = {"--omnifile": e["source"]["path"], "--cv-npz": table["cv_npz"]["path"], "--mcfile": table["mcfile"]["path"],
            "--out": str(Path(dumps) / e["dump"]["outputs"][0]), "--out-bkg": str(Path(dumps) / e["dump"]["outputs"][1])}
    if argv[:1] != ["lateral"] or len(argv) != 1 + 2 * len(DUMP_FLAGS) or sorted(flags) != sorted(DUMP_FLAGS) \
            or dict(zip(flags, values)) != want:
        raise Refused(f"{e['endpoint']}: the dump argv is not lateral with exactly the table's source, --cv-npz, "
                      "--mcfile and outputs")
    return argv


def stat_row(path):
    st = os.stat(path)
    return {"size": st.st_size, "mtime_ns": st.st_mtime_ns, "atime_ns": st.st_atime_ns, "ctime_ns": st.st_ctime_ns,
            "ino": st.st_ino, "mode": oct(st.st_mode & 0o7777)}


def last_json(path):
    for line in reversed(Path(path).read_text(errors="replace").splitlines()):
        if line.strip():
            try:
                value = json.loads(line)
            except ValueError:
                return None
            return value if isinstance(value, dict) else None
    return None


def bkg_meta(path):
    import numpy as np
    with np.load(path, allow_pickle=False) as z:
        meta = json.loads(str(z["meta"]))
    return {k: meta.get(k) for k in ("schema", "omnifile", "npz", "npz_sha256", "code_sha256", "cv_npz", "seconds")}


def dump_one(table, a):
    e = next((x for x in table["endpoints"] if x["endpoint"] == a.endpoint), None)
    if e is None:
        raise Refused(f"no endpoint {a.endpoint}")
    root = Path(a.root).resolve()
    dumps, logs = root / "dumps", root / "logs"
    rec = {"endpoint": a.endpoint, "start_utc": now(), "node": os.environ.get("SLURMD_NODENAME"),
           "slurm_job": os.environ.get("SLURM_JOB_ID"), "slurm_step": os.environ.get("SLURM_STEP_ID"),
           "hostname": socket.gethostname()}
    record = root / "records" / f"{a.endpoint}.json"
    src, mc, cv = e["source"], table["mcfile"], table["cv_npz"]
    try:
        roots = fence_roots(Path(a.wrapper).resolve(), table["fence"])          # on the compute node: with realpath
        argv = dump_argv(e, table, dumps)
        for tok in [*argv, str(root), src["path"], mc["path"], cv["path"]]:
            check_path(a.endpoint, tok, roots)
        rec["fence_checked"] = True
        rec["source_before"] = stat_row(src["path"])
        started = time.monotonic()
        rec["input_sha256"] = {p["path"]: sha256_file(p["path"]) for p in (src, mc, cv)}
        rec["seconds_hash"] = round(time.monotonic() - started, 3)
        for p in (src, mc, cv):
            if rec["input_sha256"][p["path"]] != p["sha256"]:
                raise Refused(f"C-INPUT: {p['path']} is {rec['input_sha256'][p['path']]}, not its pin {p['sha256']}")
        outs = [dumps / n for n in e["dump"]["outputs"]]
        for out in outs:
            if os.path.lexists(out):
                raise Refused(f"C-FRESH: {out} exists")
        prod = Path(a.producer).resolve()
        cmd = [a.python, "-B", str(prod / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(prod),
               "--inventory", str(root / "inventory" / f"{a.endpoint}.jsonl"), "--label", f"latredump:{a.endpoint}",
               "--", str(prod / table["dumper"]["path"]), *argv]
        rec["cmd"] = cmd
        started = time.monotonic()
        with open(logs / f"{a.endpoint}.dumper.out", "x") as out, open(logs / f"{a.endpoint}.dumper.err", "x") as err:
            rc = subprocess.run(cmd, cwd=prod, stdin=subprocess.DEVNULL, stdout=out, stderr=err).returncode
        rec.update(dumper_rc=rc, seconds_dump=round(time.monotonic() - started, 3))
        rec["source_after"] = stat_row(src["path"])
        rec["source_atime_moved"] = rec["source_after"]["atime_ns"] != rec["source_before"]["atime_ns"]
        said = last_json(logs / f"{a.endpoint}.dumper.out") or {}

        def output_sha(n):                      # only after rc 0; regular and fenced with realpath before it is opened
            path = dumps / n
            if rc != 0 or not os.path.lexists(path):
                return None
            check_path(a.endpoint, str(path), roots)
            if not stat.S_ISREG(os.lstat(path).st_mode):
                raise Refused(f"{path} is not a regular file (a symlink?)")
            return sha256_file(path)
        new = {n: output_sha(n) for n in e["dump"]["outputs"]}
        npz, bkg = (new[n] for n in e["dump"]["outputs"])
        rec["outputs_sha256"] = new
        rec["test_i"] = {"dumper_rc": rc, "printed": {"npz_sha256": said.get("npz_sha256"),
                                                     "bkg_sha256": said.get("bkg_sha256")},
                         "pass": bool(rc == 0 and npz and bkg and said.get("npz_sha256") == npz
                                      and said.get("bkg_sha256") == bkg)}
        rec["test_ii"] = {"pin": e["dump"]["old_npz_sha256"], "new": npz, "equal": npz == e["dump"]["old_npz_sha256"],
                          "rule": "measured and reported, not presupposed (§8 (ii))"}
        rec["test_iii"] = {"pin": e["dump"]["old_bkg_sha256"], "new": bkg, "equal": bkg == e["dump"]["old_bkg_sha256"],
                           "rule": "expected to differ; bound by (iv) (§8 (iii))"}
        if rec["test_i"]["pass"]:
            rec["test_iii"]["meta"] = meta = bkg_meta(dumps / e["dump"]["outputs"][1])
            if meta["npz_sha256"] != npz:
                rec["test_i"].update({"pass": False, "error": "the background meta names another signal npz"})
        rec["verdict"] = "PASS" if rec["test_i"]["pass"] else "FAIL"
    except (Refused, OSError, ValueError, KeyError) as exc:
        rec.update(verdict="STOP", error=str(exc))
    rec["end_utc"] = now()
    write_x(record, rec)
    print(json.dumps({"endpoint": a.endpoint, "verdict": rec["verdict"]}), flush=True)
    return 0 if rec["verdict"] == "PASS" else 3


def launch(argv, log):
    out = open(log.with_suffix(".out"), "x")
    err = open(log.with_suffix(".err"), "x")
    return subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err), (out, err)


def waves(jobs, srun, logs):
    """jobs: [(name, argv)]; runs them LANES at a time; returns {name: (rc, seconds, start, end, argv)}."""
    done = {}
    for i in range(0, len(jobs), LANES):
        running = []
        for name, argv in jobs[i:i + LANES]:
            full = [*srun, *(["--job-name", name] if srun else []), *argv]
            proc, files = launch(full, logs / name)
            running.append((name, full, proc, files, time.monotonic(), now()))
        for name, full, proc, files, started, start_utc in running:
            rc = proc.wait()
            for fh in files:
                fh.close()
            done[name] = {"rc": rc, "seconds": round(time.monotonic() - started, 3), "start_utc": start_utc,
                          "end_utc": now(), "argv": full}
        print(f"wave {i // LANES + 1}: " + " ".join(f"{n}=rc{done[n]['rc']}" for n, *_ in running), flush=True)
    return done


def new_root(path, subdirs):
    root = Path(path)
    if os.path.lexists(root):
        raise Refused(f"{root} exists: a pass root is never reused")
    root.mkdir(parents=True)
    for sub in subdirs:
        (root / sub).mkdir()
    return root.resolve()


def base_record(which, table, ref):
    return {"schema": "ensemble-latredump-run/1", "pass": which, "table": ref, "producer_commit": table["producer_commit"],
            "slurm_job": os.environ.get("SLURM_JOB_ID"), "node": os.environ.get("SLURMD_NODENAME"),
            "hostname": socket.gethostname(), "python": sys.version.split()[0], "start_utc": now(), "endpoints": {}}


def dump_pass(table, ref, a):
    root = new_root(a.root, ("dumps", "records", "logs", "inventory", "steps"))
    record = base_record("dump", table, ref)
    me = Path(__file__).resolve()
    jobs = [(e, [a.python, "-I", "-B", str(me), "--pass", "dump-one", "--wrapper", str(a.wrapper), "--producer",
                 str(a.producer), "--table", a.table, "--root", str(root), "--endpoint", e]) for e in ENDPOINTS]
    steps = waves(jobs, a.srun_dump, root / "steps")
    ok = True
    for e in ENDPOINTS:
        path = root / "records" / f"{e}.json"
        row = json.loads(path.read_text()) if path.is_file() else {"verdict": None, "error": "no record"}
        row["step"] = steps[e]
        record["endpoints"][e] = row
        ok &= steps[e]["rc"] == 0 and row.get("verdict") == "PASS"
    record.update(pass_all=ok, end_utc=now(),
                  summary={e: {k: record["endpoints"][e].get(t, {}).get(k) for t, k in
                               (("test_i", "pass"), ("test_ii", "equal"), ("test_iii", "equal"))}
                           for e in ENDPOINTS})
    write_x(root / "dump-run.json", record)
    print(f"dump: {'PASS' if ok else 'FAIL'}", flush=True)
    return 0 if ok else 3


def read_dumps(table, ref, dumps, roots):
    rec = json.loads((Path(dumps) / "dump-run.json").read_text())
    if rec.get("pass") != "dump" or rec.get("table") != ref or rec.get("pass_all") is not True:
        raise Refused("the dump pass's record is not a PASS over this table")
    if not rec.get("slurm_job"):
        raise Refused("the dump pass's record names no Slurm job")
    digests = {}
    for e in table["endpoints"]:
        row = rec["endpoints"][e["endpoint"]]
        for name in e["dump"]["outputs"]:
            want = row["outputs_sha256"][name]
            path = Path(dumps) / "dumps" / name
            check_path(name, str(path), roots)                    # with realpath, before it is opened
            st = os.lstat(path)
            if not stat.S_ISREG(st.st_mode):
                raise Refused(f"{path} is not a regular file (a symlink?)")
            if not (isinstance(want, str) and HEX64.fullmatch(want)) or sha256_file(path) != want:
                raise Refused(f"{name} is not the dump pass's {want}")
        digests[e["endpoint"]] = [row["outputs_sha256"][n] for n in e["dump"]["outputs"]]
    return rec, digests


def wrapper_cmd(a, table, e, argv_json, table_path, root, out=None):
    cmd = [a.python, "-B", str(Path(a.wrapper).resolve() / table["wrapper"]), "--writer", "s5p_numerics",
           "--argv-json", str(argv_json), "--table", str(table_path)]
    if out is None:
        return cmd + ["--make-table", "--out-root", str(root), "--producer-repo", str(Path(a.producer).resolve())]
    return cmd + ["--reference", str(Path(a.wrapper).resolve() / e["reference"]["path"]),
                  "--expect-reference-sha256", e["reference"]["sha256"], "--dtype", "float32", "--out", str(out),
                  "--out-root", str(root), "--producer-repo", str(Path(a.producer).resolve())]


def run_record(out):
    for name in ("run.json", "STOP.json"):
        p = Path(out) / name
        if p.is_file():
            try:
                return json.loads(p.read_text())
            except ValueError:
                return {"verdict": None, "error": f"{name} does not parse"}
    return {"verdict": None, "error": "no run record"}


def same_bits(product, reference):
    """The driver's own (iv): xsec_flat and shape of the ONE product equal the committed reference's, dtype, shape
    and bytes. Never the wrapper's word for it (codex read 1, BLOCKER 2)."""
    import numpy as np
    out = {}
    with np.load(product, allow_pickle=False) as p, np.load(reference, allow_pickle=False) as r:
        for key in ("xsec_flat", "shape"):
            a, b = p[key], r[key]
            out[key] = bool(a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes())
    return out


def test_iv(rec, npz, bkg, e, out, wrapper, roots):
    bind = (rec.get("controls") or {}).get("C-BIND") or {}
    changes = bind.get("lateral_pin_changes")
    old = {"input_npz_sha256": e["dump"]["old_npz_sha256"], "bkg_dump_sha256": e["dump"]["old_bkg_sha256"]}
    new = {"input_npz_sha256": npz, "bkg_dump_sha256": bkg}
    expected = {k: {"saved": old[k], "remade": new[k]} for k in old if new[k] != old[k]}
    allowed = changes == expected                               # exactly the pins that differ, each old -> measured
    ref_path = Path(wrapper).resolve() / e["reference"]["path"]
    products = sorted(p for p in Path(out).glob(e["repeat"]["products"][0]) if p.is_file() and not p.is_symlink())
    try:
        if len(products) != 1:
            raise Refused(f"{len(products)} products match {e['repeat']['products'][0]}, not one")
        check_path(e["endpoint"], str(products[0]), roots)   # with realpath, before it is opened (delta read, B2)
        if sha256_file(ref_path) != e["reference"]["sha256"]:
            raise Refused(f"the reference {ref_path} is not {e['reference']['sha256']}")
        bits = same_bits(products[0], ref_path)
    except (Refused, OSError, ValueError, KeyError) as exc:
        bits = {"error": str(exc)}
    flags = (bind.get("pass"), bind.get("captured_equals_remade"), bind.get("captured_shape_equals_remade"))
    return {"verdict": rec.get("verdict"), "c_bind_pass": bind.get("pass"), "lateral_pin_changes": changes,
            "expected_pin_changes": expected, "captured_equals_remade": bind.get("captured_equals_remade"),
            "captured_shape_equals_remade": bind.get("captured_shape_equals_remade"),
            "driver_bitwise": bits, "error": rec.get("error") or rec.get("validation_error"),
            "pass": bool(rec.get("verdict") == "PASS" and all(f is True for f in flags) and allowed
                         and bits == {"xsec_flat": True, "shape": True})}


def unfold_pass(table, ref, a, roots):
    dump_rec, digests = read_dumps(table, ref, a.dumps, roots)
    record = base_record(a.which, table, ref)
    record["dump_pass"] = {"slurm_job": dump_rec["slurm_job"], "node": dump_rec.get("node")}
    if a.which == "repeat":
        main = json.loads((Path(a.main_root) / "main-run.json").read_text())
        if main.get("pass") != "main" or main.get("table") != ref:
            raise Refused("the main pass's record is not a main pass over this table")
        if main.get("pass_all") is not True or not all(
                (main["endpoints"][e].get("step") or {}).get("rc") == 0
                and (main["endpoints"][e].get("test_iv") or {}).get("pass") is True for e in ENDPOINTS):
            raise Refused("the main pass's record is not a PASS: the repeat spends no GPU time on it")
        if not main.get("node") or main["node"] == record["node"]:
            raise Refused(f"the repeat runs on {record['node']}, the main pass's node {main.get('node')}")
        for e in ENDPOINTS:
            for key in ("argv_json", "table"):
                row = main["endpoints"][e][key]
                if sha256_file(row["path"]) != row["sha256"]:
                    raise Refused(f"{e}: the main pass's {key} is not the one its record names")
    root = new_root(a.root, ("logs", "inputs", "table"))
    dumps = Path(a.dumps).resolve() / "dumps"
    if a.which == "main":
        for e in table["endpoints"]:
            name = e["endpoint"]
            npz, bkg = digests[name]
            argv = fill(e["unfold"]["argv"], {"DUMPS": dumps, "NPZ_SHA": npz, "BKG_SHA": bkg})
            path = root / "inputs" / name / "argv.json"
            path.parent.mkdir()
            write_x(path, argv)
            tpath = root / "table" / f"lat_{name}.table.npz"
            record["endpoints"][name] = {"argv_json": {"path": str(path), "sha256": sha256_file(path)},
                                         "table": {"path": str(tpath)}}
        made = waves([(f"table-{e['endpoint']}", wrapper_cmd(a, table, e, record["endpoints"][e["endpoint"]]["argv_json"]["path"],
                                                            record["endpoints"][e["endpoint"]]["table"]["path"], root))
                      for e in table["endpoints"]], a.srun_gpu, root / "logs")
        for e in ENDPOINTS:
            row = record["endpoints"][e]["table"]
            row.update(step=made[f"table-{e}"],
                       sha256=sha256_file(row["path"]) if made[f"table-{e}"]["rc"] == 0 and Path(row["path"]).is_file()
                       else None)
        if any(record["endpoints"][e]["table"]["sha256"] is None for e in ENDPOINTS):
            record.update(pass_all=False, end_utc=now(), error="a table step failed")
            write_x(root / "main-run.json", record)
            print("STOP: a table step failed", file=sys.stderr)
            return 3
    else:
        for e in ENDPOINTS:
            record["endpoints"][e] = {k: dict(main["endpoints"][e][k]) for k in ("argv_json", "table")}
    jobs = [(e["endpoint"], wrapper_cmd(a, table, e, record["endpoints"][e["endpoint"]]["argv_json"]["path"],
                                        record["endpoints"][e["endpoint"]]["table"]["path"], root, root / e["endpoint"]))
            for e in table["endpoints"]]
    steps = waves(jobs, a.srun_gpu, root / "logs")
    ok = True
    for e in ENDPOINTS:
        rec = run_record(root / e)
        row = record["endpoints"][e]
        spec = next(x for x in table["endpoints"] if x["endpoint"] == e)
        row.update(step=steps[e], node=rec.get("node"), test_iv=test_iv(rec, *digests[e], spec, root / e, a.wrapper, roots))
        ok &= steps[e]["rc"] == 0 and row["test_iv"]["pass"]
    if a.which == "repeat":
        result, rep_ok = c_repeat(table, main, record, Path(a.main_root), root, a.wrapper, roots)
        write_x(root / "c-repeat.json", {"schema": "ensemble-latredump-c-repeat/1", "pass": rep_ok, "endpoints": result})
        ok &= rep_ok
        print(f"C-REPEAT {'PASS' if rep_ok else 'FAIL'}", flush=True)
    record.update(pass_all=ok, end_utc=now())
    write_x(root / f"{a.which}-run.json", record)
    print(f"{a.which}: {'PASS' if ok else 'FAIL'}", flush=True)
    return 0 if ok else 3


def c_repeat(table, main, rec, main_root, root, wrapper, roots):
    sys.path.insert(0, str(Path(wrapper).resolve() / "nd-unfolding/ensemble"))
    import ensemble_common as common
    result, ok = {}, True
    jobs = [main.get("slurm_job"), rec.get("slurm_job")]
    for e in table["endpoints"]:
        name, spec = e["endpoint"], e["repeat"]
        first, again = main_root / name, root / name
        row = result[name] = {"jobs": jobs}
        try:
            m1, m2 = main["endpoints"][name], rec["endpoints"][name]
            row["steps"] = [[m1["step"]["rc"], m1["test_iv"]["pass"]], [m2["step"]["rc"], m2["test_iv"]["pass"]]]
            row["nodes"] = [m1.get("node"), m2.get("node")]
            if row["steps"] != [[0, True], [0, True]]:
                raise Refused("both steps must exit 0 and pass (iv)")
            if not all(jobs) or jobs[0] == jobs[1]:
                raise Refused("the two passes must be two named Slurm jobs")
            if not all(row["nodes"]) or row["nodes"][0] == row["nodes"][1]:
                raise Refused("the repeat must run on ANOTHER named node")
            products = {}
            for pattern in spec["products"]:
                p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern) if p.is_file())
                p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern) if p.is_file())
                if not p1 or p1 != p2:
                    raise Refused(f"{pattern}: product names differ or are absent ({p1} vs {p2})")
                for rel in p1:
                    for base in (first, again):                       # with realpath, before it is opened (B2)
                        check_path(name, str(base / rel), roots)
                    _, a1 = common.read_npz_hashed(first / rel)
                    _, a2 = common.read_npz_hashed(again / rel)
                    res = common.check_rerun(a2, a1)
                    products[rel] = res
                    if not res.get("pass") or res.get("meta_equal_minus_per_run") is not True:
                        raise Refused(f"{rel}: check_rerun fails")
            row["products"] = products
            bitwise = {}
            for pattern in spec["bitwise"]:
                p1 = sorted(str(p.relative_to(first)) for p in first.glob(pattern) if p.is_file())
                p2 = sorted(str(p.relative_to(again)) for p in again.glob(pattern) if p.is_file())
                if not p1 or p1 != p2:
                    raise Refused(f"{pattern}: file names differ or are absent ({p1} vs {p2})")
                for rel in p1:
                    for base in (first, again):                       # with realpath, before it is opened (B2)
                        check_path(name, str(base / rel), roots)
                    pair = [sha256_file(first / rel), sha256_file(again / rel)]
                    bitwise[rel] = pair
                    if pair[0] != pair[1]:
                        raise Refused(f"{rel}: bytes differ")
            row["bitwise"] = bitwise
            row["pass"] = True
        except (Refused, OSError, ValueError, KeyError, TypeError) as exc:
            row.update({"pass": False, "error": str(exc)})
            ok = False
    return result, ok


def parse(argv):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--pass", dest="which", choices=("preflight", "dump", "dump-one", "main", "repeat"), required=True)
    ap.add_argument("--wrapper", type=Path, required=True)
    ap.add_argument("--producer", type=Path, required=True)
    ap.add_argument("--table", required=True, help="PATH:SHA256")
    ap.add_argument("--root", type=Path)
    ap.add_argument("--dumps", type=Path)
    ap.add_argument("--main-root", type=Path)
    ap.add_argument("--endpoint")
    ap.add_argument("--srun-dump-json", default=json.dumps(SRUN_DUMP))
    ap.add_argument("--srun-gpu-json", default=json.dumps(SRUN_GPU))
    ap.add_argument("--python", default=sys.executable)
    a = ap.parse_args(argv)
    a.srun_dump, a.srun_gpu = json.loads(a.srun_dump_json), json.loads(a.srun_gpu_json)
    for s in (a.srun_dump, a.srun_gpu):
        if not isinstance(s, list) or not all(isinstance(t, str) for t in s):
            ap.error("--srun-*-json must be a JSON list of strings")
    need = {"preflight": set(), "dump": {"root"}, "dump-one": {"root", "endpoint"}, "main": {"root", "dumps"},
            "repeat": {"root", "dumps", "main_root"}}[a.which]
    for key in ("root", "dumps", "main_root", "endpoint"):
        if (getattr(a, key) is not None) != (key in need):
            ap.error(f"--{key.replace('_', '-')} is given exactly on the passes that use it")
    return a


def main(argv=None):
    a = parse(argv)
    try:
        table, ref = load_table(a.table)
        if a.which == "dump-one":
            return dump_one(table, a)
        roots, checked = preflight(table, a)
        print(f"preflight: {len(table['endpoints'])} endpoints, {checked} paths fenced", flush=True)
        if a.which == "preflight":
            return 0
        if a.which == "dump":
            return dump_pass(table, ref, a)
        return unfold_pass(table, ref, a, roots)
    except (Refused, OSError, ValueError, KeyError) as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
