# Every file that the loop tests read at NERSC

**Shared inputs.** Each is opened by its full path with O_NOATIME, never by numpy or ROOT directly. If O_NOATIME is refused, nothing is read. No folder is listed.

| File | Bytes | sha256 | Read by |
|---|---|---|---|
| `/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz` | 1548458731 | `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f` | `loop_first`, twice |
| `/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz` | 16017221 | `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` | the same |
| `/pscratch/sd/j/josephrb/eav139-b1-run2/out/bank_v2/cv.npz` | 2163649648 | `a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd` | the same |
| `/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/gibuu.json` | 526131 | `99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a` | the same |
| `/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/nuwro.json` | 548970 | `87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0` | the same |
| `/pscratch/sd/j/josephrb/eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/genie_mec.json` | 545333 | `ed06b388aaa2cef0cb823f307adef44ee6da041dd43595b72cef95d670d53b77` | the same |
| `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_pc_fullcloud.npz` | not on record exactly (6.6 GB) | `e61249d25fec83005a2d9e14c9d0cde09522c307e31af83124ce7c501658dbf2` | `loop_first`, several times, and `loop_trees` once more in the same way; test D only |

- **Twice** means once for the checksum before anything is written, and once for the copy. Before and after each of the two, the job compares the file's size, times and inode, and stops if any of them moved. For the cluster file it does so once, around all its reads, and then only test D stops. `loop_trees` reads it again because of `../NOTE-3-cluster-energies.md`, and not a second time if it is repeated after that.
- The sizes are those that the missed-event test's submit printed on 23 December 2026.
- **The code:** `met_probe.check_sources`, `prr_probe.stage` with `ref_g1.copy_noatime`, `lp_prep.open_noatime`, which `lp_repair.py` uses too.
- **The login steps** read none of these files. The first one asks for their size (`stat`).

**Everything else** is read in the ordinary way, and none of it is a shared input:
- our own folder `/pscratch/sd/j/josephrb/loop139-<UTC>`: the clone, the copies of the inputs, the cluster summaries, the products, the logs. All 86 runs read only from here.
- the software: `/global/homes/j/josephrb/.conda/envs/root_6_28`, NERSC's conda, and `/global/common/software/m5425/josephrb/torch-2.16.0-cpu-py311`, whose files `loop_first` and `loop_nets` read once for its checksum
