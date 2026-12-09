# DECISION 2026-12-09 (b): LL5D amendments A2 rev 4.2 and A3 rev 4.3 are BOUND, with two launch conditions

Recorded by the director, who decided it. Operational and design scope was delegated by Joseph on 2026-11-30 (c),
and reaffirmed by him on 2026-12-09: "ideally this isn't my decision right?".

## The decision

1. **A2 (2,000 statistical replicas per held-out tune) is bound at revision 4.2, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A2-STAT2000.md`:
   - sha256 `03eb10688fc83b86b75f6c9bc7d0a3822e48d34e23e4d5fd2ae7a1f6627afbca`;
   - last changed by commit `f59faabf47088da78e169987ca00da23ecedfa67`;
   - on main through PR #1847, merge commit `95339a5406f6926a958ce832efc23a833c13c40f`.

   **A2's prerequisite** (A2 lines 55–57): A2 binds only after ibu-chi's ENSEMBLE-DECLARATION.md is bound, and its
   binding must name that file's sha256. ENSEMBLE was bound at revision 4.2 through PR #1842 (merge
   `3e9d83ad588382acc99a8a93339d256a63096133`, file sha256
   `6745776517091491d5c1d816f488d746c44ac205545816f735e9093e9c6d868d`). Revisions 4.3 and 4.4 are wording revisions
   under that binding, and revision 4.4's §5 carries the relocation entry A3 relies on. This record names the text on
   main as the ENSEMBLE that A2 binds against:
   `state/measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md`, revision 4.4,
   sha256 `fd25f12ba3a62c402f5fb9321d4e697cb6e4b9aa4ad26a2d89f3c1cc0aa47163`, last changed by commit
   `857c4a6e1d928862dc6ba73aaedc0660a9ccf987`, on main through PR #1855 (merge
   `f48e55649effb11733ce81dd99e6ac0d57f2d575`).

   Reads (as A2's own header records): rev 1 by codex-school2 (REVISE), and revs 2 and 3 by agy (REVISE each). Rev 4
   was read by agy and returned ACCEPT WITH MINOR. Its report is committed at `state/measurement-paper/5d-community-20261024/ll5d-a2-reads-20261207/rev4-agy/report-agy.txt`.
   - Three commits came after that read: `01695d7f` (the read's one minor fix: the flux table and `tdw_ref`
     defined), and revisions 4.1 (`d4e98537`) and 4.2 (`f59faabf`). They are conformance edits to the bound ENSEMBLE
     and A3, as A2 §8 records:
     - A3's supersession of the argument rule;
     - one per-run field list, bound in the pin manifest;
     - the side-to-product link carried by C-LINK's `product_identity_sha256`, with the raw hash moved to `run.json`;
     - a single 1e−12 conservation bound (C-UNION (a)), and the existing float64 published-bin tolerance named as
       C-UNION (b).
     The director read the diff `09cca440..f59faabf` and rules that these need no further read under the review cap.
     (Correction 2026-12-09: the first text of this item listed only the first two; Codex lane B's fact-check found
     the omission.)
   - The header still reads "DRAFT". This record is the binding; the file is not edited, so its sha256 stays the pin.
2. **A3 (LL5D reruns read staged copies under new pins) is bound at revision 4.3, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A3-NEWPINS.md`:
   - sha256 `d6c20cda121105cb789ff4adf4c143a57c79818bb4a777a0269f6bf01fde3bd8`;
   - last changed by commit `99b87d86ce0d2f8cd3b98b0b8b9368789ecad75d`;
   - on main through PR #1894, merge commit `b3e7373b224ef84f6f655bc40946d4aba0503052`.

   The rev 4.2 delta read (`a3-relocation-20261209/reads/rev42-delta/report.txt`) found no BLOCKER, 6 MAJOR and
   2 MINOR findings. Rev 4.3 addresses all eight in one commit, as listed in
   `a3-relocation-20261209/DISPOSITIONS-rev42-delta.md`.
   - Findings 1–7 are marked FIXED in the text and the checker.
   - Finding 8 is ACCEPTED as a limit of the review packet.
   - The fixes for findings 5 and 6 still leave launch-side work open, which A3 §9 (lines 358–365) records: the
     comparator's exact member set, and the launch scripts' `verify-verdict` call. Those are exactly the two launch
     conditions in item 3.
   (Correction 2026-12-09: the first text said "fixes all of them"; Codex lane B's fact-check found it too broad.)
   Under the review cap a REVISE with no BLOCKER binds with its dispositions; there is no further read. The binding includes `a3_relocation_check.py` and its tests as merged.
3. **Two launch conditions.** No `ll5d_b` production work may launch until BOTH are on main, including A2's new ids.
   The director verifies them at the GO:
   1. **Exact member set.** `ens_ll5d_b.py`'s `rerun_check_dir` refuses a run directory whose member set differs from
      the roster in either direction, with no extra member and no missing one. The test must STOP on each.
   2. **The verdict comes only from `verify-verdict`.** Following A3 §6 (lines 316–325; the pinned operands are in
      §4.1, lines 213–224), the launch scripts pass
      `--relocation-verdict PASS` only as the output of
      `a3_relocation_check.py verify-verdict --verdict <verdict.json> --verdict-sha256 <its sha256>
      --old-pins-sha256 … --new-pins-sha256 …`, with all four values written in full. That command must exit 0 with
      exactly one PASS line. Anything else, including a hand-typed verdict or one from another run, is a STOP.
      limitation-resolver owns these launch scripts, and the `ll5d_b` launch package that carries them is part of
      what this binding names.

   **Until both land, the LL5D `ll5d_b` class is HELD.**
4. **What binding does not do.** It authorizes no run, no NERSC contact and no grading. Each of those is still its
   own package and GO, under the NERSC guard in force at the time.
