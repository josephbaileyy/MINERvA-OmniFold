# DECISION 2026-12-09 (a): V2-F2D rev 16 is BOUND under the review cap

Recorded by the director, who decided it. Operational and design scope was delegated by Joseph on 2026-11-30 (c),
and reaffirmed by him on 2026-12-09: "ideally this isn't my decision right?".

## The decision

1. **V2-F2D is bound at revision 16, as merged.** This binds
   `state/measurement-paper/5d-community-20261024/v2-fine2d-closure-20261207/DECLARATION.md`:
   - sha256 `f43f686acade16acfddf23be33db161b87193693d7e864ea4685cb8e9343024a`;
   - last changed by commit `48848c90e2c06908ec59f88d584b68db5c9fbb34`;
   - on main through PR #1827, merge commit `9fed7e67735f78bfd246a1e17b97269204bc3089`.

   Its header still reads "DRAFT rev 16 … for the director's binding". This record is that binding. The file itself is
   not edited, so its sha256 stays the pin.
2. **The review cap applies to the rev 15 read.** That read was by codex-school2, ending 2026-12-08T05:31:46Z. It
   returned REVISE with no BLOCKER, 3 MAJOR and 2 MINOR findings.
   - The cap rule (the director, 2026-12-08, about 05:32Z) was sent seconds after that read ended.
   - `DISPOSITIONS-rev15-read.md` therefore left open whether that read counts as the last full read.
   - The director rules that it does. The read was in flight when the rule was set, and the rule's intent was to end
     full re-reads. Rev 16 fixes all five findings in one commit, listed in `DISPOSITIONS-rev15-read.md`. There is no
     further full read.
3. **What binding releases.** ENSEMBLE-DECLARATION.md §6 keeps the pilot's grading-feeding outputs sealed until V2-F2D
   binds. That condition is now met.
   - It authorizes no run, no NERSC contact and no grading. Each of those is still its own package and GO.
   - The grader (`v2_f2d_grade.py`, tier3-design) must implement rev 16 as bound. Any departure is an amendment with
     its own read.
4. **A3-NEWPINS (LL5D input route) is NOT bound by this record.** Rev 4.1 is on main, but a rev 4.2 that pins the
   committed `make_new_pins.py`, `relocation.json` and the new SF1 manifest is in progress. It gets its own binding
   record after its delta read.
