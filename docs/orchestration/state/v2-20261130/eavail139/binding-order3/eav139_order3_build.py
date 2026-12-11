"""The order 3 job's conda-side driver (ORDER3-BINDING.md §3, steps 2-7, and the C-INPUT / C-FROZEN controls).

It runs inside the job, from the job's ``git archive`` export of M (``--tree``), after the shell has re-flattened
NuWro and passed C-NULL (step 1). It writes ONLY under ``--new``, and refuses to start unless every input in
``inputs.json`` and every frozen 135 file has its committed digest.

    python3 -I -B eav139_order3_build.py verify  --inputs inputs.json --new NEW --tree NEW/code/tree --tag before
    python3 -I -B eav139_order3_build.py build   --inputs inputs.json --new NEW --tree NEW/code/tree
    python3 -I -B eav139_order3_build.py verify  --inputs inputs.json --new NEW --tree NEW/code/tree --tag after

``build`` runs the steps of ``plan()`` in order and STOPs (exit 3) on the first nonzero rc:
* the four ``gen_to_xsec5d.py`` builds;
* Tune v1;
* the phi_t copy;
* the three ``gen5d_flux_reweight.py reweight`` runs;
* the three supplements and GiBUU, in-process, with ``gen5d_flux_supplement``'s globals pointed at NEW (``redirect()``);
* the receipt.

The ``phi-t`` command is never in the plan (the director, 2026-12-04: the recorded phi_t is copied, not rebuilt).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

P = "/pscratch/sd/j/josephrb"
G = f"{P}/MINERvA-OmniFold/3d-unfolding/genie"
S5P = f"{P}/s5p-20260926"
GENS = ("genie_cv", "genie_mec", "nuwro", "gibuu")
REWEIGHT = ("genie_cv", "genie_mec", "nuwro")
KEY = {"genie_cv": "genie_cv", "genie_mec": "genie_mec", "nuwro": "nuwro_cv", "gibuu": "gibuu_cv"}
EXIT_STOP = 3


class Stop(Exception):
    pass


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def under(path, root):
    return os.path.realpath(path) == os.path.realpath(root) or \
        os.path.realpath(path).startswith(os.path.realpath(root).rstrip("/") + "/")


def load_inputs(path):
    doc = json.loads(Path(path).read_text())
    if doc.get("schema") != "eav139-order3-inputs/1":
        raise Stop(f"{path} is not an eav139-order3-inputs/1 file")
    return doc


def role(doc, name):
    hits = [x for x in doc["inputs"] if x["role"] == name]
    if len(hits) != 1:
        raise Stop(f"inputs.json has {len(hits)} entries with role {name!r}")
    return hits[0]["path"]


def verify(doc, tag, new):
    """C-INPUT and C-FROZEN: every listed file has its committed digest. Writes NEW/verify-<tag>.json."""
    rows, bad = [], []
    for group in ("inputs", "frozen"):
        for x in doc[group]:
            got = sha256(x["path"]) if os.path.isfile(x["path"]) else None
            rows.append({"group": group, "path": x["path"], "want": x["sha256"], "got": got})
            if got != x["sha256"]:
                bad.append(x["path"])
    out = Path(new) / f"verify-{tag}.json"
    out.write_text(json.dumps({"tag": tag, "n": len(rows), "bad": bad, "rows": rows}, indent=1) + "\n")
    if bad:
        raise Stop(f"verify {tag}: {len(bad)} file(s) off their committed digest, first {bad[0]}")
    return len(rows)


def plan(doc, new, tree):
    """The ordered steps: (name, kind, payload, outputs). kind 'cmd' is an argv; 'copy' is (src, dst); 'call' is
    a supplement command run in-process after redirect()."""
    py = sys.executable
    gen5d, ff = f"{new}/gen5d", f"{new}/gen5d_fluxfix"
    steps = []
    for g in GENS:
        argv = [py, "-B", f"{tree}/3d-unfolding/genie/gen_to_xsec5d.py", "--generator", g, "--genie-dir", G,
                "--out", f"{gen5d}/{KEY[g]}_xsec5d.npz"]
        if g == "nuwro":
            argv += ["--nuwro-flat5d-glob", f"{gen5d}/nuwro_flat5d/nuwro_flat5d_p*.root",
                     "--nuwro-raw-glob", f"{G}/work_nuwro_p*/nuwro_p*.root"]
        steps.append((f"build {g}", "cmd", argv, [f"{gen5d}/{KEY[g]}_xsec5d.npz"]))
    a1 = [x for x in doc["inputs"] if x["role"] == "A1 (Tune v1 input)"][0]
    steps.append(("tune_v1", "cmd", [py, "-B", f"{tree}/nd-unfolding/s5p_mc_truth_pred.py", "--npz", a1["path"],
                                      "--expect-npz-sha256", a1["sha256"], "--out", f"{gen5d}/mnvtune_v1_xsec5d.npz"],
                  [f"{gen5d}/mnvtune_v1_xsec5d.npz"]))
    for name in ("phi_t.npz", "phi_t.json"):
        src = role(doc, "phi_t (recorded; copied, never rebuilt)" if name.endswith(".npz") else "phi_t record (copied)")
        steps.append((f"copy {name}", "copy", (src, f"{ff}/{name}"), [f"{ff}/{name}"]))
    for g in REWEIGHT:
        steps.append((f"reweight {g}", "cmd",
                      [py, "-B", f"{tree}/3d-unfolding/genie/gen5d_flux_reweight.py", "reweight", "--generator", g,
                       "--out-dir", ff, "--gen5d-dir", gen5d, "--gen5d-tree", tree, "--genie-dir", G],
                      [f"{ff}/{KEY[g]}_xsec5d.npz"]))
    for g in REWEIGHT:
        steps.append((f"supplement {g}", "call", ("supplement", g), [f"{ff}/{KEY[g]}_xsec5d_full.npz"]))
    steps.append(("gibuu", "call", ("gibuu", None), [f"{ff}/gibuu_cv_xsec5d_fluxfix.npz"]))
    return steps


def redirect(gfr, sup, new, tree):
    """Point the unchanged fluxfix modules at the job: outputs under NEW, frozen supplement inputs read in place."""
    gfr.DEFAULTS.update(out_dir=f"{new}/gen5d_fluxfix", gen5d_dir=f"{new}/gen5d", gen5d_tree=tree, genie_dir=G)
    sup.OUT = f"{new}/gen5d_fluxfix"
    sup.SUPP_FILES = dict(sup.SUPP_FILES, nuwro=f"{new}/gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d.root")
    frozen_supp = f"{S5P}/gen5d_fluxfix/supp"
    for k in ("SUPP", "FLUX_SUPP", "GRAPHS_50", "GRAPHS_100"):
        if not under(getattr(sup, k), frozen_supp):
            raise Stop(f"sup.{k} = {getattr(sup, k)} is not the frozen supplement dir")
    for g in ("genie_cv", "genie_mec"):
        if not under(sup.SUPP_FILES[g], frozen_supp):
            raise Stop(f"sup.SUPP_FILES[{g}] is not under the frozen supplement dir")


def load_modules(tree):
    sys.path.insert(0, f"{tree}/3d-unfolding/genie")
    import gen5d_flux_reweight as gfr      # noqa: E402
    import gen5d_flux_supplement as sup    # noqa: E402
    return gfr, sup


def build(doc, new, tree, log=print):
    for name, kind, payload, outs in plan(doc, new, tree):
        for o in outs:
            if not under(o, new):
                raise Stop(f"{name}: output {o} is not under {new}")
            if os.path.exists(o):
                raise Stop(f"{name}: {o} exists; refusing to overwrite")
        log(f"STEP {name} start")
        if kind == "cmd":
            rc = subprocess.run(payload, cwd=new).returncode
        elif kind == "copy":
            src, dst = payload
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            rc = 0 if sha256(src) == sha256(dst) else 1
        else:
            gfr, sup = load_modules(tree)
            redirect(gfr, sup, new, tree)
            cmd, g = payload
            ns = types.SimpleNamespace(generator=g, parity_n=20000)
            try:
                (sup.cmd_supplement if cmd == "supplement" else sup.cmd_gibuu)(ns)
                rc = 0
            except SystemExit as e:
                rc = e.code if isinstance(e.code, int) else 1
        missing = [o for o in outs if not os.path.isfile(o)]
        log(f"STEP {name} rc={rc} missing={missing}")
        if rc != 0 or missing:
            raise Stop(f"{name}: rc={rc}, missing outputs {missing}")
    products = sorted(str(p) for p in Path(new).rglob("*.npz") if p.is_file())
    rec = {"schema": "eav139-order3-receipt/1", "tree": tree,
           "products": [{"path": p, "sha256": sha256(p), "bytes": os.path.getsize(p)} for p in products]}
    Path(new, "order3-receipt.json").write_text(json.dumps(rec, indent=1) + "\n")
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["verify", "build"])
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--tree", required=True)
    ap.add_argument("--tag", choices=["before", "after"])
    a = ap.parse_args(argv)
    if not a.new.startswith(f"{P}/eav139-order3-") or not os.path.isdir(a.new):
        print(f"[STOP] --new must be an existing {P}/eav139-order3-<date> dir")
        return EXIT_STOP
    try:
        doc = load_inputs(a.inputs)
        if a.mode == "verify":
            if not a.tag:
                raise Stop("verify needs --tag")
            print(f"VERIFY {a.tag} OK n={verify(doc, a.tag, a.new)}")
        else:
            rec = build(doc, a.new, a.tree)
            print(f"BUILD OK products={len(rec['products'])}")
    except Stop as e:
        print(f"[STOP] {e}")
        return EXIT_STOP
    return 0


if __name__ == "__main__":
    sys.exit(main())
