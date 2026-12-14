# Stage spec for cov2d: an off-scratch copy of the designated 139 background dump `d1ea28f5…`

ENSEMBLE-DECLARATION.md lines 163-164: the dump every 139 member without a U-A reference uses "is named in
`inputs-139.sha256`, and it must have an off-scratch copy before the `139` production". This file is the spec for that
copy, for cov2d's review and the director's GO. It is a spec, not a package: nothing here has run.

## The object

| field | value | source |
|---|---|---|
| path | `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz` | U-A fetch `npz.manifest.txt:46` |
| sha256 | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` | the same line; `inputs-139.json` |
| bytes | 16,017,221 | the same line |
| same bytes elsewhere on pscratch | `eav139-u1a/lane2/out/bkg/bkg_dump.npz` | `npz.manifest.txt:24` |
| a copy off NERSC | the laptop, in ibu-chi's U-A fetch (`~/eavail139-draft/u1a/connects/fetch-20261206/out/lane4/out/bkg/bkg_dump.npz`) | measured 2026-12-11: `shasum -a 256` gives d1ea28f5…, 16,017,221 bytes |

The laptop copy is off scratch, but it is not on NERSC, so a production restore could not use it without an upload.
This spec adds a NERSC-side copy.

## The route proposed (declaration §7.3, the copy route)

ONE xfer-QOS job (it charges no CPU or GPU node-h), inside a cov2d window, on a director GO. Its output is committed
before it is read. It uses the pattern of the cov2d-reviewed copy package `../copy-20261209/`, whose `hpss` phase
already streams `tar | hsi put` with a manifest and a retrieval check.

1. **Fence.** The job refuses before any open if the source or a destination is, or is under or above, one of the
   36 `cov2d_protected_paths`. It reads nothing on CFS that it did not create.
2. **Verify the source.** O_NOFOLLOW, regular file, the declared size, and sha256 `d1ea28f5…`. Any other answer stops
   the job, and no copy is made.
3. **HPSS.** `tar` of exactly the dump (by its relative path, see Restore) and a one-line `SHA256SUMS`, streamed by `hsi put` to a NEW archive
   (proposed: `/home/j/josephrb/mnv-ensemble-139-inputs-20261211/bkg_dump_u1a_lane4_d1ea28f5.tar`). It refuses an
   existing archive.
4. **Retrieval check.** `hsi get` the archive back and `tar -xO` the member. Its sha256 must be `d1ea28f5…`.
   `hsi ls -l` must print the archive size.
5. **Optional CFS copy,** only if cov2d prefers it in addition: a NEW directory under the copy package's approved
   parent `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/`, written and read back by the job (xfer × CFS
   for a new, unprotected directory, as cov2d's #1922 review allows).
6. **Records.** The job prints the source sha, the archive path and size, and the retrieval sha. A receipt naming
   the archive and `d1ea28f5…` is committed, so a later C-INPUT pin can cite it.

## Restore

The manifest entry is the suffix `eav139-u1a/lane4/out/bkg/bkg_dump.npz`. The archive should store the member under
that relative path, so a restore under any root matches the entry, and C-INPUT checks its bytes against `d1ea28f5…`.
Step 3's tar therefore holds `eav139-u1a/lane4/out/bkg/bkg_dump.npz` (from `-C /pscratch/sd/j/josephrb`), not a bare
file name.

## Scope notes for the director

- The same "not off scratch" state applies to the other 139 inputs: A1 `of_inputs_5d_v2.npz` (1.55 GB) and
  `bank_v2/` (about 69 GB copied) sit on eav139's pscratch work dirs. `drafts/E139-inputs.txt:37` says "An accepted
  v2 copy on CFS or HPSS is not on record". That is not part of this spec, which follows the declaration's single
  named object.
  Search: 3fcf34c2, a91ada46 in docs/orchestration/state/**/*hpss* and **/copy-* (files and directories) @ 043152de3dd976dcc0a8f8f85d5cd07e94f5a586: no hits
- Cost: one xfer job of minutes for 16 MB, and 0 node-h.
