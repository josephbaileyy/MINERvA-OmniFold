#!/bin/bash
# Second-family read of LR's fence self-record exemption (PR #1801 non-test diff). Account: agy. Model: gemini-4-hydrogen-high.
cd "$HOME/second-reads/lr-fence-self-20261207/packet" || exit 2
date -u +%FT%TZ > ../start-agy.txt
"$HOME/.local/bin/agy" --model gemini-4-hydrogen-high --dangerously-skip-permissions --print-timeout 20m0s -p "$(cat ../prompt.txt)" > ../report-agy.md 2> ../run-agy.err < /dev/null
echo "rc=$?" > ../rc-agy.txt
date -u +%FT%TZ > ../end-agy.txt
