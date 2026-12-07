set -u; export LC_ALL=C
for t in hsi hpssquota cmp tar sha256sum; do command -v "$t" > /dev/null || { echo "no $t"; exit 9; }; done
q=$(hpssquota < /dev/null 2>&1) || { echo "hpssquota failed"; exit 9; }; printf '%s\n' "$q"
tob() { awk -v v="$1" 'BEGIN { n = v + 0; u = v; sub(/^[0-9.]+/, "", u)
  m = (u == "B") ? 1 : (u == "KiB") ? 1024 : (u == "MiB") ? 1048576 : (u == "GiB") ? 1073741824 : (u == "TiB") ? 1099511627776 : (u == "PiB") ? 1125899906842624 : -1
  if (m < 0 || v !~ /^[0-9.]+[KMGTP]?i?B$/) { print "BAD"; exit } printf "%.0f\n", n * m }'; }
ql=$(printf '%s\n' "$q" | grep 'usage on HPSS' | head -1)
used=$(tob "$(printf '%s\n' "$ql" | awk -F'|' '{ gsub(/ /, "", $3); print $3 }')")
quota=$(tob "$(printf '%s\n' "$ql" | awk -F'|' '{ gsub(/ /, "", $4); print $4 }')")
case "$used$quota" in *BAD*|"") echo "cannot read the HPSS line: '$ql'"; exit 9;; esac
echo "HPSS used $used of $quota bytes; need 92139520"
[ $(( used + 92139520 )) -le "$quota" ] || { echo "does not fit the HPSS quota"; exit 9; }
hsi -q "mkdir -p /home/j/josephrb/ibucovf-fetchbulk-tars-20261206" < /dev/null 2>&1 || { echo "hsi mkdir"; exit 9; }
ls=$(hsi -q "ls -l /home/j/josephrb/ibucovf-fetchbulk-tars-20261206" < /dev/null 2>&1) || { echo "hsi ls"; exit 9; }; printf '%s\n' "$ls"
printf '%s\n' "$ls" | grep -Eq "(^|[[:space:]/])\.?fetch-bulk-tars-20261206T235621Z\.(tar|tar\.part|put-pilot)\$"; g=$?
case "$g" in 0) echo "/home/j/josephrb/ibucovf-fetchbulk-tars-20261206 already holds a name"; exit 9;; 1) echo "no name in /home/j/josephrb/ibucovf-fetchbulk-tars-20261206";; *) echo "grep rc $g"; exit 9;; esac
d=$(mktemp -d /tmp/cov2d-fbtars.XXXXXX) || { echo "mktemp"; exit 9; }
printf 'cov2d fbtars pilot %s\n' "$(date -u +%FT%TZ)" > "$d/p"
hsi -q "put - : /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/.fetch-bulk-tars-20261206T235621Z.put-pilot" < "$d/p" 2>&1; pp=$?
hsi -q "get - : /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/.fetch-bulk-tars-20261206T235621Z.put-pilot" < /dev/null > "$d/b" 2>/dev/null; pg=$?
cmp -s "$d/p" "$d/b"; pc=$?
hsi -q "rm /home/j/josephrb/ibucovf-fetchbulk-tars-20261206/.fetch-bulk-tars-20261206T235621Z.put-pilot" < /dev/null 2>&1; pr=$?
rm -f -- "$d/p" "$d/b"; rmdir -- "$d"
echo "pilot put rc=$pp get rc=$pg cmp rc=$pc rm rc=$pr"
[ "$pp$pg$pc$pr" = 0000 ] || { echo "the pilot failed"; exit 9; }
tar --version < /dev/null | head -1
echo PREP-OK
