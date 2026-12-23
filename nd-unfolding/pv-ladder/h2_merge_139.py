#!/usr/bin/env python3
"""Does the merge rule of the sixteen cells give the same cells at a pion mass of 139.57 MeV?

    python3 -B pv-ladder/h2_merge_139.py control --npz <135 MeV event file>    --out control_135.json
    python3 -B pv-ladder/h2_merge_139.py make    --npz <139.57 MeV event file> --control control_135.json --out sec2_merge_139.json

Both commands call ``stats_from_rows`` and ``merge`` of h2_definition.py as they are committed, with its threshold (TAU), support limit and rule for equal cases.
``control`` must repeat the committed definition: the same cells box by box, the same merges in the same order, the same map, and every purity, own signal kept
and yield to 1e-9. Otherwise it says STOP and writes nothing, and ``make`` doesn't start without its file.
``make`` first checks that the reconstructed signal of all 32 boxes is the 135 MeV one, because the pion mass enters only the true available energy.

"same_regions" is the question: the reported cells hold the same boxes, compared as sets. The merges and their order are compared separately.

Margins, for both masses: how close the rule came to deciding otherwise. ``replay`` goes through the merges once more, works out each decision with its own code and
stops if ``merge`` decided differently. Per merge it gives the distance in purity from the box with the lowest purity to the next one below TAU (which goes
first; this changes the order, not necessarily the cells), and from the best union to the runner-up (which neighbor is taken). Over all boxes that exist on the way
it gives the smallest distance of a purity from TAU, and of a yield from the support limit as a fraction of that limit.

A result is written, never printed. SIMULATION ONLY: the six arrays of h2_definition.MC_KEYS are opened, by name; every other array of the file is refused.

MEASURES: simulation response. CANNOT AUTHORIZE: a change of the cells, or anything about the data.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import h2_counts_139 as counts

h2, s1, Stop, file_sha, far = counts.h2, counts.s1, counts.Stop, counts.file_sha, counts.far
EVENTS = {"135": h2.NPZ_SHA256, "139.57": counts.EVENTS_SHA}
CODE = {p.name: p for p in (Path(__file__).resolve(), Path(counts.__file__).resolve(), Path(h2.__file__).resolve(), Path(s1.__file__).resolve())}


def low_boxes(stats, boxes: list, kept: list) -> list:
    """[(purity, box)] of the reported boxes below TAU, the first to be merged first; without those whose lowest number is in ``kept``: they had no neighbor."""
    s = [(stats.of(b), b) for b in boxes]
    return sorted(((x["purity"], b) for x, b in s if x["reported"] and x["purity"] < h2.TAU and b[0] not in kept), key=lambda t: (t[0], t[1][0]))


def unions(stats, box: list, boxes: list) -> list:
    """[(purity of the union, partner)] of the boxes that ``box`` can join, the best first. Two boxes join if the cells of both fill a box."""
    out = [(stats.of(box + b)["purity"], b) for b in boxes if b != box and h2.box_of(box + b)]
    axis = lambda b: next(k for k in range(5) if h2.box_of(b)[k] != h2.box_of(box)[k])  # noqa: E731
    return sorted(out, key=lambda t: (-t[0], axis(t[1]), t[1][0]))


def replay(stats, steps: list, final: list) -> dict:
    """The margins (see above)."""
    boxes, kept, per_step, seen = [[c] for c in range(h2.N_H2)], [], [], {}
    for n, s in enumerate(steps):
        seen |= {tuple(b): stats.of(b) for b in boxes}
        low = low_boxes(stats, boxes, kept)
        if not low or low[0][1] != s["box"]:
            raise Stop(f"merge {n + 1}: replayed, another box goes first")
        can = unions(stats, s["box"], boxes)
        if (can[0][1] if can else None) != s["partner"]:
            raise Stop(f"merge {n + 1}: replayed, another neighbor is taken")
        per_step.append({"merge": n + 1, "box": s["box"], "partner": s["partner"], "boxes_below_tau": len(low), "neighbors": len(can),
                         "next_box": low[1][1] if len(low) > 1 else None, "to_next_box": low[1][0] - low[0][0] if len(low) > 1 else None,
                         "runner_up": can[1][1] if len(can) > 1 else None, "to_runner_up": can[0][0] - can[1][0] if len(can) > 1 else None})
        if can:
            boxes = [b for b in boxes if b not in (s["box"], s["partner"])] + [sorted(s["box"] + s["partner"])]
        else:
            kept.append(s["box"][0])
    seen |= {tuple(b): stats.of(b) for b in boxes}
    if low_boxes(stats, boxes, kept) or sorted(boxes) != sorted(final):
        raise Stop("replayed, the merges end otherwise")
    least = lambda key: min((s for s in per_step if s[key] is not None), key=lambda s: s[key], default=None)  # noqa: E731
    tau = min((abs(x["purity"] - h2.TAU), b) for b, x in seen.items() if x["reported"])
    support = min((abs(min(x["expected_reco_signal"], x["truth_selected"]) / s1.SUPPORT_MIN - 1), b) for b, x in seen.items())
    return {"per_merge": per_step, "smallest_to_next_box": least("to_next_box"), "smallest_to_runner_up": least("to_runner_up"),
            "smallest_from_tau": {"box": list(tau[1]), "purity": seen[tau[1]]["purity"], "distance": tau[0]},
            "smallest_from_support_limit": {"box": list(support[1]), "expected_reco_signal": seen[support[1]]["expected_reco_signal"],
                                            "truth_selected": seen[support[1]]["truth_selected"], "fraction_of_limit": support[0]}}


def define(stats) -> dict:
    """The definition that the committed rule gives, in the form of readouts/h2_definition.json, with the margins."""
    boxes, steps, flagged = h2.merge(stats)
    of = {tuple(b): stats.of(b) for b in boxes}
    lut, _, digest = h2.fine_map(boxes, {b: x["reported"] for b, x in of.items()})
    return {"n_merges": sum(s["partner"] is not None for s in steps), "steps": steps, "flagged_no_partner": flagged,
            "reporting_cells": [{"id": int(lut[b[0]]), "h2_cells": b, **of[tuple(b)]} for b in boxes if of[tuple(b)]["reported"]],
            "unreported_boxes": [b for b in boxes if not of[tuple(b)]["reported"]], "fine_map_sha256_int32le": digest, "margins": replay(stats, steps, boxes)}


def compare(new: dict, old: dict) -> dict:
    regions = lambda d: {frozenset(c["h2_cells"]) for c in d["reporting_cells"]}  # noqa: E731
    merges = lambda d: [(s["box"], s["partner"]) for s in d["steps"]]  # noqa: E731
    pairs = lambda d: {frozenset(map(tuple, (s["box"], s["partner"] or []))) for s in d["steps"]}  # noqa: E731
    return {"same_regions": regions(new) == regions(old), "n_regions": [len(new["reporting_cells"]), len(old["reporting_cells"])],
            "only_here": sorted(map(sorted, regions(new) - regions(old))), "only_committed": sorted(map(sorted, regions(old) - regions(new))),
            "same_boxes_not_reported": sorted(new["unreported_boxes"]) == sorted(old["unreported_boxes"]), "n_merges": [sum(s["partner"] is not None for s in d["steps"]) for d in (new, old)],
            "same_merges": pairs(new) == pairs(old), "same_order": merges(new) == merges(old),
            "same_fine_map": new["fine_map_sha256_int32le"] == old["fine_map_sha256_int32le"], "committed_fine_map_sha256_int32le": old["fine_map_sha256_int32le"]}


def stamp(npz: Path) -> tuple:
    s = npz.stat()
    return s.st_size, s.st_mtime_ns, s.st_ino


def read(npz: Path, mass: str, out: Path):
    """(simulated arrays, the 135 MeV scan of the 32 boxes, the committed definition), after every check that needs no array."""
    if out.exists():
        raise Stop(f"refusing to overwrite {out}")
    scan, committed = counts.committed()
    before = stamp(npz)
    if file_sha(npz) != EVENTS[mass]:
        raise Stop(f"this is not the {mass} MeV event file {EVENTS[mass]}")
    sim = counts.Simulation(npz)
    sim.path, sim.before = npz, before
    return sim, scan, committed


def write(out: Path, mass: str, sim, res: dict) -> None:
    if stamp(sim.path) != sim.before:
        raise Stop("the event file changed while it was read: nothing is written")
    head = {"schema": "h2-merge-139/1", "status": "PRELIMINARY", "simulation_only": True, "pion_mass_MeV": mass, "events_sha256": EVENTS[mass], "arrays_opened": sim.opened,
            "tau": h2.TAU, "support_min": s1.SUPPORT_MIN, "code_sha256": {n: file_sha(p) for n, p in CODE.items()}}
    with open(out, "x") as f:
        f.write(json.dumps(head | res, indent=1) + "\n")


def control(npz: Path, out: Path) -> None:
    sim, scan, committed = read(npz, "135", out)
    stats = h2.stats_from_rows(sim)
    if any(far([stats.of([c])[k] for c in range(h2.N_H2)], scan[k]) for k in counts.FIGURES) or [stats.of([c])["reported"] for c in range(h2.N_H2)] != scan["reported"]:
        raise Stop("CONTROL FAILED: the 32 boxes differ from the committed scan")
    got = define(stats)
    same = compare(got, committed)
    if not all(v for k, v in same.items() if k.startswith("same_")) or got["flagged_no_partner"] != committed["flagged_no_partner"]:
        raise Stop("CONTROL FAILED: the rule doesn't give the committed cells and merges")
    figures = lambda d: [c[k] for c in d["reporting_cells"] for k in ("id", *counts.FIGURES)] + [s[k] for s in d["steps"] for k in ("purity", "union_purity")]  # noqa: E731
    if far(figures(got), figures(committed)):
        raise Stop("CONTROL FAILED: a number of the committed definition isn't repeated")
    write(out, "135", sim, {"control": "PASS", "against_the_committed_cells": same, "definition": got})


def make(npz: Path, passed: Path, out: Path) -> None:
    c = json.loads(passed.read_text())
    if c.get("control") != "PASS" or c["events_sha256"] != EVENTS["135"] or c["code_sha256"] != {n: file_sha(p) for n, p in CODE.items()}:
        raise Stop("no passed control of this code: the event file isn't opened")
    sim, scan, committed = read(npz, "139.57", out)
    stats = h2.stats_from_rows(sim)
    if far([stats.of([c])["expected_reco_signal"] for c in range(h2.N_H2)], scan["expected_reco_signal"]):
        raise Stop("the reconstructed signal differs from the 135 MeV one: nothing is written")
    got = define(stats)
    write(out, "139.57", sim, {"control_sha256": file_sha(passed), "against_the_committed_cells": compare(got, committed), "definition": got})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("control", "make"):
        p = sub.add_parser(name)
        p.add_argument("--npz", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
    p.add_argument("--control", type=Path, required=True)
    a = ap.parse_args(argv)
    try:
        control(a.npz, a.out) if a.cmd == "control" else make(a.npz, a.control, a.out)
    except Stop as e:
        print(f"STOP: {e}")
        return 1
    print(f"{'control 135: PASS' if a.cmd == 'control' else '139.57: done'}\nwritten: {a.out.name} {file_sha(a.out)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
