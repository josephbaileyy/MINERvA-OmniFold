#!/usr/bin/env python3
"""Write the inputs file of cov_2d.py. It hashes files and calculates nothing.

    python3 -I -B mk_inputs.py --out INPUTS.json --status REAL|TRIAL --replicas N --step FOLDER=NAMES [--step ...] --central RECORD SIDE
        --flux-constraint FILE --x01 FILE [--periods-rule FILE --exposure FILE --added FILE --truths FOLDER --split FOLDER --event-sums FILE --playlists FILE] [--scale-rule FILE --scale none|L|added [--matrix FILE]]

FOLDER is what unpack.py wrote for one step (part-<k>.tsv and part-<k>.tar). NAMES is the receipt of the same fetch, s.out-NAMES.txt, committed before anybody read
the output: every table and archive must have the checksum that stands there, and none that stands there may be missing. TRUTHS holds period_<P>_truth.npz from
read_look.py, SPLIT version 2's truth_<P>.union.npz, --added is record.added.npz of version 2's run ms139_tune_v1,
--event-sums what truth_sums.py wrote from version 2's event file, and --playlists the exposures of the twelve playlists
(2d-closeout/playlist-spread-20261014/outputs/potcheck.json)."""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

NOISE = {"matrices": 200, "vectors": 500, "seed": 20261229}


def pin(path) -> dict:
    p = Path(path).resolve()
    return {"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def parts_of(step: str) -> list:
    folder, _, names = step.partition("=")
    text = Path(names).read_text()                          # the receipt of `first` has an older form: checksum, bytes, name
    said = {(int(k), x): s for k, x, s in re.findall(r"^== base64 run/part-(\d+)\.(tsv|tar) sha256=([0-9a-f]{64}) ", text, re.M)}
    said |= {(int(k), x): s for s, k, x in re.findall(r"^([0-9a-f]{64}) \d+ run/part-(\d+)\.(tsv|tar)$", text, re.M)}
    n = len(said) // 2
    if not said or set(said) != {(k, x) for k in range(n) for x in ("tsv", "tar")}:
        raise SystemExit(f"STOP: {names} doesn't name a table and an archive for every part")
    out = [{x: pin(Path(folder) / f"part-{k}.{x}") for x in ("tsv", "tar")} for k in range(n)]
    bad = [f"part-{k}.{x}" for (k, x), s in said.items() if out[k][x]["sha256"] != s]
    if bad:
        raise SystemExit(f"STOP: {folder}: {bad} aren't what the receipt says")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--status", choices=("REAL", "TRIAL"), required=True)
    ap.add_argument("--replicas", type=int, required=True)
    ap.add_argument("--step", action="append", required=True)
    ap.add_argument("--central", nargs=2, required=True)
    for k in ("--flux-constraint", "--x01"):
        ap.add_argument(k, required=True)
    for k in ("--periods-rule", "--exposure", "--added", "--truths", "--split", "--event-sums", "--playlists", "--scale-rule", "--matrix"):
        ap.add_argument(k)
    ap.add_argument("--scale", choices=("none", "L", "added"))
    a = ap.parse_args(argv)
    seven = (a.periods_rule, a.exposure, a.added, a.truths, a.split, a.event_sums, a.playlists)
    if any(seven) != all(seven) or bool(a.scale) != bool(a.scale_rule) or bool(a.matrix) != (a.scale in ("L", "added")):
        raise SystemExit("STOP: the run periods need all seven files, the scale factors their rule, and L or added a matrix")
    per = {"rule": pin(a.periods_rule), "exposure": pin(a.exposure), "added": pin(a.added), "truths": {P: pin(Path(a.truths) / f"period_{P}_truth.npz") for P in ("PA", "PB", "PC")},
           "split": {P: pin(Path(a.split) / f"truth_{P}.union.npz") for P in ("PA", "PB", "PC")},
           "event_sums": pin(a.event_sums), "playlists": pin(a.playlists)} if all(seven) else None
    d = {"schema": "cov2d-inputs/1", "status": a.status, "replicas": a.replicas, "runs": pin(Path(__file__).resolve().parents[1] / "runs.tsv"),
         "central": dict(zip(("record", "side"), map(pin, a.central))), "parts": [p for s in a.step for p in parts_of(s)], "flux_constraint": pin(a.flux_constraint), "x01": pin(a.x01),
         "periods": per, "scale": {"rule": pin(a.scale_rule), "kind": a.scale, "matrix": pin(a.matrix) if a.matrix else None} if a.scale else None, "noise": NOISE}
    raw = (json.dumps(d, indent=1) + "\n").encode()
    with open(a.out, "xb") as f:
        f.write(raw)
    print(hashlib.sha256(raw).hexdigest(), a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
