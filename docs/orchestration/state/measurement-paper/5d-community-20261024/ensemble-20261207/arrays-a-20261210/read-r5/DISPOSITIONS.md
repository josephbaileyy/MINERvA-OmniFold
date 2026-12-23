# Read 5 (closure) of the §7 (A) array package: dispositions (ibu-chi, 2026-12-10)

**The read**
- Reader: codex-school, gpt-6.2-sol, reasoning high, read-only sandbox (`reader-header.txt`); 116,627 tokens.
- Material: the package at `9e168906`, reads 1–4, and the delta `a799b536..9e168906` (`prompt.txt`).
- Scope: the read-4 closure scope.
- Verdict: **BLOCK** (`report.txt`, verbatim).
  - Read 4's rows: 5 CLOSED (r3 #1, r3 #5, new 1, F5, NIT), 2 OPEN (r3 #8, new 2), 2 RECORDED-NOT-OK (r3 #2, r3 #4).
  - New findings: 1 BLOCKER (b), 1 MAJOR (a).
- eav139's suite found the BLOCKER independently (its F6, red in 5 Launcher tests against the real connect).

**Outcome:**
- FIXED: new 1 and 2; r4 new 2; and the two defects inside the RECORDED items (r3 #2's ordering, r3 #4's clock).
- RECORDED: r3 #8's conda-prefix case. The recorded part of r3 #2 (no laptop acknowledgement) stands, for the
  director.
- A new in-code guard: `fill_arrays_a_pins.py` runs the launcher's blinding scan, so the BLOCKER's class of error
  now fails at fill time.

| item | read 5 | disposition |
|---|---|---|
| new 1 | BLOCKER (b): read 4's two refusal messages held `.tape` in a form the launcher's `TAPE_RE` matches, so every launch would exit 6 before connecting | **FIXED.** Both messages now say "names a blinded staged path (the blinding rule)"; the runtime checks are unchanged. **Guard in code:** `fill_arrays_a_pins.py`, in both fill and `--check`, runs the launcher's `TAPE_RE` (as a Python regex) over every bound package file and the login, and exits 1 before writing anything on a match. Checked: a standalone copy of the launcher's own scan (its awk row selection, pin hash and `grep -nE "$TAPE_RE"`) reproduced both hits at `9e168906`, and reports 0 over the 7 bound package files and the login after the fix |
| new 2 | MAJOR (a): an empty `PYTHONPATH` element (the working directory) was dropped by the probe but searched by the members | **FIXED, by dropping it for everyone.** After the setup, the job removes empty elements from `PYTHONPATH`, logs the change, and exports the cleaned value (or unsets it if nothing is left). So the probe and every member see the same search path, without the working directory. Not refused: a setup that does `X:$PYTHONPATH` after the job's unsets leaves exactly such an element, so a refusal could stop a correct run. Checked: `:/a`, `/a:`, `/a::/b`, empty and `/a:/b` clean correctly |
| r4 new 2 | OPEN: a concrete `100_11 PENDING` row skipped the bounds check | **FIXED.** Every concrete row `<array>_<k>` of the main or repeat array, whatever its state, FAILs if k is outside the plan's tasks. Checked: the reader's `200_11 PENDING` row FAILs; the other 14 synthetic fetches are judged as before |
| r3 #2 | RECORDED-NOT-OK: the claim "SUBMITTED is the last checked write before DONE" was inaccurate, because the log append and its warning followed and a broken pipe there could cancel | **FIXED (the defect).** `publish` sets DONE immediately after the checked SUBMITTED write, before the log append, so nothing after the laptop has the line can cancel. **Still RECORDED for the director:** no acknowledgement of receipt at the laptop. The jobs and ids stay recoverable from the PW by the next fetch |
| r3 #4 | RECORDED-NOT-OK: the timer started after the launch, so a 999.2 s step could record 998 | **FIXED (the defect).** The clock starts before `launch()`, and the end is polled at most a second late, so a recorded time is never below the step's true time. A step at 999.2 s records ≥ 999.2 s and fails the confirmation. The other side, a step just under 999 s that records just over, is a conservative refusal of the plan's own check |
| r3 #8 | OPEN: a `.pth` in the conda environment's own site-packages runs under `-I` | **RECORDED.** The conda environment (`root_6_28`, the interpreter the job pins) is the bound, pilot-tested environment, the one pilot-c's real submit ran in. Its own site-packages is part of what "the environment" means. Refusing executing `.pth` lines there would refuse standard packaging files (setuptools ships one) and so a correct run. The probe's purpose is to keep startup code from OUTSIDE the environment out: user site, `PYTHONPATH` and the working directory. That is now done |
| r3 #1, r3 #5, new 1 (r4), F5, NIT | CLOSED | — |

**eav139's NIT (in the same commit):** the packing checker's docstring now says that a production fetch whose planned
tasks are missing FAILs first (rc 1); rc 2 is for unreadable input, or for nothing failed but no wave checked.
