#!/usr/bin/env python3
"""The same steps on an assembly in version 2's real format: assembler, converter, C_resp, then every step of rehearse.py. All numbers are made up.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE; then, from DIR/repo:   rehearse_format.py --members FOLDER --home V1HOME

rehearse.py starts from version 1's files. Two things can't be seen there, and are here: whether the later steps read what the assembler and the
converter write, and whether the flux bootstrap's control B1 holds when the Flux block was summed on the union grid and is rebuilt from the
fine-grid files.

FOLDER holds ens-build's made-up members with their inputs file. Two of its inputs are replaced, because version 1's programs pin them: the flux
constraint is the real, public file, and the model covariance is version 1's own, on this central value. The C_resp members are the central
value with small shifts. The run-period files are version 1's numbers with this world's sha256
and trace share: their programs aren't run here. The predictions are MINERvA Tune v1's truth times one factor, so that it is near this world's
central value, and generators near that.

The made-up union files are off their fine-grid files by 7e-16 at most, the real universes' by 3.6e-14 (state/.../v2-plumbing-20261222/run-316).
--off 3.62e-14 puts that into the universes' members before the assembler reads them.

There is nothing to compare the numbers with. PASS means that every step ends with 0 and that no digest is open. The controls of the flux
bootstrap are printed in full, because this world has no secret. It uses the clone's assembler, whatever version that is, and prints its sha256.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent)]
import rehearse as H  # noqa: E402

R, ND, M, C, sha, arrays, dump = H.R, H.ND, H.M, H.C, H.sha, H.arrays, H.dump
import test_build_cresp as TB  # noqa: E402  (its made-up response members)
import v2_cresp as VC  # noqa: E402

DEFINITION = ND / "pv-ladder/readouts/h2_definition.json"
CONSTRAINT = R / next(v for k, v in M.MOVED.items() if k.endswith("sorted_NuEConstraint_FHC_RHC_IMD.txt"))


def pin(p: Path) -> dict:
    return {"path": str(p), "sha256": sha(p)}


def off(members: Path, g: Path, c: dict, e: float) -> dict:
    """The universes' class with every union-grid value off by up to e, relative: new side files, so a new manifest and report."""
    m, (m0,) = g / "universe", c["manifests"]
    (m / "ensemble-union").mkdir(parents=True)
    note, cols, *rows = (members / m0["path"]).read_text().splitlines()
    cols, out, rng = cols.split("\t"), [], np.random.default_rng(3)
    for r in rows:
        r = dict(zip(cols, r.split("\t")))
        shutil.copyfile(members / m0["root"] / r["product"], m / r["product"])
        z = arrays(members / m0["root"] / r["side"])
        np.savez(m / r["side"], **{**z, "union_xsec": z["union_xsec"] * (1 + e * rng.uniform(-1, 1, z["union_xsec"].shape))})
        out.append("\t".join({**r, "side_sha256": sha(m / r["side"])}[k] for k in cols))
    (g / "universe.tsv").write_text("\n".join([note, "\t".join(cols), *out, ""]))
    new = pin(g / "universe.tsv")
    rep = json.loads((members / m0["report"]["path"]).read_bytes())
    dump(g / "universe.json", {**rep, "manifest": {"sha256": new["sha256"]}})
    return {"rosters": c["rosters"], "manifests": [{**new, "root": str(m), "report": pin(g / "universe.json")}]}


def assembly(st, members: Path, g: Path, e: float) -> np.ndarray:
    """The assembler's own run on the members, and the converter's. Returns f."""
    d = json.loads((members / "inputs.json.txt").read_bytes())
    f = arrays(members / "assembly.npz")["f"]
    cm = json.loads((ND / "pv-ladder/readouts/cmodel_5d.json").read_bytes())
    S = np.asarray(cm["S"], float)
    frac = S.T @ S
    frac = (frac + frac.T) / 2
    np.savez(g / "cmodel.npz", C_model=frac, C_abs=H.sa.model_abs(f, frac))
    dump(R / M.CMODEL, {**cm, "x": f.tolist()})

    def full(x):                                             # the members stay where they are
        if isinstance(x, dict):
            return {k: str(members / v) if k in ("path", "root") else full(v) for k, v in x.items()}
        return [full(v) for v in x] if isinstance(x, list) else x
    d = {**full(d), "flux_constraint": pin(CONSTRAINT), "cmodel": {**pin(g / "cmodel.npz"), "key": "C_model", "abs_key": "C_abs"}}
    if e:
        d["classes"]["universe"] = off(members, g, d["classes"]["universe"], e)
    p = dump(g / "inputs.json", d)
    H.commit("the C_model record of this world", R / M.CMODEL)
    a = st.w / "runs/assembly.npz"
    st.prog("v2_s1_assemble.py", "--inputs", p, "--expect-inputs-sha256", sha(p), "--out", a)
    js = a.with_suffix(".json")
    st.prog("v2_to_s1_layout.py", "convert", "--assembly", a, "--assembly-sha256", sha(a), "--readout", js, "--readout-sha256", sha(js), "--inputs", p,
            "--definition-label", "139", "--definition", DEFINITION, "--out", g / "s1_assembly.npz")
    (g / "flux").mkdir()
    shutil.copyfile(g / "s1_assembly.json", g / "flux/s1_assembly.json")
    for i in range(100):
        shutil.copyfile(members / f"universe/S1_Flux_{i}.npz", g / f"flux/S1_Flux_{i}.npz")
    return f


def cresp(st, members: Path, g: Path) -> None:
    """v2_cresp.py on response members near this central value, with a class record and table as tests/test_v2_cresp.py makes them."""
    x0, root = arrays(members / "central/data_b-_j-.npz")["xsec_flat"], g / "cresp-members"
    rng, x = np.random.default_rng(7), {"zero": x0}
    for s, k in TB.SHIFT.items():
        pattern = rng.uniform(-1, 1, x0.size) + 1                # a common part, or the shift would average out over a cell's many bins
        x |= {f"{s}_m1": x0 * (1 - k * pattern), f"{s}_p1": x0 * (1 + k * pattern)}
    rows, table = [], []
    for v in VC.VARIANTS:
        s = VC.stem(v)
        p = root / f"{s}/product/{s}.npz"
        p.parent.mkdir(parents=True)
        np.savez_compressed(p, xsec_flat=x[v], shape=np.array(H.sa.s1.fine_shape()), meta=json.dumps(TB.meta(v)))
        rows.append({**{c: "-" for c in VC.va.MANIFEST_COLUMNS}, "member": p.name, "product": str(p.relative_to(root)), "product_sha256": sha(p)})
        table.append({"name": s, "producer_argv": ["--expect-npz-sha256", TB.fake(v, "npz"), "--expect-bkg-sha256", TB.fake(v, "bkg")]})
    cols, n = VC.va.MANIFEST_COLUMNS, len(rows)
    body = "\n".join([VC.va.MANIFEST_HEADER, "\t".join(cols), *("\t".join(r[c] for c in cols) for r in rows), ""])
    h = H.hashlib.sha256(body.encode()).hexdigest()
    (g / "record.txt").write_text(f"== HOOK STDOUT\n{json.dumps({'members': n, 'manifest': f'/x/class-manifest.tsv:{h}'})}\nCERTIFIED: cresp139, {n} of {n} C_resp rows\n"
                                  f"== HOOK RC 0\n== FILE class-manifest.tsv sha256={h} bytes={len(body)}\n{body}== END\n")
    dump(g / "table.json", {"schema": "ensemble-arrays-a/1", "class": "cresp139", "members": table})
    p = dump(g / "cresp-inputs.json", {"schema": "v2-cresp-inputs/1", "definition": "139", "h2_definition": pin(DEFINITION), "assembly": pin(g / "s1_assembly.npz"),
                                       "source_assembly_sha256": sha(st.w / "runs/assembly.npz"), "members_table": pin(g / "table.json"), "record": pin(g / "record.txt"), "root": str(root)})
    st.prog("v2_cresp.py", "--inputs", p, "--expect-inputs-sha256", sha(p), "--out-dir", g / "cresp")


def rest(home: Path, f: np.ndarray, w: Path, g: Path) -> None:
    """The run-period files, the central value, Tune v1's truth and the jobs' folders."""
    ro = H.V1 / "fd/readout"
    per, au = (json.loads((ro / f"fd_ct_5b_{x}.json").read_bytes()) for x in ("periods", "audit"))
    new = {"s1_npz": sha(g / "s1_assembly.npz"), "cresp": sha(g / "cresp/cresp.npz")}
    P, M_ = np.array(per["C_PL5D"]["C_PL5D_rel"]), arrays(g / "cresp/cresp.npz")["C_total_resp"] / np.outer(f, f)
    per["C_PL5D"]["trace_share"] = float(np.trace(P) / np.trace(M_ + P))     # the one number the block compares with this assembly
    dump(g / "periods.json", {**per, "inputs_sha256": {**per["inputs_sha256"], **new}})
    dump(g / "audit.json", {**au, "definition": "139", "code_sha256": {**au["code_sha256"], "v2_period_audit.py": sha(ND / "v2_period_audit.py")},
                            "inputs_sha256": {**au["inputs_sha256"], **new, "readout_5b": sha(g / "periods.json"), "cmodel_json": sha(R / M.CMODEL)}})
    t = arrays(home / H.HOME["tune"][0])
    k = float(np.median(f / (H.sa.functional_matrix(H.sa.fine_map(DEFINITION)) @ t["xsec_flat"])))
    x, v = k * t["xsec_flat"], k ** 2 * t["sumw2_flat"]
    np.savez(g / "truth_ALL.npz", **{**t, "xsec_flat": x, "sumw2_flat": v})
    old, now = M.TUNE["sha256"], sha(g / "truth_ALL.npz")
    for name in ("fd_g_predictions139.py", "v2_profile.py"):
        s = (ND / name).read_text()
        if s.count(old) != 1:
            raise SystemExit(f"STOP {name} doesn't hold the tune file's digest once")
        (ND / name).write_text(s.replace(old, now))
    H.commit("the tune's digest of this world", ND)
    H.jobs(w, x, v)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--members", type=Path, required=True)
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--off", type=float, default=0, help="how far a universe's union-grid values are off its fine-grid file, relative (made-up members: 7e-16)")
    a = ap.parse_args()
    w = C.closed(R)
    if (R / M.V2).exists() or (w / "given").exists():
        raise SystemExit("STOP this needs a new closed folder (v2_closed.py make), without version 2's files")
    os.umask(0o077)
    print(f"base commit {C.git(R, 'rev-parse', 'HEAD').strip()}, assembler {sha(ND / 'v2_s1_assemble.py')}", flush=True)
    g, members = w / "given", a.members.resolve()
    g.mkdir()
    st = H.Steps(w, {k: g / f for k, f in (("assembly", "s1_assembly.npz"), ("assembly-readout", "flux/s1_assembly.json"), ("cresp", "cresp/cresp.npz"),
                                           ("cresp-readout", "cresp/cresp.json"), ("cresp-table", "cresp/CRESP-TABLE.md"), ("periods", "periods.json"), ("audit", "audit.json"))})
    print("0. the assembly, its conversion, C_resp")
    f = assembly(st, members, g, a.off)
    cresp(st, members, g)
    rest(a.home.resolve(), f, w, g)
    shutil.copyfile(members / "central/data_b-_j-.npz", g / "central.npz")
    st.all()
    C.closed(R)
    z = arrays(g / "s1_assembly.npz")
    worst = json.loads((w / "runs/assembly.json").read_bytes())["meta"]["classes"]["universe"]["union_max_rel"]
    print(f"The universes' union files are off their fine-grid files by up to {worst:.2e} (largest fine cell)")
    print("Largest difference from the transpose, over the largest entry: " + ", ".join(f"{k} {np.abs(z[k] - z[k].T).max() / np.abs(z[k]).max():.1e}" for k in ("C_band_Flux", "C_e", "C_total")))
    for log in sorted((w / "runs").glob("*/logs/*flux_boot*")):
        for ln in log.read_text().splitlines():
            if " B1 " in ln or " B2 " in ln or " B6 " in ln:
                print(f"{log.relative_to(w / 'runs')}: {ln[:260]}")
    print("REHEARSAL PASS: every step ran", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
