"""The MODEL SPREAD (B) package (ENSEMBLE §7 item 1, class ``model spread``, 6 members; the director's assignment,
2026-12-11: limitation-resolver owns it). It writes the class table and the job files, and authorizes nothing: the
smoke and the submit each need their own director GO, naming the launcher's sha256 and the merge commit M, inside a
cov2d window.

**The class.** ENSEMBLE-DECLARATION.md's roster table: "model spread | 6 = the 2 closures (same digests as row 3) + 4
data-prior unfolds | SHA256SUMS.pvl_products:13-18; pv-ladder/tasks.tsv:26-31 | pvl_unfold.main | 0 / 1 | closures
only". The table holds one attempt per ``tasks.tsv:26-31`` row, in that order, each with ``--class "model spread"``.

**Where each row comes from.** The two model-spread attempts the final-members production passed (#2040) are the
templates, read from ``../repilot-lr-20261209/tables/final-members.json``:
* m7b (``L-5D-PV_e_closure_nuwro``) for the two closures;
* m7g (``L-5D-PV_e_genie_mec``) for the four data-prior unfolds.
A row differs from its template only in these fields, and every changed token is counted:
* the task name, in ``--code-reference`` and ``--out``;
* the vertex ratio ``prep/ratios/L-5D-PV/<vertex>.json``, at its ``nd-unfolding/pv-ladder/prep-SHA256SUMS`` digest,
  in the argv and ``reads``;
* the product, stop-file and repeat names;
* the reference: ``pvl_products.tar``'s member, with its digest and size from the referee archive's manifests
  (``SHA256SUMS.pvl_products``, ``stat.pvl_products.tsv``).
``--closure`` is present exactly on the closures, as ``sbatch_pvl.sh:76`` sets it, and the argv is otherwise
``sbatch_pvl.sh:77-83``'s for every job (J1 and J5 differ only in which task lines they hold). Every new read and
the tar are tested against the pilot's cov2d fence. Every product, reference digest, size and location must equal
the frozen roster's ``model spread`` x ``fine-grid unfold`` rows (``RELEASE-MANIFEST.tsv``). Two cross-checks tie the archive to the templates: the archive's
``L-5D-PV_e_closure_nuwro`` digest equals m7b's f0b reference, and its ``L-5D-PV_e_genie_mec`` digest equals m7g's.
The producer is m7b's and m7g's (``ee299e10``). The four data products carry one code record
(``nd-unfolding/tests/fixtures/e2a1_real/committed_metas.json``). The wrapper's code guard re-checks each product's
meta at run time.

**Waves** (``run_pilot.LANES`` = 4 per wave): the four data-prior unfolds in wave 2, the two closures in wave 3.
**The smoke**: the two rows no earlier run of this route made, ``L-5D-PV_e_tune_v1`` (the J1 row) and
``L-5D-PV_e_closure_tune_v1``, in one wave.

**The job files** come from final-members' generator, ``../final-members-20261210/make_final_c.py``, imported and
unchanged. Its module globals are pointed at this package, its functions are called as they stand, and the text they
return is edited only by the counted substitutions in ``post_login``, ``post_launcher`` and ``post_roots``. So
pilot-c's node code runs UNCHANGED, as in final-members: ``run_pilot_c.py``, ``sbatch_c.sh`` and ``pilot_refs.py``.
* ``login_ms.sh``, ``fetch_ms.sh``, ``connect_ms.sh``: the modes ``submit`` (6 members + the carrier's table step,
  regular, 01:00) and ``smoke`` (2 members + the carrier, debug, 00:30), each with its own work dir and job prefix.
  The period modes do not exist here, and their lines are removed.
* ``tables/carrier-members.json``: final-members' carrier (pilot-c's table step and fence, no attempts), made by the
  same function.
* ``check_input_roots_f.py``: final-members' five-root check, made by the same function. The fifth root,
  ``inputs-periods``, is unused by this class, but the carrier's table step names it.
* ``check_presubmit_f.py`` and ``check_smoke_receipt_f.py``: final-members' files, copied byte for byte. The login
  runs the first from this package's directory, and the launcher pins the second by sha256.

``--check`` writes nothing and exits 1 if any file would change. Run from the repository checkout:

    python3 -I -B make_ms.py [--check]
"""
import argparse
import copy
import csv
import io
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
FM_DIR, REPILOT = ENS / "final-members-20261210", ENS / "repilot-lr-20261209"
REL = HERE.relative_to(REPO).as_posix()
FINAL = REPILOT / "tables/final-members.json"
TASKS_TSV, TASK_LINES = REPO / "nd-unfolding/pv-ladder/tasks.tsv", (26, 31)
CLASS = "model spread"
TASKS = ("L-5D-PV_e_tune_v1", "L-5D-PV_e_genie_mec", "L-5D-PV_e_nuwro", "L-5D-PV_e_gibuu",
         "L-5D-PV_e_closure_tune_v1", "L-5D-PV_e_closure_nuwro")
TEMPLATE = {"closure": ("m7b", "L-5D-PV_e_closure_nuwro", "nuwro"), "data": ("m7g", "L-5D-PV_e_genie_mec", "genie_mec")}
WAVE = {"data": 2, "closure": 3}
SMOKE_ROSTER = ("ms_tune_v1", "ms_closure_tune_v1")
LANES = 4      # ../pilot-20261208/run_pilot.py LANES; test_ms.py reads it from the source
PRODUCER = "ee299e106ca0a79fc5710666a9bcb3a9587f4677"
#: final-members' work dirs (MODES, make_final_c.py:93-99): none may be reused
FM_PWS = {"ensemble-final-20261211", "ensemble-final-p-20261211", "ensemble-final-ponly-20261211",
          "ensemble-final-smoke-20261211", "ensemble-final-smoke-p-20261211"}

#: the frozen roster (ENSEMBLE-DECLARATION.md: "The frozen roster file", sha256 c4b08f33...)
ROSTER = HERE.parents[1] / "release-finegrid-20261207/RELEASE-MANIFEST.tsv"
ROSTER_SHA = "c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b"
MS_TABLE, MS_SMOKE = HERE / "tables/model-spread.json", HERE / "tables/smoke-ms.json"
COPIES = {HERE / "check_presubmit_f.py": FM_DIR / "check_presubmit_f.py",
          HERE / "check_smoke_receipt_f.py": FM_DIR / "check_smoke_receipt_f.py"}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load("make_final_c", FM_DIR / "make_final_c.py")
mft = load("make_final_tables", REPILOT / "make_final_tables.py")
render_power = load("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
Refused = mft.Refused


def sha(b):
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------------------------- the class table

def task_rows():
    """tasks.tsv:26-31 as (task, vertex, mode, job), checked against TASKS and the template's fixed columns."""
    lines = TASKS_TSV.read_text().splitlines()[TASK_LINES[0] - 1:TASK_LINES[1]]
    rows = []
    for line in lines:
        task, rung, arm, features, vertex, mode, job, _role = line.split("\t")
        if (rung, arm, features) != ("L-5D-PV", "e", "all") or mode not in TEMPLATE or job not in ("J1", "J5"):
            raise Refused(f"tasks.tsv row {task} is not an L-5D-PV e all data/closure row")
        if task != f"L-5D-PV_e_{'closure_' if mode == 'closure' else ''}{vertex}":
            raise Refused(f"tasks.tsv row {task} does not name its vertex {vertex} and mode {mode}")
        rows.append((task, vertex, mode, job))
    if tuple(r[0] for r in rows) != TASKS:
        raise Refused(f"tasks.tsv:{TASK_LINES[0]}-{TASK_LINES[1]} are {[r[0] for r in rows]}, not {list(TASKS)}")
    return rows


def templates():
    raw = FINAL.read_bytes()
    doc = json.loads(raw)
    by = {a["attempt"]: a for a in doc["attempts"]}
    for mode, (att, task, _v) in TEMPLATE.items():
        a = by.get(att)
        if (not a or a["product"] != f"{task}.npz" or a["producer_commit"] != PRODUCER or a["writer"] != "pvl_unfold"
                or doc["classes"].get(att) != CLASS or a["cmd"].count("--closure") != (mode == "closure")
                or a["cmd"].count(CLASS) != 1):
            raise Refused(f"final-members.json's {att} is not the passed {mode} template ({task}, model spread)")
    return doc, sha(raw), by


def derive(tpl, tpl_task, tpl_vertex, task, vertex, mode, job, prep, pvl, roots):
    """One class row from its template: every changed token counted, every new read and the tar fence-tested."""
    rd_old = [p for p in tpl["reads"] if p.endswith(f"/prep/ratios/L-5D-PV/{tpl_vertex}.json")]
    if len(rd_old) != 1 or tpl["reads"][rd_old[0]] != prep[f"./ratios/L-5D-PV/{tpl_vertex}.json"]:
        raise Refused(f"{tpl['attempt']}'s ratio read is not the one prep-SHA256SUMS pins")
    rd_old = rd_old[0]
    rd_new = rd_old[: -len(f"{tpl_vertex}.json")] + f"{vertex}.json"
    sha_old, sha_new = tpl["reads"][rd_old], prep[f"./ratios/L-5D-PV/{vertex}.json"]
    cmd = list(tpl["cmd"])
    for old, n in ((tpl_task, 2), (rd_old, 1), (sha_old, 1)):
        if mft.count(cmd, old) != n:
            raise Refused(f"{tpl['attempt']}'s cmd names {old} {mft.count(cmd, old)} times, not {n}")
    cmd = [t.replace(tpl_task, task) if tpl_task in t else rd_new if t == rd_old else sha_new if t == sha_old else t
           for t in cmd]
    if cmd.count("--closure") != (mode == "closure"):
        raise Refused(f"{task}: --closure is not present exactly on a closure")
    key = mft.PRODUCTS + task + ".npz"
    digest, size = pvl[0][key], int(pvl[1][key])
    for path in (rd_new, mft.PVL_TAR):
        if mft.mpt.fenced(path, roots):
            raise Refused(f"{path} lies under a cov2d protected path")
    name = "ms_" + task.removeprefix("L-5D-PV_e_")
    a = copy.deepcopy(tpl)
    a.update(
        attempt=name, member=name, cmd=cmd, product=f"{task}.npz", wave=WAVE[mode],
        reads={(rd_new if p == rd_old else p): (sha_new if p == rd_old else s) for p, s in tpl["reads"].items()},
        reference_tape={"hpss_tar": mft.PVL_TAR, "member": key.lstrip("/"), "sha256": digest, "bytes": size},
        stop_file=tpl["stop_file"].replace(tpl_task, task),
        repeat={"record": tpl["repeat"]["record"].replace(tpl_task, task), "products": [f"{task}.npz"],
                "bitwise": tpl["repeat"]["bitwise"]},
        note=(f"Class model spread (ENSEMBLE roster table; SHA256SUMS.pvl_products): pv-ladder tasks.tsv {task}, "
              f"{mode}, {job}. Generated by {REL}/make_ms.py from final-members' {tpl['attempt']} ({tpl_task}, passed "
              f"in production, #2040): the task name, the ratio {vertex}.json at its prep-SHA256SUMS digest, and the "
              f"reference in {mft.PVL_TAR} (digest and size from {mft.ARCHIVE}/manifests) differ; nothing else."))
    if a["reads"][rd_new] != sha_new or len(a["reads"]) != len(tpl["reads"]):
        raise Refused(f"{task}: the reads did not carry over")
    return a


def roster():
    """The frozen roster's ``model spread`` x ``fine-grid unfold`` rows: {file_name: (sha256, bytes, location)}."""
    raw = ROSTER.read_bytes()
    if sha(raw) != ROSTER_SHA:
        raise Refused(f"{ROSTER.name} is not the frozen roster {ROSTER_SHA}")
    rows = [r for r in csv.DictReader(io.StringIO(raw.decode()), delimiter="\t")
            if r["ensemble"] == CLASS and r["content"] == "fine-grid unfold"]
    out = {r["file_name"]: (r["sha256"], int(r["bytes"]), r["location"]) for r in rows}
    if len(out) != len(rows) or sorted(out) != sorted(f"{t}.npz" for t in TASKS):
        raise Refused(f"the roster's model spread rows are {sorted(out)}")
    return out


def class_table():
    doc, doc_sha, by = templates()
    prep = mft.sums((REPO / mft.PREP_SUMS).read_text(), "  ")
    manifests = REPO / mft.ARCHIVE / "manifests"
    pvl = (mft.sums((manifests / "SHA256SUMS.pvl_products").read_text(), "  "),
           mft.sums((manifests / "stat.pvl_products.tsv").read_text(), "\t"))
    if f"HTAR Create complete for {mft.PVL_TAR}." not in (
            REPO / mft.ARCHIVE / "cluster/logs/htar-pvl_products.log.txt").read_text():
        raise Refused(f"the archive log does not name {mft.PVL_TAR}")
    for mode, (att, task, _v) in TEMPLATE.items():
        if pvl[0][mft.PRODUCTS + task + ".npz"] != by[att]["reference_tape"]["sha256"]:
            raise Refused(f"the archive's {task} is not {att}'s reference")
    roots = mft.mpt.fence(REPO, doc["commit"])
    attempts = []
    for task, vertex, mode, job in task_rows():
        att, tpl_task, tpl_vertex = TEMPLATE[mode]
        attempts.append(derive(by[att], tpl_task, tpl_vertex, task, vertex, mode, job, prep, pvl, roots))
    want = roster()
    got = {a["product"]: (a["reference_tape"]["sha256"], a["reference_tape"]["bytes"],
                          f"hpss:{a['reference_tape']['hpss_tar']}#{a['reference_tape']['member']}") for a in attempts}
    if got != want:
        raise Refused("the table's products, references and locations are not the frozen roster's model spread rows")
    for wave in set(WAVE.values()):
        if sum(a["wave"] == wave for a in attempts) > LANES:
            raise Refused(f"wave {wave} schedules more than run_pilot's {LANES} lanes")
    out = {"schema": doc["schema"], "commit": doc["commit"], "rows": doc["rows"], "rows_sha256": doc["rows_sha256"],
           "table": None, "attempts": attempts, "classes": {a["attempt"]: CLASS for a in attempts},
           "from": {"path": FINAL.relative_to(REPO).as_posix(), "sha256": doc_sha},
           "note": (f"GENERATED by {REL}/make_ms.py: the class model spread, 6 members (pv-ladder tasks.tsv:26-31), "
                    "from final-members' passed m7b and m7g. It runs at the reference-free revision's code "
                    "(--class), under its own GO.")}
    smoke = copy.deepcopy(out)
    smoke["attempts"] = [a for a in smoke["attempts"] if a["attempt"] in SMOKE_ROSTER]
    smoke["classes"] = {a["attempt"]: CLASS for a in smoke["attempts"]}
    for a in smoke["attempts"]:
        a["wave"] = 2
    smoke["note"] = (f"GENERATED by {REL}/make_ms.py from tables/model-spread.json: {', '.join(SMOKE_ROSTER)} only, in "
                     "one wave (the two rows no earlier run of this route made); nothing else differs.")
    if [a["attempt"] for a in smoke["attempts"]] != list(SMOKE_ROSTER):
        raise Refused("the smoke roster is not the table's tune_v1 rows")
    return fm.dump(out), fm.dump(smoke)


# --------------------------------------------------------------------------------------------- the job files

MODES = {   # final-members' MODES layout; the keys must stay submit and smoke (its login_src and tables keys)
    "submit": ("enspilotm", "ensemble-ms-20261212", tuple(f"ms_{t.removeprefix('L-5D-PV_e_')}" for t in TASKS),
               "SUBMIT", "regular", "2.0", "01:00:00", ("smoke",)),
    "smoke": ("enspilotms", "ensemble-ms-smoke-20261212", SMOKE_ROSTER, "SMOKE", "debug", "1.0", "00:30:00", ()),
}


def subst(src, pairs, name):
    return fm.subst(src, pairs, name)


def post_login(src):
    lines = [ln for ln in src.splitlines(keepends=True)
             if ln.startswith(("TABLES_SUBMITP=", "TABLES_PONLY=", "TABLES_SMOKEP="))]
    if len(lines) != 3 or any(ln.split("=", 1)[1] != '""\n' for ln in lines):
        raise Refused("the login's period TABLES lines are not three empty strings")
    sp = [ln for ln in src.splitlines(keepends=True) if ln.startswith('[ "$MODE" = submit-p ]')]
    if len(sp) != 1:
        raise Refused("the login has no single submit-p line")
    return subst(src, [
        *((ln, "", 1) for ln in lines + sp),
        ("# The FINAL-MEMBERS job's login step (saul), sent on stdin by connect_f.sh as `bash -s <M> <mode>`, mode one of\n",
         "# The MODEL SPREAD (B) job's login step (saul), sent on stdin by connect_ms.sh as `bash -s <M> <mode>`. GENERATED by\n"
         f"# {REL.split('/')[-1]}/make_ms.py through final-members-20261210/make_final_c.py's login_src (the period modes\n"
         "# and their lines removed). Below, final-members' description: mode one of\n", 1),
        ("STOP mode $MODE has no tables (P is not staged: no committed stage receipt at generation)",
         "STOP mode $MODE has no tables", 1),
    ], "login_ms.sh")


#: the login's interpreter (login_ms.sh PYL), the root_6_28 env setup_salloc_env.sh activates for the jobs
PYL = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
#: where pilot_refs.py stages the tape references ({REF} = PW/refs), as every attempt's --code-reference names them
REF_PREFIX = "{REF}/pscratch/sd/j/josephrb/pv-ladder-20261024/products/"
MANIFEST_LINE = '\necho "== MANIFEST (every file under PW except the deploy)"\n'
HEX64 = re.compile(r"[0-9a-f]{64}")


def rerun_rows(table_bytes, kind):
    """(attempt, product, reference sha256) per attempt of one kind's table, each product's tape reference at
    REF_PREFIX (so one saved directory serves all)."""
    rows = []
    for a in json.loads(table_bytes)["attempts"]:
        refs = [t for t in a["cmd"] if t.startswith("{REF}")]
        if refs != [REF_PREFIX + a["product"]] or not HEX64.fullmatch(a["reference_tape"]["sha256"]):
            raise Refused(f"{a['attempt']}: its reference is not {REF_PREFIX}{a['product']} at a sha256")
        rows.append((a["attempt"], a["product"], a["reference_tape"]["sha256"]))
    if not rows or len({r[0] for r in rows}) != len(rows) or any("\t" in "".join(r) or "'" in "".join(r) for r in rows):
        raise Refused(f"the {kind} table's rerun rows are empty, repeated or hold a tab or quote")
    return rows


def rerun_block(tables):
    """The fetch's RERUN-CHECK section (DIR-RULING-MS139-VALIDATION-1218 (c); read r1 B1/B3): the wrapper's own
    rerun-check of each main-pass product against its staged tape reference, so the 135 run's ensemble-rerun/1
    records exist for the 139 table's C-SAMECODE (ens_capture.validation_rerun) and C-BIND-CLASS. Each fetch
    recomputes into its own new PW/rerun/<UTC>/ (no cache: a stale or partial result is never reused), and prints
    that directory and each attempt's main-pass done marker(s) (its run record(s) are printed once, by the
    per-attempt loop above: a second copy would be a second FILE section of one path, MS139 PR1 mutant run 3)."""
    arms = "".join(f"  {kind}) RR=$'" + "".join(f"{a}\\t{p}\\t{s}\\n" for a, p, s in rerun_rows(tables[kind], kind))
                   + "' ;;\n" for kind in ("submit", "smoke"))
    return (
        "\n# == RERUN-CHECK, GENERATED by make_ms.py (DIR-RULING-MS139-VALIDATION-1218 (c)). For each attempt of this kind\n"
        "# whose main pass left its product: the wrapper's own `ens_pvl_unfold.py rerun-check` (the deploy's, at M) of\n"
        "# that product against its staged tape reference, at the reference's sha256 from the class table, and the\n"
        "# attempt's main-pass done marker(s) printed (even without a product; its run record(s) are printed ONCE, by the\n"
        "# per-attempt loop above). Its ensemble-rerun/1 is the C-RERUN evidence the 139 table names.\n"
        "# The fetch's ONE write: a NEW PW/rerun/<UTC>/ on every fetch (nothing cached, nothing overwritten). The\n"
        "# rerun-check's rc 0 (PASS) or 9 (FAIL) with its record is a verdict for the reader; any other rc, or no\n"
        "# record, is a comparison that did not complete: a FETCH-ERROR. So is a file this section cannot write or print.\n"
        f"PYL={PYL}\n"
        "RW=$PW/deploy/wrapper\n"
        f"SAVED=$PW/refs/{REF_PREFIX.removeprefix('{REF}/').rstrip('/')}\n"
        f'case "$2" in\n{arms}esac\n'
        "RS=$(date -u +%Y%m%dT%H%M%SZ); RD=$PW/rerun/$RS\n"
        'echo "== RERUN-CHECK $RS"\n'
        'if [ -L "$PW/rerun" ] || { [ -e "$PW/rerun" ] && [ ! -d "$PW/rerun" ]; }; then fail "rerun is a link or not a directory"; RD=\n'
        'elif ! { [ -d "$PW/rerun" ] || mkdir "$PW/rerun"; } || ! mkdir "$RD"; then fail "mkdir rerun/$RS"; RD=\n'
        "else\n"
        "  while IFS=$'\\t' read -r a p s; do\n"
        '    [ -n "$a" ] || continue\n'
        '    for f in "$PW/main/$a"/RUN-*.done; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done\n'
        '    if [ -L "$PW/main/$a/$p" ] || [ ! -f "$PW/main/$a/$p" ]; then echo "rerun $a: no main-pass product $p"; continue; fi\n'
        "    printf '%s\\t%s\\n' \"$p\" \"$s\" > \"$RD/$a.manifest\" || { fail \"write rerun/$RS/$a.manifest\"; continue; }\n"
        '    "$PYL" -I -B "$RW/nd-unfolding/ensemble/ens_pvl_unfold.py" rerun-check --remade "$PW/main/$a" --saved "$SAVED" \\\n'
        '        --manifest "$RD/$a.manifest" --out "$RD/$a.json" > "$RD/$a.log" 2>&1\n'
        "    r=$?\n"
        '    echo "rerun $a rc=$r"\n'
        '    case "$r" in\n'
        '      0|9) { [ -f "$RD/$a.json" ] && [ ! -L "$RD/$a.json" ] && [ -s "$RD/$a.json" ]; } || fail "rerun $a rc=$r left no record" ;;\n'
        '      *) fail "rerun $a did not complete (rc $r)" ;;\n'
        "    esac\n"
        '  done <<< "$RR"\n'
        "fi\n"
        'if [ -n "$RD" ]; then for f in "$RD"/*; do { [ -e "$f" ] || [ -L "$f" ]; } && show "$f"; done; fi\n')


def post_fetch(src, tables):
    return subst(src, [
        ("# The FINAL-MEMBERS job's fetch (saul), sent on stdin by connect_f.sh as `bash -s fetch <kind>`. GENERATED by\n",
         "# The MODEL SPREAD (B) job's fetch (saul), sent on stdin by connect_ms.sh as `bash -s fetch <kind>`. GENERATED by\n"
         f"# {REL.split('/')[-1]}/make_ms.py through final-members-20261210/make_final_c.py's fetch_src, plus its RERUN-CHECK\n"
         "# section (the one write: PW/rerun/). Below, final-members':\n"
         "# GENERATED by\n", 1),
        (MANIFEST_LINE, rerun_block(tables) + MANIFEST_LINE, 1),
    ], "fetch_ms.sh")


def post_launcher(src):
    return render_power.apply(subst(src, [
        ("# The FINAL-MEMBERS job's laptop launcher: ONE attached connect to saul per call. GENERATED by\n",
         "# The MODEL SPREAD (B) job's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         f"# {REL.split('/')[-1]}/make_ms.py through final-members-20261210/make_final_c.py's launcher_src (modes submit, smoke;\n"
         "# a submit needs the smoke line). Below, final-members' description: GENERATED by\n", 1),
        ("# smoke-pass lines (submit: smoke; p-only: smoke-p; submit-p: both), the blinding scan's table dirs. Below,\n",
         "# smoke-pass line (submit: smoke), the blinding scan's table dirs. Below,\n", 1),
        ("\nSL=$HERE/login_f.sh\nSF=$HERE/fetch_f.sh\n", "\nSL=$HERE/login_ms.sh\nSF=$HERE/fetch_ms.sh\n", 1),
        ('|| index($2, "/final-members-20261210/tables/") || index($2, "/repilot-lr-20261209/tables/"))',
         '|| index($2, "/final-members-20261210/tables/") || index($2, "/repilot-lr-20261209/tables/") '
         f'|| index($2, "/{REL.split("/")[-1]}/tables/"))', 1),
    ], "connect_ms.sh"))


def post_roots(src):
    return subst(src, [
        ('"""GENERATED by final-members-20261210/make_final_c.py from pilot-c-20261209/check_input_roots.py: ROOTS gains\n',
         f'"""GENERATED by {REL.split("/")[-1]}/make_ms.py through final-members-20261210/make_final_c.py\'s roots_src, from\n'
         'pilot-c-20261209/check_input_roots.py: ROOTS gains\n', 1),
    ], "check_input_roots_f.py")


def post_carrier(raw):
    """make_final_c.carrier names its generator as {REL}/make_final_c.py; here that is make_ms.py through it."""
    return subst(raw.decode(), [(f"GENERATED by {REL}/make_final_c.py from ",
                                 f"GENERATED by {REL}/make_ms.py through final-members-20261210/make_final_c.py's carrier, from ", 1)],
                 "carrier-members.json").encode()


def build():
    pws = [m[1] for m in MODES.values()]
    if set(pws) & (FM_PWS | fm.pc_make.USED_PW | {fm.pc_make.PW_SUBMIT, fm.pc_make.PW_SMOKE}):
        raise Refused(f"a work dir is reused: {pws}")
    table, smoke = class_table()
    MS_TABLE.parent.mkdir(parents=True, exist_ok=True)
    pending = {MS_TABLE: table, MS_SMOKE: smoke}
    pending.update({dst: src.read_bytes() for dst, src in COPIES.items()})
    # final-members' generator, pointed at this package. Its build() reads FINAL and PRESUB from disk, so the class
    # table and the presubmit copy must already be written when it runs (main() writes them first, --check compares).
    orig = {k: getattr(fm, k) for k in ("login_src", "fetch_src", "launcher_src", "roots_src", "carrier")}
    fm.__dict__.update(
        REL=REL, MODES=MODES, OUTROOT="/Users/josephbailey/lr-data/ensemble-ms", FINAL=MS_TABLE,
        CARRIER=HERE / "tables/carrier-members.json", SMOKE_FINAL=MS_SMOKE,
        PERIOD=HERE / "tables/no-period.json", P_ARGV=HERE / "tables/no-period-argv.json",
        P_RECEIPT_REL=f"{REL}/no-period-receipt.txt", ROOTS_F=HERE / "check_input_roots_f.py",
        LOGIN=HERE / "login_ms.sh", FETCH=HERE / "fetch_ms.sh", LAUNCHER=HERE / "connect_ms.sh",
        PRESUB=HERE / "check_presubmit_f.py", SMOKE_CHECK=HERE / "check_smoke_receipt_f.py",
        smoke_final=lambda: smoke,
        login_src=lambda td, sums: post_login(orig["login_src"](td, sums)),
        fetch_src=lambda: post_fetch(orig["fetch_src"](), {"submit": table, "smoke": smoke}),
        launcher_src=lambda ls, fs, td: post_launcher(orig["launcher_src"](ls, fs, td)),
        roots_src=lambda: post_roots(orig["roots_src"]()),
        carrier=lambda: post_carrier(orig["carrier"]()),
    )
    return pending, fm.build


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    pending, fm_build = build()
    drift = [p for p, b in pending.items() if not p.exists() or p.read_bytes() != b]
    if a.check and drift:
        print("model-spread: DRIFT in " + ", ".join(p.relative_to(HERE).as_posix() for p in drift))
        return 1
    if not a.check:
        for p, b in pending.items():
            p.write_bytes(b)
    out = fm_build()
    if any("no-period" in p.name for p in out):
        raise Refused("final-members' build wrote a period table")
    drift = [p for p, b in out.items() if not p.exists() or p.read_bytes() != b]
    if a.check:
        print("model-spread: " + ("DRIFT in " + ", ".join(p.relative_to(HERE).as_posix() for p in drift) if drift else "OK"))
        return 1 if drift else 0
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        if p.suffix == ".sh":
            p.chmod(0o755)
    for p in {**pending, **out}:
        print(f"{sha(p.read_bytes())}  {p.relative_to(HERE).as_posix()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
