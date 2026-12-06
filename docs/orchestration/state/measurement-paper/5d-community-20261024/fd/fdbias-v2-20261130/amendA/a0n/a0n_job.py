#!/usr/bin/env python3
"""FDBIAS A0-N (a): the batch job driver for §7's paired recompute (DRAFT; NOT RUN, NOT BOUND).

Design: A0N-JOB-DESIGN-20261206.md (approved by the director 2026-12-06, with the parent-load deviation and the three
additions). One compute node; every product's truth recomputed by recompute.py (today's producer functions) and
compared with the product's own xtrue_flat under §7's rule.

ORDER
- The threads=1 environment is set at import, before NumPy loads. The parent sets the "fork" start method explicitly,
  installs the audit-hook FENCE, and only then imports NumPy and the producers.
- PREFLIGHT: the read set (readset-job.tsv) against replay.json; stat-only atimes of every input (atime.json, before).
- INPUTS, once, in the parent (condition 1, TOCTOU): lstat identity (dev, ino, size, mtime_ns, ctime_ns; nlink 1);
  open O_RDONLY|O_NOFOLLOW (|O_NOATIME, required on the job); fstat equal; sha256 through that fd equal to replay's
  pin; every npy header in the zip scanned with no data decoded (condition 2: `axes` is the ONLY object-dtype member,
  and every member s5c_unfold.load_inputs reads is a plain dtype, so its allow_pickle=True unpickles nothing); seek 0;
  s5c_unfold.load_inputs and pvl_lib.npz_axes through the SAME file object; fstat and lstat again; any change refuses.
  Workers fork after the load and share the arrays copy-on-write.
- CANARY: one worker per truth on its first product in readset order (lowest seed; the closure's single product). If
  ANY canary is not PASS (FAIL, refused, missing, an error), the run STOPS: canary rows are written as results, each
  non-PASS canary prints a [STOP] line, and the job prints `RESULT canary-stop`.
- FULL: one worker per truth on its remaining products, nominal split in two.
- A FENCE trip anywhere (an open, listdir or scandir outside the declared set) is written to fence-trips.log through
  an inherited fd and STOPs the job (`RESULT fence-stop`). Every child first proves the hook is live in itself: an open
  of the probe path must be refused by the fence (not by the filesystem).
- The self-wall (--wall-s) STOPs the job (`RESULT wall-stop`) with whatever rows exist.

OUTPUT (NS/out; no arrays): a0n-recompute.jsonl (one row per product, one per truth, a summary), preflight.json,
atime.json (before/after; declared moves for the fine-rho npz), fence-trips.log, SHA256SUMS. stdout carries [STOP] lines
and exactly one RESULT line: ok (every truth PASS), fail (a completed run with a FAIL truth), canary-stop, fence-stop,
wall-stop, or refused (preflight or inputs).
Run: python3 -I -B a0n_job.py --deploy D --ns NS --replay R --readset T [--wall-s 1500] [--require-noatime]
"""
import os

THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS")
for _k in THREAD_VARS:                       # before NumPy is imported anywhere in this process
    os.environ[_k] = "1"

import argparse  # noqa: E402
import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import json  # noqa: E402
import multiprocessing as mp  # noqa: E402
import pathlib  # noqa: E402
import platform  # noqa: E402
import socket  # noqa: E402
import stat  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
INPUT_KEYS = ("MCgen", "MCreco", "measured", "pass_reco", "pass_truth", "w_truth", "w_reco", "measured_weights",
              "denom_nd", "flux", "data_pot", "n_nucleons", "nedges")   # s5c_unfold.load_inputs (s5c_unfold.py:99-100)
OBJECT_OK = frozenset({"axes"})            # nn_dump_inputs.py:101 writes axes as dtype=object; nothing else may be
IDENT = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
PROBE = "/fdb-a0n-fence-probe/never-exists"
CHUNK = 1 << 22
WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


class Refusal(Exception):
    pass


# ---------------------------------------------------------------------------------------------------------- the fence
class Fence:
    """An audit hook: reads only of the declared exact paths and under the read prefixes; writes only under the write
    prefixes. A trip is written to `trip_fd` (os.write is not an audited event) and raises PermissionError."""

    def __init__(self, exact, read_prefixes, write_prefixes, trip_fd):
        self.exact = frozenset(os.path.normpath(p) for p in exact)
        self.read_prefixes = tuple(os.path.normpath(p) for p in read_prefixes)
        self.write_prefixes = tuple(os.path.normpath(p) for p in write_prefixes)
        self.trip_fd = trip_fd

    @staticmethod
    def _under(p, prefixes):
        return any(p == q or p.startswith(q.rstrip("/") + "/") for q in prefixes)

    def allowed(self, path, write):
        p = os.path.normpath(os.path.abspath(path))
        if self._under(p, self.write_prefixes):
            return True
        if write:
            return False
        return p in self.exact or self._under(p, self.read_prefixes)

    def __call__(self, event, args):
        if event == "open":
            path, mode, flags = args
            if path is None or isinstance(path, int):
                return                                        # an fd (fdopen): its open was already fenced
            path = os.fsdecode(path)
            write = any(c in (mode or "") for c in "wax+") or bool((flags or 0) & WRITE_FLAGS)
        elif event in ("os.listdir", "os.scandir"):
            path = args[0]
            if isinstance(path, int):
                return
            path = os.fsdecode(path) if path is not None else "."
            write = False
        else:
            return
        if os.path.normpath(os.path.abspath(path)) == PROBE:
            raise PermissionError("fence-probe")
        if not self.allowed(path, write):
            msg = "[STOP] fence: %s %s %r pid %d\n" % (event, "write" if write else "read", path, os.getpid())
            os.write(self.trip_fd, msg.encode())
            raise PermissionError("A0-N fence: %s of undeclared %r" % (event, path))


def fence_live():
    """True only when an installed Fence refuses the probe path in THIS process."""
    try:
        open(PROBE, "rb").close()
    except PermissionError as e:
        return str(e) == "fence-probe"
    except OSError:
        return False
    return False


# -------------------------------------------------------------------------------------------------------- the inputs
def _ident(st):
    return tuple(int(getattr(st, k)) for k in IDENT)


def scan_headers(f):
    """{member: has_object} for every .npy member of the open zip `f`, from the npy headers alone (no data, no pickle)."""
    import numpy as np
    f.seek(0)
    out = {}
    with zipfile.ZipFile(f) as zf:
        for info in zf.infolist():
            if not info.filename.endswith(".npy"):
                raise Refusal("the inputs hold a non-npy member %r" % info.filename)
            with zf.open(info) as m:
                version = np.lib.format.read_magic(m)
                if version == (1, 0):
                    _, _, dt = np.lib.format.read_array_header_1_0(m)
                elif version == (2, 0):
                    _, _, dt = np.lib.format.read_array_header_2_0(m)
                else:
                    raise Refusal("npy version %r in %r" % (version, info.filename))
            out[info.filename[:-4]] = bool(dt.hasobject)
    return out


def load_inputs_bracketed(P, npz, pin, require_noatime):
    """Condition 1 and 2 of the director's closure review. Returns (inputs, axis names, record)."""
    st0 = os.lstat(npz)
    if not stat.S_ISREG(st0.st_mode) or st0.st_nlink != 1:
        raise Refusal("the inputs are not a regular file with one link")
    noatime = getattr(os, "O_NOATIME", 0)
    if require_noatime and not noatime:
        raise Refusal("O_NOATIME is not available")
    fd = os.open(npz, os.O_RDONLY | os.O_NOFOLLOW | noatime)
    with os.fdopen(fd, "rb") as f:
        if _ident(os.fstat(f.fileno())) != _ident(st0):
            raise Refusal("the inputs' fstat differs from their lstat")
        h = hashlib.sha256()
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
        if h.hexdigest() != pin:
            raise Refusal("the inputs' sha256 %s is not the pin %s" % (h.hexdigest(), pin))
        heads = scan_headers(f)
        objects = sorted(k for k, o in heads.items() if o)
        if not set(objects) <= OBJECT_OK:
            raise Refusal("object-dtype members beyond axes: %s" % objects)
        nedges = sum(1 for k in heads if k.startswith("edges_"))
        need = list(INPUT_KEYS) + ["edges_%d" % i for i in range(nedges)] + ["axes"]
        missing = [k for k in need if k not in heads]
        if missing:
            raise Refusal("the inputs lack %s" % missing)
        f.seek(0)
        inputs = P["s5c_unfold"].load_inputs(f)           # decodes only plain members (the scan above)
        import numpy as np
        f.seek(0)
        z = np.load(f, allow_pickle=True)                 # the one unpickle: `axes`, after the pin, inside the bracket
        names = P["pvl_lib"].npz_axes(z)
        if len(inputs["edges"]) != nedges:
            raise Refusal("load_inputs read %d edges, the zip holds %d" % (len(inputs["edges"]), nedges))
        st1 = os.fstat(f.fileno())
    st2 = os.lstat(npz)
    if not (_ident(st1) == _ident(st0) == _ident(st2)) or st2.st_nlink != 1:
        raise Refusal("the inputs changed during the hash-then-load")
    return inputs, tuple(names), {"path": npz, "sha256_ok": True, "noatime": bool(noatime), "objects": objects,
                                  "rows": int(inputs["MCgen"].shape[0]), "axes": list(names)}


# ----------------------------------------------------------------------------------------------------------- the plan
def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_readset(path):
    rows = []
    with open(path) as f:
        head = f.readline().rstrip("\n").split("\t")
        if head != ["truth", "role", "read_mode", "path", "sha256"]:
            raise Refusal("readset header %r" % head)
        for line in f:
            if line.strip():
                rows.append(dict(zip(head, line.rstrip("\n").split("\t"))))
    return rows


def plan(rows, replay, RC):
    """(canary {truth: product row}, full [(group, [rows])], inputs row, rho rows). Readset order within a truth."""
    truths = replay["truths"]
    products, inputs_rows, rho = {}, [], []
    for r in rows:
        if r["role"] == "product":
            if r["truth"] not in truths:
                raise Refusal("readset truth %r is not in replay" % r["truth"])
            products.setdefault(r["truth"], []).append(r)
        elif r["role"] == "inputs":
            inputs_rows.append(r)
        elif r["role"] == "fine-rho":
            rho.append(r)
        else:
            raise Refusal("readset role %r" % r["role"])
    if len(inputs_rows) != 1 or inputs_rows[0]["sha256"] != replay["input_npz_sha256"]:
        raise Refusal("the readset needs one inputs row at replay's pin")
    canary, full = {}, []
    for t, ps in products.items():
        if truths[t]["kind"] != "pvl":
            seeds = [RC.file_seed(p["path"]) for p in ps]
            if None in seeds or seeds != sorted(seeds) or len(set(seeds)) != len(seeds):
                raise Refusal("%s: product seeds are not distinct and ascending in readset order" % t)
        canary[t] = ps[0]
        rest = ps[1:]
        if t == "nominal" and len(rest) > 1:
            half = (len(rest) + 1) // 2
            full += [("nominal-a", rest[:half]), ("nominal-b", rest[half:])]
        elif rest:
            full.append((t, rest))
    return canary, full, inputs_rows[0], rho


# ---------------------------------------------------------------------------------------------------------- a worker
def run_group(ctx, group, truth, rows, part):
    """In a forked child: one truth's products, one JSON row each, to `part`."""
    out = []
    if not fence_live():
        os.write(ctx["trip_fd"], ("[STOP] fence: not live in child %s pid %d\n" % (group, os.getpid())).encode())
        os._exit(3)
    RC, T, P, replay = ctx["RC"], ctx["T"], ctx["P"], ctx["replay"]
    entry = replay["truths"][truth]
    r, r_err = None, None
    try:
        ratio = RC.load_ratio(ctx["deploy"], entry)
        r = RC.r_for(P, ctx["inputs"], entry, ratio, ctx["names"])
    except Exception as e:                                    # every product of this truth then carries the reason
        r_err = "%s: %s" % (type(e).__name__, e)
    for row in rows:
        t0 = time.time()
        rec = {"row": "product", "truth": truth, "group": group, "path": row["path"],
               "seed": RC.file_seed(row["path"])}
        try:
            if r_err:
                raise Refusal("r: " + r_err)
            x, meta = RC.read_product(row["path"], row["sha256"], row["read_mode"] == "strict-A")
            seed, sk = RC.check_meta(truth, meta, replay, P["s5c_pseudo"].split_key_for, RC.file_seed(row["path"]))
            rec["code_checked"] = len(RC.check_code(meta, replay, truth))
            again = RC.recompute(P, ctx["inputs"], entry, r, seed, sk)
            det = RC.paired(T, x, again, ctx["fmap"], ctx["vol"])
            rec.update({k: v for k, v in det.items() if not isinstance(v, (list, dict))})
        except FileNotFoundError:
            rec["verdict"], rec["reason"] = "MISSING", "absent"
        except RC.Refusal as e:
            rec["verdict"], rec["reason"] = "REFUSED", str(e)
        except Exception as e:
            rec["verdict"], rec["reason"] = "ERROR", "%s: %s" % (type(e).__name__, e)
        rec["seconds"] = round(time.time() - t0, 3)
        out.append(rec)
    with open(part, "w") as f:
        json.dump(out, f)
    os._exit(0)


def run_phase(ctx, groups, phase, deadline):
    """groups: [(group, truth, rows)]. Returns (rows, wall_hit)."""
    procs = []
    for group, truth, rows in groups:
        part = os.path.join(ctx["parts"], "%s-%s.json" % (phase, group))
        p = mp.Process(target=run_group, args=(ctx, group, truth, rows, part), name=group)
        p.start()
        procs.append((p, part, group, truth, rows))
    wall_hit = False
    for p, *_ in procs:
        p.join(max(0.0, deadline - time.time()))
        if p.is_alive():
            wall_hit = True
    for p, *_ in procs:
        if p.is_alive():
            p.terminate()
            p.join(10)
    out = []
    for p, part, group, truth, rows in procs:
        if os.path.isfile(part):
            with open(part) as f:
                out += json.load(f)
        else:
            out += [{"row": "product", "truth": truth, "group": group, "path": r["path"], "seed": None,
                     "verdict": "ERROR", "reason": "worker %s ended with exitcode %s and no rows" % (group, p.exitcode)}
                    for r in rows]
    return out, wall_hit


# ------------------------------------------------------------------------------------------------------------ main
def atimes(paths):
    out = {}
    for p in paths:
        try:
            out[p] = os.stat(p).st_atime_ns
        except FileNotFoundError:
            out[p] = None
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--deploy", required=True)
    ap.add_argument("--ns", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--readset", required=True)
    ap.add_argument("--wall-s", type=float, default=1500.0)
    ap.add_argument("--require-noatime", action="store_true")
    a = ap.parse_args(argv)
    t_start = time.time()
    deadline = t_start + a.wall_s
    deploy, ns = os.path.abspath(a.deploy), os.path.abspath(a.ns)
    out_dir, tmp, parts = os.path.join(ns, "out"), os.path.join(ns, "tmp"), os.path.join(ns, "out", "parts")
    os.makedirs(parts, exist_ok=False)
    mp.set_start_method("fork")                               # director, addition 3: explicit, before NumPy threads
    trip_path = os.path.join(out_dir, "fence-trips.log")
    trip_fd = os.open(trip_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_APPEND, 0o600)

    plat = platform.platform()                                # before the fence (it reads OS files on macOS)
    rows = read_readset(a.readset)
    with open(a.replay) as f:
        replay = json.load(f)
    exact = [r["path"] for r in rows if r["role"] in ("product", "inputs", "fine-rho")] + ["/dev/null"]
    prefixes = [deploy, HERE, sys.prefix, sys.base_prefix, sys.exec_prefix, tmp]   # HERE: inside deploy on the job
    fence = Fence(exact, prefixes, [out_dir, tmp], trip_fd)
    sys.addaudithook(fence)
    if not fence_live():
        print("[STOP] fence: not live in the parent")
        print("RESULT refused products=0")
        return 0

    try:                                                      # after the env, the start method and the fence
        import numpy as np
        RC = load_module("recompute", os.path.join(HERE, "recompute.py"))
        T = load_module("a0n_truth", os.path.join(HERE, "a0n_truth.py"))
    except Exception as e:                                    # a trip or an import failure: a STOP, never a traceback
        print("[STOP] preflight: imports: %s: %s" % (type(e).__name__, e))
        tripped = os.fstat(trip_fd).st_size > 0
        if tripped:
            with open(trip_path) as f:
                for line in f.read().splitlines():
                    print(line)
        print("RESULT %s products=0" % ("fence-stop" if tripped else "refused"))
        return 0
    pre = {"job": os.environ.get("SLURM_JOB_ID"), "host": socket.gethostname(), "python": sys.version.split()[0],
           "numpy": np.__version__, "platform": plat, "start_method": mp.get_start_method(),
           "threads_env": {k: os.environ.get(k) for k in THREAD_VARS}, "deploy": deploy, "ns": ns,
           "wall_s": a.wall_s, "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t_start))}
    result, stops, product_rows, inputs_rec = None, [], [], None
    try:
        canary, full, inputs_row, rho = plan(rows, replay, RC)
        read_paths = [r["path"] for r in rows if r["role"] in ("product", "inputs", "fine-rho")]
        before = atimes(read_paths)
        P = RC.producers(pathlib.Path(deploy))
        inputs, names, inputs_rec = load_inputs_bracketed(P, inputs_row["path"], inputs_row["sha256"],
                                                          a.require_noatime)
        fmap = list(np.frombuffer(open(os.path.join(HERE, "fine_map_int32le.bin"), "rb").read(), "<i4"))
        vol = list(np.frombuffer(open(os.path.join(HERE, "fine_volume_f64le.bin"), "rb").read(), "<f8"))
    except (Refusal, RC.Refusal, OSError, ValueError, KeyError) as e:
        pre["refused"] = "%s: %s" % (type(e).__name__, e)
        stops.append("[STOP] preflight: %s" % pre["refused"])
        result = "refused"
    if result is None:
        ctx = {"RC": RC, "T": T, "P": P, "replay": replay, "inputs": inputs, "names": names, "fmap": fmap, "vol": vol,
               "deploy": pathlib.Path(deploy), "trip_fd": trip_fd, "parts": parts}
        pre.update({"inputs": inputs_rec, "canary": {t: r["path"] for t, r in canary.items()},
                    "groups": {g: len(rs) for g, rs in full}})
        got, wall = run_phase(ctx, [(t, t, [r]) for t, r in canary.items()], "canary", deadline)
        for x in got:
            x["phase"] = "canary"
        product_rows += got
        verdicts = {x["truth"]: x.get("verdict") for x in got}
        if os.fstat(trip_fd).st_size:
            result = "fence-stop"
        elif wall:
            result = "wall-stop"
        elif RC.canary_stop(verdicts):
            result = "canary-stop"
            stops += ["[STOP] canary %s: %s %s" % (x["truth"], x.get("verdict"), x.get("reason", ""))
                      for x in got if x.get("verdict") != "PASS"]
        else:
            got, wall = run_phase(ctx, [(g, "nominal" if g.startswith("nominal-") else g, rs) for g, rs in full],
                                  "full", deadline)
            for x in got:
                x["phase"] = "full"
            product_rows += got
            if os.fstat(trip_fd).st_size:
                result = "fence-stop"
            elif wall:
                result = "wall-stop"
        after = atimes(read_paths)
        moved = sorted(p for p in read_paths if before[p] != after[p])
        rho_paths = {r["path"] for r in rho}
        atime_rec = {"before_ns": before, "after_ns": after, "moved": moved,
                     "moved_declared_fine_rho": [p for p in moved if p in rho_paths],
                     "moved_undeclared": [p for p in moved if p not in rho_paths],
                     "note": "fine-rho reads go through s5p_truths.load_fine_rho (no O_NOATIME): their moves are "
                             "declared, unprotected, and reset their purge clock (director, 2026-12-06)"}
        with open(os.path.join(out_dir, "atime.json"), "w") as f:
            json.dump(atime_rec, f, indent=1, sort_keys=True)
        for p in moved:
            print("[a0n] atime moved (%s): %s %s -> %s" % ("declared fine-rho" if p in rho_paths else "UNDECLARED",
                                                          p, before[p], after[p]))
    if os.fstat(trip_fd).st_size:                              # a trip anywhere, the preflight included
        result = "fence-stop"
    truth_rows = []
    by_truth = {}
    for x in product_rows:
        by_truth.setdefault(x["truth"], []).append(x)
    for t, xs in sorted(by_truth.items()):
        n_pass = sum(1 for x in xs if x.get("verdict") == "PASS")
        truth_rows.append({"row": "truth", "truth": t, "products": len(xs), "pass": n_pass,
                           "verdict": "PASS" if n_pass == len(xs) and result is None else
                           ("FAIL" if n_pass < len(xs) else "INCOMPLETE")})
    if result is None:
        result = "ok" if all(r["verdict"] == "PASS" for r in truth_rows) else "fail"
    if result == "fence-stop":
        with open(trip_path) as f:
            stops += [l for l in f.read().splitlines() if l.startswith("[STOP]")]
    if result == "wall-stop":
        stops.append("[STOP] wall: %.0f s reached" % a.wall_s)
    summary = {"row": "summary", "result": result, "products": len(product_rows),
               "verdicts": {v: sum(1 for x in product_rows if x.get("verdict") == v)
                            for v in sorted({str(x.get("verdict")) for x in product_rows})},
               "seconds": round(time.time() - t_start, 1)}
    pre["end_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    product_rows.sort(key=lambda x: (x["truth"], x["seed"] if x.get("seed") is not None else -1, x["path"]))
    with open(os.path.join(out_dir, "a0n-recompute.jsonl"), "w") as f:
        for x in product_rows + truth_rows + [summary]:
            f.write(json.dumps(x, sort_keys=True) + "\n")
    with open(os.path.join(out_dir, "preflight.json"), "w") as f:
        json.dump(pre, f, indent=1, sort_keys=True)
    os.close(trip_fd)
    names = sorted(n for n in os.listdir(out_dir) if os.path.isfile(os.path.join(out_dir, n)) and n != "SHA256SUMS")
    with open(os.path.join(out_dir, "SHA256SUMS"), "w") as f:
        for n in names:
            with open(os.path.join(out_dir, n), "rb") as g:
                f.write("%s  %s\n" % (hashlib.sha256(g.read()).hexdigest(), n))
    for s in stops:
        print(s)
    print("RESULT %s products=%d seconds=%.1f" % (result, len(product_rows), time.time() - t_start))
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
