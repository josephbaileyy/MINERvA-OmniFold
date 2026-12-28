#!/usr/bin/env python3
"""REF-G1-139's units of version 2 with the missed events' own weights (amendment 1 of the declaration).

    python3 -B ref_g1_139_own.py --unit U [--unit U ...] --out DIR [--threads N]        ref_g1_139.py's arguments, without --config

It starts ``ref_g1_139.py --config v2``, whose bytes the replay fixes, and changes one thing. In a weight-only universe an event that wasn't
reconstructed carries the central truth weight. Here it gets the universe's own, from the list of true events, before the unfolding:

    wt[missed] = tdw[truth_row[missed]]        fv_batch.swap, the function of OmniFold's new runs, with the same map

on the unit's own copy in the node's memory. The changed column must have the sha256 that OmniFold's run lists for it; otherwise the program ends and the
unit isn't written. The unit records that sum as its ``weight_sha256.wt``. OmniFold's product records the same one, and the reader's G-pair compares them.
Every other unit (central, replicas, detector and CV universes, vertices) is the driver's own, untouched.

The pins are in ``config.json`` under ``inputs.missed_weights``, so they are part of every unit's origin. While one is open, nothing starts.

MEASURES and CANNOT AUTHORIZE: as ref_g1_139.py."""
import json
import re
import sys
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
for p in (HERE, HERE.parent / "few_vars"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import fv_batch  # noqa: E402
import ref_g1_139 as G  # noqa: E402
import s1_assemble  # noqa: E402  (the driver checks its digest before any input is opened)

SHA = re.compile(r"[0-9a-f]{64}")


def pinned(rel, digest) -> Path:
    if not SHA.fullmatch(digest or ""):
        raise G.GateFailure(f"the pin of {rel} is still open in config.json")
    if G.sha256(G.REPO / rel) != digest:
        raise G.GateFailure(f"{rel} is not the pinned one")
    return G.REPO / rel


class OwnWeights:
    def __init__(self, cfg: dict):
        self.pins = cfg["inputs"]["missed_weights"]
        for rel, digest in {**self.pins["code_sha256"], self.pins["amendment"]: self.pins["amendment_sha256"]}.items():
            pinned(rel, digest)
        if {G.REPO / rel for rel in self.pins["code_sha256"]} != {Path(__file__).resolve(), Path(fv_batch.__file__).resolve()}:
            raise G.GateFailure("config.json pins other programs than the two that change the weights")
        if not SHA.fullmatch(self.pins["map_sha256"] or ""):
            raise G.GateFailure("the map's pin is still open in config.json")
        self.columns, self.map = self.listed(cfg), None

    def listed(self, cfg: dict) -> dict[str, str]:
        """BAND_IDX -> the sha256 of its changed column, from OmniFold's lists of runs (members.tsv). Exactly the weight-only universes, each with the
        product that the reader's listing names."""
        products = {Path(f["path"]).name: f["pin"] for f in json.loads((G.REPO / cfg["listing"]["path"]).read_text())["files"]["e_universes"]}
        want = {n for n in products if n[len("S1_"):-len(".npz")].rsplit("_", 1)[0] not in s1_assemble.DETECTOR_BANDS}
        out = {}
        for f in self.pins["columns"]:
            head, *rows = (x.split("\t") for x in pinned(f["path"], f["sha256"]).read_text().splitlines())
            for r in (dict(zip(head, x, strict=True)) for x in rows):
                if r["class"] != "own-weights":
                    continue
                name = f"{r['run']}.npz"
                if name in out or name not in want or r["product_sha256"] != products[name] or not SHA.fullmatch(r["own_wt_sha256"]):
                    raise G.GateFailure(f"{f['path']}: {r['run']} is there twice, unknown, without a sum, or not the listing's product")
                out[name] = r["own_wt_sha256"]
        if set(out) != want:
            raise G.GateFailure(f"{len(want - set(out))} weight-only universes have no changed column in OmniFold's lists")
        return {n[len("S1_"):-len(".npz")]: s for n, s in out.items()}

    def wrap(self, driver_universe):
        """The driver's ``Run.universe``, with the change made between its copy of the weights and its first read of them."""
        def universe(run, band: str, idx: str) -> tuple[dict, dict]:
            if band == "CV" or band in s1_assemble.DETECTOR_BANDS:
                return driver_universe(run, band, idx)
            tag, uni, before = f"{band}_{idx}", run.lib.uni, []
            read, source = uni.weights, str(Path(run.cfg["inputs"]["bank"]) / f"{tag}_wt.npy")

            def weights(folder, name, *a, **k):
                if (Path(folder), name, before) != (run.staged.root / tag, tag, []):
                    raise G.GateFailure(f"the driver reads the weights of {name} in {folder}, not once those of {tag}")
                if self.map is None:
                    self.map = fv_batch.read_map(Path(self.pins["map"]), self.pins["map_sha256"], run.staged.root)
                got = fv_batch.swap(folder, name, self.map)
                if got != self.columns[tag]:
                    raise G.GateFailure(f"{tag}: the changed column has the sum {got}, OmniFold's run lists {self.columns[tag]}")
                before.append(run.staged.sha[source])
                run.staged.sha[source] = got
                return read(folder, name, *a, **k)

            with mock.patch.object(uni, "weights", weights):
                arrays, meta = driver_universe(run, band, idx)
            if len(before) != 1 or meta["weight_sha256"]["wt"] != self.columns[tag]:
                raise G.GateFailure(f"{tag}: the unit wasn't made from the changed column")
            meta["missed_weights"] = {"map_sha256": self.pins["map_sha256"], "wt_sha256_before": before[0], "code_sha256": self.pins["code_sha256"]}
            return arrays, meta
        return universe


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        own = OwnWeights(G.load_config(G.CONFIGS["v2"]))
    except G.GateFailure as e:
        print(f"refusing: {e}", file=sys.stderr)
        return G.RC_GATE
    with mock.patch.object(G.Run, "universe", own.wrap(G.Run.universe)):
        return G.main([*argv, "--config", "v2"])       # the last --config wins


if __name__ == "__main__":
    sys.exit(main())
