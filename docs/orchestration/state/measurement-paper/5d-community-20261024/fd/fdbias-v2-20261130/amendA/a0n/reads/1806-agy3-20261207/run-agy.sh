#!/bin/bash
# Third agy read of #1806: the delta since 57e73985 (the "//" fix, read 2's MINOR) in the final non-test diff.
# agy, gemini-4-hydrogen-high. Packet: copies at 0a30a31b; listed in SHA256SUMS-packet.txt.
D="$HOME/second-reads/lr-1806-agy3-20261207"
cd "$D/packet" || exit 2
date -u +%FT%TZ > "$D/start-agy.txt"
/Users/josephbailey/.local/bin/agy -p "$(cat "$D/prompt.txt")" --model gemini-4-hydrogen-high --add-dir "$D/packet" --dangerously-skip-permissions --output-format text > "$D/report-agy.txt" 2> "$D/run-agy.err" < /dev/null
echo "rc=$?" > "$D/rc-agy.txt"
date -u +%FT%TZ > "$D/end-agy.txt"
