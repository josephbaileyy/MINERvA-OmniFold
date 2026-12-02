# FDBIAS N2c, connect 2 of 2 (FETCH): fed to `bash -s` on one Perlmutter login node by connect-n2c-fetch.sh. READ-ONLY:
# it writes nothing and runs no job. It finds the single fdbias_n2c job by name (sacct, since 2026-12-01), refuses
# unless exactly one exists and its state is terminal, then prints sacct's record and the fixed set of $RUN files, each
# with its sha256; nuwro.log itself is printed as a bounded tail.
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
[ -n "${FDBIAS_N2_TEST_ROOT:-}" ] && NS=$FDBIAS_N2_TEST_ROOT/ns         # the local harness only
RUN=$NS/run-n2c
stop() { echo "STOP $1"; echo "utc-end $(date -u +%FT%TZ)"; exit "${2:-9}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
rows=$(sacct -X -n -P -u "$USER" -S 2026-12-01 --name fdbias_n2c -o JobID,JobName,State,ExitCode,Start,End,Elapsed,ElapsedRaw,NNodes,NodeList 2>&1) \
  || stop "sacct failed: $rows"
n=$(printf '%s\n' "$rows" | grep -c '|fdbias_n2c|')
echo "== sacct (fdbias_n2c since 2026-12-01): $n row(s)"; printf '%s\n' "$rows"
[ "$n" = 1 ] || stop "expected exactly one fdbias_n2c job, found $n"
st=$(printf '%s\n' "$rows" | awk -F'|' '$2 == "fdbias_n2c" {print $3}' | sed 's/ by [0-9]*$//')
case "$st" in COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE) ;;
  *) stop "the job is not terminal: $st";; esac
echo "== run-n2c/ files"
for f in started start_utc.txt node.txt gates.txt env.txt ups.err preflight.txt preflight.rpath params.txt rc.txt outcome.txt end_utc.txt refused.txt nuwro.log.tail n2c-job.sh; do
  if [ -f "$RUN/$f" ]; then
    echo "--- $f sha256 $(sha256sum "$RUN/$f" | cut -d' ' -f1)"; head -n 400 "$RUN/$f"
  else
    echo "--- $f ABSENT"
  fi
done
for f in "$RUN"/slurm-*.out; do [ -f "$f" ] && { echo "--- $(basename "$f") sha256 $(sha256sum "$f" | cut -d' ' -f1)"; tail -n 200 "$f"; }; done
[ -f "$RUN/nuwro.log" ] && echo "--- nuwro.log bytes $(stat -c %s "$RUN/nuwro.log" 2>/dev/null) sha256 $(sha256sum "$RUN/nuwro.log" | cut -d' ' -f1) (tail above in nuwro.log.tail)"
echo "== run-n2c/home and compat symlinks"; ls -la "$RUN/home" "$RUN/home/bin" "$RUN/compat" 2>&1 | head -n 30
echo "utc-end $(date -u +%FT%TZ)"
