"""The ENSEMBLE reference-free pilot leg (declaration §6 "The reference-free pilot leg", §7 item 5; the director's
assignment and rulings D1-D4, 2026-12-10). Four members of the data wrapper ``ensemble_data.py`` (writer
``s5p_numerics``), one main job and one repeat job on ANOTHER node, preceded by a debug-QOS smoke at the SAME M:

====  ========  =================  ==================================================================================
 r1   139       C-ANCHOR (C-BIND)  U-A's central ``data_b-_j-`` (lane 4), its lane's background dump (lane 4)
 r2   139       C-ANCHOR (C-BIND)  U-A's set-A replica ``data_b1_j101`` (lane 0), its lane's background dump (lane 0)
 r3   139       reference-free     ``data_b51_j151``, no U-A reference, the designated dump (lane 4, declaration §0.1)
 r4   135       reference-free     ``data_b51_j151``, the stat replica beyond b50 (second read 3, finding 5)
====  ========  =================  ==================================================================================

What runs on the node is pilot-c's code (``../pilot-c-20261209/``, which ran the final same-code pilot), derived by
exact substitutions whose counts are asserted, with this package's tables. Each generated file and what differs:

* ``run_refree.py`` from ``run_pilot_c.py`` (``RUN_PAIRS``): one table step PER DEFINITION, keyed by its placeholder
  (``{TABLE}`` 135, ``{TABLE139}`` 139; one kinematics table per input digest, declaration §3.1); the repeat pass
  re-hashes each of the main pass's tables; and the preflight (run at login and at each pass's start) hashes every
  ``reads_hashed`` file against its pin and resolves every read's symlinks, refusing a read whose resolved path leaves
  the attempt's declared roots (its ``--input-root`` values and its validation's directory) or lies on the fence,
  printing each resolved path (the director, 2026-12-10, after cov2d's path-list answer);
* ``sbatch_refree.sh`` from ``sbatch_c.sh``: RUN is run_refree.py;
* ``check_roots_refree.py`` from ``check_input_roots.py``: each ensemble_data entry carries exactly its
  definition's roots (135: the four stage roots; 139: the three in-place roots that cov2d answered NO for), names its
  definition once, and its --reference lies in those roots and its --validation is the pinned marker;
* ``login_refree.sh`` from ``login_c.sh``: the modes, job prefixes ``ensrefree``/``ensrefrees``, the squeue gate
  (no ``enspilot*`` or ``ensrefree*`` job queued), the bound heredoc at THIS checkout, no tape references;
* ``fetch_refree.sh`` from ``fetch_c.sh``: the work dirs, and the tail of each table step's log;
* ``connect_refree.sh`` from ``connect_c.sh``: names, OUT root, the blinding scan over this package's tables.

Written from this file's constants (each pin cites its receipt): ``tables/attempts/r*/argv.json``,
``rosters/anchor-139.tsv`` (release format, the C-ANCHOR roster), ``rosters/refree.tsv`` (``ensemble-roster/1``),
``inputs/inputs-139.json`` and ``inputs/inputs-135.json`` (``ensemble-inputs/1``), ``tables/refree-members.json``
(submit: r1-r4) and ``tables/smoke-members.json`` (smoke: r1 and r3, one member per mode; both table steps).

``--check`` writes nothing and exits 1 if any file would change.

    python3 -I -B make_refree_leg.py [--check]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
PC = HERE.parent / "pilot-c-20261209"
REPO = HERE.parents[6]
_rp_spec = importlib.util.spec_from_file_location("render_power", REPO / "docs/orchestration/fleet-power/render_power.py")
render_power = importlib.util.module_from_spec(_rp_spec)
_rp_spec.loader.exec_module(render_power)
REL, PCREL = HERE.relative_to(REPO).as_posix(), PC.relative_to(REPO).as_posix()
ENTRY = "{W}/nd-unfolding/ensemble/ensemble_data.py"
WRITER = "s5p_numerics"
PRODUCER = "abdc88c52b909cfc1eb658ae97bd9defc8f640e7"       # pilot-c m1's producer; U-A's deploy-abdc88c5
P = "/pscratch/sd/j/josephrb"

# --- pins (each from a committed receipt; test_refree_leg.py re-reads every one)
UA = "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt"
B1 = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/manifest.txt"
STAGE_RECEIPT = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/"
                 "run-20261208T094415Z/c.out")
FETCH = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-run-20261209/"
         "submit-fetch-20261210T093229Z/s.out")
NPZ139 = (f"{P}/eav139-b1-run2/out/of_inputs_5d_v2.npz",
          "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f")
DUMP = {4: (f"{P}/eav139-u1a/lane4/out/bkg/bkg_dump.npz",
            "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"),
        0: (f"{P}/eav139-u1a/lane0/out/bkg/bkg_dump.npz",
            "6c7bebc50b0af24596a63233982c46a4886fbe9768094329208b917ea7b91d2d")}
UA_REF = {"r1": (f"{P}/eav139-u1a/lane4/out/o5/data_b-_j-.npz",
                 "5beac1b52a25df38e227a4114b79f82116bd23f240dd77020742bc1166c255ec", 95589),
          "r2": (f"{P}/eav139-u1a/lane0/out/rep0/data_b1_j101.npz",
                 "d46c66ddd8f54b8ee9a5474a663f4b16ffe6be57f32e9bb42ff8192f9a73986a", 94078)}
NPZ135 = (f"{P}/ensemble-stage-20261208/inputs/of_inputs_5d.npz",
          "07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f")
BKG135 = (f"{P}/ensemble-stage-20261208/inputs/bkg_dump.npz",
          "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955")
VAL_DIR = f"{P}/ensemble-pilot-c-20261209/main/m1-float32"
VALIDATION = {f"{VAL_DIR}/ensemble_data.done": "93d219d9f3e7d880b560ba64623089b39871abf2da5f922adacfb308048ccc8f",
              f"{VAL_DIR}/run.json": "a99f457b4afa0b54cfeda6c2a62207de99969c99a9ca226296d2370b31866ab5",
              f"{VAL_DIR}/SHA256SUMS": "cd35237dc95e7bfe53b0b3c0bcbc7bd0d80aaf29fbbec85115da196ab879fd41"}
VAL_DONE = f"{VAL_DIR}/ensemble_data.done"
CLASS = "C_stat set A"
ROOTS_135 = [f"{P}/ensemble-stage-20261208/{d}" for d in ("inputs", "bank", "bank_detector", "inputs-flux")]
ROOTS_139 = [f"{P}/eav139-b1-run2/out", f"{P}/eav139-u1a/lane0/out", f"{P}/eav139-u1a/lane4/out"]
# --- end pins

ROSTER_SUBMIT, ROSTER_SMOKE = "r1,r2,r3,r4", "r1,r3"
#: the director, 2026-12-11: the first smoke's login created ensemble-refree-smoke-20261211 before its preflight STOPped
#: (PYTHONPATH, below); that directory stays in place, and the smoke takes a new one
PW_SUBMIT, PW_SMOKE = "ensemble-refree-leg-20261211", "ensemble-refree-smoke2-20261211"
J_SUBMIT, J_SMOKE = "ensrefree", "ensrefrees"
TL_SUBMIT, TL_SMOKE = "00:45:00", "00:30:00"
THIS_SUBMIT, THIS_SMOKE = "1.5", "1.0"            # 2 jobs x 1 node x TL
OUTROOT = "/Users/josephbailey/fs4-readout-data/ensemble-refree-leg"
#: pscratch work dirs a pilot login already created (pilot-c's make_pilot_c.USED_PW and its two modes): never reused
USED_PW = {"ensemble-pilot-c-smoke-20261209", "ensemble-pilot-c-smoke-20261210", "ensemble-pilot-c-resmoke-20261210",
           "ensemble-pilot-c-20261209", "ensemble-pilot-20261208",
           "ensemble-refree-smoke-20261211"}      # this leg's first smoke (2026-12-11), STOPped at its preflight

TABLES_DIR, ATT = HERE / "tables", HERE / "tables/attempts"
FULL, SMOKE = TABLES_DIR / "refree-members.json", TABLES_DIR / "smoke-members.json"
ANCHOR, REFREE = HERE / "rosters/anchor-139.tsv", HERE / "rosters/refree.tsv"
INPUTS = {"139": HERE / "inputs/inputs-139.json", "135": HERE / "inputs/inputs-135.json"}
RUN, SBATCH, ROOTS = HERE / "run_refree.py", HERE / "sbatch_refree.sh", HERE / "check_roots_refree.py"
LOGIN, FETCHSH, LAUNCHER = HERE / "login_refree.sh", HERE / "fetch_refree.sh", HERE / "connect_refree.sh"
REPEAT = {"bitwise": ["product/ensemble-columns/*.npz", "product/ensemble-union/*.npz"],
          "products": ["product/*.npz"], "record": "run.json"}
FENCE = {"path": "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/"
                 "production-config.ready.json",
         "sha256": "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"}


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


def pilot_m1():
    """pilot-c's m1-float32 row: its code pins, producer and the receipted stage reads are this package's 135 ones."""
    doc = json.loads((PC / "tables/pilot-members.json").read_text())
    rows = [a for a in doc["attempts"] if a["attempt"] == "m1-float32"]
    if len(rows) != 1 or rows[0]["producer_commit"] != PRODUCER or doc["fence"] != FENCE:
        raise SystemExit("REFUSED: pilot-c's m1-float32 row, producer or fence is not the one this package names")
    return rows[0]


# ---------------------------------------------------------------- the member files
def producer_argv(npz, bkg, pairs):
    return ["--npz", npz[0], "--bkg", bkg[0], "--expect-npz-sha256", npz[1], "--expect-bkg-sha256", bkg[1],
            "--config", "R", "--iters", "5", "--construction", "data", f"--pairs={pairs}", "--tag", "data",
            "--threads", "32", "--out", "$OUT/product"]


MEMBERS = {   # attempt: (definition, mode, stem, npz, bkg, pairs)
    "r1": ("139", "reproduction", "data_b-_j-", NPZ139, DUMP[4], "-:-"),
    "r2": ("139", "reproduction", "data_b1_j101", NPZ139, DUMP[0], "1:101"),
    "r3": ("139", "reference-free", "data_b51_j151", NPZ139, DUMP[4], "51:151"),
    "r4": ("135", "reference-free", "data_b51_j151", NPZ135, BKG135, "51:151"),
}


def argv_files():
    return {ATT / name / "argv.json": dump(producer_argv(npz, bkg, pairs))
            for name, (_, _, _, npz, bkg, pairs) in MEMBERS.items()}


def anchor_roster():
    """The C-ANCHOR roster: ensemble_data's reproduction mode on 139 names its roster (no default), in the release
    manifest's format (ensemble_data.roster_member reads file_name, sha256, content and ensemble)."""
    head = ("ensemble\tset\treplica_id\tcontent\tfile_name\tsha256\tbytes\tlocation\tverification\tpin\tbytes_record\n")
    rows = [("central (CV) result", "central (139, U-A)", "central", "r1"),
            (CLASS, "b1-b50 (139, U-A)", "b1", "r2")]
    out = head
    for ensemble, set_, replica, att in rows:
        path, digest, size = UA_REF[att]
        out += "\t".join((ensemble, set_, replica, "fine-grid unfold", Path(path).name, digest, str(size),
                          f"pscratch:{path}", "U-A fetch, sha256 checked against steps.json", UA, UA)) + "\n"
    return out.encode()


def refree_roster(argvs):
    lines = ["# ensemble-roster/1", "definition\tclass\twriter\tstem\ttask_argv_sha256"]
    for name, (definition, mode, stem, *_rest) in MEMBERS.items():
        if mode == "reference-free":
            lines.append("\t".join((definition, CLASS, WRITER, stem, sha(argvs[ATT / name / "argv.json"]))))
    return ("\n".join(lines) + "\n").encode()


def input_manifests():
    """C-INPUT: every file a reference-free member reads matches ONE entry by path suffix. 139: each pin cites its
    binding receipt (a tracked file holding the sha256); 135: §2's pins, with the staging receipt."""
    def entry(path, digest, receipt, k):
        return {"name": "/".join(Path(path).parts[-k:]), "sha256": digest, "receipt": receipt}
    m139 = {"schema": "ensemble-inputs/1", "definition": "139",
            "inputs": [entry(*NPZ139, B1, 3), entry(*DUMP[4], UA, 5)]}
    m135 = {"schema": "ensemble-inputs/1", "definition": "135",
            "inputs": [entry(*NPZ135, STAGE_RECEIPT, 3), entry(*BKG135, STAGE_RECEIPT, 3)]}
    return {INPUTS["139"]: dump(m139), INPUTS["135"]: dump(m135)}


def roots_of(definition):
    return [x for r in (ROOTS_139 if definition == "139" else ROOTS_135) for x in ("--input-root", r)]


def table_cmd(key, definition, argv_rel):
    return [ENTRY, "--writer", WRITER, "--argv-json", "{W}/" + argv_rel, "--table", "{" + key + "}", "--make-table",
            "--out-root", "{ROOT}", "--definition", definition, *roots_of(definition), "--producer-repo", "{PROD}"]


def attempt_row(name, files, m1):
    definition, mode, stem, npz, bkg, pairs = MEMBERS[name]
    argv_rel = (ATT / name / "argv.json").relative_to(REPO).as_posix()
    key = "TABLE139" if definition == "139" else "TABLE"
    cmd = [ENTRY, "--writer", WRITER, "--argv-json", "{W}/" + argv_rel]
    inputs = {argv_rel: sha(files[ATT / name / "argv.json"])}
    hashed = {npz[0]: npz[1], bkg[0]: bkg[1]} if definition == "139" else {}
    receipted = {}
    if mode == "reproduction":
        ref, ref_sha, _ = UA_REF[name]
        roster = ANCHOR
        cmd += ["--reference", ref, "--expect-reference-sha256", ref_sha]
        hashed[ref] = ref_sha
    cmd += ["--table", "{" + key + "}", "--dtype", "float32", "--out", "{OUT}", "--out-root", "{ROOT}",
            "--definition", definition]
    if mode == "reference-free":
        roster, manifest = REFREE, INPUTS[definition]
        mrel = manifest.relative_to(REPO).as_posix()
        cmd += ["--reference-free", "--input-manifest", "{W}/" + mrel, "--expect-input-manifest-sha256",
                sha(files[manifest]), "--validation", VAL_DONE, "--expect-validation-sha256", VALIDATION[VAL_DONE]]
        inputs[mrel] = sha(files[manifest])
        hashed.update(VALIDATION)
    rrel = roster.relative_to(REPO).as_posix()
    cmd += ["--roster", "{W}/" + rrel, "--expect-roster-sha256", sha(files[roster]),
            *roots_of(definition), "--producer-repo", "{PROD}"]
    inputs[rrel] = sha(files[roster])
    if definition == "135":
        receipted = {p: m1["reads_receipted"][p] for p in (npz[0], bkg[0])}
    row = {"attempt": name, "member": f"refree-{name}", "name": stem, "writer": WRITER, "dtype": "float32",
           "wave": 1, "producer_commit": PRODUCER, "code_sha256": m1["code_sha256"], "cmd": cmd,
           "definition": definition, "mode": mode, "inputs_sha256": inputs,
           "producer_argv": producer_argv(npz, bkg, pairs), "reads_hashed": hashed, "reads_receipted": receipted,
           "relocation": {}, "read_pins": {}, "repeat": copy.deepcopy(REPEAT), "deferred": None, "gate": None}
    if mode == "reproduction":
        row.update(reference=UA_REF[name][0], reference_sha256=UA_REF[name][1])
    return row


def tables(files):
    m1 = pilot_m1()
    rows = {name: attempt_row(name, files, m1) for name in MEMBERS}
    steps = [{"key": "TABLE", "definition": "135", "path": "table/of_inputs_5d.table.npz",
              "producer_commit": PRODUCER,
              "cmd": table_cmd("TABLE", "135", (ATT / "r4/argv.json").relative_to(REPO).as_posix())},
             {"key": "TABLE139", "definition": "139", "path": "table/of_inputs_5d_v2.table.npz",
              "producer_commit": PRODUCER,
              "cmd": table_cmd("TABLE139", "139", (ATT / "r3/argv.json").relative_to(REPO).as_posix())}]
    for step, src in zip(steps, ("r4", "r3")):          # a step reads its argv's --npz and --bkg, as that member does
        named = {MEMBERS[src][3][0], MEMBERS[src][4][0]}
        step["reads_hashed"] = {k: v for k, v in rows[src]["reads_hashed"].items() if k in named}
        step["reads_receipted"] = {k: v for k, v in rows[src]["reads_receipted"].items() if k in named}

    def doc(names, note):
        return dump({"schema": "ensemble-refree-tables/1", "fence": FENCE, "tables": steps, "note": note,
                     "attempts": [rows[n] for n in names]})
    return (doc(ROSTER_SUBMIT.split(","), f"GENERATED by {REL}/make_refree_leg.py: the submit, r1-r4 in one wave."),
            doc(ROSTER_SMOKE.split(","), f"GENERATED by {REL}/make_refree_leg.py: the smoke, both table steps and "
                                         "r1 (C-ANCHOR) and r3 (reference-free), one member per mode."))


# ---------------------------------------------------------------- derived code (allowlisted substitutions)
RUN_HEADER = ('"""GENERATED by refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/run_pilot_c.py. It differs '
              'only in: one table\nstep per definition (the "tables" list, each keyed by its placeholder, {TABLE} 135 '
              'and {TABLE139} 139), the repeat\npass re-hashing each of the main pass\'s tables, and the preflight\'s '
              'check_resolved (every reads_hashed file hashed\nagainst its pin; every read, symlinks resolved, inside '
              'its attempt\'s declared roots and off the fence, each resolved\npath printed: the director, 2026-12-10), '
              'run BEFORE any read is stat\'ed, refusing an argv --npz/--bkg the\nattempt does not declare, and the same '
              'checks on each table step\'s reads (check_step_reads; second read 1,\n2026-12-11).\n\n')
CHECK_RESOLVED = '''

#: The declared scratch tree (make_refree_leg.P; a test holds them equal). The wrapper, the producers, the refs, the
#: pass roots and every declared read root lie inside it, as written and resolved: a root or a deploy that is a link
#: elsewhere does not approve itself (closure read 3, 2026-12-11: D1, D3).
SCRATCH = "/pscratch/sd/j/josephrb"
#: every path check_resolved or check_main_table resolved, and its target; recheck_resolved compares at a pass's end
RESOLVED = {}
_HASHED = {}
#: the wrapper's file arguments (ensemble_data.FILE_OPTIONS; a test holds them equal)
ARGV_FILE_OPTIONS = ("--npz", "--bkg", "--bank", "--weights-dir", "--flux-universe-file", "--eavail-ratio")
#: the cmd options these checks parse: each must be two tokens, never --opt=VALUE (read 4, A2)
PARSED_OPTIONS = ("--argv-json", "--input-root", "--validation", "--definition")


def note(path, real):
    """Keep ``path``'s resolved target for recheck_resolved; a path that resolved elsewhere before refuses (read 4,
    A3: two attempts may not see one spelling at two targets)."""
    path = str(path)
    if RESOLVED.setdefault(path, real) != real:
        raise Refused(f"{path} resolves to {real} now and to {RESOLVED[path]} before")
    return real


def inside_scratch(path, what):
    """``path``, written in normal form (absolute, no '.' or '..', no doubled '/'), lies strictly inside SCRATCH and
    resolves to the same place under SCRATCH's own target: a link ABOVE the scratch tree is followed, none below it
    (read 4, D3: a root may not alias another tree, even inside the scratch tree). Returns the target."""
    path, base = str(path).rstrip("/"), os.path.realpath(SCRATCH)
    real = os.path.realpath(path)
    if (path != os.path.normpath(path) or not path.startswith(SCRATCH.rstrip("/") + "/")
            or real != base + path[len(SCRATCH.rstrip("/")):]):
        raise Refused(f"{what} {path} resolves to {real}, not to its own place in the scratch tree {SCRATCH} ({base})")
    return note(path, real)


def check_inside(path, base):
    """A file the repeat reads from a pass's directory: a regular file, not a link, resolving inside ``base`` and on
    no .tape path (read 4, A4); returns its target."""
    real, root = os.path.realpath(path), os.path.realpath(base)
    if os.path.islink(path) or not os.path.isfile(path) or not real.startswith(root + "/") or names_tape(real):
        raise Refused(f"{path} is a link, not a file, outside {root} or on a .tape path ({real})")
    return Path(note(path, real))


def walk_links(top, what):
    """Every link under ``top`` (links not followed, nothing skipped: read 7, A4) resolves inside it, else refuse
    (reads 4-7, D1, A4). Each link is printed with its target, the inventory; returns how many there are."""
    links = 0
    for d, dirs, files in os.walk(top):
        for name in [*dirs, *files]:
            p = os.path.join(d, name)
            if os.path.islink(p):
                links += 1
                if not os.path.realpath(p).startswith(top + "/"):
                    raise Refused(f"{what}'s link {p} resolves to {os.path.realpath(p)}, outside {top}")
                print(f"resolved {what}: link {p} -> {os.path.realpath(p)}", flush=True)
    return links


def check_attempt_dir(path, base):
    """An attempt directory C-REPEAT compares: a directory resolving to its own place in its pass's directory
    ``base`` (read 5, A4: a redirected main/<attempt> may not authorize itself). So it and every file check_inside
    locates in it lie inside realpath(--main-root) or realpath(--root), which check_launch_fence proved neither lies
    on nor contains a protected path; .tape is refused by name."""
    real = os.path.realpath(path)
    if real != os.path.join(os.path.realpath(base), Path(path).name) or names_tape(real) or not os.path.isdir(real):
        raise Refused(f"the attempt directory {path} is not a directory at its own place in {base}, or is on .tape "
                      f"({real})")
    walk_links(real, "the attempt directory")        # read 6 (A4): no link below it leaves it before any glob
    return note(path, real)


def holds(path, roots):
    """``path`` is a directory above one of ``roots``; "/" is above every one (read 16: "/" + "/" is "//", which
    no root starts with)."""
    base = str(path).rstrip("/") + "/"
    return any(r.startswith(base) for r in roots)


def check_launch_fence(a, fence):
    """After the pinned fence is read and before any other deploy file: no launch directory lies on or contains a
    protected path (read 5, D1), so no file inside the deploy, the producers or the refs is a protected one (every
    link in the deploy resolves inside it)."""
    fence = [*fence, *(os.path.realpath(r) for r in fence)]
    #: read 10 (D1): and the launch directory <PW> itself (the producers directory's parent), so its own files
    #: (bound.sha256, repeat.jobid, the logs, the job script) are no protected path either
    dirs = {opt: getattr(a, opt) for opt in ("wrapper", "producers", "refs", "root", "main_root")}
    dirs["launch directory"] = os.path.dirname(os.path.realpath(a.producers))
    for opt, path in dirs.items():
        if path is not None:
            real = os.path.realpath(path)
            if fenced(real, fence) or holds(real, fence):
                raise Refused(f"--{opt.replace('_', '-')} {real} lies on or contains a cov2d protected path")
    #: read 12 (D1): the files the environment names for a process's startup (bash's BASH_ENV, sh's ENV, python's
    #: path variables, and this interpreter's sys.path, which each member's `python -B` also starts from) lie on no
    #: protected path, and the receipt records them. The installed toolchain itself is a ruled residual (the
    #: director, 2026-12-11). An empty PYTHONPATH entry is the working directory.
    for name in ("BASH_ENV", "ENV"):                 # read 13 (D1): bash expands these, and opens a relative one
        value = os.environ.get(name, "")             # from its own directory, so only a literal absolute path is
        if value and (not value.startswith("/") or any(c in value for c in "$`\\\\")):   # the file it opens
            raise Refused(f"the environment's {name} {value} is not a literal absolute path")
    env = [(name, os.environ.get(name, "")) for name in ("BASH_ENV", "ENV", "PYTHONHOME", "PYTHONUSERBASE")]
    #: read 17 (D1): the entries as CPython builds them: an empty value adds none, and each component (an empty one is
    #: the working directory) is made absolute and normalized, os.path.abspath, before anything is searched
    pythonpath = os.environ.get("PYTHONPATH", "")
    for p in (pythonpath.split(os.pathsep) if pythonpath else []):
        real = os.path.realpath(os.path.abspath(p))  # read 13 (D1): a member's python imports from below each entry:
        if fenced(real, fence) or holds(real, fence):   # so none contains a protected
            raise Refused(f"the environment's PYTHONPATH entry {p or '(empty)'} resolves to {real}, on or containing "
                          f"a cov2d protected path")       # path, and no link below it resolves onto or above one
        declared = sorted({os.path.realpath(x) for x in (a.wrapper, sys.prefix, sys.base_prefix)})
        if not any(real == r or real.startswith(r + "/") for r in declared):   # read 16 (D1): and inside a declared
            raise Refused(f"the environment's PYTHONPATH entry {p or '(empty)'} resolves to {real}, outside the "
                          f"declared roots {declared} (the wrapper, the interpreter's prefix)")   # root
        tops, seen = [real], set()                   # read 15 (D1): python follows a linked directory, so the walk
        while tops:                                  # does too: each linked directory's target is walked in turn
            top = tops.pop()                         # (once: a cycle of links ends)
            if top in seen:
                continue
            seen.add(top)
            for d, dirs, files in os.walk(top):
                for name in [*dirs, *files]:
                    q = os.path.join(d, name)
                    t = os.path.realpath(q)
                    if os.path.islink(q) and (fenced(t, fence) or holds(t, fence)):
                        raise Refused(f"the environment's PYTHONPATH entry {p}: its link {q} resolves to {t}, on or "
                                      f"containing a cov2d protected path")
                    if os.path.islink(q) and not any(t == r or t.startswith(r + "/") for r in declared):
                        raise Refused(f"the environment's PYTHONPATH entry {p}: its link {q} resolves to {t}, outside "
                                      f"the declared roots {declared}")
                    if os.path.islink(q):            # read 14 (D1): every link below an entry, with its target,
                        note(q, t)                   # is in the receipt (the inventory, as walk_links prints it)
                        print(f"resolved environment: PYTHONPATH link {q} -> {t}", flush=True)
                        if os.path.isdir(t):
                            tops.append(t)
        env.append(("PYTHONPATH", os.path.abspath(p)))
    env += [("sys.path", p) for p in sys.path]
    for name, path in env:
        if path:
            real = os.path.realpath(path)
            if fenced(real, fence):
                raise Refused(f"the environment's {name} {path} resolves to {real}, on a cov2d protected path")
            note(path, real)
            print(f"resolved environment: {name} {path} -> {real}", flush=True)


def hash_pinned(real):
    """The sha256 of ``real``, read through ONE open file whose fstat is the cache key (read 4, A5: a replaced file,
    or one rewritten in place with its mtime restored, which still moves its ctime, is hashed again)."""
    with open(real, "rb") as fh:
        st = os.fstat(fh.fileno())
        key = (real, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
        if key not in _HASHED:
            h = hashlib.sha256()
            for block in iter(lambda: fh.read(1 << 22), b""):
                h.update(block)
            _HASHED[key] = h.hexdigest()
    return _HASHED[key]


def authorize_launch(a):
    """Before any file is read (closure read 3, D1): the wrapper, the producers, the refs and the pass roots lie inside
    SCRATCH; every --tables file resolves inside the wrapper. Nothing is listed here (read 8): the producer clones
    are checked in walk_launch, after the fence check. The wrapper's own files are the clean checkout at M the job script verified (git status,
    bound.sha256; none of the commit's tracked links leaves the tree)."""
    RESOLVED.clear()
    _HASHED.clear()
    wrapper, prods = inside_scratch(a.wrapper, "--wrapper"), inside_scratch(a.producers, "--producers")
    for opt in ("refs", "root", "main_root"):
        if getattr(a, opt) is not None:
            inside_scratch(getattr(a, opt), "--" + opt.replace("_", "-"))
    for spec in a.tables:
        path = spec.rpartition(":")[0]
        if not os.path.realpath(path).startswith(wrapper + "/"):
            raise Refused(f"--tables {path} resolves to {os.path.realpath(path)}, outside the wrapper {wrapper}")
        note(path, os.path.realpath(path))
    print(f"resolved launch: --wrapper {a.wrapper} -> {wrapper}, --producers {a.producers} -> {prods}", flush=True)
    return wrapper


def walk_launch(a, wrapper):
    """After check_launch_fence and before any other read (read 7, D1): every link in the deploy and in each producer
    clone resolves inside it. Listing a tree before the fence check could list a protected directory."""
    links = walk_links(str(wrapper), "the deploy")    # every link in the deploy resolves inside it (read 4, D1)
    prods = os.path.realpath(a.producers)
    for d in sorted(Path(a.producers).glob("producer-*")):   # read 8 (D1): listed only after the fence check
        if d.is_symlink() or not d.is_dir() or os.path.realpath(d) != os.path.join(prods, d.name):
            raise Refused(f"the producer clone {d} is a link, not a directory, or outside {prods}")
        note(d, os.path.realpath(d))
        links += walk_links(os.path.realpath(d), "the producer clone")   # read 6 (D1): its code is read and hashed
    print(f"resolved launch: {links} links in the deploy and the producer clones, all inside", flush=True)
    print(f"resolved launch: so every deploy file resolves to {wrapper}/<its path>, or through a link listed above",
          flush=True)                                # read 6 (D1): the wrapper's implicit reads (H2 grid, roster)


def attempt_roots(att, values):
    """The read roots an attempt declares: each --input-root of its cmd, and the directory of its --validation."""
    cmd = fill(att["cmd"], {**BLIND_DUMMIES, **values})
    roots = [cmd[i + 1] for i, t in enumerate(cmd[:-1]) if t == "--input-root"]
    roots += [os.path.dirname(cmd[i + 1]) for i, t in enumerate(cmd[:-1]) if t == "--validation"]
    if not roots or not all(r.startswith("/") for r in roots):
        raise Refused(f"{att['attempt']}: no absolute declared read root")
    return roots


def argv_reads(argv):
    """Every value the producer argv gives a file option, in either spelling (--opt VALUE or --opt=VALUE)."""
    out = set()
    for j, u in enumerate(argv):
        k, eq, v = str(u).partition("=")
        if k in ARGV_FILE_OPTIONS:
            if not eq and j + 1 >= len(argv):
                raise Refused(f"the argv's {k} has no value")
            out.add(v if eq else argv[j + 1])
    return out


def check_deploy(att, cmd, values, fence):
    """Every cmd token under the deploy ({W}, the wrapper clone), the producer checkout ({PROD}) or the refs ({REF})
    resolves inside it, has no '..' component, is off the fence and names no .tape path (second read 2, 2026-12-11);
    each is printed. Only an --option=VALUE token is split at its first '=' (closure read 3, N1: a file name may hold
    one)."""
    bases = {k: note(values[k], os.path.realpath(str(values[k]))) for k in ("W", "PROD", "REF") if k in values}
    for k, real in sorted(bases.items()):
        if fenced(str(values[k]), fence) or fenced(real, fence) or names_tape(real):
            raise Refused(f"{att['attempt']}: the deploy {{{k}}} ({real}) is fenced or names .tape")
        print(f"resolved {att['attempt']}: {{{k}}} {values[k]} -> {real}", flush=True)
    for tok in cmd:
        if tok.startswith("--") and "=" in tok:
            tok = tok.split("=", 1)[1]
        for k, base in sorted(bases.items()):
            if tok.startswith(str(values[k]).rstrip("/") + "/"):
                real = os.path.realpath(tok)
                if ".." in Path(tok).parts or not real.startswith(base + "/"):
                    raise Refused(f"{att['attempt']}: {tok} resolves to {real}, outside its {{{k}}} {base}")
                if fenced(real, fence) or names_tape(real):
                    raise Refused(f"{att['attempt']}: {tok} ({real}) is fenced or names .tape")
                print(f"resolved {att['attempt']}: {tok} -> {real}", flush=True)


def check_resolved(att, filled, fence, values):
    """Every read the attempt names (reads, reads_receipted, reads_hashed), with every symlink resolved, lies inside
    the roots of its role (a record in a --validation directory: that directory; any other read: an --input-root;
    each root inside SCRATCH, resolved and printed) and, as written or resolved, under no cov2d protected path and on
    no .tape path; each receipted read is a regular file (it is compared by lstat); each reads_hashed file hashes to
    its pin at its resolved target (hashed once per file identity). Each resolved path is printed, so the login's OUT
    records it, and kept for recheck_resolved. Every file option of the attempt's --argv-json (the producer's own reads,
    either spelling) must be among the checked reads, and on definition 139 among the PINNED reads (closure read 3, D2);
    every deploy path in its cmd lies inside its deploy root."""
    cmd = fill(att["cmd"], {**BLIND_DUMMIES, **values})
    for tok in cmd:                                      # read 4 (A2 and its NIT): one spelling the checks parse
        if "=" in tok and tok.split("=", 1)[0] in PARSED_OPTIONS:
            raise Refused(f"{att['attempt']}: {tok} must be written as two tokens")
        if not tok.startswith("--") and "=" in tok:
            raise Refused(f"{att['attempt']}: the value {tok} holds an '='")
    roots = attempt_roots(att, values)                   # an attempt with no absolute declared root refuses
    fence = [*fence, *(os.path.realpath(r) for r in fence)]
    hashed = att.get("reads_hashed") or {}
    defs = [cmd[i + 1] for i, t in enumerate(cmd[:-1]) if t == "--definition"]
    if len(defs) > 1 or (defs and att.get("definition") not in (None, defs[0])):
        raise Refused(f"{att['attempt']}: its cmd's --definition {defs} is not its row's {att.get('definition')!r}")
    definition = defs[0] if defs else att.get("definition")
    check_deploy(att, cmd, values, fence)
    inputs = [cmd[i + 1] for i, t in enumerate(cmd[:-1]) if t == "--input-root"]
    vdirs = {os.path.dirname(cmd[i + 1]) for i, t in enumerate(cmd[:-1]) if t == "--validation"}
    vroots = [r for r in roots if r in vdirs]            # a record's roots, as attempt_roots declares them
    for r in sorted({*inputs, *vdirs}):
        real = inside_scratch(r, f"{att['attempt']}: the root")
        if fenced(real, fence) or holds(real, fence):
            raise Refused(f"{att['attempt']}: the root {r} ({real}) lies on or contains a cov2d protected path")
        print(f"resolved {att['attempt']}: root {r} -> {real}", flush=True)
    inputs, checked = [os.path.realpath(r) for r in inputs], {*filled.values(), *hashed}
    receipted = {filled.get(p, p) for p in att.get("reads_receipted") or {}}
    for i, t in enumerate(cmd[:-1]):
        if t == "--argv-json":                         # the producer's own reads (second reads 1 and 2, 2026-12-11)
            named = argv_reads(json.loads(Path(cmd[i + 1]).read_bytes()))
            if not named or not named <= checked:
                raise Refused(f"{att['attempt']}: its argv reads {sorted(named - checked)}, which it does not declare")
            if str(definition) not in ("135", "139"):
                raise Refused(f"{att['attempt']}: an attempt with an --argv-json names no definition 135 or 139")
            if str(definition) == "139" and not named <= set(hashed):
                raise Refused(f"{att['attempt']}: its definition-139 argv reads {sorted(named - set(hashed))} "
                              "with no sha256 pin")
    real_of = {}
    for path in sorted(checked):
        real = os.path.realpath(path)
        role = [os.path.realpath(d) for d in vroots] if os.path.dirname(path) in vdirs else inputs
        if not any(real == r or real.startswith(r + "/") for r in role):
            raise Refused(f"{att['attempt']}: {path} resolves to {real}, outside its declared roots {role}")
        if fenced(path, fence) or fenced(real, fence):
            raise Refused(f"{att['attempt']}: {path} ({real}) lies under a cov2d protected path")
        if names_tape(path) or names_tape(real):
            raise Refused(f"{att['attempt']}: {path} ({real}) names the staged root's .tape (the blinding rule)")
        if path in receipted and (os.path.islink(path) or not os.path.isfile(path)):
            raise Refused(f"{att['attempt']}: the receipted read {path} is not a regular file (it is compared by lstat)")
        real_of[path] = note(path, real)
        print(f"resolved {att['attempt']}: {path} -> {real}", flush=True)
    for path, digest in sorted(hashed.items()):
        if not HEX64.fullmatch(str(digest)):
            raise Refused(f"{att['attempt']}: {path} has no sha256 pin")
        real = real_of[path]
        got = hash_pinned(real)
        if got != digest:
            raise Refused(f"{att['attempt']}: {path} ({real}) is {got}, not its pin {digest}")
    return len(hashed)


def recheck_resolved():
    """At a pass's end, every path check_resolved or check_main_table resolved still resolves to the same target
    (closure read 3, D4 and D9: a link retargeted after the preflight is seen; one retargeted and restored before the
    end is not, and the wrapper's own C-INPUT and table checks bind the bytes it read). Returns the changed paths."""
    return {p: [r, os.path.realpath(p)] for p, r in sorted(RESOLVED.items()) if os.path.realpath(p) != r}


def check_main_table(path, main_root, fence):
    """The repeat's read of a main-pass table: resolved inside MAIN_ROOT/table, which is itself no link, and off the
    fence, before it is hashed (second read 2 and closure read 3, 2026-12-11); returns the resolved path, which the
    members then read."""
    real, base = os.path.realpath(path), os.path.realpath(Path(main_root) / "table")
    if base != os.path.join(os.path.realpath(main_root), "table"):
        raise Refused(f"the main pass's table directory resolves to {base}, not inside {main_root}")
    if (not real.startswith(base + "/") or fenced(real, [*fence, *(os.path.realpath(r) for r in fence)])
            or names_tape(real)):
        raise Refused(f"the main pass's table {path} resolves to {real}, outside {base}, onto the fence or .tape")
    note(path, real)
    print(f"resolved main table: {path} -> {real}", flush=True)
    return Path(real)


def check_step_reads(s, values, fence):
    """A table step's reads get the members' checks (second read 1, 2026-12-11: the smoke has no member reading the
    135 inputs its 135 table step reads): resolved inside the step's declared roots and off the fence, each pinned read
    hashed, then each receipted read by size and mtime_ns. Run before any table step is built, on every pass."""
    receipted = s.get("reads_receipted") or {}
    att = {"attempt": f"make-{s['key'].lower()}", "cmd": s["cmd"], "reads_hashed": s.get("reads_hashed") or {},
           "reads_receipted": receipted, "definition": s.get("definition")}
    checked = check_resolved(att, {p: p for p in receipted}, fence, values)
    for path, row in sorted(receipted.items()):
        st = os.lstat(path)
        if (st.st_size, st.st_mtime_ns) != (row["size"], row["mtime_ns"]):
            raise Refused(f"{att['attempt']}: {path} is not the receipted file (size or mtime_ns differs)")
        checked += 1
    return checked


def preflight('''
TABLE_CHECK_OLD = '''    with_table = [t for t in tables if t["table"] is not None]
    if len(with_table) != 1:
        raise Refused(f"{len(with_table)} --tables files carry a table entry, not exactly 1")
    return attempts, tables, with_table[0]["table"], fences[0]
'''
TABLE_CHECK_NEW = '''    with_table = [t for t in tables if t["table"] is not None]
    if len(with_table) != 1:
        raise Refused(f"{len(with_table)} --tables files carry a table entry, not exactly 1")
    specs = with_table[0]["table"]
    keys = [s.get("key") for s in specs] if isinstance(specs, list) else []
    if not keys or len(keys) != len(set(keys)) or not all(isinstance(k, str) and TABLE_KEY.fullmatch(k) for k in keys):
        raise Refused("the table steps must be a non-empty list with distinct keys TABLE<digits>")
    paths = [s.get("path") for s in specs]
    if len(paths) != len(set(paths)):
        raise Refused("two table steps share a path")
    used = {m for a in attempts if not a.get("deferred") for t in a["cmd"] for m in TABLE_USE.findall(t)}
    if not used <= set(keys):
        raise Refused(f"attempts name tables {sorted(used - set(keys))} that no table step makes")
    return attempts, tables, specs, fences[0]
'''
MAIN_OLD = '''        check_blinding("table", fill(spec["cmd"], {**BLIND_DUMMIES, "W": wrapper,
                                                   "PROD": producer(a.producers, spec["producer_commit"])}), [], wrapper)
'''
MAIN_NEW = '''        for s in spec:
            values = {"W": wrapper, "PROD": producer(a.producers, s["producer_commit"])}
            check_blinding(s["key"], fill(s["cmd"], {**BLIND_DUMMIES, **values}), [], wrapper)
            checked += check_step_reads(s, values, fence_roots(wrapper, fence))
'''
TABLE_OLD = '''        rel = spec["path"]
        if not re.fullmatch(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*", rel):
            raise Refused(f"the table path {rel!r} is not table/<file name>")
'''
TABLE_NEW = '''        for s in spec:
            if not re.fullmatch(r"table/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*", s["path"]):
                raise Refused(f"the table path {s['path']!r} is not table/<file name>")
'''
REPEAT_OLD = '''            table = a.main_root / rel
            if sha256_file(table) != main_rec["table"]["sha256"]:
                raise Refused("the main pass's table is not the one its record names")
'''
REPEAT_NEW = '''            if main_rec.get("pass_all") is not True or (main_rec.get("resolved_after") or {}).get("pass") is not True:
                raise Refused("the main pass's record is not a PASS (pass_all, resolved_after)")   # read 4, A3
            made = main_rec.get("table")
            if not isinstance(made, dict) or sorted(made) != sorted(s["key"] for s in spec):
                raise Refused("the main pass's record names other table steps")
            fence_list, checked_tables = fence_roots(wrapper, fence), {}
            for s in spec:
                table = check_main_table(a.main_root / s["path"], a.main_root, fence_list)
                if sha256_file(table) != made[s["key"]]["sha256"]:
                    raise Refused(f"the main pass's table {s['key']} is not the one its record names")
                checked_tables[s["key"]] = table
'''
BUILD_OLD = '''        if a.which == "main":
            table = root / rel
            cmd = fill(spec["cmd"], {**values, "PROD": producer(a.producers, spec["producer_commit"]),
                                     "TABLE": table})
            (root / "logs-table").mkdir()
            started = time.monotonic()
            proc, argv_, files = launch(cmd, root / "logs-table" / "make-table", a.srun, a.python, "make-table")
            rc = proc.wait()
            for fh in files:
                fh.close()
            record["table"] = {"path": str(table), "argv": argv_, "rc": rc,
                               "seconds": round(time.monotonic() - started, 3),
                               "sha256": sha256_file(table) if rc == 0 and table.is_file() else None}
            if record["table"]["sha256"] is None:
                (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\\n")
                print(f"STOP: the table step exited {rc}", file=sys.stderr)
                return 2
        else:
            record["table"] = {"path": str(table), "sha256": main_rec["table"]["sha256"], "from": "main pass"}
        values["TABLE"] = table.resolve()
'''
BUILD_NEW = '''        record["table"] = {}
        if a.which == "main":
            (root / "logs-table").mkdir()
        for s in spec:
            key = s["key"]
            if a.which == "main":
                table = root / s["path"]
                cmd = fill(s["cmd"], {**values, "PROD": producer(a.producers, s["producer_commit"]), key: table})
                step = f"make-{key.lower()}"
                started = time.monotonic()
                proc, argv_, files = launch(cmd, root / "logs-table" / step, a.srun, a.python, step)
                rc = proc.wait()
                for fh in files:
                    fh.close()
                record["table"][key] = {"path": str(table), "argv": argv_, "rc": rc,
                                        "seconds": round(time.monotonic() - started, 3),
                                        "sha256": sha256_file(table) if rc == 0 and table.is_file() else None}
                if record["table"][key]["sha256"] is None:
                    (root / "pilot-run.json").write_text(json.dumps(record, indent=1, sort_keys=True) + "\\n")
                    print(f"STOP: the table step {key} exited {rc}", file=sys.stderr)
                    return 2
            else:
                table = checked_tables[key]       # the path check_main_table resolved and hashed (closure read 3, D9)
                record["table"][key] = {"path": str(a.main_root / s["path"]), "resolved": str(table),
                                        "sha256": main_rec["table"][key]["sha256"], "from": "main pass"}
            values[key] = table.resolve() if a.which == "main" else table
'''
RUN_PAIRS = [
    ('"""The ENSEMBLE pilot\'s job driver: runs every', None, 1),
    ('    raw = (Path(wrapper) / fence["path"]).read_bytes()\n',
     '    raw = check_inside(Path(wrapper) / fence["path"], wrapper).read_bytes()   # read 7 (D1): inside the wrapper\n', 1),
    ("    python3 -I -B run_pilot.py --pass ", "    python3 -I -B run_refree.py --pass ", 3),
    ('The main pass builds the table once (the one "table" entry among the table files) at ROOT/<path>, its "path" being\n'
     "table/<file name>. The repeat pass reads the main pass's table at MAIN_ROOT/<path>, after re-hashing it against the main pass's record: the\n"
     "column meta carries the table's sha256, so a repeat on another table could not equal the first run.\n",
     'The main pass builds each table step once, in order (the one "tables" list among the table files; each step\'s\n'
     'cmd names its own key, {TABLE} or {TABLE139}), at ROOT/<path>, its "path" being table/<file name>, as the step\n'
     '"make-<key in lower case>". The repeat pass reads each of the main pass\'s tables at MAIN_ROOT/<path>, after\n'
     're-hashing it against the main pass\'s record: the column meta carries the table\'s sha256, so a repeat on another\n'
     'table could not equal the first run.\n', 1),
    ('SCHEMAS = ("ensemble-pilot-tables/1",)\n', 'SCHEMAS = ("ensemble-refree-tables/1",)\n', 1),
    ('PLACEHOLDER = re.compile(r"\\{[A-Z]+\\}")\n',
     'PLACEHOLDER = re.compile(r"\\{[A-Z0-9]+\\}")\nTABLE_KEY = re.compile(r"TABLE[0-9]*")\n'
     'TABLE_USE = re.compile(r"\\{(TABLE[0-9]*)\\}")\n', 1),
    ('"table": table.get("table")}', '"table": table.get("tables")}', 1),
    (TABLE_CHECK_OLD, TABLE_CHECK_NEW, 1),
    ('BLIND_DUMMIES = {"OUT": "/OUT", "ROOT": "/ROOT", "TABLE": "/TABLE", "REF": "/REF"}\n',
     'BLIND_DUMMIES = {"OUT": "/OUT", "ROOT": "/ROOT", "TABLE": "/TABLE", "TABLE139": "/TABLE139", "REF": "/REF"}\n', 1),
    ("\n\ndef preflight(", CHECK_RESOLVED, 1),
    ("        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n",
     "        checked += check_resolved(att, filled, roots, values)\n"
     "        for path, row in sorted(reads.items()):\n            st = os.lstat(filled[path])\n", 1),
    (MAIN_OLD, MAIN_NEW, 1),
    (TABLE_OLD, TABLE_NEW, 1),
    (REPEAT_OLD, REPEAT_NEW, 1),
    (BUILD_OLD, BUILD_NEW, 1),
    ("        attempts, tables, spec, fence = load_tables(a.tables, a.roster)\n",
     "        wrapper_real = authorize_launch(a)\n        attempts, tables, spec, fence = load_tables(a.tables, a.roster)\n", 1),
    ("        wrapper = a.wrapper.resolve()\n", "        wrapper = Path(wrapper_real)       # the target authorize_launch checked\n", 1),
    ('        if a.which == "preflight":\n            return 0\n',
     "        changed = recheck_resolved()                 # read 4 (A1): the login's preflight ends with the recheck\n"
     "        if changed:\n"
     "            raise Refused(f\"resolved paths changed during the preflight: {changed}\")\n"
     '        if a.which == "preflight":\n            return 0\n', 1),
    ('            main_rec = json.loads((a.main_root / "pilot-run.json").read_text())\n',
     '            main_rec = json.loads(check_inside(a.main_root / "pilot-run.json", a.main_root).read_text())\n', 1),
    ("                for rel in p1:\n                    _, a1 = common.read_npz_hashed(first / rel)\n",
     "                for rel in p1:\n"
     "                    row[\"resolved\"][\"files\"][rel] = [str(check_inside(first / rel, first)),\n"
     "                                                       str(check_inside(again / rel, again))]   # read 4, A4\n"
     "                    _, a1 = common.read_npz_hashed(first / rel)\n", 1),
    ("                for rel in p1:\n                    pair = [sha256_file(first / rel), sha256_file(again / rel)]\n",
     "                for rel in p1:\n"
     "                    row[\"resolved\"][\"files\"][rel] = [str(check_inside(first / rel, first)),\n"
     "                                                       str(check_inside(again / rel, again))]   # read 4, A4\n"
     "                    pair = [sha256_file(first / rel), sha256_file(again / rel)]\n", 1),
    ("        try:\n            m1, m2 = main_rec[\"attempts\"][name], rec[\"attempts\"][name]\n",
     "        try:\n"
     "            row[\"resolved\"] = {\"dirs\": [check_attempt_dir(first, main_root), check_attempt_dir(again, root)],\n"
     "                               \"files\": {}}                          # read 5, A4: recorded in c-repeat.json\n"
     "            m1, m2 = main_rec[\"attempts\"][name], rec[\"attempts\"][name]\n", 1),
    ("    roots = fence_roots(wrapper, fence)\n    checked = 0\n",
     "    roots = fence_roots(wrapper, fence)\n    check_launch_fence(a, roots)                     # read 5, D1\n"
     "    walk_launch(a, wrapper)                          # read 7, D1: no tree is listed before the fence check\n"
     "    checked = 0\n", 1),
    ("        ok = run_waves(attempts, values, a, root, record)\n",
     "        ok = run_waves(attempts, values, a, root, record)\n"
     "        changed = recheck_resolved()                 # closure read 3 (D4, D9): no link retargeted mid-pass\n"
     "        if a.which == \"repeat\":                       # read 4 (D9): the tables' bytes, at the pass's end\n"
     "            for k, t in sorted(checked_tables.items()):\n"
     "                if sha256_file(t) != made[k][\"sha256\"]:\n"
     "                    changed[str(t)] = \"its bytes changed during the pass\"\n"
     "        record[\"resolved_after\"] = {\"pass\": not changed, \"paths\": len(RESOLVED), \"changed\": changed,\n"
     "                                    \"resolved\": {str(k): v for k, v in sorted(RESOLVED.items())}}   # read 6, D9\n"
     "        if changed:\n"
     "            print(f\"STOP: resolved paths changed during the pass: {changed}\", file=sys.stderr)\n"
     "        ok &= not changed\n", 1),
]


def run_pairs():
    pairs = list(RUN_PAIRS)
    old = pairs[0][0]
    pairs[0] = (old, RUN_HEADER + old[3:], 1)
    return pairs


def reword_stage5(src, name):
    """The blinding comment inherited from pilot-c names two protected input categories. Say "protected" instead, so
    no outside-read packet that carries a generated file holds those names (P01, 2026-12-15). Matched by shape, so
    this generator does not spell them either. pilot-c's own files are FROZEN and keep their bytes."""
    src, n = re.subn(r"(stage-5 tar holds )[^ \n]+ and [^ \n]+( stage inputs\))", r"\1protected\2", src)
    if n != 1:
        raise SystemExit(f"REFUSED: {name}: the stage-5 tar comment occurs {n} times, not 1")
    return src


def run_src():
    src = (PC / "run_pilot_c.py").read_text()
    # pilot-c's own GENERATED header is replaced by this package's (one docstring)
    head = src[:src.index('The ENSEMBLE pilot\'s job driver: runs every')]
    if not head.startswith('"""GENERATED by pilot-c-20261209/make_pilot_c.py') or head.count('"""') != 1:
        raise SystemExit("REFUSED: run_pilot_c.py does not open with pilot-c's generated header")
    src = '"""' + src[len(head):]
    return reword_stage5(subst(src, run_pairs(), "run_pilot_c.py"), "run_pilot_c.py")


#: read 14 (D1): the shell twin of the wrapper's bounded_git() (ensemble_data.py:374-393), ONE text for the job
#: script and the login, so each of its mutants changes both
BGIT = ('bgit() { ( for v in $(compgen -e GIT_); do unset "$v"; done\n'
        '  HOME=/nonexistent-ensemble-git-home XDG_CONFIG_HOME=/nonexistent-ensemble-git-home GIT_CONFIG_NOSYSTEM=1 \\\n'
        '    GIT_CONFIG_GLOBAL=/dev/null git "$@" ); }\n')
#: the director, 2026-12-11 (the first smoke STOPped at its preflight: "the environment's PYTHONPATH entry
#: /opt/nersc/pymon resolves to /opt/nersc/pymon, outside the declared roots"): KEEP run_refree.py's gate and CLEAR
#: the variable. ONE text: in the login before its first python, and in the job script both before it sources its
#: environment (whose conda activation is a python) and after, before its first python (read 19). Each prints the
#: value it removes, literally (printf), into the receipt, labelled by where it ran
UNSET_LOGIN, UNSET_BEFORE_ENV, UNSET_AFTER_ENV = "at the login", "before the environment", "after the environment"


def unset_pythonpath(where):
    return ("# the director, 2026-12-11: no python started below reads PYTHONPATH. NERSC's environment sets it to its pymon\n"
            "# usage monitor (/opt/nersc/pymon), which nothing here needs, and run_refree.py's gate refuses an entry outside\n"
            "# the declared roots. The value removed is printed into the receipt.\n"
            f'if [ -n "${{PYTHONPATH+x}}" ]; then printf \'PYTHONPATH removed {where}: [%s]\\n\' "$PYTHONPATH"\n'
            f'else echo "PYTHONPATH removed {where}: none"; fi\n'
            "unset PYTHONPATH\n")


SBATCH_PAIRS = [
    ("# The COMBINED re-pilot's job script, GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/sbatch_pilot.sh:\n"
     "# only RUN (run_pilot_c.py) and these comments differ. One GPU node, m3246_g. Submitted twice by login_c.sh: the main pass, then\n",
     "# The reference-free pilot leg's job script, GENERATED by refree-leg-20261210/make_refree_leg.py from\n"
     "# pilot-c-20261209/sbatch_c.sh: only RUN (run_refree.py), the checks before the first git call (the <PW> link\n"
     "# guard, the git metadata checks, bounded git), the ROOT probe's -I, the PYTHONPATH unsets before and after the\n"
     "# environment is sourced, and these comments differ.\n"
     "# One GPU node, m3246_g.\n"
     "# Submitted twice by login_refree.sh: the main pass, then\n", 1),
    ("#   sbatch ... sbatch_c.sh <PW>", "#   sbatch ... sbatch_refree.sh <PW>", 1),
    ("(written by login_c.sh before", "(written by login_refree.sh before", 1),
    (f"\nRUN={PCREL}/run_pilot_c.py\n", f"\nRUN={REL}/run_refree.py\n", 1),
    ('case "$PASS" in main|repeat) ;; *) stop "pass must be main or repeat" ;; esac\n',
     'case "$PASS" in main|repeat) ;; *) stop "pass must be main or repeat" ;; esac\n'
     '# read 6 (D1): the files this script opens under <PW> outside the checkout are not links. No glob in this list\n'
     '# (read 8): bash expands a glob before the loop runs, so it would list a linked $DD before the check.\n'
     'for f in "$PW" "$DD" "$W" "$W/.git" "$PW/bound.sha256" "$PW/repeat.jobid" "$PW/logs"; do\n'
     '  [ ! -L "$f" ] || stop "$f is a link"\n'
     'done\n'
     '# read 8 (D1): the receipt at the end hashes only a directory this job\'s runner created\n'
     '[ ! -e "$PW/$PASS" ] && [ ! -L "$PW/$PASS" ] || stop "$PW/$PASS exists"\n'
     '# read 11 (D1): every git call runs as the wrapper\'s bounded_git() does: no inherited GIT_* variable, no system\n'
     '# or global config, an empty HOME (ensemble_data.py:374-393), so no account config can include another file\n'
     + BGIT +
     '# read 9 (D1): before any git, the wrapper\'s git metadata names no other git directory, object store or config\n'
     '# file (the shell twin of ensemble_data.check_git_dirs, which runs later, in the job\'s python)\n'
     '[ -d "$W/.git" ] && WG=$(realpath "$W/.git") || stop "$W/.git is not a directory"\n'
     '[ ! -e "$WG/commondir" ] && [ ! -e "$WG/objects/info/alternates" ] || stop "$WG names another git directory or object store"\n'
     '[ -f "$WG/config" ] && [ ! -L "$WG/config" ] || stop "$WG/config is a link or not a file"\n'
     '[ ! -e "$WG/config.worktree" ] && [ ! -L "$WG/config.worktree" ] || stop "$WG/config.worktree exists"   # read 10\n'
     '! grep -qiE \'^[[:space:]]*\\[[[:space:]]*include|fsmonitor|^[[:space:]]*worktree[[:space:]]*=\' "$WG/config" \\\n'
     '  || stop "$WG/config includes another file, sets a worktree or an fsmonitor"\n'
     '# read 12 (D1): and it holds only the keys a fresh `git clone` writes, so it names no file outside the tree\n'
     '# (core.excludesFile, core.attributesFile, core.hooksPath and the others, which a clone template could set)\n'
     'keys=$(bgit config --file "$WG/config" --name-only --list) || stop "could not list $WG/config"\n'
     'ok=\'^(core[.](repositoryformatversion|filemode|bare|logallrefupdates|ignorecase|precomposeunicode|symlinks)|\'\n'
     'ok+=\'remote[.]origin[.](url|fetch)|branch[.].+[.](remote|merge))$\'\n'
     'while IFS= read -r k; do [[ $k =~ $ok ]] || stop "$WG/config sets $k, a key a fresh clone does not write"; done <<< "$keys"\n', 1),
    ('for d in "$DD"/producer-*; do\n  c=${d##*/producer-}; h=$(git -C "$d" rev-parse HEAD)',
     'for d in "$DD"/producer-*; do\n'
     '  # read 7, 8 (D1): before git reads it, a producer is no link, and its .git is a file pointing into the wrapper\'s\n'
     '  # worktrees (as `git worktree add` at the login wrote it)\n'
     '  [ ! -L "$d" ] && [ -f "$d/.git" ] && [ ! -L "$d/.git" ] || stop "$d is a link, or its .git is not a regular file"\n'
     '  g=$(sed -n \'1s/^gitdir: //p\' "$d/.git"); case "$g" in /*) ;; *) g=$d/$g ;; esac   # read 9: as git resolves it\n'
     '  rg=$(realpath "$g" 2>/dev/null)\n'
     '  case "$rg/" in "$WG/worktrees/"?*) ;; *) stop "$d/.git points outside $W/.git/worktrees ($g)" ;; esac\n'
     '  # read 9 (D1): its commondir names the wrapper\'s .git, and it has no worktree config\n'
     '  [ -f "$rg/commondir" ] && [ ! -L "$rg/commondir" ] || stop "$rg/commondir is a link or not a file"\n'
     '  cd_=$(cat "$rg/commondir"); case "$cd_" in /*) ;; *) cd_=$rg/$cd_ ;; esac\n'
     '  [ "$(realpath "$cd_" 2>/dev/null)" = "$WG" ] || stop "$rg/commondir does not name $WG ($cd_)"\n'
     '  [ ! -e "$rg/config.worktree" ] && [ ! -L "$rg/config.worktree" ] || stop "$rg/config.worktree exists"\n'
     '  c=${d##*/producer-}; h=$(git -C "$d" rev-parse HEAD)', 1),
    ('h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain)',
     'h=$(bgit -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(bgit -C "$W" status --porcelain)', 1),
    ('h=$(git -C "$d" rev-parse HEAD) || stop "git rev-parse $c"; st=$(git -C "$d" status --porcelain)',
     'h=$(bgit -C "$d" rev-parse HEAD) || stop "git rev-parse $c"; st=$(bgit -C "$d" status --porcelain)', 1),
    ('source "$W/setup_salloc_env.sh" > "$PW/logs/env-$PASS.log" 2>&1\n',
     unset_pythonpath(UNSET_BEFORE_ENV) + 'source "$W/setup_salloc_env.sh" > "$PW/logs/env-$PASS.log" 2>&1\n'
     + unset_pythonpath(UNSET_AFTER_ENV), 1),
    ("\npython3 -c 'import ROOT' > /dev/null",
     "\n# read 12 (D1): -I, so the probe reads no PYTHONPATH or user site before the runner checks the environment\n"
     "# (ROOT is in the activated env's site-packages)\n"
     "python3 -I -c 'import ROOT' > /dev/null", 1),
]


def sbatch_src():
    return subst((PC / "sbatch_c.sh").read_text(), SBATCH_PAIRS, "sbatch_c.sh")


ROOTS_PAIRS = [
    ('"""The combined re-pilot\'s --input-root check (codex lane B, REPORT-11; the director\'s binding list, 2026-12-09).\n',
     '"""GENERATED by refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/check_input_roots.py. It differs only\n'
     'in the roots: each ensemble_data entry names its --definition exactly once, and carries exactly that definition\'s\n'
     'roots (ROOTS_BY_DEFINITION: 135 the four stage roots, 139 the three in-place roots cov2d answered NO for,\n'
     '2026-12-10); its --reference, if any, lies inside them, and its --validation, if any, is the pinned marker.\n\n'
     'The combined re-pilot\'s --input-root check (codex lane B, REPORT-11; the director\'s binding list, 2026-12-09).\n', 1),
    ('ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]\n',
     'ROOTS = [f"{STAGE}/inputs", f"{STAGE}/bank", f"{STAGE}/bank_detector", f"{STAGE}/inputs-flux"]\n'
     f'ROOTS_139 = {ROOTS_139!r}\n'
     'ROOTS_BY_DEFINITION = {"135": ROOTS, "139": ROOTS_139}\n'
     f'VALIDATION = {VAL_DONE!r}\n', 1),
    ("def inside(path):\n", "def inside(path, roots=ROOTS):\n", 1),
    ("    return any(norm == r or norm.startswith(r + \"/\") for r in ROOTS)\n",
     "    return any(norm == r or norm.startswith(r + \"/\") for r in roots)\n", 1),
    ('    roots = option_values(cmd, "--input-root")\n    if roots != ROOTS:\n'
     '        raise Refused(f"{label}: --input-root is {roots}, not the stage roots {ROOTS}")\n',
     '    definitions = option_values(cmd, "--definition")\n'
     '    if len(definitions) != 1 or definitions[0] not in ROOTS_BY_DEFINITION:\n'
     '        raise Refused(f"{label}: --definition is {definitions}, not exactly one of {sorted(ROOTS_BY_DEFINITION)}")\n'
     '    want = ROOTS_BY_DEFINITION[definitions[0]]\n'
     '    roots = option_values(cmd, "--input-root")\n    if roots != want:\n'
     '        raise Refused(f"{label}: --input-root is {roots}, not the {definitions[0]} roots {want}")\n'
     '    if option_values(cmd, "--validation") not in ([], [VALIDATION]):\n'
     '        raise Refused(f"{label}: --validation is not the pinned marker {VALIDATION}")\n', 1),
    ("    paths = []\n    for argv in argvs:\n",
     "    paths = list(option_values(cmd, \"--reference\"))\n    for argv in argvs:\n", 1),
    ("    outside = sorted({p for p in paths if not inside(p)})\n",
     "    outside = sorted({p for p in paths if not inside(p, want)})\n", 1),
    ('        if doc.get("table"):\n            rows.append((doc["table"]["cmd"], f"{Path(f).name}: the table step", None))\n',
     '        if "table" in doc or not isinstance(doc.get("tables"), list) or not doc["tables"]:\n'
     '            raise Refused(f"{Path(f).name}: no \\"tables\\" list of table steps (or a pilot \\"table\\" entry)")\n'
     '        rows += [(s["cmd"], f"{Path(f).name}: the table step {s.get(\'key\')}", None) for s in doc["tables"]]\n', 1),
    ('raise Refused(f"{label}: outside the stage roots: {outside}")', 'raise Refused(f"{label}: outside its roots: {outside}")', 1),
    ('print(f"input roots: {entries} ensemble_data entries carry the {len(ROOTS)} stage roots; {paths} named paths inside")',
     'print(f"input roots: {entries} ensemble_data entries carry their definition\'s roots; {paths} named paths inside")', 1),
]


def roots_src():
    return subst((PC / "check_input_roots.py").read_text(), ROOTS_PAIRS, "check_input_roots.py")


def bound_files(generated):
    """The login's bound set: the wrapper and what it imports and reads in its checkout (the receipts C-INPUT
    checks), the environment script, this package's node code and every table, roster, manifest and argv."""
    files = [p for p in (REPO / "nd-unfolding/ensemble").glob("*.py") if not p.name.startswith("test_")]
    files += [REPO / "nd-unfolding/evw5d/evw5d.py", REPO / "nd-unfolding/ess_e/ess_capture.py",
              REPO / "setup_salloc_env.sh", REPO / FENCE["path"], REPO / UA, REPO / B1, REPO / STAGE_RECEIPT]
    rels = {p.relative_to(REPO).as_posix() for p in files} | set(generated)
    return sorted(rels)


def login_src(full, smoke, files):
    modes = (
        'case "$MODE" in\n'
        f'  submit) J={J_SUBMIT}; PW=$P/{PW_SUBMIT}; ROSTER={ROSTER_SUBMIT}\n'
        f'          TABLES=$TABLES_SUBMIT; FLUX_SCHEDULED=$FLUX_SUBMIT; QOS=regular; THIS={THIS_SUBMIT}; TL={TL_SUBMIT} ;;\n'
        f'  smoke)  J={J_SMOKE}; PW=$P/{PW_SMOKE}; ROSTER={ROSTER_SMOKE}\n'
        f'          TABLES=$TABLES_SMOKE; FLUX_SCHEDULED=$FLUX_SMOKE; QOS=debug; THIS={THIS_SMOKE}; TL={TL_SMOKE} ;;\n'
        '  *) echo "STOP mode must be submit or smoke"; exit 2 ;;\n'
        'esac\n')
    src = (PC / "login_c.sh").read_text()
    old_modes = src[src.index('case "$MODE" in\n'):src.index("DD=$PW/deploy; W=$DD/wrapper\n")]
    src = subst(src, [
        ("# The COMBINED re-pilot's login step (saul), sent on stdin by connect_c.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_login.sh. The modes differ\n",
         "# The reference-free pilot leg's login step (saul), sent on stdin by connect_refree.sh as `bash -s <M> submit|smoke`.\n"
         "# GENERATED by refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/login_c.sh (from pilot_login.sh). The\n"
         "# tape-reference step is gone (no member reads a tape reference). The modes differ\n", 1),
        ("# step and one member per wrapper kind). The committed tables' --input-root pairs are checked (check_input_roots.py)\n",
         "# steps and one member per mode). The committed tables' --input-root pairs are checked (check_roots_refree.py)\n", 1),
        ("#   6. the PREFLIGHT (run_pilot.py --pass preflight): ", "#   6. the PREFLIGHT (run_refree.py --pass preflight): ", 1),
        ("#      fenced before it is touched, receipted reads by size and mtime_ns;\n",
         "#      fenced before it is touched, receipted reads by size and mtime_ns; every sha256-pinned read (the in-place 139\n"
         "#      inputs, the U-A references, the validation's records) re-hashed against its pin, and every read, symlinks\n"
         "#      resolved, inside its attempt's declared roots and off the fence, each resolved path printed into the OUT;\n", 1),
        (f"\nHC={PCREL}\n", f"\nHC={REL}\n", 1),
        ("NEED_KIB=52428800                  # 50 GiB: one 1.1 GB table, 2 x 8 attempts' products, columns and side files\n",
         "NEED_KIB=52428800                  # 50 GiB: two 1.1 GB tables, 2 x 4 attempts' products, columns and side files\n", 1),
        (old_modes, modes, 1),
        ("[ \"$(printf '%s\\n' \"$sq\" | awk -v j=enspilot 'index($2, j) == 1' | wc -l | tr -d ' ')\" = \"0\" ] || stop \"an enspilot* job is queued or running\"",
         "[ \"$(printf '%s\\n' \"$sq\" | awk 'index($2, \"enspilot\") == 1 || index($2, \"ensrefree\") == 1' | wc -l | tr -d ' ')\" = \"0\" ] || stop \"an enspilot* or ensrefree* job is queued or running\"", 1),
        ('"$PYL" -I -B "$W/$HC/check_input_roots.py" "${TF[@]}"', '"$PYL" -I -B "$W/$HC/check_roots_refree.py" "${TF[@]}"', 1),
        ('"$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight', '"$PYL" -I -B "$W/$HC/run_refree.py" --pass preflight', 1),
        ('(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" --work "$PW/refs-tar") || stop "the tape references"\n',
         "", 1),
        ("\nJOB=$PW/job/sbatch_c.sh\n", "\nJOB=$PW/job/sbatch_refree.sh\n", 1),
        ('echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"\n',
         'echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"\n' + unset_pythonpath(UNSET_LOGIN), 1),
        ('git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone\n'
         'st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"\n',
         '# read 13 (D1): every git call here runs as the job script\'s bgit() does (no GIT_* variable, no global config, an\n'
         '# empty HOME), and the clone takes no template, so no account config or template names a file git reads. The\n'
         '# clone alone keeps the system config (the installed git: the ruled toolchain class), for the site\'s https.\n'
         + BGIT +
         '( for g in $(compgen -e GIT_); do unset "$g"; done\n'
         '  HOME=/nonexistent-ensemble-git-home XDG_CONFIG_HOME=/nonexistent-ensemble-git-home GIT_CONFIG_GLOBAL=/dev/null \\\n'
         '    git clone --quiet --template= "$URL" "$W" ) && bgit -C "$W" checkout --quiet --detach "$M" || stop clone\n'
         'st=$(bgit -C "$W" status --porcelain) || stop "git status"; h=$(bgit -C "$W" rev-parse HEAD) || stop "git rev-parse"\n', 1),
        ('  git -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"\n'
         '  st=$(git -C "$DD/producer-$c" status --porcelain) || stop "git status $c"; h=$(git -C "$DD/producer-$c" rev-parse HEAD)',
         '  bgit -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"\n'
         '  st=$(bgit -C "$DD/producer-$c" status --porcelain) || stop "git status $c"; h=$(bgit -C "$DD/producer-$c" rev-parse HEAD)', 1),
        ('cp "$W/$HC/sbatch_c.sh" "$JOB"', 'cp "$W/$HC/sbatch_refree.sh" "$JOB"', 1),
        ("awk -v f=\"$HC/sbatch_c.sh\"", "awk -v f=\"$HC/sbatch_refree.sh\"", 1),
    ], "login_c.sh")
    block = (f'TABLES_SUBMIT="{FULL.relative_to(REPO).as_posix()}:{sha(full)}"\nFLUX_SUBMIT=0\n'
             f'TABLES_SMOKE="{SMOKE.relative_to(REPO).as_posix()}:{sha(smoke)}"\nFLUX_SMOKE=0\n')
    src, n = re.subn(r"(# --- TABLES)[^\n]*\n.*?(# --- end TABLES\n)",
                     lambda m: m[1] + " (written by make_refree_leg.py; its --check fails on any drift)\n" + block + m[2],
                     src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no TABLES block")
    generated = {p.relative_to(REPO).as_posix(): sha(b) for p, b in files.items()
                 if p not in (LOGIN, FETCHSH, LAUNCHER)}
    sums = "".join(f"{generated.get(f) or sha(REPO / f)}  {f}\n" for f in bound_files(generated))
    src, n = re.subn(r"(<<'SUMS'\n).*?(\nSUMS\n)", lambda m: m[1] + sums.rstrip("\n") + m[2], src, count=1, flags=re.S)
    if n != 1:
        raise SystemExit("REFUSED: no SUMS heredoc")
    return src


FETCH_PAIRS = [
    ("# The COMBINED re-pilot's fetch (saul), sent on stdin by connect_c.sh as `bash -s fetch submit|smoke`. GENERATED\n"
     "# by pilot-c-20261209/make_pilot_c.py from pilot-20261208/pilot_fetch.sh: only the choice of PW differs.",
     "# The reference-free pilot leg's fetch (saul), sent on stdin by connect_refree.sh as `bash -s fetch submit|smoke`.\n"
     "# GENERATED by refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/fetch_c.sh: only the choice of PW and\n"
     "# the tail of EACH table step's log differ.", 1),
    ("  submit) PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-20261209 ;;\n",
     f"  submit) PW=/pscratch/sd/j/josephrb/{PW_SUBMIT} ;;\n", 1),
    ("  smoke)  PW=/pscratch/sd/j/josephrb/ensemble-pilot-c-resmoke-20261210 ;;\n",
     f"  smoke)  PW=/pscratch/sd/j/josephrb/{PW_SMOKE} ;;\n", 1),
    ('  [ -f "$PW/$pass/logs-table/make-table.err" ] && { echo "== TAIL $pass/logs-table/make-table.err"; '
     'tail -n 80 "$PW/$pass/logs-table/make-table.err"; }\n',
     '  for f in "$PW/$pass"/logs-table/*.err; do\n'
     '    [ -f "$f" ] && { echo "== TAIL $pass/logs-table/${f##*/}"; tail -n 80 "$f"; }\n'
     '  done\n', 1),
]


def fetch_src():
    return subst((PC / "fetch_c.sh").read_text(), FETCH_PAIRS, "fetch_c.sh")


def launcher_src(login_sha, fetch_sha):
    src = subst((PC / "connect_c.sh").read_text(), [
        ("# The COMBINED re-pilot's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# pilot-c-20261209/make_pilot_c.py from pilot-20261208/connect_pilot.sh.\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_c.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_c.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs); fetch\n"
         "# sends fetch_c.sh as `bash -s fetch submit|smoke`",
         "# The reference-free pilot leg's laptop launcher: ONE attached connect to saul per call. GENERATED by\n"
         "# refree-leg-20261210/make_refree_leg.py from pilot-c-20261209/connect_c.sh: names, the OUT root and the blinding\n"
         "# scan's table directories differ.\n"
         "#   connect_refree.sh <sha256 of this file named in the GO> <cov2d window token> submit|smoke <M> [--check-only]\n"
         "#   connect_refree.sh <sha256 of this file named in the GO> <cov2d window token> fetch submit|smoke [--check-only]\n"
         "# submit|smoke sends login_refree.sh as `bash -s <M> submit|smoke` (the deploy at M, the gates, the two sbatch jobs);\n"
         "# fetch sends fetch_refree.sh as `bash -s fetch submit|smoke`", 1),
        ("\nOUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-pilot-c\n", f"\nOUTROOT={OUTROOT}\n", 1),
        ("\nSL=$HERE/login_c.sh\nSF=$HERE/fetch_c.sh\n", "\nSL=$HERE/login_refree.sh\nSF=$HERE/fetch_refree.sh\n", 1),
        ('on && (index($2, "/pilot-20261208/tables/") || index($2, "/pilot-20261208/lr/") || index($2, "/pilot-c-20261209/tables/"))',
         'on && (index($2, "/refree-leg-20261210/tables/") || index($2, "/refree-leg-20261210/rosters/") || '
         'index($2, "/refree-leg-20261210/inputs/"))', 1),
    ], "connect_c.sh")
    src = reword_stage5(src, "connect_c.sh")
    for key, value in (("SL_SHA", login_sha), ("SF_SHA", fetch_sha)):
        src, n = re.subn(rf"^{key}=.*$", f"{key}={value}", src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit(f"REFUSED: no {key}= line")
    return render_power.apply(src)


def build():
    used = sorted({PW_SUBMIT, PW_SMOKE} & USED_PW)
    if used or PW_SUBMIT == PW_SMOKE:
        raise SystemExit(f"REFUSED: work dir {used or PW_SMOKE} already exists on pscratch or is shared by both modes")
    files = argv_files()
    files[ANCHOR] = anchor_roster()
    files[REFREE] = refree_roster(files)
    files.update(input_manifests())
    full, smoke = tables(files)
    files.update({FULL: full, SMOKE: smoke, RUN: run_src().encode(), SBATCH: sbatch_src().encode(),
                  ROOTS: roots_src().encode()})
    login = login_src(full, smoke, files).encode()
    fetch = fetch_src().encode()
    files.update({LOGIN: login, FETCHSH: fetch, LAUNCHER: launcher_src(sha(login), sha(fetch)).encode()})
    return files


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    out = build()
    drift = [p.relative_to(HERE).as_posix() for p, b in out.items() if not p.exists() or p.read_bytes() != b]
    if a.check:
        print("refree-leg: " + ("DRIFT in " + ", ".join(drift) if drift else "OK"))
        return 1 if drift else 0
    for p, b in out.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        p.chmod(0o755 if p.suffix == ".sh" else 0o644)
    for p in out:
        print(f"{sha(p)}  {p.relative_to(HERE).as_posix()}")
    print(f"changed: {', '.join(drift) or 'nothing'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
