"""mutfast.py <runner> <log> <names...>: the committed mutant runner's own main(), with run_tests replaced so that
 1. a mutant's suites run one at a time, quickest first, and stop at the first suite with a NEW failure (a survivor still
    runs every suite of its selection, so SURVIVED means the same as before);
 2. only the selections the named mutants and the controls use are baselined (copy and live tree, as before);
 3. a suite may take 3600 s, not 900. A timeout, or a suite that never reaches its "Ran N tests" line (an import error), is
    NEVER a kill (the director, 2026-12-22): the later suites still run, and if none has a new failure the mutant is
    UNDECIDED and the run ends rc 4 naming it. The runner itself prints KILLED for these two: read the last line here.
One JSON line per call goes to <log>: the mutant, each suite's seconds and new failures."""
import hashlib, importlib.util, json, subprocess, sys, time
from pathlib import Path
runner, log, names = sys.argv[1], Path(sys.argv[2]), sys.argv[3:]
spec = importlib.util.spec_from_file_location("mutants_arrays_a", runner)
m = importlib.util.module_from_spec(spec); sys.modules["mutants_arrays_a"] = m; spec.loader.exec_module(m)
ALL = {**m.CONTROLS, **m.MUTANTS, **m.SCRIPT_MUTANTS}
assert not set(names) - set(ALL), sorted(set(names) - set(ALL))
order = [k for k in ALL if k in names or k in m.CONTROLS]
used = {ALL[k][2] for k in order}
for d in (m.SCRIPT_CLASSES, m.FILE_TESTS):          # a file not mutated here needs no baseline; no used file is dropped
    for f in [f for f in d if f not in used]:
        del d[f]
real, real_run = m.run_tests, subprocess.run
def run(*a, **k):
    if k.get("timeout") == 900:
        k["timeout"] = 3600
    return real_run(*a, **k)
subprocess.run = run
base, secs, first, undecided, calls = {}, {}, {}, [], [0]
put = lambda d: log.open("a").write(json.dumps(d) + "\n")
def digests(pkg):
    return {str(p.relative_to(pkg)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(pkg.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts}
def run_tests(pkg, tests=None):
    d = digests(pkg); f0 = first.setdefault(str(pkg), d); changed = sorted(k for k in {*d, *f0} if d.get(k) != f0.get(k))
    suites = [t if isinstance(t, list) else [t] for t in (tests or m.TESTS)]
    name = None
    if changed:
        name = order[calls[0]]; calls[0] += 1
        assert changed == [ALL[name][2]], (name, changed)
        suites.sort(key=lambda t: secs[" ".join(t)])
    fails, ran, out, rows = set(), True, "", []
    for t in suites:
        key, t0 = " ".join(t), time.time()
        try:
            f, r, o = real(pkg, [t])
        except subprocess.TimeoutExpired:
            rows.append([key, "TIMEOUT"]); ran = False
            continue
        s = time.time() - t0
        fails |= f; ran &= r; out += o
        if not changed:
            base.setdefault(key, set()).update(f); secs[key] = min(secs.get(key, s), s)
        rows.append([key, round(s, 1), len(f), sorted(f - base[key])[:4], r])
        if changed and r and f - base[key]:
            break
    else:
        if changed and not ran:
            undecided.append(name)
    put({"mutant": name, "tree": "copy" if "arraysa-mut-" in str(pkg) else "live", "changed": changed, "suites": rows})
    if not changed and not ran:
        sys.exit(f"baseline did not run: {rows}")
    return fails, ran, out
m.run_tests = run_tests
h = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
put({"runner_sha256": h(runner), "mutfast_sha256": h(__file__), "order": order})
rc = m.main(names)
print(f"mutfast: {calls[0]} of {len(order)} mutant calls (an INVALID pattern makes none); UNDECIDED {undecided or 'none'}")
sys.exit(4 if undecided else rc)
