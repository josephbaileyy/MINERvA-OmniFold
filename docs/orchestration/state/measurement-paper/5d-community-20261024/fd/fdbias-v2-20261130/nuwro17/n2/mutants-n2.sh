#!/bin/bash
# n2-mutants.sh <n2 dir> <work dir>: each mutant edits ONE line of a COPY of the package; the harness must fail
set -u
N=$1; W=$2
mut() {  # mut <name> <file> <python: old> <new>
  local d="$W/$1"; mkdir -p "$d/pkg" "$d/h"; cp "$N"/*.sh "$N"/make_n2.py "$d/pkg/"
  python3 -I - "$d/pkg/$2" "$3" "$4" <<'PY' || { echo "MUTANT $1: NOT APPLIED"; return; }
import sys; p, a, b = sys.argv[1:]; t = open(p).read()
assert t.count(a) == 1, (p, a, t.count(a)); open(p, "w").write(t.replace(a, b))
PY
  bash "$d/pkg/harness-n2.sh" "$d/h" > "$d/out.txt" 2>&1; rc=$?
  echo "MUTANT $1: harness rc $rc ($(grep -c '  FAIL ' "$d/out.txt") failing checks) $([ $rc != 0 ] && echo KILLED || echo SURVIVED)"
}
mut rc139 n2-job.sh '[ "$rc" = 139 ] && done_with PROF-SEGFAULT 4 "nuwro died by SIGSEGV (rc 139)"' ':'
mut segvgrep n2-job.sh '[ "$segv" != 0 ] && done_with PROF-SEGFAULT' 'false && done_with PROF-SEGFAULT'
mut nounset n2-job.sh 'set +u
source' 'source'
mut emptyld n2-job.sh 'case ":$LD_LIBRARY_PATH:" in *::*)' 'case ":$LD_LIBRARY_PATH:" in *:::::*)'
mut trailing n2-job.sh 'export LD_LIBRARY_PATH="${GENIE_COMPAT}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"' 'export LD_LIBRARY_PATH="${GENIE_COMPAT}:${LD_LIBRARY_PATH}"'
mut flavour n2-job.sh '*Darwin*|*-debug*|*-dbg*)' '*NoSuchFlavour*)'
mut shadow n2-job.sh 'bad="$bad $lib(RPATH-SHADOW)"' ':'
mut rpathtok n2-job.sh "case \"\$r\" in *'\$'*)" "case \"\$r\" in *'@@@'*)"
mut readelf n2-job.sh 'else echo "READELF-FAIL $lib -> $hit"; bad="$bad $lib(READELF-FAIL)"; fi' 'else :; fi'
mut shimpin n2-job.sh '[ "$sh" = "$pin" ] ||' 'true ||'
mut exittrap n2-job.sh 'trap on_exit EXIT;' 'trap : EXIT;'
mut keepfirst n2-job.sh '  [ -d "$RUN" ] && echo "$(date -u +%FT%TZ) job ${SLURM_JOB_ID:-none} refused: run/ already started" >> "$RUN/refused.txt"' '  echo PASS2 > "$RUN/outcome.txt"'
mut timeout137 n2-job.sh '{ [ "$rc" = 137 ] && [ "$wall" -ge 1440 ]; }' '[ "$rc" = 137 ]'
mut capexact submit-remote.sh '[ $((chs + 1800)) -le 2160 ]' '[ $((chs + 1800)) -le 2161 ]'
mut rpathempty n2-job.sh "grep -E '^:|::|:\$|^\$'" "grep -E '^@@@\$'"
mut trapexit n2-job.sh 'date -u +%FT%TZ > "$RUN/end_utc.txt"; exit 6; }' 'date -u +%FT%TZ > "$RUN/end_utc.txt"; }'
mut liveness submit-remote.sh '[ "$all" -ge 1 ] ||' 'true ||'
mut malformed submit-remote.sh '[ -z "$malformed" ] ||' 'true ||'
mut embedpin submit-remote.sh '[ -n "$got" ] && [ "$got" = "$JOB_PIN" ] || stop "the embedded' 'true || stop "the embedded'
mut fetchone fetch-remote.sh '[ "$n" = 1 ] ||' 'true ||'
