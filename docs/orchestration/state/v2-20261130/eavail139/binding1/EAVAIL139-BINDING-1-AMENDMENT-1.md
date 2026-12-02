# EAVAIL139 BINDING 1, AMENDMENT 1 (DRAFT, 2026-12-02): the connect script's pin, after the refused submit

**By** ibu-chi, for the director's review, then cov2d's re-check. **It authorizes nothing.** The re-run of the submit
connect needs the director's GO in a new window, a separate unpiped cert check and a fresh cov2d ack.

**It amends** `EAVAIL139-BINDING-1.md` (sha256 `7f62c8c885face428f0548a3f59c9e890593381717c94beeb40aa96cb7f741c3`, bound at M `bc4d70236e2acc74b40f4cc7eeca6d367c754b33`). That record is not edited.
Everything in it stands, except the pin-table rows below.

## 1. The reason, quoted from the refusal

The submit connect of 2026-12-02, 15:31:56Z-15:32:13Z, under cov2d's ack `ACK-COV2D-EAVAIL139-20261202T153130Z`
(receipts: PR #1638, `receipts/submit-20261202/`), ended rc 3 at the fail-closed gate `eavail139_b1_connect.sh:124`:

> REFUSED: an unfilled placeholder in the job script

- **No job, and no NERSC write.** sbatch was never called. Before :124 the connect ran only squeue, sacct, showquota
  and `realpath -e`.
- **The cause:** bound `connect.sh` line 122 substituted the three pinned sha VALUES instead of the placeholders
  `__JOB_SHA__`, `__CONFIG_SHA__` and `__PL_SHA__`, so the job template's lines 27-28 kept them. The ad-hoc fill of
  2026-12-02T02:05Z (`sed -e "s/__JOB_SHA__/$J/" …` over the whole template, repeated at 02:42Z) rewrote the runtime
  sed patterns along with the assignments. Its absence check passed because it had destroyed what it looked for.
- **The scan** (`receipts/fix-20261202/scan-fill-out.txt`, `scan-other-fills.txt`) confines the rewrite to
  `connect.sh:122`. No other file of 58d26834 or 47bd4214 was affected, and neither were OOFVC's or PTMC's fills.

## 2. The pin-table change (§2 of the binding), and nothing else

| file | bound sha256 | amended sha256 | evidence |
|---|---|---|---|
| `eavail139_b1_connect.sh` | `3196cfd84dc252d546977de32393e3fb9a0c2d156adf62733e1e0436f83dc9d8` | `6d834f11e9f734c5d8f4376bb5d6c375096be97df8e1bab33b04f86c92257015` | written by `fill_connect.py fill`. Its diff from the bound file is line 122 only. `fill_connect.py check` passes (`receipts/fix-20261202/fill-check.txt`) |
| `fill_connect.py` (new) | — | `89559149eb03a98ca41bd6254fa2543db77a5fc21eb9376294512bf0ba3b660a` | fills only the four anchored lines `^X_SHA=__X_SHA__$`, and refuses any other occurrence of the four placeholders except the one runtime expression `-e "s\|__X__\|$X\|g"` each for JOB, CONFIG and PL. Its check mode is a positive diff against the template (`c940a132f59aebec023242e45e9e3384010b9d673b57d1407b83ff7c8d27fbd3`) |
| `test_eavail139_b1_job.py` | `bc19ff6676cc4e3eea9f7b36dfb9d464ff738717ff2cd80f376a9dd1e09ab166` | `1872dfcead92803193a122400ea7e9172164724f5dc273ef72957bc1584141d5` | 55 tests (was 50). `TestConnectFill` fills the REAL `eavail139_b1.sbatch.template` through the connect's own :121-123 sed and asserts no `__[A-Z_]*__` remains. Against the bound connect its two connect cases FAIL (`receipts/fix-20261202/connect-cases-on-bound-3196cfd8.txt`) |
| `mutants_eavail139_b1.py` | `304dede6554e1d12bc384c5fe7c3a559b935f8488674d4d5b8cdb069aa1e072a` | `85871ae0741f4f371173ec8c60dcf3af07f549fcead82602ac80e615ed4d7f0f` | 54/54 killed, with a clean control and the NameError probe detected. `CONNECT_122_SHA_FORM` is killed by the real-fill case, and `FILL_REWROTE_ANOTHER_LINE` by the positive diff (`receipts/fix-20261202/mutants-run*.txt`) |

**Unchanged and re-verified at the amendment commit:** `eavail139_b1_job.py` `9a73b85ee6223ecfd1b00ba5cd9884057e4886bb45891811616d685b098fac68`, `config.json`
`da7ed231b77061957f237e95f4439037108c1f83697bd3f55673d08b242013ea`, `protected-list.txt` `8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79`, `eavail139_b1.sbatch.template` `7a5e9c04c6df0b4c9b33232d00ed812739427d7141acc3295f8bcaec325738ef`, and
`nd-unfolding/eavail139_patch.py` (`52a5eda1…`). The steps, the namespace (`eav139-b1-run1`), the walltime (-t 06:00:00),
the protected reads and the costs are as bound.

## 3. CANNOT AUTHORIZE

- any connect, or the re-run's window (the director's);
- any change other than §2's rows.
