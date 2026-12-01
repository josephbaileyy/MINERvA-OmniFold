# FDBIAS N2, connect 1 of 2 (SUBMIT): fed to `bash -s` on one Perlmutter login node by connect-n2-submit.sh. It refuses,
# submitting nothing, unless every gate holds; it writes only $NS/run/ (the job script and Slurm's output) and submits
# one job, fdbias_n2, to the debug QOS. The job script is embedded below; its sha256 must equal JOB_PIN BEFORE run/ is
# made, and the file written must hash to JOB_PIN again before sbatch.
#   gates, in order: N1's namespace exists; $NS/run does not; squeue succeeds and shows no fdbias_ job; sacct succeeds,
#   returns at least one row of any name since 2026-11-30 (this account has run jobs since then, so an empty answer
#   means sacct is not answering), and every fdbias_ row has 4 fields with integer ElapsedRaw and NNodes; the cap:
#   fdbias_ node-h already charged (ended jobs, ElapsedRaw x NNodes) plus this job's reserved 0.5 node-h (1 node x
#   30 min) must not exceed the STOP line 0.6 node-h, compared exactly in node-seconds (charged + 1800 <= 2160).
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
[ -n "${FDBIAS_N2_TEST_ROOT:-}" ] && NS=$FDBIAS_N2_TEST_ROOT/ns         # the local harness only
RUN=$NS/run
JOB_PIN=__JOB_PIN__
stop() { echo "STOP $1"; echo "utc-end $(date -u +%FT%TZ)"; exit "${2:-9}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
JOB=""; IFS= read -r -d '' JOB <<'N2_JOB_EOF'
__JOB__
N2_JOB_EOF
got=$(printf '%s' "$JOB" | sha256sum | cut -d' ' -f1)
echo "embedded job script sha256 ${got:-none} (pin $JOB_PIN)"
[ -n "$got" ] && [ "$got" = "$JOB_PIN" ] || stop "the embedded job script is not its pin" 4
[ -d "$NS/products" ] || stop "N1's namespace is absent: $NS"
[ ! -e "$RUN" ] || stop "$RUN exists (N2 is single-use)"
act=$(squeue -h -u "$USER" -o '%j %T' 2>&1) || stop "squeue failed: $act"
busy=$(printf '%s\n' "$act" | awk '$1 ~ /^fdbias_/')
[ -z "$busy" ] || stop "an fdbias_ job is pending or running: $busy"
rows=$(sacct -X -n -P -u "$USER" -S 2026-11-30 -o JobName,State,ElapsedRaw,NNodes 2>&1) || stop "sacct failed: $rows"
all=$(printf '%s\n' "$rows" | grep -c '[^[:space:]]')
[ "$all" -ge 1 ] || stop "sacct returned no rows at all since 2026-11-30 (not answering?)"
malformed=$(printf '%s\n' "$rows" | awk -F'|' '$1 ~ /^fdbias_/ && (NF != 4 || $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/)')
[ -z "$malformed" ] || stop "a malformed fdbias_ sacct row: $malformed"
chs=$(printf '%s\n' "$rows" | awk -F'|' '$1 ~ /^fdbias_/ && $2 !~ /^(PENDING|RUNNING|REQUEUED|SUSPENDED)/ {s += $3 * $4} END {printf "%d", s}') \
  || stop "the charge sum failed"
printf '%s' "$chs" | grep -qE '^[0-9]+$' || stop "the charge sum is not an integer: '$chs'"
echo "sacct rows since 2026-11-30: $all; fdbias_ charged so far $chs node-s; this job reserves 1800 node-s (0.5 node-h); STOP line 2160 node-s (0.6 node-h)"
[ $((chs + 1800)) -le 2160 ] || stop "the cap: $chs + 1800 > 2160 node-s"
mkdir "$RUN" || stop "mkdir $RUN"
printf '%s' "$JOB" > "$RUN/n2-job.sh" || stop "could not write $RUN/n2-job.sh" 4
got=$(sha256sum "$RUN/n2-job.sh" | cut -d' ' -f1)
echo "job script sha256 ${got:-none} (pin $JOB_PIN)"
[ "$got" = "$JOB_PIN" ] || stop "the job script written is not its pin" 4
out=$(sbatch --parsable -o "$RUN/slurm-%j.out" -e "$RUN/slurm-%j.out" "$RUN/n2-job.sh" 2>&1); s=$?
echo "sbatch rc $s: $out"
[ "$s" = 0 ] || stop "sbatch failed" 4
echo "SUBMITTED fdbias_n2 job $out"
echo "utc-end $(date -u +%FT%TZ)"
