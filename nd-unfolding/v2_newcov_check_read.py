#!/usr/bin/env python3
"""Version 2's new covariance, the second calculation on the real files: reads the members, calls v2_newcov_check, compares.

    python3 v2_newcov_check_read.py members --inputs I.json --expect-inputs-sha256 SHA --places P.json --expect-places-sha256 SHA \
        --new RUNS.json --expect-new-sha256 SHA
    python3 v2_newcov_check_read.py make    (the same) --out NEW_DIR
    python3 v2_newcov_check_read.py compare --mine DIR --expect-mine-sha256 SHA --theirs T.json --expect-theirs-sha256 SHA --out NEW.json

``members`` reads version 2's members and the 180 new runs and checks them: first the 13 whose answer is known, against version 2's own
products, and only then the 167. ``make`` then writes this program's matrices into a new folder of mode 700. ``compare`` holds them against
the other program's files at the limits of RULES.md section 4 and exits 3 if one is over. All print names, counts, sums, and pass or fail,
never a value.

I.json is the inputs file of version 2's accepted projection run. P.json maps a sha256 to the place where that file lies now, for files
whose old path is gone or closed; the bytes are still held to the sum. RUNS.json and T.json name files as {"path", "sha256"}, paths
relative to their own folder. RUNS.json: {"schema": "v2-newcov-runs/1", "match": the match's report, "steps": {"trial": STEP, "all": STEP}},
STEP = {"members": the list of the runs, "check": its .check.json, "parts": [{"table": part-K.tsv, "archive": part-K.tar}, ...]}.
T.json: the other program's {"assembly", "inflation", "cresp", "run_periods", "projection", "muon_blocks"}, with version 2's keys.

MEASURES: arithmetic on named files. CANNOT AUTHORIZE: opening a value, a covariance, a release.
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tarfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v2_newcov_check as N  # noqa: E402
import v2_projection_check_read as P  # noqa: E402

V, R, need, Stop = N.V, N.R, N.need, N.V.Stop
OWN, DETECTOR, OLD, SHAPE = "own-weights", "detector", "old-weights", "starting-shape"
SHAPES = ("tune_v1", *V.VERTICES)
LOST = 2801
LIMIT_ROUND = 6.0e-8                                                 # 2^-24 is 5.96e-8: rounding to float32 (the director, 27 December 2026)
STEPS = {"trial": 8, "all": 172}
# the match's report of 27 December 2026, made before any of the runs: it says in which variations no weight changes
MATCH_SHA256 = "7c6daed904110abab29d40d61c060dfd8f04cbe87d871abd252b82ad2d46cf00"
HEAD = ("run", "class", "weights_path", "weights_bytes", "weights_sha256", "w_sha256", "own_wt_sha256", "product_sha256", "xsec_sha256", "side_sha256",
        "added_sha256", "push_text_sha256", "max_off_one")
TABLE_HEAD = ("run", "class", "state", "seconds", "w_sha256", "xsec_sha256", "weights_path", "weights_bytes", "weights_sha256", "own_wt_sha256")
THEIRS = {"assembly", "inflation", "cresp", "run_periods", "projection", "muon_blocks"}
MUON = tuple(R.OUT_NAME.get(k, k) for k in V.MASKED)


class Files(P.Files):
    """Pinned files; one whose sum is in ``places`` is read from there."""

    def __init__(self, places=None):
        super().__init__()
        self.places = dict(places or {})

    def raw(self, path, sha):
        return super().raw(self.places.get(sha, path), sha)


def wanted() -> dict[str, tuple[str, str, int | None]]:
    """run name -> (class, what, index): the 13 whose answer is known FIRST, then the 167 with their own weights."""
    out = {f"ms139_{k}": (SHAPE, k, None) for k in SHAPES} | {"old_S1_Flux_0": (OLD, "Flux", 0)}
    out |= {f"S1_{b}_{i}": (DETECTOR, b, i) for b in R.DETECTOR for i in (0, 1)}
    need(len(out) == 13, f"{len(out)} known answers, not 13")
    out |= {f"S1_{b}_{i}": (OWN, b, i) for b, n in N.AGAIN.items() for i in range(n)}
    need(len(out) == 180, f"{len(out)} runs are expected, not 180")
    return out


def rows(raw: bytes, head: tuple, what: str) -> dict[str, dict]:
    """A tab-separated list with exactly these columns -> run -> its row."""
    line = raw.decode().split("\n")
    need(line[-1] == "" and tuple(line[0].split("\t")) == head, f"{what}: other columns")
    out = {}
    for ln in line[1:-1]:
        cell = ln.split("\t")
        need(len(cell) == len(head) and all(cell), f"{what}: a malformed row")
        need(cell[0] not in out, f"{what}: {cell[0]} is listed twice")
        out[cell[0]] = dict(zip(head, cell))
    return out


class Runs:
    """The new runs as they came home: the two lists, the tables and archives of their parts, and the match's report. All that the lists
    say is checked here, before any result is read."""

    def __init__(self, files: Files, path: Path, sha: str):
        at, d = Path(path).resolve().parent, P.parse(files.raw(path, sha), "the runs file")
        need(set(d) == {"schema", "match", "steps"} and d["schema"] == "v2-newcov-runs/1" and set(d["steps"]) == set(STEPS), "not a file of the new runs")
        need(d["match"]["sha256"] == MATCH_SHA256, "not the match's report that was fixed before the runs")
        match = files.doc(at, d["match"])
        need(match["passed"] is True, "the match did not pass")
        self.changed = {f"S1_{k}": v["missed_weights_changed"] for k, v in match["variations"].items()}
        self.listed, self.table, self.at = {}, {}, {}
        for name, step in d["steps"].items():
            got = rows(files.pin(at, step["members"]), HEAD, f"{name}'s list")
            c = files.doc(at, step["check"])
            need(c == {"pass": True, "step": name, "runs": STEPS[name], "members_sha256": step["members"]["sha256"]}, f"{name}: its check did not pass this list")
            need(len(got) == STEPS[name], f"{name}: {len(got)} runs, not {STEPS[name]}")
            need(not set(got) & set(self.listed), f"a run is in both lists: {sorted(set(got) & set(self.listed))[:3]}")
            self.listed |= got
            for k, part in enumerate(step["parts"]):
                t = rows(files.pin(at, part["table"]), TABLE_HEAD, f"{name}, table {k}")
                need(set(t) <= set(got) and not set(t) & set(self.table), f"{name}, table {k}: a run of another part or step")
                self.table |= t
                tar = tarfile.open(fileobj=io.BytesIO(files.pin(at, part["archive"])))
                for m in tar:
                    if m.isfile():
                        need(m.name not in self.at and m.name.split("/")[0] in t, f"{name}, archive {k}: {m.name} is there twice or belongs elsewhere")
                        self.at[m.name] = tar, m
        want = wanted()
        need(set(self.listed) == set(want) == set(self.table), f"the lists aren't the 180 runs: {sorted(set(self.listed) ^ set(want))[:4]}")
        need(set(self.changed) == {k for k, w in want.items() if w[0] == OWN}, "the match's report isn't about the 167")
        for k, r in self.listed.items():
            t = self.table[k]
            need(r["class"] == want[k][0], f"{k} is in class {r['class']}")
            need(t["state"] == "PASS", f"{k}: its state is {t['state']}")
            need(all(t[c] == r[c] for c in TABLE_HEAD if c in HEAD and c != "own_wt_sha256"), f"{k}: the list and the job's table differ")
            need(t["own_wt_sha256"] == (r["own_wt_sha256"] if r["class"] == OWN else "-"), f"{k}: the job made other truth weights than the list names")
        for c in ("product_sha256", "side_sha256", "added_sha256", "weights_sha256"):
            shas = [r[c] for r in self.listed.values() if r["class"] == OWN]
            need(len(set(shas)) == len(shas), f"two of the 167 share a file ({c})")

    def npz(self, path, sha: str) -> dict:
        need(path in self.at, f"{path} isn't in the archives")
        tar, m = self.at[path]
        raw = tar.extractfile(m).read()
        need(P.digest(raw) == sha, f"{path} is not the listed file")
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            return {k: z[k] for k in z.files}

    def product(self, run: str) -> str:
        got = [k for k in self.at if k.startswith(f"{run}/product/") and k.endswith(".npz")]
        need(len(got) == 1, f"{run}: {len(got)} products")
        return got[0]


def belongs(d: dict, run: str, r: dict, number: int) -> None:
    """The sums of the events without q3 or W name the run, product, weight files and flux universe that they belong to."""
    empty = {"-": ""}
    want = {"run": run, "product_sha256": r["product_sha256"], **{k: empty.get(r[k], r[k]) for k in ("weights_sha256", "own_wt_sha256")}, "flux_universe": str(number)}
    wrong = [k for k, v in want.items() if k not in d or str(d[k]) != v]
    need(not wrong, f"{run}: the sums of the {LOST} events belong to something else ({', '.join(wrong)})")


def added(d: dict, run: str, flux, n_nucleons: float, data_pot: float, own_flux: bool) -> np.ndarray:
    """One run's bin integrals for the events without a true q3 or W."""
    need(np.array_equal(d["edges_pt"], V.UNION[0]) and np.array_equal(d["edges_pz"], V.UNION[1]) and np.array_equal(d["flux_edges_pt"], V.FINE[0]),
         f"{run}: the sums are on other edges")
    need(float(d["n_nucleons"]) == n_nucleons and float(d["data_pot"]) == data_pot, f"{run}: other nucleons or exposure")
    need(np.array_equal(np.asarray(d["flux"], float), flux) != own_flux, f"{run}: its flux is {'the central one' if own_flux else 'not the central one'}")
    n = np.asarray(d["events"])
    need(n.shape == V.SHAPE[:2] and np.issubdtype(n.dtype, np.integer) and (n >= 0).all() and n.sum() <= LOST and int(d["without"]) == LOST,
         f"{run}: the events aren't the {LOST}")
    need(not np.asarray(d["sum"])[n == 0].any(), f"{run}: a sum without events")
    return N.added_integrals(d["sum"], d["flux"], n_nucleons, data_pot)


def tune_v1_is_central(d: dict, exact, central, n_nucleons: float, data_pot: float) -> None:
    """Tune v1's bin integrals for the events without a true q3 or W are the central ones, each pair compared in the same precision: ``sum``
    comes from the weights before they are rounded, ``sum_stored`` and ``sum_released`` from the run's and version 2's float32 weights, as
    ``central`` does. Rounding a positive weight to float32 changes it, and so a sum of them, by at most 2^-24 of itself."""
    need({"sum_stored", "sum_released"} <= set(d), "Tune v1's file has no sums of the stored weights")
    kept, was = (N.added_integrals(d[k], d["flux"], n_nucleons, data_pot) for k in ("sum_stored", "sum_released"))
    need(all(np.array_equal(x > 0, central > 0) for x in (exact, kept, was)), "Tune v1's sums fill other bins than the central's")
    need(np.all(np.abs(kept - central) <= N.LIMIT_VALUE * central), "Tune v1's sums of its stored weights aren't the central's")
    need(np.all(np.abs(was - central) <= N.LIMIT_VALUE * central), "Tune v1's sums of the released weights aren't the central's")
    need(np.all(np.abs(exact - kept) <= LIMIT_ROUND * kept), "Tune v1's sums differ from those of its stored weights by more than rounding")


def xsec(p: dict) -> bytes:
    return np.ascontiguousarray(p["xsec_flat"]).tobytes()


def same_settings(head: dict, old: dict, run: str) -> str:
    """The new product's header against version 2's of the same variation. Returns the truth weights that version 2 read."""
    keys = ("schema", "universe", "estimator_seed", "input_npz_sha256", "bkg_dump_sha256", "config", "iters", "estimator_params")
    wrong = [k for k in keys if k not in old or head.get(k) != old[k]]
    new_w, old_w = head.get("bank_weight_sha256") or {}, old.get("bank_weight_sha256") or {}
    wrong += [f"weights {k}" for k in sorted(set(new_w) | set(old_w)) if k != "wt" and new_w.get(k) != old_w.get(k)]
    need(not wrong and "wt" in new_w and "wt" in old_w, f"{run}: its header differs from version 2's: {wrong}")
    return old_w["wt"]


def new_members(files, runs, old: dict, z: dict) -> tuple[dict, dict]:
    """The arrays that v2_newcov_check wants, and what was checked. ``old``: run -> (path, sha256) of version 2's own product of it.
    The 13 known answers come first; one that differs is a STOP before any of the 167 is opened."""
    flux, nn, pot = np.asarray(z["flux"], float), float(z["n_nucleons"]), float(z["data_pot"])
    new = {f"universe/{b}": np.zeros((n, *V.SHAPE)) for b, n in N.AGAIN.items()} | {f"added/{b}": np.zeros((n, *V.SHAPE[:2])) for b, n in N.AGAIN.items()}
    xyz = z["event_xyz"]
    lost = ~V.has_hadronic(xyz)
    cell = V.s5e_trace.flat_index(xyz[:, :2].astype(float), V.UNION[:2])
    ok = lost & (cell >= 0)
    c = np.asarray(z["event_w"], float) * V.event_factor(xyz[:, 0], flux, nn, pot)
    central = np.bincount(cell[ok], weights=c[ok], minlength=V.SHAPE[0] * V.SHAPE[1]).reshape(V.SHAPE[:2])
    count, known, side_same, equal, own_flux = None, 0, 0, [], {}
    for run, (kind, what, i) in wanted().items():
        r, name = runs.listed[run], runs.product(run)
        says = {"schema": "s5p-universe/1", "universe": f"{what}:{i}", "estimator_seed": P.STAT_SEED, "input_npz_sha256": P.INPUT_NPZ} if i is not None else {}
        x, head, side = P.member(runs, {"product": (name, r["product_sha256"]), "side": (f"{run}/record.union.npz", r["side_sha256"])}, run, says)
        p, q = runs.npz(name, r["product_sha256"]), files.npz(*old[run])
        need(side.get("product_identity_sha256") == V.common.product_identity_sha256(p), f"{run}: its side file belongs to another product")
        need(P.digest(xsec(p)) == r["xsec_sha256"], f"{run}: its cross section isn't the listed one")
        same = xsec(p) == xsec(q)
        if kind != OWN:
            need(same, f"known answer {run}: the cross section isn't version 2's")
            known += 1
            side_same += int(x.tobytes() == np.asarray(z[f"model/{what}"] if i is None else z[f"universe/{what}"][i], float).tobytes())
        d = runs.npz(f"{run}/record.added.npz", r["added_sha256"])
        belongs(d, run, r, i if what == "Flux" else -1)
        a = added(d, run, flux, nn, pot, own_flux=what == "Flux")
        if i is not None:
            was = P.parse(str(q["meta"]), f"{run}: version 2's product")
            wt = same_settings(head, was, run)
            need(head["bank_weight_sha256"]["wt"] == r["own_wt_sha256"], f"{run}: its header names other truth weights than the list")
            kept = kind != OWN or runs.changed[run] == 0
            need((r["own_wt_sha256"] == wt) == kept, f"{run}: its truth weights are {'not ' if kept else ''}version 2's, against the match's report")
            if kind == OWN:
                need(same == kept, f"{run}: its cross section {'equals' if same else 'differs from'} version 2's, against the match's report")
                equal += [run] if same else []
            if what == "Flux":                                       # version 2's own header knows this universe's mean flux ratio
                ratio = was["universe_info"]["flux_ratio_mean"]
                need(abs(np.mean(np.asarray(d["flux"], float) / flux) - ratio) <= N.LIMIT_VALUE * ratio, f"{run}: its flux is another universe's")
                own_flux[run] = np.asarray(d["flux"], float).tobytes()
        else:
            need(r["own_wt_sha256"] == "-", f"{run}: a starting shape with own truth weights")
        count = d["events"] if count is None else count
        need(np.array_equal(count, d["events"]), f"{run}: its {LOST} events lie in other bins")
        if what == "tune_v1":
            tune_v1_is_central(d, a, central, nn, pot)
        if kind == OWN:
            new[f"universe/{what}"][i], new[f"added/{what}"][i] = x, a
    need(own_flux.pop("old_S1_Flux_0") == own_flux["S1_Flux_0"], "Flux 0 has two fluxes")
    need(len(set(own_flux.values())) == len(own_flux) == N.AGAIN["Flux"], "two of the 100 fluxes are the same")
    N.check_new(new)
    return new, {"runs": len(runs.listed), "known answers that hold": known, "of these, side file the same bits too": side_same,
                 "with their own weights": len(runs.listed) - known, "of these, equal to version 2's old product": len(equal), "their names": equal,
                 "events without q3 or W inside the muon bins": int(count.sum())}


def old_products(files: Files, inputs: Path, d: dict) -> dict[str, tuple[Path, str]]:
    """run -> version 2's own product: (path, sha256), by the lists that version 2's covariance was made from."""
    at = Path(inputs).resolve().parent
    a_at, a = (at / d["assembly"]["inputs"]["path"]).parent, files.doc(at, d["assembly"]["inputs"])
    made, pins = P.assembly_classes(files, a, a_at)["universe"], P.model_pins(files)
    return {run: (at / d["models"][what]["product"], pins[what]["product"]) if i is None else made[f"S1_{what}_{i}"]["product"] for run, (_, what, i) in wanted().items()}


def load(a) -> tuple[dict, dict, dict, Files, dict]:
    files = Files(P.parse(P.Files().raw(a.places, a.expect_places_sha256), "the places"))
    runs = Runs(files, a.new, a.expect_new_sha256)
    z, counts = P.load(a.inputs, a.expect_inputs_sha256, files)
    d = P.parse(files.raw(a.inputs, a.expect_inputs_sha256), "the inputs file")
    new, seen = new_members(files, runs, old_products(files, a.inputs, d), z)
    return z, new, counts | seen, files, d


def version2(files: Files, at: Path, d: dict) -> dict:
    """Version 2's own matrices that are taken over. The run periods are stored as a fraction of f; both forms are kept."""
    v2 = files.npz(at / d["assembly"]["npz"]["path"], d["assembly"]["npz"]["sha256"])
    v2["C_resp"] = files.npz(at / d["cresp"]["npz"]["path"], d["cresp"]["npz"]["sha256"])["C_resp"]
    v2["C_PL5D_rel"] = np.array(files.doc(at, d["run_periods"]["readout"])["C_PL5D"]["C_PL5D_rel"], float)
    need(v2["C_resp"].shape == v2["C_PL5D_rel"].shape == (16, 16), "version 2's response or run periods aren't 16 x 16")
    v2["C_PL5D"] = v2["C_PL5D_rel"] * np.outer(v2["f"], v2["f"])
    return v2


def make(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    z, new, counts, files, d = load(a)
    print(json.dumps(counts, indent=1))
    v2 = version2(files, a.inputs.resolve().parent, d)
    cells = N.taken_over(N.sixteen(z, new), v2) | {k: v2[k] for k in ("C_PL5D_rel", "C_model_frac")}
    bins = N.projections(z, new, cells["C_e"], cells["C_e_infl"])
    os.mkdir(a.out, 0o700)
    np.savez(a.out / "cells16.npz", **cells)
    np.savez(a.out / "bins.npz", **bins)
    doc = {"schema": "v2-newcov-check/1", "status": "PRELIMINARY, CLOSED", "rules_sha256": N.RULES_SHA256, "inputs_file_sha256": a.expect_inputs_sha256,
           "new_list_sha256": a.expect_new_sha256, "counts": counts, "files_read": len(files.seen),
           "outputs_sha256": {k: P.digest((a.out / k).read_bytes()) for k in ("cells16.npz", "bins.npz")},
           "code_sha256": {Path(m).name: P.digest(Path(m).read_bytes()) for m in (__file__, N.__file__, P.__file__, V.__file__, R.__file__)}}
    with open(a.out / "check.json", "x") as fh:
        fh.write(json.dumps(doc, indent=1, allow_nan=False) + "\n")
    print("written:", *(f"{k} {s}" for k, s in doc["outputs_sha256"].items()))
    print("check.json", P.digest((a.out / "check.json").read_bytes()))
    return 0


def bits(a, b) -> float:
    a, b = np.asarray(a), np.asarray(b)
    return 0.0 if (a.dtype, a.shape, a.tobytes()) == (b.dtype, b.shape, b.tobytes()) else float("inf")


def differences(mine16: dict, mine: dict, t: dict) -> dict[str, float]:
    """Everything the rules compare -> its worst difference over its limit (above 1: over; infinite: not the same bits or shape).
    ``mine16`` holds version 2's own bits in every block that is taken over (N.taken_over)."""
    need(set(t) == THEIRS, f"the other program's files are {sorted(t)}")
    f, C = mine16["f"], mine16["C_rep"]
    rel = np.array(t["run_periods"]["C_PL5D"]["C_PL5D_rel"], float)
    their16 = t["assembly"] | {"C_resp": t["cresp"]["C_resp"], "C_PL5D_rel": rel, "C_PL5D": rel * np.outer(f, f) if rel.shape == (16, 16) else rel,
                               "C_e_infl": t["inflation"]["C_e_infl"], "C_rep": t["projection"]["C16_total"]}
    out, their, muon = {}, t["projection"], t["muon_blocks"]
    fractions = ("C_PL5D_rel", "C_model_frac")
    blocks = [k for k in mine16 if k.startswith("C_") and k not in ("C_e_infl", "C_rep", *fractions)]
    need({*blocks, *fractions, "f"} <= set(their16), f"missing there: {sorted({*blocks, *fractions, 'f'} - set(their16))[:4]}")
    for k in blocks:
        out[f"cells/{k}"] = N.over_block(mine16[k], their16[k], f)
    kept = [k for k in blocks if k not in ("C_e", "C_total", "C_PL5D") and k.removeprefix("C_band_") not in N.AGAIN]
    need(len(kept) == 14, f"{len(kept)} blocks are taken over, not 14 and the run periods")
    for k in ("f", *kept, *fractions):                              # the run periods as the stored fraction, before it is multiplied by f
        out[f"taken over/{k}"] = bits(mine16[k], their16[k])
    for k in ("C_e_infl", "C_rep"):
        out[f"cells/{k}"] = N.over_matrix(mine16[k], their16[k], C)
    out["the same in two files/C_e"] = bits(t["inflation"]["C_e"], their16["C_e"])
    out["the same in two files/f"] = bits(their["f16"], their16["f"])
    want = {f"{m}/C_band_{b}" for m in MUON for b in N.AGAIN}
    got = {k for k in muon if "/" in k and not k.startswith("assumed/")}
    need(got == want, f"muon_blocks.npz doesn't hold the 34 blocks of the four muon binnings: {sorted(got ^ want)[:4]}")
    for name in V.BINNINGS:
        key = R.OUT_NAME.get(name, name)
        C = mine[f"{key}/V"]
        out[f"{key}/cells"] = 0.0 if np.array_equal(mine[f"{key}/cells"], their[f"{key}/cells"]) else float("inf")
        if out[f"{key}/cells"]:
            continue
        for k in ("f", "g"):
            out[f"{key}/{k}"] = N.over_value(mine[f"{key}/{k}"], their[f"{key}/{k}"])
        out[f"{key}/V"] = N.over_matrix(mine[f"{key}/V"], their[f"{key}/V"], C)
        if key in MUON:
            out |= {f"{key}/C_band_{b}": N.over_matrix(mine[f"{key}/again/{b}"], muon[f"{key}/C_band_{b}"], C) for b in N.AGAIN}
    return out


def compare(a) -> int:
    need(not a.out.exists(), f"{a.out} exists")
    files = Files()
    m = P.parse(files.raw(a.mine / "check.json", a.expect_mine_sha256), "check.json")
    need(m.get("schema") == "v2-newcov-check/1" and m.get("rules_sha256") == N.RULES_SHA256, "not this program's output under these rules")
    mine16, mine = (files.npz(a.mine / k, m["outputs_sha256"][k]) for k in ("cells16.npz", "bins.npz"))
    t, at = P.parse(files.raw(a.theirs, a.expect_theirs_sha256), "the other program's files"), a.theirs.resolve().parent
    need(set(t) == THEIRS, f"the other program's files are {sorted(t)}")
    worst = differences(mine16, mine, {k: files.doc(at, p) if k == "run_periods" else files.npz(at / p["path"], p["sha256"]) for k, p in t.items()})
    over = {k: v if np.isfinite(v) else "infinite" for k, v in worst.items() if not v <= 1}
    with open(a.out, "x") as fh:
        json.dump({"schema": "v2-newcov-comparison/1", "rules_sha256": N.RULES_SHA256, "mine_sha256": a.expect_mine_sha256, "theirs": t, "compared": len(worst),
                   "largest_over_limit": max((v for v in worst.values() if np.isfinite(v)), default=0.0), "over_a_limit": over, "agree": not over}, fh, indent=1, allow_nan=False)
    print(f"{len(worst)} arrays compared, {len(over)} over a limit: {'pass' if not over else 'FAIL'}")
    for k in list(over)[:20]:
        print("over:", k)
    return 3 if over else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)
    s = {k: sub.add_parser(k, allow_abbrev=False) for k in ("members", "make", "compare")}
    for k in ("members", "make"):
        for n in ("inputs", "places", "new"):
            s[k].add_argument(f"--{n}", type=Path, required=True)
            s[k].add_argument(f"--expect-{n}-sha256", required=True)
    for n in ("mine", "theirs"):
        s["compare"].add_argument(f"--{n}", type=Path, required=True)
        s["compare"].add_argument(f"--expect-{n}-sha256", required=True)
    for k in ("make", "compare"):
        s[k].add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    os.umask(0o077)
    try:
        if a.step == "members":
            print(json.dumps(load(a)[2], indent=1))
            return 0
        return make(a) if a.step == "make" else compare(a)
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
