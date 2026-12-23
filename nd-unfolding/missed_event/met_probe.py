#!/usr/bin/env python3
"""MET probe: the pins, the 89 tasks, one unfold of one arm, staging, the gate and the control checks of the
missed-event transfer test at 139.57 MeV. Declaration: ``DECLARATION_SHA256`` (sections 2, 6, 7 and 11).

    met_probe.py run --arm A --truth T --stage STAGE_JSON --code SHA256 -- <s5p_nullexp arguments>   (a queue line)
    met_probe.py tasks --run-dir OUT | manifest --run-dir OUT | preflight --run-dir OUT --job {dry,main}
    met_probe.py stage --run-dir OUT | verify-stage --run-dir OUT
    met_probe.py gate --task ID --queue TSV --log DIR --t0 EPOCH --limit-h H --job {dry,main}
    met_probe.py controls --run-dir OUT --job {dry,main} --out JSON
    met_probe.py partb-argv --run-dir OUT | price | limit {dry,main,partb}

One task is ``s5p_nullexp.main``, unchanged, on FD-PRR's noise-free line at the nominal hypothesis, plus this truth's
ratio. For that one call ``install`` rebinds, and restores on exit, the runner's parse (every check on its arguments and
files runs there, before the runner makes a directory), ``build_pseudo`` (r is captured on the unfolding half),
``unfold_one`` (the arm's traced unfold; B0u keeps the original) and ``write_product``. It also puts back what
the runner itself replaces in ``s5n_pseudo`` and leaves there (refinement settings, truths).

THE PRODUCT: ``<run dir>/runs/<arm>/<truth>/met_<arm>_<truth>_s<seed>.npz``. The final reader is written from this text.
F = 65,856 fine truth cells: axes pT (14), p_parallel (16), E_avail (7), q3 (7), W (6), flat in C order. K is the
iteration count: 5, or 2 for OP. Row k - 1 of a K-row array is iteration k. Every float is float64, every count int64.
"Events" are the unfolding half's simulated events that pass the truth selection; ``det`` ones also pass the
reconstruction selection, ``miss`` ones do not. ``w_truth`` is the event's own weight times 2 (the half stands for the
whole), and ``r`` is its true weight. The true cross section of cell c can be read in two ways, and the declaration
does not say which: from the same events (``met_arms.to_cells`` of ``wtr_det + wtr_miss``) or from the other half
(``xtrue_flat``). An error defined against ``t`` = the events' own true mean uses the first.

Every arm, B0u included:
  xsec_flat           (F,)     the unfolded differential cross section after K iterations, from w_push
  xtrue_flat          (F,)     the pseudo-data half's true differential cross section
  meta                ()       a JSON text, described below
Every arm but B0u (it runs without the tracer, which is what sees w_pull), one array per side <s> = det, miss:
  n_<s>               (F,) int number of events in the fine cell
  wt_<s>              (F,)     sum of w_truth
  wtr_<s>             (F,)     sum of w_truth x r
  wtpull_<s>          (K, F)   sum of w_truth x w_pull at each iteration
  n_off_<s>           () int   the same four for the events off the grid, which are in no fine cell
  wt_off_<s>          ()
  wtr_off_<s>         ()
  wtpull_off_<s>      (K,)
What turns a sum S per fine cell into the sixteen cells' cross sections (``met_arms.to_cells``): sum over the cell's f
of S_f x 1e4 / (completeness_f x flux x n_nucleons x data_pot), in cm^2 per nucleon; completeness 0 adds nothing:
  completeness        (F,)     w_truth of all events over the truth denominator; 0 where the denominator is 0
  flux                (14,)    integrated flux per pT bin, per m^2 and unit of exposure
  data_pot            ()       exposure (protons on target)
  n_nucleons          ()       targets
  cell_of_fine        (F,) int the reporting cell 0-15 (R00-R15) of each fine cell, -1 outside all of them
Tier 3's own trace (``t3p_arms.ArmRecorder.arrays``), every arm but B0u:
  X16_pull, X16_push  (K, 16)  the sixteen cells' cross sections from w_pull, w_push (cm^2 per nucleon)
  R16_pull, R16_push  (K, 16)  reconstructed event yields by reconstructed cell, from w_pull, w_push
  R16_D, R16_true, R16_prior  (16,)  the same for the pseudo-data after background refinement, the events at r, at 1
  reco_in_cells       (2,)     the sums of R16_prior and R16_D
  miss_share16        (K, 16)  the missed events' share of X16_pull
  norm_pull, norm_push  (K,)   mean w_pull, w_push weighted by w_truth
  mean_fill_fail      (K,)     the missed events' plain mean new_w
  clip_step1, clip_step2  (K, 2)  numbers of events (as floats) at the classifier's low and high probability limits.
                               OD's step 1 is not clipped: its row counts the events that OP's form would have clipped
  xs_k5               (F,)     as xsec_flat, after iteration 5 (absent for OP)
``meta`` is the runner's own record (s5p_nullexp: hypothesis, alternative, pseudo_seed, split_key, iters, refinement,
estimator_params, input_npz_sha256, bkg_dump_sha256, code_sha256, seconds_unfold) plus ``met``:
  schema, declaration_sha256   text
  arm, truth, seed, iters      the task
  traced                       false for B0u only
  min_detected                 20
  input_sha256                 {of_inputs_5d, bkg_dump, bank_cv, hypothesis, alternative (null at nominal): sha256}
  code_sha256                  {path in the repository: sha256} of every pinned file, met_arms.py and met_probe.py
  input_columns                the five observables, in order
  evidence                     null for B0u, else the arm's control. Per iteration: max_rel_oracle (OD: detected; MO:
                               missed; OP: all; largest |w_pull / r - 1|), max_abs_ca (CA: largest |w_pull - m_D|),
                               fill_is_regressors (OD, CA: the other missed events keep the regressor's value, bit for
                               bit). ca_missed_kept: how many missed events CA leaves to the regressor. max_rel_close:
                               the fine-cell and off-grid sums against the events' totals. trace_checks: how often
                               the rebuilt weights equalled the loop's, bit for bit (K each)

MEASURES: the declared products, and whether the controls pass. CANNOT AUTHORIZE: a reading (the final reader), an
estimator change, or a run. Nothing here prints an error quantity, a spread or a weight sum (section 11, item 2):
``say`` is the only way out, and it refuses a field that is not a pass, a count, a time, a name or a control deviation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for _p in (HERE, ND, ND / "tier3", ND / "pv-ladder", ND / "prior_retention"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import prr_probe as P  # noqa: E402  (FD-PRR's probe: argv, columns, packing, staging)
import t3p_arms as A  # noqa: E402
import t3p_probe as T  # noqa: E402  (Tier 3's probe: the bitwise comparison and the cell definition)
import estimator_stability_probe as esp  # noqa: E402  (the ratio files' truth weight)
import met_arms as MA  # noqa: E402
import met_partb as B  # noqa: E402  (how Part B publishes its output)

SCHEMA = "missed-event-transfer/1"
DECLARATION_SHA256 = MA.DECLARATION_SHA256
Refused = P.Refused
sha256_path = P.sha256_path

# ------------------------------------------------------------------------------------------- the pins
_P5D = "docs/orchestration/state/measurement-paper/5d-community-20261024"
HYPOTHESIS = "docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json"  # every ratio is 1: no pion mass in it
NO_RATIO = f"{_P5D}/fd/stab/no-ratio.json"
INPUTS_139 = f"{_P5D}/ensemble-20261207/inputs-139-20261211/inputs-139.json"
RATIOS_139 = f"{_P5D}/ensemble-20261207/model-spread-139-20261218/ms139-inputs.json"
MASS_LOG = "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/job.out.txt"
MASS_PI_PM = "0.13957"  # GeV, as MASS_LOG prints it
H2_DEFINITION = "nd-unfolding/pv-ladder/readouts/h2_definition.json"
CODE_PINS = {  # every project file a task, the staging or a control imports or reads, at main ca88e6b9
    "nd-unfolding/tier3/t3p_arms.py": "4a685bde238dcc6dc25e9b1121029994f33becafab486cbec1a7bf846206bf84",
    "nd-unfolding/tier3/t3p_probe.py": "e27bf07a3e2c60320a749355eaedceed5a36574d2d8fa83675bd4b4721985bd2",
    "nd-unfolding/prior_retention/prr_probe.py": "f87ee90c58d2b8904fe881931edc61966a6adda8be7eb503da6644797a3d1232",
    "nd-unfolding/s5e_trace.py": "c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1",
    "nd-unfolding/omnifold_nn_core.py": "24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582",
    "nd-unfolding/s5p_nullexp.py": "789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab",
    "nd-unfolding/s5n_pseudo.py": "029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945",
    "nd-unfolding/s5c_pseudo.py": "b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c",
    "nd-unfolding/s5c_unfold.py": "1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de",
    "nd-unfolding/s5p_numerics.py": "7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185",
    "nd-unfolding/s5p_truths.py": "40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913",
    "nd-unfolding/s5p_universe.py": "805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80",
    "nd-unfolding/s5e_candidate.py": "bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7",
    "nd-unfolding/s5e_deform.py": "6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f",
    "nd-unfolding/xsec_nd.py": "454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5",
    "nd-unfolding/writer_temp.py": "6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc",
    "nd-unfolding/estimator_stability_probe.py": "03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415",
    "nd-unfolding/estimator_stability_analyze.py": "391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b",
    "nd-unfolding/s1_assemble.py": "b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7",
    "nd-unfolding/s5p_stage1_inspect.py": "26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71",
    "nd-unfolding/pv-ladder/pvl_lib.py": "f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481",
    "nd-unfolding/ref_g1/ref_g1.py": "8e34c48552857f5eec55e1067f70f4d26b2a6de0eaae46c57983fd91fbc6e7b1",  # the copy
    "nd-unfolding/ibu1/ibu1.py": "f862a953425c006f6c73f2190bd65172eb9295f0f6c181d3d2247d4de881cf12",  # imported by it
    "nd-unfolding/missed_event/met_partb.py": "5cc1353dd128dab1de984864a08df288a8f4697aa346ceb42e8ed9ffd55c8bb1",
    "2d-unfolding/unfold_2d_omnifold_unbinned.py": "74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56",
    H2_DEFINITION: "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89",
    HYPOTHESIS: "ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76",
    NO_RATIO: "fdec82431b7e7dfdd3e6dc19d73130a301a319ec648d08bad65492c054baa642",
    INPUTS_139: "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77",
    RATIOS_139: "1d83247709485026ea64c2b2e2e30507749d3483dfd69cc3db577a2f57fc7ee9",
    MASS_LOG: "6fbed4bcf7c70e9f93526240ed15fed1e8153eceec91b0f0165ffba68e0af6b6",
}
OWN_CODE = ("met_arms.py", "met_probe.py")  # these can't pin themselves: every queue line carries their digest
SCRATCH = "/pscratch/sd/j/josephrb"
EVENT_FILE = f"{SCRATCH}/eav139-b1-run2/out/of_inputs_5d_v2.npz"
BANK = f"{SCRATCH}/eav139-b1-run2/out/bank_v2"
_RATIO_DIR = "eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV"
SOURCES = [  # the 139.57 MeV files a task reads, staged once; sha256 from inputs-139.json and ms139-inputs.json
    {"role": "of_inputs_5d", "src": EVENT_FILE, "name": "of_inputs_5d_v2.npz",
     "sha256": "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f"},
    {"role": "bkg_dump", "src": f"{SCRATCH}/eav139-u1a/lane4/out/bkg/bkg_dump.npz", "name": "bkg_dump.npz",
     "sha256": "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"},
    {"role": "bank_cv", "src": f"{BANK}/cv.npz", "name": "bank/cv.npz",
     "sha256": "a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd"},
    {"role": "ratio_gibuu", "src": f"{SCRATCH}/{_RATIO_DIR}/gibuu.json", "name": "ratios/gibuu.json",
     "sha256": "99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a"},
    {"role": "ratio_nuwro", "src": f"{SCRATCH}/{_RATIO_DIR}/nuwro.json", "name": "ratios/nuwro.json",
     "sha256": "87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0"},
    {"role": "ratio_genie_mec", "src": f"{SCRATCH}/{_RATIO_DIR}/genie_mec.json", "name": "ratios/genie_mec.json",
     "sha256": "ed06b388aaa2cef0cb823f307adef44ee6da041dd43595b72cef95d670d53b77"},
]

# ------------------------------------------------------------------------------------------- the design (section 2)
SEEDS = (991000, 994001, 994002, 994003, 994004, 994005, 994006, 994007)  # the last three are new (section 11, item 4)
PRIMARY_SEED = SEEDS[0]
TRUTHS = ("gibuu", "q3", "nuwro", "genie_mec")
NOMINAL = "nominal"
ARMS = MA.TRACED_ARMS + ("B0u",)
ITERS = MA.ITERS
ALTERNATIVE = {  # truth -> (staged role or committed file, truth kind of s5n_pseudo.truth_weight, amplitude)
    "gibuu": ("ratio_gibuu", esp.PVL_TRUTH, 1.0), "nuwro": ("ratio_nuwro", esp.PVL_TRUTH, 1.0),
    "genie_mec": ("ratio_genie_mec", esp.PVL_TRUTH, 1.0), "q3": (NO_RATIO, "q3_given_eavail_w", 0.3), NOMINAL: None,
}
JOBS = ("dry", "main")
N_TASKS = {"dry": 8, "main": 81}
LANES = P.LANES  # 8
TASK_S = 900.0  # section 7: the limits use 900 s per unfold, OP's two iterations included
JOB_LIMIT_H = {"dry": 0.75, "main": 3.0, "partb": 1.0}  # together the cap, 4.75 node-hours
# Tier 3 stops at 0.9 of the limit. Main's declared price, 2.75 h at 900 s per unfold, is above 0.9 x 3:00 = 2.70 h, so
# that would refuse it. 0.95 is 2.85 h: the price fits, and 9 minutes stay for verify-stage before and controls after.
GATE_FRACTION = 0.95
PRICED_ONLY = ("MO",)  # the declared dry job holds no MO, so main prices it at TASK_S; every other arm needs a dry rate


def task_id(arm: str, truth: str, seed: int) -> str:
    return f"met_{arm}_{truth}_s{seed}"


def all_tasks() -> list[tuple[str, str, int]]:
    """The 89 unfolds (arm, truth, seed) of section 7. Refuses to return anything but 8 + 81 distinct ones."""
    out = [(arm, t, s) for arm in ("B0", "OD") for t in TRUTHS for s in SEEDS]
    out += [("CA", "gibuu", s) for s in SEEDS] + [("B0", NOMINAL, s) for s in SEEDS]
    out += [(arm, t, PRIMARY_SEED) for arm in ("MO", "OP") for t in TRUTHS] + [("B0u", "gibuu", PRIMARY_SEED)]
    counts = {j: sum(job_of(*t) == j for t in set(out)) for j in JOBS}
    if len(set(out)) != len(out) or counts != N_TASKS:
        raise Refused(f"the task list is not the declared {N_TASKS}: {len(out)} tasks, {counts} distinct")
    return out


DRY = {(arm, "gibuu", s) for arm in ("B0", "OD") for s in SEEDS[:2]} | \
      {(arm, "gibuu", PRIMARY_SEED) for arm in ("CA", "OP", "B0u")} | {("B0", NOMINAL, PRIMARY_SEED)}


def job_of(arm: str, truth: str, seed: int) -> str:
    return "dry" if (arm, truth, seed) in DRY else "main"


def job_tasks(job: str) -> list[tuple[str, str, int]]:
    """A job's tasks in queue order: longest first (all are priced the same), then by id."""
    return sorted((t for t in all_tasks() if job_of(*t) == job), key=lambda t: task_id(*t))


def price() -> dict:
    """Per job: its tasks, the packed lane time at TASK_S and its limit, in hours."""
    return {j: {"tasks": len(job_tasks(j)), "wall_h": P.pack([TASK_S] * len(job_tasks(j))) / 3600,
                "limit_h": JOB_LIMIT_H[j]} for j in JOBS}


# ------------------------------------------------------------------------------------------- what may be printed
def is_count(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def _is_size(x) -> bool:  # a time or a deviation: a control that can't compare reports infinity
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0


SAYABLE = {**dict.fromkeys(("tasks", "staged", "checked", "failed", "missed_kept"), is_count),
           **dict.fromkeys(("largest_deviation", "wall_h", "limit_h"), _is_size),
           "job": lambda x: x in JOBS, "control": lambda x: x in CONTROLS, "pass": lambda x: isinstance(x, bool),
           "queued": lambda x: set(x) == set(JOBS) and all(is_count(v) for v in x.values())}


def say(**rec) -> None:
    """The only output of this module besides a refusal (section 11, item 2)."""
    bad = sorted(k for k, v in rec.items() if k not in SAYABLE or not SAYABLE[k](v))
    if bad:
        raise RuntimeError(f"not printable before the one read: {bad}")
    print(json.dumps(rec), flush=True)


# ------------------------------------------------------------------------------------------- inputs and staging
def read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise Refused(f"{path} can't be read ({type(e).__name__})") from None


def pin_of(role: str) -> str:
    return next(e["sha256"] for e in SOURCES if e["role"] == role)


def check_139() -> None:
    """Control 139.57 MeV: compares every input's pin with the committed lists of the 139.57 MeV definition."""
    listed = {}
    for rel in (INPUTS_139, RATIOS_139):
        d = read_json(REPO / rel)
        if d.get("definition") != "139":
            raise Refused(f"{rel} is not the 139.57 MeV definition's list")
        listed.update({e["name"]: e["sha256"] for e in d["inputs"]})
    for e in SOURCES:
        name = "bank_v2/cv.npz" if e["role"] == "bank_cv" else e["src"][len(SCRATCH) + 1:]
        if listed.get(name) != e["sha256"]:
            raise Refused(f"{e['role']}: its pin is not the 139.57 MeV file's")
    check_mass()


def check_mass() -> None:
    """The ratio files' pion mass (section 6), from the committed output of the job that made them. Before it made
    anything, that job read the mass from each prediction's own label (GiBUU's from the product it was rebuilt from) and
    refused any but 0.13957. It then printed the sha256 of the ratio files, which must be the pinned ones."""
    try:
        lines = (REPO / MASS_LOG).read_text().splitlines()
    except OSError:
        raise Refused(f"{MASS_LOG} can't be read") from None
    found = [re.match(r"\[C-DEF\] (?:vertex )?(\w+): m_pi (\S+) GeV, sha256 [0-9a-f]{64}(?: |$)", x) for x in lines]
    masses = [m.groups() for m in found if m]
    if sorted(masses) != [(k, MASS_PI_PM) for k in ("genie_mec", "gibuu", "nuwro", "reference")] or \
            "[C-DEF] PASS: 4 predictions at DEF 139" not in lines or \
            sum(x.startswith("[pvl] prep rc=0 ") for x in lines) != 1:
        raise Refused(f"{MASS_LOG} does not show that the ratio files were made at {MASS_PI_PM} GeV")
    for e in SOURCES:
        if e["role"].startswith("ratio_") and \
                f"{e['sha256']}  ./ratios/L-5D-PV/{Path(e['name']).name}" not in lines:
            raise Refused(f"{e['role']}: {MASS_LOG} did not make this file")


def check_sources(files: list[dict]) -> None:
    """Every input's digest at its source, read through O_NOATIME as the staging does, before anything is written.
    Refuses if the source's atime, mtime, size or inode moved."""
    R = P._ref_g1()
    for e in files:
        h, before = hashlib.sha256(), P.stat_record(Path(e["src"]))
        try:
            with R.open_noatime(Path(e["src"])) as fh:
                while block := fh.read(1 << 24):
                    h.update(block)
        except R.GateFailure as exc:
            raise Refused(str(exc)) from None
        if h.hexdigest() != e["sha256"]:
            raise Refused(f"{e['role']}: {e['src']} is not its pinned file ({e['sha256'][:12]}...)")
        after = P.stat_record(Path(e["src"]))
        moved = [k for k in before if before[k] != after[k]]
        if moved:
            raise Refused(f"{e['role']}: {e['src']} {moved} moved while it was read")


def partb_files() -> list[str]:
    """Part B's 136 originals: the event file, cv.npz, and _wt and _tdw of every variation in inputs-139.json that has a
    _tdw file, without the Flux and GEANT ones (met_partb.py's own rule)."""
    names = [Path(e["name"]) for e in read_json(REPO / INPUTS_139)["inputs"]]
    varied = [n.name[:-len("_tdw.npy")] for n in names if n.parent == Path("bank_v2") and n.name.endswith("_tdw.npy")
              and not n.name.startswith(("Flux_", "GEANT_"))]
    files = [EVENT_FILE, f"{BANK}/cv.npz", *(f"{BANK}/{v}_{s}.npy" for v in varied for s in ("wt", "tdw"))]
    if len(set(files)) != 136 or len(files) != 136:
        raise Refused(f"Part B has 136 files, not {len(files)}")
    return files


def check_openable(files: list[str]) -> None:
    """Opens each file once with O_NOATIME, which only its owner may do, and reads nothing. Refuses with every failure."""
    R, bad = P._ref_g1(), []
    for f in files:
        try:
            R.open_noatime(Path(f)).close()
        except (OSError, R.GateFailure) as exc:
            bad.append(f"  {f}: {getattr(exc, 'strerror', None) or exc}")
    if bad:
        raise Refused("\n".join([f"{len(bad)} of Part B's {len(files)} files can't be opened with O_NOATIME:", *bad]))


def check_publish(run_dir: Path) -> None:
    """Part B's way to publish (met_partb.write_product) works on this disk: writes one tiny file that way in the run
    folder, checks that a second write is refused and leaves the first one's bytes, and removes it."""
    f = run_dir / "publish-test.npz"

    def refuse(part, why):
        raise Refused(f"Part B could not publish its output in {run_dir}: {part}: {why}") from None
    try:
        B.write_product(f, {"x": np.arange(3)})
    except OSError as exc:
        refuse("the first write failed", exc)
    try:
        keep = f.read_bytes()
        try:
            B.write_product(f, {"x": np.arange(4)})
        except FileExistsError:
            pass
        except OSError as exc:
            refuse("the second write failed, but not because the file exists", exc)
        else:
            refuse("the second write", "it was not refused")
        if f.read_bytes() != keep:
            refuse("the second write", "it changed the first file")
    finally:
        try:
            f.unlink()
        except OSError as exc:
            refuse("the removal failed", exc)
    left = sorted(p.name for p in run_dir.glob(f"*{f.name}*"))
    if left:
        refuse("the removal", f"{left} stayed behind")


def manifest() -> dict:
    return {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "files": SOURCES}


def check_manifest(rec: dict) -> None:
    if rec != manifest():
        raise Refused("the manifest is not this study's: only the pinned 139.57 MeV files are staged")


def check_stage(rec: dict) -> dict[str, Path]:
    """The staged copies by role. Refuses a record that does not hold exactly SOURCES, each under its own name."""
    files = {e["role"]: e for e in rec["files"]}
    if rec.get("declaration_sha256") != DECLARATION_SHA256 or len(files) != len(rec["files"]) or \
            set(files) != {e["role"] for e in SOURCES}:
        raise Refused("the stage record is not this study's")
    for e in SOURCES:
        got = files[e["role"]]
        if got["sha256"] != e["sha256"] or Path(got["copy"]) != Path(rec["dest"]) / e["name"]:
            raise Refused(f"the stage record's {e['role']} is not the pinned 139.57 MeV file")
    return {role: Path(e["copy"]) for role, e in files.items()}


def runner_argv(run_dir: Path, arm: str, truth: str, seed: int) -> list[str]:
    """FD-PRR's noise-free line at the nominal hypothesis for this split, with this study's inputs, iterations, tag and
    output, and the truth's ratio."""
    import types
    stage, runs = Path(run_dir) / "stage", Path(run_dir) / "runs"
    at = {e["role"]: stage / e["name"] for e in SOURCES}
    a = types.SimpleNamespace(npz=at["of_inputs_5d"], bkg=at["bkg_dump"], bank=at["bank_cv"].parent, runs=runs,
                              detector_dir=stage / "no-detector-band-is-drawn",
                              expect_npz_sha256=pin_of("of_inputs_5d"), expect_bkg_sha256=pin_of("bkg_dump"))
    argv = P.runner_argv(a, "B0", "nominal", seed)
    for opt, value in (("--iters", str(ITERS[arm])), ("--tag", f"met_{arm}_{truth}"),
                       ("--out", f"{runs}/{arm}/{truth}")):
        T._set(argv, opt, value)
    if ALTERNATIVE[truth] is not None:
        what, kind, amp = ALTERNATIVE[truth]
        argv += ["--alternative", str(at.get(what, what)), "--alternative-truth", kind,
                 "--alternative-amplitude", str(amp)]
    return argv


def own_digest() -> str:
    """One sha256 over the digests of met_arms.py and met_probe.py."""
    return hashlib.sha256("".join(sha256_path(HERE / n) for n in OWN_CODE).encode()).hexdigest()


def queue_lines(run_dir: Path, job: str) -> list[str]:
    """A job's queue: tab-separated id, arm, seconds, script, arguments. Each line carries ``own_digest``."""
    code = own_digest()
    lines = [f"# MET queue {job}: columns id, arm, seconds, script, arguments (longest first)",
             f"# declaration sha256 {DECLARATION_SHA256}"]
    for arm, t, s in job_tasks(job):
        argv = ["run", "--arm", arm, "--truth", t, "--stage", f"{run_dir}/stage.json", "--code", code,
                "--", *runner_argv(run_dir, arm, t, s)]
        lines.append("\t".join([task_id(arm, t, s), arm, str(TASK_S), "missed_event/met_probe.py", *argv]))
    return lines


def preflight(run_dir: Path, job: str) -> None:
    """Before a job writes anything: the pins, the inputs' lists, the queue, line for line, and for the dry job the
    manifest, the inputs themselves, and that Part B will be able to open its own and to publish its output."""
    P.check_pins(CODE_PINS, REPO)
    check_139()
    if job == "dry":
        check_manifest(read_json(run_dir / "manifest.json"))
    else:
        check_stage(read_json(run_dir / "stage.json"))
    if (run_dir / "queues" / f"{job}.tsv").read_text() != "\n".join(queue_lines(run_dir, job)) + "\n":
        raise Refused(f"the {job} queue is not the declared {N_TASKS[job]} tasks")
    if job == "dry":
        check_openable(partb_files())
        check_publish(run_dir)
        check_sources(SOURCES)


# ------------------------------------------------------------------------------------------- the checks of one run
def check_namespace(ns, arm: str, truth: str, run_dir: Path) -> str | None:
    """The refusal, decided on the runner's own parsed arguments (last value wins, abbreviations resolved)."""
    if getattr(ns, "config", None) != "R":
        return "every arm is built on configuration (e): --config must be R"
    if not (getattr(ns, "expectation", False) and getattr(ns, "no_nuisance", False)):
        return "the pseudo-data are noise-free: --expectation and --no-nuisance are required"
    if getattr(ns, "iters", None) != ITERS[arm]:
        return f"arm {arm} runs {ITERS[arm]} iterations, not {getattr(ns, 'iters', None)}"
    if getattr(ns, "capacity", None) is not None or getattr(ns, "mc_fraction", None) != "half":
        return "every arm keeps (e)'s capacity and unfolds with half of the simulation"
    a, _, b = (getattr(ns, "pseudo_seeds", None) or "").partition(":")
    if not (a.isdigit() and a == b):
        return "one declared split per task: --pseudo-seeds S:S"
    if (arm, truth, int(a)) not in set(all_tasks()):
        return f"({arm}, {truth}, seed {a}) is not a declared task"
    if getattr(ns, "estimator_seed", None) != 42 or getattr(ns, "threads", None) != 32:
        return "the estimator seed is 42 and the thread count 32, as in Tier 3"
    if getattr(ns, "tag", None) != f"met_{arm}_{truth}" or Path(ns.out) != run_dir / "runs" / arm / truth:
        return f"the product of this task is {run_dir}/runs/{arm}/{truth}/met_{arm}_{truth}_s{a}.npz"
    if ns.expect_npz_sha256 != pin_of("of_inputs_5d") or ns.expect_bkg_sha256 != pin_of("bkg_dump"):
        return "the expected input digests are not the 139.57 MeV files'"
    if str(getattr(ns, "hypothesis", "")) != HYPOTHESIS:
        return f"the hypothesis is {HYPOTHESIS}"
    alt = ALTERNATIVE[truth]
    if (alt is None) != (getattr(ns, "alternative", None) is None):
        return f"truth {truth} has {'no' if alt is None else 'an'} alternative"
    if alt is not None and (ns.alternative_truth, float(ns.alternative_amplitude)) != alt[1:]:
        return f"truth {truth} is {alt[1]} at amplitude {alt[2]}"
    return None


def check_files(ns, truth: str, copies: dict[str, Path]) -> dict[str, str | None]:
    """Every input is the staged copy, or the committed file, that carries its pin; returns the digests for the product.
    (The runner itself compares the event file and the background dump with the two expected digests.)"""
    alt = ALTERNATIVE[truth]
    files = {"bank_cv": (ns.bank / "cv.npz", pin_of("bank_cv")), "hypothesis": (ns.hypothesis, CODE_PINS[HYPOTHESIS])}
    if alt is not None:
        files["alternative"] = (ns.alternative, pin_of(alt[0]) if alt[0] in copies else CODE_PINS[alt[0]])
    where = {"of_inputs_5d": (ns.npz, copies["of_inputs_5d"]), "bkg_dump": (ns.bkg, copies["bkg_dump"]),
             "bank_cv": (ns.bank / "cv.npz", copies["bank_cv"]), "hypothesis": (ns.hypothesis, REPO / HYPOTHESIS)}
    if alt is not None:
        where["alternative"] = (ns.alternative, copies.get(alt[0], REPO / alt[0]))
    for role, (got, want) in where.items():
        if Path(got).resolve() != Path(want).resolve():
            raise Refused(f"{role}: {got} is not the staged or committed file")
    for role, (path, pin) in files.items():
        if sha256_path(Path(path)) != pin:
            raise Refused(f"{role}: {path} is not its pinned file ({pin[:12]}...)")
    return {"of_inputs_5d": ns.expect_npz_sha256, "bkg_dump": ns.expect_bkg_sha256, "alternative": None,
            **{role: pin for role, (_, pin) in files.items()}}


# ------------------------------------------------------------------------------------------- the product
_F, _K = "F", "K"
_SIDE_ARRAYS = {"n_{}": ("i", (_F,)), "wt_{}": ("f", (_F,)), "wtr_{}": ("f", (_F,)), "wtpull_{}": ("f", (_K, _F)),
                "n_off_{}": ("i", ()), "wt_off_{}": ("f", ()), "wtr_off_{}": ("f", ()), "wtpull_off_{}": ("f", (_K,))}
RUNNER_ARRAYS = {"xsec_flat": ("f", (_F,)), "xtrue_flat": ("f", (_F,))}
TRACE_ARRAYS = {
    **{k.format(s): v for s in MA.SIDES for k, v in _SIDE_ARRAYS.items()},
    "completeness": ("f", (_F,)), "flux": ("f", (14,)), "data_pot": ("f", ()), "n_nucleons": ("f", ()),
    "cell_of_fine": ("i", (_F,)),
    **{k: ("f", (_K, 16)) for k in ("X16_pull", "X16_push", "R16_pull", "R16_push", "miss_share16")},
    **{k: ("f", (16,)) for k in ("R16_D", "R16_true", "R16_prior")}, "reco_in_cells": ("f", (2,)),
    **{k: ("f", (_K,)) for k in ("norm_pull", "norm_push", "mean_fill_fail")},
    **{k: ("f", (_K, 2)) for k in ("clip_step1", "clip_step2")},
}
N_FINE = 14 * 16 * 7 * 7 * 6


def product_arrays(arm: str) -> dict:
    """Every array of an arm's product: name -> (i or f, shape)."""
    out = dict(RUNNER_ARRAYS)
    if arm != "B0u":
        out.update(TRACE_ARRAYS)
        if ITERS[arm] >= 5:
            out["xs_k5"] = ("f", (_F,))
    size = {_F: N_FINE, _K: ITERS[arm]}
    return {k: (kind, tuple(size.get(n, n) for n in shape)) for k, (kind, shape) in out.items()}


def array_problem(arrays, names, arm: str) -> str | None:
    want = product_arrays(arm)
    if set(names) != set(want):
        return f"the product's arrays are not the documented ones: {sorted(set(names) ^ set(want))}"
    for k, (kind, shape) in want.items():
        x = np.asarray(arrays[k])
        if x.shape != shape or x.dtype != (np.int64 if kind == "i" else np.float64) or not np.all(np.isfinite(x)):
            return f"{k} is not a finite {kind}8 array of shape {shape}"
    return None


# ------------------------------------------------------------------------------------------- one run
@contextmanager
def install(arm: str, truth: str, stage_rec: dict):
    """Rebind, for one invocation, the parse, the build, the unfold and the writer (module docstring)."""
    import s5c_pseudo
    import s5e_trace
    import s5n_pseudo
    import s5p_numerics
    if arm not in ARMS or truth not in ALTERNATIVE:
        raise Refused(f"unknown arm or truth: {arm!r}, {truth!r}")
    copies = check_stage(stage_rec)
    run_dir = Path(stage_rec["dest"]).parent
    state = {"inputs": None, "columns": None, "seed": None, "builds": 0, "unfolds": 0, "r_A": None, "trace": {},
             "evidence": None}
    saved = [(argparse.ArgumentParser, "parse_args", argparse.ArgumentParser.parse_args),
             (s5n_pseudo, "build_pseudo", s5n_pseudo.build_pseudo),
             (s5p_numerics, "unfold_one", s5p_numerics.unfold_one),
             (s5n_pseudo, "write_product", s5n_pseudo.write_product)]
    orig_parse, orig_build, orig_unfold, orig_write = (v for _, _, v in saved)
    # s5p_nullexp.main installs these through s5e_candidate and s5p_truths and never takes them out
    left = ("refine_params", "code_digests", "truth_weight", "TRUTHS")
    saved += [(s5n_pseudo, k, getattr(s5n_pseudo, k)) for k in left]

    def parse_args(self, args=None, namespace=None):
        ns = orig_parse(self, args, namespace)
        if hasattr(ns, "pseudo_seeds"):  # the runner's own parse
            why = check_namespace(ns, arm, truth, run_dir)
            if why:
                raise Refused(why)
            seed = int(ns.pseudo_seeds.split(":")[0])
            if (ns.out / f"{task_id(arm, truth, seed)}.npz").exists():
                raise Refused(f"the product of {task_id(arm, truth, seed)} exists")
            state["inputs"] = check_files(ns, truth, copies)
            state["columns"] = list(P.check_columns(Path(ns.npz)))
            state["seed"] = seed
        return ns

    def build_pseudo(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio=None, **kw):
        if kw.get("no_background") or kw.get("prior_matches_truth"):
            raise Refused("the runner asked for a development option this study does not declare")
        out = orig_build(inputs, bkg, truth_name, amplitude, split_key, pseudo_seed, ratio, **kw)
        r = np.asarray(s5n_pseudo.truth_weight(truth_name, inputs, amplitude, ratio), float)
        state["r_A"] = r[~s5c_pseudo.half_mask(inputs["MCgen"].shape[0], split_key)]
        state["builds"] += 1
        return out

    def unfold_one(exp, dtype, estimator_seed, threads, iters, unfold_fn=None):
        if unfold_fn is not None:
            raise Refused("unfold_one was given an unfold function: the arm's own is the only one")
        if state["r_A"] is None or len(state["r_A"]) != len(exp["MCgen"]):
            raise Refused("r was not captured on the unfolding half")
        state["unfolds"] += 1
        if arm == "B0u":
            return orig_unfold(exp, dtype, estimator_seed, threads, iters)
        feat, w_ref, ev = s5e_trace.measured_side(exp, estimator_seed, threads, None, dtype)
        unf_in = s5e_trace.unf_inputs(exp, feat, w_ref)
        rec = MA.MetRecorder(unf_in, state["r_A"], T._cell_matrix(), T._fine_map(), iters)
        xs, params, tracer = MA.traced_unfold(unf_in, rec, estimator_seed, threads, iters, arm, state["r_A"])
        state["trace"] = rec.arrays(tracer)
        state["evidence"] = {**tracer.evidence, "max_rel_close": rec.max_rel_close, "trace_checks": tracer.checks}
        return xs, {"refinement": ev, "estimator_params": params}

    def write_product(out, arrays, meta):
        if state["inputs"] is None:
            raise Refused("nothing is written: the runner's arguments were never checked")
        if state["builds"] != 1 or state["unfolds"] != 1:
            raise Refused(f"nothing is written: {state['builds']} builds, {state['unfolds']} unfolds")
        if (meta.get("refinement") or {}).get("ran") is not True:
            raise Refused("nothing is written: the background refinement did not run")
        arrays = {**arrays, **state["trace"]}
        why = array_problem(arrays, arrays, arm)
        if why:
            raise Refused(f"nothing is written: {why}")
        block = {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "arm": arm, "truth": truth,
                 "seed": state["seed"], "iters": ITERS[arm], "traced": arm != "B0u", "min_detected": MA.MIN_DETECTED,
                 "input_sha256": state["inputs"], "code_sha256": code_digests(), "input_columns": state["columns"],
                 "evidence": state["evidence"]}
        state["builds"] = state["unfolds"] = 0
        return orig_write(out, arrays, {**meta, "met": block})

    argparse.ArgumentParser.parse_args = parse_args
    s5n_pseudo.build_pseudo = build_pseudo
    s5p_numerics.unfold_one = unfold_one
    s5n_pseudo.write_product = write_product
    try:
        yield state
    finally:
        for mod, name, val in saved:
            setattr(mod, name, val)


def code_digests() -> dict[str, str]:
    here = {f"nd-unfolding/missed_event/{n}": sha256_path(HERE / n) for n in OWN_CODE}
    return {**CODE_PINS, **here}


def run(arm: str, truth: str, stage_json: Path, code: str, rest: list[str]) -> int:
    P.check_pins(CODE_PINS, REPO)
    if code != own_digest():
        raise Refused(f"{' or '.join(OWN_CODE)} is not the file this queue was written with")
    why = P.refuse_argv(rest)
    if why:
        raise Refused(why)
    import s5p_nullexp
    rec = read_json(stage_json)
    if Path(stage_json) != Path(rec["dest"]).parent / "stage.json":
        raise Refused(f"{stage_json} is not the stage record of its own run folder")
    with install(arm, truth, rec), esp.pvl_truth():
        return s5p_nullexp.main(list(rest))


# ------------------------------------------------------------------------------------------- the control checks
def _relative(a: np.ndarray, ref: np.ndarray) -> float:
    """The largest |a / ref - 1|; infinite where ref is 0 and a is not, or either is not finite."""
    a, ref = np.asarray(a, float), np.asarray(ref, float)
    on = ref != 0
    if a.shape != ref.shape or not (np.all(np.isfinite(a)) and np.all(np.isfinite(ref))) or np.any(a[~on] != 0):
        return float("inf")
    return float(np.max(np.abs(a[on] / ref[on] - 1.0))) if on.any() else 0.0


def product_path(runs: Path, arm: str, truth: str, seed: int) -> Path:
    return Path(runs) / arm / truth / f"{task_id(arm, truth, seed)}.npz"


def load_product(path: Path) -> tuple[dict, dict]:
    with open(path, "rb") as fh, np.load(fh, allow_pickle=False) as z:
        arrays = {k: np.asarray(z[k]) for k in z.files}
    return arrays, json.loads(str(arrays.pop("meta")))


def product_problem(p: dict, meta: dict, arm: str, truth: str, seed: int) -> str | None:
    """Why this file is not the product of this task, or None. ``meta`` is the runner's record, ``meta["met"]`` ours."""
    import s5c_pseudo
    m, alt = meta["met"], ALTERNATIVE[truth]
    pin = {"of_inputs_5d": pin_of("of_inputs_5d"), "bkg_dump": pin_of("bkg_dump"), "bank_cv": pin_of("bank_cv"),
           "hypothesis": CODE_PINS[HYPOTHESIS],
           "alternative": None if alt is None else CODE_PINS.get(alt[0]) or pin_of(alt[0])}
    want = {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "arm": arm, "truth": truth, "seed": seed,
            "iters": ITERS[arm], "traced": arm != "B0u", "min_detected": MA.MIN_DETECTED, "code_sha256": code_digests(),
            "input_sha256": pin, "input_columns": list(P.AXES)}
    runner = {"pseudo_seed": seed, "split_key": s5c_pseudo.split_key_for(seed), "iters": ITERS[arm], "config": "R",
              "capacity": None, "nuisance_draw": None, "development": {"expectation": True, "mc_fraction": "half"},
              "input_npz_sha256": pin["of_inputs_5d"], "bkg_dump_sha256": pin["bkg_dump"]}
    bad = [k for k, v in want.items() if m.get(k) != v]
    bad += [k for k, v in runner.items() if k not in meta or meta[k] != v]
    if meta["hypothesis"]["sha256"] != pin["hypothesis"]:
        bad.append("hypothesis")
    got = meta["alternative"] and tuple(meta["alternative"][k] for k in ("sha256", "truth", "amplitude"))
    if got != (alt and (pin["alternative"], *alt[1:])):
        bad.append("alternative")
    if meta["refinement"]["ran"] is not True:
        bad.append("refinement")
    if [e["num_threads"] for e in meta["estimator_params"]] != [32] * 3:
        bad.append("estimator_params")
    if not (_is_size(meta["seconds_unfold"]) and set(meta["code_sha256"])):
        bad.append("seconds_unfold or code_sha256")
    if bad:
        return f"the product's record differs in {bad}"
    return array_problem(p, p, arm) or evidence_problem(p, m["evidence"], arm)


def evidence_problem(p: dict, ev: dict | None, arm: str) -> str | None:
    """Whether the arm's record is complete: one finite number per iteration, and CA's count is the product's own."""
    if arm == "B0u":
        return None if ev is None else "an untraced product has no record"
    k = ITERS[arm]
    full = {"max_rel_oracle": arm in ("OD", "MO", "OP"), "max_abs_ca": arm == "CA",
            "fill_is_regressors": arm in MA.NEW_ARMS}
    for name, on in full.items():
        x = ev[name]
        if len(x) != (k if on else 0) or not np.all(np.isfinite(np.asarray(x, float))):
            return f"{name} is not one finite entry per iteration"
    if ev["trace_checks"] != dict.fromkeys(("step1_mc_weights", "step2_pull_weights"), k):
        return "Tier 3's checks did not run at every iteration"
    if not (_is_size(ev["max_rel_close"]) and np.isfinite(ev["max_rel_close"])):
        return "max_rel_close is not a finite number"
    kept = int(p["n_miss"][p["n_det"] < MA.MIN_DETECTED].sum() + p["n_off_miss"]) if arm == "CA" else None
    if ev["ca_missed_kept"] != kept or isinstance(ev["ca_missed_kept"], float):
        return "ca_missed_kept is not the product's own count"
    return None


def arm_deviation(p: dict, ev: dict, arm: str) -> tuple[float, bool]:
    """An arm's largest deviation from its own rule, from the run's record and again from the product's sums, off the
    grid too; and whether the regressor's value was kept at every iteration. A NaN stays a NaN, which fails."""
    if arm == "CA":
        on = (p["n_det"] >= MA.MIN_DETECTED) & (p["wt_miss"] > 0)
        again = np.abs(p["wtpull_miss"][:, on] / p["wt_miss"][on] - p["wtpull_det"][:, on] / p["wt_det"][on])
        dev = [*ev["max_abs_ca"], np.max(again, initial=0.0)]
    else:
        dev = list(ev["max_rel_oracle"])
        for s in {"OD": ("det",), "MO": ("miss",), "OP": MA.SIDES}[arm]:
            for pull, true in ((p[f"wtpull_{s}"], p[f"wtr_{s}"]), (p[f"wtpull_off_{s}"], p[f"wtr_off_{s}"])):
                dev.append(_relative(pull, np.broadcast_to(true, pull.shape)))
    return float(np.max(dev)), arm not in MA.NEW_ARMS or all(x is True for x in ev["fill_is_regressors"])


def sums_deviation(p: dict, ev: dict, arm: str) -> float:
    """The product's sums, turned into the sixteen cells, against Tier 3's own numbers: all events, and the missed ones
    alone. (Fine cells outside the sixteen have only the run's own check, ``max_rel_close``.)"""
    dev = [ev["max_rel_close"]]
    for i in range(ITERS[arm]):
        miss = MA.to_cells(p, p["wtpull_miss"][i])
        dev += [_relative(MA.to_cells(p, p["wtpull_det"][i] + p["wtpull_miss"][i]), p["X16_pull"][i]),
                _relative(miss, p["miss_share16"][i] * p["X16_pull"][i])]
    return float(np.max(dev))


# What each control compares, and its limit. All of them end in pass or fail and the largest deviation. Each one also
# needs every product it is about: a missing or refused product fails "product" and each control that needed it.
CONTROLS = {
    "product": 0.0,  # each file with its task (arm, truth, seed, iterations, hashes, arrays), and no file more
    "inputs-139": 0.0,  # each input's pin with the committed 139.57 MeV lists, and the ratio files' mass with 0.13957
    "same-estimator": 0.0,  # B0 traced with B0 untraced, GiBUU, 991000: the unfolded and true arrays, bit for bit
    "same-truth": 0.0,  # each arm's true array, counts and starting sums with B0's at its truth and split, bit for bit
    "OD": MA.ARM_TOL,  # detected w_pull with r, per event and per cell; missed new_w with the regressor's, bit for bit
    "CA": MA.ARM_TOL,  # missed with detected mean w_pull in supported cells; elsewhere new_w with the regressor's
    "MO-OP": MA.ARM_TOL,  # w_pull with r, on missed events (MO) and on all events (OP)
    "sums": MA.SUM_RTOL,  # the fine-cell sums with the events' totals and, in the 16 cells, with Tier 3's: all, missed
}


def controls(run_dir: Path, job: str) -> dict:
    """The controls that need no error quantity, on the dry job's products or on all 89. Section 6's others belong to
    the final reader: the nominal control, the fault test (on made-up files) and transfer + inherited + unsupported."""
    runs = Path(run_dir) / "runs"
    tasks = job_tasks("dry") + (job_tasks("main") if job == "main" else [])
    out = {c: {"pass": True, "checked": 0, "largest_deviation": 0.0, "failed": []} for c in CONTROLS}

    def note(control, what, dev, ok=True):
        c, dev = out[control], float(dev)
        c["checked"] += 1
        c["largest_deviation"] = max(c["largest_deviation"], dev if dev == dev else float("inf"))
        if not (ok and dev <= CONTROLS[control]):
            c["pass"] = False
            c["failed"].append(what)

    try:
        check_139()
        note("inputs-139", "inputs", 0.0)
    except Refused:
        note("inputs-139", "inputs", 0.0, ok=False)
    found = {str(f.relative_to(runs)) for f in runs.rglob("*") if f.is_file()}
    extra = found - {str(product_path(runs, *t).relative_to(runs)) for t in tasks}
    if extra:
        note("product", f"{len(extra)} files that no task writes", 0.0, ok=False)
    starting = (f"{k}{off}_{s}" for k in ("n", "wt", "wtr") for off in ("", "_off") for s in MA.SIDES)
    truth_keys = ("xtrue_flat", *starting)
    kept, b0 = 0, {}
    for t in sorted(tasks, key=lambda t: t[0] != "B0"):  # B0 first: the others are compared with it
        arm, truth, seed = t
        try:
            p, meta = load_product(product_path(runs, *t))
            why = product_problem(p, meta, *t)
        except Exception:  # noqa: BLE001  whatever is wrong with a file (missing, cut short, a field gone) fails it
            why = "missing or unreadable"
        note("product", task_id(*t), 0.0, ok=why is None)
        if why is not None:
            continue
        if arm == "B0":
            b0[truth, seed] = {k: p[k] for k in (*truth_keys, "xsec_flat")}
        ref = b0.get((truth, seed))
        keys = ("xsec_flat", "xtrue_flat") if arm == "B0u" else truth_keys
        if arm != "B0":
            name = "same-estimator" if arm == "B0u" else "same-truth"
            if ref is None:
                note(name, task_id(*t), float("inf"))
            else:
                note(name, task_id(*t), max(_relative(p[k], ref[k]) for k in keys),
                     ok=all(T.same(p[k], ref[k])["pass"] for k in keys))
        if arm == "B0u":
            continue
        ev = meta["met"]["evidence"]
        if arm != "B0":
            dev, whole = arm_deviation(p, ev, arm)
            note(arm if arm in MA.NEW_ARMS else "MO-OP", task_id(*t), dev, ok=whole)
            kept += ev["ca_missed_kept"] if arm == "CA" else 0
        note("sums", task_id(*t), sums_deviation(p, ev, arm))
    n = {a: sum(t[0] == a for t in tasks) for a in ARMS}
    needed = {"product": len(tasks), "inputs-139": 1, "same-estimator": n["B0u"], "OD": n["OD"], "CA": n["CA"],
              "MO-OP": n["MO"] + n["OP"], "sums": len(tasks) - n["B0u"], "same-truth": len(tasks) - n["B0u"] - n["B0"]}
    for c, v in out.items():
        v["pass"] = v["pass"] and v["checked"] >= needed[c] > 0
    out["CA"]["missed_kept"] = kept  # a count; the weight they hold is in the product, for the one read
    return {"schema": SCHEMA, "declaration_sha256": DECLARATION_SHA256, "job": job, "tasks": len(tasks),
            "controls": out, "pass": all(v["pass"] for v in out.values())}


# ------------------------------------------------------------------------------------------- the gate
def project(now: float, t0: float, queue, rec: dict) -> dict:
    """The job's time so far plus its projected remainder on one node: an arm runs at its measured mean, an arm
    without one at its queue seconds."""
    acc: dict[str, list[float]] = {}
    for tid, r in rec.items():
        if "start" in r and "end" in r:
            acc.setdefault(tid.split("_")[1], []).append(r["end"] - r["start"])
    rates = {a: sum(v) / len(v) for a, v in acc.items()}
    busy, waiting = [], []
    for tid, arm, secs in queue:
        r = rec.get(tid, {})
        if "end" not in r:
            est = rates.get(arm, secs)
            if "start" in r:
                busy.append(max(0.0, est - (now - r["start"])))
            else:
                waiting.append(est)
    wall = max(0.0, now - t0) + P.pack(waiting, LANES, busy)
    return {"projected_h": wall / 3600, "seconds": {k: round(v, 3) for k, v in sorted(rates.items())},
            "unmeasured": sorted({arm for _, arm, _ in queue} - set(rates))}


def gate(task: str, queue_path: Path, log: Path, t0: float, limit_h: float, job: str, now: float | None = None) -> int:
    """0: start the task (its start is recorded). 4: it already ended: skip it. 3: stop; nothing further starts."""
    now = time.time() if now is None else now
    stop = log / "STOP"
    if stop.exists():
        return 3
    if (log / f"{task}.end").exists():
        return 4
    queue = P.read_queue(queue_path)
    p = project(now, t0, queue, P.read_log(log))
    unmeasured = [a for a in p["unmeasured"] if a not in PRICED_ONLY]
    why = None
    if task not in {t for t, _, _ in queue}:
        why = f"task {task} is not in the queue"
    elif job == "main" and unmeasured:
        why = f"arms {unmeasured} have no time from the dry run: nothing starts on an assumed one"
    elif p["projected_h"] > GATE_FRACTION * limit_h:
        why = (f"projected {p['projected_h']:.2f} h exceeds {GATE_FRACTION} x the job's limit {limit_h} h: stopped "
               f"before this launch; reprice to the director with the measured times")
    if why:
        esp.write_stop(stop, json.dumps({"reason": why, "task": task, **p}, indent=1) + "\n")
        return 3
    tmp = log / f"{task}.start.tmp"
    tmp.write_text(f"{now}\n")
    tmp.replace(log / f"{task}.start")
    return 0


# ------------------------------------------------------------------------------------------- Part B's arguments
def partb_argv(run_dir: Path) -> list[str]:
    """met_partb.py and its five arguments. Refuses unless the program is its pin, and the event file and the bank's
    cv.npz theirs (the 134 weight files are met_partb.py's to check, against inputs-139.json)."""
    P.check_pins(CODE_PINS, REPO)
    check_139()
    check_sources([e for e in SOURCES if e["role"] in ("of_inputs_5d", "bank_cv")])
    return [str(HERE / "met_partb.py"), EVENT_FILE, BANK, str(REPO / INPUTS_139), str(REPO / H2_DEFINITION),
            str(run_dir / "partb" / "met_partb.npz")]


# ------------------------------------------------------------------------------------------- main
def _write_new(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "x") as fh:
        fh.write(text)


def _main(argv: list[str]) -> int:
    cmds = ("run", "tasks", "manifest", "preflight", "stage", "verify-stage", "gate", "controls",
            "partb-argv", "price", "limit")
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])
    if cmd not in cmds:
        raise Refused(f"the command is one of {', '.join(cmds)}")
    ap = argparse.ArgumentParser(prog=f"met_probe.py {cmd}", allow_abbrev=False)
    if cmd == "run":
        if "--" not in rest:
            raise Refused("run needs -- and the runner's arguments")
        i = rest.index("--")
        ap.add_argument("--arm", choices=ARMS, required=True)
        ap.add_argument("--truth", choices=tuple(ALTERNATIVE), required=True)
        ap.add_argument("--stage", type=Path, required=True)
        ap.add_argument("--code", required=True)
        a = ap.parse_args(rest[:i])
        return run(a.arm, a.truth, a.stage, a.code, rest[i + 1:])
    if cmd == "price":
        for j, v in price().items():
            say(job=j, **v)
        return 0
    if cmd == "limit":
        ap.add_argument("job", choices=tuple(JOB_LIMIT_H))
        minutes = round(JOB_LIMIT_H[ap.parse_args(rest).job] * 60)
        print(f"{minutes // 60}:{minutes % 60:02d}:00")
        return 0
    if cmd == "gate":
        for opt in ("--queue", "--log"):
            ap.add_argument(opt, type=Path, required=True)
        for opt in ("--t0", "--limit-h"):
            ap.add_argument(opt, type=float, required=True)
        ap.add_argument("--task", required=True)
        ap.add_argument("--job", choices=JOBS, required=True)
        a = ap.parse_args(rest)
        return gate(a.task, a.queue, a.log, a.t0, a.limit_h, a.job)
    ap.add_argument("--run-dir", type=Path, required=True)
    if cmd in ("preflight", "controls"):
        ap.add_argument("--job", choices=JOBS, required=True)
    if cmd == "controls":
        ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(rest)
    d = a.run_dir
    if not d.is_absolute():
        raise Refused("--run-dir is an absolute path")  # the runner's working folder is the deploy, not the caller's
    if cmd == "tasks":
        texts = {j: "\n".join(queue_lines(d, j)) + "\n" for j in JOBS}
        for j, text in texts.items():
            _write_new(d / "queues" / f"{j}.tsv", text)
        say(queued={j: N_TASKS[j] for j in JOBS})
    elif cmd == "manifest":
        check_139()
        _write_new(d / "manifest.json", json.dumps(manifest(), indent=1) + "\n")
    elif cmd == "preflight":
        preflight(d, a.job)
    elif cmd == "stage":
        m = read_json(d / "manifest.json")
        check_manifest(m)
        rec = {**P.stage(m["files"], d / "stage"), "declaration_sha256": DECLARATION_SHA256}
        _write_new(d / "stage.json", json.dumps(rec, indent=1) + "\n")
        say(staged=len(rec["files"]))
    elif cmd == "verify-stage":
        rec = read_json(d / "stage.json")
        check_stage(rec)
        P.verify_stage(rec)
    elif cmd == "partb-argv":
        print("\n".join(partb_argv(d)))
    elif cmd == "controls":
        res = controls(d, a.job)
        _write_new(a.out, json.dumps(res, indent=1) + "\n")
        for name, c in res["controls"].items():
            say(control=name, **{**c, "failed": len(c["failed"])})
        say(job=a.job, tasks=res["tasks"], **{"pass": res["pass"]})
        return 0 if res["pass"] else 1
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        return _main(argv)
    except Refused as e:
        print(f"refusing: {e}", file=sys.stderr)
        return 2
    except OSError as e:
        if argv[:1] == ["run"]:  # an unfold's own failure keeps its traceback, in the task's log
            raise
        print(f"refusing: {type(e).__name__}: {e.filename}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
