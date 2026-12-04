# EAVAIL139 BINDING 3 (DESIGN r0, 2026-12-04): the downstream compute binding, (b-compute), 2a-2k and order 3

**By** ibu-chi, for the director's binding and cov2d's fence. **It authorizes nothing.** It is the design the code is
written from. CP1 (the director, 2026-12-04): (b-compute) bound by 2026-12-06 18:00Z. (b-publish), the C-PUBLISH
manifest and the generator switches, is a separate package, bound before order 5.

**Scope of CP1 (the director, 2026-12-04, option (ii); recorded in the binding-3 DECISION):** CP1 (2026-12-06 18:00Z)
means the P job (with the four equivalence units) plus the wave-1 U steps (2a, 2c/2c′, 2e, 2f, order 3) bound; waves 2
and 3 bind by 2026-12-07 18:00Z.

**Governs:** `EAVAIL139-V1-DECLARATION.md` r4, §2 orders 2a-2k and 3, and §4's controls. Joseph's scope (2026-12-04):
Option R plus the cheap set; the cheap set's own bindings follow the core and never delay CP1 or CP2.

## 1. The architecture: patch, then rerun

Binding 1 showed the route: an existing 135 dump is re-expressed at 139.57 by `eavail139_patch.py`, whose own C-NULL
re-reads the dump's source omnifile row by row and refuses on any mismatch, so no byte-reproduction of a re-dump is
needed. (b-compute) does the same wherever a 135 dump still exists on pscratch, and reruns each historical consumer on
the patched inputs with its own launcher:

- **(P) patch jobs** (one compute job, binding 1's driver shape): MP-1's 11 variant lateral dumps, 5B's period dumps and
  RE-1's 3D/4D dumps, each against its recorded source omnifile.
- **(U) unfold and assembly jobs**, each the historical launcher with new input paths and pins (every changed byte to
  the director): 2a/2b (S1), 2c/2c′ (Set A, the (e) CV, O5), 2d (A7, on binding 2's patched laterals), 2e (MP-1
  unfolds), 2f/2h (5B jobs A/B), 2i (RE-1), 2j (EVW5D), 2k (PV prep, J1, J5).
- **Order 3** (A9 generator grids): login builds at 139.57 from the recorded raw samples, `phi-t` EXCLUDED (the
  recorded phi_t reused, sha-checked; the director, 2026-12-04).

## 1b. The equivalence control units (the director, 2026-12-04: they replace O4 as route (A)'s production check)

**No production record shows "patch ≡ re-dump" for any family.** What exists is binding 1's C-NULL (the patch reader
reproduces the v1 dump bitwise before it shifts); the synthetic-fixture tests `nd-unfolding/tests/test_eavail139_patch.py:207-240`
(a D4 v2 dump of a 135 loop, and unfold_nd at 139.57 on a 135 loop, equal the native-139.57 products); and the code
design's D6 bound (at most 1 float32 ulp). **O4** (`EAVAIL139-DECLARATION.md:80`, one playlist's CV event loop at
139.57 compared row by row) **stays offered and NOT run**; the four units below replace it as the production check.
Search for an O4 receipt: `git grep -l O4 -- docs/orchestration/state/v2-20261130/eavail139` finds only the declaration
and the code design.

**Four units, one per dump family, run FIRST in the P job.** Each re-dumps ONE member at 139.57 through the D4 collector
option (`nn_dump_inputs.py --eavail-pion-mass-mev 139.57`) on the same 135 source omnifile, and compares it with the
patch of that member's existing dump:
1. binding 1's 5D CV family: its cheapest member;
2. MP-1 lateral: one variant (em_p1);
3. 5B period: one period (PA);
4. RE-1 3D/4D: the 3D dump.

**The criteria, fixed here before submit:**
- truth E_avail differs by at most 1 float32 ulp per row, and the count of rows that differ is recorded;
- every other array is bitwise equal;
- in denom_nd, EVERY event that changes bin must have its E_avail within 1 float32 ulp of the bin edge it crossed. A
  move the ulp does not explain is a FAILURE ("counted" alone is not a criterion).

**The 5D CV unit's alignment rule (the director, 2026-12-04; that unit ONLY, `--align-sentinels`).** Binding 1's A1 patch
ran with `--rows legacy`, which keeps the −9999 truth-sentinel rows (KNOWN_ISSUES 76), while a fresh D4 re-dump uses
today's collector, which drops them. So, before E1-E3, the patch's row arrays (MCgen, MCreco, pass_reco, pass_truth,
w_truth, w_reco) are aligned:
- the mask is defined BY VALUE: rows whose truth E_avail equals −9999 in the patch;
- the re-dump must contain ZERO such rows, and the aligned-out count must be exactly 2,801;
- the patch's non-sentinel rows keep their original order (a boolean mask: no sort, no join on keys), so E2's bitwise
  equality on the row arrays is also the proof that the rows line up;
- anything else refuses. Tests: a moved sentinel row and a non-sentinel row dropped from the re-dump both end in a
  refusal or an E2 failure (`test_eavail139_equiv.py`, TestAlign).
The other three families were dumped with today's collector and compare with no alignment.

**Use:** a family's patch and its U steps are used only if that family's unit passes. A failing unit STOPs that family;
the others continue.

**Price:** about 0.5 node-h added to the P job (one node, serial, no extra queue wait).

## 2. The inputs that already exist at 139.57 (binding 1, run2; binding 2)

| product | path | sha256 | from |
|---|---|---|---|
| A1 | `$P/eav139-b1-run2/out/of_inputs_5d_v2.npz` | `3fcf34c2…` | binding 1 run2 (fetch-run2-20261203/manifest.txt:3) |
| bkg copy | `$P/eav139-b1-run2/out/bkg_dump.npz` | `2addac8f…` | binding 1 run2 (copy of the protected original) |
| A2 | `$P/eav139-b1-run2/out/bank_v2/` (cv.npz `a91ada46…`) | per file | binding 1 run2 |
| A3 | `$P/eav139-b1-run2/out/bank_detector_v2/` | per file | binding 1 run2 |
| A4 | `$P/eav139-b2-{pilot,prod}/<E>/out/lat_<E>_v2.npz` | from binding 2's receipts | binding 2 |

## 3. The (P) patch set (existing 135 dumps; EAVAIL139 inventory run-20261201, stat and sha recorded)

| set | dumps | source omnifiles | consumer |
|---|---|---|---|
| MP-1 (2e) | `$P/measurement-paper/phase1/mp1/s1/lateral/lat_<v>{,_bkg}.npz`, 11 variants | `…/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_<v>.root` (11) | MP-1 unfolds 60046417/19/21 |
| 5B (2f/2h) | `$P/fd-ct-5b-20261030/dumps/{nn,lat}_<X>{,_bkg}.npz`, X in ALL/PA/PB/PC | `$P/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_<X>_zero.root` | 5B jobs A/B |
| RE-1 (2i) | `$P/methods-paper/re1-20261022/out/{3d,4d}/of_inputs_{3d,4d}.npz` | the 3D/4D omnifiles (`7db0c27c…`, `5a1a7b9d…`) | RE-1 jobs |

**The 5B reduction is shown, not asserted** (sha256 and size from the EAVAIL139 inventory, run-20261201,
inventory.jsonl): nn_<X> and lat_<X> are byte-identical for every period, and nn_ALL = lat_ALL = MP-1's lat_zero.
So the 5B patch set is PA, PB and PC; ALL is MP-1 zero's patch.

    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  fd-ct-5b-20261030/dumps/lat_ALL.npz
    b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3     799215024  fd-ct-5b-20261030/dumps/lat_PA.npz
    33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f     478955123  fd-ct-5b-20261030/dumps/lat_PB.npz
    1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2     270149780  fd-ct-5b-20261030/dumps/lat_PC.npz
    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  fd-ct-5b-20261030/dumps/nn_ALL.npz
    b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3     799215024  fd-ct-5b-20261030/dumps/nn_PA.npz
    33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f     478955123  fd-ct-5b-20261030/dumps/nn_PB.npz
    1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2     270149780  fd-ct-5b-20261030/dumps/nn_PC.npz
    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  measurement-paper/phase1/mp1/s1/lateral/lat_zero.npz

OPEN: each set's dumper, so the patch tool's `--rows` choice and reader match (MP-1 and 5B laterals are
`s5p_input_dumps.py lateral`; 5B's `nn_<X>` and RE-1's are `nn_dump_inputs.py`); the patch tool's
`loop_mass_from_tfile` mtime rule on each source (all predate the marker cutoff; to confirm from the inventory).

## 4. Protected reads, and their routes (cov2d's terms; the director's acceptances, 2026-12-04)

- **The original 135 products** (N5 `of_inputs_5d.npz`, B5 `bkg_dump.npz`, the bank, bank_detector) are NOT read: every
  consumer takes binding 1's 139.57 products or a patched dump.
- **Fᵤ** `…/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` (`5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb`: stageB `b-flux/flux_files.json:15` = c04-repair `REPORT.md:90`; S1's `--flux-universe-file`) and **F₀**
  `…/baseline_flux/runEventLoopMC_MEFHC.root` (`d40aea69…`; MP-1, RE-1 inputs) and **cov_ptpl**
  `…/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root` (`6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3`: `RESULT-20260923-issue26-issue5.md:24`; RE-1 F1b/F2): each through `eavail139_patch.py copy` in
  its job (route (A)), passed explicitly, the default never reached (a test, as binding 2).
- **The NuE file** (cov2d's protected path 1): route (A), a staged copy (25,403 B, `e38ad7d2…`), for every Python reader
  in order 4 that the fence names; order 3's `phi-t` excluded and its unreachability tested.
- **cov2d's fence** gets the full read set, both closures (binding 2's closure-scan test, generalised), the 44 NuE-grep
  hits verbatim, and each reader's route.

## 4b. Reused pscratch inputs: in-job sha checks and the purge-age check (the director's condition (b), 2026-12-04)

- **In-job sha check:** every reused dump, omnifile and raw sample is sha-checked inside its job against the EAVAIL139
  inventory (run-20261201) or its producer's record before use. A mismatch or a missing file is a refusal, never a
  fallback.
- **Purge age:** pscratch purges by last ACCESS (atime) after 8 weeks. The 12-01 inventory recorded mtime, not atime.
  The oldest mtimes are: A9 raw samples 68-188 days; the 3D/4D omnifiles 183/188 days; s5p gen5d 68 days; MP-1 45 days;
  5B 35 days; RE-1 out 42 days; s1_assembly 40 days. All still existed on 12-01, so their atime is newer than their
  mtime, but **our own O_NOATIME reads never refresh atime**, so a file read only that way ages toward the purge.
- **The check:** a stat-only atime listing (`stat -c '%X %n'`, which does not move atime) of every reused input,
  riding the next acked connect, compared with the 56-day window. Anything within 7 days of it is staged first (an
  O_EXCL sha-checked copy into the job namespace) before its consumer is bound. Protected paths are not in this
  listing: they are never reused, only copied by route (A) in-job.

## 5. Waves (CP2: wave 1 fetched by 2026-12-08 18:00Z)

- **Wave 1** (no dependency on A4 or order 3): P (MP-1, 5B, RE-1); 2a S1 pilot; 2c/2c′; 2e MP-1 unfolds (after P);
  2f 5B job A (after P); order 3 on login.
- **Wave 2:** 2b (after 2a admitted); 2j (after 2c); 2g (login, after 2e, 2f); 2d (after binding 2); 2i, 2k (after 3).
- **Wave 3:** 2h (after 2g).

## 6. Controls carried from the declaration

C-ZERO-SEED (2b's seed job), C-FLUXW (order 4, S1 assembly), C-PHI (order 4), C-EXACT (P's inputs: each patched set's
multiset contained in the CV population; binding 2's tool generalised), C-SIZE unfolded (O5, 2c′, local after fetch).

## 7. OPEN for r1

The per-step launcher diffs (from the codex inventory read, verified); the P job's config; each U job's config and
caps; Fᵤ and cov_ptpl pins; the 5B and RE-1 dumper identification; the order-3 build commands (fluxfix-2/-3 recipe minus
`phi-t`); prices per wave from the historical ledgers; the fence request.
