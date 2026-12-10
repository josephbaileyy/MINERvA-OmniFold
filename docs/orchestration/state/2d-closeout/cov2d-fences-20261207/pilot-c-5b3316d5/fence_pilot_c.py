"""cov2d fence of ibu-chi's COMBINED RE-PILOT (pilot-c-20261209, PR #1924), mode smoke or submit, at a commit M.
Adapted from the 12-08 fence_pilot.py (07c71f8f). The node code is still pilot-20261208's (run_pilot.py, sbatch_pilot.sh,
pilot_refs.py); the launcher, login, fetch, input-root check and two tables are pilot-c's.
Usage: fence_pilot_c.py M CONNECT_SHA256 smoke|submit. Prints RESULT: CLEAR or STOP with every tripped gate. Fails closed.
Derives every NERSC path from the committed tables and scripts at M (placeholders filled), and holds each against the
36, the union of cov2d_protected_paths at M, their ancestors, the .tape blinding rule and the atime-named records."""
import hashlib, json, os, re, subprocess, sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
if len(sys.argv) != 4 or sys.argv[3] not in ("smoke", "submit"):
    sys.exit("usage: fence_pilot_c.py M CONNECT_SHA256 smoke|submit")
M, CSHA, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
D = E + "/pilot-20261208"
DC = E + "/pilot-c-20261209"
P = "/pscratch/sd/j/josephrb"
PW = P + ("/ensemble-pilot-c-smoke-20261210" if MODE == "smoke" else "/ensemble-pilot-c-20261209")
OLD_PW = P + "/ensemble-pilot-c-smoke-20261209"   # smoke 62927881/2 evidence: must stay untouched (#1944)
JN = "enspilotcs" if MODE == "smoke" else "enspilotc"
S = P + "/ensemble-stage-20261208"
TAPE = S + "/.tape"
STAGED_OK = [S + "/inputs", S + "/inputs-flux", S + "/bank", S + "/bank_detector"]
LIVE = {P + "/pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json", P + "/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz"}
RELOC_FROM = {P + "/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware",
              P + "/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root"}
HPSS = {"/home/j/josephrb/mnv-at-risk-20261111/f0b.tar"}
ENV = "/global/homes/j/josephrb/.conda/envs/root_6_28"
FENCE = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
FENCE_SHA = "f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a"
PH = {"{W}": PW + "/deploy/wrapper", "{PROD}": PW + "/deploy/producer-C", "{OUT}": PW + "/main/OUT",
      "$OUT": PW + "/main/OUT", "{REF}": PW + "/refs", "{ROOT}": PW, "{TABLE}": PW + "/main/table/T.npz"}
TAPE_RE = re.compile(r"(^|[/\"\s=])\.tape([/\"\s]|$)")
gates = []


def gate(m):
    gates.append(m)
    print("GATE:", m)


def git(*a):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, check=True).stdout


def show(p):
    return git("show", "%s:%s" % (M, p))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def under(a, b):
    return a == b or a.startswith(b.rstrip("/") + "/")


def rel(plist, c):
    h = []
    for q in plist:
        if c == q:
            h.append(("EQUAL", q))
        elif under(c, q):
            h.append(("UNDER-PROTECTED", q))
        elif under(q, c) and c.count("/") > 4:
            h.append(("PROTECTED-UNDER", q))
    return h


prot = [l.strip() for l in open(os.path.expanduser("~/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt")) if l.strip()]
if len(prot) != 36 or len(set(prot)) != 36:
    gate("the 36 file does not hold 36 distinct paths")
ban = [l.strip() for l in open(os.path.expanduser("~/cov2d-ops/readban-20261208.txt")) if l.strip() and not l.startswith("#")]
print("M", git("rev-parse", M).decode().strip(), "| active read-ban rows:", ban)
if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", M, "origin/main"]).returncode != 0:
    gate("M is not on origin/main")

# 1. shas
cb = show(DC + "/connect_c.sh"); c = cb.decode()
print("MODE", MODE, "| PW", PW, "| connect_c.sh", sha(cb))
if sha(cb) != CSHA:
    gate("connect sha256 != stated %s" % CSHA)
lb = show(DC + "/login_c.sh"); lg = lb.decode()
fb = show(DC + "/fetch_c.sh")
pins = dict(re.findall(r"^(SL_SHA|SF_SHA)=([0-9a-f]{64})$", c, re.M))
print("login_c.sh", sha(lb), "| fetch_c.sh", sha(fb), "| launcher pins", pins)
if pins.get("SL_SHA") != sha(lb) or pins.get("SF_SHA") != sha(fb):
    gate("launcher SL_SHA/SF_SHA != login_c/fetch_c at M")
if "HOST_L=saul.nersc.gov" not in c or 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE"' not in c:
    gate("launcher host or submit/smoke RCMD changed")
if 'LOCK=/Users/josephbailey/.cov2d/window.lock' not in c or '/usr/bin/grep -qx "token=$TOKEN" "$LOCK"' not in c:
    gate("launcher no longer checks its token line in ~/.cov2d/window.lock (rev 11 block)")
if len(re.findall(r'\bstep [a-z]+ "', c)) != 1 or len(re.findall(r'^step s "\$HOST_L" "\$RCMD" "\$SNAP" "\$WALL" \|\| exit \$\?$', c, re.M)) != 1:
    gate("launcher has != 1 step")
bound = re.search(r"cat > \"\$PW/bound.sha256\" <<'SUMS'\n(.*?)\nSUMS\n", lg, re.S)
rows = [l.split("  ", 1) for l in bound.group(1).splitlines()] if bound else []
print("bound.sha256 rows:", len(rows))
if not rows:
    gate("no bound.sha256 heredoc in login_c.sh")
for want, p in rows:
    try:
        got = sha(show(p))
    except subprocess.CalledProcessError:
        gate("bound file absent at M: %s" % p); continue
    if got != want:
        gate("bound %s is %s at M, not %s" % (p, got, want))
tables = re.search(r'^TABLES_%s="(.*)"$' % MODE.upper(), lg, re.M).group(1).split()
if not re.search(r"^HERE=%s$" % re.escape(D), lg, re.M) or not re.search(r"^HC=%s$" % re.escape(DC), lg, re.M):
    gate("login_c.sh HERE/HC != the pilot / pilot-c dirs")
case = re.search(r"^  %s\)\s+J=(\S+); PW=(\S+);" % MODE, lg, re.M)
if not case or case.group(1) != JN or case.group(2).replace("$P", P) != PW:
    gate("login_c.sh case %s does not set J=%s PW=%s: %s" % (MODE, JN, PW, case.groups() if case else None))
bpaths = {r[1] for r in rows}
for t in tables:
    p, dg = t.rsplit(":", 1)
    if p not in bpaths:
        gate("table %s is not a bound.sha256 row" % p)
    if sha(show(p)) != dg:
        gate("TABLES %s != %s" % (p, dg))
print("TABLES:", [t.rsplit("/", 1)[1] for t in tables])
for k, v in (("P", P), ("PYL", ENV + "/bin/python3")):
    if not re.search(r"(^|;\s*|\s)%s=%s($|;|\s)" % (k, re.escape(v)), lg, re.M):
        gate("login_c.sh does not set %s=%s" % (k, v))
if re.findall(r"\bhtar\b", re.sub(r"#.*", "", lg)):
    gate("login_c.sh calls htar")

# 2. the wrapper's fence = the 36
fe = show(FENCE)
fp = json.loads(fe)
print("FENCE", sha(fe), "| protected", len(fp.get("cov2d_protected_paths", [])))
if sha(fe) != FENCE_SHA:
    gate("FENCE sha256 != %s" % FENCE_SHA)
if sorted(fp.get("cov2d_protected_paths", [])) != sorted(prot):
    gate("FENCE cov2d_protected_paths != the 36")
for f in ("nd-unfolding/ensemble/ensemble_data.py", D + "/make_pilot_tables.py"):
    if ('FENCE_SHA = "%s"' % FENCE_SHA) not in show(f).decode():
        gate("%s does not pin FENCE_SHA %s" % (f, FENCE_SHA))

# 3. every path string in the tables, placeholders filled
tfiles = [t.rsplit(":", 1)[0] for t in tables]
print("tables of mode %s: %s" % (MODE, [t.rsplit("/", 1)[1] for t in tfiles]))
found = {}


def walk(o, k, f):
    if isinstance(o, dict):
        for kk, v in o.items():
            if isinstance(kk, str) and kk.startswith(("/", "{", "$")):
                found.setdefault(kk, set()).add("%s:%s{key}" % (f, k))
            walk(v, k + "." + str(kk), f)
    elif isinstance(o, list):
        for v in o:
            walk(v, k + "[]", f)
    elif isinstance(o, str):
        for s in [o] + ([o.split("=", 1)[1]] if o.startswith("--") and "=" in o else []):
            if s.startswith(("/", "{", "$")):
                found.setdefault(s, set()).add("%s:%s" % (f, k))


for f in tfiles:
    b = show(f)
    if TAPE_RE.search(b.decode()):
        gate("table %s names a .tape path component" % f)
    walk(json.loads(b), "", f.rsplit("/", 1)[1])
print("table files", len(tfiles), "| path strings", len(found))
paths = {}
for s, where in found.items():
    m = re.match(r"(\{[A-Z]+\}|\$[A-Z]+)", s)
    if m:
        if m.group(1) not in PH:
            gate("unknown placeholder %s in %s" % (s, sorted(where)[:2])); continue
        s2 = PH[m.group(1)] + s[len(m.group(1)):]
    else:
        s2 = s
    paths.setdefault(os.path.normpath(s2), set()).update(where)
cls = {}
for p, where in sorted(paths.items()):
    w = sorted(where)
    if under(p, PW):
        c = "PW"
    elif under(p, TAPE) or "/.tape" in p:
        c = "TAPE"; gate("path under .tape: %s %s" % (p, w[:2]))
    elif p == S:
        c = "S root"
        if not all(x.endswith("staging_root") for x in w):
            gate("bare staged root used outside staging_root: %s" % w[:3])
    elif any(under(p, r) for r in STAGED_OK):
        c = "staged " + next(r for r in STAGED_OK if under(p, r))[len(S) + 1:]
    elif p in LIVE:
        c = "live"
    elif p in RELOC_FROM:
        c = "reloc-from"
        if not all(re.search(r"(relocation\.json:|(pilot|smoke)-members\.json:\.attempts\[\]\.relocation)\.(bank|flux_universe_file)\{key\}$", x) for x in w):
            gate("relocation FROM-key used outside a relocation key: %s %s" % (p, w))
    elif p in HPSS:
        c = "hpss"
        if not all(x.endswith(".reference_tape.hpss_tar") for x in w):
            gate("HPSS path outside reference_tape.hpss_tar: %s" % w)
    else:
        c = "OTHER"; gate("unclassified path %s %s" % (p, w[:3]))
    cls[c] = cls.get(c, 0) + 1
    if c not in ("reloc-from",) and (rel(prot, p) and any(x[0] != "PROTECTED-UNDER" for x in rel(prot, p))):
        gate("path %s (%s) vs 36: %s" % (p, c, rel(prot, p)))
print("paths by class:", json.dumps(cls, sort_keys=True))
for p in sorted(RELOC_FROM):
    print("  reloc-from %s vs 36: %s" % (p, rel(prot, p) or "none"))
for p in sorted(LIVE):
    print("  live %s vs 36: %s" % (p, rel(prot, p) or "none"))

# 4. the relocation keys are never opened: ensemble_data.check_binding only string-compares them
ed = show("nd-unfolding/ensemble/ensemble_data.py").decode()
cbn = re.search(r"\ndef check_binding\(.*?\n(?=def )", ed, re.S)
uses = [l for l in ed.splitlines() if re.search(r"\brelocation\b", l)]
print("ensemble_data relocation lines:", len(uses))
if not cbn or re.search(r"open\(|stat\(|exists\(|Path\(|read_bytes|resolve\(", cbn.group(0)):
    gate("check_binding may touch a relocation path")
for l in uses:
    if re.search(r"open\(|stat\(|exists\(|resolve\(|check_paths\(", l) and "a.relocation" not in l:
        gate("relocation value touched: %s" % l.strip())

# 5. script literals vs the 36 and .tape
# rev 2026-12-10 (M 5b3316d5): every bound .py/.sh (node code is now run_pilot_c.py + sbatch_c.sh, wrapper modules
# changed), plus the three launcher scripts; no hand list of node files
SCRIPTS = [(DC, "connect_c.sh"), (DC, "login_c.sh"), (DC, "fetch_c.sh")] + sorted(
    {(os.path.dirname(r[1]), os.path.basename(r[1])) for r in rows if r[1].endswith((".py", ".sh"))})
print("scripts scanned:", len(SCRIPTS))
if len(SCRIPTS) < 20:
    gate("fewer than 20 scripts to scan: %d" % len(SCRIPTS))
lits = set()
# M 5b3316d5: exact (file, literal) and (file, line) pairs that name a protected path or CFS without reading it.
# ess_capture.SHARED holds evw5d's ESS defaults; the pilot never stages them: no scanned run-path file calls
# ess.stage/evw.run/evw.main (gated below), and every table read is PW/staged/live (section 3).
ALLOW_LIT = {("ess_capture.py", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"),
             ("ess_capture.py", "/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz")}
ALLOW_CFS = {("ess_capture.py", "any other read under /pscratch or /global/cfs outside --out-root. Writes: the re-made product (``--out/product``),"),
             ("ess_capture.py", 'PROTECTED = ("/pscratch", "/global/cfs")'),
             ("ensemble_data.py", "# /global/cfs) outside its allowed roots. The pilot deploys this wrapper, its producer clones and its staged inputs")}
STAGERS = re.compile(r"\bess\.stage\(|\bevw\.(run|main)\(|\bevw5d\.(run|main)\(|\bstage\(cfg\[")
for dd, n in SCRIPTS:
    t = show(dd + "/" + n if dd else n).decode()
    for m in re.finditer(r"/(?:pscratch|global|home)/[A-Za-z0-9_./{}$-]+", t):
        lits.add((n, m.group(0).rstrip("/.,")))
    th = [i + 1 for i, l in enumerate(t.splitlines()) if TAPE_RE.search(l) or ".tape" in l]
    if OLD_PW in t:
        gate("%s names the old smoke PW %s" % (n, OLD_PW))
    if n in ("login_c.sh", "fetch_c.sh", "sbatch_pilot.sh", "sbatch_c.sh", "pilot_refs.py", "check_input_roots.py") and th:
        gate("%s mentions .tape at lines %s" % (n, th))
    if n in ("run_pilot.py", "run_pilot_c.py") and TAPE in t:
        tl = [l for l in t.splitlines() if TAPE in l]
        if tl != ['TAPE = "%s"' % TAPE]:
            gate("%s .tape literal lines: %s" % (n, tl))
        use = [l.strip() for l in t.splitlines() if re.search(r"\bTAPE\b", l) and not l.startswith("TAPE =")]
        print("%s TAPE uses:" % n, use)
    cfsl = [l for l in t.splitlines() if "/global/cfs" in l and (n, l) not in ALLOW_CFS]
    if cfsl:
        gate("%s names /global/cfs: %s" % (n, cfsl[:2]))
    if n not in ("evw5d.py", "ess_capture.py") and STAGERS.search(t):
        gate("%s calls ess.stage/evw.run/evw.main (the SHARED allowance assumes no caller)" % n)
print("script path literals:")
for n, p in sorted(lits):
    q = p.split("$")[0].rstrip("/") if "$" in p else p
    h = rel(prot, q)
    print("  %-16s %s | %s" % (n, p, h or "none"))
    if h and (n, p) not in ALLOW_LIT:
        gate("script literal %s %s vs 36: %s" % (n, p, h))
    elif h:
        print("    ^ ALLOWED: an unexecuted ess_capture.SHARED default (no stager caller at M)")
    if under(q, TAPE) and n not in ("run_pilot.py", "run_pilot_c.py", "connect_c.sh"):
        gate("script literal under .tape: %s %s" % (n, p))
cl = [l for l in cb.decode().splitlines() if ".tape" in l]
ECHO_OK = '  echo "blinding: $nt bound table files and the login snapshot name no .tape path"'
cbad = [l for l in cl if not (l.startswith("#") or "{ echo \"REFUSED: blinding: " in l or l == ECHO_OK)]
print("connect_c.sh .tape lines: %d (comments, TAPE_RE, refusal messages only: %s)" % (len(cl), not cbad))
if cbad:
    gate("connect_c.sh .tape outside comments/TAPE_RE/refusals: %s" % cbad)

# 6. PW new and unrelated; ancestors of every derived path
print("PW vs 36:", rel(prot, PW) or "none")
if rel(prot, PW):
    gate("PW relates to a protected path")
allp = [p for p in paths if p.startswith("/pscratch") or p.startswith("/global")] + [PW]
anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in allp for i in range(1, len(p.strip("/").split("/")))})
for a in anc:
    h = [x for x in rel(prot, a) if x[0] != "PROTECTED-UNDER"]
    if h and not any(under(r, a) for r in RELOC_FROM):
        gate("ancestor %s vs 36: %s" % (a, h))

# 7. the union of cov2d_protected_paths at M
files = git("grep", "-l", "cov2d_protected_paths", M, "--", "*.json").decode().split()
union = set()


def uwalk(o):
    if isinstance(o, dict):
        for kk, v in o.items():
            if kk == "cov2d_protected_paths" and isinstance(v, list):
                union.update(x for x in v if isinstance(x, str))
            uwalk(v)
    elif isinstance(o, list):
        for v in o:
            uwalk(v)


for fn in files:
    try:
        uwalk(json.loads(git("show", fn)))
    except ValueError:
        gate("unparsed json in union: %s" % fn)
extra = sorted(union - set(prot))
print("union at M: %d entries / %d files; not in 36: %s" % (len(union), len(files), extra))
if [x for x in extra if not x.startswith("${")]:
    gate("union holds non-placeholder paths outside the 36: %s" % extra)

# 8. atime-named files at M holding a pilot token or a live-read path
ls = git("ls-tree", "-r", M).decode()
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
toks = [PW[len(P) + 1:], JN] + [p[len(P) + 1:] for p in LIVE]
hits = {}
for b, p in at:
    t = git("cat-file", "blob", b).decode("utf-8", "replace")
    for w in toks:
        if w in t:
            hits.setdefault(w, []).append(p)
# NAMED (cov2d atime ruling 2026-12-08): purge-exposure / run-receipt snapshots, not non-access evidence; neither
# live path is in the 36 or the union, so a pilot read only refreshes their purge clock.
AF = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/"
NAMED = {"s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz": sorted(AF + "fdbias-v2-20261130/amendA/a0n/" + x for x in (
             "cov-run-2/fetch/OUT-fetch/out/atime.json", "cov-run-2/submit/OUT-submit/atime.txt",
             "job-run-1/fetch/OUT-fetch/out/atime.json", "job-run-1/submit/OUT-submit/atime.txt")),
         "pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json": sorted(AF + "receipts-ref-g1/atime/" + x for x in (
             "atime_groups.txt", "stat-all-20261105T154245Z.txt"))}
print("atime-named files at M:", len(at))
for w in toks:
    print("  token %s: %d hits, named %s" % (w, len(hits.get(w, [])), sorted(hits.get(w, [])) == NAMED.get(w, [])))
if {w: sorted(v) for w, v in hits.items()} != NAMED:
    gate("atime-named token hits != NAMED: %s" % hits)

print("RESULT:", "CLEAR" if not gates else "STOP (%d gates)" % len(gates))
sys.exit(0 if not gates else 1)
