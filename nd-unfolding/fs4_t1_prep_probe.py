#!/usr/bin/env python3
"""Fix study step (iv), T1: the prep-cost probe (STEP4-T1-INTERFACE-SPEC.md §6 W-T1d; the compute-director's direction
of 2026-12-10: measure prep's threading on the real set build before the runner is written).

    fs4_t1_prep_probe.py run --copies N --out ROOT --compare-index INDEX.json --compare-index-sha256 SHA -- <args>
    fs4_t1_prep_probe.py child --edges-out DIR --record FILE --compare-index INDEX.json --compare-index-sha256 SHA -- <args>

<args> are s5p_numerics' stability arguments.

``run`` starts N ``child`` processes at once (the 8 lanes of one node) and waits for all of them. Each child is step
(iii)'s prep, ``fb_pilot_s.main prep``, unchanged, on the S member's base construction, with two differences, both
by rebinding names the bound code resolves at call time (no bound file is edited):

* it builds set E1 only, as a T1 member's prep does (``E.build_edges`` is handed ``{"E1": E.SETS["E1"]}``);
* it times each phase: the input digests (``s5n_pseudo.sha256_path``), the npz load (``s5c_unfold.load_inputs``),
  the construction (``s5n_pseudo.build_pseudo``), the role matrices (``fb_pilot_probe.role_matrices``), the build,
  and each (role, feature) placement (``fb_pilot_edges.place``), with wall and process CPU seconds each.

Each child's record also holds its whole wall and CPU time (``resource.getrusage``), its peak RSS, and the most
threads it ran (sampled from /proc/self/status on Linux; None elsewhere). CPU / wall near 1 is a single-threaded
prep. Each built E1 role file's sha256 is compared with the reference INDEX's (step (iii)'s, at
pfbs-20261210/edges), read once at its pinned sha256: equal files mean the measured build is the real one, and the run
passes only if every copy exited 0, recorded, and compared equal. ``run`` writes ROOT/probe.json: every child's
record, the node's wall (first start to last end), its CPU count, and the host. build_edges's seconds include its
placements' (they nest): per-role figures are the place calls' sums.

MEASURES: prep seconds per phase and per role, CPU / wall, peak RSS, per node at N concurrent preps. CANNOT
AUTHORIZE: a T1 run, or a set for one (the probe's edges are written under its own root and used by nothing).
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

SCHEMA = "fs4-t1-prep-probe/1"
CHILD_SCHEMA = "fs4-t1-prep-probe-child/1"
T1_SET = "E1"
_WHAT = re.compile(r"^(E[1-3])/(clf1|reg|clf2|ref)/feature ([0-4])$")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""):
            h.update(b)
    return h.hexdigest()


def cpu_seconds() -> float:
    import resource
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def proc_status(field: str) -> int | None:
    """An integer field of /proc/self/status (Linux), or None where there is none."""
    try:
        text = Path("/proc/self/status").read_text()
    except OSError:
        return None
    m = re.search(rf"^{field}:\s+(\d+)", text, re.M)
    return int(m.group(1)) if m else None


class Sampler:
    """The most threads this process ran, sampled every interval (the sampler's own thread is not counted)."""

    def __init__(self, interval: float = 0.5):
        self.interval, self.max_threads = interval, proc_status("Threads")
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.wait(self.interval):
            n = proc_status("Threads")
            if n is not None:
                n -= 1
                self.max_threads = n if self.max_threads is None else max(self.max_threads, n)

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        self._t.join()
        return False


def timed(fn, rec: list, phase: str, key=None):
    """fn, recording {phase, key, wall_s, cpu_s} for every call (key(args) names the call)."""

    def wrapper(*args, **kw):
        w0, c0 = time.perf_counter(), cpu_seconds()
        try:
            return fn(*args, **kw)
        finally:
            rec.append({"phase": phase, "key": None if key is None else key(*args, **kw),
                        "wall_s": round(time.perf_counter() - w0, 3), "cpu_s": round(cpu_seconds() - c0, 3)})

    return wrapper


@contextlib.contextmanager
def instrument(rec: list):
    """Rebind the timed names and the E1-only build for one prep; restore on exit."""
    import fb_pilot_edges as E
    import fb_pilot_probe as P
    import fb_pilot_s as S
    import s5c_unfold
    import s5n_pseudo

    pr0 = S.prep_rebindings

    def place_key(F, U, max_bin, offset, what=""):
        m = _WHAT.match(what)
        return {"set": m.group(1), "role": m.group(2), "feature": int(m.group(3))} if m else {"what": what}

    def prep_rebindings(state):
        new, old = pr0(state)
        build = new["build_edges"]

        def build_edges(matrices, out_dir, sets=E.SETS):
            return build(matrices, out_dir, {T1_SET: E.SETS[T1_SET]})

        return {"place": timed(new["place"], rec, "place", place_key),
                "build_edges": timed(build_edges, rec, "build_edges")}, old

    names = [(S, "prep_rebindings", prep_rebindings),
             (P, "role_matrices", timed(P.role_matrices, rec, "role_matrices")),
             (s5n_pseudo, "sha256_path", timed(s5n_pseudo.sha256_path, rec, "digest", lambda p, *a, **k: Path(p).name)),
             (s5n_pseudo, "build_pseudo", timed(s5n_pseudo.build_pseudo, rec, "construction")),
             (s5c_unfold, "load_inputs", timed(s5c_unfold.load_inputs, rec, "load"))]
    saved = [(m, k, getattr(m, k)) for m, k, _ in names]
    for m, k, v in names:
        setattr(m, k, v)
    try:
        yield
    finally:
        for m, k, v in saved:
            setattr(m, k, v)


def compare(edges: Path, index: Path, want_sha256: str) -> dict:
    """Each built E1 role file against the reference INDEX's sha256 for it. The INDEX is read once, and its bytes must
    be at want_sha256 (the job's pin), so the reference compared with is the pinned one."""
    raw = Path(index).read_bytes()
    got_index = hashlib.sha256(raw).hexdigest()
    if got_index != want_sha256:
        return {"equal": False, "why": f"the reference INDEX is at {got_index}, not {want_sha256}",
                "reference_index_sha256": got_index}
    ref = json.loads(raw)["sets"][T1_SET]["roles"]
    built = json.loads((edges / "INDEX.json").read_text())
    if sorted(built["sets"]) != [T1_SET]:
        return {"equal": False, "why": f"built sets {sorted(built['sets'])}, not [{T1_SET}]"}
    out = {}
    for r, v in built["sets"][T1_SET]["roles"].items():
        got = sha256_file(edges / v["file"])
        out[r] = {"built": got, "reference": ref[r]["sha256"], "equal": got == ref[r]["sha256"] == v["sha256"]}
    return {"equal": all(v["equal"] for v in out.values()) and sorted(out) == sorted(ref), "roles": out,
            "reference_index_sha256": got_index}


def child(a, rest: list[str]) -> int:
    import fb_pilot_s as S
    rec: list = []
    w0, c0 = time.time(), cpu_seconds()
    with Sampler() as smp, instrument(rec):
        rc = S.main(["prep", "--edges-out", str(a.edges_out), "--", *rest])
    out = {"schema": CHILD_SCHEMA, "rc": rc, "pid": os.getpid(), "start": w0, "end": time.time(),
           "wall_s": round(time.time() - w0, 3), "cpu_s": round(cpu_seconds() - c0, 3),
           "peak_rss_kb": proc_status("VmHWM"), "max_threads": smp.max_threads, "calls": rec,
           "compare": compare(a.edges_out, a.compare_index, a.compare_index_sha256) if rc == 0 else None,
           "note": "build_edges's seconds include its placements: sum the place calls by role, or take build_edges, "
                   "never both"}
    out["cpu_over_wall"] = round(out["cpu_s"] / out["wall_s"], 3) if out["wall_s"] > 0 else None
    tmp = a.record.with_name(a.record.name + f".partial-{os.getpid()}")
    tmp.write_text(json.dumps(out, indent=1) + "\n")
    os.replace(tmp, a.record)
    return rc


def run(a, rest: list[str], argv0: list[str]) -> int:
    if a.out.exists() or a.out.is_symlink():
        print(f"refusing: {a.out} exists", file=sys.stderr)
        return 2
    if a.copies < 1:
        print("refusing: --copies must be at least 1", file=sys.stderr)
        return 2
    a.out.mkdir(parents=True)
    procs = []
    for k in range(a.copies):
        d = a.out / f"copy-{k}"
        d.mkdir()
        cmd = [*argv0, "child", "--edges-out", str(d / "edges"), "--record", str(d / "record.json"),
               "--compare-index", str(a.compare_index), "--compare-index-sha256", a.compare_index_sha256]
        log = open(d / "child.log", "wb")
        procs.append((k, d, time.time(), subprocess.Popen([*cmd, "--", *rest], stdout=log, stderr=subprocess.STDOUT,
                                                          stdin=subprocess.DEVNULL), log))
    children = []
    for k, d, t0, p, log in procs:
        rc = p.wait()
        log.close()
        try:
            r = json.loads((d / "record.json").read_text())
        except (OSError, ValueError):
            r = None
        children.append({"copy": k, "rc": rc, "spawned": t0, "ended": time.time(), "record": r})
    ok = all(c["rc"] == 0 and c["record"] is not None and c["record"]["rc"] == 0
             and (c["record"].get("compare") or {}).get("equal") is True for c in children)
    starts = [c["record"]["start"] for c in children if c["record"]]
    ends = [c["record"]["end"] for c in children if c["record"]]
    try:
        affinity = len(os.sched_getaffinity(0))
    except AttributeError:
        affinity = None
    summary = {"schema": SCHEMA, "pass": ok, "copies": a.copies, "host": socket.gethostname(),
               "cpu_count": os.cpu_count(), "affinity": affinity, "slurm_job": os.environ.get("SLURM_JOB_ID"),
               "node_wall_s": round(max(ends) - min(starts), 3) if starts and ends else None,
               "code_sha256": {Path(__file__).name: sha256_file(Path(__file__))}, "children": children}
    (a.out / "probe.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps({"pass": ok, "copies": a.copies, "node_wall_s": summary["node_wall_s"],
                      "cpu_over_wall": [c["record"]["cpu_over_wall"] if c["record"] else None for c in children]}))
    return 0 if ok else 1


def main(argv=None, argv0=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    argv0 = argv0 or [sys.executable, "-B", str(Path(__file__).resolve())]
    if argv[:1] not in (["run"], ["child"]) or "--" not in argv:
        print("usage: fs4_t1_prep_probe.py run --copies N --out ROOT --compare-index F --compare-index-sha256 S -- <args> | "
              "child --edges-out DIR --record F --compare-index F --compare-index-sha256 S -- <args>", file=sys.stderr)
        return 2
    cut = argv.index("--")
    ap = argparse.ArgumentParser(prog=f"fs4_t1_prep_probe.py {argv[0]}", allow_abbrev=False)
    if argv[0] == "run":
        ap.add_argument("--copies", type=int, required=True)
        ap.add_argument("--out", type=Path, required=True)
    else:
        ap.add_argument("--edges-out", type=Path, required=True)
        ap.add_argument("--record", type=Path, required=True)
    ap.add_argument("--compare-index", type=Path, required=True, help="the reference INDEX.json (step (iii)'s set)")
    ap.add_argument("--compare-index-sha256", required=True, help="its pinned sha256")
    a = ap.parse_args(argv[1:cut])
    rest = argv[cut + 1:]
    return run(a, rest, argv0) if argv[0] == "run" else child(a, rest)


if __name__ == "__main__":
    sys.exit(main())
