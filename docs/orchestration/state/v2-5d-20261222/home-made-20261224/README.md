# Six files of version 2 that existed on one machine only

**PRELIMINARY: version 2 of the 5D result, at a pion mass of 139.57 MeV. Not released, and not citable as a result.** Joseph decides about any release.

The last programs of version 2 read or wrote these files here, and until now they lay on this machine only. In the repository they have a second place,
which the release of version 2 asks for. They are byte for byte the originals; `SHA256SUMS.txt` has their checksums. One of them got a new name.

| file | what it is | made by | at commit |
|---|---|---|---|
| `assembly.npz` | the sixteen measured values and their covariance, block by block | `nd-unfolding/v2_s1_assemble.py` | `5293bc715bf9e6a294e8376b78751a0a20f84897` |
| `assembly.json` | the same run's summary: relative uncertainties, checksums of the 2,266 members and of the code | the same program | the same |
| `inputs.json.txt` | the settings and input files of that run | `mk_assembly_inputs.py` in `../../measurement-paper/5d-community-20261024/ensemble-20261207/v2-assembly-20261222/run-139/` | see the README there |
| `cresp-inputs.json.txt` | the input files of the detector-response term | `mk_added_inputs.py` in `../../measurement-paper/5d-community-20261024/ensemble-20261207/v2-remaining-steps-20261223/` | `767dc261a064ac1af6a2b4ee7e8fe0b54a28c956` |
| `cresp-run.json.txt` | the run record of that term (its name was `cresp/run.json`) | `nd-unfolding/v2_cresp.py` | the same |
| `periods-inputs.json.txt` | the input files of the run-period term | `mk_added_inputs.py`, as above | the same |

The records of the runs, with these checksums: `run-139/README.md` for the first three, and `real-part1.txt` and `real-part2.txt` in `v2-remaining-steps-20261223/`
for the others. The text files name folders on this machine; those folders aren't part of this record.

## What `assembly.npz` holds

- `f`: the sixteen values. `C_total`: their covariance, **before** the terms that were added later (detector response, run periods and the
  fluctuation term). The reported covariance is in `../fd/with-vf/`. Don't quote `C_total` as the result's uncertainty.
- `C_stat`, `C_seed`, `C_normalization`, 38 blocks `C_band_*` and 5 blocks `C_lat_*`: the 46 blocks that `C_e` sums. `C_model_abs`: the model part.
- `X_stat`: the sixteen values in each of the 2,000 statistical replicas. `X_seed_means`: the means over the first 20 replicas, for five training seeds.
- `cell_of_union`, `cell_divisor`: which bin of the fine grid belongs to which region, and what each region is divided by.
- `meta`: text, the same as `meta` in `assembly.json`.

**`C_stat` from `X_stat`:** it is the covariance of the 2,000 rows of `X_stat` around their own mean, not around `f`, with divisor 1,999:

```
import numpy as np
z = np.load("assembly.npz")
C = np.cov(z["X_stat"], rowvar=False, ddof=1)
```

Checked on 24 December 2026: the largest difference from the stored `C_stat` is 8e-16, relative to sqrt(C_ii C_jj).

**`C_seed` is zero:** the five rows of `X_seed_means` are the same bit for bit, because training is deterministic in this configuration.
