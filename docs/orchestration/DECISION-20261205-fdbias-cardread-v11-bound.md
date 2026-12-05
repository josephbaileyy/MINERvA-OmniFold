# DECISION 2026-12-05: FDBIAS V3E package (b) v1.1, the installed G18_02b card hash check, is bound, and M is named

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- Package (b) v1's single NERSC run (run 1: NO-CANDIDATE). That run looked under `<flavour>/config`; the configs sit
  under `<flavour>/GENIE-Generator/config`. v1.1 adds the `TREE` constant, proven from package (a)'s listing.

## What is bound

Package (b) v1.1, as merged to main by PR #1713. **M = `dcd52d959ce02ecbc4fa438f928f6782beade87c`**, that PR's merge
commit, on `origin/main`. The director re-hashed the product at M from git objects:
- `crd-remote.py` `73cf0c6569f53d587404185e1e038b24ed53cdd39aa9fa95d3c5b5a57b269d82` (BOUND);
- `validate-crd.py` `221d645e3bee6f21bd60cde183b920f0c16378d93ae3955d082c9ef6ee8acc71` (VBOUND);
- `connect-crd.sh` `8c6e04b45cbb8b9e387da72173dc492fe0da9de2d7dda67edcfc8c5e26c86747`.

The scaffolding at M (sha256 prefixes) is `harness-crd.py` `0ee92ec0`, `mutants-crd.py` `37dfbd15`,
`test_mutants_crd_runner.py` `7ef23447` and `README.md` `b61dfafd`. All of it lives under
`fd/fdbias-v2-20261130/v3e/card-read/`.

## Evidence, and the director's ruling on it

- **Reads.** There were three rounds:
  - round 1 (`reads/crd-v11/`) and round 2 (`reads/crd-v11r2/`), both by codex-school2;
  - round 3 (`reads/crd-v11r3/`), by codex-school2 and Grok.
  In round 3 both families found ITEM 1 (every earlier point fixed, or a stated limit) and ITEM 2 (no new defect in
  the code) CLEAN. codex's only remaining finding (16) was in the receipts script's clean gate. For this run it is
  answered by the attribution record below, and the script fix is carried into the next script revision.
- **The stop rule (12-04).** After round 3, any finding confined to runner or harness scaffolding that cannot turn a
  defect in `crd-remote`, `validate` or `connect` into a false PASS is a stated limit, with no further rerun. Only a
  finding that could pass a defective bound product reopens the code. It is recorded in
  `reads/crd-v11r2/DISPOSITIONS.md`.
- **Receipts at `971dff3e`** (`receipts/*-v1.1-r3.txt`, committed before they were read at f7fc1423):
  - harness: 119 of 119 cases pass, and "CLEANUP: removed";
  - runner tests: 22 OK;
  - mutants: baseline 119 PASS, then 101 mutants with 0 not killed by their target and 0 anchor errors;
  - DONE: `ALL-DONE head-at-end 971dff3e… dirty=0 runner-dir-entries=0`, with 0 entries left in each runner-allocated
    directory. A fresh `git status --porcelain` of the run worktree printed nothing and returned rc 0.
- **The load-sensitive kill.** Under heavy load one baseline case (`validator-copy-changed`) once failed.
  `validator-recheck-gone`, the only mutant aimed at that case, was killed with 0 other failing cases, so it was rerun
  alone at low load. The result was the same: KILLED, with a clean baseline.
- **Stated limits** (in the README): L11 (inodes and hidden quota; the sub-0.5 s fill-and-free), L12 (dynamic writes
  other than `globals()`/`setattr(`), L13 (a TREE link reachable only in the count walk), L14 (an infrastructure
  ENOENT or EACCES that happens to fail a named case would be credited as a kill), and L15 (races during cleanup,
  under L1).
- **cov2d's fence** at `ab580bc8`, from git objects: FENCE CLEAR, fence-result `996e8be5`. The read set is 20
  `/cvmfs` walk paths plus the two listed `G18_02b` directories. It has no relation to the 36 protected paths or
  their union, and none of the 297 atime-named files.

## Order

1. The director's GO for one run of `connect-crd.sh` at M.
2. cov2d's single-use ack: the guard through wrapper `e95d1538`, with a CAP.
3. The run, on AC, with its output committed before it is read. END goes to cov2d.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
