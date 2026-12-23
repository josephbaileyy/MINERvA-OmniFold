#!/usr/bin/env python3
"""The same steps on an assembly in version 2's real format: assembler, converter, C_resp, then every step of rehearse.py. All numbers are made up.

    v2_closed.py make DIR COMMIT --source REPO --sparse FILE; then, from DIR/repo:   rehearse_format.py --members FOLDER --home V1HOME [--off E]

rehearse.py starts from version 1's files. Two things can't be seen there, and are here: whether the later steps read what the assembler and the
converter write, and whether the flux bootstrap's control B1 holds when the Flux block was summed on the union grid and is rebuilt from the
fine-grid files.

FOLDER holds ens-build's made-up members with their inputs file. Two of its inputs are replaced, because version 1's programs pin them: the flux
constraint is the real, public file, and the model covariance is version 1's own, on this central value. The C_resp members are the central
value with small shifts. The 33 run-period unfolds are made so that their offsets are 5A's, with a little noise; the 2D run-period files are version 1's
real ones. The predictions are MINERvA Tune v1's truth times one factor, so that it is near this world's
central value, and generators near that.

THE REAL FORM. A made-up file and the program that reads it can share one wrong idea of what the real file looks like. So the central value, the 100
flux universes, the C_resp and run-period members, the truths and the generator jobs' folders are made from the real files of the same name: their
arrays' names, types and shapes and their own metadata, records and lists, with only the numbers made up and the digests that follow from them. The
members' tables, the jobs' logs and the 2D files are the real ones, and the C_model record has the fields of version 2's. No real number is read from them.

The stages are real_run.py's own, called as the real run will call them. Between them this program does ens-build's part, with the real programs.

The made-up union files are off their fine-grid files by 7e-16 at most, the real universes' by 3.6e-14 (state/.../v2-plumbing-20261222/run-316).
So up to --off is put into the universes' members before the assembler reads them.

There is nothing to compare the numbers with. PASS means that every step ends with 0 and that no digest is open. The controls of the flux
bootstrap are printed in full, because this world has no secret. It uses the clone's assembler, whatever version that is, and prints its sha256.
"""
import argparse
import contextlib
import io
import json
import os
import shutil
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE)]
import rehearse as H  # noqa: E402
import real_run as RR  # noqa: E402

R, ND, M, C, sha, arrays, dump = H.R, H.ND, H.M, H.C, H.sha, H.arrays, H.dump
import test_build_cresp as TB  # noqa: E402  (its made-up response members)
import test_v2_run_periods as TV  # noqa: E402  (its made-up class)
import v2_cresp as VC  # noqa: E402
import v2_period_audit as PA  # noqa: E402
import v2_run_periods as VP  # noqa: E402

DEFINITION = RR.DEFINITION
HOME = Path("/home/agent/ibu-chi-data/copyhome")            # the real members at home: only their metadata is used
ADDED = HOME / "v2added-20261222T125204Z/unpacked"
REPLICAS = HOME / "periods139r-20261223T002924Z/unpacked/ensemble-arraysa-periods139r-20261222T215543Z"
U = H.sa.functional_matrix(H.sa.fine_map(DEFINITION))
CONSTRAINT = R / next(v for k, v in M.MOVED.items() if k.endswith("sorted_NuEConstraint_FHC_RHC_IMD.txt"))


def pin(p: Path) -> dict:
    return {"path": str(p), "sha256": sha(p)}


def universes(members: Path, g: Path, c: dict, e: float) -> dict:
    """The universes' class again: the flux ones in the real ones' clothes, and every union-grid value off by up to e, relative. So a new manifest and report."""
    m, (m0,) = g / "universe", c["manifests"]
    (m / "ensemble-union").mkdir(parents=True)
    note, cols, *rows = (members / m0["path"]).read_text().splitlines()
    cols, out, rng = cols.split("\t"), [], np.random.default_rng(3)
    there = {q.name: q for q in (HOME / "v2members-20261222T115224Z/unpacked").glob("ensemble-arraysa-universes139-*/main/task-*/*/product/S1_Flux_*.npz")}
    for r in rows:
        r = dict(zip(cols, r.split("\t")))
        a, z = arrays(members / m0["root"] / r["product"]), arrays(members / m0["root"] / r["side"])
        if r["member"] in there:                             # the assembler compares these four with its own inputs, which are made up
            own = json.loads(str(a["meta"]))
            r["product_sha256"] = dress(there[r["member"]], m / r["product"], a["xsec_flat"],
                                        **{k: own[k] for k in ("input_npz_sha256", "bkg_dump_sha256", "bank", "bank_weight_sha256") if k in own})["sha256"]
            z["meta"] = np.array(json.dumps({**json.loads(str(z["meta"])), "product_identity_sha256": VC.va.uc.common.product_identity_sha256(arrays(m / r["product"]))}))
        else:
            shutil.copyfile(members / m0["root"] / r["product"], m / r["product"])
        np.savez(m / r["side"], **{**z, "union_xsec": z["union_xsec"] * (1 + e * rng.uniform(-1, 1, z["union_xsec"].shape))})
        out.append("\t".join({**r, "side_sha256": sha(m / r["side"])}[k] for k in cols))
    (g / "universe.tsv").write_text("\n".join([note, "\t".join(cols), *out, ""]))
    new = pin(g / "universe.tsv")
    rep = json.loads((members / m0["report"]["path"]).read_bytes())
    dump(g / "universe.json", {**rep, "manifest": {"sha256": new["sha256"]}})
    return {"rosters": c["rosters"], "manifests": [{**new, "root": str(m), "report": pin(g / "universe.json")}]}


def more(own, real):
    """``own`` with the fields that only ``real`` has. Neither's own value changes."""
    return {**{k: v for k, v in real.items() if k not in own}, **{k: more(v, real[k]) if isinstance(v, dict) and isinstance(real.get(k), dict) else v for k, v in own.items()}}


def assembly(st, members: Path, g: Path, e: float) -> np.ndarray:
    """The assembler's own run on the members, with the two inputs replaced. Returns f."""
    d = json.loads((members / "inputs.json.txt").read_bytes())
    f = arrays(members / "assembly.npz")["f"]
    cm = json.loads((ND / "pv-ladder/readouts/cmodel_5d.json").read_bytes())
    S = np.asarray(cm["S"], float)
    frac = S.T @ S
    frac = (frac + frac.T) / 2
    np.savez(g / "cmodel.npz", C_model=frac, C_abs=H.sa.model_abs(f, frac))
    record = json.loads((R / M.CMODEL).read_bytes())           # the real record's form: version 1's numbers, and the fields that only version 2's has
    (R / M.CMODEL).unlink()
    dump(R / M.CMODEL, more({**cm, "x": f.tolist()}, record))

    def full(x):                                             # the members stay where they are
        if isinstance(x, dict):
            return {k: str(members / v) if k in ("path", "root") else full(v) for k, v in x.items()}
        return [full(v) for v in x] if isinstance(x, list) else x
    d = {**full(d), "flux_constraint": pin(CONSTRAINT), "cmodel": {**pin(g / "cmodel.npz"), "key": "C_model", "abs_key": "C_abs"}}
    d["classes"]["universe"] = universes(members, g, d["classes"]["universe"], e)
    p = dump(g / "inputs.json", d)
    H.commit("the C_model record of this world", R / M.CMODEL)
    a, js = g / "assembly.npz", g / "assembly.json"
    st.prog("v2_s1_assemble.py", "--inputs", p, "--expect-inputs-sha256", sha(p), "--out", a)
    st.prog("v2_to_s1_layout.py", "convert", "--assembly", a, "--assembly-sha256", sha(a), "--readout", js, "--readout-sha256", sha(js), "--inputs", p,
            "--definition-label", "139", "--definition", DEFINITION, "--out", g / "s1_assembly.npz")
    return f


def dress(real: Path, out: Path, x: np.ndarray, **change) -> dict:
    """A made-up product in a real one's clothes: the real file's arrays by name, type and shape, its own metadata but for ``change``, and x."""
    z = arrays(real)
    m = {**json.loads(str(z["meta"])), **change}
    if set(z) != {"xsec_flat", "shape", "meta"} or z["xsec_flat"].dtype != x.dtype or z["xsec_flat"].shape != x.shape:
        raise SystemExit(f"STOP {real} hasn't the arrays that this program makes")
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, xsec_flat=x, shape=z["shape"], meta=np.array(json.dumps(m)))
    return pin(out)


def manifest(p: Path, products: dict) -> Path:
    """A class manifest: {path of a product under the root: its sha256}."""
    cols = VC.va.MANIFEST_COLUMNS
    rows = [{**{c: "-" for c in cols}, "member": Path(n).name, "product": n, "product_sha256": h, "side": f"{n}.union", "side_sha256": "e" * 64} for n, h in products.items()]
    p.write_text("\n".join([VC.va.MANIFEST_HEADER, "\t".join(cols), *("\t".join(r[c] for c in cols) for r in rows), ""]))
    return p


def cresp(st, members: Path, g: Path) -> None:
    """v2_cresp.py on response members near this central value, in the real ones' clothes, with their own table; the class record is as tests/test_v2_cresp.py makes it."""
    x0, root = arrays(members / "central/data_b-_j-.npz")["xsec_flat"], g / "cresp-members"
    rng, x = np.random.default_rng(7), {"zero": x0}
    for s, k in TB.SHIFT.items():
        pattern = rng.uniform(-1, 1, x0.size) + 1                # a common part, or the shift would average out over a cell's many bins
        x |= {f"{s}_m1": x0 * (1 - k * pattern), f"{s}_p1": x0 * (1 + k * pattern)}
    there = {q.name: q for q in (ADDED / "ensemble-arraysa-cresp139-20261222T060231Z/main").glob("task-*/*/product/*.npz")}
    products = {}
    for v in VC.VARIANTS:
        n = VC.stem(v) + ".npz"
        q = there[n]
        rel = str(q.relative_to(ADDED / "ensemble-arraysa-cresp139-20261222T060231Z"))
        products[rel] = dress(q, root / rel, x[v])["sha256"]
    body = manifest(g / "cresp.tsv", products).read_text()
    h, n = sha(g / "cresp.tsv"), len(products)
    (g / "record.txt").write_text(f"== HOOK STDOUT\n{json.dumps({'members': n, 'manifest': f'/x/class-manifest.tsv:{h}'})}\nCERTIFIED: cresp139, {n} of {n} C_resp rows\n"
                                  f"== HOOK RC 0\n== FILE class-manifest.tsv sha256={h} bytes={len(body)}\n{body}== END\n")
    p = dump(g / "cresp-inputs.json", {"schema": "v2-cresp-inputs/1", "definition": "139", "h2_definition": pin(DEFINITION), "assembly": pin(g / "s1_assembly.npz"),
                                       "source_assembly_sha256": sha(g / "assembly.npz"), "members_table": pin(TV.TABLE.with_name("arrays-a-cresp139.json")),
                                       "record": pin(g / "record.txt"), "root": str(root)})
    st.prog("v2_cresp.py", "--inputs", p, "--expect-inputs-sha256", sha(p), "--out-dir", g / "cresp")


def jobs(folders: dict, to: Path, x, v) -> dict:
    """The three jobs' folders: the real records, lists and file names, with arrays near the tune's, and so with new digests in both lists."""
    out, rng = {}, np.random.default_rng(17)
    for k, q in folders.items():
        src, d, new = Path(q["path"]), to / k, {}
        for f in sorted(p for p in src.rglob("*") if p.is_file()):
            t = d / f.relative_to(src)
            t.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix != ".npz":
                shutil.copyfile(f, t)
                continue
            z, a = arrays(f), rng.uniform(0.8, 1.2) * (0.01 if "_H_" in f.name or "/genie1" in str(f) else 1)
            for n in z:
                if n.startswith(("xsec", "sumw2")):
                    if (z[n].dtype, z[n].shape) != (x.dtype, x.shape):
                        raise SystemExit(f"STOP {f}: {n} isn't on the fine grid")
                    z[n] = (x * a if n[0] == "x" else v * a * a) * rng.uniform(0.95, 1.05, x.size)
            np.savez(t, **z)
            new[str(t.relative_to(d / "out"))] = sha(t)
        for rb in d.rglob("rebuild.json"):
            r = json.loads(rb.read_bytes())
            for n, o in r["outputs"].items():
                o["sha256"] = new[str((rb.parent / f"{n}.npz").relative_to(d / "out"))]
            rb.write_text(json.dumps(r, indent=1) + "\n")
            new[str(rb.relative_to(d / "out"))] = sha(rb)
        rows = [ln.split("  ", 1) for ln in (src / "out.sha256").read_text().splitlines()]
        (d / "out.sha256").write_text("".join(f"{new.get(n.removeprefix('out/'), h)}  {n}\n" for h, n in rows))
        out[k] = {"path": str(d), "sha256": sha(d / "out.sha256")}
    return out


def world(home: Path, f: np.ndarray, w: Path, g: Path) -> Path:
    """The files that the real run's inputs file pins, and that file: the central value, Tune v1's truth, the periods' truths and the jobs' folders."""
    t = arrays(home / H.HOME["tune"][0])
    k = float(np.median(f / (U @ t["xsec_flat"])))
    x, v = k * t["xsec_flat"], k ** 2 * t["sumw2_flat"]

    real = json.loads((HERE / "real-inputs.json").read_bytes())

    def truth(name, x):                                      # with the metadata of the real file of that name
        q = arrays(real["files"][name]["path"])
        if {a: (z.dtype, z.shape) for a, z in q.items() if a != "meta_json"} != {a: (z.dtype, z.shape) for a, z in t.items() if a != "meta_json"}:
            raise SystemExit(f"STOP the real {name} has other arrays than version 1's")
        np.savez(g / f"{name}.npz", **{**t, "xsec_flat": x, "sumw2_flat": v, "meta_json": q["meta_json"]})
        return pin(g / f"{name}.npz")
    files = {"tune": truth("tune", x)}
    old, now = M.TUNE["sha256"], files["tune"]["sha256"]
    for name in ("fd_g_predictions139.py", "v2_profile.py"):
        s = (ND / name).read_text()
        if s.count(old) != 1:
            raise SystemExit(f"STOP {name} doesn't hold the tune file's digest once")
        (ND / name).write_text(s.replace(old, now))
    H.commit("the tune's digest of this world", ND)
    rng = np.random.default_rng(11)
    for i, P in enumerate(RR.PER):
        files[f"truth_{P}"] = truth(f"truth_{P}", x * (1 + 0.01 * i + 0.01 * rng.uniform(-1, 1, x.size)))
    return dump(g / "I.json", {
        "files": {**files, **{n: real["files"][n] for n in ("playlist_npz", "job-log", "native-log")}, "central": pin(g / "central.npz")},
        "folders": jobs(real["folders"], w / "jobs", x, v), "unfolds_2d": real["unfolds_2d"]})


def periods(st, w: Path, g: Path) -> tuple[Path, Path]:
    """v2_run_periods.py on 33 made-up unfolds whose offsets are 5A's, with a little noise, in a class as tests/test_v2_run_periods.py makes it."""
    p = g / "periods"
    five = json.loads((w / "runs/5a.json").read_bytes())["variants"]["central"]["g"]
    cell, rng, products = np.where(U.any(0), U.argmax(0), 16), np.random.default_rng(13), {"centrals": {}, "replicas": {}}
    there = {q.name: q for top in (ADDED / "ensemble-arraysa-periods139-20261219T061733Z", REPLICAS) for q in (top / "main").glob("task-*/*/product/*.npz")}
    for P in RR.PER:
        x = arrays(g / f"truth_{P}.npz")["xsec_flat"] * np.append(1 + np.array(five[P]), 1)[cell]
        for b in (None, *VP.cp.BOOT[P]):
            q = there[VP.stem(P, b) + ".npz"]
            k, rel = "centrals" if b is None else "replicas", str(q.relative_to(q.parents[4]))
            products[k][rel] = dress(q, p / k / rel, x if b is None else x * np.append(1 + 0.004 * rng.normal(size=16), 1)[cell])["sha256"]
    me = type("Class", (), {"d": p, "put": TV.World.put, "report": TV.World.report})()
    parts = {}
    for k, table in (("centrals", TV.TABLE), ("replicas", TV.TABLE_R)):
        m = manifest(p / f"{k}.tsv", products[k])
        parts[k] = {"members_table": pin(table), "manifest": {"path": m.name, "sha256": sha(m)}, "report": me.report(k, sha(m)), "root": k}
    verdict = {"schema": "ensemble-class-join-verdict/1", "class": "C_PL,5D", "definition": "139", "pass": True, "n_members": 33,
               "parts": [{"report": parts[k]["report"], "producer_commit": c} for k, (_, c) in VP.PARTS.items()]}
    q = dump(p / "inputs.json", {
        "schema": VP.SCHEMA, "definition": "139", "h2_definition": pin(DEFINITION), "assembly": pin(g / "s1_assembly.npz"), "source_assembly_sha256": sha(g / "assembly.npz"),
        "cresp": pin(g / "cresp/cresp.npz"), "rosters": [pin(TV.ROSTER)], "parts": parts, "verdict": me.put("verdict.json", verdict),
        "truths": {P: pin(g / f"truth_{P}.npz") for P in RR.PER}, "exposure": pin(TV.READOUT_135), "readout_5a": pin(w / "runs/5a.json")})
    st.prog("v2_run_periods.py", "--inputs", q, "--expect-inputs-sha256", sha(q), "--out", p / "5b.json")
    return p / "5b.json", q


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--members", type=Path, required=True)
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--off", type=float, default=3.62e-14, help="how far a universe's union-grid values are off its fine-grid file, relative")
    a = ap.parse_args()
    w = C.closed(R)
    if (R / M.V2).exists() or (w / "given").exists():
        raise SystemExit("STOP this needs a new closed folder (v2_closed.py make), without version 2's files")
    os.umask(0o077)
    print(f"base commit {C.git(R, 'rev-parse', 'HEAD').strip()}, assembler {sha(ND / 'v2_s1_assemble.py')}", flush=True)
    g, members = w / "world", a.members.resolve()
    g.mkdir()
    st = H.Steps(w, {}, {})

    def stage(name, *argv, **late):
        print(f"--- real_run.py {name}", flush=True)
        RR.main([name, "--inputs", str(I), *argv, *(str(x) for n, p in late.items() for x in ("--set", n.replace("_", "-"), p, sha(p)))])

    def refused(why, name, *argv, **late):
        """A control: this call must stop for this reason, and leave no trace."""
        before = sorted((str(p), p.stat().st_mtime_ns) for p in w.glob("out/*"))
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                stage(name, *argv, **late)
        except SystemExit as e:
            if why in str(e) and before == sorted((str(p), p.stat().st_mtime_ns) for p in w.glob("out/*")):
                print(f"CONTROL refused: {name}, {why}", flush=True)
                return
        raise SystemExit(f"REHEARSAL FAIL: {name} wasn't refused with {why!r}, or left something behind")
    print("--- ens-build's part and this world's own files", flush=True)
    made = {k: json.loads((members / "inputs.json.txt").read_bytes())[k] for k in ("input_npz_sha256", "bkg_dump_sha256")}
    real = json.loads((HERE / "real-inputs.json").read_bytes())["files"]["central"]["path"]
    dress(Path(real), g / "central.npz", arrays(members / "central/data_b-_j-.npz")["xsec_flat"], **made)
    f = assembly(st, members, g, a.off)
    I = world(a.home.resolve(), f, w, g)
    refused("take hasn't ended", "5a", cresp=I, cresp_readout=I, cresp_table=I)
    refused("take takes --set for", "take", assembly=g / "assembly.npz")
    four = [x for n in RR.LATE["take"] for x in ("--set", n, str(g / "assembly.npz"), "0" * 64)]
    refused("isn't there, or isn't 000000000000", "take", *four)
    stage("take", assembly=g / "assembly.npz", assembly_readout=g / "assembly.json", assembly_inputs=g / "inputs.json", converted=g / "s1_assembly.npz")
    cresp(st, members, g)
    refused("take was started before", "take")
    stage("5a", cresp=g / "cresp/cresp.npz", cresp_readout=g / "cresp/cresp.json", cresp_table=g / "cresp/CRESP-TABLE.md")
    b, q = periods(st, w, g)
    keep = I.read_bytes()
    I.write_bytes(keep + b"\n")
    refused("an earlier stage had another inputs file", "audit", periods=b, periods_inputs=q)
    I.write_bytes(keep)
    stage("audit", periods=b, periods_inputs=q)
    line, no = f"made up: {RR.GO} {sha(RR.__file__)} {sha(I)}\n", g / "no.txt"
    for text in (line.replace(sha(RR.__file__), "0" * 64), line.replace(sha(I), "0" * 64), line.replace(RR.GO, "GO"), line + line, ""):
        no.write_text(text)
        refused("it must be one", "numbers", "--go", str(no))
    refused("numbers needs it", "numbers")
    (g / "go.txt").write_text(line)
    stage("numbers", "--go", str(g / "go.txt"))
    z = arrays(g / "s1_assembly.npz")
    worst = json.loads((g / "assembly.json").read_bytes())["meta"]["classes"]["universe"]["union_max_rel"]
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
