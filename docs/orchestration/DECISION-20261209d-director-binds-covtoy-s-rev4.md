# DECISION 2026-12-09 (d): coverage-toy study (S) rev 4.1 is BOUND

Recorded by the director, who decided it. Operational and design scope was delegated by Joseph on 2026-11-30 (c).

## The decision

1. **The (S) declaration is bound at revision 4.1.** This binds
   `state/measurement-paper/5d-community-20261024/covtoy-s-20261209/COVTOY-S-DECLARATION.md`:
   - sha256 `fc82d0915e2acc4dfc279613062b2f12546f43de886a3140dba59c3c6bdbddc7`;
   - at commit `17b030fd8ace9e54b17b1dc69b11877424e98e08` (tier3-design, PR #1919).

   Rev 4.1 differs from the bytes read 2 accepted (sha256
   `000e2392fcf0f289c3d986aa695026141d49da20f5fcdfe2a1219e8ef0f57168`, commit `f08636227b8f088d613f237c375cb48ee220a2ac`)
   only in §10, where the quoted messages are replaced by a citation to this record. The director checked that by diff.
   The binding holds for these bytes only. If PR #1919 changes the declaration before it merges, the new bytes need a
   new record.
2. **Basis, under the review cap.**
   - Read 1 (codex-school, report sha256 `fb5babef7812915eb5a2ea78d4478ee40ed394435bc401a6e1873a93ac0d7646`): REVISE,
     3 BLOCKER, 7 MAJOR, 2 MINOR. The three BLOCKERs had one root: the added shifts sat inside the normalization factor.
   - The director's ruling R4 (below) fixed the design and allowed one last delta read.
   - Read 2 (codex-school, report sha256 `a0481ea34b5bf493c4b2203d83220ba73d4f1a832b45d7ff11d5ce9888718fab`, in the
     declaration's `reads/`): ACCEPT-WITH-AMENDMENTS. B1, B2 and B3 are CLOSED. M4, M5 and M7 were PARTLY and are
     answered in rev 4.1 with dispositions (`DISPOSITIONS-rev4.md`, sha256
     `da2eb04da8a28260c9768675ae7593fc387a2d0d3683af65f61e1b540fc4152f`). There is no third read.
   - Each BLOCKER closes with a STOP test and a killed mutant: the shifts-inside mutant fails four tests, among them
     B2's construction test. 25 of 25 mutants are killed (the committed `reads/mutants-rev4.1.txt`).
3. **What binding releases.** Only the declaration. The (S) grading mode still needs, each with its own record: the
   FILLED pre-pilot pin manifest (DECISION-20261209c, item 4), V2-F2D step 5, the mode's code on main through CI, and
   a run GO. (S) prices at 0 node-h, so it asks for no NERSC contact.
4. **Price.** Joseph chose (S) at 4 to 6 lane-hours (R1). About 4.3 are spent and about 1.5 to 2 remain, which puts the
   total at the top of that range. Joseph is told at this binding.
5. **The rulings this record carries.** The declaration's §10 cites them here instead of quoting cross-session
   messages. Each is quoted verbatim from the director's own session transcript, with the time it was sent (UTC).

   - **R1**, sent 2026-12-09T05:26:55Z: the ruling whose item 3 sets O3 = (S), its price, (G) as FIXABLE and the readout sentence (items 1, 2 and 4 concern other work and are kept for completeness).

```text
Rulings:
1) #1895 at f04d0e51: queued for merge as is. Main's delta is docs-only, with no file overlap and a clean merge-tree; the chain's trial merge checks the manifest.
2) B2C5 rev 3: your recommendation, approved. One NARROW read of N1 and N2's fixes only (codex-school, the diff plus whitened-roundoff.txt). REVISE with 0 BLOCKERs: rev 3 plus that fix binds with dispositions, no more reads. Another BLOCKER: stop and send it to me.
3) Coverage toys: O3 means (S). Its price (0 node-h, 4–6 lane-h) is the one Joseph chose on. Record (G) as FIXABLE after an event-key study. (S)'s readout must state plainly that it does not test the estimator's response to C_resp or C_PL,5D.
4) Staging layout: your default (saved/<file_name>, reruns/<class>/ in ensemble_data's attempt layout), accepted.
A3's END: send when its CI finishes.
```

   - **R2**, sent 2026-12-09T10:32:25Z: the ruling on draft `c128906b`.

```text
(S) draft c128906b: all three recommendations accepted.
1. minus2: NOT graded, and OPEN (b) is closed.
2. Family level: its OWN 0.01. V2-F2D's bound stays as bound.
3. Declaration read first, on codex-school, after the driver PR binds.
OPEN (a): before the read, put a NUMBER in the draft, not an opinion. Bound the cross-term's effect on the coverage statistic, using 0.014·max|d_s| and the largest P shift at the bins graded, against the N = 300 Monte Carlo resolution (binomial SE at the nominal level). If the bound is under a third of the SE, declare it below resolution, with the arithmetic. Otherwise it needs its own law. The reader then checks the arithmetic.
Your estimate of 5–8 lane-h against Joseph's 4–6 is noted. Hold to the low end, and I'll tell him if it passes 6.
```

   - **R4**, sent 2026-12-09T14:46:29Z: the ruling on read 1.

```text
Director ruling on the (S) read (report fb5babef…, VERDICT REVISE, 3 BLOCKER / 7 MAJOR / 2 MINOR; I checked the sha and the verdict lines):
1. DESIGN: APPROVED. Put the added shifts OUTSIDE (1 + 0.014z): X̂ = (U x_raw + Σ s_b v_b∘γ)(1 + 0.014z) + Σ_s t_s (d_s∘γ) + √k (U x̂_T)∘g_P. The rule that decides it is V2-F2D DECLARATION.md:1033-1041 (I read the lines on main): the reference is the additive model, which models the covariance, not the generator. Since (S) builds its added shifts itself, it builds them in the reference's form. The shared-normalization alternative is declined.
2. OPEN (a): withdrawn in rev 3. Under the new placement there is no cross term to bound. Say so in rev 4, and do not cite the old bound as a result.
3. THE LIMIT: the readout states, next to the existing limit, that the normalization does not scale the two added blocks.
4. BLOCKERS (cap rule): each closes with a STOP test plus a killed mutant.
   - B1/B3: a test that the draws' empirical covariance matches Cov(E₀) + S within a declared tolerance, and that check_matched passes on the construction itself. Mutant: the shifts moved back inside the factor must FAIL it.
   - B2: the reader's one-cell example (amplitudes 1, 0.01, 0.01, 0; U x̂_T = 1e-4) as a test that the simulator gives the additive model's 0.7500, not 0.5040. The same mutant must fail it.
5. MAJORS 1–7 and the 2 MINORs: fix them in rev 4, with dispositions. For MAJOR 3: the own 0.01, divided over the new families by the union bound as V2-F2D does. Name the branches (50 with a joint family only for K ≤ 18; 2,000).
6. ONE delta read on codex-school is ALLOWED. It is the last one. Its packet is the dispositions plus the rev 3→4 diff and the tests, and it adds the 7 records MAJOR 7 names. Anything still open after it comes to me as a residual.
Budget: rev 4 ~1 lane-h keeps (S) inside 4–6. The adapter (pull-forward) continues on its worktree: commit it on a branch, no PR until the 28/28 mutant story is done (the equivalent one named).
```

   - **The rev 4 ruling**, sent 2026-12-09T15:07:56Z: α_S, this record, the z = ±50 test and the adapter. (The
     declaration's own R5 is a different record, A3 §6 and §9.)

```text
Director on (S) rev 4 (25960d874):
1. MAJOR 3: your reading is right, and it is what I meant: α_S = 0.01/F_S over the actual (S) family count, Holm within each family, union bound ≤ 0.01 over (S). Do NOT use the literal 0.01/L per family.
2. RECORDS R1, R2, R4: a lane's quote of my messages is not a record. When the delta read closes, I'll commit one short DECISION that binds (S) rev 4 at its sha and carries those rulings (R1, R2, R4 and today's) verbatim. The declaration then cites that decision, not my transcript. Send me R1/R2/R4's exact text and times with the read's verdict.
3. The z = ±50 enumeration for B1/B3 is accepted; say in §7 why the Monte Carlo can't resolve it at N(0,1). Rev 3 is uncommitted, and the diff in the packet is fine.
4. Adapter: agreed, no PR until #1918 merges and fixtures from its real outputs are in.
Budget noted: ~3.5 lane-h spent, ~2.5 to go.
```
