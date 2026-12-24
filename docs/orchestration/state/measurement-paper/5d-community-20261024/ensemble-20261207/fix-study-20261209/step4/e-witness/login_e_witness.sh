#!/bin/bash
# E, the node-class witness: its login script (tier3-design, 2026-12-15; README.md). connect_e_witness.sh sends it as its
# verified snapshot on stdin, `bash -s deploy|submit <M>` on a NERSC login node. Adapted from fs4-t0-fleet-20261214's
# login_t0.sh (its bound_ok, submit and none_queued are that file's code).
#   deploy  the M deploy D and the stage must not exist: clone at M, M on origin/main, the bound files at M, mkdir stage
#   submit  D at M and clean with its bound files; the stage a plain dir; W absent; the two reference deploys named in
#           D's pins.json at their pins and clean (the job's pre-step checks them again); no ew_witness job queued;
#           one sbatch of D's sbatch_e_witness.sh, Slurm's readback, scancel on a mismatch
# Each mode is its own GO and window; nothing chains. Any failed check prints "STOP: <why>" and exits nonzero; a pass
# ends "<MODE>-OK ...". The SUMS block below is GENERATED (make_ew_fleet.py): the bound files' bytes, checked against M
# by the launcher before it connects and against the deploy here, in both modes.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
MODE=${1:-}; M=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
D=/pscratch/sd/j/josephrb/e-witness-20261218-deploy
STAGE=/pscratch/sd/j/josephrb/e-witness-20261218-stage
W=/pscratch/sd/j/josephrb/e-witness-20261218
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
NPY=/usr/bin/python3
# --- end of the block
PKG=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "e-witness login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
case "$MODE" in deploy|submit) ;; *) stop 2 "unknown mode [$MODE]" ;; esac
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
T=$(mktemp -d "${TMPDIR:-/tmp}/ew.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
cat > "$T/bound.sha256" <<'SUMS'
15675b06d4e6b59944bbf0265cce22bdec4ef690fb6f134460b698a570993dff  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/e_witness.py
dcd7771b1f489dfe14994e5340cb24b71b44cf22b344c33a065fcd5fc8b662b4  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/pins.json
5b714f213309f7cb9424cbc82bbdced8c2f0ac747adb6d0302d965f7e6bd0be7  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/sbatch_e_witness.sh
6ed3cd5425553f40615705e8ebf3d98d1c728ccefdb0d5c1f73902cd84f4fda2  nd-unfolding/fs4_manifest.py
72237713f004d541b96aabc318ce1fe05e4363a697625940d1ffd970a1a731c6  nd-unfolding/fs4t1_manifest.py
SUMS
NB=$(awk 'END { print NR }' "$T/bound.sha256")
[ "$NB" -gt 0 ] || stop 9 "the bound list is empty"

bound_ok() {   # the deploy is at M, clean, and holds the bound files' bytes
  local h st ok n
  [ -d "$D" ] && [ ! -L "$D" ] || stop 9 "no deploy $D"
  h=$(git -C "$D" rev-parse HEAD) || stop 9 "git rev-parse in the deploy"
  [ "$h" = "$M" ] || stop 9 "the deploy is at $h, not M"
  st=$(git -C "$D" --no-optional-locks status --porcelain) || stop 9 "git status in the deploy"
  [ -z "$st" ] || stop 9 "the deploy is not clean: ${st:0:300}"
  ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) || stop 9 "the bound files differ: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$NB" ] || stop 9 "$n of $NB bound files OK"
  echo "bound: the $NB bound files in the deploy are their bytes at M"
}
refs_ok() {   # the two reference deploys D's pins.json names: each at its pin and clean (git, no index refresh)
  local out d pin h st n=0
  out=$("$NPY" -I -c 'import json, sys
p = json.load(open(sys.argv[1]))
for k in ("t0", "e1"):
    print(p[k]["deploy"], p[k]["pin"])' "$D/$PKG/pins.json") || stop 4 "cannot read the deploys from pins.json"
  while read -r d pin; do
    [[ $pin =~ ^[0-9a-f]{40}$ ]] && [[ $d == /* ]] || stop 4 "pins.json row [$d $pin] is malformed"
    [ -d "$d" ] && [ ! -L "$d" ] || stop 4 "no reference deploy $d"
    h=$(git -C "$d" -c core.fsmonitor=false rev-parse HEAD) || stop 4 "git rev-parse in $d"
    [ "$h" = "$pin" ] || stop 4 "the reference deploy $d is at $h, not its pin $pin"
    st=$(git -C "$d" -c core.fsmonitor=false --no-optional-locks status --porcelain) || stop 4 "git status in $d"
    [ -z "$st" ] || stop 4 "the reference deploy $d is not clean: ${st:0:300}"
    echo "reference deploy: $d at $pin, clean"
    n=$((n + 1))
  done <<< "$out"
  [ "$n" = 2 ] || stop 4 "pins.json names $n reference deploys, not 2"
}
submit() {   # submit <job name> <QOS ERE> <nodes> <TimeLimit> <sbatch args...>: one sbatch, Slurm's readback, scancel on a mismatch
  local jn=$1 qre=$2 nn=$3 tl=$4 out rc id rb q n t j i
  shift 4
  trap '' INT TERM HUP      # the sbatch and its readback are not split by a signal; timeout's -k 10 still ends us
  out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" sbatch "$@" 2>&1); rc=$?
  echo "$out"; echo "sbatch_rc=$rc"
  id=$(printf '%s\n' "$out" | sed -n 's/^Submitted batch job \([0-9][0-9]*\)$/\1/p')
  [ -n "$id" ] || stop 5 "no job id from sbatch (rc $rc)"
  [ "$(printf '%s\n' "$id" | awk 'END { print NR }')" = 1 ] || stop 5 "sbatch printed more than one job id"
  rb=$(scontrol show job "$id" | tr ' ' '\n' | grep -E '^(JobId|JobName|QOS|NumNodes|TimeLimit)=')
  echo "$rb"
  squeue -h -j "$id" -o '%i|%j|%T|%r|%S|%q|%l|%D'
  i=$(printf '%s\n' "$rb" | sed -n 's/^JobId=//p'); j=$(printf '%s\n' "$rb" | sed -n 's/^JobName=//p')
  q=$(printf '%s\n' "$rb" | sed -n 's/^QOS=//p'); n=$(printf '%s\n' "$rb" | sed -n 's/^NumNodes=//p')
  t=$(printf '%s\n' "$rb" | sed -n 's/^TimeLimit=//p')
  if [ "$rc" = 0 ] && [ "$i" = "$id" ] && [ "$j" = "$jn" ] && [[ $q =~ ^($qre)$ ]] && [[ $n =~ ^$nn(-$nn)?$ ]] && [ "$t" = "$tl" ]; then
    echo "SUBMITTED JobId=$id JobName=$jn QOS=$q NumNodes=$n TimeLimit=$t"
    return 0
  fi
  scancel "$id"; echo "scancel_rc=$?"
  stop 5 "Slurm's readback of $id is not $jn / $qre / $nn nodes / $tl (rc $rc): cancelled"
}
none_queued() {   # no ew_witness job of ours is pending or running
  local q
  q=$(squeue --me -h -o '%i %j' | awk '$2 == "ew_witness"') || stop 3 "squeue"
  [ -z "$q" ] || stop 3 "an ew_witness job is already queued: $q"
}

case "$MODE" in
deploy)
  for p in "$D" "$STAGE"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done
  git clone -q "$URL" "$D" || stop 3 "git clone"
  git -C "$D" -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"
  git -C "$D" merge-base --is-ancestor "$M" origin/main || stop 9 "M is not on origin/main"
  bound_ok
  mkdir -m 0755 "$STAGE" || stop 3 "mkdir $STAGE"
  echo "porcelain_ignored=$(git -C "$D" --no-optional-locks status --porcelain --ignored | awk 'END { print NR }')"
  echo "du: $(du -sh "$D" | cut -f1)"
  echo "DEPLOY-OK M=$M deploy=$D stage=$STAGE files=$NB" ;;
submit)
  bound_ok
  [ -d "$STAGE" ] && [ ! -L "$STAGE" ] || stop 3 "no stage $STAGE (deploy first)"
  [ ! -e "$W" ] && [ ! -L "$W" ] || stop 3 "$W exists (a fresh witness root only)"
  refs_ok
  none_queued
  # -q debug on the command line overrides the job script's `#SBATCH --qos=gpu_debug` (bound at 93b0d63f): Perlmutter takes a GPU
  # debug job as -C gpu -q debug and only READS IT BACK as gpu_debug; a request naming gpu_debug is refused ("does not match any
  # supported policy", the 2026-12-18 submit). As T0's login_t0.sh:310 does (DIR-RULING-EW-QOS-B-1218).
  submit ew_witness 'gpu_debug|gpu_debug_[a-z0-9]+' 1 00:30:00 -q debug "$D/$PKG/sbatch_e_witness.sh" "$D" "$M"
  echo "SUBMIT-OK M=$M" ;;
esac
echo "end=$(date -u +%FT%TZ)"
exit
}
