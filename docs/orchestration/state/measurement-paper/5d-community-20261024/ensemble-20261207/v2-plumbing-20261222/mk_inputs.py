#!/usr/bin/env python3
"""The inputs file of the version-2 plumbing run (FORMAT.md section 6) on batch 1 of the statistical replicas and the classes
that are verified. It writes no result and reads no cross section.

    python3 mk_inputs.py --repo CHECKOUT --out INPUTS.json --central-root DIR [--copy DIR --class NAME=FOLDER ...]

CHECKOUT holds the committed files. FOLDER (from CHECKOUT) holds a class's class-manifest.tsv and class-verify.json.txt; NAME is
stat, seed, lateral or universe. DIR of --copy is what copyhome's unpack.py wrote for v2members. A class without a FOLDER is
left out, which only plumbing mode allows. Every manifest row must name a file of the copy list at the same sha256.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
ROSTER = E + "arrays-a-20261210/tables/rosters/"
# FORMAT.md section 7's real files, at the digests it names
PINS = {"binning": (E + "v2-assembly-20261222/binning-cells16.json", "f91d54185bed8a4d8d91d9257d7dbd13d81cc6f0e8344f8c8c48f206a7cf833e"),
        "h2_definition": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
        "flux_constraint": ("docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt",
                            "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"),
        "x01": ("docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz", "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"),
        "cmodel": (E + "cmodel139-20261222/readout/cmodel_5d_139.npz", "c845c94026fb5d4b4a40abc56a70fc66dab4499b9a0fa33fd145bea56a7eb846")}
MANIFESTS = ((E + "inputs-139-20261211/inputs-139.json", "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"),
             (E + "inputs-139-rebind-20261216/inputs-139-rebind.json", "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca"))
# class: roster, its digest, members, and its production folder below the copy
CLASSES = {"stat": ("setA-139.tsv", "93f799d3446a15b248f7b79faefe50eecc17b7f92bbe407f0132728c7486572a", 50, "ensemble-arraysa-setA139-20261222T091021Z"),
           "seed": ("seeds-139.tsv", "ba62ffbb85c064297fca0bbe746ae6cb63cdcb5c117244b1d76ea6644ab4a22c", 80, "ensemble-arraysa-seeds139-20261219T223544Z"),
           "universe": ("universes-139.tsv", "095dd81339edbb0572708c89bbae6fd0bddec87d0259e8d3fe348a69bdd19afe", 175, "ensemble-arraysa-universes139-20261221T031354Z"),
           "lateral": ("laterals-139.tsv", "33ecb0d889c53dda22386722d4bb1ea5cb635441b7bcf5897716abf4264ee3ec", 10, "ensemble-arraysa-laterals139-20261218T142603Z")}
CENTRAL = (E + "central139-20261222/class-verify-20261222T111355Z", "11f4ce03f5481f5a037216bbb361ab753a78202d5f2b7c93c83b2071674a15c3",
           "ab499e1a11b50350eb2ce667b4e727566f817a6728b2fe5e9d322c4a1bf43ebe")
INPUT_NPZ = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
BKG_DUMP = "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--central-root", type=Path, required=True)
    p.add_argument("--copy", type=Path)
    p.add_argument("--class", dest="classes", action="append", default=[])
    a = p.parse_args(argv)
    repo, at = a.repo.resolve(), a.out.resolve().parent

    def pin(rel, want=None):
        raw = (repo / rel).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if want not in (None, sha):
            sys.exit(f"{rel}: sha256 {sha}, not {want}")
        return {"path": os.path.relpath(repo / rel, at), "sha256": sha}

    def klass(folder, root, want=(None, None)):
        m = pin(f"{folder}/class-manifest.tsv", want[0])
        return {**m, "root": str(root), "report": pin(f"{folder}/class-verify.json.txt", want[1])}
    copied = {}
    for ln in (repo / E / "copyhome-20261222/files.tsv").read_text().splitlines():
        s = ln.split("\t")
        if s[0] == "v2members":
            copied[s[3]] = s[1]
    classes = {"central": {"rosters": [], "manifests": [klass(CENTRAL[0], a.central_root.resolve(), CENTRAL[1:])]}}
    for item in a.classes:
        name, _, folder = item.partition("=")
        roster, sha, n, pw = CLASSES[name]
        if name in classes or a.copy is None:
            sys.exit(f"{name}: named twice, or no --copy")
        m = klass(folder, a.copy.resolve() / pw)
        head, cols, *rows = (repo / folder / "class-manifest.tsv").read_text().splitlines()
        rows = [dict(zip(cols.split("\t"), r.split("\t"))) for r in rows]
        for r in rows:
            for k in ("product", "side"):
                if copied.get(f"{pw}/{r[k]}") != r[f"{k}_sha256"]:
                    sys.exit(f"{name}: {r['member']}: its {k} is not the file that the copy pins")
        if len({r["member"] for r in rows}) != len(rows) or len(rows) != n:
            sys.exit(f"{name}: {len(rows)} rows, not {n} members")
        report = json.loads((repo / folder / "class-verify.json.txt").read_text())
        if report["manifest"]["sha256"] != m["sha256"] or not (report["C-COMPLETE"]["pass"] is report["C-REPEAT"]["pass"] is True):
            sys.exit(f"{name}: the report did not pass this manifest")
        classes[name] = {"rosters": [pin(ROSTER + roster, sha)], "manifests": [m]}
    h2 = pin(*PINS["h2_definition"])
    doc = {"schema": "v2-s1-inputs/1", "definition": "139", "mode": "plumbing", "binning": pin(*PINS["binning"]),
           "h2_definition": {**h2, "fine_map_sha256": json.loads((repo / PINS["h2_definition"][0]).read_text())["fine_map_sha256_int32le"]},
           "n_stat": 2000, "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "seed_tag": "S1seed", "universe_tag": "S1",
           "input_npz_sha256": INPUT_NPZ, "bkg_dump_sha256": BKG_DUMP, "normalization_fraction": 0.014,
           "flux_constraint": pin(*PINS["flux_constraint"]), "x01": pin(*PINS["x01"]), "input_manifests": [pin(*m) for m in MANIFESTS],
           "weight_dirs": {"bank": "bank_v2", "detector": "bank_detector_v2"},
           "cmodel": {**pin(*PINS["cmodel"]), "key": "C_model", "abs_key": "C_abs"}, "classes": classes}
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    with open(a.out, "xb") as fh:
        fh.write(raw)
    print(f"{hashlib.sha256(raw).hexdigest()}  {a.out}  classes {sorted(classes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
