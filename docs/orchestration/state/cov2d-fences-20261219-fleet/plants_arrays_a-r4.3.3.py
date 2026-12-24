"""Plant trials for fence_arrays_a_fleet.py rev 4.3.1 (fence_arrays_a_fleet-r4.3.1.py until installed). Plants rev 4.3.1
(2026-12-18, the director's r4.3 condition): + one seeds plant, the fix record's and the pin's files BOTH emptied with
the pin's sha256 re-pointed to the emptied record (a consistent vacuous pair) -> the new 5f file-set gate. Plants rev 4.3
(2026-12-18, DIR-RULING-SEEDS-FENCE-R43-1218): a new --group seeds (seeds135 at M; baselines seeds debug/submit/fetch)
with one plant per rev-4.3 gate: the fix pin (record bytes, a fix file at M, the head not an ancestor, the pin's key
set), the bare-string receipt (its string, its bytes, the class pin dropped), the shared attempts dir narrowed to the
seeds member dirs (exactly one argv.json each; the default dir), the member reads from reads_receipted, the three
PROPOSED NAMED_CLS seeds entries (dropped, narrowed, an unknown placeholder), the GO sha, the FAMILIES, a read under a
protected path and the table's class. The default and 2283 groups are rev 4.2.1's, unchanged. Plants rev 4.2.1
(2026-12-18, DIR-RULING-ARRAYSA-R421-1218): group 2283 gains 4 plants for the new 3c PW gate, appended after the rev-4.2
rows (indices of the rev-4.2 rows unchanged): a periods139 read root re-pointed under laterals139's PW prefix (laterals139
submit), a laterals139 read root at the user root above every PW (periods139 debug), a sibling table absent and not
PENDING, and an unparseable PENDING_TABLES line. No READ/WRITE plant: (b) is a one-time record, not a gate. Plants rev 4.2
(2026-12-18): two groups. The default group is rev 4.1's plants unchanged (laterals139 at b3b26efb, where rev 4.2's
laterals139 debug/fetch config is rev 4.1's byte for byte). --group 2283 (M = the #2283 merge) holds the new rows:
periods139 (each pinned run_arrays_a.py line, each blob pin at M incl. the validation fetch, each at C; its families,
TAG, PRODUCER, class regex, ALLOW_P139, extra_own, attempts set, cresp139 3c, live p39 job), the anchor rows (an atime
file naming only the anchor's U-B paths, a cresp135 read EQUAL to the anchor's U-B background, n_anchors, anchors gone,
an anchor without input roots, another class's table with anchors) and laterals139 SUBMIT's WINDOW_CFG override (its
PENDING move dropped, an unknown pin, login/connect blob pins). Group 2283 baselines: periods139 debug/submit/fetch and
laterals139 submit. --only K,K runs the listed plants of the group with NO baselines (the trials are the baselines; a
dev-scale run). New want kind READERR: rc 2 with exactly "RESULT: STOP (read error)". Plants
rev 4.1 (2026-12-17): the NAMED-stale plant re-anchors on the NAMED_CLS entry line of DIR-RULING-ARRAYSA-R4-NAMED-20261217
(the global-NAMED stale plant stays; RULED = {} is unchanged, so the RULED-stale plant keeps its anchor); + NAMED entry
removed (s7 re-trips), NAMED list narrowed (beyond its list), and the section-9 FINALP map: package names a token, its
commit not on origin/main (each with an injected live enspilotfo row), a live FINALP job mapped (want CLEAR); the
live-rerun-map plant re-anchors on the loop's new first line (omp). Plants rev 4
(2026-12-17): every rev-3.3 plant ported from cresp135 to the rev-4 default class laterals139 (its table, attempts dir,
producer line, re-pinned SL_SHA; the class-regex plants drop laterals139; the receipt-pin plant becomes a pin-KEY plant:
laterals139's table carries no receipt pin), plus one plant per new gate: each exact run_arrays_a.py line (0b, 10), each
blob pin at M (17) and at C (2), C not an ancestor, extra_own vs the pinned pw/done lines, the attempts dir's file set,
an attempts key in CLASSES, the extra-scan inputs (inputs-139-rebind.json), the ALLOW_LIT fingerprint, 3c (cresp135
overlap: EQUAL and ABOVE), the table pin keys, the window's RCMD (submit, fetch), the window FAMILIES (debug, submit,
fetch), job_names' four names, the login's J/NAMES/TAG, and argv usage (rc 2). Plants run the debug window unless the
4th tuple field names another; the baseline must be CLEAR in all three windows.
Shas, the producer line and pinned lines are derived at run time (from git at M and from the fence's own CFG), never
typed. Protected paths are taken from prot.txt at run time, so this file names none.
The harness is rev 3.3's (plants_gen5d.py rev 1.2 lineage). Each plant changes ONE input as the fence reads it: a
`git show C:path` result mutated in memory (at M unless the plant names C), a local file the fence reads mutated in
memory, or one line of the fence's own source. The repo and every local file are never written. Each plant must trip ITS
gate (the want substring in a GATE line), with rc 1 and exactly one RESULT line reading STOP.
Usage: plants_arrays_a.py M [--group 2283]                 (DEFAULT, safe: anchors only, static; no fence run)
       plants_arrays_a.py M [--group 2283] --list          (static: PLANTID<TAB>name<TAB>want<TAB>args)
       plants_arrays_a.py M [--group 2283] --run           (the FULL suite of the group; an ops slot)
       plants_arrays_a.py M [--group 2283] --only K,K      (those plants only, no baselines; dev scale)"""
import ast
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fence_arrays_a_fleet-r4.3.3.py")
SRC = open(F).read()
ANCHOR = "\n# --- plant hooks\n"
assert SRC.count(ANCHOR) == 1
SRC = SRC.replace(ANCHOR, ANCHOR + "git = WRAP_GIT(git)\nread_local = WRAP_LOCAL(read_local)\n")
_A = sys.argv[2:]
GROUP = "default"
if _A[:2] in (["--group", "2283"], ["--group", "seeds"]):
    GROUP, _A = _A[1], _A[2:]
ONLY = None
if len(_A) == 2 and _A[0] == "--only" and re.fullmatch(r"[0-9]+(,[0-9]+)*", _A[1]):
    ONLY, _A = [int(x) for x in _A[1].split(",")], []
if len(sys.argv) < 2 or _A not in ([], ["--run"], ["--list"]) or not re.fullmatch(r"[0-9a-f]{40}", sys.argv[1]):
    sys.exit("usage: plants_arrays_a.py M [--group 2283|seeds] (anchors only) | --list | --run | --only K,K")
M = sys.argv[1]
RUN = _A == ["--run"] or ONLY is not None
REPO = "/home/agent/wt-cov2d"
PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210"
_E = PKG.rsplit("/", 1)[0]
CON, LOG, RUNP = PKG + "/connect_arrays_a.sh", PKG + "/login_arrays_a.sh", PKG + "/run_arrays_a.py"
TAB, SUMS = PKG + "/tables/arrays-a-laterals139.json", PKG + "/tables/SHA256SUMS"
CTAB = PKG + "/tables/arrays-a-cresp135.json"
ATT = PKG + "/tables/attempts-laterals139/lat_BeamAngleX_0_b-_j-/argv.json"
UTAB = PKG + "/tables/arrays-a-universes.json"
FETCH = PKG + "/fetch_arrays_a.sh"
INP = _E + "/inputs-139-rebind-20261216/inputs-139-rebind.json"
UJSON = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/code-audit-fix-20261106/production-config.draft.json"
PROT_FILE = os.path.expanduser("~/cov2d-ops/fence-ll5drerun-7301ac57/prot.txt")
FENCED = "/home/agent/.cov2d/fenced-jobs.tsv"
LEDGER = "/home/agent/.cov2d/window-ledger.tsv"
ED, EDF = "nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/fixval/ens_data_fix.py"
EVW, ESS = "nd-unfolding/evw5d/evw5d.py", "nd-unfolding/ess_e/ess_capture.py"
COL = 'COLUMNS = ("entry", *evw.TRUTH_COLS, "fine_index", "reco_partner", "w_prior")'
ACC = '    ctl = run["controls"]\n    if production and not (run.get("code_pin") == ess.CODE_PIN'
IMP = "import cap_arrays_a as cap  # noqa: E402"
CRE = "^(universes|seeds|cresp135|setA|cresp139|setA139|laterals139|periods139)$"
CRE_NO = "^(universes|seeds|cresp135|setA|cresp139|setA139|periods139)$"
_PS = [l.strip().rstrip("/") for l in open(PROT_FILE) if l.strip().startswith("/pscratch/sd/j/josephrb/")]
if not _PS:
    sys.exit("plants: no /pscratch protected entry in prot.txt")
PS36 = _PS[0]                                                  # a protected ENTRY (never printed)
CFS_ABOVE = "/global/cfs/cdirs/m3246/josephrb/two-d-followup-20261010"   # NOT one of the 36; one entry sits under it
RB = "/pscratch/sd/j/josephrb/ensemble-rebind139-20261217T082416Z/out"
READ0 = RB + "/BeamAngleX_0/lat_BeamAngleX_0_bkg.npz"         # a laterals139 member read (2x in the table)
LAT = "/pscratch/sd/j/josephrb/ensemble-tapestage-20261212/cresp/lateral"


def _show(c, p):
    return subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (c, p)], capture_output=True, check=True).stdout


def _sha(b):
    return hashlib.sha256(b).hexdigest()


# derived at run time (never typed)
TSHA = _sha(_show(M, TAB))
SLP, SFP = _sha(_show(M, LOG))[:4], _sha(_show(M, FETCH))[:4]
_T = json.loads(_show(M, TAB))
FPIN, MPIN = _T["fence"]["sha256"][:8], _T["manifest"]["sha256"][:8]
_LP = re.findall(r'^if \[ "\$CLS" = laterals139 \]; then PRODUCER=[0-9a-f]{40}; fi$', _show(M, LOG).decode(), re.M)
if len(_LP) != 1:
    sys.exit("plants: the login's laterals139 PRODUCER line is not one line at M")
DBG_PROD = _LP[0]
_PRODSHA = DBG_PROD.split("PRODUCER=")[1][:40]
_OTHERPROD = "4231b14de5ea693e92cb31b1358a816b5c2f6625"           # rev 3.3's universes producer (the login's default line)


def _cfg_seg(key, cls="laterals139"):
    """The class's CFG entry's `key` value, as source text, from the fence (ast; evaluated with PKG/_E only)."""
    tree = ast.parse(open(F).read())
    for n in ast.walk(tree):
        if isinstance(n, ast.Dict):
            ks = [k.value for k in n.keys if isinstance(k, ast.Constant)]
            if "laterals139" in ks and "cresp135" in ks:
                ent = n.values[ks.index(cls)]
                ek = [k.value for k in ent.keys]
                return eval(compile(ast.Expression(ent.values[ek.index(key)]), F, "eval"), {"__builtins__": {}, "PKG": PKG, "_E": _E})
    sys.exit("plants: no CFG dict in the fence")


PIN_LINES = _cfg_seg("lines")
PIN_SHAS = _cfg_seg("shas")
PIN_SHAS_C = _cfg_seg("shas_c")
C = _cfg_seg("C")
ANCHORS = []      # (commit, path, anchor, count) for git-side plants


def g_rep(path, a, b, k=1, commit=None):
    cm = commit or M
    ANCHORS.append((cm, path, a, k))

    def f(p, bb):
        if p != path:
            return bb
        t = bb.decode()
        assert t.count(a) == k, "anchor count %d != %d in %s: %s" % (t.count(a), k, path, a[:70])
        nb = t.replace(a, b).encode()
        assert nb != bb
        return nb
    return ("GIT", f, cm)


def g_first(path, a, b, k):
    """Replace only the FIRST of k occurrences (one class-regex copy differs from the other)."""
    ANCHORS.append((M, path, a, k))

    def f(p, bb):
        if p != path:
            return bb
        t = bb.decode()
        assert t.count(a) == k, "anchor count %d != %d in %s: %s" % (t.count(a), k, path, a[:70])
        return t.replace(a, b, 1).encode()
    return ("GIT", f, M)


def g_app(path, commit=None):
    """Append one newline to the blob (a one-byte change at any blob)."""
    def f(p, bb):
        return bb + b"\n" if p == path else bb
    return ("GIT", f, commit or M)


def _ess_hit_literal():
    """A NERSC literal in ess_capture.py at M that is EQUAL to or UNDER one of the 36 (taken at run time, never printed)."""
    t = _show(M, ESS).decode()
    prot = [l.strip().rstrip("/") for l in open(PROT_FILE) if l.strip()]
    for x in re.findall(r"(/(?:pscratch|global|dvs_ro|home/j)[A-Za-z0-9._+/-]*)", t):
        x = x.rstrip("/.")
        if any(x == q or x.startswith(q + "/") for q in prot):
            return x
    sys.exit("plants: no ess_capture literal hits the 36 (the ALLOW_LIT premise is gone)")


def l_fn(path, fn):
    def f(p, bb):
        if p != path:
            return bb
        nb = fn(bb.decode()).encode()
        assert nb != bb, "LOCAL plant changed nothing in %s" % path
        return nb
    return ("LOCAL", f)


def src(a, b):
    return ("SRC", a, b)


def _pname(p):
    return p.rsplit("/", 2)[-2] + "/" + p.rsplit("/", 1)[-1]


ESS_LIT = _ess_hit_literal()
SUB, FET = ("--window", "submit"), ("--window", "fetch")
PLANTS = [
    # 0. pins
    ("0: connect one comment byte", g_rep(CON, "# connect_ll5d.sh (whose gates", "# connect_ll5d.sh (whose gate"),
     "0. connect_arrays_a.sh at M is"),
    ("0: SL_SHA altered", g_rep(CON, "SL_SHA=" + SLP, "SL_SHA=" + ("0" if SLP[0] != "0" else "1") + SLP[1:]), "0. the launcher's SL_SHA"),
    ("0: SF_SHA altered", g_rep(CON, "SF_SHA=" + SFP, "SF_SHA=" + ("0" if SFP[0] != "0" else "1") + SFP[1:]), "0. the launcher's SF_SHA"),
    ("0: debug RCMD without nice", g_rep(CON, "nice -n 19 bash -s $M debug $CLS", "bash -s $M debug $CLS"),
     "0. the launcher's debug RCMD"),
    ("0: class regex drops laterals139", g_rep(CON, CRE, CRE_NO, 2), "0. the launcher's class regex"),
    ("0: pins --check fails", src('"fill_arrays_a_pins.py"), "--check"]', '"fill_arrays_a_pins.py"), "--checkx"]'),
     "0. fill_arrays_a_pins.py --check fails"),
    ("0: M not on origin/main", src('"--is-ancestor", M, "origin/main"]', '"--is-ancestor", M, "refs/zz-none"]'),
     "0. M is not on origin/main"),
    ("0: prot sha prefix altered", src('PROT_SHA = "9de02274bd834d11"', 'PROT_SHA = "0de02274bd834d11"'),
     "prot.txt is not the 36"),
    # 1. the class table
    ("1: table one byte", g_rep(TAB, '"dtype": "float32",\n "fence"', '"dtype": "float32" ,\n "fence"'),
     "1. arrays-a-laterals139.json at M is"),
    ("1: SHA256SUMS line altered", g_rep(SUMS, TSHA[:12], "0" + TSHA[1:12] if TSHA[0] != "0" else "1" + TSHA[1:12]),
     "1. arrays-a-laterals139.json at M is"),
    ("1: BOUND row for the table altered", g_rep(LOG, TSHA + "  docs", ("0" if TSHA[0] != "0" else "1") + TSHA[1:] + "  docs"),
     "1. the login's BOUND row for"),
    ("1: login PRODUCER for laterals139 altered", g_rep(LOG, DBG_PROD, DBG_PROD.replace(_PRODSHA, _OTHERPROD)),
     "1. the login's PRODUCER for laterals139"),
    ("1: table class altered", g_rep(TAB, '"class": "laterals139"', '"class": "periods139"'), "1. the table's class is"),
    ("1: regen at another producer", src('"--producer", str(t.get("producer_commit"))',
     '"--producer", "%s"' % _OTHERPROD), "1. the regenerated arrays-a-laterals139.json"),
    ("1: a table read under a protected path", g_rep(TAB, READ0 + '"', PS36 + '/lat_zz.npz"', 2), "1. table path"),
    ("1: a .tape component in the table", g_rep(TAB, "ensemble-rebind139-20261217T082416Z/out",
     "ensemble-rebind139-20261217T082416Z/.tape/out", 41), "1. the table names a .tape component"),
    # 2. shell literals and built roots
    ("2: login P= altered", g_rep(LOG, "\nP=/pscratch/sd/j/josephrb\n", "\nP=/pscratch/sd/j/josephrb2\n"),
     "2. login_arrays_a.sh P= is"),
    ("2: PW line altered", g_rep(LOG, "PW=$P/ensemble-debug-arraysa-$CLS-$TS;", "PW=$P/ensemble-debug-arrays-$CLS-$TS;"),
     "2. the login does not build PW"),
    ("2: PYL a protected path", g_rep(LOG, "PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3",
     "PYL=" + PS36 + "/python3"), "2. built path"),
    # 3. code literals and ancestors
    ("3: a code literal under a protected path", g_rep(RUNP, "def member_budget_s(cls: str) -> float:",
     'ZZ = "%s/x"\n\n\ndef member_budget_s(cls: str) -> float:' % PS36), "3. code literal"),
    ("3: a code literal above a protected path", g_rep(RUNP, "def member_budget_s(cls: str) -> float:",
     'ZZ = "%s"\n\n\ndef member_budget_s(cls: str) -> float:' % CFS_ABOVE), "3. code literal"),
    ("3: BOUND rows threshold", src("if len(brows) < 20:", "if len(brows) < 2000:"), "3. BOUND block has"),
    ("3: the ancestor gate", src('da = [r for r in not_root_above(rel(prot, anc)) if r[0] == "ABOVE"]',
     'da = [("ABOVE", "/zz", "/zz/x")]'), "3. ancestor hits"),
    # 3. the one-class scope (the director, 2026-12-16)
    ("3: scope: a protected literal in the class table", g_rep(TAB, '"def": "139",', '"def": "139 %s/x",' % PS36),
     "3. code literal hits"),
    ("3: scope: a protected literal in attempts-laterals139", g_rep(ATT, '"--expect-npz-sha256",', '"--zz",\n "%s/x",\n "--expect-npz-sha256",' % PS36),
     "3. code literal hits"),
    ("3: scope: a protected literal in a package .sh", g_rep(FETCH, "\nPYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n",
     "\nPYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\nZZ=%s/x\n" % PS36), "3. code literal hits"),
    ("3: scope: ANOTHER class's table is out of scope", g_rep(UTAB, '"class": "universes"', '"class": "universes", "zz": "%s/x"' % PS36),
     ("CLEAR",)),
    ("3: scope: CLASSES gains an attempts key", g_rep(RUNP, '"member_budget_s": 1050}', '"member_budget_s": 1050, "attempts": "attempts-zz"}'),
     "3. the class's attempts dir"),
    ("3: attempts dir holds an unpinned file", src("af, ap = sorted(n for n in names if n.startswith(adir)), ",
     'af, ap = sorted([n for n in names if n.startswith(adir)] + [adir + "zz/argv.json"]), '),
     "3. the attempts dir's files at M are not exactly"),
    ("3: extra scan: a protected literal in inputs-139-rebind.json", g_rep(INP, '"definition": "139",', '"definition": "139", "zz": "%s/x",' % PS36),
     "3. code literal hits"),
    ("3: ALLOW_LIT fingerprint pin altered", src('"allow": (9, "', '"allow": (8, "'), "3. ALLOW_LIT hits for laterals139"),
    ("0: an upper-case class is extracted", src("NAME_RE_EXACT = r\"", 'CFG["setA139"] = CFG["laterals139"]; CLS = "setA139"\nNAME_RE_EXACT = r"'),
     ("ABSENT", "0. the launcher's class regex", "setA139")),
    # 3c. cresp135 overlap
    ("3c: a cresp135 read EQUAL to a laterals139 read", g_rep(CTAB, LAT + '/lat_zero.npz"', READ0 + '"', 2),
     "3c. the class's paths overlap"),
    ("3c: a cresp135 read ABOVE laterals139 roots", g_rep(CTAB, LAT + '/lat_zero.npz"', '/pscratch/sd/j/josephrb/eav139-b2-prod"', 2),
     "3c. the class's paths overlap"),
    # 4. union
    ("4: a read root in the union only", g_rep(UJSON, '"cov2d_protected_paths": [', '"cov2d_protected_paths": ["%s", ' % RB),
     "4. candidate hits vs the union"),
    ("4: a protected-path json unparsable", g_rep(UJSON, '"cov2d_protected_paths": [', '"cov2d_protected_paths": [[['),
     "4. unparsed protected-path json"),
    # 5. the table's pins
    ("5: fence pin altered", g_rep(TAB, '"sha256": "' + FPIN, '"sha256": "' + ("0" if FPIN[0] != "0" else "1") + FPIN[1:]),
     "5. the table's fence pin"),
    ("5: manifest pin altered", g_rep(TAB, '"sha256": "' + MPIN, '"sha256": "' + ("0" if MPIN[0] != "0" else "1") + MPIN[1:]),
     "5. the table's manifest pin"),
    ("5: the table gains a receipt pin", g_rep(TAB, '\n "fence": {', '\n "receipt": {"path": "zz", "sha256": "zz"},\n "fence": {'),
     "5. the table's pin keys are"),
    # 6. modes
    ("6: the mode gate", src('if k != "100644":', 'if k != "100755":'), "6. mode 100644"),
    # 7. atime-named files
    ("7: an atime file names a class candidate (forced)", src("            if x in txt:", "            if x in txt + x:"),
     "7. atime-named file"),
    ("7: NAMED stale", src("NAMED = {}   #", 'NAMED = {"zz/atime-none.txt": ["x"]}   #'),
     "7. a NAMED/RULED atime-named file names no candidate"),
    ("7: NAMED_CLS stale entry", src('": [CFG["laterals139"]["extra_own"][0]],\n', '": [CFG["laterals139"]["extra_own"][0]],\n        "zz/atime-none.txt": ["x"],\n'),
     "7. a NAMED/RULED atime-named file names no candidate"),
    ("7: NAMED_CLS entry removed (s7 re-trips)", src('        "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out": [CFG["laterals139"]["extra_own"][0]],\n', ""),
     "7. atime-named file"),
    ("7: NAMED_CLS list narrowed", src('": [CFG["laterals139"]["extra_own"][0]],\n', '": ["zz"],\n'),
     "7. NAMED file"),
    ("9: FINALP package names a token", src('    otok = reads + roots + list(cfg["extra_own"]) + list(cfg["toks"])\n', '    otok = reads + roots + list(cfg["extra_own"]) + list(cfg["toks"]) + ["import"]\n    live.append(("99999995", "enspilotfo_main"))\n'),
     "9. FINALP map: the package at 9c6d41d9 names"),
    ("9: FINALP commit not on origin/main", src('    for name, rx, commit, dirs in MAPS:\n', '    live.append(("99999995", "enspilotfo_main"))\n    for name, rx, commit, dirs in [(n, r, "0" * 40, d) for n, r, c, d in MAPS]:\n'),
     "9. FINALP map: 00000000 is not on origin/main"),
    ("9: a live FINALP job is mapped", l_fn(FENCED, lambda t: t.rstrip("\n") + "\n99999995\tenspilotfsp_main\n"),
     ("CLEAR",)),
    ("7: RULED stale", src("RULED = {}   #", 'RULED = {"zz/atime-none.txt": ("x", "zz")}   #'),
     "7. a NAMED/RULED atime-named file names no candidate"),
    # 8. job names
    ("8: login NAME_RE widened", g_rep(LOG, "NAME_RE='^ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|l39|p39)$'",
     "NAME_RE='^ensarra(dbg|_(first|main|rep))_(uni|see|u39|cre|set|c39|a39|l39|p39|zz)$'"), "8. the login's NAME_RE"),
    ("8: debug FAMILIES is the main pass", src('"families": {"debug": ("ensarradbg_l39",),', '"families": {"debug": ("ensarra_main_l39",),'),
     "8. FAMILIES"),
    ("8: laterals139 job_tag altered", g_rep(RUNP, '"job_tag": "l39"', '"job_tag": "lx9"'),
     "8. FAMILIES ensarradbg_l39 are not the debug window's job_names ensarradbg_lx9"),
    ("8: job_names debug renamed", g_rep(RUNP, 'return {"debug": f"ensarradbg_{tag}"', 'return {"debug": f"ensarrad_{tag}"'),
     "8. run_arrays_a.job_names does not name"),
    ("8: job_names main renamed", g_rep(RUNP, '"main": f"ensarra_main_{tag}",', '"main": f"ensarra_mn_{tag}",'),
     "8. run_arrays_a.job_names' four names"),
    ("8: tag rule altered", g_rep(RUNP, 'tag = CLASSES[cls].get("job_tag", cls[:3])', 'tag = CLASSES[cls].get("job_tag", cls[:4])'),
     "8. run_arrays_a.job_names' tag rule"),
    ("8: login J= altered", g_rep(LOG, "\nJ=ensarra\n", "\nJ=ensarrb\n"), "8. the login's J= is not"),
    ("8: login NAMES line altered", g_rep(LOG, 'NAMES=("${J}_first_$TAG" "${J}_main_$TAG" "${J}_rep_$TAG")',
     'NAMES=("${J}_first_$TAG" "${J}_main_$TAG")'), "8. the login's NAMES line"),
    ("8: login TAG case for laterals139 altered", g_rep(LOG, " laterals139) TAG=l39 ;;", " laterals139) TAG=l38 ;;"),
     "8. the login's TAG case for laterals139"),
    # 9. live jobs
    ("9: an unmapped live job", l_fn(FENCED, lambda t: t.rstrip("\n") + "\n99999999\tzz_other\n"),
     "9. live job 99999999 (zz_other) has no map"),
    ("9: a live l39 job", l_fn(FENCED, lambda t: t.rstrip("\n") + "\n99999998\tensarradbg_l39\n"),
     "9. live job 99999998 (ensarradbg_l39) has no map"),
    ("9: RERUN package names a laterals139 root", src('    rerun = None\n    if any(n in RERUN_FAMS for _, n in live):\n',
     '    rerun = None; live.append(("99999997", "ensll5d_rerun_main")); reads = reads + ["ensemble-ll5d"]\n'
     '    if any(n in RERUN_FAMS for _, n in live):\n'),
     "9. RERUN map: the ll5d-launch package at 7301ac57 names"),
    ("9: RERUN_M not on origin/main", src('    rerun = None\n    if any(n in RERUN_FAMS for _, n in live):\n'
     '        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", RERUN_M, "origin/main"]).returncode != 0:\n'
     '            bad("9. RERUN map: %s is not on origin/main" % RERUN_M[:8])\n',
     '    rerun = None; live.append(("99999997", "ensll5d_rerun_main")); _RM = "%s"\n'
     '    if any(n in RERUN_FAMS for _, n in live):\n'
     '        if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", _RM, "origin/main"]).returncode != 0:\n'
     '            bad("9. RERUN map: %%s is not on origin/main" %% _RM[:8])\n' % ("0" * 40)),
     "9. RERUN map: 00000000 is not on origin/main"),
    ("9: a live rerun job with the map failed", src("    for jid, fam in live:\n        omp = ",
     '    rerun = None; live.append(("99999997", "ensll5d_rerun_main"))\n    for jid, fam in live:\n        omp = '),
     "9. live job 99999997 (ensll5d_rerun_main) has no map"),
    # ---- rev 3
    ("D1: one class-regex copy drops laterals139", g_first(CON, CRE, CRE_NO, 2), "0. the launcher's class regex"),
    ("D2: a malformed ledger TERMINAL row", l_fn(LEDGER, lambda t: t.rstrip("\n") + "\n2026-12-16T00:00:00Z\tTERMINAL\t99999996\tzz\n"),
     "9. ledger TERMINAL row is not"),
    ("D2: the TERMINAL id read from column 3 (rev 2)", src("            term.add(m.group(1))", "            term.add(f[2])"),
     "has no map"),
    ("D2: the TERMINAL rows dropped", l_fn(LEDGER, lambda t: "".join(l for l in t.splitlines(True) if "\tTERMINAL\t" not in l)),
     "has no map"),
    ("R2: a 5th package path at 100755", src('for l in gtxt("ls-tree", "-r", M, PKG + "/").splitlines():',
     'for l in (gtxt("ls-tree", "-r", M, PKG + "/") + "100755 blob %s\\t%s/zz_extra.py\\n" % ("0" * 40, PKG)).splitlines():'),
     "6. mode 100755"),
    ("R3: an atime file names a laterals139 input root", src('        txt = gtxt("cat-file", "blob", bsha)\n',
     '        txt = gtxt("cat-file", "blob", bsha) + ("\\n" + (t.get("input_roots") or ["zz"])[0] if path == at[0][1] else "")\n'),
     "7. atime-named file"),
    ("R3: an atime file naming only broad candidates is INFO", src("if x not in own and x in txt:", "if x not in own and x in txt + x:"),
     ("CLEAR",)),
    ("R1: ALLOW_LIT sha altered", src('ALLOW_LIT = {\n    "', 'ALLOW_LIT = {\n    "zz'), "3. ALLOW_LIT blob"),
    ("R1: an ALLOW_LIT literal also in run_arrays_a.py", g_rep(RUNP, "def member_budget_s(cls: str) -> float:",
     '_ZZ = "%s"\n\n\ndef member_budget_s(cls: str) -> float:' % ESS_LIT), "3. code literal hits"),
    ("R1 G2: run_arrays_a.py imports ess_capture", g_rep(RUNP, IMP, IMP + "\nimport ess_capture  # noqa: E402"), "3b. G2"),
    ("R1 G4: module-level open(SHARED) in ess_capture", g_rep(ESS, '\nif __name__ == "__main__":',
     '\nopen(SHARED["npz"])\nif __name__ == "__main__":'), "3b. G4"),
    ("R1 G1: run_arrays_a.py imports make_pilot_tables", g_rep(RUNP, IMP, IMP + "\nimport make_pilot_tables  # noqa: E402"),
     "3b. G1"),
    ("R1 G3: evw.run(a, cfg) in ensemble_data.py", g_rep(ED, COL, "def _zz(a, cfg):\n    return evw.run(a, cfg)\n\n\n" + COL),
     "3b. G3"),
    ("R1 G3: evw.ess.stage in ens_data_fix.py", g_rep(EDF, 'DEFAULTS = {"check_binding": (False,)}',
     'DEFAULTS = {"check_binding": (False,)}\n\n\ndef _zz(x):\n    return evw.ess.stage(x)'), "3b. G3"),
    ("R1 G3: getattr(evw, \"run\") in ensemble_data.py", g_rep(ED, COL,
     'def _zz(a, cfg):\n    return getattr(evw, "run")(a, cfg)\n\n\n' + COL), "3b. G3"),
    ("R1 G5: open(ess.SHARED) inside evw5d.accepted()", g_rep(EVW, ACC,
     '    ctl = run["controls"]\n    open(ess.SHARED["npz"])\n    if production and not (run.get("code_pin") == ess.CODE_PIN'),
     "3b. G5"),
    # ---- rev 4: 0b
    ("0b: C not an ancestor of M", src('"merge-base", "--is-ancestor", cfg["C"], M]', '"merge-base", "--is-ancestor", "refs/zz-none", M]'),
     "0b. the class's table commit C"),
    ("0b: extra_own done path altered", src('/main/BeamAngleX_0/ensemble_data.done"),', '/main/BeamAngleX_1/ensemble_data.done"),'),
     "0b. extra_own is not"),
    # ---- rev 4: windows
    ("W: submit RCMD without REC", g_rep(CON, "bash -s $M submit $CLS $REC", "bash -s $M submit $CLS"),
     "0. the launcher's submit RCMD", SUB),
    ("W: fetch RCMD timeout altered", g_rep(CON, "exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN", "exec timeout -k 10 1900 nice -n 19 bash -s fetch $PWN"),
     "0. the launcher's fetch RCMD", FET),
    ("W: submit FAMILIES drops rep", src('"submit": ("ensarra_first_l39", "ensarra_main_l39", "ensarra_rep_l39"),',
     '"submit": ("ensarra_first_l39", "ensarra_main_l39"),'), "8. FAMILIES", SUB),
    ("W: fetch FAMILIES names a job", src('"fetch": ()},\n        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=21',
     '"fetch": ("ensarradbg_l39",)},\n        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=21'), "8. FAMILIES", FET),   # rev 4.2: periods139 has the same line
    ("W: submit FAMILIES outside NAME_RE", src('"submit": ("ensarra_first_l39", "ensarra_main_l39", "ensarra_rep_l39"),',
     '"submit": ("ensarra_first_l39", "ensarra_main_l39", "ensarra_rep_zz"),'), "8. FAMILY ensarra_rep_zz is not inside NAME_RE", SUB),
    ("U: unknown window", None, ("USAGE",), ("--window", "zz")),
    ("U: a class without that window", None, ("USAGE",), ("--class", "cresp135", "--window", "submit")),
    ("U: --window twice", None, ("USAGE",), ("--window", "debug", "--window", "submit")),
    ("U: unknown class", None, ("USAGE",), ("--class", "setA139")),
]
# rev 4: one plant per exact run_arrays_a.py line (0b), per blob pin at M and at C
for _ln in PIN_LINES:
    PLANTS.append(("0b: line altered: %s" % _ln.strip()[:40], g_rep(RUNP, _ln + "\n", _ln + "  # zz\n"),
                   "0b. run_arrays_a.py line not exactly once"))
for _p in sorted(PIN_SHAS):
    PLANTS.append(("0b: blob at M: %s" % _pname(_p)[-44:], g_app(_p), "0b. %s at M is" % _pname(_p)))
for _p in sorted(PIN_SHAS_C):
    PLANTS.append(("0b: blob at C: %s" % _p.rsplit("/", 1)[-1], g_app(_p, C), "0b. %s at C is" % _p.rsplit("/", 1)[-1]))
_NA = len(ANCHORS)
BASE = [(), SUB, FET]
if GROUP == "2283":
    P, PS, PF = ("--class", "periods139"), ("--class", "periods139", "--window", "submit"), ("--class", "periods139", "--window", "fetch")
    LS = ("--class", "laterals139", "--window", "submit")
    PTAB, C139 = PKG + "/tables/arrays-a-periods139.json", PKG + "/tables/arrays-a-cresp139.json"
    _PT = json.loads(_show(M, PTAB))
    _AN = _PT["anchors"]["members"][0]
    U1B_BKG = [x for x in _AN["producer_argv"] if isinstance(x, str) and "/eav139-u1b/" in x]
    assert len(U1B_BKG) == 1, "plants: the anchor's U-B background is not one producer_argv path"
    U1B_BKG = U1B_BKG[0]
    PREAD0 = sorted({p for m in _PT["members"] for p in (m.get("reads") or {})})[0]
    _C9 = json.loads(_show(M, C139))
    C9READ = sorted({p for m in _C9["members"] for p in (m.get("reads") or {})})[0]
    C9K = _show(M, C139).decode().count('"%s"' % C9READ)
    _PP = re.findall(r'^if \[ "\$CLS" = periods139 \]; then PRODUCER=[0-9a-f]{40}; fi$', _show(M, LOG).decode(), re.M)
    assert len(_PP) == 1, "plants: the login's periods139 PRODUCER line is not one line at M"
    _AP = re.findall(r'^ALLOW_P139 = \(([0-9]+), "', SRC, re.M)
    assert len(_AP) == 1
    VF = _cfg_seg("vfetch", "periods139")
    # rev 4.3.3: WINDOW_CFG now has three laterals139 overrides (submit, debug, fetch) with identical lines, so each SRC
    # anchor is the override's own block, from its key line to its "lines" line (unique in SRC)
    def _wc_block(win):
        i = SRC.index('    ("laterals139", "%s"): {' % win)
        j = SRC.index("        \"lines\": {'PENDING_TABLES", i)
        return SRC[i:SRC.index("\n", j) + 1]
    _WCS, _WCD = _wc_block("submit"), _wc_block("debug")
    _OV = [l for l in _WCS.splitlines() if l.startswith("        \"lines\": {'PENDING_TABLES")]
    assert len(_OV) == 1 and SRC.count(_WCS) == 1 and SRC.count(_WCD) == 1, "plants: a WINDOW_CFG laterals139 block is not unique"
    _GOL = [l for l in _WCD.splitlines() if l.startswith('        "go": "8c73846c')]
    assert len(_GOL) == 1, "plants: the laterals139 debug override has not one #2283 go line"
    LD = ("--class", "laterals139", "--window", "debug")
    CRE_NOP = CRE.replace("|periods139", "")
    ATIME_LOOP = '    for bsha, path in at:\n        txt = gtxt("cat-file", "blob", bsha)\n'
    P2283 = [
        # --- the five rows of the dev-scale run (--only 0,1,2,3,4)
        ("A7: an atime file names only the anchor's U-B paths", src(ATIME_LOOP,
         '    for bsha, path in at + [("zz", "zz/atime-anchor-plant.txt")]:\n'
         '        txt = gtxt("cat-file", "blob", bsha) if bsha != "zz" else "\\n".join(x for x in deep if "/eav139-u1b/" in x)\n'),
         "7. atime-named file zz/atime-anchor-plant.txt names", P),
        ("A3c: a cresp135 read EQUAL to the anchor's U-B bkg", g_rep(CTAB, LAT + '/lat_zero.npz"', U1B_BKG + '"', 2),
         "3c. the class's paths overlap cresp135's table", P),
        ("A1: run_arrays_a n_anchors altered", g_rep(RUNP, '"n_anchors": 1, "anchor_read_pins"', '"n_anchors": 2, "anchor_read_pins"'),
         "1. the table's anchors are not run_arrays_a's n_anchors=2", P),
        ("WC: laterals139 submit loses the PENDING move", src(_WCS, _WCS.replace(_OV[0], '        "lines": {},')),
         "0b. run_arrays_a.py line not exactly once", LS),
        ("WC433: laterals139 DEBUG override GO back to cecc1abf (#2259)", src(_WCD, _WCD.replace(_GOL[0],
         _GOL[0].replace("8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",
                         "cecc1abfc4655785f60399ce78607c0708e3ce420b48b160bf40cfc71ed06add"))),
         "0. connect_arrays_a.sh at M is", LD),   # rev 4.3.3 (DIR-OK-ARRAYSA-FENCE-R433): proves the debug override is live
        ("VF: the pinned validation fetch sha differs", src('"%s"),' % VF[1], '"%s"),' % (("0" if VF[1][0] != "0" else "1") + VF[1][1:])),
         "1. the table's validation fetch is not the pinned", P),
        # --- deferred to the full suite (ops slot)
        ("8: periods139 debug FAMILIES is the l39 name", src('"families": {"debug": ("ensarradbg_p39",),', '"families": {"debug": ("ensarradbg_l39",),'),
         "8. FAMILIES", P),
        ("8: periods139 submit FAMILIES drops rep", src('"submit": ("ensarra_first_p39", "ensarra_main_p39", "ensarra_rep_p39"),',
         '"submit": ("ensarra_first_p39", "ensarra_main_p39"),'), "8. FAMILIES", PS),
        ("8: periods139 fetch FAMILIES names a job", src('"fetch": ()},\n        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=17',
         '"fetch": ("ensarradbg_p39",)},\n        "reserve": {"debug": "cpu=0 gpu=0.5 pscratch=17'), "8. FAMILIES", PF),
        ("8: login TAG case for periods139 altered", g_rep(LOG, " periods139) TAG=p39 ;;", " periods139) TAG=p38 ;;"),
         "8. the login's TAG case for periods139", P),
        ("8: periods139 job_tag altered", g_rep(RUNP, '"job_tag": "p39"', '"job_tag": "px9"'),
         "8. FAMILIES ensarradbg_p39 are not the debug window's job_names ensarradbg_px9", P),
        ("1: login PRODUCER for periods139 altered", g_rep(LOG, _PP[0], _PP[0].replace(_PP[0].split("PRODUCER=")[1][:40], _OTHERPROD)),
         "1. the login's PRODUCER for periods139", P),
        ("0: class regex drops periods139", g_rep(CON, CRE, CRE_NOP, 2), "0. the launcher's class regex", P),
        ("3: ALLOW_P139 pin altered", src("ALLOW_P139 = (%s, " % _AP[0], "ALLOW_P139 = (%d, " % (int(_AP[0]) + 1)),
         "3. ALLOW_LIT hits for periods139", P),
        ("0b: periods139 extra_own done altered", src('/main/mP/ensemble_data.done"),', '/main/mQ/ensemble_data.done"),'),
         "0b. extra_own is not", P),
        ("3: periods139 attempts dir holds an unpinned file", src("af, ap = sorted(n for n in names if n.startswith(adir)), ",
         'af, ap = sorted([n for n in names if n.startswith(adir)] + [adir + "zz/argv.json"]), '),
         "3. the attempts dir's files at M are not exactly", P),
        ("3c: a cresp139 read EQUAL to a periods139 member read", g_rep(C139, '"%s"' % C9READ, '"%s"' % PREAD0, C9K),
         "3c. the class's paths overlap cresp139's table", P),
        ("3c: cresp135's table gains anchors", g_rep(CTAB, '"class": "cresp135"', '"class": "cresp135", "anchors": {"members": []}'),
         "3c. cresp135's table has anchors", P),
        ("A1: the table loses its anchors", src('    ta = t.get("anchors")\n    am = ', '    ta = None\n    am = '),   # rev 4.2.1: unique again
         "1. the table's anchors are not run_arrays_a's n_anchors=1", P),
        ("A1: an anchor without input roots", src('        ro = {cm[i + 1] for i in range(len(cm) - 1) if cm[i] == "--input-root"}\n',
         '        ro = set()\n'), "yields no read or no input root", P),
        ("7: an atime file names a periods139 input root", src(ATIME_LOOP,
         '    for bsha, path in at + [("zz", "zz/atime-root-plant.txt")]:\n'
         '        txt = gtxt("cat-file", "blob", bsha) if bsha != "zz" else "\\n".join(t.get("input_roots"))\n'),
         "7. atime-named file zz/atime-root-plant.txt names", P),
        ("9: a live p39 job has no map", l_fn(FENCED, lambda t: t.rstrip("\n") + "\n99999994\tensarradbg_p39\n"),
         "9. live job 99999994 (ensarradbg_p39) has no map", P),
        ("WC: the override names a pin the class lacks", src(_WCS, _WCS.replace('        "shas": {PKG + "/login_arrays_a.sh": "',
         '        "shas": {PKG + "/zz.sh": "0", PKG + "/login_arrays_a.sh": "', 1)), ("READERR",), LS),   # rev 4.3.3: anchored on the submit block
        ("WC: laterals139 submit login blob", g_app(LOG), "0b. arrays-a-20261210/login_arrays_a.sh at M is", LS),
        ("WC: laterals139 submit connect GO", g_rep(CON, "# connect_ll5d.sh (whose gates", "# connect_ll5d.sh (whose gate"),
         "0. connect_arrays_a.sh at M is", LS),
        ("0b: the validation fetch blob at M", g_app(VF[0]), "0b. fetch-20261217T235701Z/s.out at M is", P),
    ]
    for _ln in _cfg_seg("lines", "periods139"):
        P2283.append(("0b p39: line altered: %s" % _ln.strip()[:40], g_rep(RUNP, _ln + "\n", _ln + "  # zz\n"),
                      "0b. run_arrays_a.py line not exactly once", P))
    for _p in sorted(_cfg_seg("shas", "periods139")):
        P2283.append(("0b p39: blob at M: %s" % _pname(_p)[-44:], g_app(_p), "0b. %s at M is" % _pname(_p), P))
    _CP = _cfg_seg("C", "periods139")
    for _p in sorted(_cfg_seg("shas_c", "periods139")):
        P2283.append(("0b p39: blob at C: %s" % _p.rsplit("/", 1)[-1], g_app(_p, _CP), "0b. %s at C is" % _p.rsplit("/", 1)[-1], P))
    # rev 4.2.1: the 3c PW gate (DIR-RULING-ARRAYSA-R421-1218)
    LTAB = PKG + "/tables/arrays-a-laterals139.json"
    _PR = [r for r in _PT["input_roots"] if "/ensemble-rebind139-" in r]
    assert len(_PR) == 1, "plants: periods139 has not one rebind139 input root"
    _PRK = _show(M, PTAB).decode().count('"%s"' % _PR[0])
    _LT = json.loads(_show(M, LTAB))
    _LR = sorted(r for r in _LT["input_roots"] if "/ensemble-rebind139-" not in r)[0]
    _LRK = _show(M, LTAB).decode().count('"%s"' % _LR)
    _UR = _show(M, LOG).decode().split("\nP=", 1)[1].split("\n", 1)[0]
    assert _UR.startswith("/pscratch/") and " " not in _UR, "plants: the login's P= line"
    _PEND = [l for l in _show(M, RUNP).decode().splitlines() if l.startswith("PENDING_TABLES = ")]
    assert len(_PEND) == 1
    P2283 += [
        ("PW: a periods139 read root under laterals139's PW", g_rep(PTAB, '"%s"' % _PR[0],
         '"%s/ensemble-arraysa-laterals139-20261218T000000Z/out"' % _UR, _PRK),
         "3c. a PW prefix relates to a rebind sibling's read path", LS),
        ("PW: a laterals139 read root at the user root", g_rep(LTAB, '"%s"' % _LR, '"%s"' % _UR, _LRK),
         "3c. a PW prefix relates to a rebind sibling's read path", P),
        ("PW: a sibling table absent and not PENDING", src('showb("tables/arrays-a-%s.json" % sc)', 'showb("tables/arrays-a-%s.jsonzz" % sc)'),
         "3c. laterals139's table is absent at M and not PENDING", P),
        ("PW: PENDING_TABLES line unparseable", g_rep(RUNP, _PEND[0] + "\n", _PEND[0] + " + ()\n"),
         "3c. run_arrays_a.py at M has not exactly one parseable PENDING_TABLES line", P),
    ]
    PLANTS, ANCHORS[:] = P2283, ANCHORS[_NA:]
    PIN_LINES, PIN_SHAS, PIN_SHAS_C = _cfg_seg("lines", "periods139"), _cfg_seg("shas", "periods139"), _cfg_seg("shas_c", "periods139")
    BASE = [P, PS, PF, LS]
elif GROUP == "seeds":   # rev 4.3
    S, SS, SF = ("--class", "seeds"), ("--class", "seeds", "--window", "submit"), ("--class", "seeds", "--window", "fetch")
    STAB = PKG + "/tables/arrays-a-seeds.json"
    _ST = json.loads(_show(M, STAB))
    _ST_T = _show(M, STAB).decode()
    _FX = _ST["fix"]
    _RC = _ST["receipt"]
    _RD = sorted({x for m_ in _ST["members"] for x in (m_.get("reads_receipted") or {})})
    _kc = lambda a: _ST_T.count(a)
    _FXF = "nd-unfolding/" + sorted(_FX["files"])[0]
    _NM = "ll5d-pilot-part-run-20261211/fetch-atimeread-20261211T231519Z/s.out\": \"SEEDS_NAMED_B\""
    _FXT = _show(M, _FX["path"]).decode()
    _EMPTY_REC = re.sub(r'"files": \{[^{}]*\}', '"files": {}', _FXT, count=1).encode()
    assert _EMPTY_REC != _FXT.encode() and _FXT.count('"files": {') == 1 and _ST_T.count('"files": {') == 1

    def _both_empty(p_, bb):   # rev 4.3.1: one GIT mutation over two blobs (the record and the table), consistent with each other
        if p_ == _FX["path"]:
            return _EMPTY_REC
        if p_ == STAB:
            t_ = bb.decode()
            t_ = re.sub(r'"files": \{[^{}]*\}', '"files": {}', t_, count=1)
            assert t_.count('"sha256": "%s"' % _FX["sha256"]) == 1
            return t_.replace('"sha256": "%s"' % _FX["sha256"], '"sha256": "%s"' % _sha(_EMPTY_REC)).encode()
        return bb
    PSEEDS = [
        ("5f: record and pin files both emptied (consistent)", ("GIT", _both_empty, M), "5f. the fix pin's file set", S),
        ("5f: the fix record one byte", g_app(_FX["path"]), "5f. the fix record", S),
        ("5f: a fix file at M one byte", g_app(_FXF), "5f. fix file %s at M is" % _FXF, S),
        ("5f: the fix head not an ancestor of M", g_rep(STAB, '"head": "%s"' % _FX["head"], '"head": "%s"' % ("0" * 40), _kc('"head": "%s"' % _FX["head"])),
         "5f. the fix head", S),
        ("5f: the fix pin's key set", g_rep(STAB, '"pr": %d' % _FX["pr"], '"prx": %d' % _FX["pr"], _kc('"pr": %d' % _FX["pr"])),
         "5f. the table's fix pin is not exactly", S),
        ("5: the receipt string altered", g_rep(STAB, '"receipt": "%s"' % _RC, '"receipt": "%sx"' % _RC, _kc('"receipt": "%s"' % _RC)),
         "5. the table's receipt pin is a str", S),
        ("5: the receipt bytes at M", g_app(_RC), "5. the table's bare-string receipt does not re-hash", S),
        ("5: the class receipt pin dropped", src('        "receipt_str": (', '        "receipt_strx": ('), "5. the table's receipt pin is a str", S),
        ("3: the seeds default attempts dir dropped", src('            att = ["attempts"]\n', '            att = []\n'), "3. the class's attempts dir", S),
        ("3: the seeds member dirs are not one argv.json each", src('sorted("%s%s/argv.json" % (adir, x) for x in mn)', 'sorted("%s%s/argv.jsonx" % (adir, x) for x in mn)'),
         "3. the seeds member dirs under tables/attempts/", S),
        ("1: seeds reads_receipted ignored", src('for k in ("reads_receipted", "read_pins")', 'for k in ("read_pins",)'),
         "7. the class's own candidate set is too small", S),
        ("1: a seeds read under a protected path", g_rep(STAB, '"%s"' % _RD[0], '"%s/zz.npz"' % PS36, _kc('"%s"' % _RD[0])), "1. table path hits vs the 36", S),
        ("1: the table's class altered", g_rep(STAB, '"class": "seeds"', '"class": "setA"', _kc('"class": "seeds"')), "1. the table's class is", S),
        ("7: a seeds NAMED entry dropped", src('        _E + "/ll5d-pilot-part-20261210/read-codex-school2-12-atime/prompt.txt": "SEEDS_NAMED_A",\n', ''),
         "7. atime-named file", S),
        ("7: a seeds NAMED list narrowed", src(_NM, _NM.replace("SEEDS_NAMED_B", "SEEDS_NAMED_A")), "7. NAMED file", S),
        ("7: an unknown NAMED placeholder", src(_NM, _NM.replace("SEEDS_NAMED_B", "SEEDS_NAMED_Z")), "7. NAMED entry", S),
        ("0: the seeds GO sha altered", src('        "go": "8c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # rev 4.3.2: connect_arrays_a.sh at #2283 (68273e62), the seeds GO M; was cecc1abf (#2259)\n        "families": {"debug": ("ensarradbg_see",),',
                                          '        "go": "0c73846c1ed1326be8c60a11c463b80dd807e7adb424fd19c17dfd04c387bd57",   # rev 4.3.2: connect_arrays_a.sh at #2283 (68273e62), the seeds GO M; was cecc1abf (#2259)\n        "families": {"debug": ("ensarradbg_see",),'),
         "0. connect_arrays_a.sh at M is", S),
        ("8: the seeds submit FAMILIES altered", src('"submit": ("ensarra_first_see", "ensarra_main_see", "ensarra_rep_see"),',
                                                     '"submit": ("ensarra_first_see", "ensarra_main_see"),'), "8. FAMILIES", SS),
    ]
    PLANTS, ANCHORS[:] = PSEEDS, ANCHORS[_NA:]
    BASE = [S, SS, SF]
else:
    del ANCHORS[_NA:]
WANT = {p[0]: str(p[2]) for p in PLANTS}
assert len(WANT) == len(PLANTS), "duplicate plant names"


def run(mut, extra=()):
    gm = [mut] if mut and mut[0] == "GIT" else []
    lm = [mut] if mut and mut[0] == "LOCAL" else []
    sm = [mut] if mut and mut[0] == "SRC" else []

    def WRAP_GIT(g):
        def w(*a):
            b = g(*a)
            if a and a[0] == "show" and ":" in a[1]:
                c, p = a[1].split(":", 1)
                for m in gm:
                    if c == m[2]:
                        b = m[1](p, b)
            return b
        return w

    def WRAP_LOCAL(r):
        def w(p):
            b = r(p)
            for m in lm:
                b = m[1](p, b)
            return b
        return w
    s = SRC
    for m in sm:
        assert s.count(m[1]) == 1, "SRC anchor: %s" % m[1][:70]
        s = s.replace(m[1], m[2])
    ns = {"__name__": "__fence__", "__file__": F, "WRAP_GIT": WRAP_GIT, "WRAP_LOCAL": WRAP_LOCAL}
    old = sys.argv
    sys.argv = ["fence_arrays_a_fleet.py", M] + list(extra)
    buf = io.StringIO()
    rc = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            exec(compile(s, F, "exec"), ns)
    except SystemExit as e:
        rc = e.code
    except Exception as e:
        rc = "EXC %s: %s" % (type(e).__name__, e)
    finally:
        sys.argv = old
    return rc, buf.getvalue()


def _ext(p):
    return p[3] if len(p) > 3 else ()


if _A == ["--list"]:
    for k, p in enumerate(PLANTS):
        print("%d\t%s\t%s\t%s" % (k, p[0], p[2], " ".join(_ext(p)) or "debug"))
    print("plants %d (group %s; + %d baselines + 1 fail-closed)" % (len(PLANTS), GROUP, len(BASE)))
    sys.exit(0)

if not RUN:   # static: every git anchor at its count at its commit, every SRC anchor once in the fence
    bad = 0
    for cm, path, a, k in ANCHORS:
        t = _show(cm, path).decode()
        if t.count(a) != k:
            bad += 1
            print("ANCHOR %d x (want %d) in %s: %s" % (t.count(a), k, path, a[:80].replace(PS36, "<PS36>")))
    for p in PLANTS:
        if p[1] and p[1][0] == "SRC" and SRC.count(p[1][1]) != 1:
            bad += 1
            print("SRC ANCHOR %d x: %s" % (SRC.count(p[1][1]), p[1][1][:80]))
    nblob = sum(1 for _p in list(PIN_SHAS) + list(PIN_SHAS_C) if _p)
    print("plants %d (blob pins %d, pinned lines %d), git anchors checked %d, wrong count %d" % (
        len(PLANTS), nblob, len(PIN_LINES), len(ANCHORS), bad))
    sys.exit(1 if bad else 0)

if ONLY is not None:
    if not all(0 <= k < len(PLANTS) for k in ONLY):
        sys.exit("plants: --only index out of range (0..%d)" % (len(PLANTS) - 1))
    print("TARGETED PLANT RUN (--only, group %s): %d of %d plants at %s, NO baselines, start %s" % (
        GROUP, len(ONLY), len(PLANTS), M, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), flush=True)
    SEL = [(k, PLANTS[k]) for k in ONLY]
else:
    print("FULL PLANT RUN (--run, group %s): %d plants at %s, start %s" % (GROUP, len(PLANTS), M, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), flush=True)
    SEL = list(enumerate(PLANTS))
for w in (BASE if ONLY is None else ()):
    rc, out = run(None, w)
    res = [l for l in out.splitlines() if l.startswith("RESULT:")]
    base_ok = rc == 0 and res == ["RESULT: CLEAR"]
    print("baseline %s rc=%s %s" % (" ".join(w) or "debug", rc, res), flush=True)
    if not base_ok:
        print(out.replace(PS36, "<PS36>"))
        print("RESULT: BASELINE NOT CLEAR (no plants run)")
        sys.exit(1)
fc_ok = True
if ONLY is None:
    rc, out = run(l_fn(PROT_FILE, lambda t: "\n".join(t.splitlines()[:35]) + "\n"), BASE[0])
    res = [l for l in out.splitlines() if l.startswith("RESULT:")]
    fc_ok = rc == 1 and "prot.txt is not the 36" in out and len(res) == 1 and "STOP" in res[0]
    print("%s   fail-closed: prot with 35 lines rc=%s" % ("OK" if fc_ok else "BAD", rc), flush=True)
if not fc_ok:
    print(out.replace(PS36, "<PS36>"))
    print("RESULT: FAIL-CLOSED CONTROL BAD (no plants run)")
    sys.exit(1)
miss = 0
for k, p in SEL:
    name, mut, want = p[0], p[1], p[2]
    t0 = time.time()
    rc, out = run(mut, _ext(p))
    res = [l for l in out.splitlines() if l.startswith("RESULT:")]
    gl = [l for l in out.splitlines() if l.startswith("GATE:")]
    if want == ("CLEAR",):
        ok = rc == 0 and res == ["RESULT: CLEAR"] and not gl
    elif want == ("USAGE",):
        ok = rc == 2 and not res and not gl
    elif want == ("READERR",):
        ok = rc == 2 and res == ["RESULT: STOP (read error)"]
    elif isinstance(want, tuple) and want[0] == "ABSENT":
        ok = not any(want[1] in l for l in gl) and any(l.startswith("0. launcher") and want[2] in l for l in out.splitlines())
    else:
        ok = rc == 1 and len(res) == 1 and "STOP" in res[0] and any(want in l for l in gl)
    miss += not ok
    print("%-4s %3d %-48s rc=%s gates=%d %.1fs | want %r" % ("OK" if ok else "MISS", k, name[:48], rc, len(gl), time.time() - t0, want), flush=True)
    if not ok:
        for l in gl[:4] + res:
            print("      " + l[:200].replace(PS36, "<PS36>"))
print("plants: %d run of %d (%s) | misses: %d | end %s" % (len(SEL), len(PLANTS), "no baselines" if ONLY is not None else "+ %d baselines + fail-closed" % len(BASE), miss, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
print("RESULT: %s" % ("ALL PLANTS AS WANTED" if miss == 0 else "MISSES"))
sys.exit(1 if miss else 0)
