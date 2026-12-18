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
# IS the array id, AND every split-out task record). Every record must name each field it is read for exactly once and
# open with the scontrol -o layout below; all the script reads comes from that prefix. Then ONE call names only the
# target tasks:
#   scontrol <hold|release> JOB_[<task specs>]
# hold targets the PENDING records with Priority>0, release the PENDING records with Priority=0 (held = Priority=0,
# Slurm's hold). It never names the bare array id: per scontrol(1), a hold on a RUNNING job sets its priority to 0, and
# the bare id reaches every element. No RUNNING or finished task is named. Nothing else: no cancel, requeue or update.
# Read-backs before, after and 30 s after: per-record JobState/held/Reason counts from the parsed fields, `squeue -r` of
# this array, and `squeue --me` of our other jobs (their count at priority 0 must not change).
# Refusals (exit 2), before any scontrol call: a JOB that is not 8 or 9 digits, a verb other than hold or release, a
# ROLE other than main or repeat, a wrong argument count. STOP (exit 3) before the call, nothing changed, unless every
# record passes parse() (layout, field counts, ArrayJobId=JOB, JobName=ensll5d_new_<ROLE>, UserId=josephrb, task spec)
# and the squeue --me read succeeds.
# Exit 0 only when the 30 s read-back: parses the same way with at least one PENDING record; its squeue -r rows are all
# well-formed rows of this array and count exactly the PENDING tasks scontrol shows; our other jobs' count at priority 0
# is unchanged; and, hold: every PENDING record and row reads priority 0 and no non-PENDING record reads Priority=0
# that did not before; release: no PENDING record or row reads priority 0. Otherwise 3. A failed call is reported,
# then judged by the 30 s read-back.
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
FIELDS="JobId ArrayJobId ArrayTaskId JobName UserId GroupId Priority JobState Reason"   # each exactly once per record
ROW="^${JOB}(_[0-9]+)?\|[A-Z_]+\|[^|]*\|[0-9]+\$"                                     # one squeue -r row of JOB

readback() {   # readback <label>: REC/SRC from scontrol; the squeue -r counts of JOB; our other jobs at priority 0
  local q o
  REC=$(scontrol show job -o "$JOB" 2>&1); SRC=$?
  echo "== $1: scontrol show job -o $JOB rc=$SRC lines=$(printf '%s\n' "$REC" | grep -c .)"
  [ "$SRC" -eq 0 ] || printf '%s\n' "$REC" | head -5
  q=$(squeue --me -r -j "$JOB" -h -o '%i|%T|%r|%Q' 2>&1); QRC=$?
  QBAD=$(printf '%s\n' "$q" | grep . | grep -cvE "$ROW")
  QPEND=$(printf '%s\n' "$q" | grep -E "$ROW" | awk -F'|' '$2 == "PENDING"' | grep -c .)
  QPEND_Z=$(printf '%s\n' "$q" | grep -E "$ROW" | awk -F'|' '$2 == "PENDING" && $4 == "0"' | grep -c .)
  QPEND_NZ=$(printf '%s\n' "$q" | grep -E "$ROW" | awk -F'|' '$2 == "PENDING" && $4 != "0"' | grep -c .)
  echo "-- squeue --me -r -j $JOB rc=$QRC rows=$(printf '%s\n' "$q" | grep -cE "$ROW") malformed-or-other rows=$QBAD; per STATE|REASON|priority-is-0:"
  printf '%s\n' "$q" | grep -E "$ROW" | awk -F'|' '{print $2 "|" $3 "|" ($4 == "0" ? "yes" : "no")}' | sort | uniq -c
  o=$(squeue --me -h -o '%i|%T|%Q' 2>&1); ORC=$?
  OTHER0=$(printf '%s\n' "$o" | awk -F'|' -v j="$JOB" 'NF == 3 && $1 !~ ("^" j "(_|$)") && $2 == "PENDING" && $3 == "0"' | grep -c .)
  echo "-- squeue --me (our other jobs) rc=$ORC: PENDING at priority 0: $OTHER0"
}

parse() {   # parse <label> <STOP|WARN>: every record of REC passes, else a message and 3; sets the P_ arrays and NREC
  local r n=0 f k t id aj spec name user
  P_ID=(); P_TASK=(); P_PRIO=(); P_STATE=(); P_REASON=()
  while IFS= read -r r; do
    [ -n "$r" ] || continue
    n=$((n + 1))
    for f in $FIELDS; do
      t=" $r"; k=0
      while [[ "$t" == *" $f="* ]]; do t=${t#*" $f="}; k=$((k + 1)); done
      [ "$k" -eq 1 ] || { echo "$2: $1: record $n names $f= $k times"; return 3; }
    done
    [[ "$r" =~ $LAYOUT ]] || { echo "$2: $1: record $n does not open with the scontrol -o layout this script reads"; return 3; }
    id=${BASH_REMATCH[1]}; aj=${BASH_REMATCH[2]}; spec=${BASH_REMATCH[3]}; name=${BASH_REMATCH[6]}; user=${BASH_REMATCH[7]}
    P_ID+=("$id"); P_PRIO+=("${BASH_REMATCH[8]}"); P_STATE+=("${BASH_REMATCH[9]}"); P_REASON+=("${BASH_REMATCH[10]}"); P_TASK+=("$spec")
    [ "$aj" = "$JOB" ] || { echo "$2: $1: record $n (JobId=$id) is in array $aj, not $JOB"; return 3; }
    [ "$name" = "$NAME" ] && [ "$user" = josephrb ] \
      || { echo "$2: $1: record $n (JobId=$id) is JobName=$name UserId=$user, not $NAME josephrb"; return 3; }
    [[ "$spec" =~ $TASKS ]] || { echo "$2: $1: record $n (JobId=$id) has task spec [$spec]"; return 3; }
  done < <(printf '%s\n' "$REC")
  NREC=$n
  [ "$n" -ge 1 ] || { echo "$2: $1: no record of job $JOB"; return 3; }
  return 0
}

ntasks() {   # ntasks <task spec>: how many tasks the spec names
  local IFS=, p s=0
  for p in $1; do
    if [[ "$p" == *-* ]]; then s=$((s + 10#${p#*-} - 10#${p%-*} + 1)); else s=$((s + 1)); fi
  done
  echo "$s"
}

summary() {   # summary: per-record counts from the parsed fields
  local i
  echo "-- records (count JobState held=Priority-is-0 Reason), $NREC record(s):"
  for i in "${!P_STATE[@]}"; do
    echo "${P_STATE[$i]} held=$([ "${P_PRIO[$i]}" = 0 ] && echo yes || echo no) ${P_REASON[$i]}"
  done | sort | uniq -c
}

count() {   # count: NPEND, NHELD (of those, Priority=0), PTASKS (tasks the PENDING records name), ZERO (non-PENDING at 0)
  local i
  NPEND=0; NHELD=0; PTASKS=0; ZERO=" "
  for i in "${!P_STATE[@]}"; do
    if [ "${P_STATE[$i]}" = PENDING ]; then
      NPEND=$((NPEND + 1)); PTASKS=$((PTASKS + $(ntasks "${P_TASK[$i]}")))
      [ "${P_PRIO[$i]}" = 0 ] && NHELD=$((NHELD + 1))
    elif [ "${P_PRIO[$i]}" = 0 ]; then
      ZERO="$ZERO${P_ID[$i]} "
    fi
  done
}

readback before
[ "$SRC" -eq 0 ] || { echo "STOP: cannot read job $JOB before the $VERB; nothing changed"; exit 3; }
parse before STOP || { echo "nothing changed"; exit 3; }
summary
[ "$ORC" -eq 0 ] || { echo "STOP: cannot read our other jobs before the $VERB (squeue --me rc=$ORC); nothing changed"; exit 3; }
echo "owner check: $NREC of $NREC records are $NAME, user josephrb, array $JOB"
count; ZERO0=$ZERO; OTHER00=$OTHER0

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

readback after
if [ "$SRC" -eq 0 ] && parse after WARN; then summary; else echo "WARN: cannot read job $JOB right after the $VERB; the 30 s read-back decides"; fi
sleep 30
readback "after+30s"
[ "$SRC" -eq 0 ] || { echo "STOP: cannot read job $JOB 30 s after the $VERB ($nfail call(s) nonzero)"; exit 3; }
parse "after+30s" STOP || { echo "($nfail call(s) nonzero)"; exit 3; }
summary
[ "$QRC" -eq 0 ] && [ "$QBAD" -eq 0 ] && [ "$ORC" -eq 0 ] \
  || { echo "STOP: the squeue read-backs 30 s after: -r rc=$QRC malformed-or-other rows=$QBAD; --me rc=$ORC"; exit 3; }
count
nz=0; for id in $ZERO; do [[ "$ZERO0" == *" $id "* ]] || nz=$((nz + 1)); done
echo "after+30s: $NREC record(s), $NPEND PENDING ($PTASKS task(s)), $NHELD held; squeue PENDING rows $QPEND (priority>0: $QPEND_NZ, 0: $QPEND_Z); non-PENDING newly at Priority=0: $nz; our other jobs at priority 0: $OTHER0 (before $OTHER00)"
[ "$NPEND" -ge 1 ] || { echo "STOP: no PENDING record 30 s after the $VERB"; exit 3; }
[ "$QPEND" -eq "$PTASKS" ] || { echo "STOP: squeue -r shows $QPEND PENDING task(s), scontrol $PTASKS"; exit 3; }
[ "$OTHER0" -eq "$OTHER00" ] || { echo "STOP: our other jobs at priority 0 went from $OTHER00 to $OTHER0 during the $VERB"; exit 3; }
if [ "$VERB" = hold ]; then
  [ "$nz" -eq 0 ] || { echo "STOP: $nz non-PENDING record(s) read Priority=0 after the hold (it reached a started or finished task)"; exit 3; }
  [ "$NHELD" -eq "$NPEND" ] && [ "$QPEND_NZ" -eq 0 ] \
    || { echo "STOP: $((NPEND - NHELD)) PENDING record(s) and $QPEND_NZ squeue row(s) are not held 30 s after the hold"; exit 3; }
  echo "HELD: JobId=$JOB role $ROLE: $NPEND PENDING record(s), $PTASKS task(s), held ($nfail call(s) nonzero)"
else
  [ "$NHELD" -eq 0 ] && [ "$QPEND_Z" -eq 0 ] \
    || { echo "STOP: $NHELD PENDING record(s) and $QPEND_Z squeue row(s) are still held 30 s after the release"; exit 3; }
  echo "RELEASED: JobId=$JOB role $ROLE: $NPEND PENDING record(s), $PTASKS task(s), none held ($nfail call(s) nonzero)"
fi
exit 0
