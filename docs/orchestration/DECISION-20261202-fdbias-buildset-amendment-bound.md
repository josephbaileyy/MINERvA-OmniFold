# DECISION 2026-12-02: the FDBIAS Amendment A build-set amendment (option b1, the same-law slot) is bound

**Signed** by the director, 2026-12-02. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- FDBIAS Amendment A rev 2, bound at sha256 `105d826a…`.
- The read cap: at most 4 full read rounds per item.

## What is bound

`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/AMENDMENT-A-BUILDSET-DRAFT-20261202.md`,
**draft 5**, sha256 `00e934e56d8d4613357c98293be69e5ed9e567cd9196d8571d68f4a478f19b5b`, at limitation-resolver's commit
`e6449eee15a7dbfc4cde205978c8b21852817ca1`.

It replaces rev 2's equal weighting of the GENIE truths with **option (b1)**. The two members that share the nominal
law (nominal and A7_mnvtune) take one averaged slot. This removes the double weight that the reads found, without
rebinding §9, A2 or any "11", and without making A0 a single point of failure. The price is unchanged (A-P1: m3246_g
or Delta).

## How it was read

- **Rounds 1-2:** on the three-option draft, by codex-school + Grok and codex-school + agy. The director then narrowed
  the work to one option, using limitation-resolver's option memo (`BUILDSET-OPTION-MEMO-20261202.md`).
- **Round 3:** on draft 2 (b1 only), by codex-school + Grok. Both said "the intact (b1) estimator is correct", with
  refinements. The director ruled §7, the s_genie_mec question, as option (ii) in codex's form: evaluated on the frozen
  candidate before V3; a valid variance ratio below 0.80 holds the run for a recorded ruling; "resume unchanged" or
  "pending" are the only outcomes.
- **Round 4, the last:** on draft 3.
  - Grok (`83db4803…`): READY TO BIND.
  - codex-school (`a0f6df0c…`): five blockers, B1-B5, and three MINORs, all about execution and recording. None
    reopens (b1).
- **The delta-only closure check** (director's rule; not a fifth round): codex-school on draft 4 (`62737b80…`).
  - It closed B1, B3, MINOR 1 and MINOR 2.
  - It left B2, B4, B5 and MINOR 3 open. The director approved limitation-resolver's text for each.
  - It found "no route to restore double weighting in production".
- **Draft 5** applies exactly those four texts. The director read the d4→d5 diff from git objects, and it contains
  only those texts plus the title and header updates:
  - **B2:** the retained-set pass also replays each surviving pair member's recorded central divisor.
  - **B4:** the hold values are unsealed only by the matching A4 freeze-and-commit record (this amendment's sha, the
    slot manifest's sha, and the C_rep, C_new and s_genie_mec operand shas).
  - **B5:** the influence-print guards run in three stages: inputs, then C_rel's spectrum after decomposition and
    before inversion, then results before printing.
  - **MINOR 3:** the rejected option (c)'s shares are scoped.

The closure map is `reads/buildset-4/CLOSURE.md`, sha256 `44767b21…`. The diff is `reads/buildset-4/d4-d5.diff`,
sha256 `660fc90f…`.

## Conditions

- The file is bound at the sha above. Its "DRAFT" header stays, so the sha stays stable; this record is the binding.
- It lands on `main` through limitation-resolver's drafts-branch PR. This record merges after that PR, or with it.
- Binding authorizes no run. A3 still needs its own binding, the director's GO and cov2d's ack.
- This is v2 by default (DECISION-20261130b). It doesn't change the v1 paper's uncertainty matrix.
