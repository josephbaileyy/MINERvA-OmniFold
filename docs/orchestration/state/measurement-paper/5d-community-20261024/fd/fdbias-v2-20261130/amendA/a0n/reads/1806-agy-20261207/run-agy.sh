#!/bin/bash
# Second-family read of #1806's non-test diff (fence entry "A0 coverage run 2", _coverage_closable, compare_submit_atimes,
# F5). agy, gemini-4-hydrogen-high. Packet: copies at PR head db063cec; listed in SHA256SUMS-packet.txt.
D="$HOME/second-reads/lr-1806-agy-20261207"
cd "$D/packet" || exit 2
date -u +%FT%TZ > "$D/start-agy.txt"
/Users/josephbailey/.local/bin/agy -p "$(cat "$D/prompt.txt")" --model gemini-4-hydrogen-high --add-dir "$D/packet" --dangerously-skip-permissions --output-format text > "$D/report-agy.txt" 2> "$D/run-agy.err" < /dev/null
echo "rc=$?" > "$D/rc-agy.txt"
date -u +%FT%TZ > "$D/end-agy.txt"
