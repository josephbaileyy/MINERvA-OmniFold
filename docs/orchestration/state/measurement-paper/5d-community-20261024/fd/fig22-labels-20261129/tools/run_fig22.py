#!/usr/bin/env python3
"""One arm of the modes figure (fd_g_fig_modes, the note's fig:fived16-modes), drawn as the V_F chain drew it.

usage: python3 -I run_fig22.py <worktree W> <scratch dir FR, must not exist>
       (figenv/rootmpl3108: numpy 1.26.4 and matplotlib 3.10.8, the V_F chain's renderer versions; python 3.11.18)

The V_F addition's phase-1 chain drew the installed file (889e175b) on NERSC through fd_gencmp_e.Chain.run: the BOOT
entry (fd_gencmp_e.BOOT, imported here from W, not copied) runs W's fd_g_figures.run() with explicit pins and the
gencmp-chdefs predictions. This does the same, locally:
  - pins: the six input digests the chain's figure step recorded (fd/receipts-vf/p1/run/run/chain.json, step "figures",
    arm E-vf-with), written out below; fd_g_figures refuses unless each input file has its pin;
  - predictions: fd/gencmp-e/rerun1/chain/pins/predictions-chdefs.json, committed (the chain wrote its own copy);
  - inputs: the committed V_F with-arm readouts and the H2 definition, the same digests;
  - argv: the chain's flags (data-over-prediction, separate GiBUU axis, the reported block
    "C_resp + C_PL5D + DeltaC_e", the gencmp-chdefs set), drawing the modes figure only, into FR/out.
Then W's fd_g_figures_check.py on FR/out and on the committed NERSC figure directory fd/with-vf/figures.
Writes only under FR. Exit 0 only if the tool and both checks exit 0.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

W, FR = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
if FR.exists():
    sys.exit(f"REFUSE: {FR} exists")
FD = W / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
ND = W / "nd-unfolding"
E, S = FD / "with-vf/readout/vf-with-E", FD / "with-vf/readout/vf-with-S"
INPUTS = {"g_readout": E / "fd_g_readout.json", "g_diag_readout": E / "fd_g_diag_readout.json",
          "g_followup_readout": E / "fd_g_followup_readout.json", "g_sens2_readout": E / "fd_g_sens2_readout.json",
          "f0b_readout": S / "fd_f0b_readout.json", "definition": ND / "pv-ladder/readouts/h2_definition.json"}
PINS = {"g_readout": "7034a08ec8f4d95f3b189d6faa3bd8a24ef3672f36dd04ccce513ff25272fdad",
        "g_diag_readout": "440fc379f95a4cc50a41eb114fa94394b3347b2a5179d0cd5d0e0187c7cdd632",
        "g_followup_readout": "030b15664f2ace0869e3ec159bbae9efacf86e109f3c03608f481716821fdfe9",
        "g_sens2_readout": "7a618892e92db79a7878f5e663ea3f666de315da1e8431fcad3983e6a34afaf5",
        "f0b_readout": "432243e15469bc4e120ab2bddd0ab37ae687764b76832d5d9fa6a7f28eaf90bc",
        "definition": "b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89"}
PREDS = FD / "gencmp-e/rerun1/chain/pins/predictions-chdefs.json"
NERSC_DIR = FD / "with-vf/figures"
FLAGS = ["--ratio-form", "data-over-prediction", "--gibuu-axis", "separate",
         "--reported-block-name", "C_resp + C_PL5D + DeltaC_e", "--prediction-set", "gencmp-chdefs"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


FR.mkdir(parents=True)
(FR / "home").mkdir()
log = open(FR / "run.txt", "w")


def say(s):
    print(s, flush=True)
    log.write(s + "\n")
    log.flush()


say(f"# run_fig22.py: W={W} HEAD={subprocess.run(['git', '-C', str(W), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()}")
for k, p in INPUTS.items():
    got = sha(p)
    say(f"  input {k}: {got[:16]} {'ok' if got == PINS[k] else 'DIFFERS from the chain pin ' + PINS[k][:16]}")
say(f"  predictions {PREDS.name}: {sha(PREDS)[:16]}")
for f in ("fd_g_figures.py", "fd_g_figures_check.py", "fd_gencmp_e.py"):
    say(f"  code {f}: {sha(ND / f)[:16]}")
(FR / "pins.json").write_text(json.dumps(PINS, indent=1) + "\n")
sys.path.insert(0, str(ND))
import fd_gencmp_e  # noqa: E402  (its BOOT string, as the chain runs every tool)

env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
env.update(HOME=str(FR / "home"), MPLCONFIGDIR=str(FR / "home"), OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
           PYTHONDONTWRITEBYTECODE="1")
argv = [x for k, p in INPUTS.items() for x in ("--" + k.replace("_", "-"), str(p))]
draw = argv + ["--figures", "modes", "--out-dir", str(FR / "out")] + FLAGS
cmd = [sys.executable, "-I", "-B", "-c", fd_gencmp_e.BOOT, str(ND), "fd_g_figures", str(FR / "pins.json"), str(PREDS),
       json.dumps(draw)]
r = subprocess.run(cmd, cwd=FR, env=env, capture_output=True, text=True)
(FR / "draw.out.txt").write_text(r.stdout)
(FR / "draw.err.txt").write_text(r.stderr)
say(f"draw rc={r.returncode}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-300:]}")
rc = r.returncode
for tag, d in (("this arm", FR / "out"), ("NERSC 889e175b", NERSC_DIR)):
    c = subprocess.run([sys.executable, "-I", "-B", str(ND / "fd_g_figures_check.py"), *argv, "--figures-dir", str(d),
                        "--prediction-set", "gencmp-chdefs"], cwd=FR, env=env, capture_output=True, text=True)
    (FR / f"check-{'arm' if d != NERSC_DIR else 'nersc'}.txt").write_text(c.stdout + c.stderr)
    tail = (c.stdout.strip().splitlines() or [c.stderr.strip()[-200:]])[-1]
    say(f"check ({tag}) rc={c.returncode}: {tail}")
    rc = rc or c.returncode
say(f"# done rc={rc}")
sys.exit(rc)
