#!/usr/bin/env python3
"""Check gen-spec-rehearsal.json against the COVFIX PG deploy commit, locally (no NERSC).

Usage (from anywhere inside the repo): python3 -I -B check_gen_spec.py
Takes covfix_pg.py, covfix_seal.py, pg_generate.sh and gen-spec-required.json from the deploy commit's git objects
(never the working tree) into a temporary directory, then:
  1. checks every value of the gen-spec against the deploy commit: command_sha256 is pg_generate.sh's sha256 there,
     env_set's PG_DEPLOY_PIN is the commit itself (and is first), tunes, env_keep, PATH, no TMPDIR/SCRATCH, the command
     path is the confirmed deploy path, and "required" equals gen-spec-required.json parsed;
  2. runs covfix_pg.load_spec (the deploy commit's) on the same bytes with only the command path pointed at the local
     copy of pg_generate.sh, which cannot be at its Perlmutter path here, in an environment with HOME, SLURM_JOB_ID and
     SLURM_CPUS_ON_NODE set;
  3. two controls that must refuse: a wrong --gen-spec-sha256 pin, and a missing env_keep name.
Prints one line per check and "ALL PASS" or "FAILED"; exits 0 iff every check passes.
"""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

DEPLOY = "e8e1e10d28fad478ba2393f579247551ab1333b1"
DEPLOY_DIR = "/pscratch/sd/j/josephrb/covfix-pg/deploy-" + DEPLOY[:12]
HERE = Path(__file__).resolve().parent
SPEC = HERE / "gen-spec-rehearsal.json"
FILES = {"covfix_pg.py": "2d-unfolding/covfix/covfix_pg.py",
         "covfix_seal.py": "2d-unfolding/covfix/covfix_seal.py",
         "pg_generate.sh": "3d-unfolding/genie/pg_generate.sh",
         "gen-spec-required.json": "docs/orchestration/state/2d-closeout/covfix-20261122/pg/gen-spec-required.json"}


def blob(rel: str) -> bytes:
    return subprocess.run(["git", "-C", str(HERE), "show", f"{DEPLOY}:{rel}"], check=True,
                          capture_output=True, stdin=subprocess.DEVNULL).stdout


def main() -> int:
    fails = 0

    def check(name: str, ok: bool) -> None:
        nonlocal fails
        print(("ok   " if ok else "FAIL ") + name)
        fails += not ok

    raw = SPEC.read_bytes()
    print(f"gen-spec sha256 {hashlib.sha256(raw).hexdigest()}")
    print(f"deploy commit   {DEPLOY}")
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        for name, rel in FILES.items():
            data = blob(rel)
            (t / name).write_bytes(data)
            print(f"from deploy     {hashlib.sha256(data).hexdigest()}  {rel}")
        spec = json.loads(raw)
        gen_sha = hashlib.sha256((t / "pg_generate.sh").read_bytes()).hexdigest()
        check("exactly the six keys", set(spec) == {"command", "command_sha256", "tunes", "env_keep", "env_set",
                                                     "required"})
        check("command is the confirmed deploy path, no extra arguments",
              spec["command"] == [DEPLOY_DIR + "/3d-unfolding/genie/pg_generate.sh"])
        check("command_sha256 is pg_generate.sh's at the deploy commit", spec["command_sha256"] == gen_sha)
        check("tunes are G21_11a_00_000, G18_02a_00_000", spec["tunes"] == ["G21_11a_00_000", "G18_02a_00_000"])
        check("env_keep is HOME, SLURM_JOB_ID, SLURM_CPUS_ON_NODE",
              spec["env_keep"] == ["HOME", "SLURM_JOB_ID", "SLURM_CPUS_ON_NODE"])
        check("env_set is PG_DEPLOY_PIN (first, = the deploy commit) and PATH=/usr/bin:/bin",
              list(spec["env_set"].items()) == [("PG_DEPLOY_PIN", DEPLOY), ("PATH", "/usr/bin:/bin")])
        check("neither list names TMPDIR or SCRATCH",
              not {"TMPDIR", "SCRATCH"} & (set(spec["env_keep"]) | set(spec["env_set"])))
        check("required equals gen-spec-required.json at the deploy commit",
              spec["required"] == json.loads((t / "gen-spec-required.json").read_bytes()))
        print(f"required        {len(spec['required'])} patterns, {sum(r['count'] for r in spec['required'])} files")

        local = json.dumps(dict(spec, command=[str(t / "pg_generate.sh")]), indent=1).encode() + b"\n"
        (t / "local-spec.json").write_bytes(local)
        pin = hashlib.sha256(local).hexdigest()
        env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent-home", "SLURM_JOB_ID": "1", "SLURM_CPUS_ON_NODE": "256"}
        probe = ("import sys; sys.path.insert(0, sys.argv[1]); import covfix_pg as pg\n"
                 "try:\n    pg.load_spec(pg.Path(sys.argv[2]), sys.argv[3]); print('ACCEPTED')\n"
                 "except Exception as e:\n    print('REFUSED: ' + str(e))\n")

        def load(pin_: str, env_: dict) -> str:
            r = subprocess.run([sys.executable, "-I", "-B", "-c", probe, td, str(t / "local-spec.json"), pin_],
                               env=env_, capture_output=True, text=True, stdin=subprocess.DEVNULL)
            return (r.stdout.strip() or r.stderr.strip()).splitlines()[-1]

        out = load(pin, env)
        print(f"load_spec       {out}")
        check("load_spec (the deploy commit's covfix_pg) accepts the gen-spec", out == "ACCEPTED")
        out = load("0" * 64, env)
        print(f"control 1       {out}")
        check("control: a wrong pin refuses", out == "REFUSED: the gen-spec's sha256 is not its pin")
        env2 = dict(env)
        del env2["SLURM_CPUS_ON_NODE"]
        out = load(pin, env2)
        print(f"control 2       {out}")
        check("control: a missing env_keep name refuses", out == "REFUSED: an env_keep variable is not set")
    print("ALL PASS" if not fails else "FAILED")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
