# DECISION 2026-12-09 (b): LL5D amendments A2 rev 4.2 and A3 rev 4.3 are BOUND, with two launch conditions

Recorded by the director, who decided it. Operational and design scope was delegated by Joseph on 2026-11-30 (c),
and reaffirmed by him on 2026-12-09: "ideally this isn't my decision right?".

## The decision

1. **A2 (2,000 statistical replicas per held-out tune) is bound at revision 4.2, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A2-STAT2000.md`:
   - sha256 `03eb10688fc83b86b75f6c9bc7d0a3822e48d34e23e4d5fd2ae7a1f6627afbca`;
   - last changed by commit `f59faabf47088da78e169987ca00da23ecedfa67`;
   - on main through PR #1847, merge commit `95339a5406f6926a958ce832efc23a833c13c40f`.

   Reads (as A2's own header records): rev 1 by codex-school2 (REVISE), and revs 2 and 3 by agy (REVISE each). Rev 4
   was read by agy and returned ACCEPT WITH MINOR. Its report is committed at `state/measurement-paper/5d-community-20261024/ll5d-a2-reads-20261207/rev4-agy/report-agy.txt`.
   - Revisions 4.1 (`d4e98537`) and 4.2 (`f59faabf`) came after that read. They are conformance edits: A3's
     supersession of the argument rule, and one per-run field list bound in the pin manifest. The director read the
     diff `09cca440..f59faabf` and rules that they need no further read under the review cap.
   - The header still reads "DRAFT". This record is the binding; the file is not edited, so its sha256 stays the pin.
2. **A3 (LL5D reruns read staged copies under new pins) is bound at revision 4.3, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A3-NEWPINS.md`:
   - sha256 `d6c20cda121105cb789ff4adf4c143a57c79818bb4a777a0269f6bf01fde3bd8`;
   - last changed by commit `99b87d86ce0d2f8cd3b98b0b8b9368789ecad75d`;
   - on main through PR #1894, merge commit `b3e7373b224ef84f6f655bc40946d4aba0503052`.

   The rev 4.2 delta read (`a3-relocation-20261209/reads/rev42-delta/report.txt`) found no BLOCKER, 6 MAJOR and
   2 MINOR findings. Rev 4.3 fixes all of them in one commit, listed in
   `a3-relocation-20261209/DISPOSITIONS-rev42-delta.md`. Under the review cap a REVISE with no BLOCKER binds with
   its dispositions; there is no further read. The binding includes `a3_relocation_check.py` and its tests as merged.
3. **Two launch conditions.** No `ll5d_b` production work may launch until BOTH are on main, including A2's new ids.
   The director verifies them at the GO:
   1. **Exact member set.** `ens_ll5d_b.py`'s `rerun_check_dir` refuses a run directory whose member set differs from
      the roster in either direction, with no extra member and no missing one. The test must STOP on each.
   2. **The verdict comes only from `verify-verdict`.** Following A3 §4.1, the launch scripts pass
      `--relocation-verdict PASS` only as the output of
      `a3_relocation_check.py verify-verdict --verdict <verdict.json> --verdict-sha256 <its sha256>
      --old-pins-sha256 … --new-pins-sha256 …`, with all four values written in full. That command must exit 0 with
      exactly one PASS line. Anything else, including a hand-typed verdict or one from another run, is a STOP.
      limitation-resolver owns these launch scripts, and the `ll5d_b` launch package that carries them is part of
      what this binding names.

   **Until both land, the LL5D `ll5d_b` class is HELD.**
4. **What binding does not do.** It authorizes no run, no NERSC contact and no grading. Each of those is still its
   own package and GO, under the NERSC guard in force at the time.
