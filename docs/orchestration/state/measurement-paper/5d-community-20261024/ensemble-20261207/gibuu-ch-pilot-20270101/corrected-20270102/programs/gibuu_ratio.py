"""gibuu.json for rung L-5D-PV, by pvl_ratios.py unchanged: with today's GiBUU prediction, or with a corrected one.

    python3 -B gibuu_ratio.py --events FILE --central FILE --genie FILE --gibuu FILE --out DIR [--corrected NAME]

pvl_ratios.py names its inputs by their places at NERSC, and writes those names and sums into the ratio file. This program runs
it here: whoever asks for such a place gets the local file instead. The event file has to have the sum of
config-139.json. The central unfold of that list has no copy here. In its place stands the central's repeat of 22 December, pinned
below; only the cells above zero count, and the control below fails if they aren't the same where it matters. The two predictions are the files rebuilt on 22 December 2026 (pinned below), which hold the same arrays as
order 3's files, bit for bit, in another wrapping.

Without --corrected, the result has to be the file of 18 December, 99b3c379..., byte for byte; that proves the whole chain.
With --corrected NAME, --gibuu is the corrected prediction (an npz with xsec_flat and sumw2_flat), and the ratio file names it as
NAME with its own sum. It is allowed only if DIR/../as-now holds the good control. pvl_ratios.py
keeps only cells above zero, so it then reports the cells that fell to zero or below; above LIMIT of the total it ends with 4.

Of the event file it reads only pass_truth, MCgen, w_truth and the axes; of the central unfold only which cells are above zero. It
prints names and sums, no value.
"""
import argparse
import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
CODE = {"pvl_ratios.py": "c09a7349e7076c11fe6360b888cfa478dcd3c54514e5b99e64c0db3ed5e29464",
        "pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481",
        "gen5d_to_rootpreds.py": "bd7d0d7f82b73cf39c421530a850712491c020d3a199998f0e42d061b32c0210"}
REBUILT = {"genie": "9519a2af35752d83ae5e7415ef27406ca040aea455a82d9e47d3800cf517da27", "gibuu": "35427680ea478eb2cde36e9c4a02331ed31e85484bc121348cbd239dae9d745e"}
CENTRAL = "a6ddba5baacf2ca1147b5f94c0d67c9b75558682de117bb2e56996b8256c6e4d"     # ensemble-refree-leg-20261211/repeat/r1
TODAY = "99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a"
LIMIT = 1e-4                                                            # the director, 1 January 2027
EVENT_KEYS = {"pass_truth", "MCgen", "w_truth", "axes", "nedges", *(f"edges_{i}" for i in range(5))}


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Only:
    """A file of which only the named arrays can be read."""

    def __init__(self, z, keys):
        self.z, self.keys = z, keys

    def __getitem__(self, k):
        if k not in self.keys:
            raise SystemExit(f"REFUSED: {k} isn't to be read")
        return self.z[k]


def main(argv=None):
    ap = argparse.ArgumentParser()
    for x in ("events", "central", "genie", "gibuu", "out"):
        ap.add_argument(f"--{x}", type=Path, required=True)
    ap.add_argument("--corrected")
    a = ap.parse_args(argv)
    for name, want in CODE.items():
        if sha(HERE/"code"/name) != want:
            raise SystemExit(f"REFUSED: {name} is another version")
    sys.path.insert(0, str(HERE/"code"))
    import pvl_ratios as P
    L = P.L
    cfg = json.loads((HERE/"code/config-139.json").read_text())
    rung, gib = cfg["rungs"]["L-5D-PV"], cfg["vertices"]["gibuu"]
    cfg["vertices"] = {"gibuu": gib}                                     # the other generators don't change
    sums = {k: sha(getattr(a, k)) for k in ("events", "central", "genie", "gibuu")}
    if sums["events"] != rung["npz"]["sha256"] or sums["central"] != CENTRAL or sums["genie"] != REBUILT["genie"]:
        raise SystemExit(f"REFUSED: another input: {sums}")
    if a.corrected:
        control = a.out.parent/"as-now/L-5D-PV/gibuu.json"
        if not control.is_file() or sha(control) != TODAY:
            raise SystemExit("REFUSED: no good control")
        if sums["gibuu"] == REBUILT["gibuu"]:
            raise SystemExit("REFUSED: this is today's prediction")
        gib.update(path=a.corrected, sha256=sums["gibuu"], label=gib["label"]+", with the events of negative weight")
    elif sums["gibuu"] != REBUILT["gibuu"]:
        raise SystemExit("REFUSED: not today's prediction")
    load = np.load
    edges = {f"edges_{x}": np.asarray(L.FINE[x]) for x in L.AXES5}

    def grid(path):
        with load(path, allow_pickle=False) as z:
            return {"xsec_flat": z["xsec_flat"], "sumw2_flat": z["sumw2_flat"], **edges}
    place = {rung["npz"]["path"]: lambda: Only(load(a.events, allow_pickle=True), EVENT_KEYS),
             rung["nc"]["e"]["path"]: lambda: Only(load(a.central, allow_pickle=True), {"xsec_flat"}),
             cfg["reference"]["path"]: lambda: grid(a.genie), gib["path"]: lambda: grid(a.gibuu)}
    known = {rung["npz"]["path"]: sums["events"], rung["nc"]["e"]["path"]: rung["nc"]["e"]["sha256"],
             cfg["reference"]["path"]: cfg["reference"]["sha256"], gib["path"]: gib["sha256"]}
    own = L.sha256_path
    a.out.mkdir(parents=True)
    config = a.out/"config.json"
    config.write_text(json.dumps(cfg, indent=1)+"\n")
    with mock.patch.object(np, "load", lambda p, **_: place[str(p)]()), \
            mock.patch.object(L, "sha256_path", lambda p: known.get(str(p)) or own(p)), \
            contextlib.redirect_stdout(io.StringIO()):
        P.main(["--config", str(config), "--rung", "L-5D-PV", "--out", str(a.out)])
    got = sha(a.out/"L-5D-PV/gibuu.json")
    print(got, a.out/"L-5D-PV/gibuu.json")
    if not a.corrected:
        print("as now:", "equal to the file of 18 December" if got == TODAY else "FAULT: another file")
        return 0 if got == TODAY else 3
    return report(L, a.out, np.load(a.central, allow_pickle=True)["xsec_flat"])


def report(L, out, central):
    """What the sign does to the region: cells that fall to zero or below, and cells whose kind of ratio changes."""
    new, old = (json.loads((x/"L-5D-PV/ratios.json").read_text())["vertices"]["gibuu"] for x in (out, out.parent/"as-now"))
    g, var, gref = (np.asarray(new[k]) for k in ("g", "var", "gref"))
    pz = np.unravel_index(np.arange(g.size), tuple(len(L.FINE[x])-1 for x in L.AXES5))[1]
    region = (np.asarray(central, float) > 0) & (gref > 0) & (np.asarray(L.FINE["pz"])[1:][pz] <= L.GIBUU_PZ_MAX)
    low = region & (var > 0) & (g <= 0)
    share = float(-g[low].sum()/g[region].sum())
    kind = {"fine": "own", "coarse": "pooled", "noisy": "one", "off": "one"}
    a, b = ([kind[x] for x in y["label"]] for y in (old, new))
    change = {}
    for c in np.flatnonzero(region):
        if a[c] != b[c]:
            change[f"{a[c]} to {b[c]}"] = change.get(f"{a[c]} to {b[c]}", 0)+1
    print(json.dumps({"cells_in_region": int(region.sum()), "at_or_below_zero": int(low.sum()), "their_share_of_the_total": share,
                      "limit": LIMIT, "kind_of_ratio_changes": change, "cells_that_change": sum(change.values())}))
    if not share <= LIMIT:
        print("STOP: above the limit; to the director before anybody gets the ratio")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
