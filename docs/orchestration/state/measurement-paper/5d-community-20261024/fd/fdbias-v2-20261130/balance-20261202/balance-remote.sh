# FDBIAS Amendment A pricing: a read-only NERSC balance read, fed to
# `env -u BASH_ENV bash --norc --noprofile -s` on one Perlmutter login node by connect-balance.sh.
# It runs `iris` once under `timeout 60` and prints only the iris lines whose first field is exactly m3246 or m3246_g,
# plus iris's header line (the first line whose first field is "Project", if any). It reads no file, writes nothing,
# and submits no job.
# Outcome lines: BALANCE-READ PASS (both rows found), or BALANCE-READ FAIL: <reason>.
set -u
set -o pipefail
export LC_ALL=C
echo "utc $(date -u +%FT%TZ 2>/dev/null)"
echo "node $(hostname 2>/dev/null)"
out=$(timeout 60 iris 2>/dev/null); rc=$?
echo "iris rc $rc"
if [ "$rc" = 124 ]; then echo "BALANCE-READ FAIL: iris timed out after 60 s"; exit 1; fi
if [ "$rc" != 0 ]; then echo "BALANCE-READ FAIL: iris rc $rc"; exit 1; fi
printf '%s\n' "$out" | awk '$1 == "Project" && !h { print "HDR " $0; h = 1 }'
printf '%s\n' "$out" | awk '$1 == "m3246" || $1 == "m3246_g" { print "ROW " $0 }'
n1=$(printf '%s\n' "$out" | awk '$1 == "m3246"' | grep -c .)
n2=$(printf '%s\n' "$out" | awk '$1 == "m3246_g"' | grep -c .)
echo "rows m3246 $n1 m3246_g $n2"
if [ "$n1" -ge 1 ] && [ "$n2" -ge 1 ]; then echo "BALANCE-READ PASS"; else echo "BALANCE-READ FAIL: a project row is missing"; exit 1; fi
echo "utc-end $(date -u +%FT%TZ 2>/dev/null)"
