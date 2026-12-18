# F0 rows 1–6: scope (eav139, 2026-12-13)

Owner: eav139. The rows moved from ibu-chi to this lane on 2026-12-12 (director). ibu-chi comments as the generic
package's author. Line references to the declaration (`../ENSEMBLE-DECLARATION.md`, "D") are at origin/main
`2f2b24be`.

## Decided

| ruling | by, when | what |
|---|---|---|
| (a) | director, 2026-12-12 ~22:26Z | F0 is built as a **DEF 135 reproduction class**: every member passes C-BIND against its f0b reference, as the seeds135 and universes135 precedent did. DEF 139 is recorded as WAITING (table below). |
| (b) | director, 2026-12-12 | The director routes allocation. The basis below is cited as given. A GPU-node route is priced by the CPU-vs-GPU smoke pair, with no new code path. |
| (c) | director, 2026-12-12 | **Rows 1–4 first** (222 members). Rows 5–6 wait for the route or allocation. **No F0 submit without a director GO that cites the CPU and GPU balances read at that time.** m3246 and m3246_g are shared, so the reserve check stays in the connect. |
| (d) | director, 2026-12-12 | Delete check CLEAR. 0 F0 input paths fall under a deleted or INCOMPLETE root of `origin/ops/pscratch-delete-20261212` `1123db85` `delete-receipts/run-20261212T160424Z/delete/delete-receipt.tsv`. The 9 rows 4–6 rho paths are in gen5d and gen5d_fluxfix. A post-fetch gate stays (below). |
| (e) | director, 2026-12-12 / 13 | Stage package PR:head 13T10:00Z. Gates PR:head 13T23:00Z. END depends on the allocation AND Joseph's cert renewal. |
| stage | cov2d plan, director ruling (1), 2026-12-12 / 13 | A **separate root** `/pscratch/sd/j/josephrb/eav139-f0-stage-20261213` (date from `date -u`). The bank comes from cov2d's CFS set-3 copy on dtn01. The 24 bank_detector files and of_inputs_5d + bkg_dump are streamed by hsi on login from B′ and shared_inputs.tar. It runs in one window under one GO, FAMILIES `-`. The root is registered with an owner and a retention date. See `stage/README.md`. |
| GPU route | director, 2026-12-12 ~22:40Z | Measured 0.0323 GPU node-h/member (pilot-c re-smoke 2, `62944610`/`62944612`, m5) was accepted. Bit-identity is NOT established. The deciding test is the wrapper's rerun-check (C-BIND) of a GPU-node product against f0b, with the original's argv and threads, PLUS a CPU-node smoke of the same member through the same rerun-check, ≤ 0.25 GPU node-h. GPU fail + CPU pass: the GPU route is OUT. Both fail: the director first. If the GPU product is bit-identical, rows 1–4 also run on GPU nodes. |
| stage terms | cov2d rulings, 2026-12-13 | R1: the carried link + inode check + unlink, then 0444, satisfies term 2's "rename"; the interruption residual (a 0600 final, no PASS receipt, a refusing rerun) fails closed and is NOTED. Downstream credits a staged file only at 0444 with its pinned sha256 under a PASS RECEIPT.json. R2: term 5 is amended to a → b1 → c → b2. |
| f0b in the stage | director yes, cov2d roster amendment, 2026-12-13 | The 222 rows 1–4 references ride the stage window as its third tape group (term 2 roster 24/2 → 24/2/222), on cov2d's four conditions (sha256 pins from SHA256SUMS.f0b, f0b.tar's path and size in the table, none protected, bytes and time stated) and only if the stage PR:head holds 13T10:00Z. |
| cert gate | director ruling (Option A), 2026-12-13 | The launcher keeps its `ssh-keygen -L` validity check: unpiped so its rc gates, only the valid-until seconds reach the OUT, run only inside a GO'd connect. |
| producers (two in row 4) | director, DIR-RULING-F0R4-TWO-PRODUCERS-1217 (2026-12-18) | The postfetch OUT (`postfetch-run-20261217/`, 3885fd68) showed row 4's 80 references carry two `s5p_nullexp.py` versions. The 16 s3r F4 half members (seeds 970000–970003 at the genie_cv, genie_mec, gibuu_cv and MnvTune nulls) carry ac929ea7, which is `nd-unfolding/s5p_nullexp.py` at `66cf3129a10742c633842ca5c5ef0840a3039562`. Their task lines are `s3r-f4-tasks.tsv` at 66cf3129a and `s3r-f4b-tasks.tsv` at 4e4b4f56b, admissions 58944840 and 58945613, and their D receipts `stage3/f4/D-*.json` at 4d30c8ebe match `f0-references.tsv` 16/16. The other 64 (`s3v-f4-tasks.tsv` at 8bd01f5a6) carry 4cfed582, the file at `8bd01f5a6329f401f5b5229cfc72c2ceb1a5eaa8`. **Every one ran `--no-nuisance`.** Under it, `d=None` in both versions, so the round-2 H1 code (the all-band draw: `draw()`, `source_factors()`, `ModelCache`) never runs, and the outputs differ only in the meta keys `detector_bands` and `model_bands` (the director's reading of 66cf3129a..8bd01f5a6). So row 4 is two producer groups: `f0r4-1` (the 16, declared by name in `resolve_producers.SPLITS`) and `f0r4-2` (the 64). Each is held to the whole-record rule, so two records inside one group still refuse. The table's `producer_commit` is keyed by group, and each member carries its `pkey`. |
| producer lineage (row 3) | director, DIR-RULING-F0-RESOLVER-LINEAGE-1217 (2026-12-18) | Row 3's record (`pvl_lib.py` 2be72153 and 10 more files) holds on no first-parent commit of main. It holds on PR #316's branch, `06436fb328b5987f79b68470bf018e9297d6ed9b`..`a5286bbeeafe42520a87081d3bacf1ebe7e66ae3` (9 commits), which reached main through the merge `a84dde9495371d514fa14b3bf1f12445afd42a2f`; main's first parent took `pvl_lib.py` only at that merge, already at f8a7d2c2. The resolver's ancestor fallback runs ONLY when no first-parent commit holds the record. The producer is the earliest ancestor that verifies whole, here `06436fb328b5987f79b68470bf018e9297d6ed9b`, recorded `lineage: second-parent` with its merge (found by `git merge-base`). Disjoint verifying intervals, or a producer off one branch line, STOP. |
| CPU leg on a GPU node | director, DIR-RULING-F0-CPU-LEG-POOL-1217 (2026-12-18) | The 12-15 ruling (the CPU-code leg runs on a GPU node, only if the GPU leg fails) governs. Every F0 sbatch line is `-C gpu -A m3246_g`, both smoke legs included. packsmoke, PARAMS and production are gpu only (Joseph 12-15: "gpu or delta only"). No F0 line charges m3246 CPU. |

## Members (D:218-222; the RETAINED manifest products define the roster, a task table gives argv only, D:240-243)

| row | study | members | references | argv | writer |
|---|---|---|---|---|---|
| 1 | s5e assessment | 120 | `SHA256SUMS.f0b:23-142` | `state/s5e/cand-assess-tasks.tsv:2-9,14-29` | `s5e_candidate` → `s5n_pseudo` (ens_s5n_pseudo) |
| 2 | Stage 0c GiBUU | 20 | `SHA256SUMS.f0b:1-20` | `5d-design-20261023/stage0/tasks-0c.tsv:5-9` | the same |
| 3 | PV closure and floor | 2 | `SHA256SUMS.f0b:21-22` | `pv-ladder/tasks.tsv:30-31` | `pvl_unfold` (ens_pvl_unfold, hooks 0/1) |
| 4 | A7 `f4` | 80 | `SHA256SUMS.f0b:8466-8545` (half-MC products only) | `s3r-f4*`, `s3v-f4` task tables | `s5p_nullexp` (ens_s5p_nullexp) |
| 5–6 | A7 calibration and power | 7,176 + 1,147 | `SHA256SUMS.f0b:143-7318`, `:7319-8465` | `state/s5p/prod/tables/{cal,pow}-*.tsv`, one seed per run | the same |

That is 8,545 in total, 222 of them in rows 1–4. All references are in HPSS `f0b.tar` (1,590,736,896 B). The 222
rows 1–4 references are staged by the stage package's tape step as its group f0b, to `ROOT/f0b/`
(`stage/tables/f0-references.tsv`; 40,866,012 B). Rows 5–6's references are fetched with their route.

## DEF 139: WAITING (none of the six rows has 139 inputs; D:173-174)

| row(s) | waits on | owner | condition to un-wait |
|---|---|---|---|
| 1–2 | the re-mapped truth-ratio binding (D:173: "ratios WAIT on a separate binding") | **LR, scope 13T12:00Z** (director's assignment). LR's scope landed as #2141 (`01b69e8f`, `scoping-f0-ratios/F0-RATIO139-SCOPE.md`) | the binding runs and its ratio products are committed and admitted |
| 3 | order 3 plus step 2k: the `pvl-ratio/1` JSONs at 139 | LR | order 3 and 2k products admitted |
| 4–6 | the rebuilt A9 hypothesis grids (D:174: "grids WAIT on O1, which is deferred") | O1, **DEFERRED** | rows 4–6 inherit O1's deferral; no date |

## Compute basis (cited as given; no new measurement here)

- **CPU.** A7 is 0.0250 node-h/member (`receipts/arith/arith-console.txt`: 207.899 for 8,323 products). Row 1 is
  about 2.26, recorded for the refined assessment `58891652`. Row 2 is 0.4525, recorded for its 20 (`60182677`).
  Row 3 has NO RECORD (2 members). Rows 1–4 come to about 5 node-h; all six to about 213.
- **GPU node.** 0.0323 GPU node-h/member, measured (pilot-c re-smoke 2, above). Rows 5–6 come to about 269–300 GPU
  node-h. Valid only if the smoke pair shows bit-identity.
- **Storage.** The stage root holds about 72 GB (`stage/tables/f0-stage-index.json` `bank_bytes`, plus 24 detector
  files, 2 inputs and the 222 references' 40,866,012 B).

## What reads what

`stage/tables/f0-read-set.tsv`: the 727 protected inputs are read ONLY from the stage root.
`stage/tables/f0-inplace.tsv`: the 33 other pscratch inputs are read in place. The code check shows none is under
any of the 36 (`stage/test_f0_stage.py` `test_no_protected_original_in_the_read_set`). Step c of the stage connect
records each one's purge age. The per-member indirect inputs (the half-B truths, each A7 member's `rho_npz`) are
checked after the f0b fetch and before any submit: each product's meta path must not point into a deploy dir or
under a deleted or INCOMPLETE root, matched by code against the `1123db85` receipt (gates PR:head).
