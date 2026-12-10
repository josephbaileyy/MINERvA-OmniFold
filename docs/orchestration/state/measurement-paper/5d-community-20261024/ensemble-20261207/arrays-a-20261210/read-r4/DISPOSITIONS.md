# Read 4 (closure) of the §7 (A) array package: dispositions (ibu-chi, 2026-12-11)

**The read**
- Reader: codex-school, gpt-6.2-sol, reasoning high, read-only sandbox (`reader-header.txt`); 152,553 tokens.
- Material: the package at `a799b536`, reads 1–3, and the delta `97cc04d2..a799b536` (`prompt.txt`).
- Scope: a closure read. It reports the status of read 3's items, plus new defects only where a wrong run can pass
  (a), a correct real run is refused (b), or bash 5 differs (c).
- Verdict: **BLOCK** (`report.txt`, verbatim).
  - Read 3's items: 7 CLOSED (#3, #6, #7, #9, #10, #11, F4), 4 OPEN (#1, #2, #5, #8), 1 RECORDED-NOT-OK (#4).
  - New findings: 2 MAJOR, both bar (a).

**Outcome:**
- FIXED: OPEN #1, #5 and #8, and new #1 and #2. Both new findings were defects in read 3's own fixes.
- RECORDED for the director's ruling: #2 (a laptop acknowledgement) and #4 (binding the smoke's member time to Slurm
  step Elapsed). Each is a design choice, set out below with a recommendation.
- eav139's F5 (the hook's wrong-type fields) and its producer NIT are fixed in the same commit.

| item | read 4 | disposition |
|---|---|---|
| r3 #1 | OPEN: an extensionless deploy file passes, because the frozen `.tape` check reads only `.json`; `check_inputs` hashes before any path check | **FIXED.** `names_tape` runs on every decoded string of every JSON argument, for the table step and every member. Committed inputs and references are checked by path (`regular`) before they are hashed. Checked: a deploy file `argv.data` holding `<staged root>/.tape/input.npz` is caught |
| r3 #2 | OPEN: with tee_rc 1 the login exits 4 after SUBMITTED; delivery to the laptop is not acknowledged | **RECORDED, for the director.** SUBMITTED is now the last checked write before DONE: a failed write cancels the jobs. rc 4 with the jobs queued is the designed outcome when only the NERSC-side log copy failed, and the stream says so. What remains is a channel that accepts the write and then drops before the laptop reads it. Then the laptop's OUT lacks the line, but the jobs and their ids are in the PW (`*.jobid`, `logs/login.log` up to the tee's end), and the next window's fetch reads them. An acknowledgement would add a laptop-to-login round trip to the connect, ll5d's frozen design. **Recommendation:** accept as recorded; the fetch is the recovery |
| r3 #4 | RECORDED-NOT-OK: an actual 999.2 s step could record below 999 s | **RECORDED, for the director.** The 999 s confirmation is a plan check (pilot-c's 799 s maximum × 1.25), not a job guard: 4 × 999 s = 3,996 s inside the 4,500 s main TL. Binding it to sacct step Elapsed would make the preflight's sacct row the authority, a gate change after three reads. **Recommendation:** accept. The smoke's members ran 742–778 s at pilot-c, and a member near 999 s is a regression the director would see in the smoke's receipt either way |
| r3 #5 | OPEN: a wave-2 start beside an `Unknown` start was discarded, so a young wave passed after an `Unknown` End | **FIXED.** Every parseable start in a wave is checked against the previous wave before any partial-wave allowance. Checked: the reader's case (wave 1 End Unknown; wave 2 one started step and one `Start=Unknown`) FAILs |
| r3 #8 | OPEN: a user-site `.pth` naming an external directory passed; the version and ROOT probes ran first | **FIXED.** The probe now runs first among the post-setup `python3` invocations, isolated (`-I`). It searches the setup's `PYTHONPATH`, the user site and the interpreter's path, and refuses ANY user-site `.pth` (not only an executing one) as well as an outside `sitecustomize`/`usercustomize`. Checked: a clean interpreter passes; a `sitecustomize` on `PYTHONPATH` is reported even under `-I`. The paths the bound setup sets stay, logged |
| new 1 | MAJOR (a): an inline `--argv-json=v` marked the NEXT token as consumed, so `--roster=/tmp/roster.json` escaped | **FIXED.** Only a separate value consumes the next token. Checked: the reader's command refuses `/tmp/roster.json` |
| new 2 | MAJOR (a): a task 11 row read as an empty slice, so a live fetch passed | **FIXED.** `roster_slice` refuses an index outside the plan's tasks (UNREADABLE), as `plan_count` did. Checked: a `200_11 RUNNING` row is UNREADABLE |
| eav139 F5 | MINOR: the hook's `(x or {}).get` crashed on a field of another type | **FIXED.** The hook's own `obj()` is at all 4 sites (gates.debug_run, table.table.path, plan.classes.<cls>, c_repeat), and `main()` catches AttributeError |
| eav139 NIT | `--producer` was compared lexically | **FIXED** by resolving: `deploy = a.pw.resolve()/deploy` and the resolved producer's parent must be it. A `producer-<c>` symlink to another clone refuses |

The packing suite was re-run on all 14 synthetic fetches after these fixes, and every case is judged as before or as
the new cases require.
