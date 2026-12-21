#!/usr/bin/env python3
"""Fix-study M2a: the C2 (S-RFF) development prep and queue (integration plan M2, LR rulings Q1-Q12 of 2026-12-21).

    smooth_dev.py manifests --npz P --bkg P --expect-npz-sha256 H --expect-bkg-sha256 H --sigma P:H --names P:H --out DIR
    smooth_dev.py queue --prep P:H --npz P --bkg P --root R --out DIR [--after-k1 P:H]

``manifests`` is the prep step (its own NERSC GO). From the background dump in the nominal window it takes the template rows
(smooth_candidate.template_rows; n_rows is M1's pinned simulation-side N_ROWS, SMOOTH-CONSTANTS-1221: no data
count or value is kept, logged or written), writes the nine §6.2 grid manifests and prep.json. The
manifests are committed before the development GO's driver sha is sent (LR Q1).

``queue`` writes the development queue in fs4_t0_queue's row form (id, "1", script, argv...; one unfold per row).
Without --after-k1 it is K1: the 9 C2 configurations x 700000-700019, then B0 on the same seeds once, shared by all
configurations (PLAN §2; LR Q12: s5e's committed k1_B0 products would be reused only if FSD §4.2's checks pass, and
no committed SHA256SUMS of that family exists, so its first condition fails and B0 is rerun). With --after-k1 it is
K2 and K3 for the configurations the committed K1 table lists as passing (PLAN §2's execution clause, LR Q4).

Pinned choices:
- SEED 1042 for every configuration (LR Q2/Q9): 42 + 1000 keeps it apart from the estimator seed 42 and from
  REFINE_SEED_OFFSET 3. draw_frequencies draws freq first, row-major, so one seed nests the frequencies: D = 64's rows
  are the first 64 of D = 128's. The phases differ by D.
- TOL 1e-10, MAX_ITER 3000 (LR Q7). A fit refusing at max_iter is a failed row, never retried.
- THREADS 32, the T0/FD-STAB rows' --threads, because §6.2's selected manifest is frozen for G3/G4 and must pair
  with T0's rows (LR Q8). The driver exports OMP/OPENBLAS/MKL_NUM_THREADS = 32.
- The sigma for K1's C3 pull arm is B0's s5n 200-replica sigma (LR Q10; Amendment 2): --sigma is
  docs/orchestration/state/s5n/stage1/dev_receipt.json (key "sigma", 153 absolute entries, sigma_replicas 200), pinned
  to SIGMA_SHA256. prep refuses unless its functional_names equal s5e's 153 names in order, read from --names =
  docs/orchestration/state/s5e/cand/assess_receipt.json pinned to NAMES_SHA256. prep.json records both.
- The Slurm account is an input (--account, recorded in queue.json): default m3246_g, the smooth arm running in
  CPU mode on GPU nodes (Amendment 2 §2/§6); m5425 is the fallback (LR Q11 correction, ACCOUNT-ROUTING-1221).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

_ND = Path(__file__).resolve().parent
if str(_ND) not in sys.path:
    sys.path.insert(0, str(_ND))

GRID = tuple((D, c) for D in (64, 128, 256) for c in (1e-4, 1e-3, 1e-2))
SEED = 1042
TOL = 1e-10
MAX_ITER = 3000
THREADS = 32
ACCOUNTS = ("m3246_g", "m5425")  # default first, then the fallback
EAVAIL_RATIO = "docs/orchestration/state/s5n/eavail-ratio-gibuu-over-genie.json"
K1 = ("nominal", 0.0, None, range(700000, 700020))
K2 = ("eavail_shape", 1.0, EAVAIL_RATIO, range(701000, 701020))
K3 = ("q3_given_eavail_w", 0.3, None, range(702000, 702020))
B0_REUSE = {"result": "rerun", "reason": "no committed SHA256SUMS for s5e dev/k1_B0 (FSD §4.2 first condition)"}
SMOKE_CELLS = ("D64_c0.001", "D128_c0.001", "D256_c0.001", "B0")
SIGMA_SHA256 = "1ef4096c39e2cfb2ded7d7e70c649eebcea09fbd0b31dca97e7b9d16c9878526"  # s5n/stage1/dev_receipt.json
NAMES_SHA256 = "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"  # s5e/cand/assess_receipt.json
N_FUNCTIONALS = 153
SIGMA_REPLICAS = 200
PREP_SCHEMA = "smooth-dev-prep/1"
QUEUE_SCHEMA = "smooth-dev-queue/1"


class DevRefusal(ValueError):
    """The prep or queue inputs do not permit a pinned development step."""


def name(D: int, c: float) -> str:
    return f"D{D}_c{c:g}"


NAMES = tuple(name(D, c) for D, c in GRID)


def sha256_path(path) -> str:
    try:
        digest = hashlib.sha256()
        with Path(path).open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError as exc:
        raise DevRefusal(f"cannot hash {path}") from exc


def pinned(spec: str) -> tuple[Path, str]:
    path, sep, sha = spec.rpartition(":")
    if not (path and sep and len(sha) == 64):
        raise DevRefusal(f"{spec!r} is not PATH:SHA256")
    if sha256_path(path) != sha:
        raise DevRefusal(f"{path} does not hash to {sha}")
    return Path(path), sha


def fresh_dir(out: Path) -> None:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise DevRefusal(f"{out} exists and is not an empty directory")
    out.mkdir(parents=True, exist_ok=True)


def dump(doc) -> bytes:
    return (json.dumps(doc, sort_keys=True, indent=1) + "\n").encode("utf-8")


def sigma_source(sigma_spec: str, names_spec: str) -> dict:
    """Pin B0's s5n sigma and refuse unless its functional names are s5e's, in order."""
    found = {}
    for label, spec, want in (("sigma", sigma_spec, SIGMA_SHA256), ("names", names_spec, NAMES_SHA256)):
        path, sha = pinned(spec)
        if sha != want:
            raise DevRefusal(f"--{label} must be the file hashing to {want}, not {sha}")
        try:
            found[label] = (path, sha, json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as exc:
            raise DevRefusal(f"{path} is not readable JSON") from exc
    sigma_doc, names_doc = found["sigma"][2], found["names"][2]
    names = names_doc.get("functional_names") if isinstance(names_doc, dict) else None
    if not (isinstance(names, list) and len(names) == N_FUNCTIONALS and all(isinstance(n, str) for n in names)):
        raise DevRefusal(f"--names lacks {N_FUNCTIONALS} functional_names")
    if not isinstance(sigma_doc, dict) or sigma_doc.get("functional_names") != names:
        raise DevRefusal("--sigma functional_names differ from s5e's names (or their order)")
    sigma = sigma_doc.get("sigma")
    if not (isinstance(sigma, list) and len(sigma) == N_FUNCTIONALS
            and all(type(x) in (int, float) and math.isfinite(x) and x > 0 for x in sigma)):
        raise DevRefusal(f"--sigma key 'sigma' is not {N_FUNCTIONALS} finite positive numbers")
    replicas = sigma_doc.get("sigma_replicas")
    if type(replicas) is not int or replicas != SIGMA_REPLICAS:
        raise DevRefusal(f"--sigma sigma_replicas is {replicas!r}, not {SIGMA_REPLICAS}")
    return {"path": str(found["sigma"][0]), "sha256": found["sigma"][1], "key": "sigma", "n": N_FUNCTIONALS,
            "sigma_replicas": SIGMA_REPLICAS, "names_path": str(found["names"][0]), "names_sha256": found["names"][1]}


def manifests(npz: Path, bkg: Path, npz_sha: str, bkg_sha: str, sigma_spec: str, names_spec: str, out: Path) -> dict:
    for path, want in ((npz, npz_sha), (bkg, bkg_sha)):
        if sha256_path(path) != want:
            raise DevRefusal(f"{path} does not hash to {want}")
    sigma = sigma_source(sigma_spec, names_spec)
    fresh_dir(out)
    import numpy as np
    import s5n_pseudo
    import smooth_candidate

    edges = s5n_pseudo.s5c_unfold.load_inputs(npz)["edges"]  # only the window edges; no data value is kept
    with np.load(bkg, allow_pickle=True) as archive:
        try:
            dump_ = {key: archive[key] for key in ("bkg_reco", "bkg_w", "bkg_nd")}
        except KeyError as exc:
            raise DevRefusal(f"{bkg} lacks {exc.args[0]}") from exc
    # SMOOTH-CONSTANTS-1221: the template is build_data's background side taken from the dump directly (no observed
    # rows); n_rows is M1's pinned simulation-side N_ROWS, never a data count.
    # Director's binding (2026-12-21): no C2 manifest is built before M1 v3.3, which makes N_ROWS_SOURCE one line.
    if "\n" in getattr(smooth_candidate, "N_ROWS_SOURCE", "\n"):
        raise DevRefusal("smooth_candidate predates M1 v3.3 (multi-line N_ROWS_SOURCE); no manifest is built")
    window = s5n_pseudo.fid_mask(dump_["bkg_reco"], edges)
    template_feat, n_rows = smooth_candidate.template_rows(
        {"tmpl": dump_["bkg_reco"][window], "tmpl_w": np.asarray(dump_["bkg_w"], float)[window]})
    if n_rows != smooth_candidate.N_ROWS:
        raise DevRefusal(f"n_rows {n_rows} is not M1's pinned N_ROWS {smooth_candidate.N_ROWS}")
    template = np.ascontiguousarray(template_feat, dtype=np.float64)
    files = {}
    for (D, c), nm in zip(GRID, NAMES):
        doc = smooth_candidate.build_c2_manifest(template, n_rows, D, c, SEED, TOL, MAX_ITER, THREADS)
        path = out / f"c2_{nm}.json"
        smooth_candidate.write_manifest(doc, path)
        files[path.name] = sha256_path(path)
    prep = {"schema": PREP_SCHEMA, "npz_sha256": npz_sha, "bkg_sha256": bkg_sha, "n_rows": int(n_rows),
            "template_rows": int(template.shape[0]), "template_sha256": hashlib.sha256(template.tobytes()).hexdigest(),
            "seed": SEED, "tol": TOL, "max_iter": MAX_ITER, "threads": THREADS, "manifests": files,
            "sigma_source": sigma, "b0_k1_reuse": B0_REUSE}
    (out / "prep.json").write_bytes(dump(prep))
    return prep


def s5n_args(npz: str, bkg: str, prep: dict, truth: str, amplitude: float, ratio, seed: int, out: str) -> list:
    args = ["--npz", npz, "--bkg", bkg, "--expect-npz-sha256", prep["npz_sha256"], "--expect-bkg-sha256",
            prep["bkg_sha256"], "--bkg-mode", "negweight-refined", "--truth", truth, "--amplitude", f"{amplitude:g}"]
    if ratio is not None:
        args += ["--eavail-ratio", ratio]
    return args + ["--pseudo-seed", str(seed), "--threads", str(THREADS), "--out", out]


def rows_for(cell: str, k: str, spec, npz: str, bkg: str, prep: dict, root: str, head: list) -> list:
    truth, amplitude, ratio, seeds = spec
    rows = []
    for s in seeds:
        out = f"{root}/dev/{cell}/{k}/{truth}_a{amplitude:g}_s{s}.npz"
        rows.append([f"{cell}_{k}_s{s}", "1", *head, "--", *s5n_args(npz, bkg, prep, truth, amplitude, ratio, s, out)])
    return rows


def load_prep(spec: str) -> tuple[Path, str, dict]:
    path, sha = pinned(spec)
    try:
        prep = json.loads(path.read_bytes())
    except ValueError as exc:
        raise DevRefusal(f"{path} is not JSON") from exc
    if not isinstance(prep, dict) or prep.get("schema") != PREP_SCHEMA:
        raise DevRefusal(f"{path} is not a {PREP_SCHEMA} record")
    files = prep.get("manifests")
    if not isinstance(files, dict) or sorted(files) != sorted(f"c2_{nm}.json" for nm in NAMES):
        raise DevRefusal("prep.json must list exactly the nine grid manifests")
    for fname, want in files.items():
        if sha256_path(path.parent / fname) != want:
            raise DevRefusal(f"manifest {fname} does not hash to prep.json's {want}")
    if prep.get("threads") != THREADS or prep.get("seed") != SEED:
        raise DevRefusal("prep.json threads or seed differ from the pinned values")
    return path, sha, prep


def queue(prep_spec: str, npz: str, bkg: str, root: str, out: Path, after_k1, account: str = ACCOUNTS[0]) -> dict:
    if account not in ACCOUNTS:
        raise DevRefusal(f"account {account!r} is not one of {ACCOUNTS}")
    prep_path, prep_sha, prep = load_prep(prep_spec)
    head = lambda nm: ["smooth_candidate.py", "--candidate", "C2", "--config",  # noqa: E731
                       f"{prep_path.parent / f'c2_{nm}.json'}:{prep['manifests'][f'c2_{nm}.json']}"]
    rows, after_sha = [], None
    if after_k1 is None:
        for nm in NAMES:
            rows += rows_for(nm, "k1", K1, npz, bkg, prep, root, head(nm))
        rows += rows_for("B0", "k1", K1, npz, bkg, prep, root, ["s5e_candidate.py", "--candidate", "B0"])
    else:
        table_path, after_sha = pinned(after_k1)
        try:
            passing = json.loads(table_path.read_bytes()).get("pass")
        except (ValueError, AttributeError) as exc:
            raise DevRefusal(f"{table_path} is not a K1 pass record") from exc
        if not isinstance(passing, list) or not passing or len(set(passing)) != len(passing) \
                or any(nm not in NAMES for nm in passing):
            raise DevRefusal("the K1 pass list must be a nonempty list of distinct grid names")
        for nm in NAMES:
            if nm in passing:
                rows += rows_for(nm, "k2", K2, npz, bkg, prep, root, head(nm))
                rows += rows_for(nm, "k3", K3, npz, bkg, prep, root, head(nm))
    ids = [r[0] for r in rows]
    outs = [r[r.index("--out") + 1] for r in rows]
    if len(set(ids)) != len(ids) or len(set(outs)) != len(outs):
        raise DevRefusal("queue row ids or outputs are not unique")
    smoke = [] if after_k1 is not None else [next(r for r in rows if r[0].startswith(f"{c}_k1_")) for c in SMOKE_CELLS]
    fresh_dir(out)
    tsv = lambda rs: "".join("\t".join(r) + "\n" for r in rs).encode("utf-8")  # noqa: E731
    (out / "queue.tsv").write_bytes(tsv(rows))
    (out / "smoke.tsv").write_bytes(tsv(smoke))
    meta = {"schema": QUEUE_SCHEMA, "account": account, "rows": len(rows), "smoke_rows": len(smoke),
            "prep_sha256": prep_sha, "after_k1_sha256": after_sha, "stage": "K1" if after_k1 is None else "K2K3",
            "threads_env": {v: str(THREADS) for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
            "b0_k1_reuse": prep["b0_k1_reuse"] if after_k1 is None else None}
    (out / "queue.json").write_bytes(dump(meta))
    names = ("queue.json", "queue.tsv", "smoke.tsv")
    (out / "SHA256SUMS").write_bytes("".join(f"{sha256_path(out / n)}  {n}\n" for n in names).encode("utf-8"))
    return meta


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifests")
    for flag in ("--npz", "--bkg", "--out"):
        m.add_argument(flag, type=Path, required=True)
    for flag in ("--expect-npz-sha256", "--expect-bkg-sha256", "--sigma", "--names"):
        m.add_argument(flag, required=True)
    q = sub.add_parser("queue")
    for flag in ("--prep", "--npz", "--bkg", "--root"):
        q.add_argument(flag, required=True)
    q.add_argument("--out", type=Path, required=True)
    q.add_argument("--after-k1", default=None)
    q.add_argument("--account", default=ACCOUNTS[0])
    a = ap.parse_args(argv)
    try:
        if a.cmd == "manifests":
            doc = manifests(a.npz, a.bkg, a.expect_npz_sha256, a.expect_bkg_sha256, a.sigma, a.names, a.out)
        else:
            doc = queue(a.prep, a.npz, a.bkg, a.root, a.out, a.after_k1, a.account)
    except DevRefusal as exc:
        print(f"smooth_dev: refusing: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(doc, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
