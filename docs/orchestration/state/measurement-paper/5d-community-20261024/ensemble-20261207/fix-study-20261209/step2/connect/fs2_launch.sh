#!/bin/bash
# Mac side of the fix study's step (ii) connect.
#   fs2_launch.sh <sha256 of fs2_submit.sh sent to the director> <M, the merge commit on main the director names> \
#                 <cov2d's window token, ACK-COV2D-...: the submit runs only inside a window cov2d holds>
# It refuses unless fs2_submit.sh has that sha256, M is 40 hex, and NERSC's status API reports Perlmutter active. It
# ships the script to a /dev/shm copy on a login node and runs it there with M as its second argument and stdin from
# /dev/null, so nothing in it can eat its own script. ssh's rc is read unpiped.
HERE=$(cd "$(dirname "$0")" && pwd)
S=$HERE/fs2_submit.sh
want=${1:?sha256 sent to the director}
M=${2:?the merge commit M}
case "$M" in *[!0-9a-f]*) echo "refusing: M is not hex" >&2; exit 2 ;; esac
[ "${#M}" -eq 40 ] || { echo "refusing: M is not 40 hex" >&2; exit 2; }
TOKEN=$3
[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]{1,80}$ ]] || { echo "refusing: the token is not ACK-COV2D-[A-Za-z0-9-]" >&2; exit 2; }
got=$(shasum -a 256 "$S" | cut -d' ' -f1)
[ "$got" = "$want" ] || { echo "refusing: fs2_submit.sh is $got, not $want" >&2; exit 2; }
status=$(curl -s --max-time 30 https://api.nersc.gov/api/v1.2/status/perlmutter)
echo "perlmutter status: $status"
case "$status" in
  *'"status":"active"'*) ;;
  *) echo "refusing: Perlmutter is not reported active" >&2; exit 3 ;;
esac
ssh -o ControlPath=none -o BatchMode=yes saul.nersc.gov \
  "f=\$(mktemp /dev/shm/fs2.XXXXXX) && cat > \"\$f\" && bash \"\$f\" \"\$f\" $M $TOKEN < /dev/null" < "$S"
rc=$?
echo "ssh rc=$rc"
exit $rc
