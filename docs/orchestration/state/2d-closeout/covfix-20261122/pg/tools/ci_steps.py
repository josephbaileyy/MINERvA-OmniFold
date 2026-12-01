"""Run every step of .github/workflows/record-checks.yml locally, in the cwd's checkout (python3 ci_steps.py BASE).

The tune-generator lane's local CI replay (COVFIX PG). Run it from the repository root of a clean checkout.

Steps 1-2 (checkout, setup-python) are the runner's own; step 3 (the global git identity) is skipped, since this
machine's identity is set per command; step 4 is replaced by BASE; the pip install of pytest is skipped when the local
pytest is already the pinned version. A pinned pip install is skipped only when every `pkg==ver` it names is the
installed version. Every other `run:` block runs whole under bash -e, in order, in its `working-directory` and with its
step `env` over the job's; the last step (the clean-checkout check) runs with RUNNER_TEMP set. Fails closed: a step key
other than name/run/uses/with/env/working-directory/if, an `if:` other than `${{ !cancelled() }}`, or a step that is
neither run nor skipped by name, is a failure.
"""
from importlib import metadata
import os, re, subprocess, sys, tempfile, yaml

base = sys.argv[1]
w = yaml.safe_load(open(".github/workflows/record-checks.yml"))
(job,) = w["jobs"].values()
env = dict(os.environ, **{k: str(v) for k, v in (job.get("env") or {}).items()}, BASE=base,
           RUNNER_TEMP=tempfile.mkdtemp(prefix="ci-"))
pinned = subprocess.run([sys.executable, "-m", "pytest", "--version"], capture_output=True, text=True).stdout.strip()
ran = skipped = fail = 0
for i, s in enumerate(job["steps"], 1):
    name, run = s.get("name", ""), s.get("run")
    extra = set(s) - {"name", "run", "uses", "with", "env", "working-directory", "if"}
    if extra or s.get("if", "${{ !cancelled() }}") != "${{ !cancelled() }}":
        print(f"[{i:2d}] FAIL {name}: keys {sorted(extra)} or if {s.get('if')!r} not handled"); fail += 1; continue
    if run is None:
        print(f"[{i:2d}] SKIP uses: {s.get('uses')}"); skipped += 1; continue
    if name.startswith("Configure a git identity") or name == "Resolve the base":
        print(f"[{i:2d}] SKIP {name} (BASE={base})"); skipped += 1; continue
    if "pip install" in run:
        pins = re.findall(r'"([A-Za-z0-9_.-]+)==([\d.]+)"', run)
        def have(n):
            try:
                return metadata.version(n)
            except metadata.PackageNotFoundError:
                return None
        off = [(n, v, have(n)) for n, v in pins if have(n) != v]
        if pins and not off and run.count("==") == len(pins):
            print(f"[{i:2d}] SKIP {name}: local {', '.join(n + ' ' + v for n, v in pins)} are the pins"); skipped += 1
            continue
        print(f"[{i:2d}] FAIL {name}: pins {pins}, off {off}"); fail += 1; continue
    senv = dict(env, **{k: str(v) for k, v in (s.get("env") or {}).items()})
    cwd = s.get("working-directory") or "."
    r = subprocess.run(["bash", "-e", "-c", run], env=senv, cwd=cwd, capture_output=True, text=True)
    ran += 1
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print(f"[{i:2d}] {'ok  ' if r.returncode == 0 else 'FAIL'} rc={r.returncode} {name}")
    for ln in tail:
        print("        ", ln[:240])
    if r.returncode:
        fail += 1
        print("\n".join("     | " + x for x in (r.stdout + r.stderr).splitlines()[-40:]))
print(f"steps {len(job['steps'])} ran {ran} skipped {skipped} fail={fail}")
sys.exit(1 if fail else 0)
