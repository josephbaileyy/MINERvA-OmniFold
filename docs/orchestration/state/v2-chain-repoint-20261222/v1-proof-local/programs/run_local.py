#!/usr/bin/env python3
"""Version 1's V_F chain through the unchanged driver, on this machine. argv: LAYOUT PROFILE SHA256 SCRATCH RUN_DIR [--replay V1RUN]
Two things around the driver, which stays byte for byte as merged:
- Machine: the driver stops unless the readouts it reproduces were made on this machine. Version 1's were made at NERSC, and
  that is what the profile says. So here only "runs_on" must be this machine, and the difference is printed.
- Paths: before a step starts, every absolute path in its command must lie in this proof's own folder. A path to an original
  stops the run.
--replay (the dry run): the programs that need the missing files are handed version 1's outputs; the others run for real."""
import importlib, json, os, shutil, sys, types
from pathlib import Path
lay, prof, want, scratch, out = sys.argv[1:6]
v1run = Path(sys.argv[7]) if sys.argv[6:7] == ["--replay"] else None
W = Path(lay).resolve().parent
REAL = ("fd_vf_addition", "fd_cpl_addition", "fd_deposit_candidate")
sys.path.insert(0, str(Path(lay) / "nd-unfolding"))
import fd_chain_profile as P
if Path("/pscratch").exists() or not all(Path(x).resolve().is_relative_to(W) for x in (prof, scratch, out)):
    raise SystemExit("STOP: this proof runs in its own folder, on a machine without /pscratch")


def machine(prof, command):
    m, here = prof["machine"][command], P.this_machine()
    if m["runs_on"] != here:
        raise P.Stop(f"runs_on is not this machine: {m['runs_on']} / {here}")
    print("[local proof] version 1 was made on", json.dumps(m["upstream_made_on"]), "and this run on", json.dumps(here), flush=True)


def strings(x):
    if isinstance(x, dict):
        x = [*x, *x.values()]
    if isinstance(x, list):
        for y in x:
            yield from strings(y)
    elif isinstance(x, str):
        yield x


now = {}
driver_steps, driver_install = P.steps, P.install


def steps(prof):
    inner = driver_steps(prof)

    def run(cmd, **kw):
        texts = [t for c in cmd[3:] for t in (strings(json.loads(c)) if c[:1] == "[" else [c])]
        bad = [t for t in texts if t.startswith("/") and not Path(os.path.realpath(t)).is_relative_to(W)]
        if bad:
            raise P.Stop(f"{now.get('name')}: a path outside this proof's folder: {bad[:3]}")
        if v1run is None or now["tool"] in REAL:
            return inner.run(cmd, **kw)
        for q in now["outputs"]:
            Path(q).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(v1run / Path(q).relative_to(Path(out).resolve()), q)
        return types.SimpleNamespace(returncode=0)
    return types.SimpleNamespace(run=run, TimeoutExpired=inner.TimeoutExpired)


def install(prof):
    s = driver_install(prof)
    M = importlib.import_module("fd_vf_addition")
    chain_run = M.Chain.run

    def noted(self, name, arm, tool, argv, outputs, *a, **k):
        now.update(name=f"{arm} {name}", tool=tool, outputs=outputs)
        return chain_run(self, name, arm, tool, argv, outputs, *a, **k)
    M.Chain.run = noted
    if v1run is not None:
        print("[local proof] DRY RUN: Stage G and the steps after it are handed version 1's outputs", flush=True)
        E = importlib.import_module("fd_gencmp_e")
        E.load_chdefs = lambda pred: json.loads((M.DEPLOY / M.CHDEFS_SPEC).read_bytes())
    return s


P.check_machine, P.steps, P.install = machine, steps, install
sys.exit(P.main(["run", "--profile", prof, "--profile-sha256", want, "vf-chain", "--", "--scratch", scratch,
                 "--run-e", scratch + "/gencmp-e-20261101/rerun1", "--run-dir", out]))
