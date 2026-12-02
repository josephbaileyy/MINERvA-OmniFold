# FDBIAS Amendment A, step A0-L v2: the local truth-adapter schema check (2026-12-02; for round-2 reads; NOT RUN)

**By** limitation-resolver, under Amendment A rev 2 (bound `105d826a`, on main by #1634) and the director's rulings of
2026-12-02. **A0-L binds no retained set.** Its verdict is HELD until the adapter package returns to the director.

**v1 and why v2.** v1 (`a0l.py` 7f7e1c48) ran once, as record b5d82620 (`run/`). Its verdicts stand. Its lookup hashed
the bytes of every tracked JSON under two roots, so its "opens no residual" was false as written (see `run/ERRATUM.md`).
v2 reads only an allowlist through `../manifest/readset.py`. Its one re-run waits for the director's fresh GO, and goes
in a new run directory, superseding b5d82620. v1's code was replaced at the same paths. Its bytes are in git at
b00fac6e (`a0l.py` 7f7e1c48, `test_a0l.py` f1500c7e, `mutants_a0l.py` 33944bf6). Its receipts stay unchanged as
`receipts/tests.txt` and `receipts/mutants.txt`, SUPERSEDED-BY `receipts/tests-v2.txt` and `receipts/mutants-v2.txt`.

| file | sha256 | what it does |
|---|---|---|
| `a0l.py` | `81a503d4afa80dfb3088ec24bb6b0794062d7aed9d862c501a61754a8fd2d4b8` | For each of the 11 build truths: the weight model and ratio pin (from `fd_f0_regrade`), the manifest's ratio file read with `git show <HEAD>:` and hashed against the pin, and its `schema` parsed from those same bytes. A verdict per truth (NATIVE, ADAPTER-I, ADAPTER-II, UNKNOWN-NOT-COMMITTED, REJECTED) and a status per family. The record lists the read set, which must equal the allowlist, each file read once. |
| `test_a0l.py` | `70f167e92e131871a79aad864e1e7afdcc7e205f5abfe319c18c461ae7969ec5` | 20 tests, each with an expected value (`receipts/tests-v2.txt`). Covered: the full survey result; the exact read set; no denied prefix; COVFIX-DECLARATION.md and any covfix reads/ absent; a guard that fails any direct `open()` outside the interpreter's trees (outside-repo reads included); specific refusal messages. |
| `mutants_a0l.py` | `2684992007b3a93058a8e28dbb0fe264f8cd03f71d969c432cec16809f49b71b` | 33 mutants, each killed by its named target test (`receipts/mutants-v2.txt`) |

**Controls** (it refuses on any failure; every byte comes from one commit through readset):
- C-CLEAN: no uncommitted tracked change, checked at the start and again at the end, together with an unchanged HEAD.
- C-BLIND: the amendment is `105d826a`.
- C-PIN:
  - `fd_1b_toys.py` `869a65c3…`, `s5n_pseudo.py` `8981f97b…`, `fd_f0_regrade.py` `0dfa722c…`;
  - `s5e_candidate.py` `bda8c48c…` and `s5e_deform.py` `6726ff99…`, the native install that makes W2 and W3 native;
  - `pv-ladder/prep-SHA256SUMS` `29ac6b7c…`;
  - `readset.py`;
  - the ratio manifest `c44a1d75…`.
- C-CAP: the capability lines, checked in the pinned bytes:
  - `fd_1b_toys`'s fixed TRUTHS, `s5e-shape-ratio/1` check, ("ratio_nd", 1.0) and `s5e_candidate.install(CONFIG)`;
  - `s5n_pseudo`'s `eavail_shape` branch;
  - `s5e_candidate`'s call of `install_ratio_truth`;
  - `s5e_deform`'s `install_ratio_truth`, its `ratio_nd` branch and its `s5e-shape-ratio/1` check.

**The verdicts:** as v1, except that a nominal entry carrying a ratio pin is REJECTED.

**Run (only on the director's fresh GO):** `python3 -I a0l.py --out run-2/a0l.json`, once, on the clean committed tree,
with the record committed before it is read.
