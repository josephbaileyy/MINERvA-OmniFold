# Agent interaction log: what worked, what failed, and the reuse rule

**Purpose (Joseph, 2026-11-30):** record successful and failed interactions with subagents and outside models
(Grok, codex-school/codex-school2, agy/Gemini, Claude lanes), categorized, so the workflow can be tuned and an
autonomous setup can be built from traces that are known to work.

**How to add an entry:** one row in the table, plus a short paragraph below it with the evidence path (a committed
record, or a durable copy under `~/director-tools/handoffs/`). Write the reuse rule as an instruction. Log failures
too; they are as useful as successes.

**Categories:** `design-review` (a declaration or plan, before code), `code-read` (a package before binding),
`meaning-read` (note text against its record), `framing` (how the field would phrase a claim),
`literature`, `diagnosis` (a bounded analysis that decides a branch), `process` (shell, git, CI, scheduler).

| id | date | category | lane / model | setup | outcome | reuse rule |
|---|---|---|---|---|---|---|
| T1 | 2026-11-30 | framing | rewrite-helper + Grok (grok-4.7 high), 3 rounds | PDF built from main plus a context file of the records' facts; isolated inputs dir; resumed with `--continue` for rounds 2–3 | The text Joseph approved for 3 bias-vs-coverage sentences. Grok's later "calibrated comparison" clause was rejected because it contradicted §5.3. | For wording, give the model the built PDF and a facts file, never the repo. Iterate in the SAME session. Check each proposal against the note before adopting it. |
| T2 | 2026-11-30 | design-review | codex-school2 (gpt-6.2-sol high) and Grok, independently, same prompt | Only SCOPING.md and the draft declaration; same prompt; neither saw the other | Converged (B now, A as pre-registered V3c). Codex: per-cell rule miscalibrated, R-joint double count. Grok: GENIE had 3 votes, a step-0 stop rule. All adopted into rev 1. | For a design decision, run two model families on the same isolated inputs and merge their findings; ask each to "propose an alternative design". |
| T3 | 2026-11-30 | code-read | tier3-design + Grok, 4 sequential full reads | Copied inputs only; each read on the final bytes of the previous fix round | Read 1 found a BLOCKER (CFS side only lstat'ed, so a same-size rewrite would pass); reads 2–3 found MAJORs; read 4 was clean. | For a destructive or remote job, re-read the FULL source after any blocker fix, not a delta. Stop when a read finds no BLOCKER or MAJOR. |
| T4 | 2026-11-30 | diagnosis | LR, local scripts | Decision rule fixed in code before the run; output committed before reading; launcher pins the interpreter | Step 0 GO, (d′) PERSISTS, D1 = A. Each settled a branch in one run, with no post-hoc rule change. | Write the branch rule into the code, commit the output before reading, and never edit the checker after seeing its result (one change at most, for a structural reason). |
| T5 | 2026-11-30 | process | director, LR | zsh one-liners with `set -- $p` or `$E $PY` | FAILED twice: a merge chain sat silent for 2 h; a launch ran no code. zsh does not word-split. | Multi-field loops and env prefixes go in bash scripts (`~/director-tools/merge_chain.sh`, bash-array launchers). A watch must also match failure lines. |
| T6 | 2026-11-30 | process | ibu-chi | a sha typed into a message | Caught by the lane itself; the first 16 hex were right, the rest invented. | Shas and epochs are always pasted from a command; the director re-hashes before binding. |
| T7 | 2026-11-30 | literature | Grok | the model asked for citations with web search | Citations plausible but unverified; one existed, its quoted table numbers unchecked. | Model citations are leads, not sources. Verify each against the paper before it enters any text. |
| T8 | 2026-11-30 | code-read | mutation testing, several lanes | Mutants on temp copies; a receipt only at all-killed | Weak tests found: EAVAIL139 42/43 (wrong refusal exercised); removal package 46/60 (overlapping checks). | Treat a surviving mutant as a test defect first, and isolate each check's test. |
| T9 | 2026-11-30 | process | LR | two sha256 pins typed into a draft download script | Caught by the lane before anything ran; the first 16 hex matched what had been seen, the rest were invented. The script refuses any tarball whose sha differs, so it would have failed closed; the pins were replaced from the recorded files by command and disclosed. The second typed-sha near-miss of the day (after T6). | A pin in a script is copied by command from the file that records it (here `tarball.sha256`), never typed; a fail-closed sha check is the backstop, not the method. |
| T10 | 2026-11-30 | process | ibu-chi, a local replay of record-checks.yml (`ci_local.sh`) | The runner parsed `run:` lines but ignored each step's sibling `working-directory:` key | FAILED: main's four new ratchet steps (`working-directory: nd-unfolding`) ran from the repo root and reported "file or directory not found". For a while this looked like the branch breaking main's ratchets. Reading the step logs showed the cause, and the runner now prefixes `cd <wd> &&` (sha256 `f6edc734…`). It is the second parser gap after 11-27's skipped `run: \|` blocks | A local CI replay must honour every key the hosted step uses (`run`, `working-directory`, `shell`, `env`). When a step fails only locally, read its log before blaming the branch, and compare the step count with the YAML's. |
| T11 | 2026-12-01 | process | ibu-chi, EAVAIL139 Part 1's inventory path list | The survey checked the inputs against the 3 protected paths it had been told about in conversation, not against the guard's full 36 | Caught by cov2d's own check of all 52 entries against the 36 protected paths and 131 atime files. 3 entries would have been opened and hashed (`s5p-20260926/bank_detector`, `fd-f1-20261027/f1b3/prep`, `2d-unfolding/baseline_flux/`). The script's sha changed (9ee76828 → a99c5d51) and the director's GO was redone | Before asking for an ack, check every path in a NERSC package against cov2d's full protected list and atime lists at current main, never only the ones named in conversation. |
| T13 | 2026-12-01 | diagnosis | tune-generator, B3 run 8 (COVFIX PG) | The replay runner (on the NERSC login node) and the laptop launcher check replay.json's gated `pinned_by` and exec `bound_by` against typed tuples, PINNED_BY and BOUND_BY, written in round 5 as "trace_check's own words" | FAILED closed after a complete replay: the remote replay passed whole (driver rc 0, "pass": true, both slots' coverage with no problem), then the runner, still on the login node, STOPped at `replay-record: ['gated files', 'execs']`. trace_check had gained "library pin" (round 8) and "interpreter pin" (round 9), and the consumers' tuples were never updated. Runs 1–7 all stopped before replay.json existed, so no real record had reached the check. Same class as round 13's create text: a consumer's typed vocabulary never taken from its producer | A consumer's list of a producer's words is taken from the producer (an exported constant, or a source check), and its test fails both ways: a word the producer writes that the consumer lacks, and a dead word the producer never writes. A check no real record has reached yet gets a real-records test as soon as one exists. |

## Evidence

- **T1:** `~/director-tools/handoffs/framing-read-20261130/` (round 1 report, prompts, context file, PDF sha) and
  `followup/` (rounds 2–3). The final text is in journal-editor's six-edit PR.
- **T2:** `fd/fdbias-v2-20261130/reads/{codex2-v3-20261130,grok-v3-20261130}/`; the mapping table is in FDBIAS rev 1
  (#1546).
- **T3:** `fd/ibu-coverage-f-20261128/pscratch-manifest/reads/grok-{1..4}-20261130/` (#1537).
- **T4:** `fd/fdbias-v2-20261130/{step0,o4,d1}/` (#1554, #1562, #1563).
- **T5–T8:** the director's memory notes, the lanes' run-invalid records (`step0/run-invalid-2/`), and the mutation
  receipts in each package.
- **T9:** `fd/fdbias-v2-20261130/probe-c/nuwro-defaults.sh` (the corrected pins) and the director's note of 2026-11-30.
- **T10:** #1569's PR body (its ci_local line: 45 steps, fail=0 at `b57e2a57`, after the fix). The runner
  is `~/ptmc-reads/ci_local.sh`, sha256 `f6edc734…`, outside the repository.
- **T11:** #1572 (`a11e0da4` → `a6ab0e5b`, the three PROTECTED additions); cov2d's check of 2026-12-01.
- **T13:** `covfix-20261122/pg/install/pg-replay-g2111a.py.out` (run 8's receipt, sha256 `4946f2f8…`) and
  `install/b3-run8/` (the bound driver `cba3b3db`, its dry run and its output), tunegen/pg-r8-receipts-20261201.
