# EAVAIL139 DECLARATION (rev 1, 2026-11-30): v2's truth E_avail with the charged-pion mass, 139.57 MeV

**By** ibu-chi, at the director's request. **It authorizes nothing yet.** No code, product, number or note text
changes until the director binds a package and gives each step's GO. Any optional item needs Joseph's yes.

**Review (the director, 2026-11-30).** Draft r1 (sha256 `a7ab22af…`) was accepted as the declaration to commit:
- Route A, with C-EXACT carried and re-run only outside the measured join; C-NULL, C-SIZE and C-SITES; O4 recommended;
  the pre-binding inventory; and Route B back to the director and Joseph if any input is gone.
- O1, O2 and O5 go to Joseph as separate lines when the director brings him the binding.
- O4 and the inventory connect are on the director's GO, once the code package is reviewed.

This rev 1 is r1 with these edits, made at commit:
- this review paragraph;
- the sites re-verified at main `aae9cf15`, with Eq. (1)'s line (`sec2_method.tex:54`) added to §6 and MP-2's constant
  line (`:120`) named in §2;
- DECISION-20261130b cited as merged;
- §4's last item pointed at the v2 product list in `../README.md`, and §7's step 1 updated.

**Authority:**
- `DECISION-20261130-joseph-eavail-139-for-v2.md`. Joseph's answer to "Put the switch to 139.57 MeV on the v2 list?"
  was "yes".
  - Item 1: **v2 uses 139.57 MeV at all seven sites of #622 §1**, priced and bound inside v2's plan, with its own
    declaration.
  - Item 2: **v1 is unchanged**. It keeps 135 MeV and the disclosure, and `DECISION-20261101-joseph-eavail-keep-135.md`
    stands for v1.
  - Item 3: nothing changes now.
- The pricing record is `ASSESSMENT-20261031-eavail-charged-pion-mass-switch-pricing.md` (#622, merged `d625787d`,
  measured at `c7c3ab21`). This declaration re-verifies the sites at today's main; everything else it carries from
  #622 by citation.

## 1. What changes

For every simulated event, truth E_avail falls by **4.57 MeV × n_π±**, the number of final-state charged pions
(#622 §0). This is exact per event, because (E_π − 139.57) = (E_π − 135) − 4.57.
- **Unchanged:** reco E_avail (the calorimetric `NewEavail`), the data, the weights and the 2D result (#622 §2).
- **What moves:** truth E_avail and the generator predictions. They move together.

## 2. The seven sites (re-verified at main `aae9cf15`, 2026-11-30)

They are the same files and lines as #622 §1:

| # | site | constant now | change |
|---|---|---|---|
| 1 | `MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:364` (`GetEAvailableTrue`) | `double mass_pion = 135;` (MeV) | 139.57 |
| 2 | `3d-unfolding/genie/genie_to_xsec3d.py:42` (imported by `gen_to_xsec5d.py`, `gen_to_xsec_eavailW.py`, `genie_mec_to_xsec3d.py`, `fsi_variation_xsec3d.py`, `mode_decomp_eavail.py`) | `MASS_PI_PM = 0.135` (GeV) | 0.13957 |
| 3 | `3d-unfolding/genie/nuwro_to_flat_5d.C:44` | `MPI = 0.135` | 0.13957 |
| 4 | `3d-unfolding/genie/nuwro_to_flat.C:31` | `MPI = 0.135` | 0.13957 |
| 5 | `3d-unfolding/genie/gibuu_to_xsec3d.py:53` | `MASS_PI = 0.135` | 0.13957 |
| 6 | `3d-unfolding/genie/gibuu_to_xsec_eavailW.py:38` | `MASS_PI = 0.135` | 0.13957 |
| 7 | `nd-unfolding/pet/pointcloud_projection.py:51` (PET, not on the reported path) | `M_PION_EAVAIL = 135.0` | 139.57, with a comment. `docs/EAVAIL_DEFINITION.md` §3 warns that setting this and `M_PI` alike hides the distinction |

**All seven change in one commit.** Sites 2–6 say "match CVUniverse", so a partial change would compare two observables
(#622 §1).

**Followers that also move:**
- `mp2_s1_dump.py:120` (`E - 135.0`, in the re-derivation documented at `:118`), MP-2's join control;
- `gen_to_xsec5d.py:181`, its check against `eavail_true`;
- the comments that say "matches CVUniverse mass_pion=135" (e.g. `genie_to_xsec3d.py:42`).

## 3. The route: no event-loop rerun (#622 §3.1, Route A)

**How.** The shift is applied at the dump, from each event loop's own branches: E_avail = `MC_eavail − 0.00457 ×
MC_npip`.
- `MC_npip` counts π± with E − 139.57 > 0 (`CVUniverse.h:257-265`).
- So the expression equals a 139.57 event loop for every pion except one stored with E ≤ 139.57 MeV.

**Controls, each fail-closed:**
- **C-EXACT, already measured on today's files.** #622 §7.5: MP-2's join counts **0 of 34,858,834** π± with stored
  E ≤ 139.57 MeV. Its C3 matched `MC_eavail` bitwise on all 32,849,103 MCgen rows. The truth-denominator tree equals
  the signal tree as a multiset of (`MC`, `MC_pz`, `MC_eavail`, `MC_q3`, `MC_W`, `MC_npip`, `w_truth`) tuples. So the
  dump-side shift is exact for these files.
  - The control re-runs the count on any file that wasn't in that join (the laterals, MP-1 and 5B period loops). If any
    such pion exists, the deviation is bounded by count × (E − 135) and declared before any number is read.
- **C-NULL.** The new dump code, with the shift set to zero, reproduces each existing dump byte for byte (or to its
  declared tolerance). So the only change is the shift.
- **C-SIZE.** Before any reading, the re-dumped prior-level shift must match step 0's measured first-order shift (#622
  §7.2) to within a declared tolerance. This catches a wrong sign or factor.
- **C-SITES.** A test fails if any of the seven sites, or a follower, still carries 135 or 0.135 as the charged-pion
  constant.
- **O4 (offered; under 0.1 node-h, cap 0.25):** one playlist's CV event loop built with 139.57 and compared row by row
  with `MC_eavail − 0.00457 × MC_npip` (#622 §7.8). It tests the implementation in a separate scratch build.
  **Recommended.**

**The inputs Route A needs, and their state.**
- The read-only pscratch survey v2 (2026-11-30T04:43Z,
  `fd/ibu-coverage-f-20261128/receipts/pscratch-survey2-20261130/`) lists:
  - `nd-unfolding/of_inputs_5d.npz` (PROTECTED, lstat only);
  - the `nd-unfolding/active_universe_5d/` tree, with its `fps/*/runEventLoopOmniFold_5D_1M_active_*.root` loops
    (atime July).
- #622 §3.2 gave purge exposure from 2026-11-09 for the per-playlist universe loops and from 2026-11-22 for their merge.
  So they exist today but are exposed.
- **Before binding:** a stat-only inventory, and a sha256 pass under O_NOATIME, of every Route A input: the 5D
  omnifile, `of_inputs_5d.npz`, the bank, and the lateral, MP-1 and 5B period loops. It runs as its own connect, under
  cov2d's ack.
- **If any is gone,** Route B applies (#622 §3.2): the event loops are rerun, MP-1's at a measured 3.913 node-h, and the
  universe loops with no measured wall. That goes back to the director and Joseph before anything runs.

## 4. Products to remake, and the price (from #622 §3.1, the as-billed node-h)

<!-- absence-ok: 'unmeasured' carries #622 sec. 3.1's price row for A1-A2 (no wall was measured); it claims no missing study -->
| step | product | node-h measured | cap |
|---|---|---:|---:|
| A1–A2 | re-dump `of_inputs_5d.npz` and the universe bank's truth coordinates | **unmeasured** (analogue: 7:12 per `nn_dump` lane) | 4:00 declared (A1) |
| A3–A4 | the detector dump and 9 lateral dumps | 0.152 or 0.158 (one of two jobs) + 0.430 | 2.18 (A4) |
| A5–A7 | S1: pilot, P1, P2, seed (256 unfolds); set A (50 replicas, the (e) CV); 10 lateral unfolds | 6.042 + ≤ 2.593 + 0.336 | 15.5 + 4.0 + 1.25 |
| A8 | MP-1 dumps and 11 unfolds (C_resp) | 0.301 + 0.593 | not committed |
| A9 | the generator grids (GENIE CV, GENIE+MEC, NuWro re-flattened, GiBUU, Tune v1) | 0 (login) | — |
| A10 | L-5D-PV J5 and J1 (C_model) | 0.225 + 0.239 | 0.42 + 0.5 |
| A11 | 5B jobs A and B (C_PL,5D) | 0.577 + 0.319 | 1.0 + 1.5 |
| A12 | F1 fake data | 0.105 + 0.310 + 0.609 | 2.5 |
| A13 | RE-1: the 3D and 4D central values | 1.627 | 6.0 |
| A14 | CT-3b closures (13) | 0.436 | 0.75 |
| A15–A16 | the login chain (S1 assembly, C_resp, C_model, Stage G, its followups, the flux bootstrap, the 5B readers, the addition chain, the data product), then the values macros and the note rebuild | 0 | — |
| | **total measured, A3–A14** | **≈ 14.9** | **≈ 35** |

- **On CPU.** #622 priced every step on CPU nodes. `DECISION-20261130b-joseph-v2-start-and-compute.md` allows m3246_g
  and Delta for v2. A move of any step is its own question: a layout and a reproduction test, as for PTMC.
- **The S1-scale unfolds (A5–A7) dominate,** at about 9 node-h.
- **The m3246 CPU balance** was 142.3 at 2026-11-30T10:17Z, so the cap fits. Queue time is the constraint, as PTMC's
  replicas show.
- **What v2's plan decides.** The table is v1's product set as #622 mapped it. v2's product list (`../README.md` §1)
  decides which rows apply; the other v2 items may remake some of these products anyway. Where a product is remade for
  v2 regardless, the shift costs no extra node-h; it rides along. That accounting goes in the binding.

## 5. Separate lines for Joseph (not in this price)

- **O1. The A7 calibration and power products:** **207.899 node-h** measured (#622 §3.1, optional rows). They back F0's
  grade and the joint test.
  - Without O1, F0b and the joint test stay on 135, labelled as such.
- **O2. 1B stage 2 on the new definition:** 5.489 node-h measured for stage 2 as run (it STOPped at gate D). 2b and 2c
  were never submitted.
- **O3. The scalar-5D adopted covariance and PET:** not priced (#622).
  - PET's truncation validation (`pointcloud_projection.py`, site 7) compares its own E_avail with the stored
    `MC_eavail`. On any 135 MeV omnifile it will now differ by 4.57 MeV per charged pion (the code design's D7; the
    director's ruling (c), 2026-11-30).
- **O5. A seed-matched 139.57 unfold of the (e) central value** (about 0.25–0.5 node-h, cap 1.0; #622 §7.8). It
  measures the step-2 retraining effect that the first-order 0.21σ / 0.42σ leaves out.
  - It is cheap, and it would let v2's note state the exact size of the change from v1. **Recommended** if v2 compares
    itself with v1.

- **Amendment 1: Joseph's decisions on O1–O5 (2026-11-30, to the director).** His words: "lets do you
  recommendations".
  - **O5: YES.** The seed-matched 139.57 unfold of the (e) central value (≤ 1 node-h) gives the exact v1 → v2 size.
  - **O2: YES.** 1B stage 2 on 139.57 (5.489 node-h measured as run).
  - **O1: DEFERRED until FDBIAS step 0.** If the bias term heads for adoption, O1 is rebuilt on 139.57 on m3246_g.
    Otherwise the A7 products stay at 135, labelled.
  - **O3 stays unpriced.**
  - O2 and O5 go into the binding's product list.
- **Open item: FDBIAS's adopted term (Joseph's, at its adoption).** The director's order (2026-11-30;
  `../README.md` §2): FDBIAS steps 0–2 may use 135 products, and its V3 runs only after this package's code lands.
  An adopted FDBIAS term is either rebuilt on 139.57 inputs or carried with a documented offset of at most 0.21σ per
  cell (#622 §7). F0b and F1 are A7-derived, so a rebuild overlaps O1. FDBIAS's declaration carries the same item.

## 6. What the note text and figures need (v2)

The paper has left the tree. These are the note's sites at main `aae9cf15`; the full list goes in the code package.

**The definition:** `sec2_method.tex:54` (Eq. (1)'s `(E_{\pi^\pm}-135\,\mathrm{MeV})` term) and `:60`.
- It currently reads: "Following the MINERvA analysis software, the charged-pion term subtracts \SI{135}{MeV}, the
  neutral-pion mass. The charged-pion mass is \SI{139.57}{MeV}. Using the charged-pion mass instead shifts the
  \resSixteen{} … by at most \fvval{eav-cellmax} standard deviations".
- For v2 it becomes a statement that v2 uses 139.57 MeV, plus a sentence on v1's 135 MeV and the size of the change.
  That is Joseph's wording, through rewrite-helper.
- `\fvval{eav-cellmax}` stops being a what-if, so its producer and meaning change.

**The other note sites:**
- `appD_reproducibility.tex:133` ("Keep the \SI{135}{MeV} charged-pion offset …");
- `primer_body.tex:165-167`;
- the `records_r02_method.tex:85-86` and `records_r04_higherdim.tex:59,69` records. They are records of v1, and they
  stay as v1's history with a v2 pointer.

**Every E_avail-dependent number,** through `make_values_fived16.py` (#622 §5: about 1,243 E_avail-dependent keys, 938
printed). Its hard asserts that a rerun could trip are #622 §5's list.

**Figures:** every E_avail-axis figure in the 5D, 3D and 4D sections and in the validation section, regenerated from
the remade products. #622 found that two closure figures had no tracked producer. That is re-checked in the code
package; if it's still true, they stay on 135 and are labelled.

**Records:**
- `docs/EAVAIL_DEFINITION.md` §1 and §3 (the site list);
- UD-002 (v1 only, with a v2 pointer);
- OI-30 and OI-59;
- the claim-to-evidence and fact ledgers;
- the data product and deposit for v2.

## 7. Sequence

1. The director reviewed draft r1 (above). This rev 1 is committed with its sha, **before any code**.
2. The code package (on its own branch):
   - the seven sites and their followers;
   - the dump-side shift;
   - C-SITES, C-NULL and the C-SIZE harness;
   - tests, mutants and one independent read.
3. The input inventory connect (§3), under cov2d's ack and the director's GO.
4. The binding: M, the steps, the caps, and which rows v2 needs.
5. The runs, each on its own GO, then the note text through Joseph and rewrite-helper.

**CANNOT AUTHORIZE:**
- any run, connect or note edit;
- O1–O5 (Joseph's);
- any change to v1.

## 8. v1's pinned commit (the code design's D8, as fixed by the director, 2026-11-30)

There is no v1 tag; tags and releases are not created for this. v1 reproduces from **v1's last main commit**, which is
the first parent of the merge that landed site 1:

- **v1's last main commit: `dbf6dcb218a09c0548c40f540aa35ad0dcac376a`**, from `git rev-parse 5ec43840a952c47080d4bd738fa61e4044c2aafb^1`.
- **The merge that landed site 1:** `5ec43840a952c47080d4bd738fa61e4044c2aafb` (#1569, code head `b57e2a57`). From it on, main's event loop and
  generator converters are v2's (139.57 MeV).
- **Checked at `dbf6dcb2`:**
  - `CVUniverse.h:364` reads `double mass_pion = 135;`.
  - The two v1-provenance pins (`runEventLoopOmniFold.cpp` `57792e42…`, `mp2_s1_dump.py` `22129d9a…`) hold the same
    bytes there as at `aae9cf15`, the commit `test_eavail139_sites.TestV1ProvenancePins` checks them against.
