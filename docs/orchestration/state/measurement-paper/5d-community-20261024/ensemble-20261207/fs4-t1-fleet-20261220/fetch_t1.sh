#!/bin/bash
# The fs4 T1 cells' fetch (fs4-t1-fleet-20261220; derived from fs4-t0-fleet-20261214/fetch_t0.sh): connect_fs4_t1.sh
# sends it as its verified snapshot on stdin, `bash -s main|fallback <readout job id>` on a NERSC login node. It reads
# only: sacct, a listing, and a tar of a fixed list of regular files on stdout; no compute, no write on the cluster.
# Checked first: the readout job is ONE ended record named fs4t1_readout_<set>; every job in the root's charge ledger
# (charge/<id>, each job records itself there) is one ended record whose name is in the set's families (main: the six
# of the main chain; fallback: those and the two fallback names). Everything but the tar goes to stderr, and the last
# stderr line is tar_rc=<rc>. The launcher's pass check: exactly one tar_rc= line, tar_rc=0, and the "== fetch N files"
# count equal to the tar's member count.
# The set's chain verdict (LR's ruling 1b): one chain-verdict: line on stderr, from sacct's states (below).
# KI-117 detection (as T0's fetch): every `*.partial-*` under OUT is counted before the tar; any one STOPs (exit 4)
# with its paths, and nothing is tarred. A find that fails also STOPs.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
KIND=${1:-}; JOB=${2:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
OUT=/pscratch/sd/j/josephrb/fs4-t1-20261210
# --- end of the block
MAIN_FAMS="fs4t1_prep fs4t1_run_0 fs4t1_run_1 fs4t1_run_2 fs4t1_run_3 fs4t1_readout_main"
FB_FAMS="fs4t1_run_fallback fs4t1_readout_fallback"
stop() { local rc=$1; shift; echo "STOP: $*" >&2; exit "$rc"; }
echo "fs4-t1 fetch: kind=$KIND job=$JOB host=$(hostname) start=$(date -u +%FT%TZ)" >&2
case "$KIND" in
  main) FAMS=$MAIN_FAMS; CHAIN=$MAIN_FAMS; LOGS="log-prep log-run-0 log-run-1 log-run-2 log-run-3 log-readout-main" ;;
  fallback) FAMS="$MAIN_FAMS $FB_FAMS"; CHAIN=$FB_FAMS; LOGS="log-run-fallback log-readout-fallback" ;;
  *) stop 2 "the kind must be main or fallback" ;;
esac
[[ $JOB =~ ^[1-9][0-9]{0,11}$ ]] || stop 2 "the job id is not a number"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
cd "$OUT" || stop 3 "no $OUT"
ENDED='^(COMPLETED|FAILED|TIMEOUT|CANCELLED[^|]*|NODE_FAIL|OUT_OF_MEMORY|PREEMPTED|BOOT_FAIL|DEADLINE)$'
echo "== sacct" >&2
s=$(sacct -j "$JOB" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct"
printf '%s\n' "$s" >&2
[ "$(printf '%s\n' "$s" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $JOB"
IFS='|' read -r jid jn state _ <<< "$s"
[ "$jid" = "$JOB" ] && [ "$jn" = "fs4t1_readout_$KIND" ] || stop 3 "job $JOB is [$jid $jn], not fs4t1_readout_$KIND"
[[ $state =~ $ENDED ]] || stop 3 "job $JOB has not ended ($state)"
echo "== charge ledger" >&2
ids=()
for c in charge/*; do
  [ -f "$c" ] && [ ! -L "$c" ] || stop 3 "the charge ledger has no plain entry ($c)"
  [[ ${c#charge/} =~ ^[1-9][0-9]{0,11}$ ]] || stop 3 "$c is not a job id"
  ids+=("${c#charge/}")
done
in_ledger=0
rows=""
for id in "${ids[@]}"; do
  r=$(sacct -j "$id" -X -n -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NNodes) || stop 3 "sacct $id"
  printf '%s\n' "$r" >&2
  [ "$(printf '%s\n' "$r" | awk 'END { print NR }')" = 1 ] || stop 3 "sacct shows not exactly one record for $id"
  IFS='|' read -r rid rn rstate rexit _ <<< "$r"
  [ "$rid" = "$id" ] || stop 3 "sacct answered $rid for $id"
  case " $FAMS " in *" $rn "*) ;; *) stop 3 "ledger job $id is $rn, not in the $KIND set's families" ;; esac
  [[ $rstate =~ $ENDED ]] || stop 3 "ledger job $id ($rn) has not ended ($rstate)"
  [ "$id" = "$JOB" ] && in_ledger=1
  case " $CHAIN " in *" $rn "*) rows+="$id|$rn|$rstate|$rexit"$'\n' ;; esac
done
[ "$in_ledger" = 1 ] || stop 3 "the readout job $JOB is not in the charge ledger"
# The set's chain verdict (LR's ruling 1b, 2026-12-20): the set's own jobs in submission (id) order. All COMPLETED 0:0
# is "completed". Otherwise the first job that is not is the set's verdict: a job that failed (any other ended state)
# with every later job CANCELLED (--kill-on-invalid-dep=yes, DependencyNeverSatisfied) is "stopped behind" it; a
# CANCELLED first with every later job CANCELLED is "cancelled at" it; anything else is "unexplained". Never a pass
# unless every job completed. Exactly one chain-verdict: line; the launcher records it.
v=$(printf '%s' "$rows" | sort -t'|' -k1,1n | awk -F'|' '
  NF { n++; id[n] = $1; nm[n] = $2; st[n] = $3; ex[n] = $4 }
  END {
    if (n == 0) { print "unexplained: none of the set'"'"'s jobs is in the charge ledger"; exit }
    for (i = 1; i <= n; i++) if (!(st[i] == "COMPLETED" && ex[i] == "0:0")) break
    if (i > n) { print "completed (" n " jobs)"; exit }
    for (k = i + 1; k <= n; k++) if (st[k] !~ /^CANCELLED/) {
      print "unexplained: " id[k] " " nm[k] " " st[k] " " ex[k] " after " id[i] " " nm[i] " " st[i] " " ex[i]; exit }
    what = (st[i] ~ /^CANCELLED/) ? "cancelled at " : "stopped behind "
    print what id[i] " " nm[i] " " st[i] " " ex[i] ": " (n - i) " successor(s) cancelled"
  }') || stop 3 "the chain verdict"
echo "chain-verdict: $v" >&2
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
           "$L"/node-*/STOP "$L"/node-*/STEP "$L"/node-*/*.start "$L"/node-*/*.end; do
    [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
  done
done
for p in members.json rows.json "read/products-$KIND.tsv" "read/fs4t1-manifest-$KIND.json" "read/fs4t1-readout-$KIND.json" \
         charge/* fs4t1_*_[0-9]*.out; do
  [ -f "$p" ] && [ ! -L "$p" ] && f+=("$p")
done
[ "${#f[@]}" -gt 0 ] || stop 3 "none of the fixed list's files exists"
echo "== fetch ${#f[@]} files" >&2
printf '%s\n' "${f[@]}" >&2
tar -cf - "${f[@]}"
echo "tar_rc=$?" >&2
exit
}
