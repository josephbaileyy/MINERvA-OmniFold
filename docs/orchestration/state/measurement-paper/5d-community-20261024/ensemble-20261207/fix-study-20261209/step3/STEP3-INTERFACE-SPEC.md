# Fix study, step (iii): PILOT-FB-S, the interface spec for the code lane

**By:** the limitation-resolver lane, for the lane that writes step (iii)'s code (tier3-design, on the
compute-director's hand-off). This spec authorizes no compute and binds no code. The code it describes is bound
by the compute-director and run under its own GO.

**Governing text:** `../FIX-STUDY-DECLARATION.md` rev 1.1 (sha256 `1ac71495…`), bound by
`docs/orchestration/DECISION-20261209f-director-binds-fix-study-rev1-1.md`. Its §3 (step (iii)) and §3.5 (the
witnesses) are the authority. This spec only maps them onto PILOT-FB's code. Where the two disagree, the
declaration wins. Report the disagreement to the compute-director; do not resolve it in code.

**The base:** PILOT-FB as bound, i.e. declaration rev 3 at `522ac0b6` and code at `378f0bed`. The files below are
byte-identical between `378f0bed` and `origin/main` at `bddd2bec`, per `git diff --stat 378f0bed bddd2bec`, which
is empty:
- `fb_pilot_edges.py`, `fb_pilot_gates.py`, `fb_pilot_probe.py` and `fb_pilot_analyze.py`;
- `sbatch_pfb.sh` and `pfb_smoke_prep.sh`;
- `tests/test_fb_pilot.py` and `tests/fb_pilot_mutation.py`.

The receipts that go with that code are `pilot-fb/code7/`.

**The bound files** (sha256 computed at `bddd2bec`; each equals its blob at `378f0bed`):

| file | sha256 |
|---|---|
| `nd-unfolding/fb_pilot_edges.py` | `439e92262c85a86b4aca6b7e368972d2cc0a12bca3c55eb02e5ec019b927965a` |
| `nd-unfolding/fb_pilot_gates.py` | `b55ea40d3691521248813b1702d7c3442aa7564e9956d1a8d211a1522371cd09` |
| `nd-unfolding/fb_pilot_probe.py` | `478316c13b2d902cebbb56e68c3e2762ecc49f57063a545ff87c0fdf9678e464` |
| `nd-unfolding/fb_pilot_analyze.py` | `4e1f92b8c3ea056a6f28b66548a1c1dfe75b4893c63d1f40efbaf98230db4b2d` |
| `nd-unfolding/sbatch_pfb.sh` | `5407e3f90ca3755a464346e7e6fd0f200025164dc10b1f97822720e2e25ad168` |
| `nd-unfolding/pfb_smoke_prep.sh` | `307109fee38eab867bc4dd0dd33f0e02198f2b838069d9ff38ff6791bdfd833f` |
| `nd-unfolding/tests/test_fb_pilot.py` | `a2acdd75b886bfcfe86b6868a82ac1fb0220548527d5c1d1493e05001fa8add6` |
| `nd-unfolding/tests/fb_pilot_mutation.py` | `3f09d061b5a7476e8793fb2b936f40b5693e7237ea88e99d544f9e6a53942add` |

## 1. The one change, and what does not change

PILOT-FB §3 rule 6 places each edge at the admissible gap whose count B_k = #(F ≤ u_k) is nearest
t_i = q_i · N. Here F is the role's full fit column (`fb_pilot_edges.place`, lines 88-117).

**PILOT-FB-S** computes B_k and N from the role's **reference population** P instead (declaration §3.1). P is the
role's simulation fit rows only:

| role | fit column F (unchanged; `fb_pilot_probe.role_matrices`) | reference P (new) |
|---|---|---|
| `ref` | `signed_sample(exp)[0]`: observed rows at count > 0, then template rows at weight > 0 | the template rows `tmpl[ok_t]`, i.e. the trailing `n_t` rows of F (`s5n_pseudo.signed_sample`, `:222-228`) |
| `clf1` | `MCreco[pt][pr]` ++ the measured rows | `MCreco[pt][pr]` |
| `reg` | `MCgen[pt][pr]` | `MCgen[pt][pr]` (P = F) |
| `clf2` | `MCgen[pt]` twice | `MCgen[pt]` twice. Taking it once gives the same B_k/N ratio; the spec fixes "twice" so that P is a sub-multiset of F |

Everything else is PILOT-FB's, on the **full** populations, exactly as bound:
- rules 1–2 (finite; the zero band) on U = F ∪ scored;
- z (rule 3) from the full F;
- the admissible gaps (rule 5) from the full U;
- rule 7's JSON;
- G0's INFEASIBLE semantics, G2, G3(a)–(c) and identity.

**How to implement it** (a rule for the code lane):
- Do **not** edit any bound PILOT-FB file. Put the change in NEW files, for example `fb_pilot_s.py` (placement,
  prep and the new witnesses) and `tests/test_fb_pilot_s.py`.
- Install it the way PILOT-FB and RS1 install theirs: rebind names the bound code resolves at call time.
  - `fb_pilot_probe.install` reads `E.build_edges` / `E.place` through the module `E`. A wrapper can rebind
    `fb_pilot_edges.place` for prep only.
  - If a bound file must change after all, stop. Send its new sha256 to the compute-director before anything runs.
    That is the standing rule: any changed byte in an approved script goes back to the director first.
- `place_s(F, P, U, max_bin, offset, what)`:
  - It is `place` with `Fs, N` taken from P.
  - It calls the bound `check_policy(F, U)`, `zero_bounds(F)` and `admissible_gaps(U)` unchanged.
  - **Required identity:** with P = F it returns exactly what `place` returns, field by field, bitwise. This makes
    `reg` a regression check for free.

## 2. Inputs

- **The data:** PILOT-FB's inputs, unchanged:
  - FD-STAB's stability input: `of_inputs_5d.npz` `07fccc1a…` and `bkg_dump.npz` `2addac8f…`;
  - truth `eavail_shape`, amplitude 1.0, pseudo-seed 990000;
  - configuration (e), 5 iterations, 32 threads, estimator seed 42;
  - protocol jitter seeds 1–20.

  Use `fb_pilot_probe.check_namespace`'s declared values. Do not add any new data input.
- **The edge sets:** PILOT-FB's `SETS` (E1, E2, E3), unchanged.
- **The run:** PILOT-FB's arm table (`PILOT-FB-DECLARATION.md:187-193`):
  - A0 is reused (0 unfolds);
  - A0R: 1;
  - E1: base plus jitters 1–20, 21 unfolds;
  - E2 and E3: the base each, 2 unfolds;
  - **24 in total.**

  The price is PILOT-FB §7's: 0.63 CPU node-h expected, **cap 0.9**, one exclusive node with `--time=0:50:00`
  (declaration §8, row (iii)).
- **The A0 baseline:** RS1's pinned `runs/A0/rs1_A0_b-_j-.npz` `fd9f4b35…` and its jitters, read by `O_NOATIME`
  copy, as PILOT-FB reads them.
- **The root:** a NEW fresh root, not `pfb-20261117`. The job refuses if the root exists.
  - The job-name family is new, so its GO must reach every fenced lane (cov2d included) before submission.
  - Propose the root and family names in the GO request; the director fixes them.
- **The derived job files** (the compute-director's ruling (b), 2026-12-09). The bound files hard-code the root and
  the `pfb_*` family (`sbatch_pfb.sh:121-144`, `pfb_smoke_prep.sh:97`, `fb_pilot_analyze.py:80-81,616-619`), and they
  name the entry point `fb_pilot_probe.py` (`sbatch_pfb.sh:205,225`, `pfb_smoke_prep.sh:156`). So step (iii) adds
  three NEW derived files and edits none of the bound ones:
  - `sbatch_pfb_s.sh` (from `sbatch_pfb.sh`);
  - `pfb_s_smoke_prep.sh` (from `pfb_smoke_prep.sh`);
  - `fb_pilot_s_analyze.py` (from `fb_pilot_analyze.py`).

  Each derived file has an **allowlisted diff test** against its bound parent. The test fails on any changed line
  outside the allowlist, so a derived file can change only the root, the family, the entry point and the variant
  check. The root and family values come from the GO.

## 3. Outputs

**`edges/INDEX.json`** keeps `"schema": "pfb-edges/1"` (the compute-director's ruling (a), 2026-12-09:
`fb_pilot_analyze.py:377-379` refuses any other schema). It is the PILOT-FB index (`build_edges`, lines 177-189) plus
these fields:
- top level:
  - `"variant": "pfb-s-edges/1"`. `fb_pilot_s_analyze.py` refuses an INDEX that lacks this variant, so no
    PILOT-FB index can be read as an S index;
  - `"placement": "simulation"`;
  - `"inputs"`: the npz and bkg sha256, the pseudo-seed and the truth;
  - `"base_code"`: `"378f0bed"` plus the sha256 of each bound file it imports;
  - `"code_sha256"`: the sha256 of each new file;
- per (set, role), `"reference"`:
  - the rule's text (a role-keyed constant, not free text);
  - `n_rows`;
  - the sha256 of P's float64 bytes, C-order;
  - for `ref`, `n_o` and `n_t` from `signed_sample`;
- per (set, role, feature): PILOT-FB's `z, n, admissible, intended`, plus `"N_reference"`.

The edge JSON files keep PILOT-FB's native format and names. Their sha256s go into INDEX.json as PILOT-FB records
them. The run path's existing check (`fb_pilot_probe.install`, `mode == "run"`) then verifies each file against
INDEX.json unchanged. A test must show that the bound run path accepts the S index, and that `fb_pilot_s_analyze.py`
refuses an index without `"variant": "pfb-s-edges/1"`.

**Products and gate records:** PILOT-FB's, unchanged. They are read for G2's §5.2 outcome
(`PILOT-FB-DECLARATION.md:322-356`) by `fb_pilot_s_analyze.py`, whose reading logic is the bound parent's under the
allowlisted diff test.

**The new witnesses,** in each product's meta, in a block `"pfb_s"` (schema `"pfb-s-witness/1"`):

| witness | per | content | on failure |
|---|---|---|---|
| **z** (§3.2) | every forced fit, per feature | z recomputed from the actual fit column, against INDEX.json's z for that (set, role, feature) | the product reads PREMISE FAILED (z). It is written, flagged, never dropped |
| **D-STRAD potential straddlers** (§3.3) | (set, role, feature), at prep and on every product | count of rows of the full U whose envelope [u − ½s(u), u + ½s(u)] contains an element of the intended list (the edges, the zero bounds z counts, and +∞), split into simulation and observed rows. ½s(u) is the bound `fb_pilot_edges.half_step(u)`, not a new one | none: it is a count. It must be **0** for every row present at prep (§3.1); a non-zero count at prep is a code bug, so the job refuses |
| **D-STRAD realized crossings** (§3.3) | jittered products, (role, feature) | rows whose intended index differs from the base's, split into simulation and observed rows | none: G2 already reads them. This is G2's per-row comparison, broken out by class |
| **O3, the LightGBM version** (§3.5) | job start | `lightgbm.__version__` against the version recorded in `pilot-fb/code7/tests_lightgbm.txt` (4.6.0) | refuse unless equal, or unless G3's tests were re-run on the production version and committed |

G2, G3(a)–(c) and identity stay PILOT-FB's own records, on every fit.

## 4. Required tests (each with a mutant that the test kills)

1. **The identity:** `place_s(F, F, U, …)` equals `place(F, U, …)` bitwise on PILOT-FB's own placement fixtures,
   and on a random fixture with ties.
2. **Placement reads only P:**
   - a fixture where observed rows sit in a dense cluster. Moving them changes `place` and leaves `place_s`'s
     edges unchanged, as long as the admissible gaps are unchanged;
   - a second fixture where an observed row splits an admissible gap: the edge moves off it (admissibility from
     the full U).
3. **z from the full F:** negative values only in observed rows give z = 1 with P all positive. A mutant computing
   z from P must die.
4. **The `ref` reference:**
   - P is exactly `signed_sample`'s template block, checked against `n_o`/`n_t` on a fixture with zero counts
     and zero weights;
   - the mutant uses the observed block, or the template rows with zero weight.
5. **INDEX.json:**
   - the fields above are present and complete, with `"schema": "pfb-edges/1"` and `"variant": "pfb-s-edges/1"`;
   - the bound run path accepts it;
   - `fb_pilot_s_analyze.py` refuses an index without the variant (the mutant drops the check);
   - a one-byte change to an edge file refuses at run, as PILOT-FB's does.
6. **The z witness:** a replica-like fit column with every value beyond +K dropped reads PREMISE FAILED (z), and
   the product is still written and flagged.
7. **D-STRAD:**
   - prep counts are 0 on the prep rows;
   - one injected observed row inside an edge's envelope counts 1 (class "observed");
   - realized crossings agree with G2's per-row comparison on a two-product fixture.
8. **The derived files:** each of `sbatch_pfb_s.sh`, `pfb_s_smoke_prep.sh` and `fb_pilot_s_analyze.py` passes
   its allowlisted diff test against its parent. A mutant that changes a line outside the allowlist must die.
9. **The bound files are untouched:** a test that sha256s each bound PILOT-FB file against the bound-files table above and fails
   on any change.
10. **O3:** a stub version 4.5.0 refuses.
11. **Mutation:** use PILOT-FB's mutation harness pattern (`tests/fb_pilot_mutation.py`).
    - Run it on a copy outside the live tree, baseline first.
    - Include new data files in the copy list.
    - One worker, nice 19, BLAS threads = 1.
    - If it takes longer than 30 min, ask the director before starting it.

Commit the receipts in the `pilot-fb/code*/` style: syntax, laptop tests, LightGBM tests, mutation, `receipts.sh`
from a clean clone. Each test run also needs hosted record-checks SUCCESS at the exact head.

## 5. The interface with step (ii)

- There is none in code. Step (ii)'s tracer (the limitation-resolver lane) imports `fb_pilot_gates.g3a` /
  `parse_dump` unchanged for the bin-index dump; step (iii) uses them unchanged. Neither lane edits them.
- **Order:**
  - (iii) is **submitted** only after (ii)'s G0 reads HOLDS (declaration §1.3, G0);
  - its code, tests, read and GO request can be done before that;
  - the GO request names G0's result by its committed receipt.
- **Shared environment:** the same deploy pin and setup as PILOT-FB's `sbatch_pfb.sh`. If (ii)'s job finds an
  environment problem, it is reported to both lanes before (iii) is submitted.

## 6. Out of scope here

- Step (iv)'s T1 cells.
- The data edge-prep step (§3.4, its own GO).
- D-STRAD on data.
- Any new LightGBM parameter.
- Any change to the arm table or to the cap. A change to the cap is an amendment, which goes to the compute-director.
