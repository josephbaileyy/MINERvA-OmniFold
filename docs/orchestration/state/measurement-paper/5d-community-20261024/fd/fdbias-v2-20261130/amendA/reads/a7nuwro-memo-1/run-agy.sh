#!/bin/bash
# Second-family read of LR's A7_nuwro coverage memo (PR #1807). Account: agy. Model: gemini-4-hydrogen-high.
cd "$HOME/second-reads/lr-a7nuwro-memo-20261207/packet" || exit 2
date -u +%FT%TZ > ../start-agy.txt
"$HOME/.local/bin/agy" --model gemini-4-hydrogen-high --dangerously-skip-permissions --print-timeout 20m0s -p "$(cat ../prompt.txt)" > ../report-agy.txt 2> ../run-agy.err < /dev/null
echo "rc=$?" > ../rc-agy.txt
date -u +%FT%TZ > ../end-agy.txt
