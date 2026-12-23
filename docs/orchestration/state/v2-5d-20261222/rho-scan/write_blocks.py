"""The covariance blocks of version 2's projection on MINERvA's 205 muon bins, each as its own matrix, for the correlation scan's family C.

    write_blocks.py INPUTS EXPECT_SHA256 OUT.npz          (through v2_run_zen.py, in a checkout whose HEAD holds INPUTS)

It runs the committed v2_projection.build on the pinned inputs. build completes, in place, the dictionary that v2_s1_assemble.assemble returns, so keeping a
reference to that dictionary gives the blocks with no change to the program. Nothing is written unless every central value and the total are byte-identical to the committed projection's,
the blocks add up to the total within 1e-10 (relative Frobenius norm), and each block's standard deviations are the ones in the committed projection.json."""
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
    differ = [k for k in done.files if arrays[k].dtype != done[k].dtype or arrays[k].tobytes() != done[k].tobytes()]
    if differ or sorted(arrays) != sorted(done.files):
        sys.exit(f"STOP: not byte-identical to the committed projection: {differ}")
    print(f"all {len(done.files)} arrays are byte-identical to the committed projection.npz")
    full, n16 = kept[0], done["f16"].size
    # M205 is the first view after the sixteen cells; the check on C_stat and the sum below fail if this slice is wrong
    at, s = slice(n16, n16 + done["M205/f"].size), done["M205/f"] / done["M205/g"]
    part = {k: full[k][at, at] * np.outer(s, s) for k in full}
    text = VIEWS.read_bytes()
    if hashlib.sha256(text).hexdigest() != VIEWS_SHA:
        sys.exit("STOP: the committed projection.json is not the declared one")
    said = json.loads(text)["views"]["M205"]
    wrong = sorted(set(said["sigma_of_each_block"]) ^ set(part)) or [
        k for k, v in part.items() if not np.allclose(np.sqrt(np.diag(v)), said["sigma_of_each_block"][k], rtol=1e-12, atol=0)]
    if wrong:                                               # a right sum doesn't show that each block is right (tier3-design)
        sys.exit(f"STOP: standard deviations differ from projection.json: {wrong}")
    print(f"the standard deviations of all {len(part)} blocks are projection.json's, relative 1e-12")
    groups = {}
    for k in full:
        groups.setdefault(vp.group_of(k) if k not in ALONE else k, []).append(k)
    if set(groups) != set(SYST) | set(ALONE):
        sys.exit(f"STOP: the groups are {sorted(groups)}")
    made = {k: part[k] for k in ALONE} | {"syst": sum(part[b] for g in SYST for b in groups[g])}
    V = done["M205/V"]
    total = float(np.linalg.norm(sum(made.values()) - V) / np.linalg.norm(V))
    if total > 1e-10 or made["C_stat"].tobytes() != done["M205/V_stat"].tobytes():
        sys.exit(f"STOP: the blocks miss the committed total by {total:.2e}, or the statistical block differs")
    print(f"the {len(made)} blocks add up to the committed total: {total:.1e} (limit 1e-10); C_stat is byte-identical")
    np.savez_compressed(out, **made)
    print(json.dumps({"file": hashlib.sha256(out.read_bytes()).hexdigest(), "bands_in_syst": sum(len(groups[g]) for g in SYST),
                      "arrays": {k: hashlib.sha256(np.ascontiguousarray(v, "<f8").tobytes()).hexdigest() for k, v in made.items()}}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
