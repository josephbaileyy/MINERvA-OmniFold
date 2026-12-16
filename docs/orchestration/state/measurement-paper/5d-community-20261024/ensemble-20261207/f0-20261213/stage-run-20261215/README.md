# F0 stage run, 2026-12-15: OUT and readout (eav139)

`run-20261215T164942Z/` holds the connect's OUT, copied byte-identical (sha256 compared file by file, 17 files) and
committed unread at 9b7144aa5c8384f65ef413a7bd42393a875eed43. `console.txt` is the launcher's stdout and stderr, and
`check-only-console.txt` is the `--check-only` before it. The readout below was written after that commit.

## The run

- GO: DIR-GO-F0-STAGE-20261215, for `connect_f0_stage.sh` 9944bf57340a62b98d33d9a796909da627cd8257e16edec09071d39abefe9014
  at M b166d8ee3d46fd4f077c90582d5ac7c18bdeba02 (`launcher-sha256.txt`). The run tree was at M with porcelain empty.
- Window: cov2d's ACK-COV2D-F0STAGE-20261215T164513Z (`window.txt`), FAMILIES `-`, reserve cpu=0 gpu=0 pscratch=76
  cfs=0. Fence_f0stage rev 2 3a3005af at M, FENCE_OUT be4358ca, CLEAR. EAV139_EXEMPT_JOBS was unset. cov2d released
  the window at 21:24:03Z (its receipt 5ae90fab).
- ROOTPROBE: cov2d's probe-20261215T164820Z.txt (sha256 57afeb94…) read `ABSENT
  /pscratch/sd/j/josephrb/eav139-f0-stage-20261213` at 16:48:29Z, under DIR-GO-F0-ROOTPROBE-FLEET-20261215.
- `--check-only` rc 0 at 16:46:01Z, with cert 33041 s at the gates. The ONE connect followed, with cert 32820 s at its gates.

| step | host | start | end | rc | verdict line |
|---|---|---|---|---|---|
| a | dtn01 | 16:49:42Z | 16:54:23Z | 0 | `ENS-STAGE-A DONE files=701 bytes=71581937610 copied=701 resume_skips=0` |
| b1 | saul | 16:54:23Z | 16:54:26Z | 0 | `F0-STAGE-B1 DONE fca211005f73493748e809b14d51b0b5514d9db1a40fc0b3ce58376c9dd55703` (the table) |
| c | saul | 16:54:26Z | 16:54:29Z | 0 | `F0-STAGE-C DONE paths=33 absent=1 symlinks=0 oldest_atime_days=52.332` |
| b2 | saul | 16:54:29Z | 16:55:21Z | 0 | `PASS staged 248 files, 3727556401 bytes, under /pscratch/sd/j/josephrb/eav139-f0-stage-20261213` |

The times are from `utc.txt` and the rcs from each `X-rc.txt` (`console.txt` also shows ssh_rc=0 for every step).
b2's three tape streams (inputs, f0b, bank_detector) each print rc=0 and trailer_zero=True.

## The readout rule for c (stage README, term 3)

<!-- absence-ok: this paragraph reports a path state measured by step c's lstat (c.out line 5), not a claim that a file or result is missing from the repository -->
- `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/F.ok` is `"state": "absent"` (c.out line 5). In
  `../stage/tables/f0-inplace.tsv` it is class `pvl_unfold`, with bytes and sha256 unrecorded. Under the rule it is
  a STOP for that path: nothing that reads it is credited until it is restored from its record. A restore is a
  pscratch write, which needs its own director GO and window (cov2d, 21:24Z). It is not one of the 36 protected
  entries: none equals it, sits under it or sits above it (cov2d).
- The other 32 paths are present, regular and not links. None is under any of the 36, and none of the 36 is under
  any of them (cov2d).
- The purge horizon is from cov2d: c.out atime_ns + 56 days. The first paths become purge-eligible at 12-19 08:56Z
  (`pv-ladder-20261024/prep/ratios/L-{3D,4D,EW}/nuwro_sq.json`), then 09:48–09:49Z (J2.ok, J3.ok, L-3D and L-4D
  tune_v1.json, re1 bkg_3d.npz and bkg_4d.npz), then 11:05–11:19Z (J4.ok, L-EW tune_v1.json, J5.ok); the rest
  later. F0's reads of them must land before 12-19 08:56Z. A read opened with O_NOATIME does not reset the clock.

| file | sha256 |
|---|---|
| a.out | fa71186e3cca21cbb196962d361011040fb4a410104ae35dc6470f10d105f678 |
| b1.out | da19d7137cdabd3ef1404483f25d8843189b1b1233823e8d0c43239fef2928ff |
| b2.out | 675c09cac36e339b537c494dbf56921eaff678e552381300c147db5d7c4e9fd0 |
| c.out | 888ecdafd7e1ac1711afac37f0770aecc05f753507e324df2ca308670cffffe1 |

## Disposition (after DIR-ACCEPT-F0-STAGE-20261215)

The basis is the member read set at M b166d8ee: `../gates/tables/f0-members.json` (each member's argv reads, plus
the paths its repo JSONs name) and `../gates/tables/f0-reads.tsv`. Of the 33 in-place paths, it names 6. The other
27 come from INPUTS.tsv, the writer classes' recorded direct inputs, but no F0 rows 1–4 member's argv or JSON closure
names them.

- **F.ok: not credited, and not needed by steps 2–4 (rows 1–4).** No member's read set names
  `pv-ladder-20261024/gates/F.ok`, so no restore is requested. Rows 5–6 are outside this package (ruling (c)).
- **Purge.** The 6 named paths, with their purge-eligible times (c.out atime_ns + 56 d, cov2d's horizon):

  | class | path (under /pscratch/sd/j/josephrb/) | atime age at c | eligible |
  |---|---|---|---|
  | f0r3 | pv-ladder-20261024/prep/ratios/L-5D-PV/tune_v1.json | 27.965 d | 2027-01-12T17:45Z |
  | f0r3 | pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro.json | 4.312 d | 2027-02-05T09:25Z |
  | f0r4 | s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz | 4.321 d | 2027-02-05T09:12Z |
  | f0r4 | s5p-20260926/ratios/nullsF/rho-genie_mec-F.npz | 8.452 d | 2027-02-01T06:04Z |
  | f0r4 | s5p-20260926/ratios/nullsF/rho-gibuu_cv-F.npz | 8.452 d | 2027-02-01T06:04Z |
  | f0r4 | s5p-20260926/ratios/nullsF/rho-nuwro_cv-F.npz | 8.451 d | 2027-02-01T06:04Z |

  Every path that becomes eligible on 12-19 (from 08:56Z) is one of the 27 that no F0 rows 1–4 step reads, so none
  needs keeping for F0. The earliest a needed path becomes eligible is 2027-01-12, so no CFS copy or refreshing read
  is proposed for F0. A later rerun past 2027-01-12 would need one, by its own GO.

**The 27 in-place paths F0 rows 1–4 do not read** (requested by the director, 2026-12-15): purge-eligible from
12-19 08:56Z, each at its own time below; not needed by F0 rows 1–4; other consumers not checked here.

| eligible (atime + 56 d) | atime age at c | INPUTS class | path (under /pscratch/sd/j/josephrb/) |
|---|---|---|---|
| (absent at c) | - | pvl_unfold | pv-ladder-20261024/gates/F.ok |
| 2026-12-19T08:56Z | 52.332 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-3D/nuwro_sq.json |
| 2026-12-19T08:56Z | 52.332 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-4D/nuwro_sq.json |
| 2026-12-19T08:56Z | 52.332 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-EW/nuwro_sq.json |
| 2026-12-19T09:48Z | 52.296 d | pvl_unfold | pv-ladder-20261024/gates/J2.ok |
| 2026-12-19T09:48Z | 52.296 d | pvl_unfold | pv-ladder-20261024/gates/J3.ok |
| 2026-12-19T09:48Z | 52.296 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-3D/tune_v1.json |
| 2026-12-19T09:49Z | 52.295 d | pvl_unfold | methods-paper/re1-20261022/out/3d/bkg_3d.npz |
| 2026-12-19T09:49Z | 52.295 d | pvl_unfold | methods-paper/re1-20261022/out/4d/bkg_4d.npz |
| 2026-12-19T09:49Z | 52.295 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-4D/tune_v1.json |
| 2026-12-19T11:05Z | 52.242 d | pvl_unfold | pv-ladder-20261024/gates/J4.ok |
| 2026-12-19T11:06Z | 52.242 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-EW/tune_v1.json |
| 2026-12-19T11:19Z | 52.233 d | pvl_unfold | pv-ladder-20261024/gates/J5.ok |
| 2026-12-19T12:14Z | 52.194 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-3D/gibuu.json |
| 2026-12-19T12:14Z | 52.194 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-3D/nuwro.json |
| 2026-12-19T12:14Z | 52.194 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-4D/genie_mec.json |
| 2026-12-19T12:14Z | 52.194 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-4D/nuwro.json |
| 2026-12-19T12:14Z | 52.195 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-3D/genie_mec.json |
| 2026-12-19T12:15Z | 52.194 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-4D/gibuu.json |
| 2026-12-19T18:14Z | 51.945 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-5D-PV/nuwro_sq.json |
| 2026-12-22T08:18Z | 49.358 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-EW/genie_mec.json |
| 2026-12-22T08:18Z | 49.358 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-EW/gibuu.json |
| 2026-12-22T08:18Z | 49.358 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-EW/nuwro.json |
| 2027-01-07T03:13Z | 33.570 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-5D-PV/gibuu.json |
| 2027-01-31T03:16Z | 9.568 d | pvl_unfold | methods-paper/re1-20261022/out/3d/of_inputs_3d.npz |
| 2027-01-31T03:16Z | 9.568 d | pvl_unfold | methods-paper/re1-20261022/out/4d/of_inputs_4d.npz |
| 2027-02-05T09:25Z | 4.312 d | pvl_unfold | pv-ladder-20261024/prep/ratios/L-5D-PV/genie_mec.json |
