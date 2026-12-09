# Decision (A): C-UNION (b) in the production run path (limitation-resolver, 2026-12-09)

The director decided (A) on 2026-12-09. `ensemble_data.check_union_published` (C-UNION (b), ENSEMBLE §5 and §6) runs
in `ens_capture.side()`, after each C-UNION (a), for the result and for the truth. Each verdict goes in the run
record's controls. A FAIL is a STOP with no side file. The tests: a pass, a moved-sliver FAIL, a removed call.

Codex-school read 1 returned NOT READY. Its fixes are in the same PR (`read-codex-school-1/DISPOSITIONS.txt`):

- **The union controls run on the side file as read back.** C-UNION (a), C-UNION (b) and C-LINK run on the partial
  file as read back, whose digest must equal the bytes written, and only then is the partial renamed. Any failure
  removes the partial and leaves only `STOP-<product>.json`.
- **The import restores sys.modules as well as sys.path.** `_import_union_published` drops `ensemble_data`, `evw5d`
  and `ess_capture` again and puts back an entry it replaced, so the producer-first deploy rule holds for later
  imports.
- **`code_digests` records the files C-UNION (b) executes:** `ensemble_data.py`, `evw5d.py`, `ess_capture.py`.
- **A truth capture serves one product** unless the writer declares `truth_reuse_key`; `ens_s5n_pseudo` declares it
  for `--bootstrap-seeds`. The director ruled this goes in (A). The truth-call patterns of the four wrapped writers,
  read at their producer commits, are in the dispositions.
- **Each wrapper's rerun-check needs exactly the manifest's products** (`ens_capture.rerun_member_set`; A3 §6). This
  was the director's check after tier3-design's finding on `ens_ll5d_b`. `ens_ll5d_b.rerun_check_dir` gets the same
  fix in the ll5d_b launch PR: the director's ruling, since its sha is in no m5–m7 side file.

## What else the PR carries

- `../pilot-20261208/`: the spent pilot package, re-pinned by its own `fill_pins.py` (the director's ruling (i)).
  Its README section "Re-pinned at decision (A)" lists the four wrapper shas, run commit → now.
- `../repilot-lr-20261209/`: the m5–m7 re-pilot package, which the director approved as a sibling. It needs its own
  cov2d window and GO, after this PR merges.
- `verify_hash_bindings.py`: the receipt inventory goes 192 → 193, for the re-pilot table's pin of
  `pilot-members.json` (`../repilot-lr-20261209/binding-delta.txt`).

## Files here

- `mutants_union_b.py`: re-runs every wrapper mutant of `../wrappers-20261208/mutants_wrappers.py`, M01–M95 (M04
  applied at its new place), and adds U01–U33 for this change. Each kill is classed `assert` or `load`. It runs on a
  copy (`<tmp>/nd-unfolding/{ensemble,evw5d,ess_e,tests}`), baseline first.
- `mutants-union-b.txt`: the run record. Each run is committed unread before it is read.
- `read-codex-school-1/`: read 1 (prompt, command, run, packet digests, report), committed unread, and its
  dispositions.

## Commands

    python3 -B nd-unfolding/tests/test_ens_capture.py        # and the other six wrapper test files
    python3 -B docs/.../union-b-20261209/mutants_union_b.py > mutants-union-b.txt
