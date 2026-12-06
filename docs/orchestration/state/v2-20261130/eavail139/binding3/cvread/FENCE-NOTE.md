# The cv read: fence note (2026-12-06)

**Fence.** cov2d: CLEAR for `eavail139_cvread.py` sha256 `afd11c5a…` (blob at 87836c77). It reads only the three fixed
inputs. Each is lstat'ed, then opened O_RDONLY|O_NOATIME|O_NOFOLLOW, with no fallback, and compared by fstat against
the lstat. It is loaded with `np.load` (allow_pickle False) and lstat'ed again after; any identity change, atime
included, exits 4. There is no listing, glob, write or subprocess. The embedded protected list equals cov2d's 36.
None of the three reads, or their ancestors below `/pscratch/sd/j/josephrb`, relates to a protected path, and none of
the 297 atime files names them. The launch line carries the director's memory guard (`ulimit -v 8388608`, BLAS
threads 1); see README.md.

**Window rule for tonight (the director, 2026-12-06).** The read runs in its own window under guard rev 8a, which
adds `62732369:eav139_u1a`, and **only while U-A's job 62732369 is PENDING**. This is the stricter rule. It costs
nothing, and it stands whatever the trace below shows.

## How U-A opens A1 and A2 (reconciled by ibu-chi and cov2d; agreed 2026-12-06)

A1 = `/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz`; A2 = `…/eav139-b1-run2/out/bank_v2/` (cv.npz
and members). Two of the cv read's three inputs are U-A inputs. All references are at U-A's bound
M = `1e30cb91cce12a61f03217a01d4e730a791fa4f0`, with the lane configs read from git at M.

**Which steps name them.** Only `verify` and `rerun` steps, never a `tool` step:

| lanes | verify | rerun |
|---|---:|---:|
| 0-4 (each) | 1 | 3 |
| 5 | 1 | 2 |
| 6 | 14 | 5 |
| 7 | 10 | 5 |

U-A's only tool steps are `copy-fu` in lanes 6 and 7, with
`--src /pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root`,
the protected Fᵤ, not A1 or A2.

**Which code opens them.**
- `verify`: `docs/orchestration/state/v2-20261130/eavail139/binding3/eavail139_b3_job.py:567` (`step_verify`). The
  open is at `:589`, `os.open(p, os.O_RDONLY | os.O_NOFOLLOW)`, with no O_NOATIME. The identity compared across the
  hash, at `:600`, is (ino, dev, size, mtime_ns, ctime_ns). No atime is read or compared.
- `rerun`: `binding-u1/eavail139_u1_job.py:128` (`step_rerun`). The historical producer opens them (np.load at its
  pin). The driver brackets each input with `ident` (`:39-40`, the same atime-free tuple) before (`:142`) and after
  (`:179-181`) the producer.
- The atime-checked reader `nd-unfolding/eavail139_patch.py:110` (`read_noatime`) is reached only through tool steps:
  the receipt's atime checks at `eavail139_b3_job.py:263-273` and the `[ATIME]` lines at `:379`. In U-A that means
  only `copy-fu` on Fᵤ.

**Consequences.** Nothing in U-A watches A1's or A2's atime. U-A's own `verify` steps move their atime, which is
allowed because they are unprotected. A concurrent O_NOATIME read of A1 or A2 therefore cannot trip U-A, whether U-A
is pending or running. This matters for future concurrency rulings; tonight's PENDING-only rule is unchanged.

**How the first version went wrong (cov2d, recorded with its agreement).** It inferred "U-A reads A1 via
read_noatime with atime STOPs" from two true facts: the configs name A1, and the patch tool records atime. It did not
trace the step type that opens the file. The lesson is to trace each named path to the step kind and the line that
opens it before stating how it is read.
