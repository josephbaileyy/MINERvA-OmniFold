#!/bin/bash
# mutants-n2c.sh <n2 dir> <work dir>: each mutant edits ONE source string in a COPY of the package, the copy's launch
# files are regenerated (make_n2c.py, so every pin and BOUND stays consistent), and harness-n2c.sh runs on the copy.
# A mutant counts as KILLED only if a check FAILS inside its own target case (the "== <label>" the regex names);
# failures elsewhere are reported but do not count. rc 0 only if every mutant applied and was killed by its target.
set -u
N=$1; W=$2; BAD=0
mut() {  # mut <name> <source file> <target case regex> <old> <new>
  local d="$W/$1" hits other
  local o; mkdir -p "$d/h"
  mkdir -p "$d/pkg"; cp "$N"/*.sh "$N"/make_n2c.py "$d/pkg/"
  for o in out-n2diag-20261201 out-n2-fetch-20261201 out-n2b-fetch-20261201 out-n2cdiag-20261201; do mkdir -p "$d/pkg/$o"; cp "$N/$o/listing.out" "$d/pkg/$o/"; done
  python3 -I - "$d/pkg/$2" "$4" "$5" <<'PY' || { echo "MUTANT $1: NOT APPLIED"; BAD=$((BAD + 1)); return; }
import sys; p, a, b = sys.argv[1:]; t = open(p).read()
assert t.count(a) == 1, (p, a, t.count(a)); open(p, "w").write(t.replace(a, b))
PY
  (cd "$d/pkg" && python3 -I -B make_n2c.py > "$d/make.txt" 2>&1) || { echo "MUTANT $1: REGENERATION FAILED"; BAD=$((BAD + 1)); return; }
  bash "$d/pkg/harness-n2c.sh" "$d/h" > "$d/out.txt" 2>&1
  awk '/^== /{c=substr($0, 4)} /^  FAIL /{print c}' "$d/out.txt" | sort -u > "$d/failed-cases.txt"
  hits=$(grep -cE "$3" "$d/failed-cases.txt"); other=$(grep -cvE "$3" "$d/failed-cases.txt")
  if [ "$hits" -ge 1 ]; then echo "MUTANT $1: KILLED by its target ($hits target case(s) failing; $other other)"
  else echo "MUTANT $1: SURVIVED its target ('$3'); $other other case(s) failing"; BAD=$((BAD + 1)); fi
}
T=submit-remote-n2b.template.sh; J=n2b-job.sh; M=make_n2c.py
# ---- N2b's new code
mut dbcsrc $T '^U6 ' '[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "CVMFS' 'true || stop "CVMFS'
mut dbccopy $T '^U9 ' '[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "$U/dbconfig is not its pin"' 'true || stop "$U/dbconfig is not its pin"'
mut dbcexact $T '^U8 ' '[ "$have" = dbconfig ] ||' 'true ||'
mut dbcplain $T '^U11 ' '[ -d "$U" ] && [ ! -L "$U" ] ||' '[ -d "$U" ] ||'
mut dbcreg $T '^U12 ' '[ -f "$U/dbconfig" ] && [ ! -L "$U/dbconfig" ] ||' '[ -f "$U/dbconfig" ] ||'
mut dbcro $T '^U10 ' '[ ! -w "$U/dbconfig" ] ||' 'true ||'
mut dbcchmod $T '^S5 ' 'chmod 444 "$U/dbconfig" ||' 'true ||'
mut resolvhit $T '^U4 ' '[ "$hit" != 1 ] ||' '[ "$hit" = 0 ] ||'
mut resolverr $T '^U2 ' ' || [ "$err" != 0 ]; then' '; then'
mut rctrust $T '^U1 ' 'if [ "$hit" != 1 ] || [ "$err" != 0 ]; then' 'if [ "$urc" != 0 ]; then'
mut refusedexit $T '^U1 ' 'echo "utc-end $(date -u +%FT%TZ)"; exit 7' 'echo "utc-end $(date -u +%FT%TZ)"; exit 0'
mut capall $T '^U15 ' "\$1 ~ /^fdbias_/ && \$2 !~" "\$1 ~ /^fdbias_nX/ && \$2 !~"
mut prodplain $T '^U16 ' '[ ! -L "$NS" ] && [ ! -L "$NS/products" ] ||' 'true ||'
mut anchor $T '^U17 ' "'index(\$0, w) == 1'" "'index(\$0, w) > 0'"
mut mode400 $T '^S5 ' 'chmod 444 "$U/dbconfig"' 'chmod 400 "$U/dbconfig"'
# ---- N2c's new code (in make_n2c.py, the generator that writes it)
mut compatname $M '^J24b ' '[ "$lib" = liblzma.so.0 ] ||' 'true ||'
mut compatpin $M '^J28 ' '[ "$sh" = "$LZMA_PIN" ] ||' 'true ||'
mut lzmagate $M '^J25 ' '[ -n "$got" ] && [ "$got" = "$LZMA_PIN" ] || done_with' 'true || done_with'
mut exactcompat $M '^J24 ' '[ "$(ls -A "$COMPAT")" = liblzma.so.0 ] ||' 'true ||'
mut mkdirp $M '^J27 ' 'mkdir "$COMPAT" && ln -s' 'mkdir -p "$COMPAT" && ln -s'
mut compatlast $M '^J1 ' 'export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$COMPAT"' 'export LD_LIBRARY_PATH="$COMPAT:$LD_LIBRARY_PATH"'
mut pcrepin $M '^P ' "f'SHIM_PINS=\"libpcre.so.0={pcre} libcrypto.so.10='" "'SHIM_PINS=\"libcrypto.so.10='"
mut jobname $M '^S5 ' '("#SBATCH -J fdbias_n2b\n", "#SBATCH -J fdbias_n2c\n", 1),' '("#SBATCH -J fdbias_n2b\n", "#SBATCH -J fdbias_n2b\n", 1),'
mut fetchname $M '^F5 ' '("fdbias_n2b", "fdbias_n2c", 6),' '("fdbias_n2b", "fdbias_n2b", 6),'
# ---- N2b's mutants, carried over
# ---- N2's mutants, carried over (the job via n2-job.sh; the submit via the template; the fetch via fetch-remote.sh)
mut rc139 $J '^J3 ' '[ "$rc" = 139 ] && done_with PROF-SEGFAULT 4 "nuwro died by SIGSEGV (rc 139)"' ':'
mut segvgrep $J '^J3b ' '[ "$segv" != 0 ] && done_with PROF-SEGFAULT' 'false && done_with PROF-SEGFAULT'
mut nounset $J '^J7c ' 'set +u
source' 'source'
mut emptyld $J '^J7e ' 'case ":$LD_LIBRARY_PATH:" in *::*)' 'case ":$LD_LIBRARY_PATH:" in *:::::*)'
mut trailing $J '^J7d ' 'export LD_LIBRARY_PATH="${GENIE_COMPAT}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"' 'export LD_LIBRARY_PATH="${GENIE_COMPAT}:${LD_LIBRARY_PATH}"'
mut flavour $J '^J7f ' '*Darwin*|*-debug*|*-dbg*)' '*NoSuchFlavour*)'
mut shadow $J '^J17 ' 'bad="$bad $lib(RPATH-SHADOW)"' ':'
mut rpathtok $J '^J19b ' "case \"\$r\" in *'\$'*)" "case \"\$r\" in *'@@@'*)"
mut readelf $J '^J16 ' 'else echo "READELF-FAIL $lib -> $hit"; bad="$bad $lib(READELF-FAIL)"; fi' 'else :; fi'
mut shimpin $J '^J20 ' '[ "$sh" = "$pin" ] ||' 'true ||'
mut exittrap $J '^J7b ' 'trap on_exit EXIT;' 'trap : EXIT;'
mut keepfirst $J '^J12 ' '  [ -d "$RUN" ] && echo "$(date -u +%FT%TZ) job ${SLURM_JOB_ID:-none} refused: run/ already started" >> "$RUN/refused.txt"' '  echo PASS2 > "$RUN/outcome.txt"'
mut timeout137 $J '^J4b ' '{ [ "$rc" = 137 ] && [ "$wall" -ge 1440 ]; }' '[ "$rc" = 137 ]'
mut rpathempty $J '^J19c ' "grep -E '^:|::|:\$|^\$'" "grep -E '^@@@\$'"
mut trapexit $J '^J7b ' 'date -u +%FT%TZ > "$RUN/end_utc.txt"; exit 6; }' 'date -u +%FT%TZ > "$RUN/end_utc.txt"; }'
mut capexact $T '^S4b ' '[ $((chs + 1800)) -le 2160 ]' '[ $((chs + 1800)) -le 2161 ]'
mut liveness $T '^S8 ' '[ "$all" -ge 1 ] ||' 'true ||'
mut malformed $T '^S9 ' '[ -z "$malformed" ] ||' 'true ||'
mut embedpin $T '^S11 ' '[ -n "$got" ] && [ "$got" = "$JOB_PIN" ] || stop "the embedded' 'true || stop "the embedded'
mut fetchone fetch-remote-n2b.sh '^F2 ' '[ "$n" = 1 ] ||' 'true ||'
echo "MUTANTS not killed by their target: $BAD"
[ "$BAD" = 0 ]
