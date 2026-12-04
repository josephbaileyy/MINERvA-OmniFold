# FDBIAS V3E package (b) v1: the installed G18_02b card hash check (for the director's review; NOT RUN)

**By** limitation-resolver, 2026-12-03. **Under** V3E (bound `c2d4e9b0`), the director's ruling (b) of 2026-12-02 and
CR-1–CR-3 of 2026-12-03. Ruling (b), verbatim: "The card read is limited to config/G18_02b/ itself plus the top-level
generic files that V3E's CommonParam row needs. Never config/G18_02a*, any spline, xsec or plot file. Only pass/fail and
file counts reach cov2d."

**What it does.** One read-only ssh to saul hashes the installed v3_00_04a cards and compares them with the public tag's
(step 0, commit `15f29561`):
- `config/CommonParam.xml`;
- `config/G18_02b/ModelConfiguration.xml`;
- `config/G18_02b/TuneGeneratorList.xml`.

It does this under both prof flavours, and also counts the non-directory entries directly in `config/G18_02b/` (the tag
has exactly the two cards). It is package (a)'s bound pattern: no copy, no NERSC write, no pscratch call, no name from
any listing leaving the process, and no card content crossing back. Only plaintext shas, fixed names and a count cross
back. Class names come from step 0b on the tag's copies (`step0/`).

| file | sha256 | what it does |
|---|---|---|
| `crd-remote.py` | `93ebe131d2175513e5d63bec5208895cdd884dccc84756cd05af0389cdbeec5e` | The remote. Package (a)'s walk, open and hash functions are byte-identical (only `say()`'s prefix differs). New: PINS (the step-0 shas), the count (`listdir` on the G18_02b dir fd, `lstat` per entry, non-directories counted, no name returned), and the verdict: NO-CANDIDATE > MISMATCH > COUNT > PASS. |
| `validate-crd.py` | `221d645e3bee6f21bd60cde183b920f0c16378d93ae3955d082c9ef6ee8acc71` | The validator. Package (a)'s, with one gate (ssh rc 0 and empty stderr) before any raw byte is read. It has the card schema (three candidate lines then `CRD COUNT` per flavour), recomputes MATCH and the verdict from FILE/ABSENT/COUNT and PINS, and adds a count phase to the cut-short rules. |
| `connect-crd.sh` | `c73974346447316858d53e9e6dad2303fea8d727f72da49c5b6bedee3e0f7c45` | The connector. Package (a)'s with P1–P6 unchanged; names only, and no HEADER-ONLY. |
| `harness-crd.py` | `209addd1bdc6e1ba7f552dffa4e79efbb6e763462c6d66551c4c80b6fc9a0727` | 112 cases (below). |
| `mutants-crd.py` | `14dc671de3d7f2cc55abd45cd15a2a6a3c6be10a3fac5717c522db5771d0674c` | 91 mutants, each counted as killed only when its named case fails (other cases may fail too; the receipt prints how many), with the inventory and tally reconciled; production BOUND/VBOUND checked first. |

**The harness on sealed cards.** The real cards are sealed (V3E; CR-1), so unlike package (a) they cannot be fixtures.
The harness runs a fixture-pinned copy of the package under test:
- its PINS block names synthetic cards' shas, and BOUND is rebound to it;
- `fixture-rebind-scoped` proves the copy differs only there;
- `production-pins` ties the real PINS block and `EXPECT_COUNT = 2` to `step0/run/stdout.txt` (31ef09d8).

The fixture cards carry numeric sentinels, and every case checks that none reaches any capture (G-V3E-2). The canaries
are chmod 000 and checked absent from every capture:
- config/G18_02a/;
- a top-level config/OtherAlgorithm.xml;
- a config/G18_02b/ subdirectory, present in every fixture, never counted, never opened;
- the extra-file and link targets;
- the target tree of a followed flavour link.

**Cases (112):** the verdicts, the count (extra-file, extra-link, no-g18b, absent-beats-count, mismatch-beats-count), the
walk and links, the leaves and access, the wall and interruption, the quarantine, forged, lying and damaged transcripts
(count-lie-only, count-noncanonical), the cut-short rules with the count phase, refusals, and fault injection on the
remote (fstat, read, close, the count's listdir and lstat, and the count's value with a link not followed). It also
checks the production package itself.

**Limits** (package (a)'s L1–L5 carry over, plus):
- **L6, scope.** The card check covers the tune's own cards and CommonParam.xml, as ruling (b) scopes it. Per-algorithm
  default XMLs elsewhere under `config/` are outside the ruling and are not checked.
- **L7, the count.** It counts non-directory entries, so it shows the layout equals the tag's (two cards). It cannot
  show what GENIE loads beyond the named cards.
- **L8, the count's range** (read 1, C1; the director accepted it). The validator accepts a count of at most six digits,
  while the remote prints any count. A count of 10^6 or more is INVALID, never PASS.
- **L9, untested precedence** (read 1, C2; the director accepted it). No case combines an absent card with a mismatched
  one, so swapping those two verdict branches would go unnoticed. Their order is the same in the remote and the
  validator, and both outcomes are FAIL: only the reason word could differ. <!-- absence-ok: a stated test-coverage residual of this package; not a claim about any result -->

**Receipts**, both at head `b922455a` (the five files above), run from a separate clean worktree under nice 10 with
threads 1 (head unchanged and tree clean at the end, 2026-12-04T00:01:51Z):
- `receipts/harness-v1.txt` (`f841ad81…`): CASES 112 PASS 112 FAIL 0, RC=0.
- `receipts/mutants-v1.txt` (`6585c910…`): baseline 112 all PASS; MUTANTS 91; not killed by their target: 0; anchor
  errors: 0; RC=0.

**Read 1** (`reads/crd-1/`): codex-school2 NOT READY, Grok READY. The readers were codex-school2 and Grok rather than
CR-3's codex-school and agy, per Joseph's 12-03 change, relayed by the director. The director ruled on
`DISPOSITIONS.md`: C1 and C2 accepted as L8 and L9; C3 reworded; the connector points stand as ruled in package (a);
D2 accepted (staging, below). Because one reader said NOT READY, one delta-only closure check by codex-school2 follows.

**Staging the run record (D2).** Only an explicit allowlist is staged: SHA256SUMS and the files it lists, connect.log,
and the exit line. Never `quarantine-do-not-read/`; never `listing.*` from an INVALID or refused run; and from an OUT
holding `INVALID-DO-NOT-READ`, nothing beyond its SHA256SUMS-listed files. Any INVALID or refused run goes to cov2d and
the director before anything else is done with it (V3E §1 escalation).

**Run, only after:** the director's review of the receipts, the two-family read and its closure check, the director's
read, cov2d's fence and a fresh ack, and the director's GO:
`caffeinate -i bash connect-crd.sh <sha256 of crd-remote.py named in the GO> <parent dir>`. That is one login-node ssh.
The record is committed before it is read, and then Addendum 1's installed side is filled.
