# The A3 comparator at M: what changed since A3's pins, and why HEAD's verdict is A3's or stricter

A3 (`LL5D-AMENDMENT-A3-NEWPINS.md:227-228`, rev 4.3) pins the comparator's tests and the comparator at commit
`af09d830a`. At M those files differ. This file names their bytes at M and the evidence that the change is a
TIGHTENING. The director binds it in a decision; nothing here binds it.

## The bytes at M

M = `8cb1cc151058c7da5f94b0d873c9842860faffe2`. Each sha256 is over the file's bytes at M; `test_a3_comparator.Delta` re-measures them against the
checkout and fails on any difference.

| file | at A3 (`af09d830a`) | at M |
|---|---|---|
| `nd-unfolding/tests/test_ens_ll5d_b.py` | `3af4622a3e6c80c177783e769313a6380ef14715c17f5402540b334e1f3a92e2` | `eac710b52f83c0bb7624aa7922d1b721407211e66c681d7e8461ff2ff338cc9a` |
| `nd-unfolding/ensemble/ens_ll5d_b.py` | `ef8da27061d648343826f5b3efba17a09c928158273d2694f9dd6131f02d365b` | `220cdd8e16b5f7cf25a2077e10d1f1ff8e072eb7c56f67dbd539db4356e553b1` |
| `nd-unfolding/ensemble/ens_capture.py` | `2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f` | `4c03a4510d9b347b8a88f076a9693461018434cc225f9cfc3846e74767aaf7b5` |
| `nd-unfolding/ensemble/ensemble_common.py` | `7e7d491253f45abea14b02c7d423e3905b761dd98a9c72e1a0602e175e81fa25` | `6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70` |

`ensemble_common.py` is not in A3's pin list; it joins the pin set because `check_rerun`, which decides the
comparison, lives there (the director, 2026-12-09).

## What changed, and why it is a tightening

A3 rev 4.1 §6 (`68bd197cf`, `LL5D-AMENDMENT-A3-NEWPINS.md:242-243`; rev 4.3 line 292) requires that "each output
directory holds exactly the roster's `.npz` products, with no product missing or extra". The bytes A3 pinned were
looser than that text: on the differential matrix below, A3's comparator PASSES a manifest product missing, an extra
product, both, and a symlinked product. At M the first three FAIL and the symlinked product is refused.

Evidence (`a3-comparator/`), with A3's modules executed from their git bytes, never from a checkout:
- **The closure** (`test_a3_comparator.Closure`): every function reachable from `main`'s `rerun-check` route is
  compared by AST between A3 and HEAD. Only `ens_ll5d_b.rerun_check_dir`, `ens_capture.rerun_check` and
  `ensemble_common.check_rerun` changed, each by its committed `expected/*.diff`. The added functions
  (`ens_capture.rerun_member_set`, `ensemble_common.per_run_presence`, `ensemble_common._has`) are reached only
  through changed ones, no unchanged function calls a changed one, and the CLI route is unchanged. A missing
  `af09d830a` FAILS the test; it never skips.
- **A3's own tests** (`Fixtures`): A3's pins-pair test passes on both comparators; the member-set test fails on A3's.
- **The differential** (`Differential.test_the_matrix`, 20 cases): the verdicts are identical except for a missing
  product, an extra product, both, and a symlinked product, where HEAD FAILS or refuses. HEAD PASS implies A3 PASS on
  every case. Only "identical" and "per-run values differ" pass.
- **Mutants** (`mutants-a3.txt`): 12 of 12 killed after a passing baseline, on a clone, never the live tree.
