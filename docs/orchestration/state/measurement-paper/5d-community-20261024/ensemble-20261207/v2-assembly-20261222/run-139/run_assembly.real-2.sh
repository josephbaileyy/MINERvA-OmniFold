#!/bin/bash
# Version 2's real assembly on this machine, then the independent checker. Both start through v2_run_zen.py. Nothing is committed here.
#   run_assembly.sh real NEW_FOLDER B4_FOLDER B4_MANIFEST_SHA256 B4_REPORT_SHA256 B4_ROOT VERDICT_PATH VERDICT_SHA256
#   run_assembly.sh rehearsal NEW_FOLDER        batch 4 and the verdict left out, plumbing mode: no cross section is computed
# Paths in the repository are given from its root. NEW_FOLDER goes below O, outside the hub, mode 700. The tree must be a clean origin/main.
# The checker reads assembly.npz of a real run and assembly.json of a rehearsal. The assembler's own stdout names files only. Exit 0: both programs ended with 0 and every OpenBLAS was on its core.
set -u
W=/home/agent/ens-build-wt/v2-projection-20261222
D=/home/agent/director-tools/hub/v2-assembly-run-20261222
O=/home/agent/ens-build-data/v2-assembly
E=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
S=/home/agent/director-tools/hub/mutant-slots.txt
PY=/Users/josephbailey/miniconda3/bin/python3
CHECKER=$E/v2-assembly-checker-20261222/check_v2_assembly.py
stop() { echo "STOP: $*" >&2; exit 2; }
kind=${1:-}; name=${2:-}
case "$kind:$#" in real:8) made=assembly.npz; args=(--b4 "$3" "$4" "$5" "$6" --verdict "$7" "$8");; rehearsal:2) made=assembly.json; args=(--rehearsal);; *) stop "usage: see the first lines";; esac
[[ $name =~ ^[A-Za-z0-9-]+$ ]] || stop "NEW_FOLDER is a plain name"
cd "$W" && git fetch -q origin main || stop "no tree"
[ -z "$(git status --porcelain)" ] && [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || stop "the tree is not a clean origin/main"
sha256sum -c --quiet - <<PINS || stop "a program is not at its sha256"
3c508df079c859e586155a0f2762066524a59e25784c69b276c3191e085a36f1  nd-unfolding/v2_s1_assemble.py
16c466822d456c7a917af5adf71520271c4830e4ead3c697c0a8fa49c55ee9e9  nd-unfolding/v2_run_zen.py
529854d8a8acb251dbc4a8a2b0694235efbe00dd938117c8cf1367234df30bc7  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-checker-20261222/check_v2_assembly.py
679ce772c001b067f46100b7ec9045dbbd1fe8e6535651eb4d9489c69e79e032  /home/agent/director-tools/hub/v2-assembly-run-20261222/mk_assembly_inputs.py
PINS
umask 077; mkdir -p "$O" && chmod 700 "${O%/*}" "$O" || stop "no output folder"
out=$O/$name; mkdir "$out" || stop "NEW_FOLDER exists"
"$PY" -I -B "$D/mk_assembly_inputs.py" --repo "$W" --out "$out/inputs.json.txt" "${args[@]}" > "$out/inputs.sha256.txt" || stop "no inputs file"
i=$(cat "$out/inputs.sha256.txt")
printf 'START\tens-build\tv2 assembly (%s), 1 process, nice 19. START %s\n' "$kind" "$(date -u +%FT%TZ)" >> "$S"
date -u +%FT%TZ > "$out/utc.txt"
nice -n 19 /usr/bin/time -v -o "$out/assembler.time.txt" "$PY" -I -B nd-unfolding/v2_run_zen.py nd-unfolding/v2_s1_assemble.py \
  --inputs "$out/inputs.json.txt" --expect-inputs-sha256 "$i" --out "$out/assembly.npz" > "$out/assembler.txt" 2>&1; ra=$?
rc=not-run
if [ "$ra" = 0 ]; then
  a=$(sha256sum < "$out/$made" | cut -c1-64)
  nice -n 19 /usr/bin/time -v -o "$out/checker.time.txt" "$PY" -I -B nd-unfolding/v2_run_zen.py "$CHECKER" \
    --inputs "$out/inputs.json.txt" --expect-inputs-sha256 "$i" --assembly "$out/$made" --expect-assembly-sha256 "$a" \
    --out "$out/check.json" > "$out/checker.txt" 2>&1; rc=$?
fi
date -u +%FT%TZ >> "$out/utc.txt"
printf 'END\tens-build\tv2 assembly (%s): assembler rc %s, checker rc %s. END %s\n' "$kind" "$ra" "$rc" "$(date -u +%FT%TZ)" >> "$S"
echo "$kind; main $(git rev-parse HEAD); assembler rc $ra; checker rc $rc" | tee "$out/run.txt"
grep -h "v2_run_zen" "$out/assembler.txt" "$out/checker.txt" 2>/dev/null
(cd "$out" && sha256sum -- * > SHA256SUMS); [ "$ra" = 0 ] && [ "$rc" = 0 ]
