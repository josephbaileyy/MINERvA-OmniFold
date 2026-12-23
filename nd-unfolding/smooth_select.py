#!/usr/bin/env python3
"""Fix-study M2b: select a smooth candidate's setting from its development runs (FSD §6.2, Amendment 2, LR Q1-Q12).

    smooth_select.py k1           QUEUE --products DIR --sums H --out DIR
    smooth_select.py k23          QUEUE --products DIR --k1-pass P:H --repo ABS --k23-products DIR --k23-sums H --out DIR
    smooth_select.py probes-queue QUEUE --selection P:H --out DIR
    smooth_select.py probes       QUEUE --products DIR --selection P:H --probe-products DIR --probe-sums H --out DIR
    QUEUE: --prep P:H --npz P --bkg P --root R [--account A] [--config-dir ABS], as given to smooth_dev.py queue

The queue is rebuilt from QUEUE, so every product is matched with its own row. Before a number is computed, each product
must hash as the pinned SHA256SUMS says (each file is read once, and what was hashed is what is used) and its metadata must name the row's seed, truth, inputs, settings, configuration
and the programs of this checkout. Anything else, any missing product and any number that is not finite: refuse, write nothing.

- k1: a setting passes if s5e amendment 3's C3 holds (s5e_analyze_candidate.c3), with B0's s5n sigma in the pull for
  every setting (Amendment 2 §5). A setting with a fit that refused at max_iter is ineligible (LR Q7). Writes table.json and
  either pass.json, which smooth_dev.py queue --after-k1 reads, or selection.json with "STOP" if no setting passes.
  B0 decides nothing here. If five numbers of its K1 differ from s5e's receipt by more than B0_RTOL, today's B0 is not the
  old one: pass.json then asks for B0 on the K2 and K3 seeds, and those runs replace the committed reference (tier3, 2026-12-23).
- k23: repeats k1, then K2 and K3 pass if median and maximum |mean relative residual| over the 42 EW cells are each at
  most 1.10 x B0's. Eligible = K1, K2 and K3. No ranking among eligible settings (LR Q6): the first in smooth_dev.ORDER is
  selected (D3), or "STOP". Writes table.json and selection.json.
- probes-queue, probes: K4 (seed 43, two row permutations) and K5 (100 bootstraps) of the selected setting (LR Q3).
  They are reported beside the selection and change nothing (Amendment 2 §5).

Each table has two notes (director, 2026-12-23): no iteration counts, and 20 pseudo-experiments per setting against B0's 60 in K2 and K3.
What the hashes can't show: that a product or a refusal record came from a run at all. The table names each refused row's Slurm
job; the person who reads the selection compares them with sacct. A pass.json that was edited is found by k23, which computes K1 again.
MEASURES: development statistics on pseudo-data. CANNOT AUTHORIZE: a counted run, or adoption.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
import zlib
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile

import numpy as np

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))
import s5c_coverage  # noqa: E402
import s5c_pseudo  # noqa: E402
import s5e_analyze_candidate as ac  # noqa: E402
import smooth_dev as sd  # noqa: E402

STATE = _ND.parent / "docs/orchestration/state"
PINS = {"amendment": ("s5e/contract-amendment-3-candidate-R-and-assessment.json",
                      "f6d3791c78154e315f33e42203dcdbedc342335a77a8bbb52ff2c5df42cbe115"),
        "contract": ("s5c/contract.json", "d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93"),
        "b0": ("s5e/cand/dev_receipt.json", "e363f2184592fe90148e8e81e8ea52380a0f329e2b2a755f2ef165ef23194900"),
        "sigma": ("s5n/stage1/dev_receipt.json", sd.SIGMA_SHA256)}
B0_RTOL = 1e-6
B0_COMPARED = ("max_abs_t", "ew_median_abs_pct", "ew_max_abs_pct", "all_max_abs_pct")  # and the count n_abs_t_gt_3.6
K4 = (("base", []), ("seed43", ["--estimator-seed", "43"]), ("perm1", ["--permute-seed", "1"]), ("perm2", ["--permute-seed", "2"]))
SCHEMA = "smooth-select/1"
NOTES = ("The fits do not return their number of iterations, so it is not reported.",
         "In K2 and K3 a setting has 20 pseudo-experiments and B0's committed reference has 60. The setting's numbers carry more noise, so the "
         "rule is stricter for the settings. No limit changes for that reason after a result. If B0 was run again, it has the same 20.")


def frozen() -> dict:
    """The committed thresholds, functionals, B0 reference and sigma, each at its pinned sha256."""
    doc = {}
    for key, (rel, want) in PINS.items():
        raw = (STATE / rel).read_bytes()
        if hashlib.sha256(raw).hexdigest() != want:
            raise sd.DevRefusal(f"{rel} does not hash to the pinned {want}")
        doc[key] = json.loads(raw)
    U, names = s5c_coverage.reported_functionals(doc["contract"])
    if names != doc["sigma"]["functional_names"] or names != doc["b0"]["functional_names"]:
        raise sd.DevRefusal("the functionals differ from those of B0's sigma or reference")
    return {"U": U, "names": names, "crit": doc["amendment"]["criteria"], "sigma": np.array(doc["sigma"]["sigma"], float),
            "b0": doc["b0"], "code": sd.code_sha256(), "tools": {p.name: sd.sha256_path(p) for p in (  # hashed once: checked against, and reported
                Path(__file__).resolve(), Path(sd.__file__), Path(ac.__file__), Path(s5c_coverage.__file__))}}


def finite(what: str, *arrays) -> None:
    if not all(np.isfinite(np.asarray(a, float)).all() for a in arrays):
        raise sd.DevRefusal(f"{what}: a number is not finite")


def check_product(raw: bytes, row: list, prep: dict, code: dict, n_cells: int) -> dict:
    """The product is this row's own, from pseudo-data, at the pinned configuration and code. Returns its metadata."""
    args = dict(zip(row[row.index("--") + 1::2], row[row.index("--") + 2::2]))
    seed = int(args["--pseudo-seed"])
    want = {"schema": "s5n-unfold/1", "bkg_mode": "negweight-refined", "config": "deterministic", "threads": sd.THREADS, "iters": 5,
            "estimator_seed": int(args.get("--estimator-seed", 42)), "input_npz_sha256": prep["npz_sha256"],
            "bkg_dump_sha256": prep["bkg_sha256"], "truth": args["--truth"], "amplitude": float(args["--amplitude"]),
            "eavail_ratio_sha256": sd.EAVAIL_SHA256 if "--eavail-ratio" in args else None, "no_background": False,
            "prior_matches_truth": False, "permute_seed": int(args["--permute-seed"]) if "--permute-seed" in args else None,
            "pseudo_seed": seed, "split_key": s5c_pseudo.split_key_for(seed), "data": None,
            "bootstrap_seed": int(args["--bootstrap-seeds"].split(":")[0]) if "--bootstrap-seeds" in args else None}
    smooth = row[2] == "smooth_candidate.py"
    names = code if smooth else {k: v for k, v in code.items() if k not in ("smooth_candidate.py", "srff_refine.py")}
    identity = None
    if smooth:
        import smooth_candidate as sc

        config = Path(row[row.index("--config") + 1].rpartition(":")[0]).name
        D, c = next(g for g in sd.GRID if f"c2_{sd.name(*g)}.json" == config)
        want_code = {**names, "candidate": sd.CANDIDATE, "candidate_refine_override": {}, "config_sha256": prep["manifests"][config]}
        params = {"D": D, "c": c, "seed": sd.SEED, "tol": sd.TOL, "max_iter": sd.MAX_ITER, "threads": sd.THREADS, "lam": c * sc.N_ROWS}
        identity = {"candidate": sd.CANDIDATE, "module": "srff_refine.py", "module_sha256": code["srff_refine.py"],
                    "config_sha256": prep["manifests"][config], "seed": sd.SEED, "threads": sd.THREADS, "D": D,
                    "lam": params["lam"], "n_rows_pinned": sc.N_ROWS, "overlap_k": 2048, "overlap_seed": 20261221}
    else:
        want_code = {**names, "candidate": "B0", "candidate_refine_override": {}}
    try:
        with np.load(io.BytesIO(raw), allow_pickle=False) as z:
            meta, xsec, xtrue, shape = json.loads(str(z["meta"])), z["xsec_flat"], z["xtrue_flat"], z["shape"]
        ref = meta["refinement"]
        bad = [k for k, v in want.items() if meta.get(k) != v or type(meta.get(k)) is not type(v)]
        bad += ["code_sha256"] if meta["code_sha256"] != want_code else []
        bad += ["shape"] if not (xsec.shape == xtrue.shape == (n_cells,) and shape.dtype.kind == "i" and int(shape.prod()) == n_cells) else []
        bad += ["number type"] if not xsec.dtype == xtrue.dtype == np.float64 else []
        bad += ["refinement"] if ref["ran"] is not True or not isinstance(meta["experiment"], dict) else []
        if smooth:
            bad += [f"identity {k}" for k, v in identity.items() if ref["identity"].get(k) != v]
            bad += ["classifier_params"] if ref["classifier_params"] != params else []
            bad += ["overlap_path"] if ref["identity"].get("overlap_path") not in ("full", "subsample") else []
        else:
            bad += ["identity"] if "identity" in ref else []
    except (OSError, ValueError, KeyError, TypeError, AttributeError, EOFError, RecursionError, NotImplementedError, BadZipFile, zlib.error) as exc:
        raise sd.DevRefusal(f"{row[0]}: this row's file is not a readable product") from exc
    if bad:
        raise sd.DevRefusal(f"{row[0]}: the product differs from its row in {', '.join(bad)}")
    finite(row[0], xsec, xtrue)
    return {**meta, "xtrue_sha256": hashlib.sha256(xtrue.tobytes()).hexdigest(), "xsec_sha256": hashlib.sha256(xsec.tobytes()).hexdigest()}


def checked(files: dict, rows: list, prep: dict, fz: dict) -> dict:
    """{row id: metadata}; rows with one truth and one seed must be one experiment, whatever refines it, and rows of one setting that differ in
    their seed or bootstrap must not hold the same numbers (K4 may: a permutation could change nothing)."""
    code = fz["code"]
    metas = {row[0]: check_product(files[row[0]], row, prep, code, fz["U"].shape[1]) for row in rows if row[0] in files}
    first, numbers = {}, {}
    for row_id, m in metas.items():
        same = (m["xtrue_sha256"], m["experiment"])
        if first.setdefault((m["truth"], m["amplitude"], m["pseudo_seed"]), same) != same:  # a bootstrap keeps its experiment's truth
            raise sd.DevRefusal(f"{row_id}: another product of the same seed holds a different experiment")
        cell = row_id.rpartition("_")[0]
        if not cell.endswith("_k4") and numbers.setdefault((cell, m["xsec_sha256"]), row_id) != row_id:
            raise sd.DevRefusal(f"{row_id} holds the same numbers as {numbers[cell, m['xsec_sha256']]}")
    return metas


def rows_of(queue: dict) -> list:
    return [line.split("\t") for line in queue["queue.tsv"].decode("utf-8").splitlines()]


def point(what: str, files: list, fz: dict, sigma) -> dict:
    with np.errstate(all="ignore"):
        pt = ac.point([io.BytesIO(raw) for raw in files], fz["U"], sigma)
    if np.any(np.ptp(pt["rel"], axis=0) == 0):  # not se_rel == 0: equal numbers can leave a rounding error there
        raise sd.DevRefusal(f"{what}: a functional has no spread")
    finite(what, *(pt[k] for k in ("rel", "mean_rel", "se_rel", "t", "pull", "mean_pull", "pull_sd")), list(
        v for v in pt["summary"].values() if not isinstance(v, str)))
    return pt


def cell_files(cell: str, k: str, rows: list, files: dict) -> list:
    return [files[r[0]] for r in rows if r[0].startswith(f"{cell}_{k}_s")]


def b0_is_the_old_one(summary: dict, receipt: dict) -> bool:
    old = receipt["K1"]["B0_same_seeds"]
    return summary["n_abs_t_gt_3.6"] == old["n_abs_t_gt_3.6"] and all(
        abs(summary[k] - old[k]) <= B0_RTOL * abs(old[k]) for k in B0_COMPARED)


def not_worse(summary: dict, ref: dict, tol: float) -> bool:
    return all(summary[n] <= (1 + tol) * ref[n] for n in ("ew_median_abs_pct", "ew_max_abs_pct"))


def do_k1(q, products: Path, sums: str, fz: dict) -> tuple[dict, dict]:
    """The K1 table and the pass record."""
    queue = q["build"](q["account"])
    rows = rows_of(queue)
    files, refused = sd.k1_products_check(products, sums, queue["queue.tsv"], q["root"])
    metas = checked(files, rows, q["prep"], fz)
    table = {}
    for cell in (*sd.NAMES, "B0"):
        lost = sorted(r for r in refused if r.startswith(f"{cell}_k1_"))
        entry = {"K1": "fit refused at max_iter" if lost else None, "refused_rows": lost}
        if not lost:
            pt = point(f"{cell} K1", cell_files(cell, "k1", rows, files), fz, fz["sigma"])
            crit = ac.c3(pt, fz["crit"]["C3"])
            entry.update(K1="pass" if crit["pass"] else "fail", K1_criterion=crit, K1_summary=pt["summary"],
                         K1_per_functional=pt["per_functional"])
        if cell != "B0":
            entry["overlap_paths"] = Counter(m["refinement"]["identity"]["overlap_path"] for r, m in metas.items()
                                             if r.startswith(f"{cell}_k1_"))
        table[cell] = entry
    old = b0_is_the_old_one(table["B0"]["K1_summary"], fz["b0"])
    record = {"account": q["account"], "b0_reference": "committed" if old else "rerun", "k1_products_sha256sums": sums,
              "k1_sha256sums": hashlib.sha256(queue["SHA256SUMS"]).hexdigest(), "prep_sha256": q["prep_sha"], "refused": refused,
              "pass": [nm for nm in sd.NAMES if table[nm]["K1"] == "pass"]}
    return table, record


def selection(q, table: dict, chosen, stage: str, record: dict, doc: dict) -> dict:
    """The decision, bound to the K1 products and to the table.json (doc) it was made from."""
    config = None if chosen is None else f"c2_{chosen}.json"
    return {"schema": SCHEMA, "candidate": sd.CANDIDATE, "verdict": "STOP" if chosen is None else "SELECTED", "decided_at": stage,
            "selected": chosen, "config": config, "config_sha256": config and q["prep"]["manifests"][config],
            "prep_sha256": q["prep_sha"], "account": q["account"], "k1_products_sha256sums": record["k1_products_sha256sums"],
            "table_sha256": hashlib.sha256(sd.dump(doc)).hexdigest(), "eligible": [nm for nm in sd.ORDER if table[nm].get("eligible")]}


def table_doc(stage: str, table: dict, record: dict, fz: dict) -> dict:
    return {"schema": SCHEMA, "candidate": sd.CANDIDATE, "stage": stage, "criteria": {k: fz["crit"][k] for k in (
                "C3", "departure_not_worse_relative")}, "sigma_sha256": sd.SIGMA_SHA256, "functional_names": fz["names"],
            "code_sha256": {**fz["code"], **fz["tools"]},
            "pass_record": record, "notes": NOTES, "settings": table}


def k1(q, a, fz) -> dict:
    table, record = do_k1(q, a.products, a.sums, fz)
    files = {"table.json": table_doc("K1", table, record, fz)}
    if record["pass"]:
        files["pass.json"] = record
    else:
        files["selection.json"] = selection(q, table, None, "K1", record, files["table.json"])
    return files


def k23(q, a, fz) -> dict:
    sd.eavail_check()
    sha, record = sd.k1_pass_list(a.k1_pass, q["prep_sha"], q["build"], a.products, q["root"])
    table, again = do_k1(q, a.products, record["k1_products_sha256sums"], fz)
    if again != record:
        raise sd.DevRefusal("the K1 pass record is not what these K1 products give")
    queue = q["build"](record["account"], sha, record)
    rows = rows_of(queue)
    files, refused = sd.k1_products_check(a.k23_products, a.k23_sums, queue["queue.tsv"], q["root"], "K2/K3")
    metas = checked(files, rows, q["prep"], fz)
    tol = fz["crit"]["departure_not_worse_relative"]
    ref = {"k2": fz["b0"]["B0_reference_s5n"]["eavail"], "k3": fz["b0"]["B0_reference_s5n"]["q3"]}
    if record["b0_reference"] == "rerun":
        ref = {k: point(f"B0 {k}", cell_files("B0", k, rows, files), fz, fz["sigma"])["summary"] for k in ref}
    ref = {k: {n: v[n] for n in ("n", "ew_median_abs_pct", "ew_max_abs_pct")} for k, v in ref.items()}
    table["B0"].update(reference=record["b0_reference"], K2_reference=ref["k2"], K3_reference=ref["k3"])
    for cell in sd.NAMES:
        entry = table[cell]
        entry["eligible"] = cell in record["pass"]
        for k in ("k2", "k3"):
            K = k.upper()
            lost = sorted(r for r in refused if r.startswith(f"{cell}_{k}_"))
            if cell not in record["pass"]:
                entry[K] = "not run: K1 did not pass"
            elif lost:
                entry[K], entry["refused_rows"], entry["eligible"] = "fit refused at max_iter", entry["refused_rows"] + lost, False
            else:
                pt = point(f"{cell} {K}", cell_files(cell, k, rows, files), fz, fz["sigma"])
                ok = not_worse(pt["summary"], ref[k], tol)
                entry.update({K: "pass" if ok else "fail", f"{K}_summary": pt["summary"], f"{K}_per_functional": pt["per_functional"]})
                entry["eligible"] &= ok
        entry["overlap_paths"] += Counter(m["refinement"]["identity"]["overlap_path"] for r, m in metas.items()
                                          if r.startswith((f"{cell}_k2_", f"{cell}_k3_")))
    chosen = next((nm for nm in sd.ORDER if table[nm]["eligible"]), None)
    doc = {**table_doc("K2K3", table, record, fz), "k23_record": {
        "products_sha256sums": a.k23_sums, "sha256sums": hashlib.sha256(queue["SHA256SUMS"]).hexdigest(), "refused": refused}}
    return {"table.json": doc, "selection.json": selection(q, table, chosen, "K2K3", record, doc)}


def selected(q, spec: str) -> tuple[str, str, str]:
    """The selected setting, the sha256 of the K1 products' list it was selected from, and the selection's own."""
    path, sha, raw = sd.pinned(spec)
    doc = sd.parsed(path, raw)
    nm = doc.get("selected") if isinstance(doc, dict) else None
    free = {k: doc.get(k) for k in ("eligible", "table_sha256", "k1_products_sha256sums")} if nm else {}
    if nm not in sd.NAMES or doc != {**selection(q, {n: {} for n in sd.NAMES}, nm, "K2K3", free, {}), **free} \
            or not isinstance(free["eligible"], list) or free["eligible"][:1] != [nm] or free["eligible"] != [n for n in sd.ORDER if n in free["eligible"]]:
        raise sd.DevRefusal(f"{path} selects no setting of this prep and account")
    return nm, doc["k1_products_sha256sums"], sha


def probe_queue(q, nm: str, selection_sha: str) -> dict:
    k1_row = next(r for r in rows_of(q["build"](q["account"])) if r[0] == f"{nm}_k1_s{sd.K1[3][0]}")
    base = k1_row[1:k1_row.index("--out")]
    rows = [[f"{nm}_k4_{p}", *base, *extra, "--out", f"{q['root']}/dev/{nm}/k4/{p}.npz"] for p, extra in K4]
    rows += [[f"{nm}_k5_b{b}", *base, "--bootstrap-seeds", f"{b}:{b}", "--out", f"{q['root']}/dev/{nm}/k5/b{b}"] for b in range(1, 101)]
    files = {"queue.json": sd.dump({"schema": sd.QUEUE_SCHEMA, "account": q["account"], "rows": len(rows), "stage": "K4K5",
                                    "prep_sha256": q["prep_sha"], "selected": nm, "selection_sha256": selection_sha}),
             "queue.tsv": "".join("\t".join(r) + "\n" for r in rows).encode("utf-8")}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in files.items()).encode("utf-8")
    return files


def probes(q, a, fz) -> dict:
    nm, k1_sums, selection_sha = selected(q, a.selection)
    k1_queue = q["build"](q["account"])
    k1_rows = rows_of(k1_queue)
    k1_files, refused = sd.k1_products_check(a.products, k1_sums, k1_queue["queue.tsv"], q["root"])
    if any(r.startswith(f"{nm}_k1_") for r in refused):
        raise sd.DevRefusal("the selected setting has a refused K1 row")
    queue = probe_queue(q, nm, selection_sha)
    rows = rows_of(queue)
    files, _ = sd.k1_products_check(a.probe_products, a.probe_sums, queue["queue.tsv"], q["root"], "K4/K5")
    if len(files) != len(rows):
        raise sd.DevRefusal("K4 and K5 need every product; a refused fit goes to the director")
    checked({**k1_files, **files}, [r for r in k1_rows if r[0].startswith(f"{nm}_k1_")] + rows, q["prep"], fz)
    f = {r[0]: ac.load_fn(io.BytesIO(files[r[0]]), fz["U"])["f"] for r in rows}
    reps = np.array([f[f"{nm}_k5_b{b}"] for b in range(1, 101)])
    sigma = reps.std(0, ddof=1)
    if np.any(np.ptp(reps, axis=0) == 0):
        raise sd.DevRefusal("K5: a sigma is 0")
    finite("K4 and K5", sigma, *f.values())
    base = f[f"{nm}_k4_base"]
    moved = {p: float(np.max(np.abs(f[f"{nm}_k4_{p}"] - base) / sigma)) for p, _ in K4[1:]}
    k1_of = cell_files(nm, "k1", k1_rows, k1_files)
    raw = [np.load(io.BytesIO(p), allow_pickle=False)["xsec_flat"] for p in (files[f"{nm}_k4_base"], k1_of[0])]
    over_b0 = float(np.median((sigma / fz["sigma"])[:ac.N_EW]))
    finite("K4 and K5, divided", *moved.values(), over_b0)
    pt = point(f"{nm} K1 with its own sigma", k1_of, fz, sigma)
    return {"probes.json": {
        "schema": SCHEMA, "candidate": sd.CANDIDATE, "selected": nm, "selection_sha256": selection_sha, "gating": False, "k1_products_sha256sums": k1_sums,
        "probe_products_sha256sums": a.probe_sums, "K4": {"max_abs_over_own_sigma": moved, "limit": fz["crit"]["seed_movement_max_sigma"],
            "within_limit": all(v <= fz["crit"]["seed_movement_max_sigma"] for v in moved.values()),
            "base_equals_k1_product_bit_for_bit": raw[0].tobytes() == raw[1].tobytes()},
        "K5": {"replicas": len(reps), "sigma": sigma.tolist(), "own_over_b0_sigma_EW_median": over_b0,
               "K1_criterion_with_own_sigma": ac.c3(pt, fz["crit"]["C3"]), "K1_summary_with_own_sigma": pt["summary"]}}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    extra = {"k1": ("--products", "--sums"), "k23": ("--products", "--k1-pass", "--repo", "--k23-products", "--k23-sums"),
             "probes-queue": ("--selection",), "probes": ("--products", "--selection", "--probe-products", "--probe-sums")}
    for cmd, flags in extra.items():
        p = sub.add_parser(cmd)
        for flag in ("--prep", "--npz", "--bkg", "--root", *flags):
            p.add_argument(flag, required=True, type=Path if flag.endswith("products") else str)
        p.add_argument("--account", default=sd.ACCOUNTS[0], choices=sd.ACCOUNTS)
        p.add_argument("--config-dir", default=None)
        p.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    try:
        prep_path, prep_sha, prep = sd.load_prep(a.prep)
        q = {"prep": prep, "prep_sha": prep_sha, "root": a.root, "account": a.account,
             "build": lambda account, after=None, table=None: sd.build_queue(
                 prep_path, prep_sha, prep, a.npz, a.bkg, a.root, account, after, table, getattr(a, "repo", None), a.config_dir)}
        if a.cmd == "probes-queue":
            nm, _, selection_sha = selected(q, a.selection)
            files = probe_queue(q, nm, selection_sha)
        else:
            files = {n: sd.dump(doc) for n, doc in {"k1": k1, "k23": k23, "probes": probes}[a.cmd](q, a, frozen()).items()}
        sd.fresh_dir(a.out)
    except sd.DevRefusal as exc:
        print(f"smooth_select: refusing: {exc}", file=sys.stderr)
        return 2
    for n, data in files.items():
        (a.out / n).write_bytes(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {a.out / n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
