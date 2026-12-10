"""Does the wrapper code bound at the next M change what the pilot measures? (The director, 2026-12-09, after #1905,
#1907 and #1917 moved seven bound wrapper files: "each member's output arrays are unchanged and only meta fields are
added"; if a member's numeric output changes, STOP.)

Runs every member's wrapper on the repository's own stand-in worlds, once at the OLD tree and once at the NEW tree,
each in a fresh ``python3 -I`` with that tree's code and fixtures, writing to the SAME absolute out directory:

* m1 ensemble_data (float32): test_ensemble_data's ``World.synthetic_attempt`` (identical in both trees), which runs
  the real binning, extraction, float32 column and union side file on fake unfolding weights;
* m5 ens_s5p_nullexp, m6 ens_s5n_pseudo, m7 ens_pvl_unfold (closure and data): run() with the stand-in writers of
  nd-unfolding/tests (nullexp_mods, make_mods, pvl_mods).

Then compares:

* every npz: the same files, and every array's dtype, shape and bytes equal, except arrays holding JSON meta, which
  are parsed: the NEW meta must keep every OLD key and value, and may add keys (reported). Two keys may change:
  ``code_sha256`` (it digests the wrapper code, which changed) and ``product_identity_sha256`` (a side file's link to
  its product: a hash of the product's arrays AND meta), the latter only where the driver re-derived the link from the
  product file in BOTH trees and that product file itself passed (arrays equal, meta only added);
* every json record: the NEW keys must include the OLD keys (added keys reported); values are per-run, not compared.

The stand-in writers are fixtures, not the producers: the producers' numerics are pinned by producer commit and do not
change with the wrapper. What this checks is what the wrapper does to them: capture, union side files, columns, meta.

ORIGINS (added after re-smoke 62939309, where m7's after-run origins check refused on pvl's two-directory producer
layout, ens_capture.py origins_after): every wrapper that calls ``cap.producer_first`` (found by AST in the tree; the
set must be exactly WRAPPERS) runs its REAL ``load_modules`` against a stub producer git checkout with the producer's
layout (STUBS), then evaluates its OWN ``record["module_origins_after"] = ...`` expression, taken from its source, in a
fresh ``python3 -I``. PASS for a wrapper: the expression returns pass true, and the same expression returns pass false
once an untracked .py sits in the first producer directory (the control: the check is not vacuous). The stand-in
worlds above never reach this path (their mods carry no ``_producer_dirs``).

    python3 -I -B wrapper_delta_check.py OLD_TREE NEW_TREE      # exit 0 = numeric outputs unchanged and ORIGINS pass
    python3 -I -B wrapper_delta_check.py --origins TREE         # the ORIGINS part alone, on one tree
"""
import ast
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

#: meta keys whose values must change when the wrapper code changes (they digest it)
CODE_KEYS = {"code_sha256"}
LINK_KEY = "product_identity_sha256"

DRIVER = r'''
import contextlib, hashlib, io, json, sys, unittest
from pathlib import Path
from unittest import mock
root, out = Path(sys.argv[1]), Path(sys.argv[2])
sys.path[:0] = [str(root / "nd-unfolding/tests"), str(root / "nd-unfolding/ensemble")]
import numpy as np

# m1 first: ensemble_data imports the real producer modules itself
import test_ensemble_data as td
class T(td.World, unittest.TestCase):
    def runTest(self):
        pass
t = T()
t.root = out / "m1"
t.root.mkdir(parents=True)
pushes = [(1.375 + 1e-12) / 1.25, (5.75 + 1e-12) / 2.5]           # test_ensemble_data's float32 pass case
with contextlib.redirect_stdout(io.StringIO()):
    rc_m1 = t.synthetic_attempt(t.root / "out", "float32", pushes=pushes)

import ens_capture as cap
import ensemble_common as ec
import test_ens_capture as tc
patches = [mock.patch.object(cap, "guard_or_refuse", lambda refs, root: None)]
if hasattr(cap, "normalization"):
    patches.append(mock.patch.object(cap, "normalization", lambda npz, mode: tc.NORM))
for p in patches:
    p.start()
import test_ens_s5p_nullexp_pvl as tn
import test_ens_s5n_pseudo as ts
import ens_s5p_nullexp as wn, ens_pvl_unfold as wp, ens_s5n_pseudo as ws
rcs = {
    "m1-float32": rc_m1,
    "m5": wn.run(tn.nargv(out / "m5"), tn.nullexp_mods(), definition="135"),
    "m6": ws.run(ts.argv(out / "m6", "--truth", "nominal", "--pseudo-seeds", "5:7"), ts.make_mods(), definition="135"),
    "m7-closure": wp.run(tn.pargv(out / "m7c.npz", "--closure"), tn.pvl_mods(), definition="135"),
    "m7-data": wp.run(tn.pargv(out / "m7d.npz"), tn.pvl_mods(), definition="135"),
}

def meta_of(a):
    if a.dtype.kind in "US" and a.size == 1:
        try:
            v = json.loads(str(a.reshape(-1)[0]))
            return v if isinstance(v, dict) else None
        except ValueError:
            return None
    return None

def load(f):
    with np.load(f, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}

files, records, links = {}, {}, {}
for f in sorted(out.rglob("*.npz")):
    rel = str(f.relative_to(out))
    arrs = {}
    for k, a in load(f).items():
        m = meta_of(a)
        arrs[k] = ({"meta": m} if m is not None else
                   {"dtype": str(a.dtype), "shape": list(a.shape),
                    "sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()})
    files[rel] = arrs
    if f.name.endswith(".union.npz"):                 # re-derive the side file's link from the product on disk
        side = arrs.get("meta", {}).get("meta", {})
        product = f.parent.parent / (f.name[:-len(".union.npz")] + ".npz")
        found = product.is_file()
        links[rel] = {"product": str(product.relative_to(out)) if found else None,
                      "ok": found and ec.product_identity_sha256(load(product)) == side.get("product_identity_sha256")}
for f in sorted(out.rglob("*.json")):
    try:
        d = json.loads(f.read_text())
    except ValueError:
        continue
    name = str(f.relative_to(out))
    name = name.split("-")[0] + "-" + name.split("-")[1] if name.rsplit("/", 1)[-1].startswith("RUN-") else name
    records[name] = sorted(d) if isinstance(d, dict) else None
print(json.dumps({"rcs": rcs, "files": files, "records": records, "links": links}, sort_keys=True))
'''


#: the wrappers that load a producer checkout through cap.producer_first (the tree must have exactly these)
WRAPPERS = ("ens_ll5d_b", "ens_pvl_unfold", "ens_s5n_pseudo", "ens_s5p_nullexp")
#: a stub producer checkout: the producer's directory layout, and modules whose imports satisfy every wrapper's
#: load_modules identity checks (pvl_unfold.onc/L/s5c_unfold, s5e_trace.s5n_pseudo, ...)
STUBS = {
    "nd-unfolding/omnifold_nn_core.py": "",
    "nd-unfolding/s5c_unfold.py": "",
    "nd-unfolding/s5n_pseudo.py": "import s5c_unfold\n",
    "nd-unfolding/s5e_trace.py": "import s5n_pseudo\n\n\ndef flat_index(*args, **kwargs):\n    return None\n",
    "nd-unfolding/s5p_numerics.py": "import s5c_unfold\nimport s5e_trace\n",
    "nd-unfolding/s5p_nullexp.py": "import s5c_unfold\nimport s5n_pseudo\nimport s5p_numerics\n",
    "nd-unfolding/s5e_candidate.py": "import s5n_pseudo\n",
    "nd-unfolding/fd_1b_mc.py": "import s5n_pseudo\n",
    "nd-unfolding/ll5d.py": "",
    "nd-unfolding/ll5d_b.py": "import s5n_pseudo\n",
    "nd-unfolding/pv-ladder/pvl_lib.py": "",
    "nd-unfolding/pv-ladder/pvl_unfold.py": "import omnifold_nn_core as onc\nimport pvl_lib as L\nimport s5c_unfold\n",
    "2d-unfolding/lr_stub.py": "",
}

ORIGINS_DRIVER = r"""
import ast, importlib, json, sys
from pathlib import Path
tree, stub, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(tree / "nd-unfolding/ensemble"))
out = {"wrapper": name}
try:
    w = importlib.import_module(name)
    calls = [ast.unparse(n.value) for n in ast.walk(ast.parse(Path(w.__file__).read_text()))
             if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Subscript)
             and isinstance(n.targets[0].slice, ast.Constant) and n.targets[0].slice.value == "module_origins_after"]
    out["call"] = calls
    if len(calls) != 1:
        raise RuntimeError(f"{len(calls)} module_origins_after assignments, not 1")
    mods = w.load_modules(stub, pinned=None)
    out["dirs"] = [Path(d).relative_to(stub).as_posix() for d in mods["_producer_dirs"]]

    class Mode:
        def pinned_code(self):
            return None
    ns = {"cap": w.cap, "mods": mods, "mode": Mode(), "producer_repo": stub, "Path": Path}
    expr = compile(ast.parse(calls[0], mode="eval"), "<module_origins_after>", "eval")
    rec = eval(expr, ns)
    out["after"] = {"pass": rec.get("pass"), "error": rec.get("error")}
    probe = Path(mods["_producer_dirs"][0]) / "wdc_untracked_probe.py"
    probe.write_text("X = 1\n")
    try:
        rec = eval(expr, ns)
    finally:
        probe.unlink()
    out["control"] = {"pass": rec.get("pass"), "error": rec.get("error")}
except Exception as exc:
    out["error"] = f"{type(exc).__name__}: {exc}"
print(json.dumps(out))
"""


def wrappers_in(tree):
    """The ensemble modules that call producer_first, by AST."""
    found = set()
    for f in sorted((Path(tree) / "nd-unfolding/ensemble").glob("ens_*.py")):
        for n in ast.walk(ast.parse(f.read_text())):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", None)) == "producer_first":
                found.add(f.stem)
    return found


def make_stub(root):
    root = Path(root)
    for rel, text in STUBS.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    git = ["git", "-C", str(root), "-c", "user.name=wdc", "-c", "user.email=wdc@invalid", "-c", "core.hooksPath=/dev/null"]
    for cmd in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "stub producer"]):
        r = subprocess.run(git + cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"REFUSED: the stub producer checkout: git {cmd[0]}: {r.stderr.strip()}")


def origins_verdict(found, results):
    """(failures, lines) from the wrappers found by AST and each wrapper's driver result."""
    lines, bad = [], 0
    if set(found) != set(WRAPPERS):
        bad += 1
        lines.append(f"FAIL ORIGINS: the wrappers calling producer_first are {sorted(found)}, not {list(WRAPPERS)}")
    for name in WRAPPERS:
        r = results.get(name) or {"error": "no result"}
        after, control = r.get("after") or {}, r.get("control") or {}
        ok = "error" not in r and after.get("pass") is True and control.get("pass") is False
        bad += not ok
        lines.append(f"{'ok  ' if ok else 'FAIL'} ORIGINS {name}: dirs {r.get('dirs')}; after {after or '-'}; "
                     f"control (untracked probe) {control or '-'}" + (f"; error {r['error']}" if "error" in r else ""))
    lines.append(f"ORIGINS {'PASS' if bad == 0 else 'FAIL'} ({bad} failures)")
    return bad, lines


def origins(tree):
    tree = Path(tree).resolve()
    stub = Path(tempfile.mkdtemp(prefix="wdc-prod-")).resolve()      # /var is /private/var on macOS
    try:
        make_stub(stub)
        results = {}
        for name in WRAPPERS:
            r = subprocess.run([sys.executable, "-I", "-B", "-c", ORIGINS_DRIVER, str(tree), str(stub), name],
                               capture_output=True, text=True, cwd=stub, timeout=600)
            try:
                results[name] = json.loads(r.stdout.strip().splitlines()[-1])
            except (IndexError, ValueError):
                results[name] = {"error": f"driver rc {r.returncode}: {r.stderr.strip()[-500:]}"}
        return origins_verdict(wrappers_in(tree), results)
    finally:
        shutil.rmtree(stub)


def run(tree, out):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", DRIVER, str(tree), str(out)], capture_output=True, text=True,
                       cwd=tree, timeout=900)
    if r.returncode != 0:
        raise SystemExit(f"REFUSED: the driver failed at {tree}:\n{r.stderr[-3000:]}")
    return json.loads(r.stdout.strip().splitlines()[-1])


def compare_file(a, b):
    """(failures, notes, changed links) for one npz present in both trees."""
    fails, notes, link_changed = [], [], False
    if sorted(a) != sorted(b):
        return [f"array names differ: old {sorted(a)} new {sorted(b)}"], notes, link_changed
    for k in sorted(a):
        if "meta" in a[k] or "meta" in b[k]:
            ma, mb = a[k].get("meta"), b[k].get("meta")
            if ma is None or mb is None:
                fails.append(f"{k}: meta in one tree only")
                continue
            lost = sorted(set(ma) - set(mb))
            changed = sorted(x for x in set(ma) & set(mb) if ma[x] != mb[x])
            bad = [x for x in changed if x not in CODE_KEYS | {LINK_KEY}]
            link_changed = LINK_KEY in changed
            if lost or bad:
                fails.append(f"{k}: meta keys lost {lost}, changed {bad}")
            notes.append(f"{k}: added {sorted(set(mb) - set(ma)) or '-'}; changed {changed or '-'}")
        elif a[k] != b[k]:
            fails.append(f"{k}: array differs: old {a[k]} new {b[k]}")
    return fails, notes, link_changed


def compare(old, new):
    lines, bad = [], 0
    lines.append(f"exit codes: old {old['rcs']} new {new['rcs']}")
    if old["rcs"] != new["rcs"] or any(v != 0 for v in new["rcs"].values()):
        bad += 1
        lines.append("FAIL: the exit codes differ or are not 0")
    if sorted(old["files"]) != sorted(new["files"]):
        bad += 1
        lines.append(f"FAIL: npz files differ: old-only {sorted(set(old['files']) - set(new['files']))} "
                     f"new-only {sorted(set(new['files']) - set(old['files']))}")
    common = sorted(set(old["files"]) & set(new["files"]))
    results = {f: compare_file(old["files"][f], new["files"][f]) for f in common}
    n_num = sum(1 for f in common for k in old["files"][f] if "meta" not in old["files"][f][k])
    for f in common:
        fails, notes, link_changed = results[f]
        if link_changed:                       # allowed only if re-derived in both trees from a product that passed
            lo, ln = old["links"].get(f), new["links"].get(f)
            p = ln and ln["product"]
            if not (lo and ln and lo["ok"] and ln["ok"] and p == lo["product"] and p in results and not results[p][0]):
                fails = fails + [f"{LINK_KEY} changed and is not explained: link old {lo} new {ln}"]
            else:
                notes = notes + [f"{LINK_KEY}: re-derived from {p} in both trees; {p} passed (meta only added)"]
        bad += len(fails)
        lines.extend(f"FAIL {f}:{x}" for x in fails)
        lines.extend(f"     {f}:{x}" for x in notes)
    lines.append(f"compared {len(common)} npz files, {n_num} numeric arrays: "
                 f"{'all bit-identical' if not any(r[0] for r in results.values()) else 'SEE FAIL lines'}")
    for name in sorted(set(old["records"]) | set(new["records"])):
        ka, kb = old["records"].get(name), new["records"].get(name)
        if ka is None or kb is None:
            if ka != kb:
                bad += 1
                lines.append(f"FAIL record {name}: in one tree only")
            continue
        lost = sorted(set(ka) - set(kb))
        if lost:
            bad += 1
            lines.append(f"FAIL record {name}: keys lost {lost}")
        lines.append(f"record {name}: added keys {sorted(set(kb) - set(ka)) or '-'}")
    lines.append(f"WRAPPER-DELTA {'PASS: numeric outputs unchanged, meta only added' if bad == 0 else 'FAIL'}"
                 f" ({bad} failures)")
    return bad, lines


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] == "--origins":
        tree = Path(argv[1]).resolve()
        head = subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        bad, lines = origins(tree)
        print(f"wrapper_delta_check --origins: tree {head}")
        print("\n".join(lines))
        return 0 if bad == 0 else 1
    if len(argv) != 2:
        print("usage: wrapper_delta_check.py OLD_TREE NEW_TREE | --origins TREE", file=sys.stderr)
        return 2
    old_tree, new_tree = (Path(x).resolve() for x in argv)
    heads = [subprocess.run(["git", "-C", str(t), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
             for t in (old_tree, new_tree)]
    out = Path(tempfile.mkdtemp(prefix="wdc-")) / "out"
    try:
        old, new = run(old_tree, out), run(new_tree, out)
    finally:
        shutil.rmtree(out.parent)
    bad, lines = compare(old, new)
    obad, olines = origins(new_tree)
    print(f"wrapper_delta_check: old {heads[0]} new {heads[1]}")
    print("\n".join(lines + olines))
    print(f"WRAPPER-CHECK {'PASS' if bad + obad == 0 else 'FAIL'}")
    return 0 if bad + obad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
