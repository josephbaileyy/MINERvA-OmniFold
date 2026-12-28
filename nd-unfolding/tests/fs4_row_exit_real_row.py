#!/usr/bin/env python3
"""Real T1 rows with and without fs4_row_exit.py: the same products (T1-EXIT-1224)?

    nice -n 19 <a python3 with ROOT and LightGBM>/bin/python3 -B nd-unfolding/tests/fs4_row_exit_real_row.py OUT.json

A stability, a closure and a C3 row run as the job runs them, `python3 nd-unfolding/fs4_t1_entry.py run ...`, each in its
own process, with ROOT, the driver's refinement and LightGBM's estimators all real. The input is test_fs4_t1_entry's
made-up staged tree. A start-up file (sitecustomize) puts that tree's paths and sums where the entry has the ones at NERSC;
it also notes the import
of ROOT, every exit routine and finalizer a row registers, and any file open for writing or child
process left when the wrapper ends the process; and each run's temporary folder must be empty after it. Nothing else is replaced. Each row runs three times into the same paths: plain, plain again, and through the wrapper.
Plain against plain shows which fields change by themselves (times, memory). Any other difference is a failure.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ND), str(ND / "tests")]
SITE = """import atexit, json, os, stat, sys, weakref
def _say(what, x):
    os.write(2, f"[made-up] {what}: {x}\\n".encode())
_reg, _end, _fin = atexit.register, os._exit, weakref.finalize.__init__
def register(f, *a, **k):
    _say("exit routine", f"{getattr(f, '__module__', None)}.{getattr(f, '__qualname__', repr(f))}")
    return _reg(f, *a, **k)
def finalize(self, obj, f, *a, **k):
    _say("finalizer", f"{getattr(f, '__module__', None)}.{getattr(f, '__qualname__', repr(f))}")
    _fin(self, obj, f, *a, **k)
def end(rc):
    for n in os.listdir("/proc/self/fd"):
        try:
            if int(n) > 2 and stat.S_ISREG(os.fstat(int(n)).st_mode) and int(open(f"/proc/self/fdinfo/{n}").read().split()[3], 8) & 3:
                _say("open for writing at the end", os.readlink(f"/proc/self/fd/{n}"))
        except OSError:
            pass
    for t in os.listdir("/proc/self/task"):
        for c in open(f"/proc/self/task/{t}/children").read().split():
            _say("child process at the end", c)
    _say("the wrapper ends the process", rc)
    _end(rc)
atexit.register, os._exit, weakref.finalize.__init__ = register, end, finalize
_d = json.load(open(os.environ["FS4_MADE_UP"]))
sys.path.insert(0, _d["nd"])
import fs4_t0_entry, rounding_mechanism_probe
sys.path.remove(_d["nd"])
_st = _d["staged"]
_st["ratios"] = {k: tuple(v) for k, v in _st["ratios"].items()}
fs4_t0_entry.roots = lambda repo: _st
rounding_mechanism_probe.STABILITY.update(_d["rules"])
sys.addaudithook(lambda e, a: e == "import" and a[0] == "ROOT" and _say("import", "ROOT"))
"""
#: the only fields that may change: times, and the sidecar's sum of a product that holds times
TIMES = {"seconds", "seconds_unfold", "seconds_load", "gate_seconds"}


def flat(x, at=""):
    """{path: leaf} of a JSON value"""
    if isinstance(x, dict) and x:
        return {k: v for n, y in x.items() for k, v in flat(y, f"{at}/{n}").items()}
    if isinstance(x, list) and x:
        return {k: v for n, y in enumerate(x) for k, v in flat(y, f"{at}/{n}").items()}
    return {at: x}


def main() -> int:
    import numpy as np
    import test_fs4_t0 as T
    import test_fs4_t1_entry as TE
    tmp = tempfile.TemporaryDirectory()
    d = Path(tmp.name).resolve()
    st = TE.write_t1_fixture(d)
    (d / "site").mkdir()
    (d / "site/sitecustomize.py").write_text(SITE)
    (d / "made-up.json").write_text(json.dumps({"nd": str(ND), "staged": st, "rules": TE.stability_rules(st, d)}))
    env = {**os.environ, "PYTHONPATH": str(d / "site"), "FS4_MADE_UP": str(d / "made-up.json"), "PYTHONDONTWRITEBYTECODE": "1",
           "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"}
    root, pu = d / "t1", d / "prep-unused"
    rows = {"S": (TE.t0row("R", T.stability_argv(st, d, "p_S", pu / "S", pair="-:-")),
                  TE.t0row("R", T.stability_argv(st, d, "r_S", d / "runs/S", pair="-:1"))),
            "B": (TE.t0row("R", T.closure_argv(st, d, "p_B", pu / "B")), TE.t0row("R", T.closure_argv(st, d, "r_B", d / "runs/B"))),
            "C3": (TE.t0row("R", T.c3_argv(st, "R", pu / "C3")), TE.t0row("R", T.c3_argv(st, "R", d / "runs/C3")))}

    def go(argv, wrap=False, temp=None):
        e = env
        if temp:
            temp.mkdir()
            e = {**env, "TMPDIR": str(temp)}
        p = subprocess.run([sys.executable] + (["nd-unfolding/fs4_row_exit.py"] if wrap else []) + ["nd-unfolding/fs4_t1_entry.py"]
                           + [str(a) for a in argv], cwd=ND.parent, env=e, capture_output=True, text=True, timeout=1200)
        return p.returncode, p.stdout, p.stderr

    def must(r, what):
        if r[0] != 0:
            raise SystemExit(f"{what}: exit {r[0]}\n{r[1][-1500:]}\n{r[2][-3000:]}")
        return r

    def row(k):
        """[(files' bytes, log)] of the three runs of row k, all written to the same paths"""
        got, out = [], d / "runs" / k
        for n, wrap in enumerate((False, False, True)):
            r = must(go(["run", "--root", str(root), "--task-id", k, "--"] + rows[k][1], wrap, d / f"temp-{k}-{n}"), f"{k} run {n}")
            got.append(({str(p.relative_to(out)): p.read_bytes() for p in sorted(out.rglob("*")) if p.is_file()}, r[1] + r[2]))
            out.rename(d / f"kept-{k}-{n}")
        return got

    def read(files):
        """({array name: (dtype, shape, sha256)}, {field: value} of the product's meta and of the sidecar)"""
        import io
        arr, fields = {}, {}
        for name, b in files.items():
            if name.endswith(".npz"):
                with np.load(io.BytesIO(b), allow_pickle=False) as z:
                    for a in z.files:
                        if a == "meta":
                            fields.update(flat(json.loads(str(z[a])), "product"))
                        else:
                            arr[a] = (str(z[a].dtype), list(z[a].shape), hashlib.sha256(z[a].tobytes()).hexdigest())
            else:
                fields.update(flat(json.loads(b), "sidecar"))
        return arr, fields

    with ThreadPoolExecutor(3) as ex:
        list(ex.map(lambda k: must(go(["prep", "--root", str(root), "--key", k, "--"] + rows[k][0]), f"prep {k}"), rows))
        (d / "rows.json").write_text(json.dumps({k: k for k in rows}))
        must(go(["members", "--root", str(root), "--rows", str(d / "rows.json")]), "members")
        res = dict(zip(rows, ex.map(row, rows)))
    doc, ok = {}, True
    for k, runs in res.items():
        (a0, f0), (a1, f1), (a2, f2) = (read(files) for files, _ in runs)
        differ = lambda x, y: sorted(n for n in x.keys() | y.keys() if x.get(n) != y.get(n) or (n in x) != (n in y))
        doc[k] = {"files": sorted("." + n.split(".", 1)[1] for n in runs[0][0]), "same files": len({tuple(sorted(f)) for f, _ in runs}) == 1, "arrays": len(a0),
                  "arrays the same in all three": bool(a0) and a0 == a1 == a2, "fields": len(f0),
                  "fields that differ, plain and plain": differ(f0, f1), "fields that differ, plain and wrapped": differ(f0, f2),
                  "ROOT imported": ["[made-up] import: ROOT" in log for _, log in runs],
                  "records naming the wrapper": sorted(n for n, v in f2.items() if "fs4_row_exit" in f"{n} {v}")}
        other = [n for n in differ(f0, f2) if n.split("/")[-1] not in TIMES and n != "sidecar/product_sha256"]
        doc[k]["other fields that differ"] = other
        said = lambda what: sorted({line.split(": ", 1)[1] for line in runs[2][1].splitlines() if line.startswith(f"[made-up] {what}: ")})
        doc[k].update({w: said(w) for w in ("exit routine", "finalizer", "open for writing at the end", "child process at the end",
                                         "the wrapper ends the process")})
        doc[k]["temporary files left"] = sorted(p.name for n in range(3) for p in (d / f"temp-{k}-{n}").iterdir())
        doc[k]["ok"] = (not other and not doc[k]["open for writing at the end"] and not doc[k]["child process at the end"]
                        and not doc[k]["temporary files left"] and doc[k]["the wrapper ends the process"] == ["0"] and all(doc[k]["ROOT imported"])
                        and doc[k]["same files"] and doc[k]["files"] == [".npz", ".pfb.json"] and doc[k]["arrays the same in all three"]
                        and not doc[k]["records naming the wrapper"])
        ok &= doc[k]["ok"]
    doc = {"python": sys.version.split()[0], "sha256": {n: hashlib.sha256((ND / n).read_bytes()).hexdigest()
                                                       for n in ("fs4_row_exit.py", "fs4_t1_entry.py")}, "rows": doc, "ok": ok}
    Path(sys.argv[1]).write_text(json.dumps(doc, indent=1) + "\n")
    print(json.dumps(doc, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
