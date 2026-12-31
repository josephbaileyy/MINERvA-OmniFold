# The W comparison's 33 products, home

**State, 31 December 2026:** written and tested locally; nothing has run at NERSC. The step and its limits are in [`FORM.md`](FORM.md).

The comparison with and without W ran on 26 December 2026 ([`../w-launch-20261224`](../w-launch-20261224/README.md)). Its products stayed on scratch, where files
may be purged 56 days after their last access. This package brings them to this machine. It also asks for the sizes and dates of the closure files of the T1 and T0
runs, so that the director can decide whether those come too. That order speaks of 34 files, 17 truths in two runs. Each run has two cells and an 18th, nominal truth, so
the list holds all 72, and the choice stays open.

| file | what |
|---|---|
| `files.tsv` | sha256, size and name of the 33 products. Written from the job's own `products.sha256` (`a4bf4367…`), which the fetch of 26 December printed; a test rebuilds that sum |
| `closures.tsv` | cell and path of the 72 closure files, from the two readouts' lists of rows |
| `home_head.sh`, `home_tail.sh` | the sources of `home_remote.sh`, the script that is sent. **New**; its checks follow `copyhome-20261222` |
| `mk_wproducts.py` | writes `home_remote.sh` and `connect_wproducts.sh`; `--check` compares them |
| `connect_wproducts.sh` | the launcher of `../w-launch-20261224`, which ran twice, with one mode in place of two. Every gate is the same: `diff` the two |
| `unpack.py` | unpacks the tar here, only if it is exactly the 33 recorded files |
| `faults.txt` | the output of `tests/plant_faults.py` |

**Tests:** `python3 -B tests/test_wproducts.py`, 12 tests on made-up files. 30 planted faults: 27 caught; the other 3 change nothing, because a second check stops the
same case (named in `faults.txt`). The fault run first tests the package as it is, which must pass.

**Not tested here:** NERSC's own `dd`, `stat` and `tar`. `copyhome-20261222` has used the same `dd` and `tar` calls there.

**Cannot authorize:** a connect, a copy of any other file, or a deletion.
