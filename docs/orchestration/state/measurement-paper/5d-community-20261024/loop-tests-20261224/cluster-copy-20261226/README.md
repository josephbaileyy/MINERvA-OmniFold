# A checked copy of the old cluster file

Test D of the loop tests reads two cluster summaries from one old file on scratch at NERSC. NERSC may delete that file: nobody has read it since
23 September 2026. The director decided on 26 December that it gets a checked copy in the project space, before 31 December.

| | |
|---|---|
| File | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz` |
| Size | 6,558,953,264 bytes, measured on 22 September (`docs/orchestration/BLOCKED-20260922-issue59-figure-rerun.md`) and again by cov2d on 26 December 2026. The loop tests' `launch/READS.md` says that no exact size is on record; that was wrong |
| sha256 | `e61249d25fec83005a2d9e14c9d0cde09522c307e31af83124ce7c501658dbf2`, from the receipt of job 58796643, `nd-unfolding/products/pet/fullcloud/pointcloud_projection_rerun_20260923.receipt.json` |
| To | `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/clusterfile-20261226/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz`, in a new folder |
| Job | `enscopy_cluster`, xfer queue, account m3246, 1 hour, no node hours. It reads the source once and the copy twice |
| Written on scratch | one folder `clustcopy-<UTC>`, under 40 files and 20 MiB |

**Nothing in the method is new.** `mk_cluster.py` takes the package that copied version 2's 62 input files (`../../ensemble-20261207/inputs-copy-20261227`,
#2920, at its merge commit) and changes five names and the list, in the same way as ens-build's `mk_perm.py`. `copy_inputs.py`, which does all reading and
writing, stays the same byte for byte. What the job checks and when it stops is described in that package's README.

**What the copy doesn't do:** it leaves the original's last read date as it is, so NERSC may still delete the original. The loop tests' first job reads the file only
from its old place. If it is gone by then, test D stops and the other tests go on. Test D could then be made up later from the copy, as a step of its own.

## To read the difference

    python3 -B mk_cluster.py --repo <clone> --out <new folder>
    diff -r ../../ensemble-20261207/inputs-copy-20261227 <new folder>

## Commands

    connect_clustcopy.sh <its sha256> <window token> first
    connect_clustcopy.sh <its sha256> <window token> fetch clustcopy-<UTC>

Each adds `--check-only` to stop before it connects. Each step needs the director's signature. **If the job stops halfway, nobody starts it again:** the director decides.
