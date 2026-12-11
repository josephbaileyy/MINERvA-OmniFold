Second-family reads of binding 2 amendment 1 (codex-school), and cov2d's fence-logic review texts.
b2-a1-r1: read 1 (head da0e09a7). b2-a1-r2: the ONE delta re-check (head fe03f854). Each holds the prompt, the packet's
provenance and sha256 list, the reader's report, rc, account, UTC times and run header, our DISPOSITIONS.txt, and the
red-at records of the STOP tests. b2-a1-r1 also holds cov2d's review, re-check and final texts (verbatim) and one
mutant spot-check.
Not committed: the packets' input copies, the diffs sent to cov2d, and the reader transcripts. These hold copies of
tracked files. b2-a1-r1/codex/header.txt is cut at the end of the run header,
because the original file also held the run log. The fixes made after read 2 (9d5bf9859) have had no second-family read.

Binding 2 AMENDMENT 2 (2026-12-10): b2-a2-r1 is the second-family read (codex-school, gpt-6.2-sol high; REVISE, 5 MAJOR
+ 2 MINOR). b2-a2-r2 is the ONE delta re-check (Copilot CLI --model auto, which ran gpt-6-luna; REVISE). Each holds the
prompt, the packet's provenance and sha256 list, the report verbatim, rc, account and UTC times, and DISPOSITIONS.txt.
b2-a2-r1 also holds the run header; b2-a2-r2 holds usage.json and attempts.txt (two earlier attempts that wrote no
report). The fixes made after read b2-a2-r2 (a89d38d5b) have had no second-family read.

Binding 2 prod package (2026-12-10): b2-p-r1 is the second-family read (Copilot CLI --model auto, which ran
mai-code-2-flash; VERDICT READY, no finding). It holds the prompt, the packet's provenance and sha256 list, the report
verbatim, rc, account, UTC times, usage.json, the run footer and DISPOSITIONS.txt, which states the read's limits (a
flash model; the larger files read in ranges, not whole).
