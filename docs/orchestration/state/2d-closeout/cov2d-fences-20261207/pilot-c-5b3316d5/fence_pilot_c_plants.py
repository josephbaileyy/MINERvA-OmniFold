"""Plant trials for fence_pilot_c.py (adapted from the 12-08 fence_pilot_plants.py): each plant changes ONE input as the
fence reads it and must trip its own gate. Baseline must be CLEAR.
Usage: fence_pilot_c_plants.py M CONNECT_SHA smoke|submit [--trial]
--trial removes ONLY the "M is on origin/main" gate (a draft-PR head); never used at M."""
import contextlib, io, json, os, re, sys

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fence_pilot_c.py")
SRC = open(F).read()
ANCHOR = "\n\ndef sha(b):"
assert SRC.count(ANCHOR) == 1
SRC = SRC.replace(ANCHOR, "\ngit = WRAP_GIT(git)" + ANCHOR)
M, CSHA, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
TRIAL = sys.argv[4:] == ["--trial"]
if TRIAL:
    G = '    gate("M is not on origin/main")'
    assert SRC.count(G) == 1
    SRC = SRC.replace(G, '    print("TRIAL: M-on-main gate skipped")')
E = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
D = E + "/pilot-20261208"
DC = E + "/pilot-c-20261209"
MT = "tables/%s-members.json" % ("smoke" if MODE == "smoke" else "pilot")
PWN = "ensemble-pilot-c-smoke-20261210" if MODE == "smoke" else "ensemble-pilot-c-20261209"
JN = "enspilotcs" if MODE == "smoke" else "enspilotc"
S = "/pscratch/sd/j/josephrb/ensemble-stage-20261208"
PROT_NPZ = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
BANK = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"
FENCEP = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json"
AT1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/atime_groups.txt"


def at(path, fn):
    return lambda p, b: fn(b.decode()).encode() if p == path else b


def jtab(name, fn):
    def f(t):
        d = json.loads(t); fn(d); return json.dumps(d, indent=1)
    # M 5b3316d5: "LR" = the LR table this mode reads (smoke: pilot-c's smoke-lr-members.json; submit: pilot's lr-members.json)
    if name == "LR":
        return at(DC + "/tables/smoke-lr-members.json" if MODE == "smoke" else D + "/tables/lr-members.json", f)
    return at((DC if name == "MT" else D) + "/" + (MT if name == "MT" else name), f)


def argv_add(x):
    def fn(d):
        d["attempts"][0]["cmd"].append(x)
    return fn


WANT = {'connect byte changed': 'connect sha256 != stated', 'login_c byte changed (SL_SHA)': 'launcher SL_SHA/SF_SHA', 'bound blob changed': 'pilot_refs.py is ', 'TABLES digest drift': 'TABLES ', 'login host changed': 'launcher host or submit/smoke RCMD changed', 'second step': 'launcher has != 1 step', 'FENCE drops a protected path': 'FENCE cov2d_protected_paths != the 36', 'ensemble_data FENCE_SHA changed': 'ensemble_data.py does not pin FENCE_SHA', 'table read under .tape': 'names a .tape path component', 'table --opt=value under .tape': 'path under .tape', 'table reads a protected original': 'vs 36', 'table unknown placeholder': 'unknown placeholder', 'relocation FROM-key as a read': 'relocation FROM-key used outside', 'HPSS path in a cmd': 'HPSS path outside', 'unclassified pscratch path': 'unclassified path /pscratch/sd/j/josephrb/elsewhere', 'staged root bare in a cmd': 'bare staged root', 'staged non-allowed subdir': 'unclassified path /pscratch/sd/j/josephrb/ensemble-stage-20261208/other', 'login_c mentions .tape': 'login_c.sh mentions .tape', 'login_c calls htar': 'login_c.sh calls htar', 'sbatch literal protected': 'script literal sbatch_pilot.sh', 'script names /global/cfs': 'names /global/cfs', 'run_pilot extra .tape literal': 'run_pilot.py .tape literal lines', 'connect .tape outside comment': 'connect_c.sh .tape outside', 'check_binding opens a relocation path': 'check_binding may touch a relocation path', 'PW changed onto a protected tree': 'does not set J=', 'lock check removed': 'no longer checks its token line', 'table not bound': 'is not a bound.sha256 row', 'check_input_roots literal protected': 'script literal check_input_roots.py', 'fetch_c literal protected': 'script literal fetch_c.sh', 'atime file gains an enspilot token': 'atime-named token hits != NAMED'}
PLANTS = [
    ("connect byte changed", at(DC + "/connect_c.sh", lambda t: t + "\n# x\n"), None),
    ("login_c byte changed (SL_SHA)", at(DC + "/login_c.sh", lambda t: t + "\n"), None),
    ("bound blob changed", at(D + "/pilot_refs.py", lambda t: t + "\n"), None),
    ("TABLES digest drift", at(DC + "/login_c.sh", lambda t: t.replace("cf2785c9955742e2", "cf2785c9955742e3")), None),
    ("login host changed", at(DC + "/connect_c.sh", lambda t: t.replace("HOST_L=saul.nersc.gov", "HOST_L=perlmutter.nersc.gov")), None),
    ("second step", at(DC + "/connect_c.sh", lambda t: t.replace('step s "$HOST_L"', 'step s "$HOST_L" x; step s "$HOST_L"', 1)), None),
    ("lock check removed", at(DC + "/connect_c.sh", lambda t: t.replace('/usr/bin/grep -qx "token=$TOKEN" "$LOCK"', 'true', 1)), None),
    ("table not bound", at(DC + "/login_c.sh", lambda t: t.replace(DC + "/" + MT + "  ", "x/" + MT + "  ", 1) if False else re.sub(r"^([0-9a-f]{64})  " + re.escape(DC + "/" + MT) + "$", r"\1  x/" + MT, t, count=1, flags=re.M)), None),
    ("FENCE drops a protected path", at(FENCEP, lambda t: t.replace(BANK, BANK + "-x", 1)), None),
    ("ensemble_data FENCE_SHA changed", at("nd-unfolding/ensemble/ensemble_data.py", lambda t: t.replace('FENCE_SHA = "f92d', 'FENCE_SHA = "e92d', 1)), None),
    ("table read under .tape", jtab("MT", argv_add(S + "/.tape/cov2d-stage5-20261207.tar")), None),
    ("table --opt=value under .tape", jtab("LR", argv_add("--x=" + S + "/.tape/f0b.tar")), None),
    ("table reads a protected original", jtab("MT", argv_add(PROT_NPZ)), None),
    ("table unknown placeholder", jtab("MT", argv_add("{EVIL}/x")), None),
    ("relocation FROM-key as a read", jtab("LR", lambda d: d["attempts"][0]["reads"].__setitem__(BANK, "0" * 64)), None),
    ("HPSS path in a cmd", jtab("LR", argv_add("/home/j/josephrb/mnv-at-risk-20261111/f0b.tar")), None),
    ("unclassified pscratch path", jtab("MT", argv_add("/pscratch/sd/j/josephrb/elsewhere/x.npz")), None),
    ("staged root bare in a cmd", jtab("MT", argv_add(S)), None),
    ("staged non-allowed subdir", jtab("MT", argv_add(S + "/other/x.npz")), None),
    ("login_c mentions .tape", at(DC + "/login_c.sh", lambda t: t.replace("J=%s;" % JN, "J=%s; : .tape;" % JN, 1)), None),
    ("login_c calls htar", at(DC + "/login_c.sh", lambda t: t.replace('main=$(sbatch', 'htar -tvf x\nmain=$(sbatch', 1)), None),
    ("check_input_roots literal protected", at(DC + "/check_input_roots.py", lambda t: t + '\nX = "%s"\n' % PROT_NPZ), None),
    ("fetch_c literal protected", at(DC + "/fetch_c.sh", lambda t: t + "\nls %s\n" % BANK), None),
    ("sbatch literal protected", at(D + "/sbatch_pilot.sh", lambda t: t + "\ncat %s\n" % PROT_NPZ), None),
    ("script names /global/cfs", at(D + "/pilot_refs.py", lambda t: t + "\n# /global/cfs/cdirs/m3246\n"), None),
    ("run_pilot extra .tape literal", at(D + "/run_pilot.py", lambda t: t + '\nX = "%s/.tape/f0b.tar"\n' % S), None),
    ("connect .tape outside comment", at(DC + "/connect_c.sh", lambda t: t.replace('step s "$HOST_L"', 'ls %s/.tape\nstep s "$HOST_L"' % S, 1)), None),
    ("check_binding opens a relocation path", at("nd-unfolding/ensemble/ensemble_data.py", lambda t: t.replace(
        "        if isinstance(saved_meta.get(field), str) and saved_meta[field] in paths:",
        "        [open(k) for k in paths]\n        if isinstance(saved_meta.get(field), str) and saved_meta[field] in paths:", 1)), None),
    ("PW changed onto a protected tree", at(DC + "/login_c.sh", lambda t: t.replace("PW=$P/" + PWN + ";", "PW=$P/MINERvA-OmniFold/nd-unfolding/x;", 1)), None),
    ("sbatch_c literal protected", at(DC + "/sbatch_c.sh", lambda t: t + "\ncat %s\n" % PROT_NPZ), None),
    ("run_pilot_c calls ess.stage", at(DC + "/run_pilot_c.py", lambda t: t + "\nX = ess.stage(cfg, d, 0, True)\n"), None),
    ("ensemble_data calls evw.run", at("nd-unfolding/ensemble/ensemble_data.py", lambda t: t + "\n_ = evw.run(a, cfg)\n"), None),
    ("ess_capture new protected literal", at("nd-unfolding/ess_e/ess_capture.py", lambda t: t + '\nX = "%s/x"\n' % BANK), None),
    ("wrapper names a new CFS line", at("nd-unfolding/ensemble/ens_capture.py", lambda t: t + "\n# /global/cfs/cdirs/m3246/x\n"), None),
    ("bound file names the old smoke PW", at(DC + "/run_pilot_c.py", lambda t: t + '\nX = "/pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261209"\n'), None),
    ("run_pilot_c extra .tape literal", at(DC + "/run_pilot_c.py", lambda t: t + '\nX = "%s/.tape/f0b.tar"\n' % S), None),
    ("atime file gains an enspilot token", at(AT1, lambda t: t + "\n%s_main\n" % JN), None),
]

WANT.update({"sbatch_c literal protected": "script literal sbatch_c.sh", "run_pilot_c calls ess.stage": "run_pilot_c.py calls ess.stage",
             "ensemble_data calls evw.run": "ensemble_data.py calls ess.stage", "ess_capture new protected literal": "script literal ess_capture.py",
             "wrapper names a new CFS line": "ens_capture.py names /global/cfs", "bound file names the old smoke PW": "names the old smoke PW",
             "run_pilot_c extra .tape literal": "run_pilot_c.py .tape literal lines"})


def run(mut):
    def WRAP_GIT(g):
        def w(*a):
            b = g(*a)
            if mut is None:
                return b
            if a[0] == "show" and ":" in a[1]:
                return mut(a[1].split(":", 1)[1], b)
            return b
        return w
    # atime files are read via cat-file blob <sha>: plant by path through ls-tree mapping
    ns = {"__name__": "__fence__", "WRAP_GIT": WRAP_GIT}
    old = sys.argv
    sys.argv = ["fence_pilot_c.py", M, CSHA, MODE]
    buf = io.StringIO()
    rc = None
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(SRC, F, "exec"), ns)
    except SystemExit as e:
        rc = e.code
    except Exception as e:
        rc = "EXC %s: %s" % (type(e).__name__, e)
    finally:
        sys.argv = old
    out = buf.getvalue()
    return rc, out


# the atime plant needs cat-file: rewrite SRC's cat-file read to go through show for that one path
SRC = SRC.replace('t = git("cat-file", "blob", b).decode("utf-8", "replace")',
                  't = (git("show", "%s:%s" % (M, p)) if p == "' + AT1 + '" else git("cat-file", "blob", b)).decode("utf-8", "replace")')
rc, out = run(None)
base_ok = rc == 0 and out.rstrip().endswith("RESULT: CLEAR")
print("baseline rc=%s %s" % (rc, "CLEAR" if base_ok else "NOT CLEAR"))
miss = 0 if base_ok else 1
for name, mut, _ in PLANTS:
    rc, out = run(mut)
    g = [l[6:] for l in out.splitlines() if l.startswith("GATE: ")]
    want = WANT[name]
    ok = rc == 1 and any(want in x for x in g)
    if not ok:
        miss += 1
    print("%-4s %-40s rc=%s gates=%d | %s" % ("OK" if ok else "MISS", name, rc, len(g), "want %r" % want))
print("plants: %d | misses+baseline failures: %d" % (len(PLANTS), miss))
print("RESULT:", "ALL PLANTS TRIPPED" if miss == 0 else "MISSES")
sys.exit(0 if miss == 0 else 1)
