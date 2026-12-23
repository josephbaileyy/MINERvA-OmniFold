"""The covariance blocks of version 2's projection on MINERvA's 205 muon bins, each as its own matrix, for the correlation scan's family C.

    write_blocks.py INPUTS EXPECT_SHA256 OUT.npz          (through v2_run_zen.py, in a checkout whose HEAD holds INPUTS)

It runs the committed v2_projection.build on the pinned inputs and computes no comparison with MINERvA. build completes, in place, the dictionary that
v2_s1_assemble.assemble returns, so keeping a reference to that dictionary gives the blocks with no change to the program. The checks are DECLARATION.md section 6's 1 to 5;
nothing is written if one fails. Check 6 (G1) is in rho_scan_139.py, and check 7 is the commit of the digests that this prints."""
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(REPO / "nd-unfolding"))
import v2_projection as vp  # noqa: E402

DONE = REPO / "docs/orchestration/state/v2-5d-20261222/projection/projection/projection.npz"
DONE_SHA = "70266061cb7c7eb26819b1ad74d95706da730f9aae2cd7903302869a6161c481"
VIEWS = DONE.with_name("projection.json")
VIEWS_SHA = "e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2"
SYST = ("detector", "flux", "interaction", "lateral", "normalization")            # what V_syst holds in the 2D result
ALONE = ("C_stat", "C_seed", "C_PL5D", "C_model", "C_resp", "inflation")


def main(inputs, expect, out):
    inputs, out = Path(inputs).resolve(), Path(out)
    if out.exists():
        sys.exit(f"STOP: {out} exists")
    raw = DONE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DONE_SHA:
        sys.exit("STOP: the committed projection.npz is not the declared one")
    done = np.load(io.BytesIO(raw), allow_pickle=False)
    kept = []
    assemble = vp.va.assemble

    def keep(*a, **k):
        r = assemble(*a, **k)
        kept.append(r[0])
        return r

    vp.va.assemble = keep
    d = vp.strict_json(vp.committed_pin({"path": str(inputs), "sha256": expect}, Path("/"), "the inputs file"), "the inputs file")
    vp.check_go(d["first_number_go"], inputs.parent)
    controls, arrays, _ = vp.build(d, inputs.parent)
    failed = [k for k, v in controls.items() if not v["pass"]]
    if failed or len(kept) != 1:
        sys.exit(f"STOP: controls {failed}, {len(kept)} assemblies")
    text = VIEWS.read_bytes()
    if hashlib.sha256(text).hexdigest() != VIEWS_SHA:
        sys.exit("STOP: the committed projection.json is not the declared one")
    said = json.loads(text)
    if vp.code_digests() != said["code_sha256"] or expect != said["inputs_file_sha256"]:
        sys.exit("STOP (check 1): the program or the inputs file is not the committed projection's")
    central = [k for k in done.files if k.endswith("/f") or k == "f16"]
    exact = [k for k in done.files if arrays[k].dtype == done[k].dtype and arrays[k].tobytes() == done[k].tobytes()]
    near = [k for k in central if k not in exact and np.allclose(arrays[k], done[k], rtol=1e-12, atol=0)]
    if sorted(arrays) != sorted(done.files) or set(central) - set(exact) - set(near):
        sys.exit("STOP (check 2): the central values differ from the committed ones")
    print(f"check 1: program and inputs file as committed; check 2: {len(central) - len(near)} of {len(central)} central arrays are bit for bit the same, "
          f"{len(near)} within 1e-12; of all {len(done.files)} arrays, {len(exact)} are bit for bit the same")
    two = controls["2"]["blocks_max_over_sigma"]
    if not set(kept[0]) <= set(two) or not max(two.values()) <= 1e-10:
        sys.exit(f"STOP (check 5): control 2 misses a block or its limit: {sorted(set(kept[0]) - set(two))}")
    print(f"check 5: control 2 at the sixteen cells, {len(two)} blocks, the largest difference {max(two.values()):.1e} (limit 1e-10)")
    full, n16 = kept[0], done["f16"].size
    # M205 is the first view after the sixteen cells; the check on C_stat and the sum below fail if this slice is wrong
    at, s = slice(n16, n16 + done["M205/f"].size), done["M205/f"] / done["M205/g"]
    part = {k: full[k][at, at] * np.outer(s, s) for k in full}
    sd = said["views"]["M205"]["sigma_of_each_block"]          # one entry per single band; sigma_by_block has the groups
    wrong = sorted(set(sd) ^ set(part)) or [k for k, v in part.items() if not np.allclose(np.sqrt(np.diag(v)), sd[k], rtol=1e-10, atol=0)]
    if wrong:
        sys.exit(f"STOP (check 4): standard deviations differ from projection.json: {wrong}")
    print(f"check 4: the standard deviations of all {len(part)} blocks are projection.json's M205/sigma_of_each_block, relative 1e-10, zeros exact")
    groups = {}
    for k in full:
        groups.setdefault(vp.group_of(k) if k not in ALONE else k, []).append(k)
    if set(groups) != set(SYST) | set(ALONE):
        sys.exit(f"STOP: the groups are {sorted(groups)}")
    made = {k: part[k] for k in ALONE} | {"syst": sum(part[b] for g in SYST for b in groups[g])}
    V, V_stat = done["M205/V"], done["M205/V_stat"]
    off = lambda p, q: float(np.max(np.abs(p - q) / np.sqrt(np.outer(np.diag(q), np.diag(q)))))        # each against its own standard deviations
    total, stat = off(sum(made.values()), V), off(made["C_stat"], V_stat)
    if not max(total, stat) <= 1e-10:
        sys.exit(f"STOP (check 3): the sum misses the committed total by {total:.1e}, the statistical block by {stat:.1e}")
    print(f"check 3: over sqrt(C_ii C_jj) of the matrix compared, the {len(made)} blocks miss the committed total by {total:.1e}, the statistical block misses its own by {stat:.1e} (limit 1e-10)")
    np.savez_compressed(out, **made)
    digests = json.dumps({"file": hashlib.sha256(out.read_bytes()).hexdigest(), "bands_in_syst": sum(len(groups[g]) for g in SYST),
                      "arrays": {k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest() for k, v in made.items()}}, indent=1)
    out.with_name("digests.json").write_text(digests + "\n")
    print(digests)


if __name__ == "__main__":
    main(*sys.argv[1:])
