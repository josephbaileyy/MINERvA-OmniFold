#!/bin/bash
# Read-only terminal-job fetch. Keep raw event files on scratch.
set -o pipefail
P=/pscratch/sd/j/josephrb
[ "$#" = 2 ] && [ "$1" = fetch ] && [[ $2 =~ ^gibuuch-[0-9]{8}T[0-9]{6}Z$ ]] || exit 2
[ ! -L "$P/$2" ] && cd "$P/$2" && [ ! -L job.jobid ] && [ -f job.jobid ] || exit 2
id=$(cat job.jobid) && [[ $id =~ ^[1-9][0-9]*$ ]] || exit 2
sacct -j "$id" -P -o JobID,JobName,State,ExitCode,Start,End,ElapsedRaw,NodeList,MaxRSS || exit 3
st=$(sacct -X -n -P -j "$id" -o State) || exit 3
case $st in
  COMPLETED|FAILED|TIMEOUT|CANCELLED|CANCELLED\ by\ [0-9]*|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE) ;;
  *) echo "STOP state [$st]"; exit 3;;
esac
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
for f in logs/job-"$id".out logs/job-"$id".err sent.sha256 inputs-copy.sha256 preflight.sha256 products.sha256 pilot.json; do
  show "$f" cat
done
for n in 3000 3001 3101 3002 3102; do
  [ ! -L "gen/$n" ] || exit 3
  show "gen/$n/gibuu.log" tail -n 10
done
# Check only fixed product paths. A refused grid can lack FinalEvents.dat.
products=(preflight.sha256 inputs-copy.sha256)
for n in 3000 3001 3002 3101 3102; do
  for f in FinalEvents.dat gibuu.log rc setup.log task.job; do
    p=gen/$n/$f
    [ ! -L "$p" ] || exit 3
    if [ -f "$p" ]; then products+=("$p"); elif [ "$f" != FinalEvents.dat ]; then rc=3; fi
  done
done
[ -f products.sha256 ] && [ ! -L products.sha256 ] && [ ! -L pilot.json ] &&
  [ ! -L inputs-copy.sha256 ] && [ ! -L preflight.sha256 ] &&
  LC_ALL=C sha256sum -- "${products[@]}" pilot.json | cmp - products.sha256 || { echo "FETCH-ERROR products"; rc=3; }
echo "fetch rc=$rc"
exit "$rc"
