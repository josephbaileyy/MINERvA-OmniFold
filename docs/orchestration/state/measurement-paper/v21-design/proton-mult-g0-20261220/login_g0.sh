#!/bin/bash
# G0 of the proton-multiplicity program: its login script (tier3-design, 2026-12-21; G0-DECLARATION-DRAFT.md section 5).
# connect_g0.sh sends it as its verified snapshot on stdin, `bash -s deploy|submit <M>`, on a NERSC login node.
# Adapted from step4/e-witness/login_e_witness.sh (its bound_ok, submit and none_queued are that file's code). There
# are no reference deploys here, so its refs_ok is gone.
#   deploy  the M deploy D and the stage must not exist: a sparse clone at M that holds only this package and the
#           playlist manifests (a full one is 57,805 files; scratch has no room for them), M on origin/main, at most
#           DMAX files and directories, .git included, the bound files at M, mkdir stage
#   submit  D at M and clean with its bound files; the stage a plain dir; W absent; no g0_proton job queued; mkdir W;
#           one `hsi -q "ls -l <dir>"` of the generator inputs' HPSS tar's directory into W/hsi-ls.txt (compute nodes
#           cannot reach HPSS: the job turns it into G0's H line); one sbatch of D's sbatch_g0.sh, Slurm's readback,
#           scancel on a mismatch
# Each mode is its own GO and window; nothing chains. Any failed check prints "STOP: <why>" and exits nonzero; a pass
# ends "<MODE>-OK ...". The SUMS block below is GENERATED (make_g0_fleet.py): the bound files' bytes, checked against M
# by the launcher before it connects and against the deploy here, in both modes.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
MODE=${1:-}; M=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
D=/pscratch/sd/j/josephrb/protonmult-g0-20261224-deploy
STAGE=/pscratch/sd/j/josephrb/protonmult-g0-20261224-stage
W=/pscratch/sd/j/josephrb/protonmult-g0-20261224
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
HSI=/usr/bin/hsi
DMAX=300
# --- end of the block
PKG=docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220
# the generator inputs' HPSS copy (read_g0.py HPSS_TAR): its directory is listed, as eavail139_a9_hpss.sh:156 did
HDIR=/home/j/josephrb/mnv-eav139-a9-hpss-20261206
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "g0 login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
case "$MODE" in deploy|submit) ;; *) stop 2 "unknown mode [$MODE]" ;; esac
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
T=$(mktemp -d "${TMPDIR:-/tmp}/g0.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
cat > "$T/bound.sha256" <<'SUMS'
459044eefe01a7fbde7d91892684025cd499364b3140452b15c152c42dbc2906  docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/g0_produce.py
5a06a8c9df0b97f3fc4ca384e19c4980cd4673ef3b1b34606e99df31268ba9bd  docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/generators.tsv
26bb915efdb6266f2978bcd3fcda1024c0048acfe23631cad81df76f6575784e  docs/orchestration/state/measurement-paper/v21-design/proton-mult-g0-20261220/sbatch_g0.sh
4100dca453de1beef0213a0feac1fe4faa77d769f2dd5f36f4e11c6cea4894f8  2d-unfolding/playlist_manifests/1A_MC.txt
b74d89654a4fc0400e100c3f6d30d6b87082e3fba0444b7f2dcfda8682488495  2d-unfolding/playlist_manifests/1A_Data.txt
89328d4fafe4d59818cbd0ea5c30427fe3221b800a057d100ed79866fb8a5bad  2d-unfolding/playlist_manifests/1B_MC.txt
91fa4a24774bfa800cd021dd712e61c777f600a7fa0c77ef1f54dad289764b1e  2d-unfolding/playlist_manifests/1B_Data.txt
efabcb1a5bb0db7cda0c40779fc4b50e7f0dfae8c7b0d7441886005f3b72ba60  2d-unfolding/playlist_manifests/1C_MC.txt
c9fb92bdd9e905e3ec67a85b5eb07e0e964116cb998887c50113ef59aab21464  2d-unfolding/playlist_manifests/1C_Data.txt
86b2fa7b30f483f1273d23ab36fa0b2f0c72eba0cbd9044af87b06b5c5d9ca77  2d-unfolding/playlist_manifests/1D_MC.txt
a79b49dc2964e303e2cfb578c0ac9840684b82469d3aff57fbd56950dfc8dbd8  2d-unfolding/playlist_manifests/1D_Data.txt
621336248107b238dab2b9ab6d540886afd729f2175e045a67e479422202d908  2d-unfolding/playlist_manifests/1E_MC.txt
ca171e580c1d4f10d21ef8fa0dc362415089bd52ce74bd72f06be14e96003422  2d-unfolding/playlist_manifests/1E_Data.txt
88bbe5135e14bd4437d65b3ee3c2be7ab0ad2b72b4afde1821ca456f0edbac10  2d-unfolding/playlist_manifests/1F_MC.txt
96520de6b8948ded10a8780f029e9a4beb3966a8becc0c71250ae21609735e0d  2d-unfolding/playlist_manifests/1F_Data.txt
d8e1b3751cdc72e9b515e3d911d1bf0966dc3172e12fb0b6463ed248d2498ffc  2d-unfolding/playlist_manifests/1G_MC.txt
1972d2cba379c0cbacbacad7dc0b50100baef466b31621a7812cc8a2b31b36c6  2d-unfolding/playlist_manifests/1G_Data.txt
0a9bc517601401bd097c5334deaf2e22f28ea8ba0352ba134ccb72155e4e9fb3  2d-unfolding/playlist_manifests/1L_MC.txt
e3d5b12da14d2b846bbe59727cf5a8a619442fab53af875bf506358ce2f4e96e  2d-unfolding/playlist_manifests/1L_Data.txt
81ac1c7a45f6d6a287c4f0318537555921f1e88efd8060388a410587e21d0083  2d-unfolding/playlist_manifests/1M_MC.txt
2fcf89d6d2046a52c5824eba4e55dcdf134f35236e1c85d32959bf2434849286  2d-unfolding/playlist_manifests/1M_Data.txt
c259ee39f17493e75b67fe618aa15fb67b93041ef05f7f2d4a538953ff27ce5c  2d-unfolding/playlist_manifests/1N_MC.txt
6d043afad8b3e699f58a8c930ce3f75b33b013c8758c3b8edb8f7de62eb9f006  2d-unfolding/playlist_manifests/1N_Data.txt
bab6e708decd89f01ee35a76cd4d374d22e4985a8a112df3b9685fc18845f646  2d-unfolding/playlist_manifests/1O_MC.txt
14c50cdffad134a842a67a50aa00799e2c8b1268fe85b9642e4338c2900f64c3  2d-unfolding/playlist_manifests/1O_Data.txt
da814d6bc23340a0126e3b3870f921dd76bb6fe3cd8264ce9e5dd20e7f8d218c  2d-unfolding/playlist_manifests/1P_MC.txt
227387cc36f85f45f6f9c8fc180b59c15601d5379604ba73242b01927600a331  2d-unfolding/playlist_manifests/1P_Data.txt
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
none_queued() {   # no g0_proton job of ours is pending or running
  local q
  q=$(squeue --me -h -o '%i %j' | awk '$2 == "g0_proton"') || stop 3 "squeue"
  [ -z "$q" ] || stop 3 "a g0_proton job is already queued: $q"
}

case "$MODE" in
deploy)
  for p in "$D" "$STAGE"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done
  git clone -q --no-checkout "$URL" "$D" || stop 3 "git clone"
  git -C "$D" sparse-checkout set --no-cone "/$PKG/" /2d-unfolding/playlist_manifests/ || stop 3 "git sparse-checkout"
  git -C "$D" -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"
  git -C "$D" merge-base --is-ancestor "$M" origin/main || stop 9 "M is not on origin/main"
  nd=$(find "$D" | awk 'END { print NR }')
  [ "$nd" -le "$DMAX" ] || stop 9 "the deploy holds $nd files and directories, more than $DMAX"
  echo "deploy_files=$nd (at most $DMAX)"
  bound_ok
  mkdir -m 0755 "$STAGE" || stop 3 "mkdir $STAGE"
  echo "porcelain_ignored=$(git -C "$D" --no-optional-locks status --porcelain --ignored | awk 'END { print NR }')"
  echo "du: $(du -sh "$D" | cut -f1)"
  echo "DEPLOY-OK M=$M deploy=$D stage=$STAGE files=$NB" ;;
submit)
  bound_ok
  [ -d "$STAGE" ] && [ ! -L "$STAGE" ] || stop 3 "no stage $STAGE (deploy first)"
  [ ! -e "$W" ] && [ ! -L "$W" ] || stop 3 "$W exists (a fresh G0 root only)"
  none_queued
  [ -x "$HSI" ] || stop 3 "no $HSI"
  mkdir -m 0755 "$W" || stop 3 "mkdir $W"
  # read-only: one listing of the tar's directory, bounded; the raw output and its rc go to the job (the H line)
  timeout -k 10 300 "$HSI" -q "ls -l $HDIR" > "$W/hsi-ls.txt" 2>&1
  echo "hsi_rc=$?" >> "$W/hsi-ls.txt"
  echo "hsi: $(tail -1 "$W/hsi-ls.txt") ($(awk 'END { print NR }' "$W/hsi-ls.txt") lines)"
  # -q debug on the command line overrides the job script's `#SBATCH --qos=gpu_debug`: Perlmutter takes a GPU debug job
  # as -C gpu -q debug and only READS IT BACK as gpu_debug (DIR-RULING-EW-QOS-B-1218; login_e_witness.sh, submit).
  submit g0_proton 'gpu_debug|gpu_debug_[a-z0-9]+' 1 00:30:00 -q debug "$D/$PKG/sbatch_g0.sh" "$D" "$M"
  echo "SUBMIT-OK M=$M" ;;
esac
echo "end=$(date -u +%FT%TZ)"
exit
}
