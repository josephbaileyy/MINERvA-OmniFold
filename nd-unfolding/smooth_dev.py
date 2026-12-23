#!/usr/bin/env python3
"""Fix-study M2a: the C2 (S-RFF) development prep and queue (integration plan M2, LR rulings Q1-Q12 of 2026-12-21).

    smooth_dev.py manifests --npz P --bkg P --expect-npz-sha256 H --expect-bkg-sha256 H --sigma P:H --names P:H --out DIR
    smooth_dev.py queue --prep P:H --npz P --bkg P --root R --out DIR [--config-dir ABS] [--after-k1 P:H --k1-products DIR --repo ABS]
    smooth_dev.py run-row --queue P:H --row ID

``manifests`` is the prep step (its own NERSC GO, or here on ruling C2-GRID-LOCAL-1223). From the background dump in the nominal window it takes the template rows
(smooth_candidate.template_rows; n_rows is M1's pinned simulation-side N_ROWS, SMOOTH-CONSTANTS-1221: no data
count or value is kept, logged or written), writes the nine §6.2 grid manifests and prep.json. The
manifests' sha256s, the command and the input pins are committed before the development GO's driver sha is sent (LR Q1);
the files themselves stay in a private folder (director, 2026-12-23). --config-dir is where the jobs find them.

``queue`` writes the development queue in fs4_t0_queue's row form (id, "1", script, argv...; one unfold per row).
Without --after-k1 it is K1: the 9 C2 configurations x 700000-700019, then B0 on the same seeds once, shared by all
configurations (PLAN §2; LR Q12: s5e's committed k1_B0 products would be reused only if FSD §4.2's checks pass, and
no committed SHA256SUMS of that family exists, so its first condition fails and B0 is rerun). With --after-k1 it is
K2 and K3 for the configurations the committed K1 table lists as passing (PLAN §2's execution clause, LR Q4).
The table is bound to K1 products that exist (LR N1): --k1-products is the fetched copy of ROOT; its SHA256SUMS must
hash to the table's k1_products_sha256sums, list exactly this K1 queue's outputs (relative to ROOT), and match the
files on disk. --repo is the absolute checkout the jobs run from; K2 rows name the eavail ratio there (LR N2).
s5n_pseudo has no expect flag for the ratio, so each K2 product's meta eavail_ratio_sha256 must equal EAVAIL_SHA256
at readout; queue.json records that rule.

Pinned choices:
- SEED 1042 for every configuration (LR Q2/Q9): 42 + 1000 keeps it apart from the estimator seed 42 and from
  REFINE_SEED_OFFSET 3. draw_frequencies draws freq first, row-major, so one seed nests the frequencies: D = 64's rows
  are the first 64 of D = 128's. The phases differ by D.
- TOL 1e-10, MAX_ITER 3000 (LR Q7). A fit refusing at max_iter is a failed row, never retried. ``run-row`` runs one queue
  row and then writes OUT.refused.json beside the product's place: only for that refusal, with the exit code, the row, the
  queue and the code. K2/K3 accept such a record in place of a K1 product if its configuration did not pass. A product that
  is missing for any other reason stops the step (director, 2026-12-23).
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
import os
import re
import subprocess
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
EAVAIL_SHA256 = "45cc3e0abfe0dfae985113137e54b1d3f3961e86f4d29c454e08a0aa9f1f08a2"
K1 = ("nominal", 0.0, None, range(700000, 700020))
K2 = ("eavail_shape", 1.0, EAVAIL_RATIO, range(701000, 701020))
K3 = ("q3_given_eavail_w", 0.3, None, range(702000, 702020))
B0_REUSE = {"result": "rerun", "reason": "no committed SHA256SUMS for s5e dev/k1_B0 (FSD §4.2 first condition)"}
SMOKE_CELLS = ("D64_c0.001", "D128_c0.001", "D256_c0.001", "B0")
SIGMA_SHA256 = "1ef4096c39e2cfb2ded7d7e70c649eebcea09fbd0b31dca97e7b9d16c9878526"  # s5n/stage1/dev_receipt.json
NAMES_SHA256 = "84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c"  # s5e/cand/assess_receipt.json
N_FUNCTIONALS = 153
N_AXES = 5
SIGMA_REPLICAS = 200
PREP_SCHEMA = "smooth-dev-prep/1"
QUEUE_SCHEMA = "smooth-dev-queue/1"
CANDIDATE = "C2"
REFUSED_SCHEMA = "smooth-dev-refused/1"
ROW_OPTIONS = {"--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--bkg-mode", "--truth", "--amplitude", "--eavail-ratio",
               "--pseudo-seed", "--threads", "--out", "--estimator-seed", "--permute-seed", "--bootstrap-seeds"}  # all that s5n_args and probes give
MAX_ITER_REFUSAL = "L-BFGS-B reached max_iter"  # srff_refine's text; smooth_candidate passes it on
CODE_FILES = ("nd-unfolding/s5n_pseudo.py", "nd-unfolding/s5c_pseudo.py", "nd-unfolding/s5c_unfold.py",
              "nd-unfolding/omnifold_nn_core.py", "nd-unfolding/xsec_nd.py", "2d-unfolding/unfold_2d_omnifold_unbinned.py",
              "nd-unfolding/s5e_candidate.py", "nd-unfolding/s5e_deform.py", "nd-unfolding/smooth_candidate.py",
              "2d-unfolding/srff_refine.py")  # what a C2 product's code_sha256 names


class DevRefusal(ValueError):
    """The prep or queue inputs do not permit a pinned development step."""


def name(D: int, c: float) -> str:
    return f"D{D}_c{c:g}"


NAMES = tuple(name(D, c) for D, c in GRID)
ORDER = tuple(name(D, c) for D, c in sorted(GRID, key=lambda g: (g[0], -g[1])))  # D3: smaller D, then larger c


def sha256_path(path) -> str:
    try:
        digest = hashlib.sha256()
        with Path(path).open("rb") as stream:
            for block in iter(lambda: stream.read(1 << 20), b""):
                digest.update(block)
        return digest.hexdigest()
    except OSError as exc:
        raise DevRefusal(f"cannot hash {path}") from exc


def read(path) -> bytes:
    """A file's bytes. Whatever is hashed here is also what is used: nothing is opened a second time."""
    try:
        return Path(path).read_bytes()
    except OSError as exc:
        raise DevRefusal(f"cannot read {path}") from exc


def pinned(spec: str) -> tuple[Path, str, bytes]:
    path, sep, sha = spec.rpartition(":")
    if not (path and sep and len(sha) == 64):
        raise DevRefusal(f"{spec!r} is not PATH:SHA256")
    raw = read(path)
    if hashlib.sha256(raw).hexdigest() != sha:
        raise DevRefusal(f"{path} does not hash to {sha}")
    return Path(path), sha, raw


def parsed(path, raw: bytes):
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise DevRefusal(f"{path} is not JSON") from exc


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
        path, sha, raw = pinned(spec)
        if sha != want:
            raise DevRefusal(f"--{label} must be the file hashing to {want}, not {sha}")
        found[label] = (path, sha, parsed(path, raw))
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
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise DevRefusal(f"{out} exists and is not an empty directory")
    import numpy as np
    import s5n_pseudo
    import smooth_candidate

    def members(path, names) -> dict:
        """Only these members are read (C2-GRID-LOCAL-1223): not load_inputs, which also loads the observed rows."""
        with np.load(path, allow_pickle=False) as archive:
            try:
                return {key: archive[key] for key in names}
            except (KeyError, ValueError) as exc:
                raise DevRefusal(f"{path}: {exc}") from exc

    n_axes = members(npz, ("nedges",))["nedges"]
    if n_axes.shape != () or n_axes.dtype.kind not in "iu" or n_axes != N_AXES:
        raise DevRefusal(f"{npz}: nedges is not {N_AXES}")
    edges = [np.asarray(e, float) for e in members(npz, [f"edges_{i}" for i in range(N_AXES)]).values()]
    if not all(e.ndim == 1 and len(e) > 1 and np.all(np.diff(e) > 0) for e in edges):
        raise DevRefusal(f"{npz}: an axis has edges that do not rise")
    dump_ = members(bkg, ("bkg_reco", "bkg_w", "meta"))
    try:  # s5n_pseudo refuses this pair at run time; refuse it at prep (LR F8)
        dumped_against = json.loads(str(dump_.pop("meta")))["npz_sha256"]
    except (ValueError, KeyError, TypeError) as exc:
        raise DevRefusal(f"{bkg} meta has no npz_sha256") from exc
    if dumped_against != npz_sha:
        raise DevRefusal(f"{bkg} was dumped against npz {dumped_against}, not {npz_sha}")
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
    try:
        docs = [smooth_candidate.build_c2_manifest(template, n_rows, D, c, SEED, TOL, MAX_ITER, THREADS) for D, c in GRID]
    except smooth_candidate.SmoothRefusal as exc:
        raise DevRefusal(f"C2 manifest: {exc}") from exc
    fresh_dir(out)
    files = {}
    for doc, nm in zip(docs, NAMES):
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


PREP_KEYS = ("schema", "npz_sha256", "bkg_sha256", "n_rows", "template_rows", "template_sha256", "seed", "tol",
             "max_iter", "threads", "manifests", "sigma_source", "b0_k1_reuse")


def load_prep(spec: str) -> tuple[Path, str, dict]:
    """The pinned prep record, with every manifest opened and checked against its name and the pins (LR F2, F7)."""
    path, sha, raw = pinned(spec)
    prep = parsed(path, raw)
    if not isinstance(prep, dict) or prep.get("schema") != PREP_SCHEMA:
        raise DevRefusal(f"{path} is not a {PREP_SCHEMA} record")
    if sorted(prep) != sorted(PREP_KEYS):
        raise DevRefusal(f"prep.json keys differ from {sorted(PREP_KEYS)}")
    files = prep["manifests"]
    if not isinstance(files, dict) or sorted(files) != sorted(f"c2_{nm}.json" for nm in NAMES):
        raise DevRefusal("prep.json must list exactly the nine grid manifests")
    if (prep["threads"], prep["seed"], prep["tol"], prep["max_iter"]) != (THREADS, SEED, TOL, MAX_ITER):
        raise DevRefusal("prep.json threads, seed, tol or max_iter differ from the pinned values")
    for key in ("npz_sha256", "bkg_sha256"):
        if not (isinstance(prep[key], str) and len(prep[key]) == 64):
            raise DevRefusal(f"prep.json {key} is not a sha256")
    import smooth_candidate

    if prep["n_rows"] != smooth_candidate.N_ROWS:
        raise DevRefusal(f"prep.json n_rows is not M1's pinned N_ROWS {smooth_candidate.N_ROWS}")
    stats = set()
    for (D, c), nm in zip(GRID, NAMES):
        fname = f"c2_{nm}.json"
        try:
            doc = smooth_candidate.load_manifest(path.parent / fname, files[fname])
        except smooth_candidate.SmoothRefusal as exc:
            raise DevRefusal(f"manifest {fname}: {exc}") from exc
        want = {"D": D, "c": c, "seed": SEED, "tol": TOL, "max_iter": MAX_ITER, "threads": THREADS,
                "n_rows": smooth_candidate.N_ROWS}
        if {key: doc.get(key) for key in want} != want:
            raise DevRefusal(f"manifest {fname} does not hold its name's (D, c) and the pinned scalars")
        stats.add((doc.get("mean_sha256"), doc.get("sd_sha256")))
    if len(stats) != 1:
        raise DevRefusal("the nine manifests do not share one template mean and sd")
    return path, sha, prep


def eavail_check() -> str:
    """The K2 ratio file must be the pinned one (LR F4); rows name it by its repo path."""
    path = _ND.parent / EAVAIL_RATIO
    if sha256_path(path) != EAVAIL_SHA256:
        raise DevRefusal(f"{EAVAIL_RATIO} does not hash to the pinned {EAVAIL_SHA256}")
    return EAVAIL_SHA256


K1_TABLE_KEYS = ["account", "b0_reference", "k1_products_sha256sums", "k1_sha256sums", "pass", "prep_sha256", "refused"]
B0_REFERENCES = ("committed", "rerun")  # rerun: this K1's B0 is not s5n's, so B0 runs on the K2 and K3 seeds too


def code_sha256() -> dict:
    return {Path(rel).name: sha256_path(_ND.parent / rel) for rel in CODE_FILES}


def row_product(row: list) -> str:
    """The one product a queue row writes."""
    out = row[row.index("--out") + 1]
    return f"{out}/boot_b{row[row.index('--bootstrap-seeds') + 1].split(':')[0]}.npz" if "--bootstrap-seeds" in row else out


def said_max_iter(log: str) -> bool:
    """The last thing the program said is the fit's own refusal at max_iter; another refusal, or another error after it, says nothing
    about the configuration."""
    last = next((line for line in reversed(log.splitlines()) if line.strip()), "")
    return re.fullmatch(rf"(?:__main__\.)?SmoothRefusal: {re.escape(MAX_ITER_REFUSAL)}\s*", last) is not None


def refused_record(row: list, queue_sha: str, code: dict) -> dict:
    return {"schema": REFUSED_SCHEMA, "row": row, "queue_sha256": queue_sha, "exit_code": 1, "refusal": MAX_ITER_REFUSAL,
            "config_sha256": row[row.index("--config") + 1].rpartition(":")[2], "code_sha256": code}


def pseudo_only(row: list) -> bool:
    """The program's arguments are pairs of a known option, spelled out, and a value, with one pseudo-experiment seed; so never observed data."""
    if row.count("--") != 1:
        return False
    args = row[row.index("--") + 1:]
    names = args[::2]
    return len(args) % 2 == 0 and set(names) <= ROW_OPTIONS and len(set(names)) == len(names) \
        and {"--pseudo-seed", "--out"} <= set(names) and not any(v.startswith("-") for v in args[1::2])


def run_row(queue_spec: str, row_id: str) -> int:
    """Run one row of a pinned queue. If the fit refuses at max_iter, record that; its exit code is passed on."""
    path, queue_sha, raw = pinned(queue_spec)
    job = os.environ.get("SLURM_JOB_ID", "")
    if re.fullmatch(r"[0-9]+", job) is None:  # a refusal names its job, or the readout does not take it
        raise DevRefusal("run-row runs only in a Slurm job")
    if path.name != "queue.tsv":  # a refusal names its queue, and the readout knows only this one
        raise DevRefusal("run-row takes queue.tsv, also for the smoke's rows")
    rows = [row for row in (line.split("\t") for line in raw.decode("utf-8").splitlines()) if row[0] == row_id]
    if len(rows) != 1 or len(rows[0]) < 3 or rows[0][2] not in ("smooth_candidate.py", "s5e_candidate.py"):
        raise DevRefusal(f"{row_id!r} is not one runnable row of the queue")
    row = rows[0]
    if not pseudo_only(row):
        raise DevRefusal(f"{row_id} has an option that no development row has; observed data is refused")
    product = Path(row_product(row))
    record = Path(f"{product}.refused.json")
    if product.exists() or record.exists():
        raise DevRefusal(f"{row_id} already has a result; a row runs once")
    code = code_sha256()
    log = b""
    with subprocess.Popen([sys.executable, str(_ND / row[2]), *row[3:]], stderr=subprocess.PIPE) as child:
        for line in child.stderr:
            sys.stderr.buffer.write(line)
            sys.stderr.buffer.flush()
            log += line
    rc, log = child.returncode, log.decode("utf-8", "replace")
    if rc == 1 and said_max_iter(log) and row[2] == "smooth_candidate.py" and "--bootstrap-seeds" not in row and not product.exists() and code_sha256() == code:
        record.parent.mkdir(parents=True, exist_ok=True)
        part = Path(f"{record}.{job}-{os.getpid()}.part")  # not in full, or two at once: only a whole record gets the record's name
        part.write_bytes(dump({**refused_record(row, queue_sha, code), "slurm_job": job, "stderr": log}))
        part.rename(record)
    return rc if rc >= 0 else 128 - rc


def k1_products_check(products: Path, want_sha: str, k1_tsv: bytes, root: str, stage: str = "K1") -> tuple[dict, dict]:
    """LR N1: the fetched products are on disk, one per queue output, each hashing as their SHA256SUMS says. In place of a
    product there may be the row's own record that its fit refused at max_iter. Every file is read once, and the bytes that were hashed are the
    ones returned: {row id: the product's bytes} and {refused row id: its Slurm job and its record's sha256}."""
    sums = read(products / "SHA256SUMS")
    if hashlib.sha256(sums).hexdigest() != want_sha:
        raise DevRefusal(f"the {stage} products' SHA256SUMS does not hash to the pass record's k1_products_sha256sums" if stage == "K1"
                         else f"the {stage} products' SHA256SUMS does not hash to {want_sha}")
    rows = [line.split("\t") for line in k1_tsv.decode("utf-8").splitlines()]
    outs = [row_product(row) for row in rows]
    if not all(out.startswith(f"{root}/") for out in outs):
        raise DevRefusal(f"a {stage} output lies outside the root")
    if len(set(outs)) != len(outs):
        raise DevRefusal(f"two {stage} rows name one output")
    listed = {}
    for line in sums.decode("utf-8", "replace").splitlines():
        digest, sep, rel = line.partition("  ")
        if not sep or len(digest) != 64 or rel in listed or rel.startswith("/") or ".." in Path(rel).parts:
            raise DevRefusal(f"the {stage} products' SHA256SUMS has a bad line: {line!r}")
        listed[rel] = digest
    found, refused, used = {}, {}, set()
    for row, out in zip(rows, outs):
        rel = out[len(root) + 1:]
        here = [r for r in (rel, f"{rel}.refused.json") if r in listed]
        if len(here) != 1:
            raise DevRefusal(f"the {stage} products' SHA256SUMS does not list exactly this {stage} queue's outputs: {rel}")
        used.add(here[0])
        if here[0] == rel:
            if (products / f"{rel}.refused.json").exists():
                raise DevRefusal(f"{stage} row {row[0]} has a product and a refusal")
            found[row[0]] = rel
        else:
            if (products / rel).exists():
                raise DevRefusal(f"{stage} row {row[0]} has a product and a refusal")
            refused[row[0]] = row, here[0]
    if used != set(listed):
        raise DevRefusal(f"the {stage} products' SHA256SUMS does not list exactly this {stage} queue's outputs: {sorted(set(listed) - used)[0]}")
    raw = {}
    for rel, digest in listed.items():
        raw[rel] = read(products / rel)
        if hashlib.sha256(raw[rel]).hexdigest() != digest:
            raise DevRefusal(f"{stage} product {rel} does not hash as its SHA256SUMS says")
    for row_id, (row, rel) in refused.items():
        path = products / rel
        doc = parsed(path, raw[rel])
        job, log = (doc.pop("slurm_job", 0), doc.pop("stderr", 0)) if isinstance(doc, dict) else (0, 0)
        if not isinstance(log, str) or not said_max_iter(log) or row[2] != "smooth_candidate.py" or "--bootstrap-seeds" in row \
                or not isinstance(job, str) or re.fullmatch(r"[0-9]+", job) is None \
                or dump(doc) != dump(refused_record(row, hashlib.sha256(k1_tsv).hexdigest(), code_sha256())):  # as text: true is not 1
            raise DevRefusal(f"{path} is not this row's record of a max_iter refusal at this queue, configuration and code, from a Slurm job")
        refused[row_id] = {"sha256": listed[rel], "slurm_job": job}
    return {row_id: raw[rel] for row_id, rel in found.items()}, refused


def k1_pass_list(table_spec: str, prep_sha: str, build_k1, products: Path, root: str) -> tuple[str, dict]:
    """The K1 pass record, bound to this prep, to the exact K1 queue, and to its products on disk (LR F3, N1)."""
    table_path, table_sha, raw = pinned(table_spec)
    table = parsed(table_path, raw)
    if not isinstance(table, dict) or sorted(table) != K1_TABLE_KEYS:
        raise DevRefusal(f"{table_path} is not a K1 pass record ({', '.join(K1_TABLE_KEYS)})")
    passing = table["pass"]
    if not isinstance(passing, list) or not passing or not all(isinstance(nm, str) for nm in passing) \
            or len(set(passing)) != len(passing) or any(nm not in NAMES for nm in passing):
        raise DevRefusal("the K1 pass list must be a nonempty list of distinct grid names")
    if table["prep_sha256"] != prep_sha:
        raise DevRefusal("the K1 pass record names another prep")
    if table["account"] not in ACCOUNTS:
        raise DevRefusal(f"the K1 pass record's account is not one of {ACCOUNTS}")
    k1 = build_k1(table["account"])
    if table["k1_sha256sums"] != hashlib.sha256(k1["SHA256SUMS"]).hexdigest():
        raise DevRefusal("the K1 pass record's k1_sha256sums is not this K1 queue (same prep, inputs, root, account)")
    _, refused = k1_products_check(products, table["k1_products_sha256sums"], k1["queue.tsv"], root)
    if table["refused"] != refused:
        raise DevRefusal("the K1 pass record does not list exactly the refused rows")
    if table["b0_reference"] not in B0_REFERENCES:
        raise DevRefusal(f"the K1 pass record's b0_reference is not one of {B0_REFERENCES}")
    if any(row_id.startswith(f"{nm}_k1_") for row_id in refused for nm in passing):  # LR Q7
        raise DevRefusal("the K1 pass list names a configuration with a refused fit")
    return table_sha, table


def build_queue(prep_path: Path, prep_sha: str, prep: dict, npz: str, bkg: str, root: str, account: str,
                after_sha=None, table=None, repo=None, config_dir=None) -> dict:
    """Every output file's bytes, built in memory; nothing is written here."""
    head = lambda nm: ["smooth_candidate.py", "--candidate", "C2", "--config",  # noqa: E731
                       f"{Path(config_dir or prep_path.parent) / f'c2_{nm}.json'}:{prep['manifests'][f'c2_{nm}.json']}"]
    rows, passing = [], None if table is None else table["pass"]
    b0 = ["s5e_candidate.py", "--candidate", "B0"]
    if passing is None:
        for nm in NAMES:
            rows += rows_for(nm, "k1", K1, npz, bkg, prep, root, head(nm))
        rows += rows_for("B0", "k1", K1, npz, bkg, prep, root, b0)
    else:
        cells = [(nm, head(nm)) for nm in NAMES if nm in passing] + ([("B0", b0)] if table["b0_reference"] == "rerun" else [])
        for nm, h in cells:  # LR N2: the ratio by absolute path in the jobs' checkout
            rows += rows_for(nm, "k2", (*K2[:2], f"{repo}/{EAVAIL_RATIO}", K2[3]), npz, bkg, prep, root, h)
            rows += rows_for(nm, "k3", K3, npz, bkg, prep, root, h)
    ids = [r[0] for r in rows]
    outs = [r[r.index("--out") + 1] for r in rows]
    if len(set(ids)) != len(ids) or len(set(outs)) != len(outs):
        raise DevRefusal("queue row ids or outputs are not unique")
    smoke = [] if passing is not None else [next(r for r in rows if r[0].startswith(f"{c}_k1_")) for c in SMOKE_CELLS]
    tsv = lambda rs: "".join("\t".join(r) + "\n" for r in rs).encode("utf-8")  # noqa: E731
    meta = {"schema": QUEUE_SCHEMA, "account": account, "rows": len(rows), "smoke_rows": len(smoke),
            "prep_sha256": prep_sha, "after_k1_sha256": after_sha, "stage": "K1" if passing is None else "K2K3",
            "threads_env": {v: str(THREADS) for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")},
            "b0_k1_reuse": prep["b0_k1_reuse"] if passing is None else None,
            "k1_products_sha256sums": None if table is None else table["k1_products_sha256sums"],
            "eavail_ratio": None if passing is None else {
                "path": f"{repo}/{EAVAIL_RATIO}", "sha256": EAVAIL_SHA256,
                "row_check": "at readout, each K2 product's meta eavail_ratio_sha256 must equal sha256"}}
    files = {"queue.json": dump(meta), "queue.tsv": tsv(rows), "smoke.tsv": tsv(smoke)}
    files["SHA256SUMS"] = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in files.items()).encode("utf-8")
    return files


def queue(prep_spec: str, npz: str, bkg: str, root: str, out: Path, after_k1, account: str = ACCOUNTS[0],
          k1_products=None, repo=None, config_dir=None) -> dict:
    if account not in ACCOUNTS:
        raise DevRefusal(f"account {account!r} is not one of {ACCOUNTS}")
    if after_k1 is None and (k1_products is not None or repo is not None):
        raise DevRefusal("--k1-products and --repo belong to the K2/K3 queue (--after-k1)")
    if after_k1 is not None and (k1_products is None or not isinstance(repo, str) or not repo.startswith("/")
                                 or ".." in Path(repo).parts):
        raise DevRefusal("the K2/K3 queue needs --k1-products and an absolute --repo")
    if config_dir is not None and (not config_dir.startswith("/") or ".." in Path(config_dir).parts):
        raise DevRefusal("--config-dir must be absolute")
    prep_path, prep_sha, prep = load_prep(prep_spec)
    build = lambda acct, after_sha=None, table=None: build_queue(  # noqa: E731
        prep_path, prep_sha, prep, npz, bkg, root, acct, after_sha, table, repo, config_dir)
    if after_k1 is None:
        files = build(account)
    else:
        eavail_check()
        after_sha, table = k1_pass_list(after_k1, prep_sha, build, Path(k1_products), root)
        if account != table["account"]:  # tier3 M1: A2 §6 chooses the node class once, before the development GO
            raise DevRefusal(f"--account {account} differs from the K1 pass record's account {table['account']}")
        files = build(account, after_sha, table)
    fresh_dir(out)
    for name, data in files.items():
        (out / name).write_bytes(data)
    return json.loads(files["queue.json"])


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
    q.add_argument("--k1-products", type=Path, default=None)
    q.add_argument("--repo", default=None)
    q.add_argument("--config-dir", default=None)
    w = sub.add_parser("run-row")
    w.add_argument("--queue", required=True)
    w.add_argument("--row", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "run-row":
            return run_row(a.queue, a.row)
        if a.cmd == "manifests":
            doc = manifests(a.npz, a.bkg, a.expect_npz_sha256, a.expect_bkg_sha256, a.sigma, a.names, a.out)
        else:
            doc = queue(a.prep, a.npz, a.bkg, a.root, a.out, a.after_k1, a.account, a.k1_products, a.repo, a.config_dir)
    except DevRefusal as exc:
        print(f"smooth_dev: refusing: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(doc, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
