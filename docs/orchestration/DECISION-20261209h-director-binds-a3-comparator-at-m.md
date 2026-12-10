# DECISION 2026-12-09 (h): the A3 comparator is re-bound at M = 8cb1cc15, as a tightening

Recorded by the compute-director, who decided it. Operational and design scope was delegated by Joseph on
2026-11-30 (c).

## Why a re-binding is needed

DECISION 2026-12-09 (b) bound LL5D amendment A3 rev 4.3. A3 (`LL5D-AMENDMENT-A3-NEWPINS.md:227-228`) pins the
comparator's tests and the comparator at commit `af09d830a`. Since then, #1905, #1907 and #1917 changed those
files. They also changed `ensemble_common.py`, which holds `check_rerun`, the function that decides the
comparison. So the bytes on main are no longer A3's pinned bytes. Launch condition 1 of DECISION (b) (exact member
set) was also implemented in these files.

## The decision

1. **The comparator is bound at M = `8cb1cc151058c7da5f94b0d873c9842860faffe2`**, with these four files (sha256
   over each file's bytes at M). The director measured each one by `git show <rev>:<path> | shasum -a 256`, and it
   is byte-identical at M, at PR #1916's head `6075cea6b71a2e634ab5f405c1597510d66bcb6b`, and at origin/main
   `e6ffe2ca727e56cdaa9c8b7f8eeaff9fb55fd7b5`:

   | file | at A3 (`af09d830a`) | bound at M |
   |---|---|---|
   | `nd-unfolding/tests/test_ens_ll5d_b.py` | `3af4622a3e6c80c1…` | `eac710b52f83c0bb7624aa7922d1b721407211e66c681d7e8461ff2ff338cc9a` |
   | `nd-unfolding/ensemble/ens_ll5d_b.py` | `ef8da27061d64834…` | `220cdd8e16b5f7cf25a2077e10d1f1ff8e072eb7c56f67dbd539db4356e553b1` |
   | `nd-unfolding/ensemble/ens_capture.py` | `2cc1f3b94a2c9432…` | `4c03a4510d9b347b8a88f076a9693461018434cc225f9cfc3846e74767aaf7b5` |
   | `nd-unfolding/ensemble/ensemble_common.py` | `7e7d491253f45abe…` (not in A3's list) | `6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70` |

   `ensemble_common.py` joins the pin set, because `check_rerun` lives there.

2. **The basis is a TIGHTENING, shown in code**, in
   `state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/a3-comparator/`
   (`DELTA.md` and `test_a3_comparator.py`, merged through PR #1916, merge commit
   `37f32e99bdd3b526472479a250dc31033de39362`):
   - **Closure:** an AST comparison of every function reachable from the `rerun-check` route. Only
     `rerun_check_dir`, `ens_capture.rerun_check` and `check_rerun` changed, each by a committed diff. The CLI route
     is unchanged.
   - **Differential:** a 20-case matrix. HEAD PASS implies A3 PASS on every case. HEAD fails or refuses where A3
     passed a missing product, an extra product, both, or a symlinked product. That is A3 §6's own text ("exactly the
     roster's `.npz` products"), which A3's pinned bytes did not enforce.
   - **Mutants:** 12 of 12 killed after a passing baseline, on a clone.
   - **Re-measurement:** `test_a3_comparator.Delta` re-measures each sha, and an edited copy of the table fails.

3. **DECISION (b)'s launch condition 1 (exact member set) is met** by these bytes. Launch condition 2
   (`verify-verdict` as the only verdict source) is checked separately, at the `ll5d_b` GO.

4. **What binding does not do.** It authorizes no run and no NERSC contact. The `ll5d_b` launch still needs
   cov2d's fence at the merge commit, the GO request with the launch-script shas re-measured at that commit, and the
   director's GO.
