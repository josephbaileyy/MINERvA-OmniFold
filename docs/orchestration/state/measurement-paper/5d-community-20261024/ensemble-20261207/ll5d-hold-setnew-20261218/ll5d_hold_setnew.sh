#!/bin/bash
# ll5d_hold_setnew.sh: the remote half of the set-new hold/release one-off (ens-build, 2026-12-18; the director's GO to
# build, after the 18:19Z re-plan threshold tripped: set new starved at <=2 main elements RUNNING). Derived from
# ../ll5d-throttle-setnew-20261218/ll5d_throttle_setnew.sh. It is sent on stdin by connect_hold_setnew.sh (beside it,
# which pins this file's sha256) as
#   bash -s <JOB> <hold|release> <main|repeat>
# The launcher takes JOB only when the committed set-new submit OUT's SUBMITTED line names it as that ROLE's array.
# Why: while set new is starved in gpu_regular, the director may HOLD its pending elements so other lanes' small jobs
# take their turns (a held element opens nothing), then RELEASE them. Each verb is its own cov2d window and GO.
# What it does: reads every record of the array (`scontrol show job -o JOB`: the unsplit pending remainder AND every
# split-out task record, each with its own JobId), then
#   hold:    `scontrol hold <JobId>` for each record that is PENDING and not already held (Priority=0);
#   release: `scontrol release <JobId>` for each record that is PENDING and held (Priority=0 or Reason=JobHeldUser).
# A RUNNING (or any non-PENDING) record is never named. It touches nothing else: no cancel, no requeue, no update, no
# other job. Read-backs before, after and 30 s after: per-record state/priority/reason counts and `squeue -r`.
# Refusals, before any scontrol call: a JOB that is not 8 or 9 digits; a verb other than hold or release; a ROLE other
# than main or repeat; a wrong argument count. Before any hold or release it STOPs (exit 3, nothing changed) unless
# every record reads JobName=ensll5d_new_<ROLE> and UserId=josephrb(...) and every record's JobId is 8 or 9 digits.
# Exit: 0 when, 30 s after, hold: every PENDING record reads Priority=0; release: no PENDING record reads Priority=0
# or Reason=JobHeldUser. 2 on a refusal; 3 on any STOP (a failed hold/release call is reported, then judged by the
# 30 s read-back: an element that started between the read and the call is RUNNING, not PENDING).
set -u
[ "$#" -eq 3 ] || { echo "REFUSED: usage: bash -s <job id> <hold|release> <main|repeat>"; exit 2; }
JOB=$1; VERB=$2; ROLE=$3
[[ "$JOB" =~ ^[0-9]{8,9}$ ]] || { echo "REFUSED: job id $JOB is not 8 or 9 digits"; exit 2; }
case "$VERB" in hold|release) ;; *) echo "REFUSED: verb $VERB is not hold or release"; exit 2 ;; esac
case "$ROLE" in main|repeat) ;; *) echo "REFUSED: role $ROLE is not main or repeat"; exit 2 ;; esac
NAME=ensll5d_new_$ROLE
unset PYTHONPATH
echo "host $(hostname) user $(id -un) utc $(date -u +%FT%TZ) job $JOB verb $VERB role $ROLE name $NAME"

field() {   # field <name> <record>: the value of name=... in one scontrol -o record
  local v
  v=$(printf '%s\n' "$2" | grep -oE "(^| )$1=[^ ]*" | head -1)
  printf '%s' "${v#*=}"
}

readback() {   # readback <label>: sets REC (the scontrol records); prints per-record and squeue -r counts
  local label=$1 rc q qrc
  REC=$(scontrol show job -o "$JOB" 2>&1); rc=$?
  echo "== $label: scontrol show job -o $JOB rc=$rc records=$(printf '%s\n' "$REC" | grep -c '^JobId=')"
  [ "$rc" -eq 0 ] || { printf '%s\n' "$REC" | head -5; return 3; }
  echo "-- records (count JobState Priority-is-0 Reason):"
  printf '%s\n' "$REC" | grep '^JobId=' | while IFS= read -r r; do
    p=$(field Priority "$r"); echo "$(field JobState "$r") held=$([ "$p" = 0 ] && echo yes || echo no) $(field Reason "$r")"
  done | sort | uniq -c
  q=$(squeue --me -r -j "$JOB" -h -o '%i|%T|%r|%Q' 2>&1); qrc=$?
  echo "-- squeue --me -r -j $JOB rc=$qrc rows=$(printf '%s\n' "$q" | grep -c '|'); per STATE|REASON:"
  printf '%s\n' "$q" | grep '|' | cut -d'|' -f2,3 | sort | uniq -c
  return 0
}

readback before || { echo "STOP: cannot read job $JOB before the $VERB; nothing changed"; exit 3; }
nrec=$(printf '%s\n' "$REC" | grep -c '^JobId=')
nown=$(printf '%s\n' "$REC" | grep '^JobId=' | grep " JobName=$NAME " | grep -c ' UserId=josephrb(')
[ "$nrec" -ge 1 ] && [ "$nown" -eq "$nrec" ] \
  || { echo "STOP: $nown of $nrec records are JobName=$NAME UserId=josephrb; nothing changed"; exit 3; }
echo "owner check: $nown of $nrec records are $NAME, user josephrb"

# the targets: PENDING records only, never RUNNING; hold skips the already-held, release takes only the held
targets=()
while IFS= read -r r; do
  [ -n "$r" ] || continue
  id=$(field JobId "$r"); st=$(field JobState "$r"); pr=$(field Priority "$r"); why=$(field Reason "$r")
  [[ "$id" =~ ^[0-9]{8,9}$ ]] || { echo "STOP: a record's JobId [$id] is not 8 or 9 digits; nothing changed"; exit 3; }
  [ "$st" = PENDING ] || continue
  held=no; { [ "$pr" = 0 ] || [ "$why" = JobHeldUser ]; } && held=yes
  if [ "$VERB" = hold ] && [ "$held" = no ]; then targets+=("$id"); fi
  if [ "$VERB" = release ] && [ "$held" = yes ]; then targets+=("$id"); fi
done < <(printf '%s\n' "$REC" | grep '^JobId=')
echo "targets: ${#targets[@]} PENDING record(s) to $VERB: ${targets[*]:0:12}$([ "${#targets[@]}" -gt 12 ] && echo ' ...')"

nfail=0
for id in "${targets[@]}"; do
  scontrol "$VERB" "$id"; c=$?
  [ "$c" -eq 0 ] || { nfail=$((nfail + 1)); echo "$VERB $id rc=$c"; }
done
echo "== $VERB: ${#targets[@]} call(s), $nfail nonzero, at $(date -u +%FT%TZ)"

readback after || { echo "STOP: cannot read job $JOB after the $VERB ($nfail nonzero)"; exit 3; }
sleep 30
readback "after+30s" || { echo "STOP: cannot read job $JOB 30 s after the $VERB ($nfail nonzero)"; exit 3; }
npend=0; nheld=0
while IFS= read -r r; do
  [ -n "$r" ] || continue
  [ "$(field JobState "$r")" = PENDING ] || continue
  npend=$((npend + 1))
  { [ "$(field Priority "$r")" = 0 ] || [ "$(field Reason "$r")" = JobHeldUser ]; } && nheld=$((nheld + 1))
done < <(printf '%s\n' "$REC" | grep '^JobId=')
echo "after+30s: $npend PENDING record(s), $nheld held"
if [ "$VERB" = hold ]; then
  [ "$npend" -eq "$nheld" ] || { echo "STOP: $((npend - nheld)) PENDING record(s) are not held 30 s after the hold"; exit 3; }
  echo "HELD: JobId=$JOB role $ROLE: $nheld PENDING record(s) held ($nfail call(s) nonzero)"
else
  [ "$nheld" -eq 0 ] || { echo "STOP: $nheld PENDING record(s) are still held 30 s after the release"; exit 3; }
  echo "RELEASED: JobId=$JOB role $ROLE: $npend PENDING record(s), none held ($nfail call(s) nonzero)"
fi
exit 0
