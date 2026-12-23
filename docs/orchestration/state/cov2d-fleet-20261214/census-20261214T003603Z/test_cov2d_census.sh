#!/bin/bash
# test_cov2d_census.sh: planted cases for cov2d_census.sh. The fake remote runs the tool's REAL remote script (stdin)
# under bash with stub squeue/sacct/hostname/id/date on PATH, so the remote script's own lines are exercised too.
# Each case states the exit code it expects; any other code is a FAIL. Usage: test_cov2d_census.sh [path-to-tool]
set -u
export LC_ALL=C
TOOL=${1:-$(dirname "$0")/cov2d_census.sh}
T=$(mktemp -d "${TMPDIR:-/tmp}/census-test.XXXXXX") || exit 9
trap 'rm -rf -- "${T:?}"' EXIT
STUB=$T/stub; mkdir "$STUB" "$T/home"
SQH='JOBID|NAME|PARTITION|QOS|STATE|REASON|START_TIME|TIME|TIME_LIMIT'
SAH='JobID|JobName|Partition|QOS|State|ExitCode|Submit|Start|End|Elapsed'
cat > "$STUB/squeue" <<'S'
#!/bin/bash
echo "squeue $*" >> "$FAKE_LOG"
[ -n "${FAKE_SQ:-}" ] && printf '%s\n' "$FAKE_SQ"
exit "${FAKE_SQ_RC:-0}"
S
cat > "$STUB/sacct" <<'S'
#!/bin/bash
echo "sacct $*" >> "$FAKE_LOG"
[ -n "${FAKE_SA:-}" ] && printf '%s\n' "$FAKE_SA"
exit "${FAKE_SA_RC:-0}"
S
printf '#!/bin/bash\necho login31\n' > "$STUB/hostname"
printf '#!/bin/bash\necho "${FAKE_USER:-josephrb}"\n' > "$STUB/id"
printf '#!/bin/bash\necho 2026-12-14T01:00:00Z\n' > "$STUB/date"
chmod +x "$STUB"/*
cat > "$T/remote.sh" <<S
#!/bin/bash
[ -n "\${FAKE_SLEEP:-}" ] && sleep "\$FAKE_SLEEP"
if [ "\${FAKE_MODE:-}" = empty ]; then cat >/dev/null; exit 0; fi
if [ "\${FAKE_MODE:-}" = sshfail ]; then cat >/dev/null; echo "ssh: connect to host saul.nersc.gov port 22: timed out"; exit 255; fi
scr=\$(cat)
case "\${FAKE_MODE:-}" in
  nohdr) scr=\$(printf '%s\n' "\$scr" | sed '/^echo "census host=/d') ;;
  dbl)   scr=\$(printf '%s\n' "\$scr" | sed 's/^echo "== end"\$/echo "== sacct"; echo "== rc 0"; echo "== end"/') ;;
  noend) scr=\$(printf '%s\n' "\$scr" | sed '/^echo "== end"\$/d') ;;
  xcen)  scr=\$(printf '%s\n' "\$scr" | sed 's/^echo "== end"\$/echo "census host=x nersc_utc=bad user=other"; echo "== end"/') ;;
  trail) scr=\$(printf '%s\n' "\$scr" | sed 's/^echo "== end"\$/echo "== end"; echo "== squeue"/') ;;
esac
PATH=$STUB:/usr/bin:/bin bash -c "\$scr"
exit "\${FAKE_SSH_RC:-0}"
S
pass=0; failn=0; n=0
run() {  # run NAME WANT_RC [VAR=VAL ...] ; optional MUSTSAY=regex in env
  local name=$1 want=$2; shift 2
  n=$((n+1)); local od=$T/out$n log=$T/log$n; : > "$log"
  local got out
  out=$(env -u COV2D_TEST_WALL COV2D_TEST=1 COV2D_TEST_HOME="$T/home" COV2D_TEST_REMOTE="$T/remote.sh" FAKE_LOG="$log" \
        FAKE_SQ="$SQH" FAKE_SA="$SAH" "$@" bash "$TOOL" "$od" 2>&1); got=$?
  if [ "$got" = "$want" ] && { [ -z "${MUSTSAY:-}" ] || printf '%s\n' "$out" | /usr/bin/grep -Eq "$MUSTSAY"; }; then
    pass=$((pass+1)); echo "ok   $n $name (rc $got)"
  else
    failn=$((failn+1)); echo "FAIL $n $name: want rc $want got $got${MUSTSAY:+ (must say /$MUSTSAY/)}"; printf '%s\n' "$out" | tail -n 6 | sed 's/^/     | /'
  fi
  LASTLOG=$log
}
# --- clean
MUSTSAY='^CENSUS EMPTY' run "clean: headers only" 0
grep -qx 'squeue -u josephrb -r -o %i|%j|%P|%q|%T|%r|%S|%M|%l' "$LASTLOG" && grep -qx 'sacct -u josephrb -X -P -S 2026-12-12T00:00:00 -E now -o JobID,JobName,Partition,QOS,State,ExitCode,Submit,Start,End,Elapsed' "$LASTLOG" \
  && { pass=$((pass+1)); echo "ok   argv: remote ran exactly the pinned squeue/sacct argv"; } || { failn=$((failn+1)); echo "FAIL argv:"; cat "$LASTLOG"; }
MUSTSAY='sacct_rows=4 sacct_nonterminal=0' run "clean: terminal sacct rows (incl CANCELLED by, array task)" 0 \
  FAKE_SA="$SAH
63124004|ensll5d_validation_first|gpu|regular|COMPLETED|0:0|a|b|c|d
63124005_3|ensll5d_validation_main|gpu|regular|COMPLETED|0:0|a|b|c|d
63020954|enspilotps_repeat|gpu|regular|CANCELLED by 112498|0:0|a|b|c|d
62979872|eav139_b2prd|cpu|regular|FAILED|11:0|a|b|c|d"
# --- live -> 4
MUSTSAY='^squeue: 1|CENSUS NOT EMPTY' run "planted squeue job row" 4 FAKE_SQ="$SQH
1|x|gpu|regular|PENDING|Priority|N/A|0:00|1:00"
run "planted sacct RUNNING" 4 FAKE_SA="$SAH
63124004|x|gpu|regular|RUNNING|0:0|a|b|c|d"
run "planted sacct PENDING array" 4 FAKE_SA="$SAH
63124005_[0-4%5]|x|gpu|regular|PENDING|0:0|a|b|c|d"
run "planted sacct unknown state (fail closed)" 4 FAKE_SA="$SAH
63124004|x|gpu|regular|WEIRD|0:0|a|b|c|d"
run "planted sacct REQUEUED" 4 FAKE_SA="$SAH
63124004|x|gpu|regular|REQUEUED|0:0|a|b|c|d"
# --- failed reads -> 3 (never "no jobs")
MUSTSAY='connect rc 255' run "ssh rc 255" 3 FAKE_MODE=sshfail
run "ssh rc 1 after full output" 3 FAKE_SSH_RC=1
run "empty output" 3 FAKE_MODE=empty
MUSTSAY='header' run "missing census header" 3 FAKE_MODE=nohdr
run "wrong user" 3 FAKE_USER=someoneelse
run "duplicated section" 3 FAKE_MODE=dbl
run "missing end marker" 3 FAKE_MODE=noend
run "extra malformed census line" 3 FAKE_MODE=xcen
run "section after end marker" 3 FAKE_MODE=trail
run "squeue rc 1" 3 FAKE_SQ_RC=1 FAKE_SQ="slurm_load_jobs error: Socket timed out"
run "sacct rc 1" 3 FAKE_SA_RC=1
run "squeue prints nothing (no header)" 3 FAKE_SQ=
run "sacct prints nothing (no header)" 3 FAKE_SA=
run "squeue header altered" 3 FAKE_SQ='JOBID|NAME|PARTITION|QOS|STATE|REASON|START_TIME|TIME'
run "sacct header altered" 3 FAKE_SA='JobID|JobName|State'
run "squeue error text, rc 0" 3 FAKE_SQ="slurm_load_jobs error: Unable to contact slurm controller"
run "sacct short row" 3 FAKE_SA="$SAH
63124004|x|gpu|COMPLETED"
run "sacct row bad id" 3 FAKE_SA="$SAH
abc|x|gpu|regular|COMPLETED|0:0|a|b|c|d"
MUSTSAY='LOCAL WALL' run "local wall" 3 COV2D_TEST_WALL=1 FAKE_SLEEP=5
# --- refusals -> 2
mkdir -p "$T/home/.cov2d"; : > "$T/home/.cov2d/window.lock"
MUSTSAY='window lock exists' run "window lock present" 2
rm -f "$T/home/.cov2d/window.lock"; ln -s /nonexistent "$T/home/.cov2d/window.lock"
run "dangling window.lock symlink" 2
rm -f "$T/home/.cov2d/window.lock"
n=$((n+1)); out=$(COV2D_TEST_REMOTE=x bash "$TOOL" "$T/o-novar" 2>&1); got=$?
[ "$got" = 2 ] && { pass=$((pass+1)); echo "ok   $n test vars without COV2D_TEST=1 (rc 2)"; } || { failn=$((failn+1)); echo "FAIL $n test vars w/o COV2D_TEST: rc $got"; }
n=$((n+1)); out=$(COV2D_TEST=2 bash "$TOOL" "$T/o-t2" 2>&1); got=$?
[ "$got" = 2 ] && { pass=$((pass+1)); echo "ok   $n COV2D_TEST=2 (rc 2)"; } || { failn=$((failn+1)); echo "FAIL $n COV2D_TEST=2: rc $got"; }
mkdir "$T/exists"
n=$((n+1)); out=$(COV2D_TEST=1 COV2D_TEST_HOME="$T/home" COV2D_TEST_REMOTE="$T/remote.sh" bash "$TOOL" "$T/exists" 2>&1); got=$?
[ "$got" = 2 ] && { pass=$((pass+1)); echo "ok   $n OUTDIR exists (rc 2)"; } || { failn=$((failn+1)); echo "FAIL $n OUTDIR exists: rc $got"; }
n=$((n+1)); out=$(COV2D_TEST=1 COV2D_TEST_HOME="$T/home" COV2D_TEST_REMOTE="$T/remote.sh" bash "$TOOL" rel/dir 2>&1); got=$?
[ "$got" = 2 ] && { pass=$((pass+1)); echo "ok   $n relative OUTDIR (rc 2)"; } || { failn=$((failn+1)); echo "FAIL $n relative OUTDIR: rc $got"; }
n=$((n+1)); out=$(bash "$TOOL" 2>&1); got=$?
[ "$got" = 2 ] && { pass=$((pass+1)); echo "ok   $n no args (rc 2)"; } || { failn=$((failn+1)); echo "FAIL $n no args: rc $got"; }
echo "RESULT pass=$pass fail=$failn"
[ "$failn" = 0 ] && [ "$pass" -gt 0 ]
