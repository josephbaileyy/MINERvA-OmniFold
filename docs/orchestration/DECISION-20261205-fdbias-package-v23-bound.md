# DECISION 2026-12-05: FDBIAS amendA package v2.3 is bound

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c, which makes this the director's;
- DECISION-20261203-fdbias-a0l-package-v22-bound;
- DECISION-20261203-fdbias-adapters-bound;
- DECISION-20261205-fdbias-cardread-v11-bound, whose card read PASSED on 12-05.

## What is bound

Package v2.3 of `fd/fdbias-v2-20261130/amendA/`, as merged by PR #1731 by the fresh-branch route.
**M = `d96ebd6a6aa28c456ccaddd6a0876dc453b6bfad`**. The director re-hashed these package files at M from git objects
(sha256 prefixes):
- `adapters/adapter_iii.py` `76d9e8c1`;
- `adapters/fdbias_core.py` `ca813e1e`;
- `a0l/a0l.py` `937c5e23`;
- `manifest/ratio_manifest.tsv` `33cf9d5f`, `manifest/readset.py` `0f80af67`, `manifest/make_ratio_manifest.py`
  `6aedc51b`;
- the shared verdict rules `mutant_verdicts.py` `f67aa6fe`, and `unittest_json_shim.py` `7578b681`.

Adapters I and II are unchanged (#1687). The package adds the third adapter (ADAPTER-III), which re-expresses the
NuWro closure record in the per-event weighting the other truths use. A test confirms that every other truth's route
is unchanged.

## Evidence, and the director's ruling on it

- **Reads.**
  - Round 1, by codex-school2 and Grok, found the package itself CLEAN. codex's two BLOCKERs were in the five
    unittest mutant runners' verdict honesty. They were fixed with a JSON shim and one shared verdict module, tested
    against real hung and killed children.
  - The round-2 delta closure, by codex-school2 and Grok, found ITEM 1 and ITEM 2 CLEAN in both families.
  - codex's remaining receipts-script integrity findings were fixed. They covered git status's own rc and the end
    gate's ALL-DONE versus INVALID.
- **The stop rule (12-04/05).** After the closure read, findings confined to scaffolding that cannot turn a package
  defect into a false PASS are stated limits. This is recorded in v2.3's DISPOSITIONS.
- **Receipts** at `33ef7d1b` (`receipts-v2.3-33ef7d1b/`): `ALL-DONE … dirty=0 every-step-rc=0`.
  - All 9 suites and the runner tests passed.
  - Every mutant runner reported 0 not killed by its target and 0 anchor errors: gen 11, readset 42, adapter_iii
    22, adapters 92, a0l 88.
  - The three earlier pre-check cases (a0l outside-direct-ibucov-data, adapters payload-shared, and
    core-iii-schema-widened) come out KILLED, by their targets.
  - The first full attempt was INVALID: two test-scaffolding failures, which the rules caught. Its rerun is the
    receipt above.
- **Follow-ups, not blocking:** test_readset.py's module-level and per-test mkdtemp dirs are never removed; this is
  for the next revision.

## Order

The A0-L v2.3 rerun is local only and holds 0 node-h. Its launcher comes to the director by sha, refuses if its text
names any network or batch command, and runs on the director's GO. No cov2d window is needed; a one-line FYI to
cov2d is sent when it runs.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
