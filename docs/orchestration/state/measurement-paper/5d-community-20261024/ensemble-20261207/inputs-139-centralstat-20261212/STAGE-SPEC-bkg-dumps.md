# Stage spec: one HPSS archive of every 139 U-A background dump path (lanes 0-7)

This is a spec for cov2d's review and the director's GO. It is not a package, and nothing here has run. It EXTENDS
`../inputs-139-20261211/STAGE-SPEC-d1ea28f5.md` (the same route, fence, retrieval check and restore form) from one
dump to every dump path the two 139 input manifests name, as the director ruled (2026-12-12): ONE xfer job, built after
this addendum lands, under the "139 inputs → HPSS by 2027-01-20" item. It does NOT reuse `ensemble_copy.py`: the B2
ruling on #2101 gates any new class's reuse of it behind the dirfd rewrite (post-v2 cleanup item 4).

## The objects

Eight members, five distinct byte objects, 128 MB. Each path is stored, not only each sha, because C-INPUT matches by
path suffix: a restore must recreate every entry's own path.

| member (relative to `/pscratch/sd/j/josephrb`) | sha256 | bytes | entry in |
|---|---|---|---|
| `eav139-u1a/lane0/out/bkg/bkg_dump.npz` | `6c7bebc50b0af24596a63233982c46a4886fbe9768094329208b917ea7b91d2d` | 16,017,222 | `inputs-139-centralstat.json` |
| `eav139-u1a/lane1/out/bkg/bkg_dump.npz` | `61f1da3502df073e28a179021bc354ec2ca10dac8b1b585142407a1cd0583ff6` | 16,017,222 | `inputs-139-centralstat.json` |
| `eav139-u1a/lane2/out/bkg/bkg_dump.npz` | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` | 16,017,221 | `inputs-139-centralstat.json` |
| `eav139-u1a/lane3/out/bkg/bkg_dump.npz` | `18f3088bde7c18ecf8a15e62286ad44706571c55c4b3035666a4735ba2d42bef` | 16,017,221 | `inputs-139-centralstat.json` |
| `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` | 16,017,221 | `inputs-139.json` |
| `eav139-u1a/lane5/out/bkg/bkg_dump.npz` | `18f3088bde7c18ecf8a15e62286ad44706571c55c4b3035666a4735ba2d42bef` | 16,017,221 | `inputs-139-centralstat.json` |
| `eav139-u1a/lane6/out/bkg/bkg_dump.npz` | `18f3088bde7c18ecf8a15e62286ad44706571c55c4b3035666a4735ba2d42bef` | 16,017,221 | `inputs-139.json` |
| `eav139-u1a/lane7/out/bkg/bkg_dump.npz` | `024cbac8985cdb155605e2213da68c0014db7d338c031734e976c487588ec5a2` | 16,017,222 | `inputs-139.json` |

Each is a line of `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt` (lines 2, 13, 24, 35, 46, 53, 59 and 64).
The job takes its expected sha256s from the two committed JSON manifests at the GO's revision, and its sizes from the
fetch manifest, never from this table.

## The route (as in d1ea28f5's spec, eight members)

1. **Fence.** The job refuses before any open if a source or the archive path is, or is under or above, one of
   cov2d's protected paths.
2. **Verify each source.** O_NOFOLLOW, a regular file, the pinned size, the pinned sha256. Any other answer stops the
   job before `hsi` is called, and no archive is made.
3. **HPSS.** `tar -C /pscratch/sd/j/josephrb` of exactly the eight relative paths plus a `SHA256SUMS` of them,
   streamed by `hsi put` to a NEW archive (proposed:
   `/home/j/josephrb/mnv-ensemble-139-inputs-20261211/bkg_dumps_u1a_lanes0-7.tar`). It refuses an existing archive.
4. **Retrieval check.** `hsi get` the archive back and `tar -xO` each member. Each sha256 must equal its pin, and
   `hsi ls -l` must print the archive size.
5. **Records.** The job prints each source sha, the archive path and size, and each retrieval sha. Its output is
   committed before it is read, and a receipt naming the archive and the eight members' sha256s is committed for a
   later C-INPUT citation.

Lane 4 (d1ea28f5) is one of the eight members, so this one job also serves as d1ea28f5's spec'd archive.

## Restore

Members are stored under their manifest suffixes, so a restore under any root matches the entries, and C-INPUT checks
the bytes against the pins.

## Cost

One xfer job of minutes for 128 MB, and 0 CPU/GPU node-h.

## Off NERSC already

The laptop holds all eight in ibu-chi's U-A fetch, each equal to its manifest line (measured 2026-12-12T04:19Z; see
README).
