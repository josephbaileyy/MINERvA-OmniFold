"""The 167 weight-only variations with the missed events' own weights, as members of version 2's covariance.

The rules: RULES.md, "Version 2's new covariance, with the missed events' own weights" (sha256 1a5acd5e..., bound by the director on 26 December 2026).
``v2_s1_assemble.py`` and ``v2_projection.py`` call this module when their inputs file has a block ``own_weights`` in the class ``universe``. Without
that block they do what they did before.

    "own_weights": {"match": PIN, "before": PIN, "steps": [{"members": PIN, "check": PIN, "root": FOLDER}, ...]}

match    the report.json of the match of missed events with the list of true events. Its counts were made before any of these runs. They say in which
         variations nothing changes (missed_weights_changed is 0)
before   version 2's sixteen-cell assembly, whose f and unchanged blocks must come out again, bit for bit
model    optional: {"path", "sha256"} of the model block that replaces version 2's. Then C_model_frac and C_model_abs are the only other blocks that may differ
steps    the runs' two steps, trial and all: check_runs.py's members.tsv, the small JSON beside it that says pass, and the folder with the runs' files,
         <run>/product/<run>.npz, <run>/record.union.npz and <run>/record.added.npz

The class's manifest stays in the inputs file. From it come the 8 detector variations, which are members as before, and version 2's 167 old products. Each
new product is compared with its old one: they must be equal exactly where the match changes no weight. A product that is equal without that reason stops
everything, and so does one that differs with it. ``record.added.npz`` names its run, its product, its weight files and its flux universe. All five are
compared with members.tsv and with the product's own header, so that two swapped files can't pass.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import numpy as np

import s1_assemble as sa
import v2_union_cells as uc
from v2_union_cells import exact_keys, is_sha256, pinned_bytes, refuse, strict_json

KEYS = ("match", "before", "steps")
MODEL_BLOCKS = ("C_model_frac", "C_model_abs")
RUNS = [f"S1_{band}_{i}" for band, n in sorted(sa.EXPECT.items()) if band not in sa.DETECTOR_BANDS for i in range(n)]
REFERENCE = "ms139_tune_v1"                                     # its file also holds the sums with version 2's central weights
ADDED = ("run", "product_sha256", "weights_sha256", "own_wt_sha256", "flux_universe", "sum", "sum_released", "events", "edges_pt", "edges_pz", "flux",
         "flux_edges_pt", "n_nucleons", "data_pot", "without")
CM2 = 1.0e4                                                     # xsec_nd: cm^2 per m^2


def check_spec(d) -> None:
    exact_keys(d, (*KEYS, "model") if "model" in d else KEYS, "inputs: own_weights")
    for k in ("match", "before", *(["model"] if "model" in d else [])):
        exact_keys(d[k], ("path", "sha256"), f"inputs: own_weights: {k}")
    if not isinstance(d["steps"], list) or not d["steps"]:
        refuse("inputs: own_weights: steps is not a list with entries")
    for s in d["steps"]:
        exact_keys(s, ("members", "check", "root"), "inputs: own_weights: a step")


def rows_of(spec: dict, base: Path) -> dict[str, dict]:
    """Every row of the steps' lists by its run, each list with its check passed on these bytes."""
    out = {}
    for s in spec["steps"]:
        raw = pinned_bytes(s["members"], base, "own weights: members.tsv")
        c = strict_json(pinned_bytes(s["check"], base, "own weights: the check"), "own weights: the check")
        rows = list(csv.DictReader(io.StringIO(raw.decode("ascii"), newline=""), delimiter="\t"))
        if c.get("pass") is not True or c.get("members_sha256") != s["members"]["sha256"] or c.get("runs") != len(rows) or not rows:
            refuse(f"own weights: {s['check']['path']} doesn't say that this list passed")
        root = Path(s["root"])
        root = root if root.is_absolute() else base / root
        for r in rows:
            if r["run"] in out:
                refuse(f"own weights: {r['run']} is in the lists twice")
            if Path(r["run"]).name != r["run"] or not all(is_sha256(r[k]) for k in ("product_sha256", "side_sha256", "added_sha256")):
                refuse(f"own weights: {r['run']}: a name or sha256 is malformed")
            out[r["run"]] = {**r, "folder": root / r["run"]}
    return out


def replace(spec: dict, base: Path, old: dict[str, dict]) -> dict[str, dict]:
    """The class's members with the 167 new ones in place of the old. Each new row keeps the old one under "was"."""
    rows = rows_of(spec, base)
    own = {k for k, r in rows.items() if r["class"] == "own-weights"}
    if own != set(RUNS):
        odd = sorted(own ^ set(RUNS))
        refuse(f"own weights: the lists hold {len(own)} variations, not the {len(RUNS)}; {odd[0]} is missing or unknown")
    rep = strict_json(pinned_bytes(spec["match"], base, "own weights: the match's report"), "own weights: the match's report")
    changed = {f"S1_{k}": v["missed_weights_changed"] for k, v in (rep.get("variations") or {}).items()}
    if rep.get("passed") is not True or set(changed) != set(RUNS) or not all(type(n) is int and n >= 0 for n in changed.values()):
        refuse("own weights: the match's report didn't pass, or doesn't count the 167 variations")
    out = dict(old)
    for run in RUNS:
        r = rows[run]
        if run not in old:                                      # plumbing mode only: a class that isn't whole
            continue
        out[run] = {"product": r["folder"] / "product" / f"{run}.npz", "product_sha256": r["product_sha256"], "side": r["folder"] / "record.union.npz",
                    "side_sha256": r["side_sha256"], "own": r, "was": old[run], "changed": changed[run]}
    return out


def added_of(row: dict, universe: str | None) -> dict:
    """The sums of the events without a true q3 or W of one run, after all five names are compared with its row of the list."""
    a = uc._npz(row["folder"] / "record.added.npz", row["added_sha256"], f"{row['run']}: the added sums")
    if not set(ADDED) <= set(a):
        refuse(f"{row['run']}: the added sums lack {sorted(set(ADDED) - set(a))}")
    flux = universe.split(":")[1] if (universe or "").startswith(sa.FLUX + ":") else "-1"
    want = [row["run"], row["product_sha256"], *("" if row[k] in ("-", "None") else row[k] for k in ("weights_sha256", "own_wt_sha256")), flux]
    got = [str(a[k]) for k in ADDED[:5]]
    if got != want:
        refuse(f"{row['run']}: the added sums name another {', '.join(k for k, x, y in zip(ADDED, got, want) if x != y)}")
    return a


def check_member(stem: str, row: dict, r: dict, definition: str) -> bool:
    """One new member's added sums, its old product and the match. True where it equals the old one. That its header names this variation and the
    list's truth weights, ``v2_s1_assemble.check_meta`` has compared before."""
    added_of(row["own"], r["meta"]["universe"])
    was = uc.read_member(f"{stem} of version 2", row["was"]["product"], row["was"]["product_sha256"], row["was"]["side"], row["was"]["side_sha256"], definition)
    equal, same = np.array_equal(r["xsec_flat"], was["xsec_flat"]), row["changed"] == 0
    if equal != same or (row["own"]["own_wt_sha256"] == was["meta"]["bank_weight_sha256"]["wt"]) != same:
        refuse(f"{stem}: the match changes {row['changed']} of its weights, but its cross section {'equals' if equal else 'differs from'} version 2's old one, "
               f"or its truth weights don't fit that")
    return equal


# ------------------------------------------------------------------------------------------------- the blocks that stay

def made_again(block: str) -> bool:
    return block.startswith("C_band_") and block.removeprefix("C_band_") not in sa.DETECTOR_BANDS


def check_unchanged(spec: dict, base: Path, new: dict) -> list[str]:
    """f and every block that isn't made again must equal version 2's bit for bit; returns their names."""
    with np.load(io.BytesIO(pinned_bytes(spec["before"], base, "own weights: version 2's assembly")), allow_pickle=False) as z:
        old = {k: np.array(z[k]) for k in z.files}
    blocks = json.loads(str(old["meta"]))["blocks"]
    if set(blocks) != {k for k in new if k in blocks} or not any(map(made_again, blocks)):
        refuse("own weights: version 2's assembly has other blocks")
    stay = ["f", *(k for k in blocks if not made_again(k)), *MODEL_BLOCKS]
    bad = [k for k in stay if new[k].dtype != old[k].dtype or new[k].shape != old[k].shape or new[k].tobytes() != old[k].tobytes()]
    if "model" in spec:                                         # the two must be the named file's, and both must have changed
        with np.load(io.BytesIO(pinned_bytes(spec["model"], base, "own weights: the new model block")), allow_pickle=False) as z:
            # the assembler makes C_model_abs again from C_model and f, and holds the file's own C_abs to the same 1e-12
            if not np.array_equal(z["C_model"], new["C_model_frac"]) or not np.allclose(new["C_model_abs"], z["C_abs"], rtol=1e-12, atol=0.0) or not set(MODEL_BLOCKS) <= set(bad):
                refuse("own weights: the model block isn't the one named as new, or it is version 2's")
        bad, stay = [k for k in bad if k not in MODEL_BLOCKS], [k for k in stay if k not in MODEL_BLOCKS]
    if bad:
        refuse(f"own weights: {', '.join(bad)} should be version 2's, bit for bit, and isn't")
    return stay


# ------------------------------------------------------------------------------------------------- the muon bins

def on_published(a: dict, key: str) -> np.ndarray:
    """One file's sums as cross sections in cm^2 per nucleon on MINERvA's 14 x 16 muon bins: sum x 1e4 / (flux x nucleons x exposure), with the flux
    of the pT bin of ours in which the narrow bin lies."""
    pt, pz, ours = (np.asarray(a[k], float) for k in ("edges_pt", "edges_pz", "flux_edges_pt"))
    if not np.array_equal(pt, uc.UNION_EDGES[0]) or not np.array_equal(pz, uc.UNION_EDGES[1]) or not np.array_equal(ours, uc.FINE_EDGES[0]) \
            or a[key].shape != (pt.size - 1, pz.size - 1) or a["flux"].shape != (ours.size - 1,) or np.any(a["flux"] <= 0):
        refuse("the added sums are on other bins than the side file's")
    x = np.asarray(a[key], float) * (CM2 / (a["flux"][uc.parent_pt()] * float(a["n_nucleons"]) * float(a["data_pot"])))[:, None]
    out = np.zeros((len(uc.PUBLISHED_PT) - 1, pz.size - 1))
    np.add.at(out, np.searchsorted(uc.PUBLISHED_PT, (pt[:-1] + pt[1:]) / 2) - 1, x)
    return out.ravel()


def muon_vectors(spec: dict, base: Path, have: dict, definition: str, grid224) -> tuple[dict, np.ndarray, int]:
    """Per variation, the 224 muon bins with every event: its union histogram plus its own sums of the events without a true q3 or W. Then the same events'
    part with version 2's central weights, from the Tune v1 run's file, and their number."""
    rows, out, count = rows_of(spec, base), {}, set()
    for run in RUNS:
        m = have[run]
        r = uc.read_member(run, m["product"], m["product_sha256"], m["side"], m["side_sha256"], definition)
        a = added_of(m["own"], r["meta"]["universe"])
        out[run] = grid224.project(r["union_xsec"]) + on_published(a, "sum")
        count.add((int(a["events"].sum()), int(a["without"])))
    if REFERENCE not in rows:
        refuse(f"own weights: {REFERENCE} isn't in the lists")
    ref = added_of(rows[REFERENCE], None)
    count.add((int(ref["events"].sum()), int(ref["without"])))
    if len(count) != 1:
        refuse(f"own weights: the runs count different numbers of events without a true q3 or W: {sorted(count)}")
    return out, on_published(ref, "sum_released"), count.pop()[0]
