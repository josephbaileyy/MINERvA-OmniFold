#!/bin/bash
# Second-family read of LR's (b1) amendment 1 draft 4 delta closure (round 4, the last). Account: codex-school2. Model: gpt-6.2-sol high.
D="$HOME/second-reads/lr-b1amend-r4-20261207"
cd "$D/packet" || exit 2
date -u +%FT%TZ > "$D/start-codex2.txt"
CODEX_HOME="$HOME/.codex-school2" /Users/josephbailey/.local/bin/codex exec --skip-git-repo-check -C "$D/packet" --sandbox read-only -m gpt-6.2-sol -c model_reasoning_effort=high --output-last-message "$D/report-codex2.md" "$(cat "$D/prompt.txt")" > "$D/run-codex2.out" 2> "$D/run-codex2.err" < /dev/null
echo "rc=$?" > "$D/rc-codex2.txt"
date -u +%FT%TZ > "$D/end-codex2.txt"
