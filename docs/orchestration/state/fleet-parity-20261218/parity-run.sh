#!/bin/bash
# ops parity run (director 2026-12-18 ~17:1xZ): vm_gates_v1.sh at one main sha, detached worktree, S under $HOME.
set -u
SHA=$1; REPO=$2; WT=$3; S=$4
[[ "$SHA" =~ ^[0-9a-f]{40}$ ]] || { echo "PARITY :: REFUSED sha"; exit 2; }
[ -e "$WT" ] && { echo "PARITY :: REFUSED $WT exists"; exit 2; }
[ -e "$S" ] && { echo "PARITY :: REFUSED $S exists"; exit 2; }
mkdir -p "$S" && chmod 700 "$S" || exit 2
git -C "$REPO" fetch -q origin || { echo "PARITY :: REFUSED fetch"; exit 2; }
git -C "$REPO" worktree add -q --detach "$WT" "$SHA" || { echo "PARITY :: REFUSED worktree add"; exit 2; }
[ "$(git -C "$WT" rev-parse HEAD)" = "$SHA" ] || { echo "PARITY :: REFUSED HEAD != sha"; exit 2; }
{ echo "host=$(hostname) sha=$SHA start=$(date -u +%FT%TZ)"; uname -sr; /srv/omnifold/venv/bin/python -V; pdfinfo -v 2>&1 | head -1; /usr/local/texlive/2024/bin/x86_64-linux/biber --version; } > "$S/env.txt" 2>&1
setsid nohup bash -c "bash /home/agent/journal-editor-tools/vm_gates_v1.sh '$S' '$WT' --require-clean > '$S/gates.txt' 2>&1; echo rc=\$? > '$S/rc'" < /dev/null > /dev/null 2>&1 &
echo "PARITY :: STARTED pid=$! S=$S WT=$WT"
