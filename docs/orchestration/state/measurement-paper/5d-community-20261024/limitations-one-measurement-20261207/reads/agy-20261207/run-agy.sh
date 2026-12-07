#!/bin/bash
# agy read of the one-measurement limitations table (draft 2, 2add5dd3c). agy, gemini-4-hydrogen-high.
# Packet: copies listed in SHA256SUMS-packet.txt (sha256, packet name, commit:path); none are committed.
D="$HOME/second-reads/lr-limits-agy-20261207"
cd "$D/packet" || exit 2
date -u +%FT%TZ > "$D/start-agy.txt"
/Users/josephbailey/.local/bin/agy -p "$(cat "$D/prompt.txt")" --model gemini-4-hydrogen-high --add-dir "$D/packet" --dangerously-skip-permissions --output-format text > "$D/report-agy.txt" 2> "$D/run-agy.err" < /dev/null
echo "rc=$?" > "$D/rc-agy.txt"
date -u +%FT%TZ > "$D/end-agy.txt"
