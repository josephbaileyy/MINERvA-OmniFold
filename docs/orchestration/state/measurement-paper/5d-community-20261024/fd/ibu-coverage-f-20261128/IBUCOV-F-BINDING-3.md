# IBUCOV-F-BINDING-3: the re-stage package (CFS and $UNI via dtn01, the map re-path, run2)

This is the director's binding of 2026-12-02, written by tier3-design. Draft 2 was approved in substance, with the
rulings folded in. It supersedes BINDING-2 from the re-stage on (the
director, 2026-12-01). **The terms are BINDING-2's, with the changes below.** Every connect still needs its own cov2d
ack, on a fresh guard where the declaration requires one, and its own GO from the director.

## Why

BINDING-2's stage (M `ac6d6257`) STOPped on 2026-12-01 at 11:48Z. An O_RDONLY|O_NOATIME read of the protected CFS CV
from a login node moved its atime (`receipts/connects-20261201/stage-20261201T114703Z/`). cov2d's probes then settled
the read routes:
- rev 3: login × CFS is REPRO UNSAFE, and the director banned it;
- f82440e2: login and compute × pscratch are SAFE for this helper's stage;
- rev 4 (bac9e099, merged at main b0727136):
  - dtn × CFS: `dtn cfs ibucov_f_remote.stage /usr/bin/python3 3.9.25 2483679629B SAFE`, gpfs mount `/global/cfs`;
  - dtn × pscratch: `dtn pscratch ibucov_f_remote.stage /usr/bin/python3 3.9.25 4MiB SAFE`.
The director lifted dtn01 × CFS and dtn01 × pscratch for remote.py 697e3099 `stage` on those rows. A ROOT open of
`$UNI` in place is not O_NOATIME, so it is not covered.

## M

M = **`558d9543949906d7e0444f15b546be2e8dcef566`**, the merge of PR #1612 (code/ibucovf-restage-20261201, head
`37be97f3`). M is an ancestor of origin/main. The shas below are at M, computed with
`git show 558d9543:<path> | shasum -a 256`. The director, tier3-design and cov2d each verified them at M, and each
matches exactly one path.

## What is bound

**The helper that does the protected reads: unchanged bytes.**
- `ibucov_f_remote.py` `697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892`, byte-exact. This is the
  file rev 4 measured, a whole-file match, so no function-level proof is needed.

**New:**
- `ibucov_f_stage_guard.py` `b5533122a29cda8ef45ea36c6754d92bdf44852a27cc8144ebd9893f2ede90c8`;
- `ibucov_f_remap.py` `2f5ed13a487ec51c4bdb52ce07b6273290fe33c6c23f8bc2f726f6dda18984e9`;
- `test_ibucov_f_remap_re2.py` `2ca7616eb0ca01e169a5b27071da61934077085e10d83834f5cf029bed2abd1e` (evidence; not run on
  NERSC).

**Changed:**
- `ibucov_f_connect.sh` `26d25959fcba0bfab569429bb3448750cd289a39c4dde258b88f59c3736c24ba`
  (template `a0125da756b60e77438cf62531c953c5a706413d0be0eb684961dd46630ff115`);
- `ibucov_f_decide.py` `a080e7ac9dd796bc96044814d7888cf642e3a31c9ff236ce852df9064b58d833`;
- `ibucov_f_unit.py` `a2fbf9632dbd40f738ed787115abdc75b6a39feb1c9c272b90b17eb0c35564c2`;
- `ibucov_f_readout.py` `fa0317ec8705f239ca94c987f832f948cd67064c89323affd5770f011fd78433`;
- `config.json` `b0a70cc3c21325bc08121e5f6c5a55526471749e45a221ac15332c6554cc2e38`. The namespace is
  `/pscratch/sd/j/josephrb/ibucov-f-run2`; `staging.UNI` and `staging.map_uni` are the re-pathed map's full path;
  `code_sha256` pins the new unit;
- `make_config.py` `094f077560dd407cea6bf80454a9566f2f1d44e170d8b4859dcea71394c48f4b`;
- `gen_connect.py` `8b970d335917b2c10b63e5b5209f2e753bde3b082b219590bed50b37427b500d`;
- `IBUCOV-F-DECLARATION.md` `12da9485a8e4ce24958f058e61a663ea1328db9fec88c317c19d8da54af0ab36`. It was `151616f2…`;
  §15 amendment 6 is append-only (43 lines added, 0 removed) and supersedes §5, §8 row 3 and §11 where they conflict.
- `gpu-bulk/ibucovf_gpu_connect.sh` `52ffb10370aef948c6fffdde8a9eda261234eac658a3296920f685e3ff82380d` (template
  `5ac4ef13b5e26790c70eda1a24bba74b88113da6a69b62b3d8ffd3149a9e6232`). It re-pins the decide, remote and config shas
  above.

**Unchanged:**
- `ibucov_f_jobs.py` `0c921e3b…`;
- `ibucov_f_core.py` `f5534316…`;
- `gpu-bulk/ibucovf_gpu.py` `894f3e35…`;
- `gpu-bulk/make_gpu_driver.py` `a5ff1170…`;

## The reads (the cited rows)

- **On the login node (saul)**, citing f82440e2: FLUXU, MAP, the two realizations (all protected) and libRooUnfold.
  Each goes through `ibucov_f_stage_guard.py`, then remote.py 697e3099 `stage`.
- **On dtn01**, citing bac9e099 and b0727136:
  - the 10 lateral omnifiles, the CV (protected) and the MC, all on CFS: the `dtn cfs … gpfs` row;
  - `$UNI` (protected, 171,117,087,867 B): the `dtn pscratch … 4MiB` row. The director ruled that the read path does
    not depend on size and that the fixture's age was valid.
- **No other read routes.** No login × CFS read, no compute × CFS read, and no in-place open of `$UNI`. The units'
  readable set is the staging root alone.
- **The guard's evidence line.** Each stage call prints `GUARD host=<nodename> python=<version> remote_sha=<sha>` to
  stderr, into `stage-login.err` and `stage-dtn.err`. The criteria are exact:
  - dtn side: host matches `^dtn01(\.|$)` and `python=3.9.25`;
  - login side: host matches `^login[0-9]+(\.|$)` and `python=3.6.15`;
  - `remote_sha=697e309906203912e49533217cbae4503cba052b8d47af96b47a739eec784892`.
  **Anything else is a STOP** (the director; cov2d's ack condition). The connect does not parse the line at these
  bytes, so a reviewer checks it by hand from the committed receipt before the next step. The connect line stays
  `/usr/bin/python3`, so `python=` is the child's interpreter (cov2d's note 1).
- **The director's conditions on every protected read.** The atime is lstat'd before and after in the reading
  process, and any move refuses. Each copy is checked against its bound digest.
- **The incident trigger is the text, not the rc** (cov2d). The connect returns rc 6 for any failed staging, a
  dropped channel included. So the trigger is any `REFUSED: … atime moved` line in `stage-login.err` or
  `stage-dtn.err`. That line goes verbatim to cov2d and the director at once, and it suspends the lift. A plain rc 6
  without that line is a failed stage under the channel-drop residual, which means a named removal before any
  re-stage. The receipt keeps both `.err` files whole.
- The full read list goes to cov2d with this binding: `binding3-readlist.txt`, generated from config.json `b0a70cc3`.

## The map re-path (cov2d's consent to option A, five conditions)

- `ibucov_f_remap.py` runs on login after `decide staged` passes, and pins:
  - MAP_SHA `956531e3b761aaf08d40c6ab8d917ba5f19dab5947b72607e6a34d0d3f7f83ae`, checked first;
  - OLD = the bound `$UNI` realpath;
  - NEW = `<run2>/stage/runEventLoopOmniFold_MEFHC_universes_full.root`;
  - SIZE = 171117087867.
- It reads only our staged map copy, lstats the staged `$UNI` and writes `<run2>/stage/g2r_map_uni-staged.npz`.
- `decide remapped` checks the REMAPPED line against these values.
- Each universe unit's C-MAP carries `map_check`, with the bound map, re-pathed map and `$UNI` digests. The readout
  requires four things:
  - the check passed;
  - the bound map is 956531e3;
  - the driver's map is the re-pathed one;
  - one re-pathed map across all universe units.
- The re-pathed map's sha is known only after the stage. It is recorded in the stage receipt, and every universe
  unit's record carries it.

## The connects and their order

From a clean, detached checkout of M, with `IBUCOVF_LOG` set, each on its own GO:

1. **`purge`**: stat only, at M; its `stat.tsv` is the stage's `IBUCOVF_STAT`.
2. ~~`drop-run1`~~: **struck** (the director, 2026-12-01). cov2d's condition, that its find listing be committed
   before the `rm`, can't be met at these bytes, because the mode lists, checks and removes in one connect.
   - run1's removal moves to a later binding, with a list-then-remove split.
   - The quota doesn't need it: run1 is the deploy clone (about 1 GB) plus empty `out/`, `jobs/` and `stage/`, and
     the projection of about 88.8 % is with run1 present.
   - The mode stays in the code, unrun. `ibucovf-removal-r1` and `ibucov-f-run1` stay.
3. **`stage`**: cov2d's ack on a fresh guard. In order:
   - the fence;
   - the quota, live, including `$UNI`, refused above 90 % with no override; on a refusal, the director frees other
     space, never by raising the cap;
   - the deploy, then a check that the deploy's remote.py is 697e3099;
   - the login copies, then the dtn01 copies;
   - `decide staged`;
   - the remap on login;
   - `decide remapped`.
4. **`pilot`**, the last NERSC act of its day. It holds cov2d's guard with no exemption. Ask cov2d and the director
   before requesting its GO.
5. **`fetch-pilot`**: the next cert.

GPU: estimate, repro and fetch-repro as amendment 5, at this M; the repro gates on a completed pilot.

**Acks.** The purge and the stage each get their own cov2d ack against M, on their own fresh guard. Each ack is
single use, and its END goes back to cov2d before the next connect (cov2d).

**cov2d's ack conditions for the stage** (accepted by the director):
- a STOP on any GUARD line outside the criteria above;
- a STOP on any `REFUSED: … atime moved` line, reported verbatim at once; it suspends the lift.

**Duration and window.**
- **Worst case: 2.3 h.** The dtn01 side moves 711,710,205,222 B. At half the sustained 227 MB/s of the
  ibucovf_manifest xfer job 62306686 (about 1.7 TiB in 8246 s), that is 1.74 h. The login side (0.26 GB) takes
  seconds. Adding the deploy, the remap and the director's 30 min gives 2.3 h.
- **The faster sample.** cov2d's rev 4 dtn sample (5.00 GB in 8 s) would give 0.63 h; it is short, so it is not used.
- **The window.** Tonight 02:50–05:15Z, only if Joseph confirms the laptop stays on AC power, with the lid open and
  online, for that whole stretch. Otherwise tomorrow's cert, in the daytime. cov2d's launch-by makes launch plus
  2.3 h end before the cert's end. No stage GO until Joseph answers and M is bound.
- **The pilot.** The stage does not submit `ibucovf_pilot`. The pilot is its own connect, with a 1800 s wall limit.

**Blackouts** (the director, via cov2d): no NERSC ack inside 22:40–23:15Z or 01:40–02:50Z. A connect must finish
before a blackout starts, or start after it ends.

## Evidence (receipts/binding3-20261201/RECEIPT.md)

- **Tests:** connect 109, core 66, GPU 50 and the re2-loader test 4, all OK at the merged head.
- **Mutation:**
  - core 117/117 and GPU 62/62 at 098df643. `git diff --stat 098df643 7e308d86` touches neither runner's file set,
    so they carry over.
  - connect 166/166 at 7e308d86, runner `fa43c52d`.
  - All runs: nice 19 under caffeinate, clean baselines, sources unchanged, no sleep in any window.
  - Per-test failure types were not recorded, because the runners send suite output to DEVNULL. So the timeout
    exclusion rests on two facts. The runners and tests have no timeout, signal or alarm, apart from the GPU runner's
    1800 s cap. And a TimeoutExpired is a crash path: it would stop the runner, not count a kill. Every core and
    connect kill is rc 1.
- **Two-family review of the helper diff:**
  - cov2d: 098df643 remap PASS, guard REQUIRED fix; 0e056c97 guard PASS; 7e308d86 remap and template PASS;
  - Grok: two defects and four test gaps, all fixed in 7e308d86.
- **The 13 checks:** rc 0 at e16c370e and at 37be97f3, the head that merged.

## Residuals (stated, accepted)

- **A channel drop.** The dtn01 copies run inside one ssh session that holds the channel for all 13 files. If the
  channel drops (wifi or sleep), the remote python gets SIGHUP and dies without its finally. That can leave one
  partial 0600 copy in run2/stage, and the connect refuses rc 6. A named removal must come before any re-stage.
  Remote setsid is on the follow-up list.

- **cov2d's, verbatim:** "a close failure leaves one copy, the stage refuses rc 9, and the namespace-removal step is
  named." This is remote.py 697e3099 `stage_one`'s close ordering, frozen byte-exact.
- **NS and RDEP quoting.** `'$NS'` and `'$RDEP'` are single-quoted, not pattern-checked, in the remote command string.
  NS passes `^/pscratch/sd/j/josephrb/ibucov-f-[a-z0-9-]+$` in the template before any connect, and RDEP is NS plus
  the constant HERE_REL. Every planned argument passes `^[A-Za-z0-9._/+=-]+$`.
- **dtn01's resolved spelling of `/global/cfs/cdirs/m3246/…` has not been seen.** The probe logged paths as given. If
  realpath goes through another name, the guard refuses with rc 9 and reads nothing. That costs one connect, which is
  safe. The root is not widened on a guess: a changed root is a changed byte, and it comes back to cov2d and the
  director (cov2d's note 2).

## Declaration

§15 amendment 6 (the director's ruling, 2026-12-01; in #1612) states this binding's changes. It supersedes §5, §8
row 3 and §11 where they conflict: `$UNI` read in place ("too large to copy"), and the old login and DTN copy plan.
Declaration sha: `12da9485…`.

## Disclosure rule

As in BINDING-1 and BINDING-2: cov2d's condition 3 applies. No IBU grade, count, label or "APPROXIMATE…" outcome word
appears in shared text outside the ibu-coverage folders, and none reaches tune-generator.
