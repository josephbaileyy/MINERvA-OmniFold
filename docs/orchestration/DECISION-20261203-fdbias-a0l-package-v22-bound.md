# DECISION 2026-12-03: the FDBIAS Amendment A A0-L package v2.2 is bound

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261202-fdbias-buildset-amendment-bound and DECISION-20261203-fdbias-ap1-pricing-bound.
- The read cap. Round 4 was the last full read. Its open items (G1b–G8b) were closed in one last pass, checked by
  the director's own read of the delta, with no further reader round, as ruled.

## What is bound

The package under `docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/`,
as merged by PR #1644 (merge `99c7880230f6eedd4bb986dfbe660aa9db79fe50`). The director re-hashed these files at that
merge (sha256):
- `manifest/readset.py` `0f80af67c14f222d253058ac0688609a05fe783a420e1a0b15333291cd50dedd`;
- `a0l/a0l.py` `a67f388347c9bc7c5b9a49666230cdaa848967dd89cc7b65a32997bbba49d764`;
- `adapters/fdbias_core.py` `d8d3202735afbe5dab4f75ef9f9bdcd4016dff0fd6705a39b2d5bd7ded9e0eac`;
- `reads/round4/CLOSURE-GB.md` `e5212dc7…`. It maps each G1b–G8b item to its fix, its test and its mutant.

**The director's delta read** (`3aa67373..f06091d0`), accepted:
- **a0l.py.** Only a FunctionDef's, AsyncFunctionDef's or Lambda's `body` is deferred, so decorators, defaults and
  annotations are scanned. The decorator allowlist is {`staticmethod`}. The bare-name call allowlist and the
  module-statement allowlist equal the lists measured from `nd-unfolding/fd_f0_regrade.py` at its pin `0dfa722c…`.
  The `__main__` exemption needs exactly one `Eq` and no `else`.
- **readset.py.** Non-string, glob and pathspec-magic C-CLEAN pathspecs are refused, and the pathspecs are
  materialised once in `clean()`.
- **fdbias_core.py.**
  - Every C-CLEAN also covers each loaded repository module outside the running-code directories.
  - The no-ratio check requires a real `BoundSet`.
  - A pre-installed s5p dispatch is refused in every scope.
  - The real-ρ path is matched by `os.path.normpath`.
  - CODE_PINS carry the new readset and a0l shas.

**Evidence:** six closure receipts at one head, `51545481fbae019f86fba21a8b990415c239d5c8`, every suite RC=0:
- manifest: tests 26 OK; mutants 42, 0 not killed;
- a0l: tests 88 OK; mutants 83, 0 not killed;
- adapters: harness 96 OK (9 skipped by design, the GuardInner subprocess tests); mutants 92, 0 not killed.

Local CI at `f06091d0`: 45 steps, 0 fails. Hosted record-checks passed at that head before the merge.

## Scope

**This record authorizes no run.** The A0-L re-run needs its own GO from the director, naming the launcher sha. Any
NERSC step needs cov2d's full read-set fence and a fresh ack.
