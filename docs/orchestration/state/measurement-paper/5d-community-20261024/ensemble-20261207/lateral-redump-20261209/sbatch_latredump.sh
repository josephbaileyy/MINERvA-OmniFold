#!/bin/bash
# The §8 lateral re-dump's job script. Submitted three times by latredump_login.sh:
#   dump   on one CPU node (m3246): the ten endpoint dumps, four lanes;
#   main   on one GPU node (m3246_g): the ten tables and re-unfolds under the data wrapper, four lanes;
#   repeat on ANOTHER GPU node: the ten re-unfolds again, for C-REPEAT.
#   sbatch ... sbatch_latredump.sh <PW> <M> <dump|main|repeat> <table spec>
# It checks the deploy (the wrapper clone at M and the producer worktree at its commit, porcelain 0, the bound
# blobs), activates the analysis environment, then hands over to run_latredump.py. The main pass reads the repeat
# job's id from <PW>/repeat.jobid and excludes its own node from that job (scontrol update ExcNodeList, read back
# and expanded): if either fails, the repeat job is CANCELLED (STOP-REPEAT) and the main pass goes on; run_latredump.py
# refuses a repeat on the main node all the same. Writes only under <PW>. Not under set -u (the
# environment's setup scripts are not -u clean).
PW=$1; M=$2; PASS=$3; TSPEC=$4
DD=$PW/deploy; W=$DD/wrapper
RUN=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/run_latredump.py
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID pass=$PASS start=$(date -u +%FT%TZ)"
[ "$#" -eq 4 ] || stop "usage: <PW> <M> <dump|main|repeat> <table spec>"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
case "$PASS" in dump|main|repeat) ;; *) stop "pass must be dump, main or repeat" ;; esac
[[ ${TSPEC##*:} =~ ^[0-9a-f]{64}$ ]] || stop "the table spec carries no sha256"
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
n=0
for d in "$DD"/producer-*; do
  [ -d "$d" ] || continue
  c=${d##*/producer-}; h=$(git -C "$d" rev-parse HEAD) || stop "git rev-parse $c"; st=$(git -C "$d" status --porcelain) || stop "git status $c"
  echo "producer $c head=$h porcelain=[$st]"
  [ "$h" = "$c" ] && [ -z "$st" ] || stop "producer $c is not clean at its commit"
  PROD=$d; n=$((n + 1))
done
[ "$n" -eq 1 ] || stop "expected exactly one producer worktree, found $n"
if [ "$PASS" = main ]; then
  REPEAT=$(cat "$PW/repeat.jobid" 2>/dev/null)
  if [[ $REPEAT =~ ^[0-9]+$ ]]; then
    exc=
    if scontrol update JobId="$REPEAT" ExcNodeList="$SLURMD_NODENAME"; then
      if js=$(scontrol show job "$REPEAT"); then          # a failed read-back's output is never trusted (delta read)
        exc=$(printf '%s\n' "$js" | grep -oE 'ExcNodeList=[^ ]*')
        echo "repeat $REPEAT $exc"
        exc=$(scontrol show hostnames "${exc#ExcNodeList=}" 2>/dev/null) || exc=
      fi
    fi
    if [ -z "$SLURMD_NODENAME" ] || ! printf '%s\n' "$exc" | grep -qxF "$SLURMD_NODENAME"; then
      echo "STOP-REPEAT $SLURMD_NODENAME is not excluded from the repeat job $REPEAT: cancelling it (#1898 read 1)"
      if scancel "$REPEAT"; then echo "cancelled $REPEAT"; else stop "CANCEL FAILED rc=$? for $REPEAT: it could run on this node"; fi
    fi
  else
    stop "no repeat job id in $PW/repeat.jobid"
  fi
fi
source "$W/setup_salloc_env.sh" > "$PW/logs/env-$PASS.log" 2>&1
case "$(python3 -V 2>&1)" in *3.11*) ;; *) stop "environment did not activate ($(python3 -V 2>&1))" ;; esac
# No thread variables are set, as in the pilot's, pilot-r2's and gpu-timing's job scripts (C-BIND is bitwise).
export PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
if [ "$PASS" = dump ]; then
  python3 -c 'import ROOT' > /dev/null 2>&1 || stop "pyroot does not import (the dumper needs it)"
  echo "pyroot ok"
fi
T=$W/${TSPEC%:*}:${TSPEC##*:}
case "$PASS" in
  dump)   python3 -I -B "$W/$RUN" --pass dump --wrapper "$W" --producer "$PROD" --table "$T" --root "$PW/dump" ;;
  main)   python3 -I -B "$W/$RUN" --pass main --wrapper "$W" --producer "$PROD" --table "$T" --dumps "$PW/dump" \
            --root "$PW/main" ;;
  repeat) python3 -I -B "$W/$RUN" --pass repeat --wrapper "$W" --producer "$PROD" --table "$T" --dumps "$PW/dump" \
            --main-root "$PW/main" --root "$PW/repeat" ;;
esac
rc=$?
echo "run_latredump rc=$rc"
if [ -d "$PW/$PASS" ]; then
  find "$PW/$PASS" -type f ! -name '*.npz' -print0 | sort -z | xargs -0 -r sha256sum
  find "$PW/$PASS" -type f -name '*.npz' -print0 | sort -z | xargs -0 -r sha256sum
fi
echo "end=$(date -u +%FT%TZ)"
exit $rc
