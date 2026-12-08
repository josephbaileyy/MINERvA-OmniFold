# AMENDMENT A2: 2,000 statistical replicas at each held-out tune (DRAFT rev 4.2, 2026-12-08)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 that lifting `ll5d_b`'s replica
limit is a change to a bound writer, owned by this lane and declared as an amendment. For the director's binding.
**DRAFT: nothing has run.** Rev 1 (486828f0) was read by codex-school2 (gpt-6.2-sol): REVISE, with 1 BLOCKER, 6 MAJOR
and 2 MINOR findings. Rev 2 (1957f6b2) was read by agy (gemini-4-hydrogen-high): REVISE, with 4 MAJOR and 2 MINOR
findings. Rev 3 (07ee8d7f) was read by agy: REVISE, with 2 MAJOR and 3 MINOR findings. Rev 4 makes every fix (§8).

**Terms.**
- **LL5D:** the bound held-out coverage study of the 16-cell result (`LL5D-DECLARATION.md`). `ll5d_b.py` is its
  writer; its "bound readout" is the declared grading of its saved products. Its **null roles** are the unfolds that
  rebuild the covariance at a tune: a central unfold, a seed-45 control, 175 universe blocks and the stat replicas.
- **V2-F2D:** the five-observable lane's declared closure and coverage test on finer binnings, which needs these
  replicas. **ibu-chi** is the lane that writes the measurement and the ensemble interface.
- **Set A:** the statistical-replica recipe of the reported result (`s1_assemble.py:11-12`, `:54`, `:316-321`): resampled data, simulation
  and background template, jittered coordinates, and a refitted refinement.
- **C_T:** the covariance rebuilt at tune T; C_stat(T) is its statistical block.
- **Configuration (e):** the estimator's recorded setting, used by every unfold here.
- **Refinement:** the classifier fit that turns the signed background-subtracted event weights into non-negative ones
  before each unfold. It is refitted for every replica.
- **`items` and `remade`:** the `ll5d_b` functions that list the roster and rebuild C_T from saved products.
- **GO:** the director's written go-ahead for a job. **rc-129:** an LL5D bulk lane that crashed with exit code 129 and
  was rerun. **Packing:** how many unfolds run at once on one node.
- **The fine-grid axes:** muon transverse momentum pT (14 bins), muon longitudinal momentum p∥ (16), available
  energy E_avail (7), three-momentum transfer q3 (7) and hadronic invariant mass W (6).
- **Pins:** the recorded sha256s of the inputs, checked by the writer before an unfold. The **flux table** is one
  such input, passed as `--flux-table`, whose sha256 the writer checks and records (`ll5d_b.py:318`, `:698-700`).
  **`tdw_ref`** is the reference array of truth-level weights, from the `GEANT_Neutron_0` bank, against which the
  writer checks the six GEANT banks (`ll5d.py:91`, `:255-278`).
- **Union grid:** the fine grid with its pT axis split at both this analysis's and MINERvA's published edges: 17 pT
  bins (the union of `s5p_stage1_inspect.py:38-44`'s 14-bin edges and the published edges of
  `docs/orchestration/state/ibu-chi2-20261123/edges/README.md:8-10`) × 16 × 7 × 7 × 6 = 79,968 bins. The fine grid has
  14 × 16 × 7 × 7 × 6 = 65,856.
- **C-F bound:** in this text, the interface's union conservation check, ENSEMBLE-DECLARATION revision 4 §5's
  C-UNION (a): each fine bin's union daughters, times their volumes, sum to the fine bin's value times its volume, to
  1e-12 relative, for every product (the side file is float64). ENSEMBLE §5 is the binding text.
- **Held-out tune:** G18_10a_02_11b (G18) or AR23_20i_00_000 (AR23), two GENIE v3 tunes held out of the analysis.
  `ll5d_b` unfolds pseudo-data made at each of them.
- **Statistical replica:** one unfold of a resampled copy of the pseudo-data and simulation. The spread of the
  replicas gives the statistical covariance C_stat. "Id b" is the replica's number.
- **`xsec_flat`:** the unfolded cross section on the 65,856-bin fine grid, the main array of every product file.
- **argv:** the command-line arguments of one `ll5d_b.py unfold` call.
- **Branch 50 and branch N:** the V2-F2D declaration's two forms of the tune covariance C_T. Branch 50 uses ids 1 to 50
  and branch N uses ids 1 to 2,000 (`v2-fine2d-closure-20261207/DECLARATION.md` §4.3, on branch
  `lane/v2-fine2d-closure-declaration-20261207` at `2808da74`, PR #1827).
- The two `ll5d.STAT_SEED` values are named by their constant (`ll5d.py:80-82`). This lane does not write those
  seven-digit integers out, so that a text search for them finds only code and records (its seed census).
  They enter only a two-word entropy (step 2 of §3), which no single-integer stream here shares.

**Under:**
- [`LL5D-DECLARATION.md`](LL5D-DECLARATION.md) §4, whose stat row reads "replicas b = 1–50 by
  `s5n_pseudo.bootstrap_replica`, the refinement refit per replica, sample covariance with ddof 1" (`:297`).
- [`DECISION-20261207b-joseph-one-measurement-per-event-ensemble.md`](../../../DECISION-20261207b-joseph-one-measurement-per-event-ensemble.md),
  items 2 to 4: 2,000 statistical replicas, and the same number of replicas at each held-out tune.
- ibu-chi's ENSEMBLE-DECLARATION.md §3 and §5, the ensemble wrapper interface. **It is not yet on a pushed branch.
  This amendment binds only after that declaration is bound, and its binding names that file's sha256.** §2 restates
  the three conditions this amendment needs from it.

**MEASURES:** nothing.

**CANNOT AUTHORIZE:**
- any job. The replicas are made by the `ll5d_b` ensemble wrapper, under its own package, binding and GO;
- any change to a byte of `ll5d_b.py`, `ll5d.py`, `fd_1b_mc.py` or `s1_assemble.py`;
- any change to LL5D's bound readout, which keeps its 50 replicas and its directory.

**CITABLE FOR:** the replica ids, their seeds, the arguments, and the one mechanism by which `ll5d_b` may make ids
above 50.

## 1. The limit

- `nd-unfolding/ll5d_b.py:63` sets `STAT_REPLICAS = mc.STAT_REPLICAS`, set A's ids 1 to 50.
- The chain is `fd_1b_mc.py:69`, `STAT_REPLICAS = sa.STAT_REPLICAS`, and `s1_assemble.py:54`,
  `STAT_REPLICAS = tuple(range(1, 51))`.
- `ll5d_b.run_item` refuses any other id: "stat replica {b} is not one of set A's" (`ll5d_b.py:253-256`).
- The same constant sets the roster (`items`, `:94`) and the stat block of `remade` (`:441`).

## 2. The mechanism: no bound file changes

**The override.**
- The `ll5d_b` ensemble wrapper sets the module attribute `ll5d_b.STAT_REPLICAS = tuple(range(1, 2001))` before it
  calls the writer's `main()`. It does so only for an `unfold` call whose role is `stat` and whose truth is `g18` or
  `ar23`.
- `run_item` reads the module-level name when it is called, so the check at `:255` then admits ids 1 to 2,000.
- **Each such call runs in a fresh Python process,** and the wrapper restores the original value in a `finally`
  block, on success and on failure. So the override cannot leak into another call.
- The `unfold` entry point calls neither `items` nor `remade`. `fd_1b_mc.STAT_REPLICAS` and
  `s1_assemble.STAT_REPLICAS` are not changed.

**The arguments.**
- The archived stat commands are in the LL5D lane logs: for example G18's ids 1 to 13 in one call
  (`fd/receipts-ll5d/bulk/node/lanes/node02-lane0.time.extract.txt:28`) and AR23's id 1 in another
  (`fd/receipts-ll5d/pilot-r2/lanes/lane0.time:88`). Both write to LL5D's own output directory.
- The wrapper takes the argv of the archived call that made id 1 at the same tune. **It replaces exactly three
  arguments:**
  - `--items`: the ids of this call;
  - `--out`: a new, empty directory for this call alone. The wrapper refuses if it exists. Products that pass §4 are
    then moved into the ensemble's directory, which must not already hold that name;
  - `--manifest`: the path of the wrapper's own deploy copy of the manifest file. The archived path was under a
    deploy directory marked for removal (`fd/receipts-ll5d/bulk/README.md:111`). `--expect-manifest-sha256` is
    unchanged, and the writer checks the copy against it (`ll5d.py:259`).
  - It refuses if any other argument would differ.
- **Under `LL5D-AMENDMENT-A3-NEWPINS.md` (staged inputs under new pins), where A3 is bound, A3 §1 supersedes this
  argument rule in three places:**
  - the reference argv is the same tune's id-1 stat argv **as rerun under A3**, taken only after that rerun passes
    the reproduction of §4;
  - the wrapper then replaces only `--items` and `--out`. `--manifest` and `--expect-manifest-sha256` take A3's new
    values, so the "digest unchanged" clause above no longer applies;
  - §4's reproduction of ids 1 to 50 also accepts A3's one changed meta field, `pins_sha256` (A3 §6), and no other.
  The scoped override, the fresh output directory per call and the refusal of any other difference stay as written.
- **Why `--out` must be new for each call.** `run_unfold` skips an item whose product already exists, before it
  calls `run_item`, and exits 0 (`ll5d_b.py:308-311`). A rerun into LL5D's directory would compare the saved files
  with themselves, and a retry into a used directory would skip silently. And `products_digest` hashes every stat
  file in the directory, whatever the limit (`:468-478`). LL5D's null step writes that digest (`:502`) and its
  readout checks it (`:660`). New ids there would change it.
- **LL5D's saved files are read-only comparison inputs.** They are never in, or copied into, the output directory.

**Why not edit `ll5d_b.py`.** Every product's meta records `code_sha256`: the sha256 of a fixed list of source files,
`ll5d_b.py` and seven modules it imports, plus the nine files of `ll5d.code_digests()` (`ll5d_b.py:333-340`,
`ll5d.py:549-555`). An edit would change that field in every product the edited writer makes. So no rerun could equal
its saved product.

**What this needs from ENSEMBLE-DECLARATION** (restated so that this text can be checked on its own):
1. the wrapper runs the writer's `main()` unchanged, with the recorded argv apart from the replacements above (three,
   or two under A3);
2. the side file `<product-stem>.union.npz` holds `union_xsec`, float64 of shape (17, 16, 7, 7, 6), and ENSEMBLE §3.3's
   meta: `product_identity_sha256` (the link to the product, C-LINK) and the wrapper's own code sha256, with the raw
   product sha256 in the run record `run.json`;
3. a failed control writes STOP.json and no side file.

## 3. The replicas and their seeds

The construction is unchanged. For tune T and id b, the writer does these steps in order (`ll5d_b.py:253-260`;
`fd_1b_mc.py:340-349`):
1. **Jitter.** Every coordinate array of the simulation, of the background template, and the `measured` array (not
   used in this path) is copied in float64 and
   moved by a uniform amount within half of its local float32 spacing. A value on a grid edge of its axis is not
   moved. The generator is `numpy.random.default_rng(fd_1b_mc.JITTER_OFFSET + b)`, that is seed 100 + b, restarted
   for each coordinate array (`s5p_numerics.py:79-87`; `s5e_trace.py:351-368`).
2. **Pseudo-data.** One Poisson realization of T's expected signal and background counts, from
   `numpy.random.default_rng([ll5d.STAT_SEED[T], fd_1b_toys.PSEUDO_SALT])`. It is the same for every id at that tune
   (`fd_1b_toys.py:74`, `:276-294`). The analysis-window cut is applied to the jittered coordinates.
3. **Bootstrap** (`s5n_pseudo.bootstrap_replica`, `s5n_pseudo.py:207-219`): Poisson counts on the observed rows from
   `default_rng(b)`, Poisson(1) weights on the simulation rows from `default_rng(b + 10,000,000)`, and on the
   background-template rows from `default_rng(b + 20,000,000)`.
4. **The background refinement is fitted again** on that replica, then the float64 unfold runs
   (`fd_1b_mc._unfold_one64`).

| ids | how many per tune | what they are |
|---|---:|---|
| 1-50 | 50 | LL5D's saved stat products, rerun with the null roles. The rerun must reproduce them (§4) |
| 51-2,000 | 1,950 | new. No saved product exists. Their controls are in §4 |

- So the 2 × 2,000 replicas are 2 × 50 reruns, counted once with the null roles, and 2 × 1,950 new unfolds.
- Branch N uses ids 1 to 2,000 whole. Branch 50 uses ids 1 to 50. The two share those 50 products.
- Each product is `ll5d_<truth>_stat_<b>.npz` (`ll5d_b.product_name`). Its meta records `stat_seed`, `bootstrap_seed` =
  b and `jitter_seed` = 100 + b, as the writer already does (`:260`).

**Integer seeds that coincide.** Every stream above is `default_rng` of an integer or of a fixed pair.
- **Within one tune: 1,900 pairs.** The jitter seed of id b, 100 + b, equals the observed-row bootstrap seed of id
  b + 100. With ids up to 2,000 that pairs old jitter ids 1-50 with bootstrap ids 101-150, and new jitter ids
  51-1,900 with bootstrap ids 151-2,000. With ids up to 50 it never happened.
- **Across the two tunes.** Id b uses the same jitter seed and the same three bootstrap seeds at G18 and at AR23.
  Only the Poisson realization of step 2 differs, through `ll5d.STAT_SEED[T]`. This was already so for ids 1-50.
- **The data.** If ibu-chi's writer uses the same scheme, as like for like requires, each data replica b shares
  those four seeds with replica b at each tune.
- **Across tunes and ids.** The jitter of id b at one tune and the observed-row bootstrap of id b + 100 at the other
  also share an integer. They enter different covariances.
- **Other studies.** Other workflows in the repository use some of the same integers: RE-2's three bootstrap streams at ids 1-300
  (`FD-GENCMP-XCOV-SCOPING.md:90`), the XCOV study's three bootstrap streams at ids 1-100 and its jitter seeds 101-200 (`nd-unfolding/fd_xcov.py:16-19`,
  `:56`, `fd_xcov_steps.py:386`), the coverage-toy example's seeds 1001 and 10,001,001 (`coverage_toy_nd.py:11`,
  `:35`), and the C_PL,5D period bootstraps of PA (1001-1010) and PB (2001-2010) (`fd_ct_periods.py:59`). PC's
  (3001-3010) coincide with none of A2's. None of their outputs
  enters any statistic with these replicas.
- **Which pairs meet in a statistic.** In V2-F2D, C_stat(T) is the sample covariance of one tune's replicas, so only
  the within-tune pairs enter one statistic. The two tunes' covariances, and the data band, enter separate families.
- **The streams are not the same variates.** Jitter draws uniforms per coordinate; the bootstrap draws Poisson counts
  per row. Two generators started at the same integer give the same bit stream, but not the same event-level values.
  The induced correlation between two replicas is not known. Jitter can change a classifier's inputs and break ties
  even when no event changes analysis bin (`s5e_trace.py:424-442`; `s5c_unfold.py:119-139`). This amendment makes no
  measurement of it.
- **A bound on its effect on C_stat (arithmetic).** Let ρ be the correlation between replicas b and b + 100 in some
  bin pair. For a sample covariance (ddof 1) of N replicas with P such pairs, the expected value of each element
  changes by at most 2P / (N (N − 1)) times the product of the two standard deviations. With P = 1,900 and
  N = 2,000 that is 3,800 / 3,998,000 = 9.505 × 10⁻⁴, for any ρ. This holds for replicas that are identically
  distributed given the tune's one Poisson realization. It bounds the mean of C_stat only, not its full
  distribution.

## 4. Controls

The wrapper runs the per-product controls before it marks a product done, and the roster control before it marks
the ensemble complete. A failure writes STOP.json and no side file.

**Per product:**
- **The exit.** A nonzero exit other than `ll5d.ATIME_RC` (8, `ll5d.py:103`) is a STOP. On exit 8 the products are
  checked as usual, and the `atime-*.json` file the writer leaves (`ll5d_b.py:324-329`) is kept and reported to the
  director.
- **The product:** the file name, role `stat`, truth, and item equal to `str(b)` (the file name uses the literal item
  and the check uses `int(item)`, `ll5d_b.py:86`, `:254`); `xsec_flat` is float64 of shape (65,856,) and finite.
- **The meta:** `stat_seed` = `ll5d.STAT_SEED[T]`, `bootstrap_seed` = b and `jitter_seed` = 100 + b. Every other key
  equals the id-1 rerun's, except `item`, the per-run fields of the next paragraph, and the refinement's
  data-dependent fields: every key of `s5n_pseudo.refinement_evidence` apart from `ran` and `classifier_params`
  (`s5n_pseudo.py:293-302`), and `n_observed_rows` and `n_template_rows` (`s5e_trace.py:434`). So `schema`,
  `config`, `iters`, `estimator_seed`, `threads`, `numpy_version`, the input, background, pins, flux-table and
  `tdw_ref` sha256s, `code_sha256`, `estimator_params`, `refinement.ran` and `refinement.classifier_params` are all
  compared.
- **The id-1 rerun is the reference only after it passes the reproduction below.** Until then no id above 50 is
  marked done.
- **The side file:** `union_xsec` present, float64, shape (17, 16, 7, 7, 6) and finite; its meta's
  `product_identity_sha256` equals this product's, recomputed from the product as read back (C-LINK), and it names
  the wrapper's code sha256; the member's `run.json` names the product's raw sha256; and the C-F bound holds, with
  exact zeros under a zero fine bin.

**Ids 1 to 50: reproduction, member by member,** as LL5D's rc-129 rerun comparator did
(`fd/receipts-ll5d/bulk/rerun129/package/compare_rerun.py:6-25`, `:37`):
- the zip member sets are equal;
- each numeric member has equal name, dtype, shape and bytes;
- the meta, parsed as JSON, is equal on every key except the per-run fields of the one list, which the inputs
  revision's pre-pilot pin manifest binds (the director's ruling of 2026-12-08). That list carries ENSEMBLE §5's six
  per-run fields, a superset of the four LL5D's rc-129 rerun allowed (`slurm_job`, `seconds_unfold`, `peak_rss_kib`
  and `refinement.seconds`). `code_sha256`, `threads` and `numpy_version` are compared. Under A3, `pins_sha256` may
  also differ, only as A3 §6 allows.

**The roster:** exactly ids 1 to 2,000 per tune, each once, and no other stat file in the output directory.

**The override is scoped.** Tests of the wrapper's actual entry point, with a stub unfold:
- ids 51 and 2,000 pass the check at `ll5d_b.py:255` and reach the stub unfold at both tunes; id 2,001 is refused at
  `:255`;
- a non-stat role, and a stat call at the data truth (which the writer refuses at `:301-302`), leave
  `ll5d_b.STAT_REPLICAS` at ids 1 to 50 before and after;
- after an eligible call that succeeds, and after one that fails inside `run_item`, the attribute is back at ids 1
  to 50.

**A pilot** of ids 51 and 2,000 at both tunes runs before production.
- The wrapper wraps `fd_1b_mc._unfold_one64` read-only, as the interface wraps the estimator, and records for each
  pilot item the sha256 of the arrays it receives after step 3: `obs`, `obs_counts`, `w_truth`, `w_reco`, `tmpl_w`,
  `MCgen`, `MCreco` and `tmpl`. So the jitter of every coordinate array the unfold uses is covered.
- An independent script rebuilds those arrays from the steps of §3 with `numpy.random.default_rng` called directly at
  the declared seeds, and must match them.
- An independent event-level histogram of the union daughters, from the replica's own unfolded per-event weights at
  their truth coordinates, must equal the side file's `union_xsec` bin by bin, to 1e-12 relative (ENSEMBLE §5's
  C-UNION (b) bound). This is the check the per-product C-F sum
  cannot make, since it cannot see weight moved between two daughters.

## 5. Cost

- **New unfolds:** 2 × 1,950 = 3,900.
- **A reference figure, not an estimate:** at the recorded 0.028559 GPU node-h per configuration (e) unfold
  (`state/gpu-timing-20261023/REPORT.md:70`), 3,900 unfolds are about 111 GPU node-h **(arithmetic)**. That record
  timed an unjittered float32 pseudo-data unfold.
- **The archived float64 stat unfolds** took a median of 635.4 s at G18 and 636.6 s at AR23, over 50 ids each
  (`seconds_unfold` in `fd/receipts-ll5d/bulk/node/lanes/*.out.txt` and `fd/receipts-ll5d/pilot-r2/lanes/*.out.txt`).
  How many ran at once on a node is not part of this count.
- **The production estimate** comes from the stat pilot, at the packing the wrapper's package intends.
- **Storage:** each saved fine-grid stat product is about 94 KB. The side file holds 79,968 float64 values (the
  union grid of the terms), 0.64 MB before compression. So the 3,900 take roughly 0.4 to 2.9 GB
  **(arithmetic; the side file's compression is not known)**. No per-event weights are stored for them.

## 6. Left to the director

1. Bind this amendment after ENSEMBLE-DECLARATION and before the `ll5d_b` wrapper's package, so the wrapper can cite
   it.
2. **The coinciding seeds of §3.** Two choices:
   - accept them. The bound of §3 limits their effect on the mean of C_stat to 9.505 × 10⁻⁴. I recommend this.
   - or ask ibu-chi and this lane for a disjoint jitter offset above id 50, in the data and the tunes together. The
     wrapper would then override `fd_1b_mc.JITTER_OFFSET` for ids above 50, and the meta's `jitter_seed` would record
     the new value. That needs a revision of this amendment and of ibu-chi's declaration.

## 7. The roles note

`LL5D-WRAPPER-ROLES-NOTE.md`, beside this file, gives the wrapper's author the roster per role, the seeds, the
same-seed references and where the argv is. It binds nothing.

## 8. Revisions

**In rev 4.2** (2026-12-08, the director's ruling on the per-run field list). The per-run fields of §4 are no longer
listed here: the inputs revision's pre-pilot pin manifest binds the one list, which carries ENSEMBLE §5's six. The
side file's link is ENSEMBLE revision 4 §3.3's `product_identity_sha256` (C-LINK), with the raw product sha256 in
`run.json`, and the C-F bound is C-UNION (a) at 1e-12 for every product. No other rule changes.

**In rev 4.1** (2026-12-08, the director's word that A3's supersession be stated in both documents). Rev 4 (09cca440)
was read by agy (gemini-4-hydrogen-high): ACCEPT WITH MINOR, and its minor findings were fixed at 01695d7f. Rev 4.1
adds only the A3 cross-references of §2 and §4 and the roles note's matching line. No rule of A2 changes where A3 is
not bound.

**In rev 4.** Rev 3 (07ee8d7f) was read by agy (gemini-4-hydrogen-high, 23:02:32Z to 23:08:22Z):
1. MAJOR, the roles note. It now gives the three replaced arguments and the per-call directory.
2. MAJOR, the meta exceptions. `item` is excepted, and the refinement's data-dependent keys are named, with
   `s5e_trace.py:434`.
3. MINOR, the seed inventory. PC is removed; XCOV's bootstrap ids 1-100 are added.
4. MINOR, citations. Set A's lines; the coverage-toy seeds; the pilot's histogram tolerance worded as a comparison.
5. MINOR, terms. The seed census is explained; refinement, `items`, `remade`, GO, rc-129, packing and the axes are
   defined; C-RERUN is defined in the note.

**After rev 4's read** (agy, ACCEPT WITH MINOR, `09cca440`): the flux table and `tdw_ref` are defined in the terms.

**In rev 3.** Rev 2 (1957f6b2) was read by agy (gemini-4-hydrogen-high, 2026-12-07T22:53:07Z to 22:59:16Z):
1. MAJOR, the per-product controls. Every meta key is compared with the id-1 rerun's apart from named per-run and
   data-dependent fields; dtype and the canonical item are checked; the id-1 rerun must reproduce first; the exit
   code 8 rule is stated; the side file and the C-F bound are per product (§4).
2. MAJOR, the arguments. `--manifest` is the third replaced argument, with its digest unchanged. Each call writes to
   its own new directory, and passing products are moved into the ensemble's (§2).
3. MAJOR, the links and citations. Main is merged, so the decision's link resolves. The C-F bound and the union
   grid's source are stated in the terms. `fd_1b_mc.py:340-349`, `coverage_toy_nd.py:11`, `:35` and `:502`/`:660`
   are corrected.
4. MAJOR, the pilot. The hook on `_unfold_one64` and the eight arrays are named. The override tests name the check
   line and cover a successful call.
5. MINOR, the seeds. The seed-census rule is stated as this lane's; the STAT_SEED stream is a two-word entropy. The
   `measured` array, the cross-tune pairs and the period bootstraps are listed. The bound is 9.505 × 10⁻⁴.
6. MINOR, the terms. LL5D, V2-F2D, set A, null roles, C_T, configuration (e), pins, the union grid and the C-F bound
   are defined.

**In rev 2.** Rev 1 (486828f0) was read by codex-school2 (gpt-6.2-sol). Each finding and its fix:
1. BLOCKER, the output directory. `--items` and `--out` are the only arguments replaced. The output directory is new
   and empty, and LL5D's files are read-only comparison inputs (§2).
2. MAJOR, "bitwise". The comparison is member by member, with four per-run fields fixed now and `code_sha256`
   compared. `code_digests` is described as a fixed list of files (§2, §4).
3. MAJOR, the seed account. The coinciding seeds are listed within a tune, across tunes, with the data and with
   other studies, with which pairs meet in a statistic (§3).
4. MAJOR, "negligible". The claim is removed. An arithmetic bound on the mean of C_stat replaces it. The other
   choice says how a disjoint offset would be set and recorded (§3, §6).
5. MAJOR, the controls. The pilot runs at both tunes and rebuilds the bootstrap and jitter independently. Per-product
   and roster controls are separated (§4).
6. MAJOR, the override's scope. One call per fresh process, restored in `finally`, tested at the entry point (§2,
   §4).
7. MAJOR, the cited texts. The V2-F2D declaration is cited at its branch and sha. The amendment binds after
   ENSEMBLE-DECLARATION and restates what it needs from it (§2).
8. MINOR, plain terms. The sampling order is in steps, and the terms are defined. Seeds stay named by constant.
9. MINOR, cost. 111 is a reference figure. The archived float64 unfold times are given, and the estimate comes from
   the pilot (§5).
