#!/bin/bash
# FDBIAS A0-L v2.2, run 2 (local only: no network, no NERSC). Runs `python3 -I a0l.py --out run-2/a0l.json` once, on a
# clean committed tree at the head named in the director's GO, and leaves the record UNCOMMITTED and UNREAD for the lane
# to commit first. Usage: bash launch-a0l-run2.sh <40-hex head named in the GO>
# Every gate fails closed: any refusal prints one LAUNCH :: FAIL line and exits nonzero before a0l.py runs.
set -Eeuo pipefail
fail() { echo "LAUNCH :: FAIL $1"; exit 3; }
trap 'echo "LAUNCH :: FAIL unexpected error at line $LINENO"; exit 4' ERR
SELF=$(cd "$(/usr/bin/dirname "$0")" && pwd -P)/$(/usr/bin/basename "$0")

WT=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad/wtRun2
A0L=$WT/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0l
RS=$WT/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/manifest/readset.py
PY=/Users/josephbailey/miniconda3/bin/python3
GIT=/usr/bin/git
SCR=/private/tmp/claude-501/-Users-josephbailey-local-research-MINERvA-OmniFold/7e3f49f7-e8e4-452d-b380-399d4f6c529e/scratchpad/a0l-run2/out
A0L_SHA=a67f388347c9bc7c5b9a49666230cdaa848967dd89cc7b65a32997bbba49d764
RS_SHA=0f80af67c14f222d253058ac0688609a05fe783a420e1a0b15333291cd50dedd

[ $# -eq 1 ] || fail "usage: one argument, the head named in the GO"
EXPECT=$1
[[ $EXPECT =~ ^[0-9a-f]{40}$ ]] || fail "the GO head is not 40 hex"
H=$($GIT -C "$WT" rev-parse --verify HEAD^{commit}) || fail "rev-parse"
[ "$H" = "$EXPECT" ] || fail "HEAD $H is not the GO head"
ST=$(GIT_OPTIONAL_LOCKS=0 $GIT -C "$WT" status --porcelain --untracked-files=all) || fail "git status"
[ -z "$ST" ] || fail "the run worktree is not clean (tracked or untracked)"
[ "$(/usr/bin/shasum -a 256 "$A0L/a0l.py" | /usr/bin/cut -c1-64)" = "$A0L_SHA" ] || fail "a0l.py is not $A0L_SHA"
[ "$(/usr/bin/shasum -a 256 "$RS" | /usr/bin/cut -c1-64)" = "$RS_SHA" ] || fail "readset.py is not $RS_SHA"
[ ! -e "$A0L/run-2" ] || fail "run-2 already exists (the run is once only)"
[ ! -e "$SCR" ] || fail "the scratch output dir already exists"
/bin/mkdir -m 0700 "$SCR"

{ echo "head $H"; echo "python $PY $("$PY" -c 'import sys; print(sys.version.split()[0])')"; echo "git $($GIT --version)";
  echo "start-utc $(/bin/date -u +%FT%TZ)"; } > "$SCR/env.txt"
cd "$A0L"
RC=0
/usr/bin/env -i PATH=/usr/bin:/bin HOME="$HOME" LC_ALL=C "$PY" -I a0l.py --out run-2/a0l.json \
  > "$SCR/stdout.txt" 2> "$SCR/stderr.txt" || RC=$?
echo "end-utc $(/bin/date -u +%FT%TZ)" >> "$SCR/env.txt"
echo "$RC" > "$SCR/rc.txt"
[ "$($GIT -C "$WT" rev-parse HEAD)" = "$H" ] || fail "HEAD moved during the run"
/bin/mkdir -p "$A0L/run-2"
for f in stdout.txt stderr.txt rc.txt env.txt; do /bin/cp "$SCR/$f" "$A0L/run-2/$f"; done
/bin/cp "$SELF" "$A0L/run-2/launch-a0l-run2.sh"
(cd "$A0L/run-2" && /usr/bin/shasum -a 256 $(/bin/ls | /usr/bin/grep -v '^SHA256SUMS$') > SHA256SUMS)
trap - ERR
echo "LAUNCH :: DONE rc=$RC head=$H (record uncommitted and unread)"
