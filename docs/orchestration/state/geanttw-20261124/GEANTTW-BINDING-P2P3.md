# GEANTTW-BINDING-P2P3: the geanttw campaign's P2 and P3

This is the director's binding for P2 and P3 of `DECLARATION.md` in this folder, as amended by
`p2p3/AMENDMENT-P2P3.md` (minerva-lib). Joseph authorized the campaign on 2026-11-26 ("yes lets investigate this"),
and P0's records are in (`GEANTTW-BINDING-P0.md`, `GEANTTW-BINDING-P0-CHECK2.md`, `receipts-p0/`). Joseph gave
minerva-lib the push word for the package on 2026-11-28 ("you can follow all of the directors instructions includding
pushing").

## What is bound

The P2–P3 package merged in #1455 (head `fbf1129ae37b8e7f9e99ba3a7c327446b0001e82`, main
`8ff8cd70a0bf614ece4fdbaf64b5621f728f1187`), plus the step-0 aside merged in #1459 (head
`489fc5e3d4a50b41bc5b62deb80224b95dda3114`). Both are unchanged on main at this binding's parent, `87028fcad99cb12be1307ef31bbc949b9bec0286`. The director checked
each sha with `shasum -a 256` on main:
- `DECLARATION.md` `e175950d00e01502762ddb77a46d8acbd55bd3fc81e8bc74d7be315f6aba766a`
- `SHA256SUMS-P2P3` `c6159d858e2b24cf10637c5b879c725e6ca8c9fa003f41fd259718c83f01ec91`. Its 48 rows verify on main
  (`shasum -a 256 -c`: 48 OK).
- `p2p3/AMENDMENT-P2P3.md` `6f362436f52ed87d250961f9879a94f211d6e137a0e07ff541fe1930f140da2a`. Its title still says
  DRAFT. As bound here, it is the governing amendment.
- `p2p3/RECEIPTS-P2P3.md` `609ed6d371ffbd96882167f26a47bedd68f0bfafdb6aab8630d5a465c85da746`
- `p2p3/cov2d-grants-20261127.md` `cfd189696b9ffc4e9eb9498ea3dc38b9639c5625436942bfa42991c039cfc04e`
- `p2p3/cov2d-grant-C-20261127.md` `8b37408ae2d3c3ef3b5228d6d8f1f557f048898abc472845586cfc25c126b845`
- `p2p3/aside/aside_p0_deploy.sh` `88d956484a8ecad730d3896bd230d2e53a17c88a0f0a1b243c31dd24575c5a80` (tests
  `f36142ff…`, README `09f5e952…`; 19 tests, mutants 17/17)

**M** for every step is this binding's own merge commit. Every remote step reads its scripts with `git show M:…` or
from the deploy of M. Any changed byte in a bound file goes back to the director before it runs.

## Review findings and rulings

- **No shipped script changed after the mutation sha `f313e5dbf`.** The director checked this directly:
  `git diff --stat f313e5dbf bb7092eb4 -- code/`, excluding tests, linetrace and mutation.txt, shows 0 files. The
  geanttw tree at `fbf1129ae` is byte-identical to `bb7092eb4`.
- **Grok's third finding (read 1) is REJECTED, as minerva-lib argued.** The finding was that c3.json binds the six
  pinned xsec.root hashes and not the npz C3 compared. The rejection stands for three reasons:
  - r3 refuses unless its sidecar's pin hashes equal c3.json's six (`p3_readout.py:224-227`);
  - `vectors_and_side` refuses an npz its sidecar did not record (`:170-175`);
  - r3's pinned side is S5's production_cov bands (`:233`), not the npz's pin vectors.

  **Documented residual:** the sidecar is a self-consistency check, not tamper-evidence. That is within the threat
  model, which covers mistakes and lasting changes, not hostile same-account actors.
- **The fence families.** The jobs' fence is `^(cov2d|t2a|covfix_)` (`geanttw_remote.sh:41`, `geanttw_p3.sbatch:92`,
  `geanttw_evloop.sbatch:107`), as cov2d's grants require.
  - `ptmc_` is NOT added. The fence keeps geanttw's reads of cov2d-protected files from overlapping the lanes whose
    results rest on atime snapshots of those files. PTMC takes no such snapshot of UOMNI, MCFILE, FLUXU or the NuE
    file, and minerva-lib found no input overlap.
  - Separately, cov2d's own connects refuse while any `geanttw_` job is live (condition (b)). Its code filter must
    include `geanttw_` before the first P2 submission (cov2d grant (B)(b)).
- **The step-0 gap.** The package had no way to clear P0 CHECK2's `B/deploy`, which the P2–P3 `deploy` step requires
  to be absent (`geanttw_remote.sh:38`, `:249`). The director found the gap at review, and the aside (#1459) closes
  it. It refuses, and moves nothing, if any P2–P3 output path already exists.
- **cov2d grant (C) amendment 2, the read method:** P3's single UOMNI read in `geanttw_p3_slim` goes through an
  O_NOATIME file object (`p3_slim.py:104-108`, `:243`). That is the stricter of the two methods the grant allows.
- **cov2d grant (C) amendment 3, condition 1-a, the FLUXU lines.** The director read
  `2d-unfolding/unfold_2d_omnifold_unbinned.py` on main (sha256
  `74a4ed69c3fa9c4ae5b6866f36343212b8d3f903fddde6c7bd40c382c1167d56`, Stage C's `PROD_SHA`, `sbatch_prod.sh:23`).
  - `:1709` is `if universe_branch is not None and universe_branch[0] == "Flux":`.
  - `:1710-1711` call `load_flux_universe_bins(args.flux_universe_file, …)` (`:148`), the only function that opens the
    file.
  - `:1715` only builds a string, and `:1340` writes the argv into `runConfig` as text.
  - So no GEANT universe opens FLUXU.
- **The 37 + 4 pinned branch list and the two w_truth key branches** are bound as data in the package (cov2d grant
  (C) amendments 1–2). The slim job checks both against the driver's selection, and STOPs on a mismatch.

## The NuE grant, and the cov2d terms

P2's NuE read is under cov2d grant (B) of 2026-11-27. P3's UOMNI, MCFILE and FLUXU uses are under grant (C) with
amendments 1–3 and the 22:26:12Z clarification, verbatim in the two grant files above. Both are on P0's terms:
- (a) the LL5D atime-post is 2026-11-15T02:21:21Z (`receipts-ll5d/readout/post/atime-post.raw.txt:1`), already past;
- (b) cov2d's connects refuse while any `geanttw_` job is queued or running;
- (c) every job logs the protected files' atime_ns and mtime_ns before and after, with UTC, and fails closed.

Any change to a branch list, job name, output path, driver sha or step order is a hold until cov2d acks again.

**NUE_ACK** for every P2–P3 connect: `GEANTTW-BINDING-P2P3:NuE-grant-B@2026-11-27`.

## What the GOs cover

Each step below has its own GO from the director, given after the previous step's report, and a fresh COV2D_ACK. Each
step's code requires the previous step's jobs COMPLETED in sacct.
0. **aside:** from a clean, detached checkout of M, after `shasum -a 256` of the script matches the bound sha:
   `env -u GEANTTW_TEST_B -u GEANTTW_SSH -u GEANTTW_LOCAL_REPO -u GEANTTW_TEST_P0M bash docs/orchestration/state/geanttw-20261124/p2p3/aside/aside_p0_deploy.sh M COV2D_ACK`.
   It renames `B/deploy` to `B/deploy-4e9708a8`, and nothing else.
1. **deploy:** `geanttw_connect.sh deploy M COV2D_ACK NUE_ACK`. It clones M into B/deploy, checks that it is clean,
   and re-hashes S0 with O_NOATIME.
2. **c2pre:** submits `geanttw_p2_c2pre`.
3. **p2pilot:** submits `geanttw_p2_pilotref_1B` and `geanttw_p2_pilot_1B`.
4. **p2run:** passes the pilot gate (A2), then submits the 10 playlists 1A 1C 1D 1E 1F 1G 1M 1N 1O 1P at
   `p2_limits.txt`'s limits.
5. **p3slim:** submits `geanttw_p3_slim`, the single UOMNI read, which writes the three slims.
6. **p3unf pin:** submits the 6 pin unfolds.
7. **p3extract pin:** runs C3. Any C3 verdict other than PASS stops P3 and comes to the director.
8. **p3unf rest:** submits the 12 override unfolds.
9. **p3extract all:** runs R3.

No `build` or `check` step is needed: P2 runs P0's binary, gated on P0's check PASS.

**Not covered:**
- any resubmission;
- any job that reaches its limit, which stops the campaign and comes back for a new price;
- any write outside `/pscratch/sd/j/josephrb/geanttw-20261124/`;
- any write to CFS or HPSS;
- any step not listed.

**The slims are deleted** by literal path when P3's receipts are accepted, unless Joseph says to keep them (cov2d C2-b,
amendment 3 (3)).

## Budget and credential

The ceiling is 5.93 node-h (`AMENDMENT-P2P3.md:176-182`), and minerva-lib's expected total is about 2.5–3.7. The
campaign cap is 8.0 node-h, enforced by `geanttw_sacct.py cap` (CAP = 8.0, `geanttw_sacct.py:40`). It charges each
job the larger of its family rate and its sacct AllocTRES billing / 256.
- **Balance:** m3246 had 242.9 node-h on 2026-11-28 at 14:14Z (iris: Charged 19757.1 of Allocated 20000.0). Half the
  balance is about 121 node-h. The campaign is far below that.
- **Certificate:** valid until 2026-11-29T17:10:16Z (`TZ=UTC ssh-keygen -L`). No session opens with less than 20
  minutes left, and no session is used past expiry. Steps that fall after that wait for Joseph's renewal.
- **Order with other lanes:** cov2d acks no geanttw step while PTMC pilot job 62150363 is queued or running, or
  until its condition-(b) filter includes `geanttw_`.

## Announcement

The director names the job prefix `geanttw_` (families `geanttw_p2_*` and `geanttw_p3_*`) to every fenced lane
before the GO for step 0.

## Receipts

A receipts PR carries:
- each connect's output;
- `run/acks.log`;
- the NuE, UOMNI, MCFILE and FLUXU stamp logs;
- the `sacct` records of every job;
- the pilot gate's `pilot.json`;
- `slim.json`, `c3.json` and the R3 readout;
- the slim deletion record.
