# Note 1 to the declaration: the old cluster file

**By** loop-tests, 24 December 2026, before the first job. The director asked for this note. It belongs to DECLARATION.md, sha256 `89884156b7b750d6241990b9c086c191096ddf81eda341a955445c0a7134c2a2`, which stays unchanged.

## 1. The file has a recorded checksum after all, so control 1 holds without an exception

- **File:** `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz`
- **sha256:** `e61249d25fec83005a2d9e14c9d0cde09522c307e31af83124ce7c501658dbf2`
- **Where it stands:** as an input of job 58796643, in `nd-unfolding/products/pet/fullcloud/pointcloud_projection_rerun_20260923.receipt.json`, committed on 23 September 2026 (`db550682d2bf`), with exactly this path.
- **My mistake:** I had told the director and cov2d that no checksum was on record. I had looked in the status files and scripts, not in this receipt.

The first job compares the file with this checksum before it reads anything else from it. If they differ, test D stops, and the other tests go on. A size from cov2d is no longer needed.

## 2. The comparison of the events comes first and stops test D

Before anything is trained, the first job compares the file with our event file `of_inputs_5d_v2.npz`, event by event in the stored order:

| quantity | for which events | must agree |
|---|---|---|
| number of events | all | exactly |
| `w_truth`, `w_reco`, `pass_reco`, `pass_truth` | all | bit for bit |
| reconstructed pT and p-parallel | every detected event | bit for bit, as float32 |

- **If anything differs, test D stops, and the other tests go on** (section 7 of the declaration). Only test D uses this file. I ask the director about D.
- **The job's record** then says that test D stopped, and names what differed.
- **If everything agrees,** the record says how many events and which quantities were compared.
- **The later jobs** don't open the old file. They read the summaries that the first job made from it, and every run checks the sha256 of those.

## 3. What this comparison can't show

Our event file has no cluster quantities, so the energies and numbers of the clusters can't be compared with anything. The same holds for the number of true protons. These checks only refuse values that can't be right, and then test D stops too:
- energies are finite, not negative and in falling order; particle codes are whole numbers
- not every detected event is without a cluster, and some events have a proton
- **new:** at least 90% of the missed events that pass the truth selection have a stored true particle. Before a repair of 28 June nearly all of them had none, and then "more protons" would have changed only the detected events.

## 4. Where the file comes from, as far as the records show

1. **28 June 2026:** commit `8cc54e93b` repaired the event loop, so that missed events keep their true particles. Its message says that the new production run and the new input file were still to come.
2. **The input file** carries the date of 28 June in the status file `nd-unfolding/PET_UQ_PRODUCTION_STATUS.md` and has 6.6 GB there. Its source is `runEventLoopOmniFold_PC_MEFHC_fullcloud.root` (51 GB); the program is `nd-unfolding/pet/dump_pointcloud_inputs.py`. I found no record of the job that wrote it.
3. **12 July 2026:** job 55821658 compared its simulated events with `of_inputs_5d.npz`: 32,849,103 rows, and `w_truth`, `w_reco`, `pass_reco` and `pass_truth` with equal CRC32 sums. The sums themselves are in `nd-unfolding/products/pet/bkgsub/of_inputs_pc_fullcloud_bkgsub_5d.provenance.json`, a better source than the table that the declaration cites.
4. **23 September 2026:** job 58796643 read the file and recorded the sha256 above.

Our event file `of_inputs_5d_v2.npz` was made from `of_inputs_5d.npz` with the same rows; only true E_avail and the efficiency's denominator changed (declaration, section 5).
