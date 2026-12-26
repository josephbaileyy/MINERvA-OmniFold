"""The FINAL-MEMBERS job (ENSEMBLE §6; the director's assignment R3 and rulings, 2026-12-10): limitation-resolver's
members of the final same-code pilot, m5, m6, m7 (each with --class), m7b and m7g, plus the run-period member P
(``5b_ALL_b-_j-``, class C_PL,5D, ruling R2). It runs on pilot-c's node code UNCHANGED (``../pilot-c-20261209/
run_pilot_c.py``, ``sbatch_c.sh``, and the pilot's ``pilot_refs.py``), with the rows of
``../repilot-lr-20261209/tables/final-members.json`` in place. This generator writes only what must differ. Each file is
derived from a pilot-c file by exact substitutions whose counts it asserts:

* ``tables/carrier-members.json`` from pilot-c's ``tables/pilot-members.json``: its table step (m1's argv, 18 s in
  62947820) and fence, with NO attempts. ``run_pilot`` needs exactly one table entry and one fence per job, and
  final-members.json has neither. The fifth input root is added (below).
* ``tables/smoke-final.json`` from final-members.json: m5, m6 and m7g only, m7g moved from wave 3 to wave 2, so the
  smoke is one wave. m7 and m7b run pilot-c's m7 code path, which pilot-c's smoke and submit passed.
* ``tables/period-members.json`` and ``tables/attempts/mP/argv.json``, ONLY from cov2d's stage receipt as HEAD's
  blob (``P_RECEIPT_REL``, PERIOD-STAGE-SPEC.md), which must hash to ``P_RECEIPT_SHA`` and is bound in the login's
  SUMS. Without it they are not written, and the P modes STOP at login. P's table entry is its own table step (from
  P's argv), with the fence; the wrapper's make-table code pins must hold at P's producer. P's argv is the child argv
  that ``fd_ct_period_inputs.run_unfold`` itself builds, the launcher loaded from the 5B deploy's blob, from HEAD's
  ``check_ALL.json`` and the 5B step row (``5b-inputs-steps.tsv:6``), with its process and file effects stubbed
  (ruling R2). The receipt's paths are then re-pointed to the staged copies, and ``--out`` becomes
  ``$OUT/product``, as m1's is; the result must equal HEAD's B-roster child line (``drafts/B-roster.txt:27``) so
  re-pointed. Its code digests and input pins come from the staged reference's META row. Every ``*.py`` digest
  must hash so at the 5B deploy commit.
* ``check_input_roots_f.py`` from pilot-c's ``check_input_roots.py``: ROOTS gains
  ``ensemble-stage-20261208/inputs-periods``. Every ensemble_data entry of this job carries the five roots.
* ``login_f.sh`` from pilot-c's ``login_c.sh``:
  - modes ``submit`` (m5-m7g + carrier), ``submit-p`` (m5-m7g + P), ``p-only`` (P alone; the director: run it
    alone if ``submit`` has passed), ``smoke`` (m5, m6, m7g + carrier) and ``smoke-p`` (P alone);
  - each mode has its own PW and enspilotf* job prefix;
  - the producer clones include each table entry's producer commit, not only the attempts' (a guard: in these
    rosters m6 runs at the carrier's producer, so pilot-c's rule would also deploy it, but no roster depends on that);
  - the input-root check is this package's;
  - the bound heredoc is at THIS checkout.
* ``fetch_f.sh`` from pilot-c's ``fetch_c.sh``: the five kinds select the PW.
* ``connect_f.sh`` from pilot-c's ``connect_c.sh``:
  - the modes;
  - a submit needs the committed ``smoke-pass.txt`` to hold a line ``<kind> PASS M=<the same M>`` for each kind
    its roster needs: ``submit`` needs smoke, ``p-only`` needs smoke-p, ``submit-p`` needs both;
  - the blinding scan covers this package's tables and final-members.json.

The SPARSE DEPLOY (DIR-RULING-F0-REVAL-INODES-1220 (B); the design is DIR-OK-SPARSE-DEPLOY-DESIGN-1220's, as
arrays-a's login has it): ``sparse_login`` turns login_f's full clone and full producer worktrees into cone-mode sparse
checkouts. git must be 2.36 or later; the CONE blocks are the exact bytes of ``deploy-cone-wrapper.txt`` and
``deploy-cone-producer.txt`` (both bound); the wrapper is cloned ``--no-checkout`` and each producer worktree added
``--no-checkout``, each given its OWN cone (``sparse-checkout set --cone --no-sparse-index --stdin``) before its
checkout; ``sparse-checkout list`` must equal the cone and ``index.sparse`` be false; after the bound check the CONE
blocks must equal the clone's cone files; the deploy's inodes (``find "$DD" -xdev | wc -l``) must be at most
``DEPLOY_INODE_CAP``, before the presubmit, the preflight and any sbatch. Only this package's own login is made sparse:
a consumer that repoints LOGIN (make_ms) keeps its full clone.

The EXACT COPY (the director, 2026-12-24; ``smoke-r`` and ``submit-r`` only, the other modes keep their folders): git copies
by the patterns of ``deploy-exact-patterns.tsv`` (``sparse-checkout set --no-cone``), at most ``EXACT_CAP`` inodes, and
before the presubmit the login finds every file of ``deploy-exact-needs.tsv`` in the wrapper and in each producer, or stops
with the names. ``sparse-deploy-20261220/make_exact_copy.py`` derives both files; both are bound.

The RE-VALIDATION modes (DIR-RULING-F0-SAMECODE-REF-1220 (i), 2026-12-20): ``smoke-r`` and ``submit-r`` rerun m5, m6
and m7 (the F0 class's three writers, s5p_nullexp, s5n_pseudo and pvl_unfold) at the M they are launched at, in
fresh PWs, so that each writer has a PASSING 135 validation at the code the F0 members ran (ens_capture.py
5bd80211, the final pilot's being fde4651f). Their table ``tables/reval-members.json`` is final-members.json's m5,
m6 and m7 rows, unchanged, and m4e (DIR-RULING-F0-ROLE-1220: C-SAMECODE is per writer AND role, and m5 runs
s5p_nullexp in role null where F0 row 4 runs it in role expectation): F0 row 4's first member, built by ``row4()``
from F0's pinned table in m5's shape. All four are wave 2 (one wave), with the carrier. ``submit-r`` needs
``smoke-r PASS`` at the same M, as ``submit`` needs ``smoke``, and in addition its RESULT: the launcher runs
``check_reval.py`` (the pass rule; this generator fills its two pins) on the cited receipt. Their PASS run records are C-SAMECODE's per-(writer,
role) reference (f0-class-verify-20261219/samecode-validation.json).

``--check`` writes nothing and exits 1 if any file would change. Run from the repository checkout:

    python3 -I -B make_final_c.py [--check]
"""
import argparse
import ast
import copy
import hashlib
import importlib.util
import json
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import types
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
PC, PILOT, REPILOT = ENS / "pilot-c-20261209", ENS / "pilot-20261208", ENS / "repilot-lr-20261209"
REPO = HERE.parents[6]
REL, PCREL, PREL = (p.relative_to(REPO).as_posix() for p in (HERE, PC, PILOT))
ND = REPO / "nd-unfolding"
ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"
WRAPPER = "nd-unfolding/ensemble/ensemble_data.py"
STAGE = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
PERIODS_ROOT = f"{STAGE}/inputs-periods"
FINAL = REPILOT / "tables/final-members.json"
FINAL_ROSTER = ("m5", "m6", "m7", "m7b", "m7g")
SMOKE_ROSTER = ("m5", "m6", "m7g")
REVAL_ROSTER = ("m5", "m6", "m7", "m4e")   # the re-validation: one member per F0 (writer, role) (DIR-RULING-F0-SAMECODE-
#                                            REF-1220; m4e, row 4's s5p_nullexp in role expectation: DIR-RULING-F0-ROLE-1220)
#: m4e's source (DIR-RULING-F0-ROLE-1220): F0's own row-4 member f0r4-1 in eav139's committed table (the pin
#: f0-class-verify's verify_f0_class.F0_MEMBERS_SHA holds), its reference at SHA256SUMS.f0b's line, that manifest at the
#: table's own source pin
F0_MEMBERS = ENS / "f0-20261213/gates/tables/f0-members.json"
F0_MEMBERS_SHA = "75d86a1a25afb16b9bbae748ae874fb9f0d0eacc968d5f2d06ea9eb350da1c29"
ROW4_NAME, ROW4_PKEY, ROW4_F0B_LINE = "f4_genie_cv_half_s970000", "f0r4-1", 8466
ROW4_FLAGS = ("--no-nuisance", "--expectation", "--mc-fraction", "half")   # s3r-f4b-tasks.tsv:2, after --tag
P_ATTEMPT = "mP"

# P, the run-period member (ruling R2; PERIOD-STAGE-SPEC.md)
P_NAME, P_TAG, P_PAIRS = "5b_ALL_b-_j-", "5b_ALL", "-:-"
P_REF_SHA = "573effcbb1f7b350c55fba89fe007066df2dd01dc4ae665d2d55cfbda3192bab"   # RELEASE-MANIFEST.tsv:334
P_PRODUCER = "2c96065956d59b29a1ec0e7c611d52536f92a785"   # FD-CT-5B-REPORT.md:63, the 5B deploy
CT5B = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b"
CHECK_ALL = f"{CT5B}/run/inputs/check_ALL.json"
STEP_TSV, STEP_LINE = f"{CT5B}/5b-inputs-steps.tsv", 6
STAGED_P = {"lat_npz": f"{PERIODS_ROOT}/lat_ALL.npz", "lat_bkg": f"{PERIODS_ROOT}/lat_ALL_bkg.npz",
            "reference": f"{PERIODS_ROOT}/{P_NAME}.npz"}
STAGED_SHA = {"lat_npz": "6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f",
              "lat_bkg": "a52b8069e6b92eddcab003507dde67d1fb84c5cb5d6f4abe4f25680fcf37f1ef",
              "reference": P_REF_SHA}
#: cov2d's stage receipt (run/period-stage-20261210 @ ab9fc716, merged here; DIR-GO-PERIODSTAGE-20261210). It is read
#: from HEAD's blob only, must hash to P_RECEIPT_SHA, and is bound in the login's SUMS like every generated file.
P_RECEIPT_REL = f"{REL}/period-stage-20261210/run-20261210T223530Z/RECEIPT.txt"
P_RECEIPT_SHA = "e9875c582df5a9946ed15ab67d2725a99601b33f07a5a50fdbde573a7e327d6d"
LAUNCHER_REL = "nd-unfolding/fd_ct_period_inputs.py"   # loaded from the 5B deploy's blob, not the working tree
B_ROSTER_REL, B_ROSTER_LINE = f"{ENS.relative_to(REPO).as_posix()}/drafts/B-roster.txt", 27
#: the two anchors' texts, pinned (delta read 1, finding 1: HEAD's step row and B-roster line could drift together)
STEP_ROW_SHA = "dfe47e84d1b902f2dcbd5ca7b9bbec90db8970ab58eec73cf0c620964797f603"
B_ROSTER_LINE_SHA = "a50090625523d7a47cb5ffcf3a06cbdb095e504fe17958267d589faed06461b5"
#: the producer parameters the reference's META attests, checked against P's argv (same finding)
META_PARAMS = {"--config": "config", "--iters": "iters", "--construction": "construction",
               "--estimator-seed": "estimator_seed", "--threads": "threads"}
PRESUB = HERE / "check_presubmit_f.py"
SMOKE_CHECK = HERE / "check_smoke_receipt_f.py"
ESS_CAPTURE = "nd-unfolding/ess_e/ess_capture.py"      # evw.ess: the wrapper's CODE_SHA for the table step
TABLE_CODE = ("s5e_trace.py", "s5p_stage1_inspect.py", "xsec_nd.py")   # ensemble_data.py make-table's hash_pin set

MODES = {   # mode: (job prefix, PW, roster, the tables key, QOS, reservation node-h, TL, the smoke kinds a submit needs)
    "submit":   ("enspilotf",   "ensemble-final-20261211",         FINAL_ROSTER, "SUBMIT",  "regular", "2.0", "01:00:00", ("smoke",)),
    "submit-p": ("enspilotfp",  "ensemble-final-p-20261211",       FINAL_ROSTER + (P_ATTEMPT,), "SUBMITP", "regular", "2.0", "01:00:00", ("smoke", "smoke-p")),
    "p-only":   ("enspilotfo",  "ensemble-final-ponly-20261211",   (P_ATTEMPT,), "PONLY",  "regular", "2.0", "01:00:00", ("smoke-p",)),
    "smoke":    ("enspilotfs",  "ensemble-final-smoke-20261211",   SMOKE_ROSTER, "SMOKE",   "debug",   "1.0", "00:30:00", ()),
    "smoke-p":  ("enspilotfsp", "ensemble-final-smoke-p-20261211", (P_ATTEMPT,), "SMOKEP",  "debug",   "1.0", "00:30:00", ()),
    "submit-r": ("enspilotfr",  "ensemble-final-reval-20261220",   REVAL_ROSTER, "SUBMITR", "regular", "2.0", "01:00:00", ("smoke-r",)),
    "smoke-r":  ("enspilotfsr", "ensemble-final-smoke-reval-20261220", REVAL_ROSTER, "SMOKER", "debug", "1.0", "00:30:00", ()),
}
OUTROOT = "/Users/josephbailey/lr-data/ensemble-final"
CARRIER, SMOKE_FINAL = HERE / "tables/carrier-members.json", HERE / "tables/smoke-final.json"
REVAL = HERE / "tables/reval-members.json"
PERIOD, P_ARGV = HERE / "tables/period-members.json", HERE / f"tables/attempts/{P_ATTEMPT}/argv.json"
ROOTS_F = HERE / "check_input_roots_f.py"
LOGIN, FETCH, LAUNCHER = HERE / "login_f.sh", HERE / "fetch_f.sh", HERE / "connect_f.sh"
#: the sparse deploy (DIR-RULING-F0-REVAL-INODES-1220 (B)): this package's own login only (make_ms repoints LOGIN)
SPARSE_LOGIN = HERE / "login_f.sh"
CONE_W, CONE_P = HERE / "deploy-cone-wrapper.txt", HERE / "deploy-cone-producer.txt"
#: the measured worst mode deploy + 30%, rounded up to the thousand: submit-p, 28520 inodes at c0ecdaf1
#: (sparse-deploy-20261220/receipts/measure-c0ecdaf113b4026dcbc2529f06e1368669bef04d.txt); 28520 x 1.3 = 37076
DEPLOY_INODE_CAP = 38000
DEPLOY_CAP_NOTE = ("the sparse deploy (wrapper + producer worktrees) at most: 28520",
                   "(submit-p: wrapper 9141 + 4 producers) at c0ecdaf1 (sparse-deploy-20261220/receipts), +30%,",
                   "rounded up; more: STOP")
#: the exact copy of the two re-validation modes, and its cap (make_exact_copy.CAP)
EXACT_MODES, EXACT_CAP = ("smoke-r", "submit-r"), 2033
EXACT_P, EXACT_N = HERE / "deploy-exact-patterns.tsv", HERE / "deploy-exact-needs.tsv"
#: the re-validation's pass rule, which submit-r's gate runs on smoke-r's receipt
CHECK_REVAL = HERE / "check_reval.py"
HEX40, HEX64 = re.compile(r"[0-9a-f]{40}"), re.compile(r"[0-9a-f]{64}")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pilot_fill = load("pilot_fill_pins", PILOT / "fill_pins.py")
pc_make = load("pilot_c_make", PC / "make_pilot_c.py")
render_power = load("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")


def sha(path_or_bytes):
    b = path_or_bytes if isinstance(path_or_bytes, bytes) else Path(path_or_bytes).read_bytes()
    return hashlib.sha256(b).hexdigest()


def subst(src, pairs, name):
    for old, new, count in pairs:
        n = src.count(old)
        if n != count:
            raise SystemExit(f"REFUSED: {name}: {old!r} occurs {n} times, not {count}")
        src = src.replace(old, new)
    return src


def dump(doc):
    return (json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()


def git_show(rev, path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"], capture_output=True, check=True).stdout


# --------------------------------------------------------------------------------------------- the input roots

def roots_src():
    old = pc_make.roots_check.ROOTS
    if old != [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]:
        raise SystemExit(f"REFUSED: pilot-c's ROOTS are {old}")
    return subst((PC / "check_input_roots.py").read_text(), [
        ('"""The combined re-pilot\'s --input-root check (codex lane B, REPORT-11; the director\'s binding list, 2026-12-09).\n',
         '"""GENERATED by final-members-20261210/make_final_c.py from pilot-c-20261209/check_input_roots.py: ROOTS gains\n'
         'the period member\'s stage root (inputs-periods, PERIOD-STAGE-SPEC.md), so "the four stage roots" below are five;\n'
         'nothing else differs.\n\n'
         'The combined re-pilot\'s --input-root check (codex lane B, REPORT-11; the director\'s binding list, 2026-12-09).\n', 1),
        ('ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]\n',
         'ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux", f"{STAGE}/inputs-periods"]\n', 1),
    ], "check_input_roots.py")


def with_fifth_root(cmd, label):
    """pilot-c's four --input-root pairs, then the fifth, before --producer-repo."""
    four = [x for r in pc_make.roots_check.ROOTS for x in ("--input-root", r)]
    i = cmd.index("--producer-repo") if cmd.count("--producer-repo") == 1 else -1
    if cmd[0] != ENTRY or i < len(four) or cmd[i - len(four):i] != four:
        raise SystemExit(f"REFUSED: {label}: not an ensemble_data command with the four stage roots before --producer-repo")
    return cmd[:i] + ["--input-root", PERIODS_ROOT] + cmd[i:]


# --------------------------------------------------------------------------------------------- the tables

def carrier():
    pm = json.loads((PC / "tables/pilot-members.json").read_text())
    if pm.get("schema") != "ensemble-pilot-tables/1" or not pm.get("table") or not pm.get("fence"):
        raise SystemExit("REFUSED: pilot-c's pilot-members.json has no table entry or fence")
    doc = copy.deepcopy(pm)
    doc["attempts"] = []
    doc["table"]["cmd"] = with_fifth_root(pm["table"]["cmd"], "the carrier's table step")
    doc["note"] = (f"GENERATED by {REL}/make_final_c.py from {PCREL}/tables/pilot-members.json: its table step "
                   "(m1's argv) and fence with NO attempts, the one table entry and fence run_pilot needs for the "
                   "rosters without P; the fifth --input-root (inputs-periods) is inserted before --producer-repo.")
    return dump(doc)


def smoke_final():
    fm = json.loads(FINAL.read_text())
    got = [(a["attempt"], a["wave"]) for a in fm["attempts"]]
    if got != [("m5", 2), ("m6", 2), ("m7", 2), ("m7b", 3), ("m7g", 3)] or fm.get("table") or fm.get("fence"):
        raise SystemExit(f"REFUSED: final-members.json's attempts and waves are {got}, or it carries a table or fence")
    doc = copy.deepcopy(fm)
    doc["attempts"] = [a for a in doc["attempts"] if a["attempt"] in SMOKE_ROSTER]
    for a in doc["attempts"]:
        if a["attempt"] == "m7g":
            a["wave"] = 2
    doc["note"] = (f"GENERATED by {REL}/make_final_c.py from {REPILOT.relative_to(REPO).as_posix()}/tables/"
                   "final-members.json: attempts m5, m6 and m7g only, m7g moved from wave 3 to wave 2 (the smoke is "
                   "one wave); nothing else differs.")
    return dump(doc)


def opt(cmd, name):
    """the value after ``name`` in an argv; refuses unless it occurs exactly once"""
    at = [i for i, t in enumerate(cmd) if t == name]
    if len(at) != 1 or at[0] + 1 >= len(cmd):
        raise SystemExit(f"REFUSED: {name} occurs {len(at)} times in an argv, not once with a value")
    return cmd[at[0] + 1]


def row4(m5):
    """m4e (DIR-RULING-F0-ROLE-1220): F0 row 4's first member, f0r4-1 (s5p_nullexp, role expectation), in m5's shape.
    From m5, the same writer at the same staged inputs: the staging, every read (the wrapper pins --bank and
    --detector-dir as whole directories, so --no-nuisance opening fewer of them changes no pin), the hypothesis and
    the HPSS tar (SHA256SUMS.f0b lists both references). From F0's row: the reference (its digest at
    SHA256SUMS.f0b:8466, its bytes), the producer commit, the seed cut to one, the tag and the expectation flags. Every
    other writer option of F0's argv must equal m5's AT F0'S RESOLUTION BASE, or this refuses: F0's stage root is m5's
    STAGE, and a relative path is the wrapper checkout {W} (f0_gates.job runs each member with cwd=wrapper_root,
    f0_gates.py:887). One difference is admitted: m5's {PROD}/<path> where F0 reads {W}/<path>. m4e then takes F0's
    {W}/<path>, in its cmd and its reads, and the file's bytes at this checkout must be the read's digest
    (DIR-RULING-M4E-HYPOTHESIS-ROOT-1220: #2452 copied m5's {PROD}/ hypothesis, which m4e's producer 66cf3129 lacks)."""
    raw = F0_MEMBERS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != F0_MEMBERS_SHA:
        raise SystemExit(f"REFUSED: {F0_MEMBERS.relative_to(REPO)} is not at {F0_MEMBERS_SHA}")
    f0 = json.loads(raw)
    rows = [m for m in f0["members"] if m["name"] == ROW4_NAME]
    if len(rows) != 1:
        raise SystemExit(f"REFUSED: f0-members.json has {len(rows)} members named {ROW4_NAME}, not one")
    r = rows[0]
    ref = r["reference"]
    if ((r["pkey"], r["class"], r["row"], r["writer"]) != (ROW4_PKEY, "f0r4", 4, "s5p_nullexp")
            or r["wrapper"] != "nd-unfolding/ensemble/ens_s5p_nullexp.py" or ref["f0b_line"] != ROW4_F0B_LINE):
        raise SystemExit(f"REFUSED: f0-members.json's {ROW4_NAME} is not row 4's f0r4-1 s5p_nullexp member")
    src = f0["sources"]["f0b_sums"]
    sums = (REPO / src["path"]).read_bytes()
    if hashlib.sha256(sums).hexdigest() != src["sha256"]:
        raise SystemExit(f"REFUSED: {src['path']} is not at f0-members.json's pin {src['sha256']}")
    lines = sums.decode().split("\n")
    if lines[ROW4_F0B_LINE - 1] != f"{ref['sha256']}  {ref['original']}":
        raise SystemExit(f"REFUSED: SHA256SUMS.f0b:{ROW4_F0B_LINE} is not {ROW4_NAME}'s reference")
    tape = m5["reference_tape"]
    if f"{tape['sha256']}  /{tape['member']}" not in lines:
        raise SystemExit("REFUSED: m5's reference is not in SHA256SUMS.f0b: the two do not share its tar")
    argv = r["argv"]
    fw, mw = argv[argv.index("--") + 1:], m5["cmd"][m5["cmd"].index("--") + 1:]
    if fw[-len(ROW4_FLAGS) - 2:-2] != list(ROW4_FLAGS) or fw[-2] != "--out":
        raise SystemExit(f"REFUSED: F0's argv does not end {' '.join(ROW4_FLAGS)} --out")
    def based(v):        # an F0 option value where F0's job resolves it, in m5's placeholders
        if v.startswith(f0["root"] + "/"):
            return STAGE + "/" + v[len(f0["root"]) + 1:]
        if "/" in v and not v.startswith(("/", "{", "-")):
            return "{W}/" + v                   # relative: F0's cwd, the wrapper checkout
        return v
    rebased = {}
    for name in sorted({t for t in fw + mw if t.startswith("--")} - {"--out", "--pseudo-seeds", "--tag", *ROW4_FLAGS}):
        fv, mv = opt(fw, name), opt(mw, name)
        bv = based(fv)
        if bv == mv:
            continue
        if mv.startswith("{PROD}/") and bv == "{W}/" + mv[len("{PROD}/"):]:
            rebased[name] = (mv, bv)            # the same path, read where F0 read it, not in m5's producer
            continue
        raise SystemExit(f"REFUSED: F0 row 4's {name} {fv!r} is not m5's {mv!r}")
    first, last = opt(fw, "--pseudo-seeds").split(":")
    if first != last:
        raise SystemExit(f"REFUSED: F0's row-4 argv runs seeds {first}:{last}, not one")
    if f"{opt(fw, '--tag')}_s{first}.npz" != r["product"]:
        raise SystemExit(f"REFUSED: F0's argv does not make {r['product']}")
    a = copy.deepcopy(m5)
    cmd = a["cmd"]
    cmd[cmd.index("--code-reference") + 1] = "{REF}/" + ref["original"].lstrip("/")
    cmd[cmd.index("--pseudo-seeds") + 1] = f"{first}:{first}"
    cmd[cmd.index("--tag") + 1] = opt(fw, "--tag")
    cmd[cmd.index("--out"):cmd.index("--out")] = list(ROW4_FLAGS)
    for name, (old, new) in sorted(rebased.items()):
        cmd[cmd.index(name) + 1] = new
        if old not in a["reads"]:
            raise SystemExit(f"REFUSED: m5's {name} {old} is not one of its reads")
        digest = a["reads"].pop(old)
        if sha(REPO / new[len("{W}/"):]) != digest:
            raise SystemExit(f"REFUSED: {new} at this checkout is not m5's read digest {digest}")
        a["reads"][new] = digest
    a.update(attempt="m4e", member="4e", product=r["product"], producer_commit=f0["producer_commit"][ROW4_PKEY],
             reference_tape={"bytes": ref["bytes"], "hpss_tar": tape["hpss_tar"], "member": ref["original"].lstrip("/"),
                             "sha256": ref["sha256"]},
             stop_file=f"ensemble-union/STOP-{r['product']}.json",
             note=(f"F0 row 4 (DIR-RULING-F0-ROLE-1220): f0r4-1's first member {r['product']}, s5p_nullexp in role "
                   f"expectation ({' '.join(ROW4_FLAGS)}), seed {first} alone, as F0's own argv runs it (source task "
                   f"{r['source']['table']}:{r['source']['line']}). Built by make_final_c.row4() from "
                   f"{F0_MEMBERS.relative_to(REPO).as_posix()} at {F0_MEMBERS_SHA[:8]}: reference SHA256SUMS.f0b:"
                   f"{ROW4_F0B_LINE}, producer commit f0-members.json's {ROW4_PKEY}; m5's staged inputs, reads, "
                   f"hypothesis and HPSS tar, the hypothesis on F0's base {{W}} (its job's cwd), not m5's producer "
                   f"(DIR-RULING-M4E-HYPOTHESIS-ROOT-1220)."))
    a["repeat"] = dict(a["repeat"], products=[r["product"]])
    return a


def reval():
    """the re-validation's table: final-members.json's m5, m6 and m7 rows, unchanged, and m4e (row4()), each wave 2"""
    fm = json.loads(FINAL.read_text())
    doc = copy.deepcopy(fm)
    doc["attempts"] = [a for a in doc["attempts"] if a["attempt"] in REVAL_ROSTER]
    if [(a["attempt"], a["wave"]) for a in doc["attempts"]] != [("m5", 2), ("m6", 2), ("m7", 2)]:
        raise SystemExit("REFUSED: final-members.json's m5, m6 and m7 are not one wave 2")
    doc["attempts"].append(row4(doc["attempts"][0]))
    doc["classes"] = dict(doc["classes"], m4e=doc["classes"]["m5"])
    doc["note"] = (f"GENERATED by {REL}/make_final_c.py from {REPILOT.relative_to(REPO).as_posix()}/tables/"
                   "final-members.json: attempts m5, m6 and m7 only, unchanged, and m4e, F0 row 4's s5p_nullexp in role "
                   "expectation (row4()); one per F0 (writer, role): the re-validation of DIR-RULING-F0-SAMECODE-REF-1220 "
                   "and DIR-RULING-F0-ROLE-1220.")
    return dump(doc)


def read_receipt():
    """The P stage receipt's bytes from HEAD's blob; None if HEAD does not track it. A working-tree copy that HEAD does
    not track, or that differs from HEAD's blob, refuses (codex-school read 1, finding 4)."""
    path = REPO / P_RECEIPT_REL
    tracked = subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", f"HEAD:{P_RECEIPT_REL}"],
                             capture_output=True).returncode == 0
    if not tracked:
        if path.exists():
            raise SystemExit(f"REFUSED: {P_RECEIPT_REL} exists but HEAD does not track it")
        return None
    blob = git_show("HEAD", P_RECEIPT_REL)
    if not path.is_file() or path.read_bytes() != blob:
        raise SystemExit(f"REFUSED: {P_RECEIPT_REL} differs from HEAD's blob")
    return blob


def stage_receipt():
    """The committed P stage receipt: {key: row} for the three staged files, and the reference's meta."""
    blob = read_receipt()
    if blob is None:
        return None
    if sha(blob) != P_RECEIPT_SHA:
        raise SystemExit(f"REFUSED: the P receipt is {sha(blob)}, not the approved {P_RECEIPT_SHA}")
    rows, metas = {}, []
    for line in blob.decode().splitlines():
        if line.startswith("RECEIPT\t"):
            _, path, size, mtime_ns, digest = line.split("\t")
            if path in rows or not HEX64.fullmatch(digest):
                raise SystemExit(f"REFUSED: the P receipt row for {path} is repeated or malformed")
            rows[path] = {"size": int(size), "mtime_ns": int(mtime_ns), "sha256": digest}
        elif line.startswith("META\t"):
            metas.append(json.loads(line.split("\t", 1)[1]))
    if sorted(rows) != sorted(STAGED_P.values()) or len(metas) != 1:
        raise SystemExit(f"REFUSED: the P receipt has rows {sorted(rows)} and {len(metas)} META lines, not the three "
                         "staged files and one META")
    for key, path in STAGED_P.items():
        if rows[path]["sha256"] != STAGED_SHA[key]:
            raise SystemExit(f"REFUSED: the P receipt's {path} is {rows[path]['sha256']}, not {STAGED_SHA[key]}")
    return {k: rows[p] for k, p in STAGED_P.items()}, metas[0]


def launcher_child_argv():
    """The child argv fd_ct_period_inputs.run_unfold builds for the 5B ALL step, captured from its own code: the step
    row of 5b-inputs-steps.tsv parsed by its own build_args, the receipt read from the committed check_ALL.json, and
    only its process and file effects stubbed (fresh, require, subprocess.run, unfold_products)."""
    row = git_show("HEAD", STEP_TSV).decode().splitlines()[STEP_LINE - 1]
    if sha(row.encode()) != STEP_ROW_SHA:
        raise SystemExit(f"REFUSED: {STEP_TSV}:{STEP_LINE} is not the pinned step row")
    toks = row.split("\t")
    if toks[2:4] != ["fd_ct_period_inputs.py", "unfold"]:
        raise SystemExit(f"REFUSED: {STEP_TSV}:{STEP_LINE} is not an fd_ct_period_inputs.py unfold step")
    tmp = Path(tempfile.mkdtemp(prefix="final-c-launcher-"))
    try:
        (tmp / "fd_ct_period_inputs.py").write_bytes(git_show(P_PRODUCER, LAUNCHER_REL))
        (tmp / "check_ALL.json").write_bytes(git_show("HEAD", CHECK_ALL))
        return capture_child(load("fd_ct_period_inputs_capture", tmp / "fd_ct_period_inputs.py"), toks, tmp / "check_ALL.json")
    finally:
        shutil.rmtree(tmp)


def capture_child(mod, toks, check_all):
    a = mod.build_args(toks[3:])
    if (a.period, a.pairs, a.tag) != ("ALL", P_PAIRS, P_TAG):
        raise SystemExit(f"REFUSED: the step is {a.period} {a.pairs} {a.tag}, not ALL {P_PAIRS} {P_TAG}")
    if a.receipt.name != "check_ALL.json":
        raise SystemExit(f"REFUSED: the step's receipt is {a.receipt}")
    a.receipt = check_all
    seen = []
    mod.fresh = lambda *paths: None
    mod.require = lambda path, want, what: want
    mod.unfold_products = lambda out, tag, pairs: []
    mod.subprocess = types.SimpleNamespace(run=lambda cmd, **kw: (seen.append(list(cmd)), types.SimpleNamespace(returncode=0))[1])
    if mod.run_unfold(a) != 0 or len(seen) != 1:
        raise SystemExit("REFUSED: run_unfold did not build exactly one child command")
    cmd = seen[0]
    if cmd[0] != sys.executable or Path(cmd[1]).name != "s5p_numerics.py":
        raise SystemExit(f"REFUSED: the child is {cmd[:2]}, not this python and s5p_numerics.py")
    return cmd[2:], json.loads(check_all.read_text()), str(a.out)


def p_argv():
    """P's producer argv: the launcher's child argv, the receipt's two inputs re-pointed to the staged copies and
    --out to the wrapper's fresh subtree, nothing else changed."""
    child, rec, out = launcher_child_argv()
    files = rec["files"]
    move = {files["lat_npz"][0]: STAGED_P["lat_npz"], files["lat_bkg"][0]: STAGED_P["lat_bkg"], out: "$OUT/product"}
    if (files["lat_npz"][1], files["lat_bkg"][1]) != (STAGED_SHA["lat_npz"], STAGED_SHA["lat_bkg"]):
        raise SystemExit("REFUSED: check_ALL.json's lat_npz/lat_bkg digests are not the staged ones")
    if sorted(child.count(k) for k in move) != [1, 1, 1]:
        raise SystemExit("REFUSED: the child argv does not name each moved path once")
    argv = [move.get(t, t) for t in child]
    if argv != b_roster_argv():
        raise SystemExit(f"REFUSED: P's argv is not the B-roster's child line ({B_ROSTER_REL}:{B_ROSTER_LINE}) re-pointed")
    return argv


def b_roster_argv():
    """The independent anchor (codex-school read 1, finding 5): HEAD's B-roster literal child line, its RP/ paths
    re-pointed to the staged copies and --out to $OUT/product."""
    line = git_show("HEAD", B_ROSTER_REL).decode().splitlines()[B_ROSTER_LINE - 1]
    if sha(line.encode()) != B_ROSTER_LINE_SHA:
        raise SystemExit(f"REFUSED: {B_ROSTER_REL}:{B_ROSTER_LINE} is not the pinned B-roster line")
    m = re.search(r"\*\*Child:\*\* `([^`]*)`", line)
    if not m:
        raise SystemExit(f"REFUSED: {B_ROSTER_REL}:{B_ROSTER_LINE} has no child line")
    moved = {"RP/dumps/lat_ALL.npz": STAGED_P["lat_npz"], "RP/dumps/lat_ALL_bkg.npz": STAGED_P["lat_bkg"],
             "RP/unf/ALL": "$OUT/product"}
    return [moved.get(t, t) for t in shlex.split(m[1])[1:]]


def table_code_pins():
    """ensemble_data's make-table hash-pins TABLE_CODE in the producer clone against evw.ess.CODE_SHA (HEAD's
    ess_capture.py, the wrapper's): refuse here if P's producer would fail it (codex-school read 1, finding 7)."""
    tree = ast.parse(git_show("HEAD", ESS_CAPTURE).decode())
    code = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
            and any(getattr(t, "id", None) == "CODE_SHA" for t in n.targets)]
    if len(code) != 1:
        raise SystemExit(f"REFUSED: {ESS_CAPTURE} has {len(code)} CODE_SHA assignments")
    for name in TABLE_CODE:
        rel = f"nd-unfolding/{name}"
        if sha(git_show(P_PRODUCER, rel)) != code[0].get(rel):
            raise SystemExit(f"REFUSED: {rel} at {P_PRODUCER} is not the wrapper's CODE_SHA; P's table step would stop")


def code_set(meta):
    """Every *.py digest of the reference's code_sha256 must hash so at the 5B deploy commit (as make_pilot_tables)."""
    files = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", P_PRODUCER],
                           capture_output=True, text=True, check=True).stdout.split()
    got = {}
    for name, digest in sorted((k, v) for k, v in meta["code_sha256"].items() if k.endswith(".py")):
        path = f"{'2d-unfolding' if name == 'unfold_2d_omnifold_unbinned.py' else 'nd-unfolding'}/{name}"
        if path not in files or sha(git_show(P_PRODUCER, path)) != digest:
            raise SystemExit(f"REFUSED: {path} at {P_PRODUCER} is not the reference's {digest}")
        got[path] = digest
    if not got:
        raise SystemExit("REFUSED: the reference's meta has no *.py code digest")
    return got


def period(staged):
    rows, meta = staged
    table_code_pins()
    argv = p_argv()
    pins = (argv[argv.index("--expect-npz-sha256") + 1], argv[argv.index("--expect-bkg-sha256") + 1])
    if pins != (meta.get("input_npz_sha256"), meta.get("bkg_dump_sha256")):
        raise SystemExit("REFUSED: C-PINS: P's input pins are not the reference meta's")
    for flag, key in META_PARAMS.items():
        if argv.count(flag) != 1 or argv[argv.index(flag) + 1] != str(meta.get(key)):
            raise SystemExit(f"REFUSED: P's {flag} is not the reference meta's {key} ({meta.get(key)!r})")
    argv_bytes = dump(argv)
    base = f"{REL}/tables/attempts/{P_ATTEMPT}"
    roots = [x for r in [*pc_make.roots_check.ROOTS, PERIODS_ROOT] for x in ("--input-root", r)]
    cmd = [ENTRY, "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{base}/argv.json",
           "--reference", STAGED_P["reference"], "--expect-reference-sha256", P_REF_SHA,
           "--table", "{TABLE}", "--dtype", "float32", "--out", "{OUT}", "--out-root", "{ROOT}",
           *roots, "--producer-repo", "{PROD}"]
    make_table = [ENTRY, "--writer", "s5p_numerics", "--argv-json", f"{{W}}/{base}/argv.json",
                  "--table", "{TABLE}", "--make-table", "--out-root", "{ROOT}", *roots, "--producer-repo", "{PROD}"]
    pc = json.loads((PC / "tables/pilot-members.json").read_text())
    attempt = {
        "attempt": P_ATTEMPT, "member": "P", "writer": "s5p_numerics", "name": P_NAME, "dtype": "float32", "wave": 2,
        "gate": None, "deferred": None, "producer_commit": P_PRODUCER, "producer_argv": argv,
        "reference": STAGED_P["reference"], "reference_sha256": P_REF_SHA, "relocation": {}, "read_pins": {},
        "cmd": cmd, "inputs_sha256": {f"{base}/argv.json": sha(argv_bytes)},
        "reads_receipted": {STAGED_P[k]: rows[k] for k in sorted(STAGED_P)}, "code_sha256": code_set(meta),
        "class": "C_PL,5D",
        "repeat": {"record": "run.json", "products": ["product/*.npz"],
                   "bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"]}}
    doc = {"schema": "ensemble-pilot-tables/1", "commit": None, "staging_root": PERIODS_ROOT,
           "receipt": P_RECEIPT_REL, "fence": pc["fence"], "flux_addendum": None,
           "table": {"path": "table/lat_ALL.table.npz", "producer_commit": P_PRODUCER, "cmd": make_table},
           "attempts": [attempt],
           "note": (f"GENERATED by {REL}/make_final_c.py: the run-period member P ({P_NAME}, C_PL,5D by the frozen "
                    "roster row, ruling R2), its argv the child argv fd_ct_period_inputs.run_unfold builds from "
                    f"{CHECK_ALL} and {STEP_TSV}:{STEP_LINE}, re-pointed to the staged copies; its own table step "
                    "and the fence.")}
    return dump(doc), argv_bytes


# --------------------------------------------------------------------------------------------- the scripts

#: pilot-c's bound blobs that main has since moved, each to exactly one named blob; any other drift still refuses.
#: ens_ll5d_lat.py: #2004's C-LAT read-1 fixes (839f79ba). No module on the final roster's path imports it; it is
#: bound only as part of the deployed wrapper.
#: ens_capture.py: the LL5D re-smoke 3 fix (its shared-input reads through O_NOATIME, 2026-12-11): the same bytes
#: are read with one more open flag (a Linux python without it refuses).
BOUND_MOVED = {
    ("nd-unfolding/ensemble/ens_ll5d_lat.py", "4b9748877d13c21dc4750ad0f33c031fbdf335c71bfb2f7e3d6286648c9e1f83"):
        "a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60",
    ("nd-unfolding/ensemble/ens_capture.py", "fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5"):
        "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
}


def bound_rows(tables_files):
    """pilot-c's bound list, its generated node files, and this package's tables and scripts."""
    pc_login = (PC / "login_c.sh").read_text()
    m = re.search(r"<<'SUMS'\n(.*?)\nSUMS\n", pc_login, flags=re.S)
    if not m:
        raise SystemExit("REFUSED: pilot-c's login has no SUMS heredoc")
    rows = {}
    for line in m[1].splitlines():
        digest, path = line.split("  ", 1)
        if (path, digest) in BOUND_MOVED:
            digest = BOUND_MOVED[(path, digest)]
        if sha(REPO / path) != digest:
            raise SystemExit(f"REFUSED: pilot-c's bound {path} is not its file in this checkout")
        rows[path] = digest
    rows.update(tables_files)
    return "".join(f"{rows[p]}  {p}\n" for p in sorted(rows))


def login_src(tables_doc, sums):
    tab = "\n".join(f'TABLES_{k}="{v}"' for k, v in tables_doc.items())
    cases = "".join(
        f'  {mode}) J={j}; PW=$P/{pw}; ROSTER={",".join(roster)}\n'
        f'          TABLES=$TABLES_{key}; QOS={qos}; THIS={this}; TL={tl} ;;\n'
        for mode, (j, pw, roster, key, qos, this, tl, _) in MODES.items())
    modes = ('case "$MODE" in\n' + cases +
             f'  *) echo "STOP mode must be one of {"|".join(MODES)}"; exit 2 ;;\n'
             'esac\n'
             '[ -n "$TABLES" ] || { echo "STOP mode $MODE has no tables (P is not staged: no committed stage receipt at generation)"; exit 2; }\n')
    src = subst((PC / "login_c.sh").read_text(), [
        ("# The COMBINED re-pilot's login step (saul), sent on stdin by connect_c.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_login.sh. The modes differ\n",
         f"# The FINAL-MEMBERS job's login step (saul), sent on stdin by connect_f.sh as `bash -s <M> <mode>`, mode one of\n"
         f"# {'|'.join(MODES)}. GENERATED by final-members-20261210/make_final_c.py from pilot-c-20261209/login_c.sh: the modes,\n"
         "# the tables, this package's --input-root check (five roots), and producer clones for each table entry's commit\n"
         "# too, not only the attempts'. Below, pilot-c's description; the modes differ\n", 1),
        ("\nHC=" + PCREL + "\n", "\nHC=" + PCREL + "\nHF=" + REL + "\n", 1),
        ('"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}"', '"$PYL" -I -B "$W/$HF/check_input_roots_f.py" "${TF[@]}"', 1),
        ('c = {a["producer_commit"] for t in sys.argv[1:] for a in json.load(open(t))["attempts"] if not a.get("deferred")}\n',
         'd = [json.load(open(t)) for t in sys.argv[1:]]\n'
         'c = {a["producer_commit"] for t in d for a in t["attempts"] if not a.get("deferred")}\n'
         'c |= {t["table"]["producer_commit"] for t in d if t.get("table")}\n', 1),
        ("[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo \"STOP FLUX_SCHEDULED is not filled\"; exit 2; }\n", "", 1),
        ('for t in $TABLES; do [[ ${t##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a table digest is not filled"; exit 2; }; done\n',
         'for t in $TABLES; do [[ ${t##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a table digest is not filled"; exit 2; }; done\n'
         'FLUX_SCHEDULED=0\n', 1),
    ], "login_c.sh")
    SUBMIT_PW = MODES["submit"][1]
    src = subst(src, [
        ('[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }\n',
         '[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }\n'
         '[ "$MODE" = submit-p ] && [ -e "$P/' + SUBMIT_PW + '" ] && { echo "STOP $P/' + SUBMIT_PW + ' exists (main.jobid: $(cat "$P/' + SUBMIT_PW + '/main.jobid" 2>/dev/null || echo none), repeat.jobid: $(cat "$P/' + SUBMIT_PW + '/repeat.jobid" 2>/dev/null || echo none)); whether submit ran, and at which M, is not checked here: the director decides by GO between p-only and a regeneration"; exit 2; }\n', 1),
        # before the preflight, which lstats reads fenced by their declared spelling only (delta read 6, finding 3)
        ('(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight ',
         '"$PYL" -I -B "$W/$HF/check_presubmit_f.py" "$W" "$W/$HC/run_pilot_c.py" "$ROSTER" "${TF[@]}" || stop "a declared root or read is missing, not a directory or file, or resolves into the fence"\n'
         '(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight ', 1),
    ], "login_c.sh (the final-members additions)")
    src, n = re.subn(r'case "\$MODE" in\n.*?\nesac\n', lambda m: modes, src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no mode block")
    src, n = re.subn(r"(# --- TABLES)[^\n]*\n.*?(# --- end TABLES\n)",
                     lambda m: m[1] + " (written by make_final_c.py; its --check fails on any drift)\n" + tab + "\n" + m[2],
                     src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no TABLES block")
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc")
    return src


def cone_bytes(path):
    """A cone file's text: one repo-relative dir per line, newline-ended (as git's sparse-checkout list prints it)."""
    cone = path.read_bytes().decode()
    if not cone.endswith("\n") or any(not l or l.startswith("/") or ".." in l.split("/") or l != l.strip()
                                      for l in cone.splitlines()):
        raise SystemExit(f"REFUSED: {path.name} is not one repo-relative dir per line")
    return cone


def exact_bytes():
    """deploy-exact-patterns.tsv's text: "<copy> TAB <pattern>" rows, <copy> the wrapper or a producer commit."""
    text = EXACT_P.read_bytes().decode()
    rows = [l.split("\t") for l in text.splitlines()]
    if not text.endswith("\n") or any(len(x) != 2 or not (x[0] == "wrapper" or HEX40.fullmatch(x[0]))
                                      or not re.fullmatch(r"/[A-Za-z0-9_./*-]+", x[1]) or ".." in x[1] for x in rows):
        raise SystemExit(f"REFUSED: {EXACT_P.name} is not one <copy> TAB <pattern> per line")
    return text


def sparse_login(src):
    """login_f's deploy made sparse, in arrays-a's shape (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): the git version gate, the
    CONE blocks, the --no-checkout clone with its cone, the producers' own cones, the list/index.sparse checks, the
    CONE cmp after the bound check, and the inode cap before the presubmit, the preflight and any sbatch."""
    if not (isinstance(DEPLOY_INODE_CAP, int) and DEPLOY_INODE_CAP > 0):
        raise SystemExit("REFUSED: DEPLOY_INODE_CAP is not a positive measured cap")
    cw, cp, ex = cone_bytes(CONE_W), cone_bytes(CONE_P), exact_bytes()
    return subst(src, [
        ("#   5. the deploy: a fresh clone at M, clean, the bound blobs, each table's digest; one detached worktree per producer\n"
         "#      commit the tables schedule, each clean at its commit;\n",
         "#   5. the deploy: a fresh clone at M, clean, the bound blobs, each table's digest; one detached worktree per producer\n"
         "#      commit the tables schedule, each clean at its commit; all SPARSE (DIR-RULING-F0-REVAL-INODES-1220 (B), in\n"
         "#      DIR-OK-SPARSE-DEPLOY-DESIGN-1220's shape): git 2.36 or later, cone mode, no sparse index, the wrapper's cone\n"
         "#      deploy-cone-wrapper.txt and each worktree's own cone deploy-cone-producer.txt (both bound; the CONE blocks\n"
         "#      are their bytes), set before each checkout; the deploy's inodes at most DEPLOY_INODE_CAP, before 6;\n"
         f"#      {' and '.join(EXACT_MODES)} (the director, 2026-12-24): exact patterns instead of folders (deploy-exact-patterns.tsv,\n"
         "#      bound), a cap of their own, and every file of deploy-exact-needs.tsv (bound) must be in its copy, before 6;\n", 1),
        ("\nPYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n",
         "\nPYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n"
         + "".join(f"{'' if i else f'DEPLOY_INODE_CAP={DEPLOY_INODE_CAP} ':<44}# {line}\n" for i, line in enumerate(DEPLOY_CAP_NOTE)), 1),
        ('[ -n "$TABLES" ] || { echo "STOP mode $MODE has no tables (P is not staged: no committed stage receipt at generation)"; exit 2; }\n',
         '[ -n "$TABLES" ] || { echo "STOP mode $MODE has no tables (P is not staged: no committed stage receipt at generation)"; exit 2; }\n'
         f'EXACT=0; case "$MODE" in {"|".join(EXACT_MODES)}) EXACT=1; DEPLOY_INODE_CAP={EXACT_CAP} ;; esac   # 1767 measured (wrapper 922 + 4 producers), 1694 when it was set (+20%)\n', 1),
        ('git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone\n',
         'gv=$(git --version) || stop "git --version"\n'
         'echo "git: $gv"\n'
         '[[ $gv =~ ^git\\ version\\ ([0-9]+)\\.([0-9]+) ]] \\\n'
         '  && { [ "${BASH_REMATCH[1]}" -gt 2 ] || { [ "${BASH_REMATCH[1]}" -eq 2 ] && [ "${BASH_REMATCH[2]}" -ge 36 ]; }; } \\\n'
         '  || stop "git [$gv] is not 2.36 or later (the sparse deploy needs it)"\n'
         "# --- CONE (written by make_final_c.py from deploy-cone-wrapper.txt and deploy-cone-producer.txt; its --check fails on any drift)\n"
         "cat > \"$PW/cone-wrapper.txt\" <<'CONE'\n" + cw + "CONE\n"
         "cat > \"$PW/cone-producer.txt\" <<'CONE'\n" + cp + "CONE\n"
         "# --- end CONE\n"
         "# --- PATTERNS (written by make_final_c.py from deploy-exact-patterns.tsv; its --check fails on any drift)\n"
         "cat > \"$PW/exact-patterns.tsv\" <<'PATTERNS'\n" + ex + "PATTERNS\n"
         "# --- end PATTERNS\n"
         '[ -s "$PW/cone-wrapper.txt" ] && [ -s "$PW/cone-producer.txt" ] || stop "a CONE block is empty (make_final_c.py was not run)"\n'
         'copyset() {   # copyset <wrapper|commit> <its folders file>: the folders, or with EXACT=1 its patterns, and the flag\n'
         '  HOW=--cone; SET=$2\n'
         '  [ "$EXACT" = 0 ] || { HOW=--no-cone; SET=$PW/exact-$1.txt; awk -F\'\\t\' -v c="$1" \'$1 == c {print $2}\' "$PW/exact-patterns.tsv" > "$SET"; }\n'
         '  [ -s "$SET" ] || stop "nothing to copy for $1"\n'
         '}\n'
         'copyset wrapper "$PW/cone-wrapper.txt"\n'
         'git clone --quiet --no-checkout "$URL" "$W" \\\n'
         '  && git -C "$W" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET" \\\n'
         '  && git -C "$W" checkout --quiet --detach "$M" || stop clone\n', 1),
        ('[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"\n',
         '[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"\n'
         'sl=$(git -C "$W" sparse-checkout list) || stop "git sparse-checkout list"\n'
         'xs=$(git -C "$W" config --get index.sparse) || stop "the wrapper has no index.sparse setting"\n'
         'echo "wrapper cone=[$(tr \'\\n\' \' \' <<< "$sl")] index.sparse=$xs"\n'
         '[ "$sl" = "$(cat "$SET")" ] && [ "$xs" = false ] || stop "the wrapper is not the bound cone, or its index is sparse"\n', 1),
        ('(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n',
         '(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"\n'
         'cmp -s "$PW/cone-wrapper.txt" "$W/$HF/deploy-cone-wrapper.txt" && cmp -s "$PW/cone-producer.txt" "$W/$HF/deploy-cone-producer.txt" \\\n'
         '  || stop "a CONE block is not the clone\'s deploy-cone file"\n'
         'cmp -s "$PW/exact-patterns.tsv" "$W/$HF/deploy-exact-patterns.tsv" || stop "the PATTERNS block is not the clone\'s deploy-exact-patterns.tsv"\n', 1),
        ('  git -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"\n',
         '  copyset "$c" "$PW/cone-producer.txt"\n'
         '  git -C "$W" worktree add --quiet --no-checkout --detach "$DD/producer-$c" "$c" \\\n'
         '    && git -C "$DD/producer-$c" sparse-checkout set $HOW --no-sparse-index --stdin < "$SET" \\\n'
         '    && git -C "$DD/producer-$c" checkout --quiet --detach "$c" || stop "worktree $c"\n', 1),
        ('  [ -z "$st" ] && [ "$h" = "$c" ] || stop "producer $c is not clean at its commit"\ndone\n',
         '  [ -z "$st" ] && [ "$h" = "$c" ] || stop "producer $c is not clean at its commit"\n'
         '  sl=$(git -C "$DD/producer-$c" sparse-checkout list) || stop "git sparse-checkout list $c"\n'
         '  xs=$(git -C "$DD/producer-$c" config --get index.sparse) || stop "producer $c has no index.sparse setting"\n'
         '  echo "producer cone=[$(tr \'\\n\' \' \' <<< "$sl")] index.sparse=$xs"\n'
         '  [ "$sl" = "$(cat "$SET")" ] && [ "$xs" = false ] || stop "producer $c is not the bound cone, or its index is sparse"\n'
         'done\n'
         'if [ "$EXACT" = 1 ]; then   # every file these modes read must be in its copy; the list is bound\n'
         '  need=$W/$HF/deploy-exact-needs.tsv; miss=; n=0\n'
         '  [ "$(cut -f1 "$need" | sort -u)" = "$(printf \'%s\\n\' $PRODUCERS wrapper | sort -u)" ] || stop "deploy-exact-needs.tsv is not of these producers"\n'
         '  while IFS=$\'\\t\' read -r c f; do\n'
         '    d=$DD/producer-$c; [ "$c" = wrapper ] && d=$W\n'
         '    n=$((n + 1)); [ -f "$d/$f" ] && [ ! -L "$d/$f" ] || miss="$miss $c:$f"\n'
         '  done < "$need" || stop "read deploy-exact-needs.tsv"\n'
         '  [ -z "$miss" ] || stop "needed files are not in the copy:$miss"\n'
         '  echo "exact copy: $n needed files present"\n'
         'fi\n'
         'ni=$(set -o pipefail; find "$DD" -xdev | wc -l) || stop "count the deploy\'s inodes"\n'
         'echo "deploy_inodes=$ni cap=$DEPLOY_INODE_CAP"\n'
         '[ "$ni" -le "$DEPLOY_INODE_CAP" ] || stop "the deploy holds $ni inodes, over the cap $DEPLOY_INODE_CAP"\n', 1),
    ], "login_f.sh (the sparse deploy)")


def fetch_src():
    cases = "".join(f"  {mode}) PW=/pscratch/sd/j/josephrb/{pw} ;;\n" for mode, (_, pw, *_r) in MODES.items())
    src = subst((PC / "fetch_c.sh").read_text(), [
        ("# The COMBINED re-pilot's fetch (saul), sent on stdin by connect_c.sh as `bash -s fetch submit|smoke`. GENERATED\n"
         "# by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_fetch.sh: only the choice of PW differs.",
         f"# The FINAL-MEMBERS job's fetch (saul), sent on stdin by connect_f.sh as `bash -s fetch <kind>`. GENERATED by\n"
         "# final-members-20261210/make_final_c.py from pilot-c-20261209/fetch_c.sh: only the kinds and their PWs differ.", 1),
        ("  submit) PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209 ;;\n"
         "  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-resmoke-20261210 ;;\n"
         '  *) echo "STOP the kind must be submit or smoke"; exit 2 ;;\n',
         cases + f'  *) echo "STOP the kind must be one of {"|".join(MODES)}"; exit 2 ;;\n', 1),
        # the director's (c), 2026-12-11 (ens-build's ec4d28f0 is the model): an attempt that stops before making its
        # directory leaves only logs/<attempt>.err, which the attempt loop never reaches. Every logs/*.err the loop
        # did not tail is tailed after it. The tailed names are tracked (a plain string: bash 3.2 has no assoc arrays)
        # rather than inferred from a directory test, so logs/table.err and the like are never skipped. Entries are
        # newline-delimited and matched whole: a name reaching TAILED holds no control character (badname, below), so
        # no name can match another (a '|' delimiter let attempt "a|" hide logs/a.err: the F4 delta read).
        ("# SHA256SUMS and the last 80 lines of its stderr. Not under set -u.",
         "# SHA256SUMS and the last 80 lines of its stderr; then every other logs/*.err of the pass (an attempt that stopped\n"
         "# before making its directory has only that). Not under set -u.", 1),
        ("for pass in main repeat; do\n  for d in", "TAILED=$'\\n'\nfor pass in main repeat; do\n  for d in", 1),
        ('    [ -f "$PW/$pass/logs/$a.err" ] && { echo "== TAIL $pass/logs/$a.err";',
         '    [ -f "$PW/$pass/logs/$a.err" ] && { TAILED="$TAILED$pass/$a"$\'\\n\'; echo "== TAIL $pass/logs/$a.err";', 1),
        ('  done\n  [ -f "$PW/$pass/logs-table/make-table.err" ]',
         '  done\n'
         '  for f in "$PW/$pass"/logs/*.err; do\n'
         '    [ -f "$f" ] || continue; a=${f##*/}; a=${a%.err}\n'
         '    case "$TAILED" in *$\'\\n\'"$pass/$a"$\'\\n\'*) continue ;; esac\n'
         '    echo "== TAIL $pass/logs/$a.err (not tailed above)"; tail -n 80 "$f"\n'
         '    [ -f "${f%.err}.out" ] && { echo "== TAIL $pass/logs/$a.out"; tail -n 20 "${f%.err}.out"; }\n'
         '  done\n'
         '  [ -f "$PW/$pass/logs-table/make-table.err" ]', 1),
    ], "fetch_c.sh")
    # tier3's F4, 2026-12-11 (the director: port before the fetch's next use): three inherited pilot-c fail-opens.
    # (1) a non-directory where ensemble-union/ or product/ is expected made the RUN/STOP globs miss silently; (2) a
    # tab or newline in a name broke the find -printf / IFS split, so a row could name the wrong file; (3) a failed
    # sha256sum or stat printed an empty digest or size with rc 0. Each now prints a FETCH-ERROR (rc 3), and a name
    # with a control character is reported escaped, never printed raw. The F4 delta read (codex-school2, medium) added:
    # a symbolic link on a FILE section's path (its header, body and MANIFEST row disagreed), a pass path that is not
    # a directory, a TAIL without a final newline (it swallowed the next header) or a failed tail. Whether an attempt
    # reached a verdict is NOT judged here: P's record is <attempt>/run.json, an early stop writes <attempt>/STOP.json,
    # and a wrapper that dies leaves neither; the roster-aware laptop gates read the verdicts. The HIGH read (rev 2)
    # added: PW itself a link (find does not descend it: an empty MANIFEST), a TAIL ending in NUL ($( ) drops a NUL,
    # so the old last-byte test missed it), a failed `tail -c 1`, a dangling link at a FILE candidate (skipped by -f),
    # a linked reserved directory (table/) misreported, and the login's xpg_echo / nocasematch options. The gap-closure
    # read (rev 3) added: od's status, a failed probe's error on its own line, a linked logs/ or logs-table/ (its
    # TAILs come from outside PW: only table/ may be a link), the kind matched before the option reset, and a NUL
    # in a .jobid file ($( ) drops it, so 1<NUL>2 read as job 12). The HIGH read (rev 4) added: the .jobid read once
    # (od; a link, a non-regular file or more than one id is a FETCH-ERROR), a linked TAIL leaf, a TAIL line that
    # starts with "==" (prefixed with "|", so log text never makes a section header), an expected record that
    # is not a regular file, a name with a space (the smoke parser reads paths as \S+), and a partial sacct or cat
    # output before its FETCH-ERROR. The last read (rev 5) added: an existing but empty .jobid (the login's
    # `echo "$id" > file` failed after creating it) is a FETCH-ERROR, not a partial submit.
    return subst(src, [
        ('[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }\n',
         "shopt -u xpg_echo nocasematch\n"
         '[ "$1" = fetch ] || { echo "STOP mode must be fetch"; exit 2; }\n', 1),
        ('[ -d "$PW" ] || { echo "STOP no $PW"; exit 2; }\n',
         '[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP no $PW, or it is a symbolic link"; exit 2; }\n', 1),
        ('  id=$(cat "$PW/$k.jobid" 2>/dev/null)\n',
         '  id=; f=$PW/$k.jobid\n'
         '  if [ -L "$f" ] || { [ -e "$f" ] && [ ! -f "$f" ]; }; then fail "$k.jobid is a link or not a regular file"\n'
         '  elif [ -e "$f" ]; then\n'
         '    hx=$(od -An -tx1 -v "$f") || { fail "od $k.jobid"; hx=; }\n'
         '    hx=${hx//[$\' \\n\']/}\n'
         '    if [[ $hx =~ ^(3[0-9])+(0a)?$ ]]; then for ((i = 0; i < ${#hx}; i += 2)); do [ "${hx:i:2}" = 0a ] || id+=${hx:i+1:1}; done\n'
         '    else fail "$k.jobid is not one job id and a newline (an empty file is a failed write)"; fi\n'
         '  fi\n', 1),
        # 7: a partial sacct output, then a failure: the FETCH-ERROR starts a line
        ('|| fail "sacct rc $?"\n', '|| { r=$?; echo; fail "sacct rc $r"; }\n', 1),
        ("# before making its directory has only that). Not under set -u.",
         "# before making its directory has only that). Not under set -u. Fail-closed (tier3's F4): a digest or size that\n"
         "# cannot be measured, a name with an ASCII control character, a link or non-directory where a pass,\n"
         "# ensemble-union/ or product/ directory is expected, a symbolic link on a FILE section's path, and a failed\n"
         "# tail are each a FETCH-ERROR (rc 3). A TAIL whose file lacks a final newline gets one.", 1),
        ('show() { echo "== FILE $1 sha256=$(sha256sum "$1" | cut -d\' \' -f1) bytes=$(stat -c %s "$1")"; cat "$1" || fail "cat $1"; echo; }\n',
         "# ASCII controls only, in any login locale: the C locale's [[:cntrl:]], and %q escapes every byte above 0x7e\n"
         'badname() { local LC_ALL=C; case "$1" in *[[:cntrl:]\\ ]*) fail "a name has a control character or a space: $(printf %q "$1")"; return 0 ;; esac; return 1; }\n'
         "# a TAIL ends on a newline, so the next header starts a line (the last byte through od: $( ) drops a NUL)\n"
         'tailf() { local lb s; [ -L "$2" ] && { fail "$2 is a symbolic link"; return; }; tail -n "$1" "$2" | sed \'s/^==/|==/\'; s=("${PIPESTATUS[@]}"); [ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ] || { echo; fail "tail $2 | sed"; }; lb=$(tail -c 1 "$2" | od -An -tx1; s=("${PIPESTATUS[@]}"); [ "${s[0]}" = 0 ] && [ "${s[1]}" = 0 ]) || { echo; fail "tail -c 1 $2 | od"; return; }; [ ! -s "$2" ] || [ "${lb// /}" = 0a ] || echo; }\n'
         'PWP=$(cd -P -- "$PW" && pwd -P) || fail "cannot resolve $PW"\n'
         "# one FILE section; a name, digest or size it cannot print faithfully is a FETCH-ERROR and no section is printed.\n"
         "# Its path holds no symbolic link below PW, so it is the regular file find lists in the MANIFEST.\n"
         "show() {\n"
         "  local d b\n"
         '  badname "$1" && return\n'
         '  [ -L "$1" ] && { fail "$1 is a symbolic link"; return; }\n'
         '  [ -f "$1" ] || { fail "$1 is not a regular file"; return; }\n'
         '  d=${1%/*}; [ "$(cd -P -- "$d" && pwd -P)" = "$PWP${d#"$PW"}" ] || { fail "$1 is reached through a symbolic link"; return; }\n'
         '  d=$(sha256sum < "$1") || { fail "sha256sum $1"; return; }\n'
         '  d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $1 printed no digest"; return; }\n'
         '  b=$(stat -c %s "$1") || { fail "stat $1"; return; }\n'
         '  [[ $b =~ ^[0-9]+$ ]] || { fail "stat $1 printed no size"; return; }\n'
         '  echo "== FILE $1 sha256=$d bytes=$b"; cat "$1" || { echo; fail "cat $1"; }; echo\n'
         "}\n", 1),
        ('  for d in "$PW/$pass"/*/; do\n',
         '  [ -L "$PW/$pass" ] || { [ -e "$PW/$pass" ] && [ ! -d "$PW/$pass" ]; } && fail "$pass is a link or not a directory"\n'
         '  for d in "$PW/$pass"/*/; do\n', 1),
        ("    a=${d%/}; a=${a##*/}\n",
         "    a=${d%/}; a=${a##*/}\n"
         '    badname "$a" && continue\n', 1),
        ('    case "$a" in logs|logs-table|table) continue ;; esac\n',
         '    [ "$a" = table ] && continue\n'
         '    [ -L "${d%/}" ] && { fail "$pass/$a is a symbolic link"; continue; }\n'
         '    case "$a" in logs|logs-table|table) continue ;; esac\n', 1),
        ('    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do [ -f "$f" ] && show "$f"; done\n',
         "    for u in ensemble-union product product/ensemble-union; do\n"
         '      [ -L "$d$u" ] || { [ -e "$d$u" ] && [ ! -d "$d$u" ]; } && fail "$pass/$a/$u is a link or not a directory"\n'
         "    done\n"
         '    for f in "$d"ensemble-union/RUN-*.json "$d"ensemble-union/STOP-*.json "$d"product/ensemble-union/STOP-*.json; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done\n', 1),
        ('  [ -f "$f" ] && show "$f"\n', '  { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"\n', 1),
        ('do [ -f "$d$f" ] && show "$d$f"; done', 'do { [ -e "$d$f" ] || [ -L "$d$f" ]; } && show "$d$f"; done', 1),
        ('tail -n 80 "', 'tailf 80 "', 3),
        ('tail -n 20 "', 'tailf 20 "', 2),
        ("    [ -f \"$f\" ] || continue; a=${f##*/}; a=${a%.err}\n",
         "    [ -f \"$f\" ] || continue; a=${f##*/}; a=${a%.err}\n"
         '    badname "$a" && continue\n', 1),
        ("list=$(find \"$PW\" -path \"$PW/deploy\" -prune -o -type f -printf '%P\\t%s\\n') || fail \"find rc $?\"\n"
         "while IFS=$'\\t' read -r rel size; do\n"
         '  [ -n "$rel" ] || continue\n'
         "  d=$(sha256sum \"$PW/$rel\" | cut -d' ' -f1) || fail \"sha256sum $rel\"\n"
         "  printf '%s\\t%s\\t%s\\n' \"$d\" \"$size\" \"$rel\"\n"
         'done <<< "$(printf \'%s\\n\' "$list" | sort)"\n',
         "# NUL-ended records <path>\\t<size>, sorted as before: a path may hold any byte but NUL, and the size is the text\n"
         "# after the record's last tab. find's and sort's rcs arrive as a last record that no relative path can be.\n"
         "seen=\n"
         "while IFS= read -r -d '' rec; do\n"
         '  case "$rec" in "//rc "*) seen=1; [ "$rec" = "//rc 0 0" ] || fail "find|sort rcs ${rec#//rc }"; continue ;; esac\n'
         "  rel=${rec%$'\\t'*}; size=${rec##*$'\\t'}\n"
         '  badname "$rel" && continue\n'
         "  [[ $rec == *$'\\t'* && $size =~ ^[0-9]+$ ]] || { fail \"find printed a record without a size\"; continue; }\n"
         '  d=$(sha256sum < "$PW/$rel") || { fail "sha256sum $rel"; continue; }\n'
         '  d=${d%% *}; [[ $d =~ ^[0-9a-f]{64}$ ]] || { fail "sha256sum $rel printed no digest"; continue; }\n'
         "  printf '%s\\t%s\\t%s\\n' \"$d\" \"$size\" \"$rel\"\n"
         "done < <(find \"$PW\" -path \"$PW/deploy\" -prune -o -type f -printf '%P\\t%s\\0' | sort -z; printf '//rc %s %s\\0' \"${PIPESTATUS[0]}\" \"${PIPESTATUS[1]}\")\n"
         '[ -n "$seen" ] || fail "find|sort ended without its rc record"\n', 1),
    ], "fetch_f.sh")


SMOKE_GATE_OLD = '''if [ "$MODE" = submit ]; then
  # read 1 B2: the submit only after a passing smoke at the SAME M, recorded in a committed file of this checkout
  SP=$HERE/smoke-pass.txt
  "$GIT" -C "$HERE" ls-files --error-unmatch smoke-pass.txt > /dev/null 2>&1 || { echo "REFUSED: no committed smoke-pass.txt"; exit 8; }
  dirty=$("$GIT" -C "$HERE" status --porcelain -- smoke-pass.txt) || { echo "REFUSED: git status smoke-pass.txt"; exit 8; }
  [ -z "$dirty" ] || { echo "REFUSED: smoke-pass.txt has an uncommitted change"; exit 8; }
  first=$(/usr/bin/head -n 1 "$SP") || { echo "REFUSED: cannot read smoke-pass.txt"; exit 8; }
  [ "$first" = "smoke PASS M=$M" ] || { echo "REFUSED: smoke-pass.txt says [$first], not [smoke PASS M=$M]"; exit 8; }
  echo "smoke: passed at this M (smoke-pass.txt)"
fi
'''


REVAL_GATE = r"""    if [ "$k" = smoke-r ]; then   # its result, not only its clean end (the director, 2026-12-24): the pass rule, on the same receipt
      CR=$HERE/check_reval.py
      cr=$(shasum -a 256 "$CR") || { echo "REFUSED: cannot hash $CR"; exit 8; }
      [ "${cr%% *}" = @CR_SHA@ ] || { echo "REFUSED: $CR is ${cr%% *}, not the pinned one"; exit 8; }
      rel=$("$GIT" -C "$top" cat-file blob "$hc:$sprel" | awk -v m="M=$M" '$1 == "smoke-r" && $3 == m {sub(/^RECEIPT=/, "", $4); print $4}')
      "$GIT" -C "$top" cat-file blob "$hc:$rel" >| "$SNAPDIR/blob" || { echo "REFUSED: cannot read smoke-r's receipt"; exit 8; }
      /usr/bin/python3 -I -B "$CR" "$SNAPDIR/blob" smoke-r "$M" || { echo "REFUSED: smoke-r did not give the reference's result"; exit 8; }
    fi
"""


def reval_check(login_sha):
    """check_reval.py with its two pins filled: the receipt rule and the login whose modes it reads."""
    line = f'PINS = {{"check_smoke_receipt_f.py": "{sha(SMOKE_CHECK)}", "login_f.sh": "{login_sha}"}}'
    src, n = re.subn(r'^PINS = \{"check_smoke_receipt_f.py": "[0-9a-f]{64}", "login_f.sh": "[0-9a-f]{64}"\}$', line,
                     CHECK_REVAL.read_text(), flags=re.M)
    if n != 1:
        raise SystemExit("REFUSED: check_reval.py has no single PINS line")
    return src


def smoke_gate(tables_doc, reval_sha=None):
    """A submit's smoke gate, machine-checked (the director's ruling on read 1, finding 2; delta read 2, finding 1): for
    each smoke kind the mode needs, check_smoke_receipt_f.py (pinned here by sha256) checks HEAD's smoke-pass.txt line
    and binds the cited fetch receipt to that kind's two jobs at M. On the laptop, where HEAD carries the receipt; the
    login clones M, which predates it."""
    need = "".join(f"  {mode}) NEED=\"{' '.join(kinds)}\" ;;\n" for mode, (*_r, kinds) in MODES.items() if kinds)
    kinds = "".join(f"      {mode}) KJ={j}; KPW=/pscratch/sd/j/josephrb/{pw}; KROSTER={','.join(roster)}\n"
                    f"        KTABLES=\"{tables_doc[key]}\" ;;\n"
                    for mode, (j, pw, roster, key, *_r) in MODES.items() if mode.startswith("smoke"))
    return ('case "$MODE" in\n' + need + '  *) NEED= ;;\nesac\n'
            + SMOKE_GATE_BODY.replace("@SC_SHA@", sha(SMOKE_CHECK)).replace("@KINDS@\n", kinds)
            .replace("@REVAL@\n", REVAL_GATE.replace("@CR_SHA@", reval_sha) if reval_sha else ""))


SMOKE_GATE_BODY = r"""if [ -n "$NEED" ]; then
  # read 1 B2 (pilot-c), machine-checked: each kind's committed line cites its committed fetch receipt, bound to its jobs
  "$GIT" -C "$HERE" ls-files --error-unmatch smoke-pass.txt > /dev/null 2>&1 || { echo "REFUSED: no committed smoke-pass.txt"; exit 8; }
  dirty=$("$GIT" -C "$HERE" status --porcelain -- smoke-pass.txt) || { echo "REFUSED: git status smoke-pass.txt"; exit 8; }
  [ -z "$dirty" ] || { echo "REFUSED: smoke-pass.txt has an uncommitted change"; exit 8; }
  top=$("$GIT" -C "$HERE" rev-parse --show-toplevel) || { echo "REFUSED: git toplevel"; exit 8; }
  sprel=$("$GIT" -C "$HERE" ls-files --full-name -- smoke-pass.txt) || { echo "REFUSED: smoke-pass.txt path"; exit 8; }
  hc=$("$GIT" -C "$top" rev-parse --verify 'HEAD^{commit}') || { echo "REFUSED: HEAD"; exit 8; }
  SC=$HERE/check_smoke_receipt_f.py
  sc=$(shasum -a 256 "$SC") || { echo "REFUSED: cannot hash $SC"; exit 8; }
  [ "${sc%% *}" = @SC_SHA@ ] || { echo "REFUSED: $SC is ${sc%% *}, not the pinned one"; exit 8; }
  SEEN=
  for k in $NEED; do
    case "$k" in
@KINDS@
      *) echo "REFUSED: unknown smoke kind $k"; exit 8 ;;
    esac
    out=$(/usr/bin/python3 -I -B "$SC" "$top" "$hc" "$sprel" "$k" "$M" "$KJ" "$KPW" "$KROSTER" "$KTABLES") || { echo "$out"; echo "REFUSED: the $k smoke's receipt"; exit 8; }
    echo "$out"
@REVAL@
    j=${out##* jobs=}; [[ $j =~ ^[0-9]+,[0-9]+$ ]] || { echo "REFUSED: the $k check named no jobs"; exit 8; }
    for x in ${j%,*} ${j#*,}; do
      case " $SEEN " in *" $x "*) echo "REFUSED: job $x serves two smoke kinds"; exit 8 ;; esac; SEEN="$SEEN $x"
    done
  done
  echo "smoke: [$NEED] passed at this M (receipts bound to their jobs at $hc)"
fi
"""


def launcher_src(login_sha, fetch_sha, tables_doc, reval_sha=None):
    modes = "|".join(m for m in MODES)
    src = subst((PC / "connect_c.sh").read_text(), [
        ("# The COMBINED re-pilot's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# pilot-c-20261209/make_pilot_c.py from pilot-20261208/connect_pilot.sh.\n",
         "# The FINAL-MEMBERS job's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         f"# final-members-20261210/make_final_c.py from pilot-c-20261209/connect_c.sh: the modes ({modes}), a submit's\n"
         "# smoke-pass lines (submit: smoke; p-only: smoke-p; submit-p: both), the blinding scan's table dirs. Below,\n"
         "# pilot-c's description, with submit|smoke standing for these modes.\n", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot-c\n", f"\nOUTROOT={OUTROOT}\n", 1),
        ("\nSL=$HERE/login_c.sh\nSF=$HERE/fetch_c.sh\n", "\nSL=$HERE/login_f.sh\nSF=$HERE/fetch_f.sh\n", 1),
        ('  submit|smoke) [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> submit|smoke <M> [--check-only]"; exit 2; }',
         f'  {modes}) [ "$#" -eq 4 ] || {{ [ "$#" -eq 5 ] && [ "$5" = --check-only ]; }} || {{ echo "REFUSED: usage: <sha> <token> <mode> <M> [--check-only]"; exit 2; }}', 1),
        ('  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch submit|smoke [--check-only]"; exit 2; }',
         '  fetch)  [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [ "$5" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch <kind> [--check-only]"; exit 2; }', 1),
        ('          case "$KIND" in submit|smoke) ;; *) echo "REFUSED: the fetch kind must be submit or smoke"; exit 2 ;; esac',
         f'          case "$KIND" in {modes}) ;; *) echo "REFUSED: the fetch kind must be one of {modes}"; exit 2 ;; esac', 1),
        ('*) echo "REFUSED: usage: <sha> <token> submit|smoke <M> | fetch submit|smoke [--check-only]"; exit 2 ;;',
         f'*) echo "REFUSED: usage: <sha> <token> <mode> <M> | fetch <kind> [--check-only], mode and kind one of {modes}"; exit 2 ;;', 1),
        ('|| index($2, "/pilot-c-20261209/tables/"))',
         '|| index($2, "/pilot-c-20261209/tables/") || index($2, "/final-members-20261210/tables/") || index($2, "/repilot-lr-20261209/tables/"))', 1),
        (SMOKE_GATE_OLD, smoke_gate(tables_doc, reval_sha), 1),
    ], "connect_c.sh")
    if reval_sha:        # this package's own launcher (a consumer's keeps its bytes): the fleet's stop file, as the launch kit has it
        src = subst(src, [
            ("\n# --- end of the block\n", "\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n# --- end of the block\n", 1),
            ('[ -f "$LOCK" ] && ', '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE is there: no connection to NERSC"; exit 3; }\n[ -f "$LOCK" ] && ', 1),
        ], "connect_f.sh (the stop file)")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line")
    return render_power.apply(src)


def build():
    pws = [m[1] for m in MODES.values()]
    used = sorted(set(pws) & (pc_make.USED_PW | {pc_make.PW_SUBMIT, pc_make.PW_SMOKE}))
    if used or len(set(pws)) != len(pws) or len({m[0] for m in MODES.values()}) != len(MODES):
        raise SystemExit(f"REFUSED: a work dir or job prefix is reused: {used or pws}")
    out = {ROOTS_F: roots_src().encode(), CARRIER: carrier(), SMOKE_FINAL: smoke_final()}
    if {"SUBMITR", "SMOKER"} & {m[3] for m in MODES.values()}:   # a consumer's MODES (make_ms) carries no re-validation
        out[REVAL] = reval()
    staged = stage_receipt()
    if staged is not None:
        out[PERIOD], out[P_ARGV] = period(staged)
    docs = [json.loads(FINAL.read_text())] + [json.loads(out[p]) for p in (CARRIER, SMOKE_FINAL, REVAL, PERIOD) if p in out]
    if pc_make.flux_scheduled(*docs):
        raise SystemExit("REFUSED: a row schedules the flux addendum; this package's login sets FLUX_SCHEDULED=0")
    rel = lambda p: p.relative_to(REPO).as_posix()  # noqa: E731
    final = f"{rel(FINAL)}:{sha(FINAL)}"
    spec = lambda p: f"{rel(p)}:{sha(out[p])}" if p in out else None  # noqa: E731
    per = spec(PERIOD)
    tables_doc = {
        "SUBMIT": f"{final} {spec(CARRIER)}",
        "SUBMITP": f"{final} {per}" if per else "",
        "PONLY": per or "",
        "SMOKE": f"{rel(SMOKE_FINAL)}:{sha(out[SMOKE_FINAL])} {spec(CARRIER)}",
        "SMOKEP": per or "",
    }
    if REVAL in out:                # login_src writes a TABLES_ line per key: none for a consumer without the modes
        tables_doc.update(SUBMITR=f"{spec(REVAL)} {spec(CARRIER)}", SMOKER=f"{spec(REVAL)} {spec(CARRIER)}")
    files = {rel(p): sha(b) for p, b in out.items()}
    files[rel(FINAL)] = sha(FINAL)
    files[rel(PRESUB)] = sha(PRESUB)
    sparse = LOGIN == SPARSE_LOGIN
    if sparse:                       # the cones are bound: the login checks them at M and cmps its CONE blocks to them
        files.update({rel(p): sha(p) for p in (CONE_W, CONE_P, EXACT_P, EXACT_N)})
    if staged is not None:
        files[P_RECEIPT_REL] = P_RECEIPT_SHA     # the login verifies the receipt's blob at M (read 1, finding 4)
    login = login_src(tables_doc, bound_rows(files))
    login = (sparse_login(login) if sparse else login).encode()
    fetch = fetch_src().encode()
    pins = (sha(login), sha(fetch), tables_doc)     # all that a consumer's launcher_src takes (model-spread-b's make_ms.py)
    if sparse and REVAL in out:
        out[CHECK_REVAL] = reval_check(sha(login)).encode()
        pins += (sha(out[CHECK_REVAL]),)
    out.update({LOGIN: login, FETCH: fetch, LAUNCHER: launcher_src(*pins).encode()})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = build()
    stale = [p for p in (PERIOD, P_ARGV) if p not in out and p.exists()]
    drift = [p.relative_to(HERE).as_posix() for p, b in out.items() if not p.exists() or p.read_bytes() != b]
    drift += [f"{p.relative_to(HERE).as_posix()} (no receipt: must not exist)" for p in stale]
    if a.check:
        print("final-members: " + ("DRIFT in " + ", ".join(drift) if drift else "OK"))
        return 1 if drift else 0
    if stale:
        raise SystemExit(f"REFUSED: {stale} exist without the P receipt; remove them by hand")
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        if p.suffix == ".sh":
            p.chmod(0o755)
    for p in out:
        print(f"{sha(p)}  {p.relative_to(HERE).as_posix()}")
    print(f"changed: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
