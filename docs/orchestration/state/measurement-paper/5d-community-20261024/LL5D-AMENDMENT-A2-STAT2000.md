# AMENDMENT A2: 2,000 statistical replicas at each held-out tune (DRAFT rev 2, 2026-12-07)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 that lifting `ll5d_b`'s replica
limit is a change to a bound writer, owned by this lane and declared as an amendment. For the director's binding.
**DRAFT: nothing has run.** Rev 1 (486828f0) was read by codex-school2 (gpt-6.2-sol): REVISE, with 1 BLOCKER, 6 MAJOR
and 2 MINOR findings. Rev 2 makes every fix (§8).

**Terms.**
- **Held-out tune:** G18_10a_02_11b (G18) or AR23_20i_00_000 (AR23), two GENIE v3 tunes held out of the analysis.
  `ll5d_b` unfolds pseudo-data made at each of them.
- **Statistical replica:** one unfold of a resampled copy of the pseudo-data and simulation. The spread of the
  replicas gives the statistical covariance C_stat. "Id b" is the replica's number.
- **`xsec_flat`:** the unfolded cross section on the 65,856-bin fine grid, the main array of every product file.
- **argv:** the command-line arguments of one `ll5d_b.py unfold` call.
- **Branch 50 and branch N:** the V2-F2D declaration's two forms of the tune covariance C_T. Branch 50 uses ids 1 to 50
  and branch N uses ids 1 to 2,000 (`v2-fine2d-closure-20261207/DECLARATION.md` §4.3, on branch
  `lane/v2-fine2d-closure-declaration-20261207` at `2808da74`, PR #1827).
- Seeds are named by their constants (`ll5d.STAT_SEED[T]` and so on), never written out, by this project's rule.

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
- The wrapper takes the argv of the archived call that made id 1 at the same tune. **It replaces exactly two
  arguments: `--items` (the ids of this call) and `--out` (a new, empty directory of the ensemble).** It refuses if
  any other argument would differ.
- **Why `--out` must change.** `run_unfold` skips an item whose product already exists, before it calls `run_item`
  (`ll5d_b.py:308-311`). A rerun into LL5D's directory would compare the saved files with themselves. And
  `products_digest` hashes every stat file in the directory, whatever the limit (`:468-478`), and the bound readout
  checks that digest (`:502`, `:660`). New ids there would change it.
- **LL5D's saved files are read-only comparison inputs.** They are never in, or copied into, the output directory.

**Why not edit `ll5d_b.py`.** Every product's meta records `code_sha256`: the sha256 of a fixed list of source files,
`ll5d_b.py` and seven modules it imports, plus the nine files of `ll5d.code_digests()` (`ll5d_b.py:333-340`,
`ll5d.py:549-555`). An edit would change that field in every product the edited writer makes. So no rerun could equal
its saved product.

**What this needs from ENSEMBLE-DECLARATION** (restated so that this text can be checked on its own):
1. the wrapper runs the writer's `main()` unchanged, with the recorded argv apart from the two replacements above;
2. the side file `<product-stem>.union.npz` holds `union_xsec` and a meta naming the product's sha256 and the
   wrapper's own code sha256;
3. a failed control writes STOP.json and no side file.

## 3. The replicas and their seeds

The construction is unchanged. For tune T and id b, the writer does these steps in order (`ll5d_b.py:253-260`;
`fd_1b_mc.py:338-347`):
1. **Jitter.** Every coordinate array of the simulation and of the background template is copied in float64 and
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
- **Other studies.** Other workflows in the repository use some of the same integers: RE-2's three bootstrap streams at ids 1-300
  (`FD-GENCMP-XCOV-SCOPING.md:90`), the XCOV study's jitter seeds 101-200 (`nd-unfolding/fd_xcov.py:56`,
  `fd_xcov_steps.py:386`), and the coverage-toy example's seeds (`coverage_toy_nd.py:11`). None of their outputs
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
  N = 2,000 that is 9.5 × 10⁻⁴, for any ρ. This bounds the mean of C_stat only, not its full distribution.

## 4. Controls

The wrapper runs the per-product controls before it marks a product done, and the roster control before it marks
the ensemble complete. A failure writes STOP.json and no side file.

**Per product:**
- the file name, role `stat`, truth and item equal the call's; `xsec_flat` has shape (65,856,) and is finite;
- the meta: `stat_seed` = `ll5d.STAT_SEED[T]`, `bootstrap_seed` = b, `jitter_seed` = 100 + b; the input, background,
  pins and flux-table sha256s equal those of the id-1 rerun; `code_sha256` equal to the id-1 rerun's;
- the side file's meta names this product's sha256.

**Ids 1 to 50: reproduction, member by member,** as LL5D's rc-129 rerun comparator did
(`fd/receipts-ll5d/bulk/rerun129/package/compare_rerun.py:6-25`, `:37`):
- the zip member sets are equal;
- each numeric member has equal name, dtype, shape and bytes;
- the meta, parsed as JSON, is equal on every key except four per-run fields fixed now: `slurm_job`,
  `seconds_unfold`, `peak_rss_kib` and `refinement.seconds`. `code_sha256`, `threads` and `numpy_version` are
  compared.

**The roster:** exactly ids 1 to 2,000 per tune, each once, and no other stat file in the output directory.

**The override is scoped.** Tests of the wrapper's actual entry point, with a stub unfold:
- ids 51 and 2,000 reach `run_item` at both tunes, and id 2,001 is refused;
- a non-stat role, and a call at the data truth, leave `ll5d_b.STAT_REPLICAS` at ids 1 to 50;
- after a call that fails inside `run_item`, the attribute is back at ids 1 to 50.

**A pilot** of ids 51 and 2,000 at both tunes runs before production.
- The wrapper records, for each pilot item, the sha256 of the replica's arrays after step 3: the observed rows and
  counts, and the simulation and template weights.
- An independent script rebuilds those arrays from the steps of §3 with `numpy.random.default_rng` called directly at
  the declared seeds, and must match them.
- The union histogram's event weights are the replica's own unfolded per-event weights at their truth coordinates.
  It is checked against `xsec_flat` at ENSEMBLE-DECLARATION §5's C-F bound for the product's dtype.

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
  union grid's 17 × 16 × 7 × 7 × 6 bins), 0.64 MB before compression. So the 3,900 take roughly 0.4 to 2.9 GB
  **(arithmetic; the side file's compression is not known)**. No per-event weights are stored for them.

## 6. Left to the director

1. Bind this amendment after ENSEMBLE-DECLARATION and before the `ll5d_b` wrapper's package, so the wrapper can cite
   it.
2. **The coinciding seeds of §3.** Two choices:
   - accept them. The bound of §3 limits their effect on the mean of C_stat to 9.5 × 10⁻⁴. I recommend this.
   - or ask ibu-chi and this lane for a disjoint jitter offset above id 50, in the data and the tunes together. The
     wrapper would then override `fd_1b_mc.JITTER_OFFSET` for ids above 50, and the meta's `jitter_seed` would record
     the new value. That needs a revision of this amendment and of ibu-chi's declaration.

## 7. The roles note

`LL5D-WRAPPER-ROLES-NOTE.md`, beside this file, gives the wrapper's author the roster per role, the seeds, the
same-seed references and where the argv is. It binds nothing.

## 8. Revisions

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
