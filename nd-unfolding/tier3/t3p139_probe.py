#!/usr/bin/env python3
"""T3 at 139.57 MeV: Tier 3's test with true weights (t3p_probe.py), repeated for version 2's definition of the available energy.

    python3 -B tier3/t3p139_probe.py tasks                                                   the 36 unfoldings, as the committed list has them
    python3 -B tier3/t3p139_probe.py run --run-dir D --arm A --truth T --split N             one unfolding
    python3 -B tier3/t3p139_probe.py compare --run-dir D --job J [--pairs DIR]               the controls C-PAIR, C-X and C-ZERO after a job

Rules: TRUE-WEIGHTS-139.md, which keeps sections 2 to 8 of T3-PIPELINE-TESTS-DECLARATION.md except for the table in its section 2, and its
clarification 1 (``RULES_SHA256``).

ONE UNFOLDING IS ``t3p_probe.run``, unchanged: Tier 3's variants, tracer, checks, file names and arrays. ``at_139`` replaces, while it runs, only what
the rules change:

* the GiBUU truth's file: the hybrid at 139.57 MeV. ratios139.read_ratio reads it, because its format is refused by the 135 MeV programs on purpose;
* the splits: 2170400 to 2170404;
* the list of pinned files, ``CODE_PINS``;
* where the ratio array lies: beside its JSON file in this repository, not in a folder of copies;
* events whose true weight is exactly 0 (clarification 1; at 135 MeV there were none). The tracer refuses them, so it gets a copy of the true weights in
  which they have ``FOR_ZERO``. The pseudo-data, the truth and the recorder keep the 0. For the tilt, a 0 stops the run;
* the product's ``tier3`` block, which also names this program, the rules and the definition, and has C-ZERO's two entries: ``zero_weight_events``, the
  number of these events (unfolding half, truth selection passed), and ``zero_weight_change``, for each of R00-R15 the relative change of that half's true
  cross section if they had ``FOR_ZERO``. It is the only half in which a weight is replaced.

The event file, the background file and cv.npz are read where they lie, and every open leaves the access time alone (noatime139).

``compare`` prints one line per file and control: the name and "equal" or "not equal", also when a file is missing or can't be read. C-PAIR: B0 after 5 iterations and
its truth are, bit for bit, the arrays of the joint test's half-simulation file, on all five splits. C-X: the truth of every other GiBUU variant is, bit for
bit, B0's on that split, which C-PAIR ties to the same file; the six truths of the tilt are B0's. C-ZERO: no change is above ``ZERO_LIMIT``. Its line has
the number of events and "C-ZERO ok" or "C-ZERO above limit".

MEASURES: the declared products and whether the three controls hold. CANNOT AUTHORIZE: a job, a reading, or a change to the unfolding method. It prints no
bias, no missing fraction and no other result.
"""
from __future__ import annotations

import argparse
import json
import sys
import types
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "pv-ladder", ND / "prior_retention", ND / "joint139"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import noatime139  # noqa: E402
import t3p_probe as T  # noqa: E402  (Tier 3's program)
import ratios139  # noqa: E402  (the reader of 139.57 MeV ratio files)
import s5n_pseudo  # noqa: E402
import s5p_truths  # noqa: E402

A, P, Refused = T.A, T.P, T.Refused
RULES_SHA256 = {"TRUE-WEIGHTS-139.md": "8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d",
                "TRUE-WEIGHTS-139-CLARIFICATION-1.md": "3b9d7bf8052f7a48e5773092d7843e7f940e58132dc4cc169b4ab60e028fe42a"}
FOR_ZERO, ZERO_LIMIT = 1e-4, 1e-5  # clarification 1, sections 2 and 3
SPLITS = (2170400, 2170401, 2170402, 2170403, 2170404)
GIBUU, TILT = T.TRUTHS  # "A7_gibuu", "q3": Tier 3's names, so its file names stay
STATE = "docs/orchestration/state"
HYBRID = f"{STATE}/v2-20261130/joint139-20261223/inputs/ratios/F-gibuu_cv-139.json"
HYBRID_ARRAY = f"{STATE}/v2-20261130/joint139-20261223/inputs/ratios/rho-F-gibuu_cv-139.npz"
SCRATCH = "/pscratch/sd/j/josephrb"
EVENTS = (f"{SCRATCH}/eav139-b1-run2/out/of_inputs_5d_v2.npz", "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
BACKGROUND = (f"{SCRATCH}/eav139-u1a/lane4/out/bkg/bkg_dump.npz", "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a")
BANK_CV = (f"{SCRATCH}/eav139-b1-run2/out/bank_v2/cv.npz", "a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd")
PAIRS = {  # TRUE-WEIGHTS-139.md, section 3
    2170400: "9c7c6243466ba18d2673999443b29acc813685f26f0ca4c8688ea7d8883795b7",
    2170401: "6e996d6349608201d762f0664de840156457b7ec881fadbe0cf78ee5c10a7b4c",
    2170402: "6cd9d82573a6e4f56da8fb6f46b38376532ddfb0c2588ac53e0b39ead2eee881",
    2170403: "50870d64494b9cf760a008613bbbab20e1e8a3e9561413afb79830ed9bc62028",
    2170404: "eeb64886ff8cde8445a7b07294236ad8cca6ee62d803c6b3b90f2247766d8a6c",
}
PAIR_K = 5
CODE_PINS = {  # C-PINS: every file of this repository that an unfolding or a comparison loads or reads, at main 77b87bfe (the test compares the list with a run)
    "2d-unfolding/unfold_2d_omnifold_unbinned.py": "74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56",
    "nd-unfolding/estimator_stability_analyze.py": "391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b",
    "nd-unfolding/estimator_stability_probe.py": "03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415",
    "nd-unfolding/joint139/noatime139.py": "9aee8e3d092a3aa385508b0a7d1d4c458abe93f5554d35e8fde4aa9027bc0ce3",
    "nd-unfolding/joint139/ratios139.py": "6122ad76aaadde92b0fe29746a3ab9e44b1475f10b10bc13da9f7988fb6da4c9",
    "nd-unfolding/omnifold_nn_core.py": "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582",
    "nd-unfolding/prior_retention/prr_probe.py": "f87ee90c58d2b8904fe881931edc61966a6adda8be7eb503da6644797a3d1232",
    "nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481",
    "nd-unfolding/pv-ladder/readouts/h2_definition.json": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89",
    "nd-unfolding/s1_assemble.py": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "nd-unfolding/s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "nd-unfolding/s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    "nd-unfolding/s5e_trace.py": "c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1",
    "nd-unfolding/s5n_pseudo.py": "029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945",
    "nd-unfolding/s5p_alt_ratios.py": "3cf1ea4d8847b08b468014bae8710460200878faa41a03a8cda2d673fe894a1c",
    "nd-unfolding/s5p_nullexp.py": "789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab",
    "nd-unfolding/s5p_numerics.py": "7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185",
    "nd-unfolding/s5p_stage1_inspect.py": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    "nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "nd-unfolding/s5p_universe.py": "805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80",
    "nd-unfolding/tier3/t3p_arms.py": "4a685bde238dcc6dc25e9b1121029994f33becafab486cbec1a7bf846206bf84",
    "nd-unfolding/tier3/t3p_probe.py": "e27bf07a3e2c60320a749355eaedceed5a36574d2d8fa83675bd4b4721985bd2",
    "nd-unfolding/writer_temp.py": "6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc",
    "nd-unfolding/xsec_nd.py": "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/stab/no-ratio.json":
        "fdec82431b7e7dfdd3e6dc19d73130a301a319ec648d08bad65492c054baa642",
    "docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json": "ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76",
    "docs/orchestration/state/v2-20261130/eavail139/binding-f0-ratios/ratio_guard139.py":
        "e64d8b2abdf60411950e5e7f28c71350f465e154b828f67bcc80bca9bf6f76f4",
    "docs/orchestration/state/v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/out/order3-receipt.json.txt":
        "51bd9dcdbd8fd9892984a203fe26eb4e43529234006366a573d04be01998daac",
    HYBRID: "b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee",
    HYBRID_ARRAY: "a06a54e407d6ab03b8d5ebb11e0d5b52a3dca0857b786745004ef0d57da55dbb",
}

# The three jobs. The first one holds B0 on all five splits, so C-PAIR is complete before anything else starts, and three more variants fill its node.
JOBS = {
    "first": [("B0", GIBUU, s) for s in SPLITS] + [(arm, GIBUU, SPLITS[0]) for arm in ("MU", "MW", "MO")],
    "tilt": [(arm, TILT, SPLITS[0]) for arm in ("B0", "MU", "MW", "MO", "SO")] + [("SO", GIBUU, SPLITS[0]), ("OP", TILT, SPLITS[0]), ("OP", GIBUU, SPLITS[0])],
    "splits": [(arm, GIBUU, s) for arm in ("MU", "MW", "MO", "SO", "OP") for s in SPLITS[1:]],
}
JOB_LIMIT_H = {"first": 2.25, "tilt": 2.0, "splits": 4.0}  # together 8.25 node-hours; the rules allow 10


def closure_spec(name: str) -> tuple:
    """Tier 3's row for a truth, with the hybrid's 139.57 MeV file. The tilt's row is the 135 MeV one: a formula, computed from the events, on top of a
    base file, null-mnvtune_v1-J.json. That file is from 135 MeV too, but each of its ratios is exactly 1 (tested), so it changes no weight."""
    if name == GIBUU:
        return (GIBUU, HYBRID, None, None, None)
    if name == TILT:
        return SPEC_135(TILT)
    raise KeyError(f"{name} is not a truth of this test")


SPEC_135 = P.closure_spec


def zero_weights(rec, r_rows: np.ndarray, truth: str) -> tuple[np.ndarray, dict]:
    """The true weights for the tracer, and C-ZERO's two entries. ``rec`` is Tier 3's recorder, which has the original weights: ``rec.fn`` is its own
    way from event weights to the sixteen cells' cross sections. A negative or non-finite weight is left for the tracer to refuse."""
    n = int(np.count_nonzero(rec.r == 0))
    if n and truth != GIBUU:
        raise Refused(f"{truth}: a true weight is exactly 0, which only the GiBUU truth may have")
    with np.errstate(all="ignore"):
        then, now = rec.fn(rec.wt * np.where(rec.r == 0, FOR_ZERO, rec.r)), rec.fn(rec.wt * rec.r)
        change = np.where(then == now, 0.0, np.abs(then / now - 1))  # a cell in which only these events have a cross section: infinite, above any limit
    return np.where(r_rows == 0, FOR_ZERO, r_rows), {"zero_weight_events": n, "zero_weight_change": change.tolist()}


@contextmanager
def at_139(truth: str | None = None):
    """Tier 3's program with this test's settings (module text); everything is put back on exit."""
    old_weight, old_write, old_unfold = s5p_truths.hypothesis_weight, s5n_pseudo.write_product, A.traced_unfold_arm
    zero = {}

    def traced_unfold_arm(unf_in, rec, estimator_seed, threads, iters, arm, r_rows):
        weights, entries = zero_weights(rec, r_rows, truth)
        zero.update(entries)
        return old_unfold(unf_in, rec, estimator_seed, threads, iters, arm, weights)

    def hypothesis_weight(gen, edges, w_truth, ratio, amplitude=1.0):
        if ratio.get("schema") == "s5p-fine-ratio/2":
            ratio = ratios139.read_ratio(REPO / HYBRID)
        return old_weight(gen, edges, w_truth, ratio, amplitude)

    def write_product(out, arrays, meta):
        block = meta["tier3"]
        block = {**block, "code_sha256": {**block["code_sha256"], Path(__file__).name: T.sha256_path(Path(__file__).resolve())},
                 "rules_sha256": RULES_SHA256, "eavail_definition": ratios139.MASS, "bank_cv_sha256": BANK_CV[1],
                 "zero_weight_events": zero["zero_weight_events"], "zero_weight_change": zero["zero_weight_change"]}
        return old_write(out, arrays, {**meta, "tier3": block})

    new = [(P, "closure_spec", closure_spec), (T, "CODE_PINS", CODE_PINS), (T, "PRIMARY_SEED", SPLITS[0]), (T, "FLOOR_SEEDS", SPLITS[1:]),
           (T, "rho_copies", lambda _: {CODE_PINS[HYBRID_ARRAY]: REPO / HYBRID_ARRAY}),
           (s5p_truths, "hypothesis_weight", hypothesis_weight), (s5n_pseudo, "write_product", write_product),
           (A, "traced_unfold_arm", traced_unfold_arm)]
    saved = [(mod, name, getattr(mod, name)) for mod, name, _ in new]
    for mod, name, value in new:
        setattr(mod, name, value)
    try:
        yield
    finally:
        for mod, name, value in saved:
            setattr(mod, name, value)


def runner_argv(run_dir: Path, arm: str, truth: str, split: int) -> list[str]:
    """Tier 3's arguments for s5p_nullexp.py, with the 139.57 MeV files. ``bank`` in the run folder holds one link, to cv.npz: without nuisance draws
    the runner reads nothing else there."""
    a = types.SimpleNamespace(npz=EVENTS[0], expect_npz_sha256=EVENTS[1], bkg=BACKGROUND[0], expect_bkg_sha256=BACKGROUND[1], bank=run_dir / "bank",
                              detector_dir=run_dir / "no-detector-band-is-drawn", runs=run_dir / "runs")
    with at_139():
        return T.runner_argv(a, arm, truth, split)


def product_path(run_dir: Path, arm: str, truth: str, split: int) -> Path:
    return T.product_path(run_dir / "runs", arm, truth, split)


def run(run_dir: Path, arm: str, truth: str, split: int) -> int:
    if not any((arm, truth, split) in tasks for tasks in JOBS.values()):
        raise Refused(f"({arm}, {truth}, {split}) is not one of the 36 unfoldings")
    if Path.cwd().resolve() != REPO:
        raise Refused(f"start this in {REPO}: Tier 3 names its truth files from there")
    if product_path(run_dir, arm, truth, split).exists():
        raise Refused(f"the product of {T.task_id(arm, truth, split)} exists")
    if [p.name for p in sorted((run_dir / "bank").iterdir())] != ["cv.npz"] or T.sha256_path(run_dir / "bank/cv.npz") != BANK_CV[1]:
        raise Refused("the bank folder does not hold exactly the pinned cv.npz")
    argv = runner_argv(run_dir, arm, truth, split)
    with at_139(truth):
        return T.run(arm, truth, REPO / HYBRID, argv)  # it checks CODE_PINS first; rho_copies, replaced above, needs no stage record: any JSON file does


# ------------------------------------------------------------------------------------------- C-PAIR, C-X and C-ZERO
def load(path: Path, key: str) -> np.ndarray:
    with open(path, "rb") as fh, np.load(fh, allow_pickle=False) as z:
        return np.asarray(z[key])


def answer(name: str, *pairs) -> bool:
    """Prints ``name`` and whether every pair ((file, array), (file, array)) is equal bit for bit. Whatever goes wrong counts as not equal, and no
    reason is printed: a message could carry a value."""
    try:
        ok = all(T.same(load(*ours), load(*other))["pass"] is True for ours, other in pairs)
    except Exception:
        ok = False
    print(f"{name} {'equal' if ok else 'not equal'}", flush=True)
    return ok


def is_file(path: Path, sha256: str) -> bool:
    try:
        return T.sha256_path(path) == sha256
    except OSError:
        return False


def zero_answer(path: Path) -> bool:
    """C-ZERO for one product, from its own record. A product that can't be read has no number of events."""
    try:
        t3 = json.loads(str(load(path, "meta")))["tier3"]
        n, change = t3["zero_weight_events"], np.asarray(t3["zero_weight_change"], float)
        if type(n) is not int or n < 0 or change.shape != (16,) or (change < 0).any() or (n == 0 and change.any()) or (n > 0 and t3["truth"] != GIBUU):
            raise ValueError("not a record of C-ZERO")
        ok = bool(np.all(change <= ZERO_LIMIT))
    except Exception:
        ok, n = False, "unknown"
    print(f"{path.name} events with weight 0: {n}, C-ZERO {'ok' if ok else 'above limit' if n != 'unknown' else 'unreadable'}", flush=True)
    return ok


def compare(run_dir: Path, job: str, pairs: Path | None) -> bool:
    ok = []
    if job == "first":
        for s in SPLITS:
            ours, closed = product_path(run_dir, "B0", GIBUU, s), Path(pairs) / f"pair_gibuu_cv_half_s{s}.npz"
            if is_file(closed, PAIRS[s]):
                ok.append(answer(closed.name, ((ours, f"xs_k{PAIR_K}"), (closed, "xsec_flat")), ((ours, "xtrue_flat"), (closed, "xtrue_flat"))))
            else:
                ok.append(answer(closed.name, (None, None)))
    for arm, truth, s in JOBS[job]:
        if (job, arm) != ("first", "B0"):
            ours, b0 = product_path(run_dir, arm, truth, s), product_path(run_dir, "B0", truth, s)
            ok.append(answer(f"truth {ours.name}", ((ours, "xtrue_flat"), (b0, "xtrue_flat"))))
    ok += [zero_answer(product_path(run_dir, *t)) for t in JOBS[job]]
    return all(ok)


def task_lines() -> list[str]:
    """Name, job, variant, truth, split: tab-separated, each job's long unfoldings first."""
    return ["\t".join((T.task_id(*t), job, t[0], t[1], str(t[2]))) for job, tasks in JOBS.items() for t in tasks]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0], allow_abbrev=False)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("tasks")
    r, c = sub.add_parser("run", allow_abbrev=False), sub.add_parser("compare", allow_abbrev=False)
    for p in (r, c):
        p.add_argument("--run-dir", type=Path, required=True)
    r.add_argument("--arm", choices=A.ARMS, required=True)
    r.add_argument("--truth", choices=T.TRUTHS, required=True)
    r.add_argument("--split", type=int, choices=SPLITS, required=True)
    c.add_argument("--job", choices=tuple(JOBS), required=True)
    c.add_argument("--pairs", type=Path, default=None)
    a = ap.parse_args(argv)
    if a.cmd == "tasks":
        print("\n".join(task_lines()))
        return 0
    if a.cmd == "compare":
        if (a.job == "first") != (a.pairs is not None):
            ap.error("--pairs belongs to the first job, and only to it")
        return 0 if compare(a.run_dir, a.job, a.pairs) else 1
    try:
        return run(a.run_dir, a.arm, a.truth, a.split)
    except (Refused, OSError) as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    noatime139.install()  # before any file is read
    sys.exit(main())
