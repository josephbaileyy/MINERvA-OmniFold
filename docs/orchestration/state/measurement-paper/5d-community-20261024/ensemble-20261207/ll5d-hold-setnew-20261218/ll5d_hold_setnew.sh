#!/bin/bash
# ll5d_hold_setnew.sh: the remote half of the set-new hold/release one-off (ens-build, 2026-12-18; the director's GO to
# build, after the 18:19Z re-plan threshold tripped: set new starved at <=2 main elements RUNNING). Derived from
# ../ll5d-throttle-setnew-20261218/ll5d_throttle_setnew.sh. It is sent on stdin by connect_hold_setnew.sh (beside it,
# which pins this file's sha256) as
#   bash -s <JOB> <hold|release> <main|repeat>
# The launcher takes JOB only when the committed set-new submit OUT's SUBMITTED line names it as that ROLE's array.
# Why: while set new is starved in gpu_regular, the director may HOLD its pending elements so other lanes' small jobs
# take their turns (a held element opens nothing), then RELEASE them. Each verb is its own cov2d window and GO.
# What it does: reads every record of the array (`scontrol show job -o JOB`: the unsplit pending remainder, whose JobId
# IS the array id, AND every split-out task record). Every record must open with the scontrol -o layout below; all the
# script reads comes from that prefix, before any free-text field. Then ONE call names only the target tasks:
#   scontrol <hold|release> JOB_[<task specs>]
# hold targets the PENDING records with Priority>0, release the PENDING records with Priority=0 (held = Priority=0,
# Slurm's hold). It never names the bare array id: per scontrol(1), a hold on a RUNNING job sets its priority to 0, and
# the bare id reaches every element. No RUNNING or finished task is named. Nothing else: no cancel, requeue or update.
# Read-backs before, after and 30 s after: per-record JobState/held/Reason counts and `squeue -r` counts.
# Refusals (exit 2), before any scontrol call: a JOB that is not 8 or 9 digits, a verb other than hold or release, a
# ROLE other than main or repeat, a wrong argument count. STOP (exit 3) before the call, nothing changed, unless every
# record matches the layout, has ArrayJobId=JOB, JobName=ensll5d_new_<ROLE> and UserId=josephrb(...), and a task spec
# of digits, commas and dashes.
# Exit 0 only when the 30 s read-back parses the same way, holds at least one PENDING record, its squeue -r read-back
# succeeded with only this array's rows, and: hold: every PENDING record and every PENDING squeue row reads priority
# 0, and no RUNNING record reads Priority=0 that did not before; release: no PENDING record or row reads priority 0.
# Otherwise 3. A failed call is reported, then judged by the 30 s read-back.
set -u
[ "$#" -eq 3 ] || { echo "REFUSED: usage: bash -s <job id> <hold|release> <main|repeat>"; exit 2; }
JOB=$1; VERB=$2; ROLE=$3
[[ "$JOB" =~ ^[0-9]{8,9}$ ]] || { echo "REFUSED: job id $JOB is not 8 or 9 digits"; exit 2; }
case "$VERB" in hold|release) ;; *) echo "REFUSED: verb $VERB is not hold or release"; exit 2 ;; esac
case "$ROLE" in main|repeat) ;; *) echo "REFUSED: role $ROLE is not main or repeat"; exit 2 ;; esac
NAME=ensll5d_new_$ROLE
unset PYTHONPATH
echo "host $(hostname) user $(id -un) utc $(date -u +%FT%TZ) job $JOB verb $VERB role $ROLE name $NAME"

# The scontrol -o record layout (Slurm's field order: JobId, the array fields, JobName, UserId, GroupId, MCS_label,
# Priority, Nice, Account, QOS, JobState, Reason, then the rest). Groups: 1 JobId, 2 ArrayJobId, 3 task spec,
# 4 throttle suffix, 6 JobName, 7 user, 8 Priority, 9 JobState, 10 Reason.
LAYOUT='^JobId=([0-9]{8,9}) ArrayJobId=([0-9]{8,9}) ArrayTaskId=([0-9,-]+)(%[0-9]+)?( ArrayTaskThrottle=[0-9]+)? JobName=([^ ]+) UserId=([^ (]+)\([0-9]+\) GroupId=[^ ]+ MCS_label=[^ ]+ Priority=([0-9]+) Nice=[^ ]+ Account=[^ ]+ QOS=[^ ]+ JobState=([A-Z_]+) Reason=([^ ]+)( |$)'
TASKS='^[0-9]+(-[0-9]+)?(,[0-9]+(-[0-9]+)?)*$'

readback() {   # readback <label>: sets REC and the squeue counts; prints per-record and squeue -r counts
  local label=$1 rc q
  REC=$(scontrol show job -o "$JOB" 2>&1); rc=$?
  echo "== $label: scontrol show job -o $JOB rc=$rc lines=$(printf '%s\n' "$REC" | grep -c .)"
  [ "$rc" -eq 0 ] || { printf '%s\n' "$REC" | head -5; return 3; }
  echo "-- records (count JobState held=Priority-is-0 Reason):"
  printf '%s\n' "$REC" | grep . | sed -E 's/^.* Priority=([0-9]+) .* JobState=([A-Z_]+) Reason=([^ ]+).*$/\2 \1 \3/' \
    | while read -r s p w; do echo "$s held=$([ "$p" = 0 ] && echo yes || echo no) $w"; done | sort | uniq -c
  q=$(squeue --me -r -j "$JOB" -h -o '%i|%T|%r|%Q' 2>&1); QRC=$?
  QROWS=$(printf '%s\n' "$q" | grep -c '|')
  QBAD=$(printf '%s\n' "$q" | grep '|' | grep -cvE "^${JOB}(_[0-9]+)?\|")
  QPEND_NZ=$(printf '%s\n' "$q" | awk -F'|' '$2 == "PENDING" && $4 != "0"' | grep -c .)
  QPEND_Z=$(printf '%s\n' "$q" | awk -F'|' '$2 == "PENDING" && $4 == "0"' | grep -c .)
  echo "-- squeue --me -r -j $JOB rc=$QRC rows=$QROWS other-job rows=$QBAD; per STATE|REASON|priority-is-0:"
  printf '%s\n' "$q" | grep '|' | awk -F'|' '{print $2 "|" $3 "|" ($4 == "0" ? "yes" : "no")}' | sort | uniq -c
  return 0
}

parse() {   # parse <label>: every record of REC must match LAYOUT, be in JOB's array and be ours; sets the P_ arrays
  local r n=0 id aj spec name user
  P_TASK=(); P_PRIO=(); P_STATE=()
  while IFS= read -r r; do
    [ -n "$r" ] || continue
    n=$((n + 1))
    [[ "$r" =~ $LAYOUT ]] || { echo "STOP: $1: record $n does not open with the scontrol -o layout this script reads"; return 3; }
    id=${BASH_REMATCH[1]}; aj=${BASH_REMATCH[2]}; spec=${BASH_REMATCH[3]}; name=${BASH_REMATCH[6]}; user=${BASH_REMATCH[7]}
    P_PRIO+=("${BASH_REMATCH[8]}"); P_STATE+=("${BASH_REMATCH[9]}"); P_TASK+=("$spec")
    [ "$aj" = "$JOB" ] || { echo "STOP: $1: record $n (JobId=$id) is in array $aj, not $JOB"; return 3; }
    [ "$name" = "$NAME" ] && [ "$user" = josephrb ] \
      || { echo "STOP: $1: record $n (JobId=$id) is JobName=$name UserId=$user, not $NAME josephrb"; return 3; }
    [[ "$spec" =~ $TASKS ]] || { echo "STOP: $1: record $n (JobId=$id) has task spec [$spec]"; return 3; }
  done < <(printf '%s\n' "$REC")
  NREC=$n
  [ "$n" -ge 1 ] || { echo "STOP: $1: no record of job $JOB"; return 3; }
  return 0
}

count() {   # count: NPEND (PENDING records), NHELD (of those, Priority=0), RZERO (RUNNING records at Priority=0)
  local i
  NPEND=0; NHELD=0; RZERO=0
  for i in "${!P_STATE[@]}"; do
    if [ "${P_STATE[$i]}" = PENDING ]; then
      NPEND=$((NPEND + 1)); [ "${P_PRIO[$i]}" = 0 ] && NHELD=$((NHELD + 1))
    elif [ "${P_STATE[$i]}" = RUNNING ] && [ "${P_PRIO[$i]}" = 0 ]; then
      RZERO=$((RZERO + 1))
    fi
  done
}

readback before || { echo "STOP: cannot read job $JOB before the $VERB; nothing changed"; exit 3; }
parse before || { echo "nothing changed"; exit 3; }
echo "owner check: $NREC of $NREC records are $NAME, user josephrb, array $JOB"
count; RZERO0=$RZERO

# the target tasks: PENDING records only; hold takes Priority>0, release takes Priority=0
specs=()
for i in "${!P_STATE[@]}"; do
  [ "${P_STATE[$i]}" = PENDING ] || continue
  if [ "$VERB" = hold ] && [ "${P_PRIO[$i]}" != 0 ]; then specs+=("${P_TASK[$i]}"); fi
  if [ "$VERB" = release ] && [ "${P_PRIO[$i]}" = 0 ]; then specs+=("${P_TASK[$i]}"); fi
done
SEL=""
[ "${#specs[@]}" -eq 0 ] || SEL="${JOB}_[$(IFS=,; printf '%s' "${specs[*]}")]"

nfail=0
if [ -n "$SEL" ]; then
  echo "== $VERB: ONE call: scontrol $VERB $SEL"
  scontrol "$VERB" "$SEL"; c=$?
  [ "$c" -eq 0 ] || { nfail=1; echo "$VERB rc=$c"; }
else
  echo "== $VERB: no PENDING record to $VERB; no call"
fi
echo "== $VERB done at $(date -u +%FT%TZ), $nfail call(s) nonzero"

readback after || echo "WARN: cannot read job $JOB right after the $VERB; the 30 s read-back decides"
sleep 30
readback "after+30s" || { echo "STOP: cannot read job $JOB 30 s after the $VERB ($nfail call(s) nonzero)"; exit 3; }
parse "after+30s" || { echo "($nfail call(s) nonzero)"; exit 3; }
[ "$QRC" -eq 0 ] && [ "$QROWS" -ge 1 ] && [ "$QBAD" -eq 0 ] \
  || { echo "STOP: the squeue -r read-back 30 s after: rc=$QRC rows=$QROWS other-job rows=$QBAD"; exit 3; }
count
echo "after+30s: $NREC record(s), $NPEND PENDING, $NHELD held; RUNNING at Priority=0: $RZERO (before $RZERO0); squeue PENDING rows priority>0: $QPEND_NZ, priority 0: $QPEND_Z"
[ "$NPEND" -ge 1 ] || { echo "STOP: no PENDING record 30 s after the $VERB"; exit 3; }
if [ "$VERB" = hold ]; then
  [ "$RZERO" -le "$RZERO0" ] || { echo "STOP: $((RZERO - RZERO0)) RUNNING record(s) read Priority=0 after the hold (it reached a started task)"; exit 3; }
  [ "$NHELD" -eq "$NPEND" ] && [ "$QPEND_NZ" -eq 0 ] \
    || { echo "STOP: $((NPEND - NHELD)) PENDING record(s) and $QPEND_NZ squeue row(s) are not held 30 s after the hold"; exit 3; }
  echo "HELD: JobId=$JOB role $ROLE: $NPEND PENDING record(s) held ($nfail call(s) nonzero)"
else
  [ "$NHELD" -eq 0 ] && [ "$QPEND_Z" -eq 0 ] \
    || { echo "STOP: $NHELD PENDING record(s) and $QPEND_Z squeue row(s) are still held 30 s after the release"; exit 3; }
  echo "RELEASED: JobId=$JOB role $ROLE: $NPEND PENDING record(s), none held ($nfail call(s) nonzero)"
fi
exit 0
