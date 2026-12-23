#!/usr/bin/env python3
"""The inputs file of version 2's real assembly (E/v2-assembly-20261222/FORMAT.md section 1): 2,000 statistical replicas in four
batches, 80 seeds, 175 universes, 10 laterals and the central, each batch with its accepted class report. It computes no result.

    python3 -I -B mk_assembly_inputs.py --repo CHECKOUT --out INPUTS.json.txt --b4 FOLDER MANIFEST_SHA256 REPORT_SHA256 ROOT
                                        --verdict PATH SHA256

Every file of the repository is pinned here at the sha256 that was accepted, except batch 4's two and set A's join verdict, which
didn't exist when this was written: they are given on the command line, and the receipt names them. ROOT is batch 4's production
folder in the copy. The verdict must be a pass of all 2,000 members from exactly these four reports. --rehearsal leaves batch 4 and
the verdict out and writes a plumbing file, from which the assembler computes no cross section.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
ROSTER = E + "arrays-a-20261210/tables/rosters/"
REPORTS = E + "arrays-a-run-20261211/class-reports-139-20261222/"
COPY = Path("/home/agent/ibu-chi-data/copyhome")
CENTRAL_ROOT = "/home/agent/ibu-chi-data/central139-class-20261222T111355Z/root"
# FORMAT.md section 7's real files, at the digests it names
PINS = {"binning": (E + "v2-assembly-20261222/binning-cells16.json", "f91d54185bed8a4d8d91d9257d7dbd13d81cc6f0e8344f8c8c48f206a7cf833e"),
        "h2_definition": ("nd-unfolding/pv-ladder/readouts/h2_definition.json", "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"),
        "flux_constraint": ("docs/orchestration/state/ben-b-20261124/blocks5d-20261124/run-20261124/session/records/fetch-b5d/sorted_NuEConstraint_FHC_RHC_IMD.txt",
                            "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2"),
        "x01": ("docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz", "8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d"),
        "cmodel": (E + "cmodel139-20261222/readout/cmodel_5d_139.npz", "c845c94026fb5d4b4a40abc56a70fc66dab4499b9a0fa33fd145bea56a7eb846")}
MANIFESTS = ((E + "inputs-139-20261211/inputs-139.json", "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"),
             (E + "inputs-139-rebind-20261216/inputs-139-rebind.json", "13d9e60342559583683e141d5b49a0889965bd31a3f7c2d0fd1fa61d394f80ca"))
STAT_ROSTERS = (("setA-139.tsv", "93f799d3446a15b248f7b79faefe50eecc17b7f92bbe407f0132728c7486572a"),
                ("setA-139-b2.tsv", "f08c1a38ca5e6ba2944d311fd8e3d3ceab45efc31861dac5aa2b062fcbef195b"),
                ("setA-139-b3.tsv", "2200ed5cebccafcf6709c47956c73b0d62442a204168c83cc527fc2e381ce6d9"),
                ("setA-139-b4.tsv", "e4994f143012682f9c8c199902cf57e2ca07c7c8d009d6b3ce05f4768a3c6b99"))
# folder below REPORTS, class-manifest.tsv, class-verify.json.txt, production folder below COPY. Batches 1 to 3 of the replicas:
STAT = (
    ("setA139-b1-second", "ce2e5dfaf4dd6c63a946e1ea716ac15fc6c536244e18a84baef96af8f0f59ee1",
     "6deefcfa42b1eca222b1e4967cebc99ca7434a63a1f81613f9a84fde6199690b", "v2members-20261222T115224Z/unpacked/ensemble-arraysa-setA139-20261222T091021Z"),
    ("setA139-b2", "5caa4648f8a352bca0ec3133f41adfcba2b818636f45d99d74dce2f2188924fb",
     "55b824f7064d1a158da688f537df600a91a550eeb93d4e0fd3bf6269f2f680db", "v2b2-20261222T222434Z/unpacked/ensemble-arraysa-setA139b2-20261222T150600Z"),
    ("setA139-b3", "db45a7a6b0fc446bdf079851065631a0b0bb04a086426c7e9e64fca780789435",
     "abdb2977b758c18b93481bb0f0dc0f62fd379f151b70f688b4fa9f42c23e1bfa", "v2b3-20261222T222745Z/unpacked/ensemble-arraysa-setA139b3-20261222T165400Z"),
)
# class: roster, its digest, members, then as above
OTHERS = {
    "seed": ("seeds-139.tsv", "ba62ffbb85c064297fca0bbe746ae6cb63cdcb5c117244b1d76ea6644ab4a22c", 80,
             ("seeds139", "e6ce26342d5769521c0b872c991ba23be279817a4edea6984cd97e814e34ea65",
     "1fcb8c54c899678394de45b74af2c3fc9df2bc739b195c4caadbae66a436186b", "v2members-20261222T115224Z/unpacked/ensemble-arraysa-seeds139-20261219T223544Z")),
    "universe": ("universes-139.tsv", "095dd81339edbb0572708c89bbae6fd0bddec87d0259e8d3fe348a69bdd19afe", 175,
                 ("universes139", "507638a8dd1741a2621c2dd7335bba2e20ad43bf60ea629fbee0f93c13f3d3ec",
     "cdf1f1b3df6a4fc3427887d93fbdab3171249659b9f0c3ba9d165276ed464465", "v2members-20261222T115224Z/unpacked/ensemble-arraysa-universes139-20261221T031354Z")),
    "lateral": ("laterals-139.tsv", "33ecb0d889c53dda22386722d4bb1ea5cb635441b7bcf5897716abf4264ee3ec", 10,
                ("laterals139", "58d09ed9c650d6483b7659245065e52e36c22510cb987b2770d766f748de4141",
     "4bd0c00ef8fbfe7838eebe44f3b462e6bdf82841b8e4833b5b573f564785fab0", "v2members-20261222T115224Z/unpacked/ensemble-arraysa-laterals139-20261218T142603Z")),
}
CENTRAL = (E + "central139-20261222/class-verify-20261222T111355Z", "11f4ce03f5481f5a037216bbb361ab753a78202d5f2b7c93c83b2071674a15c3",
           "ab499e1a11b50350eb2ce667b4e727566f817a6728b2fe5e9d322c4a1bf43ebe")
INPUT_NPZ = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"
BKG_DUMP = "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--b4", nargs=4, metavar=("FOLDER", "MANIFEST_SHA256", "REPORT_SHA256", "ROOT"))
    p.add_argument("--verdict", nargs=2, metavar=("PATH", "SHA256"))
    p.add_argument("--rehearsal", action="store_true")
    a = p.parse_args(argv)
    if (a.b4 is None, a.verdict is None) != (a.rehearsal, a.rehearsal):
        sys.exit("give --b4 and --verdict, or --rehearsal alone")
    repo, at = a.repo.resolve(), a.out.resolve().parent

    def pin(rel, want):
        sha = hashlib.sha256((repo / rel).read_bytes()).hexdigest()
        if sha != want:
            sys.exit(f"{rel}: sha256 {sha}, not {want}")
        return {"path": os.path.relpath(repo / rel, at), "sha256": sha}

    def members(folder, manifest, report, root, n):
        root = COPY / root                                     # an absolute root stays as it is
        out = {**pin(f"{folder}/class-manifest.tsv", manifest), "root": str(root), "report": pin(f"{folder}/class-verify.json.txt", report)}
        rows = (repo / folder / "class-manifest.tsv").read_text().splitlines()[2:]
        if len(rows) != n or not root.is_dir():
            sys.exit(f"{folder}: {len(rows)} rows, not {n}, or no folder {root}")
        r = json.loads((repo / folder / "class-verify.json.txt").read_text())
        if r["manifest"]["sha256"] != manifest or not (r["C-COMPLETE"]["pass"] is r["C-REPEAT"]["pass"] is True):
            sys.exit(f"{folder}: the report did not pass this manifest")
        return out

    stat = [members(REPORTS + f, m, r, root, n) for (f, m, r, root), n in zip(STAT, (50, 640, 640))]
    if a.b4:
        stat.append(members(*a.b4, 670))
        pin(*a.verdict)
        v = json.loads((repo / a.verdict[0]).read_text())
        if (v["schema"], v["class"], v["definition"], v["pass"], v["n_members"]) != ("ensemble-class-join-verdict/1", "C_stat set A", "139", True, 2000) \
                or sorted(x["report"]["sha256"] for x in v["parts"]) != sorted(m["report"]["sha256"] for m in stat):
            sys.exit("the verdict is not a pass of the 2,000 replicas from these four reports")
    classes = {"stat": {"rosters": [pin(ROSTER + f, s) for f, s in STAT_ROSTERS], "manifests": stat},
               "central": {"rosters": [], "manifests": [members(*CENTRAL, CENTRAL_ROOT, 1)]}}
    for name, (roster, sha, n, (f, m, r, root)) in OTHERS.items():
        classes[name] = {"rosters": [pin(ROSTER + roster, sha)], "manifests": [members(REPORTS + f, m, r, root, n)]}
    h2 = pin(*PINS["h2_definition"])
    doc = {"schema": "v2-s1-inputs/1", "definition": "139", "mode": "plumbing" if a.rehearsal else "assembly", "binning": pin(*PINS["binning"]),
           "h2_definition": {**h2, "fine_map_sha256": json.loads((repo / PINS["h2_definition"][0]).read_text())["fine_map_sha256_int32le"]},
           "n_stat": 2000, "seeds": {"stat_seed": 42, "others": [45, 48, 51, 54], "replicas": 20}, "seed_tag": "S1seed", "universe_tag": "S1",
           "input_npz_sha256": INPUT_NPZ, "bkg_dump_sha256": BKG_DUMP, "normalization_fraction": 0.014,
           "flux_constraint": pin(*PINS["flux_constraint"]), "x01": pin(*PINS["x01"]), "input_manifests": [pin(*m) for m in MANIFESTS],
           "weight_dirs": {"bank": "bank_v2", "detector": "bank_detector_v2"},
           "cmodel": {**pin(*PINS["cmodel"]), "key": "C_model", "abs_key": "C_abs"}, "classes": classes}
    raw = (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()
    with open(a.out, "xb") as fh:
        fh.write(raw)
    print(hashlib.sha256(raw).hexdigest())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
