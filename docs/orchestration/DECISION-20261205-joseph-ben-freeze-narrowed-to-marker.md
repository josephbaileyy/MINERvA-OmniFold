# DECISION 2026-12-05: Joseph narrows Ben's freeze to the text before Ben's "Left off here" marker

**Joseph's words** (2026-12-05, relayed by rewrite-helper; under the 11-27 rule, rewrite-helper's relays of Joseph's
note decisions count as his): "just like how we can edit all of the other sections ben hasn't gotten to yet, we
should be able to edit everything after Ben's left off here comment".

**Amends:** DECISION-20261202-joseph-freeze-posting-ledger-readability item 4 ("Ben's freeze on the title, the
abstract and §1 still stands").

## The rule

- **Still Ben's, and frozen:** the title, the abstract, §1 up to Ben's marker, and the marker line itself
  (`docs/analysis-note/sec_intro.tex:19`, `Left off here --bpn`, at main `90f67978`). Fixes there go to the Ben ledger,
  as before.
- **Now editable through the normal batch process:** everything in `sec_intro.tex` after the marker (§1.2, lines 21,
  23, 25 and 27 at `90f67978`). This covers rows 7–12 of the COMBINED-1-2 Ben ledger. They leave the ledger once
  their batch merges.
- **The sync gate still holds.** Before any such batch syncs to Overleaf, Joseph confirms that Ben has made no new
  edits. If Ben has, his edits are pushed to GitHub first and the batch is rebased onto them.
- **If Ben moves his marker**, the boundary moves with it. Text Ben has read is frozen again from the new marker
  back.

## Enforcement

The FROZEN gate in the note checks must encode this boundary, by the marker's line, not by a fixed line number. A
self-test plants an edit before the marker, which must be refused, and one after it, which must pass. JE makes that
gate change, in the batch that first edits after the marker (R8), with the usual reads.
