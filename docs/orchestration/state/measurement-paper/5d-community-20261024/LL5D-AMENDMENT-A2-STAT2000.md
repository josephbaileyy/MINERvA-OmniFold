# AMENDMENT A2: 2,000 statistical replicas at each held-out tune (DRAFT, 2026-12-07)

**By** the five-observable lane (tier3-design), at the director's ruling of 2026-12-07 that lifting `ll5d_b`'s replica
limit is a change to a bound writer, owned by this lane and declared as an amendment. For the director's binding.
**DRAFT: nothing has run.**

**Under:**
- [`LL5D-DECLARATION.md`](LL5D-DECLARATION.md) §4, whose stat row reads "replicas b = 1–50 by
  `s5n_pseudo.bootstrap_replica`, the refinement refit per replica, sample covariance with ddof 1" (`:297`).
- Joseph's decisions of 2026-12-07, relayed by the director at 21:06Z: 2,000 statistical replicas, and like-for-like
  replicas at each held-out tune.
- The V2-F2D declaration's branch N (`v2-fine2d-closure-20261207/DECLARATION.md`, §4.3), which needs 2,000 replicas at
  G18 and at AR23.
- ibu-chi's ensemble wrapper interface, v1 of 2026-12-07 (ENSEMBLE-DECLARATION.md §3 and §5).

**MEASURES:** nothing.

**CANNOT AUTHORIZE:**
- any job. The replicas are made by the `ll5d_b` ensemble wrapper, under its own package, binding and GO;
- any change to a byte of `ll5d_b.py`, `ll5d.py`, `fd_1b_mc.py` or `s1_assemble.py`;
- any change to LL5D's bound readout, which keeps its 50 replicas.

**CITABLE FOR:** the replica ids, their seeds, and the one mechanism by which `ll5d_b` may make ids above 50.

## 1. The limit

- `nd-unfolding/ll5d_b.py:63` sets `STAT_REPLICAS = mc.STAT_REPLICAS`, set A's ids 1 to 50.
- The chain is `fd_1b_mc.py:69`, `STAT_REPLICAS = sa.STAT_REPLICAS`, and `s1_assemble.py:54`,
  `STAT_REPLICAS = tuple(range(1, 51))`.
- `ll5d_b.run_item` refuses any other id: "stat replica {b} is not one of set A's" (`ll5d_b.py:253-256`).
- The same constant sets the roster (`items`, `:94`) and the stat block of `remade` (`:441`).

## 2. The mechanism: no bound file changes

- **The `ll5d_b` ensemble wrapper sets the module attribute `ll5d_b.STAT_REPLICAS = tuple(range(1, 2001))` in its own
  process, before it calls the writer's `main()`.** It does so only for a job whose role is `stat` and whose truth is
  `g18` or `ar23`.
- `run_item` reads the module-level name when it is called, so the check at `:255` then admits ids 1 to 2,000.
- The wrapper calls neither `items` nor `remade`, so the roster and LL5D's stat block are untouched.
- `fd_1b_mc.STAT_REPLICAS` and `s1_assemble.STAT_REPLICAS` are not changed.
- **Why not edit `ll5d_b.py`.** Every product's meta records the sha256 of `ll5d_b.py` and its imports
  (`code_digests`, `ll5d_b.py:333-340`). An edit would change that digest in every rerun, so no rerun's meta could
  equal its saved product's. The rerun control (ENSEMBLE-DECLARATION §5, C-RERUN) compares the meta apart from the
  per-run fields.
- The wrapper's own code sha256 is recorded in its side file's meta, as the interface requires.

## 3. The replicas and their seeds

The construction is unchanged. For truth T and id b (`ll5d_b.py:253-260`; `fd_1b_mc.py:340-349`):
- **One Poisson realization of T,** at `ll5d.STAT_SEED[T]`, shared by every id.
- **The jitter** of every coordinate at seed `fd_1b_mc.JITTER_OFFSET` + b = 100 + b (`s5p_numerics.jittered`).
- **The bootstrap** at `s5n_pseudo.bootstrap_replica(exp, b)`: the data stream at seed b, the MC stream at b + 10,000,000
  and the template stream at b + 20,000,000 (`s5n_pseudo.py:207-219`).
- The refinement refit, and `fd_1b_mc._unfold_one64`.
- **The ids are b = 1 to 2,000 at each tune.** Ids 1 to 50 are LL5D's own replicas.

| ids | how many per tune | what they are |
|---|---:|---|
| 1-50 | 50 | LL5D's saved stat products, rerun with the null roles. Their rerun must reproduce the saved files bitwise (C-RERUN) |
| 51-2,000 | 1,950 | new. No saved product exists. Their controls are in §4 |

- So the 2 × 2,000 replicas are 2 × 50 reruns, counted once with the null roles, and 2 × 1,950 new unfolds.
- **Branch N uses ids 1 to 2,000 whole.** Branch 50 uses ids 1 to 50. The two sets share those 50 products.
- Each product is `ll5d_<truth>_stat_<b>.npz` (`ll5d_b.product_name`). Its meta records `stat_seed`, `bootstrap_seed` =
  b and `jitter_seed` = 100 + b, as the writer already does (`:260`).
- **Arguments for the new ids.** No task table row exists for ids above 50. The wrapper takes the argv of the same
  tune's id-1 stat task, with only the item changed. It refuses if any other argument differs.

**One property of the seeds, stated now.** For b ≥ 1, the jitter seed 100 + b equals the data-stream bootstrap seed
of id b + 100. With ids up to 2,000 that happens for 1,900 pairs; with ids up to 50 it never happened.
- Both streams are `numpy.random.default_rng` at the same integer. So the jitter of id b and the observed-event
  Poisson draw of id b + 100 come from the same bit stream.
- The jitter moves each coordinate uniformly within ±½ of its float32 ulp, and leaves a value on a grid edge unmoved
  (`s5e_trace.py:351-363`). It changes an event's bin only when the value lies within half an ulp of an edge without
  being equal to it **(inference)**. So the induced correlation between the two replicas should be negligible. This amendment
  makes no measurement of it.
- **Like for like.** The data's 2,000 replicas (ibu-chi's writer) must use the same scheme, so that the data and the
  tunes share this property. If ibu-chi's declaration moves the jitter to a disjoint offset, this amendment must
  follow before it binds.

## 4. Controls for the new ids

The wrapper runs these before it marks a product done. A failure writes STOP.json and no side file.
- **The count and the names:** exactly ids 1 to 2,000 per tune, each once.
- **The meta:** `stat_seed` = `ll5d.STAT_SEED[T]`, `bootstrap_seed` = b, `jitter_seed` = 100 + b, the truth, and the
  code digests equal to those of the id-1 rerun.
- **The override is scoped.** A test runs the wrapper's setup for a non-stat role and for the data truth, and shows
  that `ll5d_b.STAT_REPLICAS` is still ids 1 to 50 there.
- **Ids 1 to 50** pass C-RERUN against LL5D's saved files.
- **A pilot** of ids 51 and 2,000 at one tune runs before production. It checks that the products are finite, that
  `xsec_flat` differs from id 1's, and that the event-level union histogram check of the interface passes.

## 5. Cost

- **New unfolds:** 2 × 1,950 = 3,900.
- At the recorded 0.028559 GPU node-h per configuration (e) unfold (`state/gpu-timing-20261023/REPORT.md:70`), that
  is about 111 GPU node-h **(arithmetic)**. Set A's replicas use the float64 path `_unfold_one64`, which that record did
  not time. So the true cost may differ.
- **Storage:** each product is a compressed npz (`s5n_pseudo.py:350`). The saved fine-grid stat products are about
  94 KB each. The side file holds 79,968 float64 values, 0.64 MB before compression. So the 3,900 take roughly 0.4 to
  2.9 GB **(arithmetic; the side file's compression is not known)**. No per-event weights are stored for them.
- **This amendment:** under a lane-hour to draft. Its read and binding are separate.

## 6. Left to the director

1. Bind this amendment before the `ll5d_b` wrapper's package, so the wrapper can cite it.
2. The seed overlap of §3: accept it, as I recommend, or ask ibu-chi and this lane for a disjoint jitter offset above
   id 50 in both the data and the tunes.
