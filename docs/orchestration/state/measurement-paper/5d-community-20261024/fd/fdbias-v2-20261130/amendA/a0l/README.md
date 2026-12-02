# FDBIAS Amendment A, step A0-L: the local truth-adapter schema check (2026-12-02; for the director's binding; NOT RUN)

**By** limitation-resolver, under Amendment A rev 2 (bound `105d826a`, on main by #1634). The director ruled option (b)
on 2026-12-02: build A0-L as bound now, and scope a per-truth adapter package in parallel. **A0-L binds no retained set.**
Its verdict is HELD until the adapter package returns to the director.

| file | sha256 | what it does |
|---|---|---|
| `a0l.py` | `7f7e1c48ceb24cd10cf7ea79135db31865801db71cb1a8e0dc01d36d277f85ad` | For each of the 11 build truths it reads, from committed inputs only, three things: the weight model and ratio pin (from `fd_f0_regrade.TRUTHS`, `RATIO` and `HYP`); the committed file whose sha256 is that pin (found by hashing every tracked JSON file under `docs/orchestration/state` and `nd-unfolding`); and its `schema` field. It gives each truth a verdict of NATIVE, ADAPTER-I, ADAPTER-II, UNKNOWN-NOT-COMMITTED or REJECTED, against what `fd_1b_toys` runs unchanged, and gives each family a status. It opens no residual, no xsec array and no NERSC path. |
| `test_a0l.py` | `f1500c7e4536968b2f1041d40f2f622c72305fb7210d1e54983724718c707f10` | 11 tests, each with an expected value (`receipts/tests.txt`) |
| `mutants_a0l.py` | `33944bf6b57f97116f65d09b760fa312301e7387ea37a779dc7d196c1b313071` | 11 mutants, each killed by its own target class (`receipts/mutants.txt`) |

**Controls** (it refuses on any failure):
- C-CLEAN: no uncommitted tracked change.
- C-BLIND: the amendment is `105d826a`.
- C-PIN: `fd_1b_toys.py` `869a65c3…`, `s5n_pseudo.py` `8981f97b…`, `fd_f0_regrade.py` `0dfa722c…` and `pv-ladder/prep-SHA256SUMS` `29ac6b7c…`.
- C-CAP: the capability lines its verdicts rest on are present in the pinned sources:
  - `fd_1b_toys`'s fixed TRUTHS;
  - the `s5e-shape-ratio/1` check;
  - `truth_model`'s ("ratio_nd", 1.0);
  - `s5n_pseudo`'s `eavail_shape` branch.

**The verdicts:**
- **NATIVE:** nominal (r = 1), or a ratio_nd truth with schema `s5e-shape-ratio/1`. A1's driver supplies its own truth list and pin check in place of `truth_ratio`'s F1-only list.
- **ADAPTER-I:** an `eavail_shape` truth with schema `s5n-eavail-ratio/1`. `s5n_pseudo` has the weight, but `fd_1b_toys` doesn't route it.
- **ADAPTER-II:** an A7 truth whose hypothesis file is `s5p-coarse-ratio/1` or `s5p-fine-ratio/1`.
- **UNKNOWN-NOT-COMMITTED:** no tracked file carries the pin. Its name is resolved from `pv-ladder/prep-SHA256SUMS` if it is listed there, and A0-N reads it.

**Run:** `python3 -I a0l.py --out run/a0l.json`, once, on the clean committed tree, with the record committed before it is read.
