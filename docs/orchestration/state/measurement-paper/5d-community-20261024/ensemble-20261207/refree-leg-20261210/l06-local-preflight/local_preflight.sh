#!/bin/bash
# L06 (the director, 2026-12-11): run the refree login, and its preflight, locally on a NERSC-like environment.
#   local_preflight.sh <commit> <out file>
# Runs the login_refree.sh committed at <commit>. Real git clones this repo at <commit> and checks it out; the producer
# worktree is real; the real python (miniconda, -I) runs check_roots_refree.py, the PRODUCERS parse and
# run_refree.py --pass preflight. Only these differ from the real login:
#   - P is a local scratch tree, URL is this repo, and PYL is a stand-in that runs the real interpreter. For
#     run_refree.py, the stand-in runs a copy whose only change is SCRATCH = the local tree (the inputs are on NERSC);
#   - the site tools squeue, sacct, iris, lfs, sbatch, scontrol, scancel and hostname are fakes, as in
#     test_refree_leg.Login.
# The planted environment: PYTHONPATH=/opt/nersc/pymon (the first smoke's STOP), and BASH_ENV, a literal absolute file
# that exports PYTHONPATH=/opt/nersc/pymon again and records that it ran (the worst case for the login's clear).
# Expected: every gate that needs only committed files passes. The preflight then STOPs at the first attempt root
# under /pscratch, which is not in the local scratch tree. No sbatch runs.
set -u
C=${1:?commit}; OUTF=${2:?out file}
REPO=/Users/josephbailey/local-research/MINERvA-OmniFold
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/refree-leg-20261210
PY=/Users/josephbailey/miniconda3/bin/python3
[ ! -e "$OUTF" ] || { echo "refusing: $OUTF exists"; exit 2; }
H=$(git -C "$REPO" rev-parse --verify "$C^{commit}") || exit 2
TT=$(getconf DARWIN_USER_TEMP_DIR); TT=${TT%/}
L=$(mktemp -d "$TT/lpf.XXXXXX") || exit 2
trap 'rm -rf "$L"' EXIT
mkdir -p "$L/ps" "$L/bin"
git -C "$REPO" show "$H:$HC/login_refree.sh" > "$L/login.orig.sh" || exit 2
"$PY" -I - "$L/login.orig.sh" "$L/login.sh" "$L" "$REPO" <<'EOF' || exit 2
import sys
src, dst, L, repo = sys.argv[1:]
t = open(src).read()
for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={L}/ps\n"),
                 ("URL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"URL={repo}\n"),
                 ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n", f"PYL={L}/bin/localpy\n")):
    if t.count(old) != 1:
        sys.exit(f"refusing: {old!r} occurs {t.count(old)} times")
    t = t.replace(old, new)
open(dst, "w").write(t)
EOF
cat > "$L/bin/localpy" <<EOF
#!$PY -I
import os, sys
real, L = "$PY", "$L"
args = sys.argv[1:]
run = [i for i, a in enumerate(args) if a.endswith("/run_refree.py")]
if run:
    i = run[0]
    t = open(args[i]).read()
    old = 'SCRATCH = "/pscratch/sd/j/josephrb"\n'
    if t.count(old) != 1:
        sys.exit("localpy: refusing, SCRATCH occurs %d times" % t.count(old))
    copy = L + "/run_refree_local.py"
    open(copy, "w").write(t.replace(old, 'SCRATCH = "%s/ps"\n' % L))
    args[i] = copy
os.execv(real, [real] + args)
EOF
chmod +x "$L/bin/localpy"
fake() { printf '#!/bin/bash\n%s\n' "$2" > "$L/bin/$1"; chmod +x "$L/bin/$1"; }
fake squeue 'exit 0'
fake sacct 'exit 0'
fake iris 'echo "m3246_g x y 100 100000"'
fake lfs 'echo "/pscratch 1000 21474836480 32212254720 - 1 0 0 -"'
fake sbatch "echo \"sbatch \$*\" >> $L/sbatch.log; case \"\$*\" in *_main*) echo 101;; *) echo 102;; esac"
fake scontrol '[ "$1" = show ] && echo "JobId=$3 TimeLimit=00:30:00 JobState=PENDING"; exit 0'
fake scancel 'exit 0'
fake hostname 'echo local-login'
printf 'echo "BASH_ENV ran pid=$$" >> %s/bash_env.log\nexport PYTHONPATH=/opt/nersc/pymon\n' "$L" > "$L/lmod-init.sh"
{
  echo "# local_preflight.sh at commit $H, $(date -u +%FT%TZ), on $(uname -sr); bash $BASH_VERSION, $("$PY" -V)"
  echo "# login diff (the three local substitutions):"
  diff "$L/login.orig.sh" "$L/login.sh" | sed 's/^/#   /'
  echo "# planted: PYTHONPATH=/opt/nersc/pymon BASH_ENV=$L/lmod-init.sh (which exports PYTHONPATH=/opt/nersc/pymon)"
  echo "# ---- login stdout+stderr"
  env -i HOME="$HOME" PATH="$L/bin:/usr/bin:/bin:/usr/sbin:/sbin" PYTHONPATH=/opt/nersc/pymon BASH_ENV="$L/lmod-init.sh" \
    bash "$L/login.sh" "$H" smoke 2>&1
  rc=$?
  echo "# ---- login rc=$rc"
  echo "# BASH_ENV runs: $(wc -l < "$L/bash_env.log" 2>/dev/null | tr -d ' ')"
  echo "# sbatch calls: $(cat "$L/sbatch.log" 2>/dev/null | wc -l | tr -d ' ')"
  echo "# clone HEAD: $(git -C "$L/ps/ensemble-refree-smoke2-20261211/deploy/wrapper" rev-parse HEAD 2>&1)"
  # the job script's own gates, on the deploy the login just made: the committed sbatch_refree.sh, as the main pass.
  # Expected: the link guard, the git-metadata and config-key checks on this real clone, the producer checks, and
  # both PYTHONPATH clears pass. It then STOPs at its version check: NERSC's conda env is not on this machine.
  PW=$L/ps/ensemble-refree-smoke2-20261211
  echo 102 > "$PW/repeat.jobid"
  T=$(awk '/^TABLES_SMOKE=/' "$L/login.sh" | sed 's/^TABLES_SMOKE="//; s/"$//')
  echo "# ---- job script (main pass), tables $T"
  env -i HOME="$HOME" PATH="$L/bin:/usr/bin:/bin:/usr/sbin:/sbin" PYTHONPATH=/opt/nersc/pymon BASH_ENV="$L/lmod-init.sh" \
    SLURMD_NODENAME=nid000001 SLURM_JOB_ID=101 \
    bash "$PW/deploy/wrapper/$HC/sbatch_refree.sh" "$PW" "$H" main r1,r3 "$T" 2>&1
  echo "# ---- job rc=$?"
} > "$OUTF"
echo "wrote $OUTF"
