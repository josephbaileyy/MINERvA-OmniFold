# power_linux.sh: the Linux arm of the fleet power predicate (the director's ruling, 2026-12-13).
# PASS only if /etc/machine-id holds one machine-id that is listed exactly once in the COMMITTED allowlist
# docs/orchestration/fleet-hosts.txt (read from HEAD's blob, never the working file) AND /sys/class/power_supply
# is a readable directory with no BAT* entry. Anything else, including an unreadable, missing or empty file: REFUSED, exit 3.
# Sourced or rendered at the top level of a launcher that has `set -u`; the caller sets PP_REPO (a directory inside
# the checkout whose HEAD holds the allowlist; git runs with an empty environment, so an inherited GIT_DIR cannot
# redirect it). Shell options (noglob, nullglob, failglob) cannot hide a battery: find lists it. On PASS it sets power="fleet <host>". Edit only here; render_power.py
# pins this file's sha256 and renders it into every launcher, and each package's generator --check catches drift.
PP_MID=/etc/machine-id
PP_PSU=/sys/class/power_supply
PP_GIT=/usr/bin/git
PP_FIND=/usr/bin/find
PP_HOSTS=docs/orchestration/fleet-hosts.txt
[ -n "${PP_REPO:-}" ] && [ -d "$PP_REPO" ] || { echo "REFUSED: power: no checkout to read $PP_HOSTS from"; exit 3; }
[ -f "$PP_MID" ] && [ -r "$PP_MID" ] && [ -s "$PP_MID" ] || { echo "REFUSED: power: $PP_MID is missing, unreadable or empty"; exit 3; }
pp_mid=$(< "$PP_MID") || { echo "REFUSED: power: cannot read $PP_MID"; exit 3; }
[[ $pp_mid =~ ^[0-9a-f]{32}$ ]] || { echo "REFUSED: power: $PP_MID is not one 32-hex machine-id"; exit 3; }
pp_list=$(/usr/bin/env -i PATH=/usr/bin:/bin "$PP_GIT" --no-replace-objects -C "$PP_REPO" show "HEAD:$PP_HOSTS" 2>/dev/null) || { echo "REFUSED: power: no committed $PP_HOSTS at HEAD"; exit 3; }
[ -n "$pp_list" ] || { echo "REFUSED: power: $PP_HOSTS is empty"; exit 3; }
pp_re=$'^[0-9a-f]{32}\t([^\t]+)\t([^\t]+)\t([^\t]+)$'
pp_n=0; pp_host=
while IFS= read -r pp_row; do
  case "$pp_row" in ''|'#'*) continue ;; esac
  [ "${pp_row%%$'\t'*}" = "$pp_mid" ] || continue
  [[ $pp_row =~ $pp_re ]] || { echo "REFUSED: power: $PP_HOSTS row for this machine is not 4 tab-separated columns"; exit 3; }
  pp_n=$((pp_n + 1)); pp_host=${BASH_REMATCH[1]}
done <<< "$pp_list"
[ "$pp_n" -eq 1 ] || { echo "REFUSED: power: machine-id $pp_mid is listed $pp_n times in $PP_HOSTS, not once"; exit 3; }
[ -d "$PP_PSU" ] && [ -r "$PP_PSU" ] && [ -x "$PP_PSU" ] || { echo "REFUSED: power: $PP_PSU is missing or unreadable"; exit 3; }
pp_b=$("$PP_FIND" "$PP_PSU" -mindepth 1 -maxdepth 1 -name 'BAT*' -print -quit 2>/dev/null) || { echo "REFUSED: power: cannot list $PP_PSU"; exit 3; }
[ -z "$pp_b" ] || { echo "REFUSED: power: battery $pp_b present"; exit 3; }
power="fleet $pp_host"
