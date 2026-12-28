#!/usr/bin/env python3
"""The list of files for two_variable_inputs.py, from committed records only: python3 -B make_input_list.py <commit> > inputs.json

Today's files and their sums come from the release list, the merged event-loop files and theirs from the inventory of
inputs, and those of the shifted versions in the project folder from the December package that read them there."""
import json
import re
import subprocess
import sys

E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
SCR = "/pscratch/sd/j/josephrb/"
RESPONSE = [f"{s}_{p}" for s in ("em", "meson", "other", "proton", "xtalk") for p in ("m1", "p1")] + ["zero"]
SHIFTED = [f"{b}_{i}" for b in ("BeamAngleX", "BeamAngleY", "MuonResolution", "Muon_Energy_MINERvA", "Muon_Energy_MINOS") for i in (0, 1)]


def show(commit, path):
    return subprocess.run(["git", "show", f"{commit}:{path}"], check=True, capture_output=True, text=True).stdout


def main(commit):
    today = {}
    for line in show(commit, f"{E}/release-list-20261226/RELEASE-LIST.md").splitlines():
        m = re.match(r"\| \d+ \| [^|]+ \| `([^`]+)` \| ([\d,]+) \| ([0-9a-f]{64}) \|", line)
        if m:
            assert m[1] not in today, m[1]
            today[m[1]] = {"path": SCR + m[1], "bytes": int(m[2].replace(",", "")), "sha256": m[3]}
    loops = {}
    for line in show(commit, "docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv").splitlines()[1:]:
        c = line.split("\t")
        loops[c[2]] = {"path": c[2], "bytes": int(c[3]) if c[3].isdigit() else None, "sha256": c[5] if re.fullmatch("[0-9a-f]{64}", c[5]) else None}
    copies = json.loads(show(commit, f"{E}/lateral-redump-20261209/tables/latredump.json"))

    def one(end):
        hit = [v for k, v in today.items() if k.endswith("/" + end)]
        assert len(hit) == 1, (end, len(hit))
        return hit[0]

    def copy_of(name):
        """The shifted version's file in the project folder, with the sum it was checked against."""
        found = []

        def walk(x):
            if isinstance(x, dict):
                if str(x.get("path", "")).startswith(copies["cfs_dir"]) and str(x["path"]).endswith(f"_active_{name}.root"):
                    found.append({"path": x["path"], "bytes": x.get("bytes"), "sha256": x["sha256"]})
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(copies)
        assert found and all(f == found[0] for f in found), (name, len(found))
        original = loops[f"{SCR}MINERvA-OmniFold/nd-unfolding/active_universe_5d/standard/merged/runEventLoopOmniFold_5D_MEFHC_active_{name}.root"]
        assert found[0]["sha256"] == original["sha256"], name
        return found[0]

    files = [{"name": f"shifted_{n}", "root": copy_of(n), "old_npz": one(f"lat_{n}_v2.npz"), "old_bkg": one(f"lat_{n}_bkg.npz"), "part": False} for n in SHIFTED]
    files += [{"name": f"response_{n}", "root": loops[f"{SCR}measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_{n}.root"],
               "old_npz": one(f"mp1_{n}_v2.npz"), "old_bkg": one(f"lat_{n}_bkg.npz"), "part": False} for n in RESPONSE]
    files += [{"name": f"period_{n}", "root": loops[f"{SCR}fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_{n}_zero.root"],
               "old_npz": one(f"b5_{n}_v2.npz"), "old_bkg": one(f"lat_{n}_bkg.npz"), "part": True} for n in ("PA", "PB", "PC")]
    assert len(files) == 24 and len({f["root"]["path"] for f in files}) == 24
    out = {"schema": "two-variable-input-list/1", "records_at": commit, "files": files,
           "detector_root": loops[f"{SCR}MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root"],
           "without_a_recorded_sum": [f["name"] for f in files if not f["root"]["sha256"]]}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
