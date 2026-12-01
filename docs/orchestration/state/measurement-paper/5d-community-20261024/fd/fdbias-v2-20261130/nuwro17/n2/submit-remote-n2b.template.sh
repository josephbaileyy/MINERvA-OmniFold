# FDBIAS N2b, connect 1 of 2 (SUBMIT): fed to `bash -s` on one Perlmutter login node by connect-n2b-submit.sh. N2 again
# after N2's OTHER-FAIL (UPS: "has no v17_01 version"), with the director's N2b rulings of 2026-12-01 (option 2a). It
# refuses, submitting nothing, unless every gate holds. It writes only $NS/products/.upsfiles/dbconfig (once, a pinned
# copy of CVMFS's) and $NS/run-n2b/ (the job script and Slurm's output), and submits one job, fdbias_n2b, to the debug
# QOS. The job script is embedded below; its sha256 must equal JOB_PIN BEFORE anything is written, and the file
# written must hash to JOB_PIN again before sbatch.
#   gates, in order: the embedded job's pin; N1's namespace exists; $NS/run-n2b does not; squeue succeeds and shows no
#   fdbias_ job; sacct succeeds, returns at least one row of any name since 2026-11-30, and every fdbias_ row has 4
#   fields with integer ElapsedRaw and NNodes; the cap over ALL fdbias_ jobs (N2's included): node-s already charged
#   (ended jobs, ElapsedRaw x NNodes) plus this job's reserved 1800 (1 node x 30 min) must not exceed 2160;
#   then the UPS database file and the resolver gate (below); then run-n2b/ and sbatch.
# The UPS database file: N2-diag (out-n2diag-20261201) found no .upsfiles under $NS/products. The tarball's version
#   file gives a relative PROD_DIR (nuwro/v17_01) that only a dbconfig's PROD_DIR_PREFIX = ${UPS_THIS_DB} anchors.
#   The precedent is the PG lane's private product, whose .upsfiles holds only a read-only dbconfig
#   (3d-unfolding/genie/README-pg.md:32-33; pg_replay.sh:220 checks it against a pinned sha256). CVMFS's dbconfig must
#   equal DBC_PIN (taken by make_n2b.py from the diag's listing). If $NS/products/.upsfiles is absent, it is created
#   holding a copy (noclobber), chmod 444. If it exists, it must be a plain directory holding exactly one regular file,
#   dbconfig. Either way the copy must equal DBC_PIN and not be writable. Nothing here deletes or overwrites a file.
#   Accepted residuals (Grok read 1): a symlink swapped in between mkdir and the copy on the owner's own scratch is not
#   defended; a copy that fails half-way leaves .upsfiles behind and every retry refuses until it is removed by hand.
# The resolver gate (the director's reuse rule; N2's harness stubbed UPS): UPS's own read-only `ups list -aK+ nuwro
#   -z $NS/products`, the command and binary of the diag's probe. ups exits 0 even when it prints ERROR (the diag shows
#   it), so its rc decides nothing. It passes only if exactly one line starts with WANT and no line contains ERROR.
#   Otherwise the declared outcome is RESOLVER-REFUSED: the listing printed verbatim, nothing submitted, exit 7, and
#   N2b ends there (the dbconfig copy stays, as declared).
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
L=/cvmfs/larsoft.opensciencegrid.org/products
if [ -n "${FDBIAS_N2_TEST_ROOT:-}" ]; then        # the local harness only
  NS=$FDBIAS_N2_TEST_ROOT/ns; L=$FDBIAS_N2_TEST_ROOT/cvmfs
fi
RUN=$NS/run-n2b
JOB_PIN=__JOB_PIN__
DBC_PIN=__DBC_PIN__
UPSBIN=$L/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups
WANT='"nuwro" "v17_01" "Linux64bit+2.6-2.12" "e10:prof"'
stop() { echo "STOP $1"; echo "utc-end $(date -u +%FT%TZ)"; exit "${2:-9}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
JOB=""; IFS= read -r -d '' JOB <<'N2_JOB_EOF'
__JOB__
N2_JOB_EOF
got=$(printf '%s' "$JOB" | sha256sum | cut -d' ' -f1)
echo "embedded job script sha256 ${got:-none} (pin $JOB_PIN)"
[ -n "$got" ] && [ "$got" = "$JOB_PIN" ] || stop "the embedded job script is not its pin" 4
[ -d "$NS/products" ] || stop "N1's namespace is absent: $NS"
[ ! -L "$NS" ] && [ ! -L "$NS/products" ] || stop "$NS or $NS/products is a symlink (the writes below must land in N1's own directory)"
[ ! -e "$RUN" ] || stop "$RUN exists (N2b is single-use)"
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

U=$NS/products/.upsfiles
got=$(sha256sum "$L/.upsfiles/dbconfig" 2>/dev/null | cut -d' ' -f1)
echo "CVMFS dbconfig sha256 ${got:-none} (pin $DBC_PIN)"
[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "CVMFS's dbconfig is not its pin"
if [ -e "$U" ] || [ -L "$U" ]; then
  [ -d "$U" ] && [ ! -L "$U" ] || stop "$U exists and is not a plain directory"
  have=$(ls -A "$U" 2>&1)
  [ "$have" = dbconfig ] || stop "$U does not hold exactly one entry, dbconfig: $(printf '%s' "$have" | tr '\n' ' ')"
  [ -f "$U/dbconfig" ] && [ ! -L "$U/dbconfig" ] || stop "$U/dbconfig is not a regular file"
  echo "dbconfig already present in $U"
else
  mkdir "$U" || stop "mkdir $U"
  ( set -C; cat "$L/.upsfiles/dbconfig" > "$U/dbconfig" ) || stop "could not write $U/dbconfig"
  chmod 444 "$U/dbconfig" || stop "chmod 444 $U/dbconfig"
  echo "dbconfig copied into $U"
fi
got=$(sha256sum "$U/dbconfig" 2>/dev/null | cut -d' ' -f1)
echo "products dbconfig sha256 ${got:-none} (pin $DBC_PIN) mode $(stat -c %a "$U/dbconfig" 2>/dev/null)"
[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "$U/dbconfig is not its pin"
[ ! -w "$U/dbconfig" ] || stop "$U/dbconfig is writable"

[ -x "$UPSBIN" ] || stop "no ups binary $UPSBIN"
lst=$(timeout 60 env PRODUCTS="$NS/products" UPS_DIR="$(dirname "$(dirname "$UPSBIN")")" "$UPSBIN" list -aK+ nuwro -z "$NS/products" 2>&1); urc=$?
echo "== resolver: ups list -aK+ nuwro -z $NS/products (rc $urc, which decides nothing)"
printf '%s\n' "$lst"
echo "== end resolver listing"
hit=$(printf '%s\n' "$lst" | awk -v w="$WANT" 'index($0, w) == 1' | wc -l | tr -d ' ')
err=$(printf '%s\n' "$lst" | grep -c 'ERROR')
if [ "$hit" != 1 ] || [ "$err" != 0 ]; then
  echo "OUTCOME RESOLVER-REFUSED: $hit line(s) starting $WANT, $err line(s) with ERROR; nothing submitted; N2b ends here"
  echo "utc-end $(date -u +%FT%TZ)"; exit 7
fi
echo "resolver gate passed: 1 line starting $WANT, no ERROR"

mkdir "$RUN" || stop "mkdir $RUN"
printf '%s' "$JOB" > "$RUN/n2b-job.sh" || stop "could not write $RUN/n2b-job.sh" 4
got=$(sha256sum "$RUN/n2b-job.sh" | cut -d' ' -f1)
echo "job script sha256 ${got:-none} (pin $JOB_PIN)"
[ "$got" = "$JOB_PIN" ] || stop "the job script written is not its pin" 4
out=$(sbatch --parsable -o "$RUN/slurm-%j.out" -e "$RUN/slurm-%j.out" "$RUN/n2b-job.sh" 2>&1); s=$?
echo "sbatch rc $s: $out"
[ "$s" = 0 ] || stop "sbatch failed" 4
echo "SUBMITTED fdbias_n2b job $out"
echo "utc-end $(date -u +%FT%TZ)"
