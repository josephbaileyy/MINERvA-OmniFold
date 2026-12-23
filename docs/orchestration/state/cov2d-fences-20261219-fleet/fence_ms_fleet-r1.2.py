"""cov2d's independent fence (FENCE_OUT) of limitation-resolver's MODEL SPREAD (B) package (model-spread-b-20261211/) for
ONE window at M, on omni-fleet. Rev 1.1 (2026-12-18, DIR-RULING-MS-NAMED-ATIME-1218): section 7's NAMED is filled per
the ruling, as placeholders resolved at run time from the tables (no NERSC literal in the fence): the three closed LL5D
pilot-part records (both modes) and, for the SUBMIT only, the two REF-G1 atime records (item 2; basis
DIR-RULING-F0SMOKE-NAMED-20261217); RCPT stays unset (fail closed). Rev 1 (2026-12-18, cov2d DRAFT, the director's ~07:27Z ask: "Draft the model-spread
fence now from LR's package at main, and re-pin to the PR head when it lands"): ported from fence_finalp_fleet.py rev
1.2 (e0276834), because the package is final-members' login/fetch/launcher made by the same generator
(make_final_c.py via make_ms.py) and runs pilot-c's code unchanged. Modes: smoke (J=enspilotms, debug, TL 0:30, THIS
1.0, tables smoke-ms.json + carrier-members.json) and submit (J=enspilotm, regular, TL 1:00, THIS 2.0, tables
model-spread.json + carrier-members.json; only with a committed smoke PASS at the same M, read from HEAD: M..HEAD may
name only smoke-pass.txt and RCPT). GO pins below are the package at origin/main 772b145a (RE-PIN at LR's PR merge M).
COUNT-ONLY output: no protected entry, union entry or hitting candidate is printed (hits print as <PROTECTED-HIT>, gates
give counts). It imports nothing from the package.
Sections (any gate -> STOP rc 1; usage/read error rc 2):
  0. M is on origin/main; prot.txt is the 36; connect_ms.sh at M is the GO's sha; its SL_SHA/SF_SHA pins are
     login_ms.sh / fetch_ms.sh at M AND the GO's two shas; the run RCMD is exact; the connect's mode case admits MODE;
     make_ms.py --check passes at M (a detached worktree at M, removed after).
  0p. submit only: HEAD (argv) descends from M and is on a remote-tracking branch; M..HEAD changes only
     PKG/smoke-pass.txt and files under RCPT (LR's committed smoke receipt dir; UNSET in rev 1 -> a gate: LR names it);
     smoke-pass.txt at HEAD is M's lines (none if absent at M) plus exactly one appended line, "smoke PASS M=<M>
     RECEIPT=<RCPT/.../s.out> SHA256=<sha>", and that file at HEAD has that sha (check_smoke_receipt_f.py's form).
  1. the mode's tables (class table + carrier-members.json) at M are the login's TABLES_<MODE> line exactly (both rel:sha)
     and each a BOUND row; the class table's attempts are exactly the mode's ROSTER and its "from" pin re-hashes; the
     carrier has no attempts, its fence pin re-hashes, its receipt is a BOUND row at its sha. Reads = each attempt's
     "reads" keys, the NERSC literals of its cmd, its reference_tape hpss_tar, the carrier's flux_addendum path and the
     NERSC literals of every {W}/ .json its table cmd names; roots = the carrier's --input-root values and staging_root.
     Every absolute path vs the 36; no ".tape" component in the tables.
  2. P= in the login; the mode's case lines are exact (J, PW, ROSTER; TABLES, QOS, THIS, TL); the PW and PYL vs the 36.
  3. every NERSC path literal in the package code (test_, mutants_, plants_, read-, receipts out; tables/ = the mode's
     two tables) and in the BOUND rows outside the package (.py/.sh), ALLOW_LIT blobs excepted (their ruled sha), and the
     ancestors of every candidate below the user roots that are ABOVE a protected path.
  3b. E = the AST import closure of pilot-c's run_pilot_c.py and of every repo .py the attempts' and the carrier
     table's cmd name, + launch literals + evw5d -> ess_capture; G1-G5 as fence_finalp (E files not BOUND: INFO).
  4. the union of cov2d_protected_paths in *.json at M vs every candidate; |union - 36| printed, > 0 a gate (D02).
  6. every package blob is mode 100644, but connect_ms.sh, login_ms.sh and fetch_ms.sh may be 100755.
  7. atime-named files at M naming one of the job's own candidates (reads, roots, the mode's PW; a name match is x
     followed by no path-name character): a gate unless NAMED/RULED below. NAMED (rev 1.1, DIR-RULING-MS-NAMED-ATIME-1218)
     is NAMED_SPEC resolved at run time for the MODE: each placeholder must resolve to exactly one own candidate (else
     a gate); a NAMED file may name only its resolved list; a NAMED file that names none of its list is stale (a gate).
  8. job names: FAMILIES = J_main,J_repeat (the window's); the login's two sbatch lines are exact (main held, repeat
     afterany:$main); the SB array is exact; no other sbatch line.
  9. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows): each is mapped. ARRAYSA map (ensarra*): login_arrays_a.sh
     at ARR_M (68273e62, #2283) builds PW only as P/ensemble(-debug)-arraysa-*; no MS read/root/PW under those prefixes.
     REBIND map (ensrbd_lat) as fence_finalp.
Verdict: "RESULT: CLEAR" rc 0, or "RESULT: STOP (n gates)" rc 1; rc 2 (RESULT: STOP (read error)) on a read error.

usage: python3 -I -B fence_ms_fleet.py M smoke
       python3 -I -B fence_ms_fleet.py M submit HEAD
"""
import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

REPO = "/home/agent/wt-cov2d"
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-b-20261211"
HC = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209"
PROT_FILE = os.path.expanduser("~/cov2d-ops/fence-ll5drerun-7301ac57/prot.txt")
PROT_SHA = "9de02274bd834d11"
PY = os.path.expanduser("~/miniconda3/bin/python3")
# GO pins (rev 1.2): LR ms139 PR 1 #2317 head 238d1ee3 (connect 04eccd60, fetch 247d5595, login unchanged); confirm at its merge M
GO_SHA = "04eccd60048d1144c63ee81badbebb04bb7399fd0f9c6fac9bb0149adc8d068f"   # connect_ms.sh
GO_SL = "e766f547628e6c693b7482060bdf871f56bf8eb87197b4b28575efb0fe2008d4"    # login_ms.sh
GO_SF = "247d5595524e88be9845c636a7375217df11cadd93cad9c52e61b7a7b52a8978"    # fetch_ms.sh
RCMD_EXACT = 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE" ;;'
TCARRIER = "tables/carrier-members.json"
MODES = {
    "smoke": {"case": "  smoke) J=enspilotms; PW=$P/ensemble-ms-smoke-20261212; ROSTER=ms_tune_v1,ms_closure_tune_v1",
              "opts": "          TABLES=$TABLES_SMOKE; QOS=debug; THIS=1.0; TL=00:30:00 ;;",
              "tvar": "TABLES_SMOKE", "J": "enspilotms", "pw": "ensemble-ms-smoke-20261212",
              "table": "tables/smoke-ms.json", "roster": ["ms_tune_v1", "ms_closure_tune_v1"]},
    "submit": {"case": "  submit) J=enspilotm; PW=$P/ensemble-ms-20261212; ROSTER=ms_tune_v1,ms_genie_mec,ms_nuwro,ms_gibuu,ms_closure_tune_v1,ms_closure_nuwro",
               "opts": "          TABLES=$TABLES_SUBMIT; QOS=regular; THIS=2.0; TL=01:00:00 ;;",
               "tvar": "TABLES_SUBMIT", "J": "enspilotm", "pw": "ensemble-ms-20261212",
               "table": "tables/model-spread.json",
               "roster": ["ms_tune_v1", "ms_genie_mec", "ms_nuwro", "ms_gibuu", "ms_closure_tune_v1", "ms_closure_nuwro"]},
}
SB_EXACT = 'SB=(-A m3246_g -q "$QOS" -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")'
SB_MAIN = 'main=$(sbatch --parsable --hold "${SB[@]}" -J "${J}_main" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" main "$ROSTER" $TABLES) || stop "sbatch main"'
SB_REP = 'rep=$(sbatch --parsable "${SB[@]}" --dependency="afterany:$main" -J "${J}_repeat" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES) \\'
# the carrier's receipt: a bare string that login_ms.sh does NOT bind (no BOUND row); pinned here by string and sha,
# as arrays-a r4.3 pins seeds' (the same staging c.out); carrier-members.json itself is BOUND, so the string is fixed
CARRIER_RECEIPT = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/staging-20261208/run-20261208T094415Z/c.out",
                   "c77784f85ce809a2d6cde012cbd69c243ade5ef2b03c92fc1ca95fc63f6ee326")
RCPT = ""   # submit: LR's committed smoke receipt dir under PKG -- UNSET in rev 1 (LR names it with the smoke's OUT); "" gates
USER_ROOTS = ("/pscratch/sd/j/josephrb", "/global/cfs/cdirs/m3246/josephrb", "/global/homes/j/josephrb",
              "/home/j/josephrb")
X755 = ("connect_ms.sh", "login_ms.sh", "fetch_ms.sh")
LIT = re.compile(r"(/(?:pscratch|global|dvs_ro|home/j)[A-Za-z0-9._+/-]*)")
FENCED = "/home/agent/.cov2d/fenced-jobs.tsv"
LEDGER = "/home/agent/.cov2d/window-ledger.tsv"
ARR_M = "68273e627981993d03c901b6ed918719edbe2532"   # #2283 merge (periods139 landing), the arrays-a M in use 12-18
ARR_LOGIN = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/login_arrays_a.sh"
ARR_PW = 'if [ "$MODE" = debug ]; then PW=$P/ensemble-debug-arraysa-$CLS-$TS; else PW=$P/ensemble-arraysa-$CLS-$TS; fi'
ARR_RE = r"ensarra(dbg|_(first|main|rep))_[a-z0-9]{3}"
RBD_M = "9c6d41d925a720be222ed22503e3ec1559b7f700"
RBD_PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215"
RBD_RE = r"ensrbd_lat"
# DIR-RULING-ARRAYSA-ALLOWLIT-20261216 (rev 2), carried: NERSC literals that hit vs the 36 are allowed when EVERY file
# naming them is one of these BOUND blobs at exactly this sha; G1-G5 (section 3b) bound their use
ALLOW_LIT = {
    "nd-unfolding/ess_e/ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
}
# DIR-RULING-MS-NAMED-ATIME-1218 (the director, 2026-12-18), extending DIR-RULING-FINALP-ATIME-LL5D-20261216 (and
# its T0/seeds extensions) to model spread. NAMED_SPEC: atime-named file -> (the modes it is NAMED for, placeholders).
# Placeholders resolve at run time, each to EXACTLY ONE own candidate, from the tables (section 1), never a literal:
#   STAGE         the carrier's staging_root
#   ROOT:<name>   the --input-root equal to STAGE + "/" + <name>
#   READ:<name>   the read equal to STAGE + "/inputs/" + <name>
#   RATIO:<name>  the read ending in "/prep/ratios/L-5D-PV/" + <name>
_E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
_G1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/"
NAMED_SPEC = {
    # item 1, both modes: the three closed LL5D pilot-part records
    _E + "ll5d-pilot-part-20261210/read-codex-school2-12-atime/prompt.txt":
        (("smoke", "submit"), ["STAGE", "ROOT:inputs", "READ:of_inputs_5d.npz"]),
    _E + "ll5d-pilot-part-20261210/read-codex-school2-13-atime-last/report.txt":
        (("smoke", "submit"), ["STAGE", "ROOT:inputs"]),
    _E + "ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out":
        (("smoke", "submit"), ["STAGE", "ROOT:bank", "ROOT:bank_detector", "ROOT:inputs", "ROOT:inputs-flux",
                               "READ:bkg_dump.npz", "READ:of_inputs_5d.npz"]),
    # item 2, SUBMIT only (basis DIR-RULING-F0SMOKE-NAMED-20261217): the two REF-G1 records, for exactly the three ratios
    _G1 + "atime_groups.txt": (("submit",), ["RATIO:genie_mec.json", "RATIO:gibuu.json", "RATIO:nuwro.json"]),
    _G1 + "stat-all-20261105T154245Z.txt": (("submit",), ["RATIO:genie_mec.json", "RATIO:gibuu.json", "RATIO:nuwro.json"]),
}


def resolve_named(mode, stage, reads, roots):
    """NAMED for this mode: {file: [candidate, ...]}, and the placeholders that did not resolve to exactly one."""
    out, unres = {}, []
    for path, (modes, phs) in NAMED_SPEC.items():
        if mode not in modes:
            continue
        lst = []
        for ph in phs:
            kind, _, nm = ph.partition(":")
            if kind == "STAGE" and not nm:
                c = [stage] if stage else []
            elif kind == "ROOT" and nm:
                c = [r for r in roots if stage and r == stage + "/" + nm]
            elif kind == "READ" and nm:
                c = [r for r in reads if stage and r == stage + "/inputs/" + nm]
            elif kind == "RATIO" and nm:
                c = [r for r in reads if r.endswith("/prep/ratios/L-5D-PV/" + nm)]
            else:
                c = []
            if len(c) != 1:
                unres.append((path, ph, len(c)))
            else:
                lst.append(c[0])
        out[path] = lst
    return out, unres


RULED = {}   # atime-named file -> (the only candidate it may name, the ruling id)

findings = []


def bad(msg):
    findings.append(msg)
    print("GATE:", msg)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout


def gtxt(*a):
    return git(*a).decode()


def read_local(p):
    with open(p, "rb") as fh:
        return fh.read()


def sha(b):
    return hashlib.sha256(b).hexdigest()


def under(a, b):
    return a != b and a.startswith(b.rstrip("/") + "/")


def rel(prot, cands):
    out = []
    for c in cands:
        for q in prot:
            if c == q:
                out.append(("EQUAL", c, q))
            elif under(c, q):
                out.append(("UNDER", c, q))
            elif under(q, c):
                out.append(("ABOVE", c, q))
    return out


# --- plant hooks


def names(x, txt):
    """txt names x or a path below x (x not followed by another path-name character)."""
    return re.search(re.escape(x) + r"(?![A-Za-z0-9._+-])", txt) is not None


def not_root_above(rows):
    """ABOVE rows whose candidate is a user root or above one are expected (O_PATH ancestors)."""
    return [r for r in rows if not (r[0] == "ABOVE" and any(r[1] == u or under(u, r[1]) for u in USER_ROOTS))]



EVW = "nd-unfolding/evw5d/evw5d.py"
ESS = "nd-unfolding/ess_e/ess_capture.py"
MPT_BASE = "make_pilot_tables"
MODALIAS = {"evw", "evw5d", "ess", "ess_capture"}
BAD_ATTRS = {"run", "main", "stage"}
LOADERS = {"import_module", "__import__", "spec_from_loader", "spec_from_file_location", "find_spec", "SourceFileLoader",
           "load_source"}


def _strs(tree):
    """Every string constant in the tree (f-string parts included) but docstrings (comments are not in the AST)."""
    doc = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            doc.add(id(n.body[0].value))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in doc]


def e_set(M, starts, gtxt, bound, bad):
    """E: the AST import closure of the starts (pilot-c's run_pilot_c.py and the attempt cmd's repo .py), plus every repo .py an E file names by its full repo path in a
    string constant (a launch literal; docstrings and comments excluded), plus their closures, plus evw5d -> ess_capture
    (evw5d._load_ess). Imports resolve by basename, a BOUND path first; several non-BOUND candidates -> all of them
    join E (over-inclusion only widens the scan)."""
    allpy = [p for p in gtxt("ls-tree", "-r", "--name-only", M).split() if p.endswith(".py")]
    bybase = {}
    for p in allpy:
        bybase.setdefault(p.rsplit("/", 1)[-1][:-3], []).append(p)
    srcs, trees, launch, amb, q = {}, {}, {}, set(), list(starts)
    while q:
        p = q.pop()
        if p in srcs:
            continue
        srcs[p] = gtxt("show", "%s:%s" % (M, p))
        try:
            trees[p] = ast.parse(srcs[p])
        except SyntaxError as e:
            bad("3b. an E file does not parse: %s (%s)" % (p, e.msg))
            continue
        names = set()
        for n in ast.walk(trees[p]):
            if isinstance(n, ast.Import):
                names |= {a.name.split(".")[0] for a in n.names}
            elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                names.add(n.module.split(".")[0])
        for x in sorted(names):
            c = bybase.get(x, [])
            cb = [y for y in c if y in bound] or c
            if len(cb) == 1:
                q.append(cb[0])
            elif len(cb) > 1:
                amb.add(x)
                q.extend(cb)
        lits = [v for v in _strs(trees[p]) if ".py" in v]
        for y in allpy:
            if y != p and any(y in v for v in lits):
                launch.setdefault(y, set()).add(p.rsplit("/", 1)[-1])
                q.append(y)
        if p == EVW:
            q.append(ESS)
    print("3b. E: imports resolving to several non-BOUND repo files (all joined E): %s" % sorted(amb))
    return srcs, trees, launch


def _alias_expr(n, aliases):
    return (isinstance(n, ast.Name) and n.id in aliases) or (isinstance(n, ast.Attribute) and n.attr in MODALIAS)


def _shared_nodes(n):
    return [x for x in ast.walk(n) if (isinstance(x, ast.Name) and x.id == "SHARED")
            or (isinstance(x, ast.Attribute) and x.attr == "SHARED")]


def _top_funcs(tree):
    """{id(node): top-level function name} for every node under a top-level def."""
    own = {}
    for f in tree.body:
        if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for x in ast.walk(f):
                own[id(x)] = f.name
    return own


def e_gates(M, gtxt, srcs, trees, launch, bound, sha, bad):
    short = lambda p: p.rsplit("/", 1)[-1]
    # G1: make_pilot_tables is not in E (no E file imports it, no launch literal names it)
    g1 = sorted(p for p in srcs if short(p) == MPT_BASE + ".py")
    print("3b. E: %d files (%d by launch literal: %s)" % (len(srcs), len(launch), sorted(short(x) for x in launch)))
    if g1:
        bad("3b. G1: make_pilot_tables.py is in E (imported or launched): %s" % [launch.get(x) for x in g1])
    # G2: the only E file that imports or loads ess_capture is evw5d.py at its BOUND sha
    loaders = set()
    for p, t in trees.items():
        if p == ESS:
            continue
        for n in ast.walk(t):
            hit = (isinstance(n, ast.Import) and any(a.name.split(".")[0] == "ess_capture" for a in n.names)) or \
                  (isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] == "ess_capture")
            if isinstance(n, ast.Call):
                fn = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if fn in LOADERS and any(isinstance(c, ast.Constant) and isinstance(c.value, str) and "ess_capture" in c.value
                                         for a in n.args for c in ast.walk(a)):
                    hit = True
            if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Attribute) and n.value.attr == "modules" and \
                    isinstance(n.ctx, ast.Store) and any(isinstance(c, ast.Constant) and c.value == "ess_capture" for c in ast.walk(n.slice)):
                hit = True
            if hit:
                loaders.add(p)
    evw_ok = bound.get(EVW) == sha(gtxt("show", "%s:%s" % (M, EVW)).encode()) if EVW in srcs else False
    print("3b. G2: E files importing/loading ess_capture: %s; evw5d.py at its BOUND sha: %s" % (sorted(short(x) for x in loaders), evw_ok))
    if loaders - {EVW} or (EVW in loaders and not evw_ok):
        bad("3b. G2: ess_capture imported/loaded by %s (only evw5d.py at its BOUND sha may)" % sorted(short(x) for x in loaders))
    # G3: SHARED nodes only in ess_capture.py and evw5d.py (there only in accepted/run/main); no E file calls run/main/stage
    # on the evw5d or ess_capture module, directly, via getattr/vars/__dict__, or by from-import; neither is launched
    g3 = []
    for p, t in trees.items():
        if p == ESS:
            continue
        own = _top_funcs(t) if p == EVW else {}
        exempt = lambda n: p == EVW and own.get(id(n)) in ("run", "main")
        aliases = set(MODALIAS)
        for n in ast.walk(t):
            if isinstance(n, ast.Import):
                aliases |= {a.asname or a.name for a in n.names if a.name.split(".")[0] in ("evw5d", "ess_capture")}
            if isinstance(n, ast.ImportFrom) and n.module and n.module.split(".")[0] in ("evw5d", "ess_capture"):
                for a in n.names:
                    if a.name in BAD_ATTRS | {"SHARED", "*"}:
                        g3.append("%s: from %s import %s" % (short(p), n.module, a.name))
                    elif a.name == "ess":
                        aliases.add(a.asname or a.name)
        for x in _shared_nodes(t):
            if p != EVW or own.get(id(x)) not in ("accepted", "run", "main"):
                g3.append("%s:%d SHARED" % (short(p), x.lineno))
        for n in ast.walk(t):
            if exempt(n):
                continue
            if isinstance(n, ast.Call):
                f = n.func
                if isinstance(f, ast.Attribute) and f.attr in BAD_ATTRS and _alias_expr(f.value, aliases):
                    g3.append("%s:%d call .%s" % (short(p), n.lineno, f.attr))
                if isinstance(f, ast.Name) and f.id in ("getattr", "vars", "hasattr", "setattr") and n.args and _alias_expr(n.args[0], aliases):
                    a1 = n.args[1] if len(n.args) > 1 else None
                    if f.id == "vars" or not (isinstance(a1, ast.Constant) and isinstance(a1.value, str)) or a1.value in BAD_ATTRS | {"SHARED"}:
                        g3.append("%s:%d %s(%s)" % (short(p), n.lineno, f.id, ast.unparse(a1) if a1 is not None else ""))
            if isinstance(n, ast.Attribute) and n.attr == "__dict__" and _alias_expr(n.value, aliases):
                g3.append("%s:%d .__dict__" % (short(p), n.lineno))
    for y in (EVW, ESS):
        by = sorted(launch.get(y, set()) - ({short(EVW)} if y == ESS else set()))
        if by:
            g3.append("%s named by full path (a launch literal) in %s" % (short(y), by))
    print("3b. G3: SHARED/run/main/stage uses outside evw5d accepted/run/main: %d" % len(g3))
    if g3:
        bad("3b. G3: %d use(s): %s" % (len(g3), g3[:4]))
    # G4: ess_capture's module level: docstring, imports, assignments, def/class, if __name__ == "__main__"; SHARED
    # stored once at module level and Load-used only inside main()
    g4 = []
    if ESS not in trees:
        g4.append("ess_capture.py not in E (evw5d not in E?)")
    else:
        t = trees[ESS]
        for k, n in enumerate(t.body):
            if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                if any(isinstance(x, ast.Call) for x in ast.walk(n)) and _shared_nodes(n.value if n.value is not None else n):
                    g4.append("line %d: a module-level call on SHARED" % n.lineno)
                continue
            if k == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                continue
            if isinstance(n, ast.If) and ast.unparse(n.test) in ("__name__ == '__main__'", '__name__ == "__main__"'):
                continue
            g4.append("line %d: module-level %s" % (n.lineno, type(n).__name__))
        own = _top_funcs(t)
        stores = [x for x in ast.walk(t) if isinstance(x, ast.Name) and x.id == "SHARED" and isinstance(x.ctx, ast.Store)]
        if len(stores) != 1 or own.get(id(stores[0])):
            g4.append("SHARED is stored %d time(s), not once at module level" % len(stores))
        for x in ast.walk(t):
            if isinstance(x, ast.Name) and x.id == "SHARED" and isinstance(x.ctx, ast.Load) and own.get(id(x)) != "main":
                g4.append("line %d: SHARED used outside main()" % x.lineno)
    print("3b. G4: ess_capture module-level/SHARED findings: %d" % len(g4))
    if g4:
        bad("3b. G4: %d: %s" % (len(g4), g4[:4]))
    # G5: inside evw5d.accepted(), no call takes a SHARED-derived argument but all()/any() (the digest compare)
    g5 = []
    acc = [f for f in trees.get(EVW, ast.Module(body=[])).body if isinstance(f, ast.FunctionDef) and f.name == "accepted"]
    if EVW in trees and len(acc) != 1:
        g5.append("evw5d.accepted() is not one top-level def (%d)" % len(acc))
    for f in acc:
        for n in ast.walk(f):
            if isinstance(n, ast.Call) and any(_shared_nodes(a) for a in list(n.args) + [k.value for k in n.keywords]):
                if not (isinstance(n.func, ast.Name) and n.func.id in ("all", "any")):
                    g5.append("line %d: %s(...) takes SHARED" % (n.lineno, ast.unparse(n.func)))
    print("3b. G5: calls in evw5d.accepted() taking SHARED other than all/any: %d" % len(g5))
    if g5:
        bad("3b. G5: %d: %s" % (len(g5), g5[:4]))



def main(argv):
    ok = (len(argv) == 2 and argv[1] == "smoke") or (len(argv) == 3 and argv[1] == "submit" and re.fullmatch(r"[0-9a-f]{40}", argv[2]))
    if not ok or not re.fullmatch(r"[0-9a-f]{40}", argv[0]):
        sys.stderr.write(__doc__)
        return 2
    M = gtxt("rev-parse", "--verify", argv[0] + "^{commit}").strip()
    MODE = argv[1]
    md = MODES[MODE]
    HEAD = gtxt("rev-parse", "--verify", argv[2] + "^{commit}").strip() if MODE == "submit" else None
    FAMS = "%s_main,%s_repeat" % (md["J"], md["J"])
    raw = read_local(PROT_FILE)
    prot = [l.strip() for l in raw.decode().splitlines() if l.strip()]
    if not sha(raw).startswith(PROT_SHA) or len(prot) != 36 or len(set(prot)) != 36:
        bad("prot.txt is not the 36 at %s... (%s, %d lines)" % (PROT_SHA, sha(raw)[:16], len(prot)))
        return finish()
    files = gtxt("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").split()
    union, unparsed = set(), []

    def uw(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "cov2d_protected_paths" and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str) and x.startswith("/"))
                uw(v)
        elif isinstance(o, list):
            for v in o:
                uw(v)
    for fn in files:
        try:
            uw(json.loads(gtxt("show", fn)))
        except ValueError:
            unparsed.append(fn)
    allp = sorted(set(prot) | union)

    def safe(x):
        return "<PROTECTED-HIT>" if not_root_above(rel(allp, [x])) else x

    def kinds(rows):
        k = {}
        for r in rows:
            k[r[0]] = k.get(r[0], 0) + 1
        return k
    show = lambda f: gtxt("show", "%s:%s/%s" % (M, PKG, f))
    showb = lambda f: git("show", "%s:%s/%s" % (M, PKG, f))
    print("M", M, "| mode", MODE, "| FAMILIES", FAMS, "| prot.txt", PROT_SHA, "(36)")

    # ---------------- 0. pins at M
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, "origin/main"]).returncode != 0:
        bad("0. M is not on origin/main")
    con = showb("connect_ms.sh")
    if sha(con) != GO_SHA:
        bad("0. connect_ms.sh at M is %s, not the GO's %s" % (sha(con)[:16], GO_SHA[:16]))
    cs = con.decode()
    for var, f, go in (("SL_SHA", "login_ms.sh", GO_SL), ("SF_SHA", "fetch_ms.sh", GO_SF)):
        pin = re.findall(r"^%s=([0-9a-f]{64})$" % var, cs, re.M)
        h = sha(showb(f))
        if pin != [h] or h != go:
            bad("0. the launcher's %s %s is not %s at M (%s) and the GO's %s" % (var, [x[:8] for x in pin], f, h[:8], go[:8]))
    if cs.count(RCMD_EXACT) != 1:
        bad("0. the launcher's run RCMD is not exactly %s" % RCMD_EXACT)
    mc = re.findall(r"^  ([a-z|-]+)\) \[ \"\$#\" -eq 4 \]", cs, re.M)
    if len(mc) != 1 or MODE not in mc[0].split("|"):
        bad("0. the launcher's run-mode case does not admit %s (%s)" % (MODE, mc))
    print("0. launcher %s = GO; SL/SF pins = login/fetch at M = the GO's; run RCMD exact; mode case %s" % (sha(con)[:8], mc))
    wt = tempfile.mkdtemp(prefix="ffpwt-", dir=os.path.dirname(os.path.abspath(__file__)))
    wtp = os.path.join(wt, "wt")
    try:
        subprocess.run(["git", "-C", REPO, "worktree", "add", "--detach", wtp, M], capture_output=True, check=True)
        r = subprocess.run([PY, "-I", "-B", os.path.join(wtp, PKG, "make_ms.py"), "--check"],
                           cwd=wtp, capture_output=True, text=True)
        print("0. make_ms.py --check at M: rc %d | %s" % (r.returncode, (r.stdout + r.stderr).strip()[-160:]))
        if r.returncode != 0:
            bad("0. make_ms.py --check fails at M")
    finally:
        subprocess.run(["git", "-C", REPO, "worktree", "remove", "--force", wtp], capture_output=True)
        shutil.rmtree(wt, ignore_errors=True)
        subprocess.run(["git", "-C", REPO, "worktree", "prune"], capture_output=True)

    # ---------------- 0p. submit: HEAD and the smoke PASS
    if HEAD:
        rr = subprocess.run(["git", "-C", REPO, "branch", "-r", "--contains", HEAD], capture_output=True, text=True)
        anc = subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, HEAD]).returncode == 0
        ch = gtxt("diff", "--no-renames", "--name-only", M, HEAD).split()
        badch = [c for c in ch if c != PKG + "/smoke-pass.txt" and not (RCPT and c.startswith(RCPT.rstrip("/") + "/"))]
        try:
            spm = gtxt("show", "%s:%s/smoke-pass.txt" % (M, PKG)).splitlines()
        except subprocess.CalledProcessError:
            spm = []   # the package at M may hold no smoke-pass.txt yet (the connect needs it committed at HEAD)
        try:
            spl = gtxt("show", "%s:%s/smoke-pass.txt" % (HEAD, PKG)).splitlines()
        except subprocess.CalledProcessError:
            spl = None
        pl = [l for l in (spl or []) if l.startswith("smoke PASS M=%s " % M)]
        pm = re.fullmatch(r"smoke PASS M=%s RECEIPT=(\S+) SHA256=([0-9a-f]{64})" % M, pl[0]) if len(pl) == 1 else None
        rp = (pm.group(1) if pm.group(1).startswith("docs/") else PKG + "/" + pm.group(1)) if pm else ""
        rok = False
        if pm and RCPT and rp.startswith(RCPT.rstrip("/") + "/") and rp.endswith("/s.out"):
            try:
                rok = sha(git("show", "%s:%s" % (HEAD, rp))) == pm.group(2)
            except subprocess.CalledProcessError:
                rok = False
        app = spl is not None and spl[:len(spm)] == spm and len(spl) == len(spm) + 1
        print("0p. HEAD %s: on remote branches %d; descends from M %s; M..HEAD %d path(s), outside smoke-pass.txt + RCPT %d; "
              "smoke-pass.txt at HEAD %s; 'smoke PASS M=<M> ' lines %d; RECEIPT under RCPT + sha %s; one appended line %s" % (
                  HEAD[:12], len(rr.stdout.split()), anc, len(ch), len(badch), spl is not None, len(pl), rok, app))
        if rr.returncode != 0 or not rr.stdout.strip():
            bad("0p. HEAD is not on a remote-tracking branch")
        if not anc:
            bad("0p. M is not an ancestor of HEAD")
        if not RCPT:
            bad("0p. RCPT (LR's committed smoke receipt dir) is not set")
        if badch:
            bad("0p. M..HEAD changes %d path(s) beyond smoke-pass.txt and RCPT" % len(badch))
        if not pm:
            bad("0p. smoke-pass.txt at HEAD has no single 'smoke PASS M=<M> RECEIPT=<path> SHA256=<sha>' line")
        elif not rok:
            bad("0p. the smoke PASS line's RECEIPT is not an s.out under RCPT at HEAD with its SHA256")
        if not app:
            bad("0p. smoke-pass.txt at HEAD is not M's lines plus exactly one appended line")

    # ---------------- 1. the mode's tables (class table + carrier)
    login = show("login_ms.sh")
    blk = re.search(r"cat > \"\$PW/bound.sha256\" <<'SUMS'\n(.*?)^SUMS$", login, re.S | re.M)
    brows = re.findall(r"^([0-9a-f]{64})  (\S+)$", blk.group(1), re.M) if blk else []
    bmap = {}
    for h, p in brows:
        bmap.setdefault(p, h)
    tnames = [md["table"], TCARRIER]
    tb = {n: showb(n) for n in tnames}
    want_tv = " ".join("%s/%s:%s" % (PKG, n, sha(tb[n])) for n in tnames)
    tv = re.findall(r'^%s="([^"]*)"$' % md["tvar"], login, re.M)
    if tv != [want_tv]:
        bad("1. the login's %s line is not exactly the class table + carrier at their shas at M" % md["tvar"])
    for n in tnames:
        if bmap.get("%s/%s" % (PKG, n)) != sha(tb[n]):
            bad("1. the login's BOUND row for %s is not its sha at M" % n)
    t = json.loads(tb[md["table"]])
    car = json.loads(tb[TCARRIER])

    def rehash(pin):
        try:
            return isinstance(pin, dict) and sha(git("show", "%s:%s" % (M, pin.get("path")))) == pin.get("sha256")
        except (subprocess.CalledProcessError, TypeError):
            return False
    at_ = t.get("attempts") or []
    if [a.get("attempt") for a in at_] != md["roster"]:
        bad("1. the class table's attempts are not exactly the %s ROSTER (%d)" % (MODE, len(at_)))
    if any(a.get("deferred") for a in at_):
        bad("1. the class table defers an attempt")
    fr_ok = rehash(t.get("from"))
    if not fr_ok:
        bad("1. the class table's from pin does not re-hash at M")
    if car.get("attempts"):
        bad("1. the carrier has attempts (%d)" % len(car.get("attempts")))
    fh_ok = rehash(car.get("fence"))
    if not fh_ok:
        bad("1. the carrier's fence pin does not re-hash at M")
    rc_ = car.get("receipt")
    try:
        rh = sha(git("show", "%s:%s" % (M, rc_)))
    except (subprocess.CalledProcessError, TypeError):
        rh = None
    rpin = (rc_ == CARRIER_RECEIPT[0] and rh == CARRIER_RECEIPT[1])
    if not rh or (bmap.get(rc_) != rh and not rpin):
        bad("1. the carrier's receipt is neither a BOUND row at its sha nor the fence's pinned string at its pinned sha")
    print("1. %s + %s = %s line and BOUND; attempts %s; from pin %s; carrier fence pin %s; carrier receipt %s" % (
        md["table"], TCARRIER, md["tvar"], [x.get("attempt") for x in at_], "match" if fr_ok else "MISMATCH",
        "match" if fh_ok else "MISMATCH", "BOUND" if rh and bmap.get(rc_) == rh else "fence-pinned" if rpin else "NO"))
    tcmd = (car.get("table") or {}).get("cmd") or []
    cmds = [a.get("cmd") or [] for a in at_] + [tcmd]
    reads = set()
    for a in at_:
        reads |= set(k for k in (a.get("reads") or {}) if isinstance(k, str))
        # a cmd argument is a read only when the WHOLE argument is an absolute NERSC path: {REF}/..., {W}/... are the
        # job's own copies (PW/refs from the HPSS tar, the wrapper), not files on pscratch (they stay relation candidates)
        reads |= {x.rstrip("/.") for x in (a.get("cmd") or []) if isinstance(x, str) and LIT.fullmatch(x)}
        rt = a.get("reference_tape") or {}
        reads |= {rt["hpss_tar"]} if isinstance(rt.get("hpss_tar"), str) else set()
    fa = car.get("flux_addendum") or {}
    reads |= {fa["path"]} if isinstance(fa.get("path"), str) else set()
    lf = re.findall(r"^FLUX=(\S+)$", login, re.M), re.findall(r"^FLUX_SHA=([0-9a-f]{64})$", login, re.M)
    if lf != ([fa.get("path")], [fa.get("sha256")]):
        bad("1. the carrier's flux_addendum (path, sha256) is not the login's single FLUX/FLUX_SHA")
    wjson = sorted({x[len("{W}/"):] for x in tcmd if isinstance(x, str) and x.startswith("{W}/") and x.endswith(".json")})
    wtxt = [gtxt("show", "%s:%s" % (M, x)) for x in wjson]
    for x in wtxt:
        reads |= {m.rstrip("/.") for m in LIT.findall(x)}
    reads = sorted(x for x in reads if LIT.fullmatch(x))
    roots = sorted({tcmd[i + 1] for i, x in enumerate(tcmd[:-1]) if x == "--input-root"} | ({car["staging_root"]} if car.get("staging_root") else set()))
    tpaths, tstr = set(), []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(k, str):
                    tstr.append(k)
                    for m in LIT.findall(k):
                        tpaths.add(m.rstrip("/."))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str):
            tstr.append(o)
            for m in LIT.findall(o):
                tpaths.add(m.rstrip("/."))
    walk(t)
    walk(car)
    for x in wtxt:
        walk(x)
    print("1. NERSC paths in the two tables + the carrier's {W} json (%d): %d; reads %d; roots %d" % (len(wjson), len(tpaths), len(reads), len(roots)))
    if not reads or not roots:
        bad("1. the tables give no reads (%d) or no roots (%d)" % (len(reads), len(roots)))
    th = not_root_above(rel(prot, sorted(tpaths | set(reads) | set(roots))))
    if th:
        bad("1. table path hits vs the 36: %d %s" % (len(th), kinds(th)))
    tape = sorted({s for s in tstr if re.search(r"(^|/)\.tape(/|$)", s)})
    if tape:
        bad("1. the tables name a .tape component (blinding): %d" % len(tape))

    # ---------------- 2. the login's literals and the mode's lines
    env = {}
    for f in ("login_ms.sh", "fetch_ms.sh", "connect_ms.sh"):
        for k, v in re.findall(r"^(P|PY|PYL)=(\S+)", show(f), re.M):
            env.setdefault(k, {})[f] = v
    for k in sorted(env):
        print("2. %-4s %s" % (k, "; ".join("%s=%s" % (f, safe(v)) for f, v in sorted(env[k].items()))))
    p = env.get("P", {}).get("login_ms.sh", "")
    if p != "/pscratch/sd/j/josephrb":
        bad("2. login_ms.sh P= is not /pscratch/sd/j/josephrb (%s)" % safe(p))
    ll = login.splitlines()
    ci = [i for i, l in enumerate(ll) if l == md["case"]]
    if len(ci) != 1 or ci[0] + 1 >= len(ll) or ll[ci[0] + 1] != md["opts"]:
        bad("2. the login's %s case lines are not exactly the GO's (J, PW, ROSTER; TABLES, QOS, THIS, TL)" % MODE)
    pw = p + "/" + md["pw"]
    built = [pw] + [v for k in ("PY", "PYL") for v in env.get(k, {}).values() if v.startswith("/")]
    print("   built:", [safe(x) for x in built])
    bh = not_root_above(rel(prot, built))
    if bh:
        bad("2. built path hits vs the 36: %d %s" % (len(bh), kinds(bh)))

    # ---------------- 3. code literals and ancestors
    pnames = gtxt("ls-tree", "-r", "--name-only", M, PKG + "/").split()
    tdir = PKG + "/tables/"
    code = [n for n in pnames if n.endswith((".py", ".sh", ".json")) and "/test_" not in n and "/mutants_" not in n and "/plants_" not in n
            and "/read-" not in n and "/receipts/" not in n
            and (not n.startswith(tdir) or n in (PKG + "/" + md["table"], PKG + "/" + TCARRIER))]
    outside = sorted({b for _, b in brows if not b.startswith(PKG + "/") and b.endswith((".py", ".sh"))})
    if len(brows) < 20:
        bad("3. BOUND block has %d rows (< 20)" % len(brows))
    print("3. scope: package code (test_, mutants_, plants_, read-, receipts/ out; tables/ = the mode's class table + carrier): %d "
          "files; BOUND rows %d, outside the package (.py/.sh): %d" % (len(code), len(brows), len(outside)))
    lits = {}
    for n in code + outside:
        for m in LIT.findall(gtxt("show", "%s:%s" % (M, n))):
            lits.setdefault(m.rstrip("/."), set()).add(n)
    okal = set()
    for a, h in ALLOW_LIT.items():
        if bmap.get(a) != h or sha(git("show", "%s:%s" % (M, a))) != h:
            bad("3. ALLOW_LIT blob %s is not at its ruled sha (BOUND row / M)" % a.rsplit("/", 1)[-1])
        else:
            okal.add(a)
    allowed = {c for c, fs in lits.items() if fs <= okal}
    ah = not_root_above(rel(prot, sorted(allowed)))
    print("3. literals named only by the ALLOW_LIT blob(s): %d; of them hit vs the 36 (allowed, "
          "DIR-RULING-ARRAYSA-ALLOWLIT-20261216): %d %s" % (len(allowed), len(ah), kinds(ah)))
    lits = {c: {f.rsplit("/", 1)[-1] for f in fs} for c, fs in lits.items() if c not in allowed}
    lh = not_root_above(rel(prot, sorted(lits)))
    print("3. NERSC path literals in %d code files: %d; hits vs the 36: %d" % (len(code) + len(outside), len(lits), len(lh)))
    if lh:
        hf = sorted({b for _, c, _ in lh for b in lits.get(c, ())})
        bad("3. code literal hits vs the 36: %d %s in %d file(s): %s" % (len(lh), kinds(lh), len(hf), hf[:6]))
    cands = sorted(tpaths | set(built) | set(lits) | set(reads) | set(roots))
    anc = sorted({"/" + "/".join(x.strip("/").split("/")[:i]) for x in cands for i in range(1, len(x.strip("/").split("/")))})
    da = [r for r in not_root_above(rel(prot, anc)) if r[0] == "ABOVE"]
    print("   ancestors: %d; ABOVE a protected path below a user root: %d" % (len(anc), len(da)))
    if da:
        bad("3. ancestor hits (ABOVE a protected path below a user root): %d" % len(da))

    # ---------------- 3b. the execution set E and G1-G5
    starts = [HC + "/run_pilot_c.py"] + sorted({x[len("{W}/"):] for c in cmds for x in c if isinstance(x, str) and x.startswith("{W}/") and x.endswith(".py")})
    esrc, etree, elaunch = e_set(M, starts, gtxt, bmap, bad)
    e_gates(M, gtxt, esrc, etree, elaunch, bmap, lambda b: sha(b), bad)
    unb = sorted(x for x, src in esrc.items() if bmap.get(x) != sha(src.encode()))
    print("3b. E starts %s; E files not a BOUND row at their sha (INFO, no GE as arrays-a): %d" % (
        [x.rsplit("/", 1)[-1] for x in starts], len(unb)))

    # ---------------- 4. union
    if not files:
        bad("4. no file at M holds cov2d_protected_paths")
    if unparsed:
        bad("4. unparsed protected-path json at M: %s" % unparsed)
    uh = not_root_above(rel(sorted(union), cands))
    ex = sorted(set(union) - set(prot))
    print("4. union at M: %d paths in %d files; candidate hits: %d; |union - 36| = %d" % (len(union), len(files), len(uh), len(ex)))
    if uh:
        bad("4. candidate hits vs the union: %d %s" % (len(uh), kinds(uh)))
    if ex:
        bad("4. the union has %d path(s) outside the 36 (the ancestor and literal checks read the 36 only)" % len(ex))

    # ---------------- 6. modes
    modes = {}
    for l in gtxt("ls-tree", "-r", M, PKG + "/").splitlines():
        modes.setdefault(l.split()[0], []).append(l.split("\t", 1)[1])
    print("6. package blob modes:", {k: len(v) for k, v in modes.items()})
    x755 = {PKG + "/" + f for f in X755}
    for k, v in modes.items():
        if k == "100755" and set(v) <= x755:
            print("6. mode 100755: %d of the 3 launch shells (allowed)" % len(v))
        elif k != "100644":
            bad("6. mode %s: %s" % (k, [x[len(PKG) + 1:] for x in v if x not in x755][:3]))

    # ---------------- 7. atime-named files naming a deep candidate
    atf = [(l.split()[2], l.split("\t", 1)[1]) for l in gtxt("ls-tree", "-r", M).splitlines()
           if "atime" in l.split("\t", 1)[1].lower()]
    deep = [x for x in cands if not any(x == u or under(u, x) for u in USER_ROOTS)]
    own = sorted(set(reads) | set(roots) | {pw})
    if len(own) < 3 or not reads or not roots:
        bad("7. the job's own candidate set is too small (%d; reads %d, roots %d)" % (len(own), len(reads), len(roots)))
    named, unres = resolve_named(MODE, car.get("staging_root"), reads, roots)
    for path, ph, n in unres:
        bad("7. NAMED placeholder %s of %s resolves to %d candidates (want 1)" % (ph, path.rsplit("/", 2)[-2], n))
    print("7. NAMED for %s (DIR-RULING-MS-NAMED-ATIME-1218): %d file(s), %d resolved candidate(s), %d unresolved" % (
        MODE, len(named), sum(len(v) for v in named.values()), len(unres)))
    hits, info = {}, {}
    for bsha, path in atf:
        txt = gtxt("cat-file", "blob", bsha)
        for x in own:
            if names(x, txt):
                hits.setdefault(path, []).append(x)
        for x in deep:
            if x not in own and names(x, txt):
                info.setdefault(path, []).append(x)
    print("7. atime-named files at M: %d | naming a job candidate (gate, own set %d): %d | naming only another deep "
          "candidate (INFO): %d" % (len(atf), len(own), len(hits), len(set(info) - set(hits))))
    for path, v in sorted(hits.items()):
        if path in RULED:
            if v == [RULED[path][0]]:
                print("   RULED %s (%s)" % (path.rsplit("/", 2)[-2], RULED[path][1]))
            else:
                bad("7. RULED file %s names more than its ruling: %d" % (path, len(v)))
        elif path in named:
            if not set(v) <= set(named[path]):
                bad("7. NAMED file %s names beyond its list: %d" % (path, len(set(v) - set(named[path]))))
            else:
                print("   NAMED %s: names only its list (%d)" % (path.rsplit("/", 2)[-2], len(set(v))))
        else:
            bad("7. atime-named file %s names %d job candidate(s) (%s)" % (
                path, len(v), sorted({"READ" if x in reads else "ROOT" if x in roots else "PW" for x in v})))
    for path in list(named) + list(RULED):
        if path not in hits:
            bad("7. a NAMED/RULED atime-named file names no candidate (stale): %s" % path)

    # ---------------- 8. job names and the sbatch lines
    sbl = [l for l in ll if re.search(r"(^|[\s;(&|`])sbatch\b", l) and not l.lstrip().startswith("#")]
    if login.count(SB_EXACT) != 1 or len(re.findall(r"^SB=", login, re.M)) != 1:
        bad("8. the login's SB array is not exactly %s" % SB_EXACT)
    if sbl != [SB_MAIN, SB_REP]:
        bad("8. the login's sbatch lines are not exactly the held main and the afterany repeat (%d lines)" % len(sbl))
    print("8. FAMILIES %s = ${J}_main,${J}_repeat with J=%s; SB exact; sbatch lines exact: %s" % (FAMS, md["J"], sbl == [SB_MAIN, SB_REP]))

    # ---------------- 9. live jobs
    term = set()
    for l in read_local(LEDGER).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and f[1] == "TERMINAL":
            m = re.fullmatch(r"([0-9]+):\S+", f[3]) if len(f) == 4 and f[2] == "-" else None
            if not m:
                bad("9. ledger TERMINAL row is not utc<TAB>TERMINAL<TAB>-<TAB>ID:NAME: %r" % l)
                continue
            term.add(m.group(1))
    live = []
    for l in read_local(FENCED).decode().splitlines():
        f = l.rstrip("\n").split("\t")
        if len(f) >= 2 and re.fullmatch(r"[0-9]+", f[0]) and f[0] not in term:
            live.append((f[0], f[1]))
    print("9. live jobs (fenced-jobs.tsv minus TERMINAL ledger rows): %d %s" % (len(live), [n for _, n in live]))
    mine = set(reads) | set(roots) | {pw}
    clash_with = lambda xs: [x for x in mine if any(x == y or under(x, y) or under(y, x) for y in xs)]
    arr = rbd = None
    if any(re.fullmatch(ARR_RE, n) for _, n in live):
        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", ARR_M, "origin/main"]).returncode != 0:
            bad("9. ARRAYSA map: %s is not on origin/main" % ARR_M[:8])
        else:
            al = gtxt("show", "%s:%s" % (ARR_M, ARR_LOGIN))
            pre = (p + "/ensemble-arraysa-", p + "/ensemble-debug-arraysa-")
            cl = [x for x in mine if any(x.startswith(q) or q.startswith(x + "/") for q in pre)]
            if al.count(ARR_PW) != 1 or len(re.findall(r"(?:^\s*|;\s*|\bthen\s+|\belse\s+)PW=", al, re.M)) != 2:
                bad("9. ARRAYSA map: login_arrays_a.sh at %s does not build PW only by its PW line" % ARR_M[:8])
            elif cl:
                bad("9. ARRAYSA map: %d P read/root/PW path(s) at or above an arrays-a PW prefix" % len(cl))
            else:
                arr = ARR_M
                print("9. ARRAYSA map ACTIVE at %s" % ARR_M[:8])
    if any(re.fullmatch(RBD_RE, n) for _, n in live):
        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", RBD_M, "origin/main"]).returncode != 0:
            bad("9. REBIND map: %s is not on origin/main" % RBD_M[:8])
        else:
            rl = gtxt("show", "%s:%s/login_rebind.sh" % (RBD_M, RBD_PKG))
            rt = json.loads(gtxt("show", "%s:%s/tables/rebind139.json" % (RBD_M, RBD_PKG)))
            rreads = [e[k]["path"] for e in rt.get("endpoints", []) for k in ("bkg", "patched")]
            rpre = p + "/ensemble-rebind139-"
            cl = clash_with(rreads) + [x for x in mine if x.startswith(rpre) or rpre.startswith(x + "/")]
            if rl.count("\nPW=$P/ensemble-rebind139-$TS\n") != 1 or len(re.findall(r"^\s*PW=", rl, re.M)) != 1 or len(rreads) != 26:
                bad("9. REBIND map: login_rebind.sh at %s does not build PW only as P/ensemble-rebind139-TS (or not 26 reads)" % RBD_M[:8])
            elif cl:
                bad("9. REBIND map: %d P read/root/PW path(s) meet a rebind read or the rebind PW prefix" % len(cl))
            else:
                rbd = RBD_M
                print("9. REBIND map ACTIVE at %s" % RBD_M[:8])
    for jid, fam in live:
        if re.fullmatch(ARR_RE, fam) and arr:
            print("9. live %s %s: ARRAYSA mapped" % (jid, fam))
        elif re.fullmatch(RBD_RE, fam) and rbd:
            print("9. live %s %s: REBIND mapped" % (jid, fam))
        else:
            bad("9. live job %s (%s) has no map" % (jid, fam))
    return finish()


def finish():
    if findings:
        print("RESULT: STOP (%d gates)" % len(findings))
        return 1
    print("RESULT: CLEAR")
    return 0


try:   # top level, not under __main__: the plant harness execs this source
    _rc = main(sys.argv[1:])
except (subprocess.CalledProcessError, OSError, ValueError, KeyError, AttributeError, IndexError) as e:
    sys.stderr.write("READ ERROR: %r\n" % (e,))
    print("RESULT: STOP (read error)")
    _rc = 2
sys.exit(_rc)
