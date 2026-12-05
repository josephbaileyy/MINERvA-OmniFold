# Package (b) CR-3 read 1: proposed dispositions (limitation-resolver; for the director's ruling)

**The read.** Both readers ran on the same flat copied inputs (`inputs-SHA256SUMS.txt`), from separate directories,
with the same prompt (`prompt.txt`). Both left their inputs unmodified.
- **codex-school2** (GPT family). Codex v0.172.0, `model: gpt-6.2-sol` (header checked), reasoning high, sandbox
  read-only, 00:07:53Z–00:11:32Z, rc 0. Every command in its log is `nl -ba` or `rg --files` on `./inputs`.
  **VERDICT: NOT READY.**
- **Grok** (xAI family). grok 1.0.100, grok-4.7, reasoning high, `--sandbox read-only`, write tools disallowed, web
  search off, 00:07:57Z–00:30:24Z, rc 0. A probe call worked first, and stderr is empty (no sandbox warning).
  **VERDICT: READY**, with every item SOUND or NONE.

The reports are `codex-report.txt` and `grok-report.txt`.

**Proposal.** No code change, with four README edits (D1–D4 below). The bound shas (crd-remote.py 93ebe131 = BOUND,
validate-crd.py 221d645e = VBOUND, connect-crd.sh c7397434) and the receipts at b922455a stay as they are. If the
director prefers code fixes for C1 and/or C2, that is v1.1: new shas to the director first, then full receipts again.

## Real findings, new to package (b)

- **C1. The count range** (codex, Item 2). Confirmed. The remote prints `str(n)` for any count (`crd-remote.py:239`).
  The validator accepts at most six digits (`validate-crd.py:118`, `(0|[1-9][0-9]{0,5})`). A config/G18_02b/ with
  10^6 or more non-directory entries would therefore be INVALID instead of VALID FAIL COUNT. The direction is fail-closed:
  it can never be a PASS, and an INVALID run is quarantined and escalated. The tag has 2 entries. **Proposed: accept,
  and state it as limit L8 (D3).**
- **C2. Absent-versus-mismatch precedence is untested** (codex, Item 3). Confirmed. No harness case puts an absent
  card and a mismatched card in one run (a grep of the `Run(` specs finds no spec with both `bad-` and `no-`). So a
  mutant swapping the remote's first two verdict branches (`crd-remote.py:199-202`) would survive. The remote and
  validator orders are the same (`validate-crd.py:59-66`), and both outcomes are FAIL: only the reason word differs,
  and exit 0 is impossible either way. **Proposed: accept as a stated residual (D4).** Alternatively, v1.1 adds a case
  `absent-beats-mismatch` and a mutant. <!-- absence-ok: a harness-coverage gap in this package, found by grep of its Run( specs; not a claim about any result -->
- **C3. README wording** (codex, Item 3). Line 25's "each killed only by its named case" overstates it. The runner
  counts a kill when the named case fails (with the baseline inventory and a reconciled tally), and other cases may also
  fail; the receipt prints their number. **Proposed: reword (D1).**

## Carried from package (a)'s bound connector or its stated limits (P1–P6 and L1–L5, unchanged)

Each of these is in package (a), which the director accepted and which ran once (VALID PASS, #1685).
`connect-crd.sh` differs from `pkg-a-connect-tid.sh` only in names.
- **Late finish past the wall** (codex). The loop polls once a second (`connect-crd.sh:109-123`), so an ssh exit within
  about 1 s after WALL is judged with EXPIRED=0. A complete transcript that arrives that late is still a complete,
  validated transcript. The remote's own `timeout -k 10 120` ends the remote at 130 s at most, well inside the 180 s
  wall. Timing only; no seal or verdict effect. **Proposed: no change.**
- **No confirmation after KILL, and escaped descendants** (codex). A survivor after a normal exit already makes the run
  INVALID (`:126-130`). This is as in (a). **Proposed: no change.**
- **Object identity, hard links, mounts and snapshot coherence** (codex, Item 1). These are (a)'s stated assumptions
  (pkg-a-README.md:160-165), carried as L1–L5. Grok, Item 1, agrees that the lstat-to-open race cannot widen the
  read. **Proposed: no change.**
- **A fully consistent forged transcript** (codex). The validator checks consistency, not origin. Origin rests on ssh
  with `StrictHostKeyChecking=yes` to saul, as in (a). **Proposed: no change.**
- **`wc -c` on listing.err and err-bytes on the session line** (codex). These are (a)'s approved exit-line design: only
  a byte count, never content. **Proposed: no change.**
- **Raw bytes are local before validation** (codex, Item 4). This is by design. They land only in the 0700 OUT, never
  in the session; INVALID bytes are quarantined; and V3E's seal concerns a session or a commit. **Proposed: no change,
  plus D2 for the commit side.**
- **`canary_free` skips the quarantine dir; `interrupted` and `quarantine-blocked` check less** (codex, Item 3). The
  quarantine holds raw remote bytes, which are never read, by design. The property tested for them is "moved and never
  listed in SHA256SUMS", not "canary-free". A blocked quarantine already prints `CRD-REFUSED INTERNAL` with the marker
  written first (`connect-crd.sh:29`). **Proposed: no code change; D2 closes the staging side.**
- **production-pins does not check step0's tag line or trailer** (codex). The step-0 run record was committed before
  use (31ef09d8) and reviewed at CR-1. **Proposed: no change.**
- **Python 3.6 not executed locally** (codex). This is L1–L5 as in (a). The remote reports its version, and the
  validator requires 3.6 or later. Package (a) ran on saul's 3.6 VALID with the same walk functions. **Proposed: no
  change.**

## README edits (doc only; no bound file changes)

- **D1.** Line 25: "91 mutants, each counted as killed only when its named case fails (other cases may fail too; the
  receipt prints how many), with the inventory and tally reconciled; production BOUND/VBOUND checked first."
- **D2.** Run section. The run record stages an explicit allowlist: SHA256SUMS and the files it lists, connect.log,
  and the exit line. Never `quarantine-do-not-read/`, never `listing.*` on an INVALID or refused run, and never an OUT
  that holds `INVALID-DO-NOT-READ`, beyond its SHA256SUMS-listed files. Any INVALID or refused run goes to cov2d and the
  director before anything else is done with it (V3E §1 escalation).
- **D3.** Limit **L8, the count's range.** The validator accepts a count of at most six digits. A larger count is
  INVALID, never PASS.
- **D4.** Limit **L9, untested precedence.** No case combines an absent card with a mismatched one. The two branches'
  order is the same in remote and validator, and both are FAIL. <!-- absence-ok: a stated test-coverage residual of this package; not a claim about any result -->
