#!/bin/bash
# Read-only terminal-job fetch. Keep raw event files on scratch.
set -o pipefail
export LC_ALL=C
P=/pscratch/sd/j/josephrb
[ "$#" = 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gibuuchprod-[0-9]{8}T[0-9]{6}Z$ ]] || exit 2
[ ! -L "$P/$2" ] && cd "$P/$2" && [ ! -L job.jobid ] && [ -f job.jobid ] || exit 2
id=$(cat job.jobid) && [[ $id =~ ^[1-9][0-9]*$ ]] || exit 2
# The terminator preserves physical lines through command substitution.
record=$(sacct -X -n -P -j "$id" -o JobIDRaw,JobName,State%64 && printf '.')
[[ $record == *$'\n.' ]] || { echo "STOP accounting record"; exit 3; }
record=${record%$'\n.'}
terminal='^(COMPLETED|FAILED|TIMEOUT|CANCELLED( by [0-9]+)?|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)$'
prefix="$id|gibuuchprod|"
[[ $record == "$prefix"* ]] || { echo "STOP unexpected job record"; exit 3; }
st=${record#"$prefix"}
[[ $st =~ $terminal ]] || { echo "STOP nonterminal or ambiguous accounting"; exit 3; }
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || exit 3
rc=0
[ "$st" = COMPLETED ] || rc=3
show() {
  local f=$1 s
  shift
  if [ -f "$f" ] && [ ! -L "$f" ] && s=$(sha256sum < "$f"); then
    echo "== FILE $f sha256=${s%% *} bytes=$(stat -c %s "$f")"
    "$@" "$f" || rc=3
    echo
    echo "== END $f"
  else
    echo "FETCH-ERROR $f"; rc=3
  fi
}
[ ! -L logs ] && [ ! -L gen ] || exit 3
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 pilot_gate.json wave_resources.jsonl inputs-copy.sha256 preflight.sha256 products.sha256 production.json; do
  show "$f" cat
done
for n in {4001..4080} {4101..4180}; do
  [ ! -L "gen/$n" ] || exit 3
  show "gen/$n/gibuu.log" tail -n 10
done
# Verify fixed product paths. A failed task may be missing its events.
products=(preflight.sha256 inputs-copy.sha256 pilot_gate.json wave_resources.jsonl)
for n in {4001..4080} {4101..4180}; do
  for f in FinalEvents.dat gibuu.log rc resources.txt setup.log task.job; do
    p=gen/$n/$f
    [ ! -L "$p" ] || exit 3
    if [ -f "$p" ]; then products+=("$p"); else echo "FETCH-ERROR missing $p"; rc=3; fi
  done
done
names=(gen/*)
expected=(gen/{4001..4080} gen/{4101..4180})
[ "${names[*]}" = "${expected[*]}" ] || { echo "FETCH-ERROR task inventory"; rc=3; }
[ -f products.sha256 ] && [ ! -L products.sha256 ] && [ ! -L production.json ] &&
  [ ! -L inputs-copy.sha256 ] && [ ! -L preflight.sha256 ] && [ ! -L pilot_gate.json ] && [ ! -L wave_resources.jsonl ] &&
  LC_ALL=C sha256sum -- "${products[@]}" production.json | cmp - products.sha256 || { echo "FETCH-ERROR products"; rc=3; }
echo "fetch rc=$rc"
exit "$rc"
