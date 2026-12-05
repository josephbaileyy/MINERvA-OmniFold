# REGCOV v1.3 design: the energy-response term on the region shares (2026-12-05)

**By** limitation-resolver, for the director to bind. **Item:** the director's rulings of 12-05:
- B: the existence check found the response inputs committed and projectable;
- v1.3 is v1.2 plus V_resp on the shares;
- R11 waits for v1.3.

The v1.2 read (`../reads/r1/`) found that the cell-level response and run-period σ's on the cells overlapping (b) are
1.5–3.7%: larger than (b)'s 0.8% share σ and smaller than its 5.4% excess. No committed number carried them onto the
share. v1.3 carries the response term. The run-period term is a separate fetch package (§7).

**No v1.3 number exists yet.** Nothing in this note was computed from the response products on any region.

## 1. Inputs (committed; no fetch)

- **The 11 MP-1 S1 species-response unfolds:**
  - location: `docs/orchestration/state/measurement-paper/phase1/mp1/s1-receipts/verify/mp1s1_<v>_b-_j-.npz`;
  - variants: v = zero, then proton, meson, em, other and xtalk, each at m1 and p1;
  - each sha256 equals its pin in `assigned-uncertainties/C-RESP-SPEC.md:41–51` and in `nd-unfolding/build_cresp.py`
    `PRODUCTS` (11 of 11, checked by command on 12-05);
  - each holds `xsec_flat` (65,856,) on S5P's `FINE`.
- **The builder:** `nd-unfolding/build_cresp.py` (sha256 `fe1aec8b…`; the full digest is pinned in code). It is imported
  unchanged, so its `load_product` applies each product's sha, its two input-dump digests and its estimator meta checks.
  Its `species_block` gives S1's lateral block, which it checks equals d dᵀ.
- **The record to reproduce:** `assigned-uncertainties/cresp/cresp.json` (sha256 `19bb2ee1…`), with the per-species
  16-cell `relative_sigma`.
- **v1.2, unchanged:** `regshape.py` (sha256 `ee8bb4a0…`, checked before import) and its record `run-1/shape.json`
  (pinned). Through regshape, also v1.1's regcov.py, crep-2 and regions-2, so C-REP reuse is as in v1.2.

## 2. The term

- **Per primary species** s ∈ {proton, meson, em, other}: d_s = U (x_s,p1 − x_s,m1)/2 and C_s = d_s d_sᵀ. This is
  build_cresp's recipe (`build_cresp.py:9–11, 108–113`) with U5 in place of U16.
  - V_resp = Σ_s C_s, which has rank at most 4.
- **Cross-talk** is built the same way and reported beside V_resp, never summed. This follows build_cresp and MAT's "DO
  NOT USE".
- **Stated limits:**
  - neutron and muon deposits are not varied (cresp.json `labels.not_varied`);
  - the products are single unjittered unfolds of MP-1's chain, as for the note's C_resp;
  - the shifts are taken as the products give them, with no CV and no re-centring.
- **On the shares:**
  - each species moves the shares by J d_s, with v1.2's Jacobian J from the central f5;
  - V_r,resp = J V_resp Jᵀ;
  - the combined share covariance is V_r + V_r,resp, where V_r is v1.2's field-standard share covariance.
- **The fractional view, printed:** each species' share shift (J d_s)_R / r_R. This is the region-level counterpart of
  the cells' response σ.

## 3. The readout, for each region (a), (b), (a1), (a2)

- σ_r,resp and its per-species split, plus cross-talk beside them;
- σ_r,combined = √(V_r + V_r,resp);
- z_shape,combined = (r − ρ)/√(V_r + V_r,resp + V_ρ), against Tune v1 for all four regions and against NuWro for
  (a), (a1) and (a2) only;
- the double ratio's σ with the response included;
- v1.2's field-standard values beside them, unchanged;
- the same set for f_T (the response's fractional σ on the total).

## 4. Wording (recommendation)

- **The class is decided by z_shape,combined against Tune v1**, under the director's signed rule at threshold 2.
  This is the more complete of the two uncertainties.
- v1.2's field-standard class is printed beside it.
- If the classes differ, the text uses the combined one and says the response term changed it.
- **R11's clause becomes** "with the energy-response term included, …". The run-period term stays "not determined"
  unless §7's fetch lands.
- **Unchanged:**
  - never "multinucleon deficit" or "DIS";
  - "not a calibrated significance" next to each z;
  - (b)'s z is never quoted as a significance.

## 5. Controls (any failure stops the run, rc 3, before any region value where stated)

- **C-IN:**
  - regshape.py's and build_cresp.py's sha256 are checked before import;
  - cresp.json's and run-1/shape.json's sha256 are checked before they are read;
  - the 11 products go through `build_cresp.load_product`.
- **C-REP-RESP (before any region value).** The same species code with U16 (S1A's
  `functional_matrix(fine_map(H2))`) and DP's f reproduces cresp.json's per-species 16-cell `relative_sigma` to 1e-9
  relative:
  - proton, meson, em, other, xtalk and the summed C_resp;
  - DP's f is S1's central integrals, which v1.1's C-REP tied to the central to 4.4e-16.
- **C-PREV2:** the v1.2 build, through regshape's own functions, reproduces run-1/shape.json's V5, f_T, V_r and every
  region's r, ρ and z_shape to 1e-12. This shows that the base under the response term is v1.2's.
- **C-RANK:** each species block on U5 has rank ≤ 1, and V_resp has rank ≤ 4 (relative 1e-12).
- **C-PSD:** on V5 + V_resp and on V_r + V_r,resp, as in v1.2.
- **C-NORM:** unchanged from v1.2. A common response scale would cancel too, but the shifts are not common, which is
  the point.
- **Tests and mutants:**
  - synthetic species shifts with a known share projection;
  - a common-scale shift that must give a zero share σ;
  - a C-REP-RESP failure on a perturbed cresp copy;
  - cross-talk excluded from the sum;
  - the wording class taken from the combined z;
  - a mutant receipt with a baseline, on copies, never the live tree.

## 6. Price, run and read

- **Price:** 0 node-h, one laptop pass at nice 10 and one thread, gated on load < 12.
- **Order:**
  1. Code `shape/resp/regresp.py`, with tests and mutants.
  2. The shas to the director.
  3. The GO.
  4. One run to `shape/resp/run-1/`.
  5. Commit it unread.
  6. A one-round read: codex-school2 (gpt-6.2-sol) plus Sonnet 5.5 as the second family. Two codex accounts are one
     family; Grok ends today and Gemini's weekly quota is at 1.9%.
  7. R11 v3 to the director.

## 7. The run-period term (separate package, in parallel)

- **Where it stands:** C_PL5D is committed only as 16 × 16 (`fd/with-cpl/block/cpl_block.npz`). The 3 × 11 per-period
  unfolds are on pscratch at `/pscratch/sd/j/josephrb/fd-ct-5b-20261030` (`FD-CT-5B-REPORT.md:65`).
- **The plan:**
  1. Derive a literal path list (each period's central unfold and its own MC truth) from the producer's workdir and
     argv.
  2. cov2d's fence on the full read set.
  3. A connector on the proven connect-rcf pattern, with its sha to the director.
  4. The director's GO and cov2d's ack, on AC, before the NERSC cert expires (12-06 06:24Z).
- **If the files were purged,** the term stays "not determined".
- **If they land,** v1.4 (or a v1.3 rerun, if the director prefers) propagates C_PL5D on U5 by 2D's DESIGN §2 recipe.
  The control: the 16-cell rebuild must reproduce cpl_block.npz's C_PL5D.

**MEASURES:** the energy-response term on the four regions' shares and the total, and the shape contrast with it
included.

**CANNOT AUTHORIZE:** any note text; adoption of anything into C_rep,5D; any coverage statement.

**NOT CITABLE FOR:** the run-period term; neutron or muon response; a validated uncertainty.
