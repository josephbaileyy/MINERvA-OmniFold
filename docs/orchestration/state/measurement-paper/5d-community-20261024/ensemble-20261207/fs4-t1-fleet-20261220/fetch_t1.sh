#!/bin/bash
# The fs4 T1 cells' fetch (fs4-t1-fleet-20261220; derived from fs4-t0-fleet-20261214/fetch_t0.sh): connect_fs4_t1.sh
# sends it as its verified snapshot on stdin, `bash -s main|fallback|pilot <id>,<id>,... <since>` on a NERSC login node: the
# set's submitted job ids in chain order (main 6, fallback 2, pilot 1), from its submit receipt's SUBMITTED lines, and <since>,
# that receipt's utc.txt start (YYYY-MM-DDTHH:MM:SSZ). It reads only:
# sacct, a listing, and a tar of a fixed list of regular files on stdout; no compute, no write on the cluster.
# Checked first: each given id is ONE ended record whose name is the set's family at that place (the readout last),
# submitted (sacct Submit, read in UTC) within [since, since + 1800 s], the submit connect's wall: the ids map one to one
# onto the set's places (distinct, increasing, one per place) and none is from an older chain (LR, 2026-12-20). An
# sacct that ignored TZ=UTC would print Pacific times, 8 h before since: refused, never accepted.
# Then every job in the root's charge ledger (charge/<id>, each job that STARTS records itself there) is one ended
# record whose name is in the set's families (main: the six of the main chain; fallback: those and the two fallback
# names), and a ledger job of this set's own chain is one of the given ids. A job Slurm cancels before it starts
# (--kill-on-invalid-dep, DependencyNeverSatisfied) never writes its ledger entry, so the ledger alone cannot name a
# stopped chain (infra-247, 2026-12-20): the ids come from the receipt, and the readout need not be in the ledger.
# Everything but the tar goes to stderr, and the last stderr line is tar_rc=<rc>. The launcher's pass check: exactly
# one tar_rc= line, tar_rc=0, and the "== fetch N files" count equal to the tar's member count.
# The set's chain verdict (LR's ruling 1b): one chain-verdict: line on stderr, from sacct's states of the given ids.
# The per-task GNU time records (T1-SHAPE-1221 (i): measured peak RSS for the K_STAB rule, 0 node-h): every
# <log>/node-*/tasks/*.time of the set's logs, and T0 FULL's T0OUT/log-full/node-*/tasks/*.time, tarred from T0OUT under
# the member prefix t0/ (a missing T0OUT/log-full gives none; the count is printed). Task logs (*.log) stay unfetched.
# KI-117 detection (as T0's fetch): every `*.partial-*` under OUT is counted before the tar; any one STOPs (exit 4)
# with its paths, and nothing is tarred. A find that fails also STOPs.
# pilot (T1 errata 7 and 8): the second pilot's one job, no ledger and no partial check; the tar is the plain files of records/ and
# the job's console. This fetch deletes nothing. If records/DELETED is missing (a job killed outright never reaches its
# clean-up), products/ and logs/ are still there: it says so, and deleting them unread has its own GO.
# rest (T1-EXIT-1224): the main set after its run_1 failed. The ids are the second submit's four (run_1, run_2, run_3, the
# readout); the files are main's, prep's and run_0's logs with them. The ledger also holds the first chain's prep, run_0 and
# failed run_1 (OLDRUN).
# readout (T1-READOUT-1227): the one readout submitted after 63818826 (OLDREAD) had failed. Its log folder, read/, the charge ledger
# and this job's own console; not the run jobs' files or T0's time records, which the rest fetch brought. The new job is known by
# its id: the ledger may hold no other readout than it and OLDREAD.
# rowlogs (2026-12-24, after 63796800 failed): the task logs of that one job's failed rows, which main leaves out, and nothing
# else: exactly the files ROWLOGS names (taken from the main fetch's receipt), each a plain file, ROWMAX bytes together at
# most, or it STOPs and tars nothing. Its one id must be ROWJOB's. No ledger and no partial check: it reads no product.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
KIND=${1:-}; IDS=${2:-}; SINCE=${3:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
OUT=/pscratch/sd/j/josephrb/fs4-t1-20261222
PILOT=/pscratch/sd/j/josephrb/fs4-t1-pilot-20261223
T0OUT=/pscratch/sd/j/josephrb/fs4-20261210b
ROWJOB=fs4t1_run_1
OLDREAD=63818826    # the failed readout, in the ledger beside the new one
OLDRUN=63796800     # the first chain's failed run_1: in the root's ledger beside the rest's own run_1
ROWLOGS="log-run-1/node-0/tasks/fs4_T1R_stability_j50.log log-run-1/node-0/tasks/fs4_T1R_stability_j51.log"
# --- end of the block
MAIN_FAMS="fs4t1_prep fs4t1_run_0 fs4t1_run_1 fs4t1_run_2 fs4t1_run_3 fs4t1_readout_main"
FB_FAMS="fs4t1_run_fallback fs4t1_readout_fallback"
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "fs4-t1 fetch: kind=$KIND ids=$IDS since=$SINCE host=$(hostname) start=$(date -u +%FT%TZ)" >&2
case "$KIND" in
  main) FAMS=$MAIN_FAMS; CHAIN=$MAIN_FAMS; LOGS="log-prep log-run-0 log-run-1 log-run-2 log-run-3 log-readout-main" ;;
  rest) FAMS=$MAIN_FAMS; CHAIN="fs4t1_run_1 fs4t1_run_2 fs4t1_run_3 fs4t1_readout_main"; LOGS="log-prep log-run-0 log-run-1 log-run-2 log-run-3 log-readout-main" ;;
  readout) FAMS=$MAIN_FAMS; CHAIN=fs4t1_readout_main; LOGS=log-readout-main ;;
  fallback) FAMS="$MAIN_FAMS $FB_FAMS"; CHAIN=$FB_FAMS; LOGS="log-run-fallback log-readout-fallback" ;;
  pilot) FAMS=fs4t1_pilot; CHAIN=fs4t1_pilot; LOGS=; OUT=$PILOT ;;
  rowlogs) FAMS=$ROWJOB; CHAIN=$ROWJOB; LOGS= ;;
  *) stop 2 "the kind must be main, rest, readout, fallback, pilot or rowlogs" ;;
esac
SET=$KIND; { [ "$KIND" != rest ] && [ "$KIND" != readout ]; } || SET=main   # the readout's name for the set
[ "$#" = 3 ] || stop 2 "usage: main|rest|readout|fallback|pilot|rowlogs <id>,<id>,... <since>"
[[ $SINCE =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$ ]] || stop 2 "since is not YYYY-MM-DDTHH:MM:SSZ"
s0=$(date -u -d "${SINCE%Z}" +%s) && [[ $s0 =~ ^[0-9]+$ ]] || stop 2 "since $SINCE is not a time"
WALL_SUBMIT=1800
[[ $IDS =~ ^[1-9][0-9]{0,11}(,[1-9][0-9]{0,11})*$ ]] || stop 2 "the ids are not a comma list of job ids"
IFS=, read -r -a chain_ids <<< "$IDS"
read -r -a chain_fams <<< "$CHAIN"
[ "${#chain_ids[@]}" = "${#chain_fams[@]}" ] || stop 2 "the $KIND set has ${#chain_fams[@]} jobs, not ${#chain_ids[@]}"
for (( k=1; k<${#chain_ids[@]}; k++ )); do
  [ "${chain_ids[$k]}" -gt "${chain_ids[$((k-1))]}" ] || stop 2 "the ids are not in submission order"
done
JOB=${chain_ids[${#chain_ids[@]}-1]}
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$OUT" || stop 3 "no $OUT"
ENDED='^(COMPLETED|FAILED|TIMEOUT|CANCELLED[^|]*|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|BOOT_FAIL|DEADLINE)$'
echo "== sacct: the set's jobs" >&2
rows=""
for (( k=0; k<${#chain_ids[@]}; k++ )); do
  id=${chain_ids[$k]}; want=${chain_fams[$k]}
  s=$(TZ=UTC SLURM_TIME_FORMAT=standard sacct -j "$id" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes,Submit) \
    || stop 3 "sacct $id"
  printf '%s\n' "$s" >&2
  [ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $id"
  IFS='|' read -r jid jn state jexit _ _ _ _ jsub <<< "$s"
  [ "$jid" = "$id" ] && [ "$jn" = "$want" ] || stop 3 "job $id is [$jid $jn], not $want"
  [[ $state =~ $ENDED ]] || stop 3 "job $id ($jn) has not ended ($state)"
  [[ $jsub =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || stop 3 "job $id ($jn): sacct Submit [$jsub] is not a time"
  e=$(date -u -d "$jsub" +%s) && [[ $e =~ ^[0-9]+$ ]] || stop 3 "job $id ($jn): sacct Submit [$jsub] is not a time"
  [ "$e" -ge "$s0" ] && [ "$e" -le $(( s0 + WALL_SUBMIT )) ] \
    || stop 3 "job $id ($jn) was submitted at ${jsub}Z, outside the submit receipt's window [$SINCE, +${WALL_SUBMIT} s]: not this set's chain"
  rows+="$id|$jn|$state|$jexit"$'\n'
done
ids=()
if [ "$KIND" != pilot ] && [ "$KIND" != rowlogs ]; then
echo "== charge ledger" >&2
for c in charge/*; do
  [ -f "$c" ] && [ ! -L "$c" ] || stop 3 "the charge ledger has no plain entry ($c)"
  [[ ${c#charge/} =~ ^[1-9][0-9]{0,11}$ ]] || stop 3 "$c is not a job id"
  ids+=("${c#charge/}")
done
for id in "${ids[@]}"; do
  r=$(sacct -j "$id" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct $id"
  printf '%s\n' "$r" >&2
  [ "$(printf '%s\n' "$r" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $id"
  IFS='|' read -r rid rn rstate rexit _ <<< "$r"
  [ "$rid" = "$id" ] || stop 3 "sacct answered $rid for $id"
  case " $FAMS " in *" $rn "*) ;; *) stop 3 "ledger job $id is $rn, not in the $KIND set's families" ;; esac
  [[ $rstate =~ $ENDED ]] || stop 3 "ledger job $id ($rn) has not ended ($rstate)"
  if [ "$KIND" = rest ] && [ "$id" = "$OLDRUN" ]; then
    [ "$rn|$rstate" = "fs4t1_run_1|FAILED" ] || stop 3 "ledger job $id is $rn $rstate, not the first chain's failed fs4t1_run_1"
    continue
  fi
  if [ "$KIND" = readout ] && [ "$id" = "$OLDREAD" ]; then
    [ "$rn|$rstate" = "fs4t1_readout_main|FAILED" ] || stop 3 "ledger job $id is $rn $rstate, not the failed fs4t1_readout_main"
    continue
  fi
  case " $CHAIN " in *" $rn "*) case ",$IDS," in *",$id,"*) ;; *) stop 3 "ledger job $id ($rn) is not one of the $KIND set's ids" ;; esac ;; esac
done
fi
# The set's chain verdict (LR's ruling 1b, 2026-12-20): the set's given jobs in submission (id) order. All COMPLETED 0:0
# is "completed". Otherwise the first job that is not is the set's verdict: a job that failed (any other ended state)
# with every later job CANCELLED (--kill-on-invalid-dep=yes, DependencyNeverSatisfied) is "stopped behind" it; a
# CANCELLED first with every later job CANCELLED is "cancelled at" it; anything else is "unexplained". Never a pass
# unless every job completed. Exactly one chain-verdict: line; the launcher records it.
v=$(printf '%s' "$rows" | sort -t'|' -k1,1n | awk -F'|' '
  NF { n++; id[n] = $1; nm[n] = $2; st[n] = $3; ex[n] = $4 }
  END {
    for (i = 1; i <= n; i++) if (!(st[i] == "COMPLETED" && ex[i] == "0:0")) break
    if (i > n) { print "completed (" n " jobs)"; exit }
    for (k = i + 1; k <= n; k++) if (st[k] !~ /^CANCELLED/) {
      print "unexplained: " id[k] " " nm[k] " " st[k] " " ex[k] " after " id[i] " " nm[i] " " st[i] " " ex[i]; exit }
    what = (st[i] ~ /^CANCELLED/) ? "cancelled at " : "stopped behind "
    print what id[i] " " nm[i] " " st[i] " " ex[i] ": " (n - i) " successor(s) cancelled"
  }') || stop 3 "the chain verdict"
echo "chain-verdict: $v" >&2
if [ "$KIND" = pilot ]; then
  echo "== listing" >&2
  ls -la . records >&2
  if [ -f records/DELETED ] && [ ! -L records/DELETED ]; then echo "pilot clean-up: done" >&2
  else echo "pilot clean-up: records/DELETED is missing; products/ and logs/ left alone" >&2; fi
  f=()
  for p in records/*; do [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p"); done
  [ "${#f[@]}" -gt 0 ] || stop 3 "records/ has no file"
  con=${PILOT##*/}_$JOB.out
  [ -f "$PILOT/../$con" ] && [ ! -L "$PILOT/../$con" ] || stop 3 "no console $con"
  echo "== fetch $(( ${#f[@]} + 1 )) files" >&2
  printf '%s\n' "${f[@]}" "$con" >&2
  tar -cf - "${f[@]}" -C "$PILOT/.." "$con"
  echo "tar_rc=$?" >&2
  exit
fi
if [ "$KIND" = rowlogs ]; then
  ROWMAX=20000000
  read -r -a f <<< "$ROWLOGS"
  nb=0
  for p in "${f[@]}"; do
    [[ $p =~ ^log-run-[0-9]/node-[0-9]{1,2}/tasks/[A-Za-z0-9_-]+[.]log$ ]] || stop 2 "[$p] is not a run job's task log"
    [ -f "$p" ] && [ ! -L "$p" ] || stop 3 "no plain file $p"
    b=$(stat -c %s -- "$p") && [[ $b =~ ^[0-9]+$ ]] || stop 3 "stat $p"
    echo "$b $p" >&2
    nb=$(( nb + b ))
  done
  [ "$nb" -le "$ROWMAX" ] || stop 3 "the logs hold $nb bytes, over $ROWMAX"
  echo "== fetch ${#f[@]} files" >&2
  tar -cf - "${f[@]}"
  echo "tar_rc=$?" >&2
  exit
fi
echo "== listing" >&2
for l in $LOGS; do [ -e "$l" ] && ls -laR "$l" >&2; done
ls -la read charge >&2
ls -la "$OUT"/*.out >&2
echo "== partial files" >&2
pl=$(find "$OUT" -name '*.partial-*') || stop 3 "find over $OUT failed"
np=$(printf '%s' "$pl" | awk 'NF { n++ } END { print n + 0 }')
echo "partial files under $OUT: $np" >&2
[ "$np" = 0 ] || { printf '%s\n' "$pl" | head -n 20 >&2; stop 4 "$np *.partial-* file(s) under $OUT (KI-117: a stage-2 *.npz glob may count one twice)"; }
f=()
for L in $LOGS; do
  for p in "$L/DONE" "$L/STOP" "$L/FAILED" "$L/READOUT" "$L/SHA256SUMS" "$L/env.log" "$L/readout.log" "$L/members.log" \
           "$L"/node-*/STOP "$L"/node-*/STEP "$L"/node-*/*.start "$L"/node-*/*.end "$L"/node-*/tasks/*.time; do
    [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
  done
done
common=(members.json rows.json fs4t1_*_[0-9]*.out); [ "$KIND" != readout ] || common=("fs4t1_readout_main_$JOB.out")
for p in "${common[@]}" "read/products-$SET.tsv" "read/fs4t1-manifest-$SET.json" "read/fs4t1-readout-$SET.json" charge/*; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
t0f=()
if [ "$KIND" != readout ] && [ -d "$T0OUT/log-full" ] && [ ! -L "$T0OUT/log-full" ]; then
  for p in "$T0OUT"/log-full/node-*/tasks/*.time; do
    [ -f "$p" ] && [ ! -L "$p" ] && t0f+=("${p#"$T0OUT"/}")
  done
fi
echo "t0 times: ${#t0f[@]} under $T0OUT/log-full (members t0/log-full/...)" >&2
echo "== fetch $(( ${#f[@]} + ${#t0f[@]} )) files" >&2
printf '%s\n' "${f[@]}" >&2
[ "${#t0f[@]}" = 0 ] || printf 't0/%s\n' "${t0f[@]}" >&2
if [ "${#t0f[@]}" = 0 ]; then
  tar -cf - "${f[@]}"
else   # no set member starts with log-full/, so the transform renames only T0's records
  tar --transform='s,^log-full/,t0/log-full/,' -cf - "${f[@]}" -C "$T0OUT" "${t0f[@]}"
fi
echo "tar_rc=$?" >&2
exit
}
