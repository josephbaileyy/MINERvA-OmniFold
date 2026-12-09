#!/bin/bash
# Mac side of the fix study's step (ii) connect. It refuses unless fs2_submit.sh has the sha256 the director was sent ($1),
# and unless NERSC's status API reports Perlmutter active. It ships the script to a /dev/shm copy on a login node and
# runs it there with stdin from /dev/null, so nothing in it can eat its own script. ssh's rc is read unpiped.
HERE=$(cd "$(dirname "$0")" && pwd)
S=$HERE/fs2_submit.sh
want=${1:?sha256 sent to the director}
got=$(shasum -a 256 "$S" | cut -d' ' -f1)
[ "$got" = "$want" ] || { echo "refusing: fs2_submit.sh is $got, not $want" >&2; exit 2; }
status=$(curl -s --max-time 30 https://api.nersc.gov/api/v1.2/status/perlmutter)
echo "perlmutter status: $status"
case "$status" in
  *'"status":"active"'*) ;;
  *) echo "refusing: Perlmutter is not reported active" >&2; exit 3 ;;
esac
ssh -o ControlPath=none -o BatchMode=yes saul.nersc.gov \
  'f=$(mktemp /dev/shm/fs2.XXXXXX) && cat > "$f" && bash "$f" "$f" < /dev/null' < "$S"
rc=$?
echo "ssh rc=$rc"
exit $rc
