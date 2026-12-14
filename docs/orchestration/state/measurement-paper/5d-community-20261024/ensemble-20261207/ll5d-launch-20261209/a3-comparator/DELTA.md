# The A3 comparator at M: what changed since A3's pins, and why HEAD's verdict is A3's or stricter

A3 (`LL5D-AMENDMENT-A3-NEWPINS.md:227-228`, rev 4.3) pins the comparator's tests and the comparator at commit
`af09d830a`. At M those files differ. This file names their bytes at M and the evidence that the change is a
TIGHTENING. The director binds it in a decision; nothing here binds it.

## The bytes at M

M = `51a59f1aeba5fb9aa86e143935c231d4cb259fb5`. Each sha256 is over the file's bytes at M; `test_a3_comparator.Delta` re-measures them against the
checkout and fails on any difference.

| file | at A3 (`af09d830a`) | at M |
|---|---|---|
| `nd-unfolding/tests/test_ens_ll5d_b.py` | `3af4622a3e6c80c177783e769313a6380ef14715c17f5402540b334e1f3a92e2` | `155cac8a75b80fb9f749b9c857409a9368207a2a94854b9af362e60b0a7f1ef8` |
| `nd-unfolding/ensemble/ens_ll5d_b.py` | `ef8da27061d648343826f5b3efba17a09c928158273d2694f9dd6131f02d365b` | `5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f` |
| `nd-unfolding/ensemble/ens_capture.py` | `2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f` | `5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f` |
| `nd-unfolding/ensemble/ensemble_common.py` | `7e7d491253f45abea14b02c7d423e3905b761dd98a9c72e1a0602e175e81fa25` | `6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70` |

`ensemble_common.py` is not in A3's pin list; it joins the pin set because `check_rerun`, which decides the
comparison, lives there (the director, 2026-12-09).

## M moved (2026-12-12, the limitation-resolver lane; ops KNOWN ISSUE "x:main red: a3-comparator")

M was `8cb1cc151058c7da5f94b0d873c9842860faffe2`. Four later commits changed `test_ens_ll5d_b.py`, `ens_ll5d_b.py`, `ens_capture.py`: `b83300e87` (2026-12-10T02:12Z, "[fix] ens_capture: the producer root is explicit (dirs.root -> mods["_…"); `200bc4aa6` (2026-12-11T22:54Z, "[fix] ensemble wrappers: shared-input reads through O_NOATIME (LL5D re…"); `17bcf0491` (2026-12-11T23:38Z, "[fix] noatime narrowed to ens_capture (the director's ruling B); pilot…"); `51a59f1ae` (2026-12-11T23:53Z, "[fix] read 2 (closure, MEDIUM): census plain-hash control, S9 refusal …"). The ACTIVE `ll5d_login.sh`
was re-pinned to the resulting bytes (its `bound.sha256` block), and the checkout row of `Delta` went red on main.
M is now `51a59f1ae`, the last commit on the four files (`git log 8cb1cc15..main` over them). The rerun-check
route is unchanged by these commits: on main, `Closure` passes with the same three committed `expected/*.diff`, and
`Fixtures` and `Differential` pass. `Delta` now also requires that every file the login deploys sits at M at the
login's own pin, so the table cannot again name bytes the deploy no longer runs.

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
