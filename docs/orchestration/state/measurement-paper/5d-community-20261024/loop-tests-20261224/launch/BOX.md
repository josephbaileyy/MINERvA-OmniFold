# For review's box run

## What the jobs read

- **Shared inputs:** the seven files in `READS.md`, with path, size and sha256. Only `loop_first` opens them, except for the cluster file, which `loop_trees` reads again.
- **For made-up stand-ins:** `MadeUp` in `nd-unfolding/loop_tests/test_lp_probe.py` (with `with_clouds` there) writes all seven with the right arrays, and puts their paths and checksums into its own copy of the code. `test_sbatch_lp.py` runs the real job script on them: `first` and `nets` in full. `test_lp_repair.py` runs `first` and `trees` in full on a cluster file with bad energies.
- **In the clone:** the 58 files of `files.txt`.
- **In the run folder:** `fence.txt`, `manifest.json`, `queues/*.tsv`, `stage.json`, `stage/`, `prep/`, `rates.json`, `log-first/DONE`, and for test D's repair `queues/first.tsv` and `log-first/SHA256SUMS`.
- **From the system:** `squeue`, `/proc/meminfo`, `/usr/bin/time`, the conda setup in `setup_salloc_env.sh`, the network library's folder.

## What behaves differently below /pscratch than below /tmp

| What | Below /pscratch | How it is covered |
|---|---|---|
| O_NOATIME | allowed only to the file's owner | the same code (`ref_g1.copy_noatime`, `met_probe.check_sources`) copied the same six inputs there in the missed-event test; the cluster file is new: if it is refused, only test D stops |
| access times | recorded by other rules than on a local disk | each reading compares them before and after, and stops if they moved |
| temporary files | `SCRATCH` is the run folder, so `TMPDIR` is `<run folder>/tmp` | the package's test checks what the job inherits |
| many small files | slower, and counted | at most 950 for all jobs; the job script counts them against 3,000 |
| another path length and name | `/pscratch/sd/j/josephrb/loop139-<UTC>/run` | the queues are written there and compared there, line for line, before each job |

**The six test files at NERSC** don't work below /pscratch but in `/dev/shm`. On 24 December they all passed here in this machine's `/dev/shm`, started by `run_tests.py` as in the login step.

## What no box can show

The connection, NERSC's own Python and its network library, the real inputs, eight real fits side by side in the node's memory, and the times. The first job measures the last two before the others are signed.
