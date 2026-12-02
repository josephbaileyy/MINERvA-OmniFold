# FDBIAS Amendment A, step A0-L v2.1: the local truth-adapter schema check (2026-12-02; for round-3 reads; NOT RUN)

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
| `a0l.py` | `62987578d20e485a8bb4c9d5b44acfe74ef70736254c6f0d510138072fa80f47` | For each of the 11 build truths: the weight model and ratio pin (from `fd_f0_regrade`), the manifest's ratio file read with `git show <HEAD>:` and hashed against the pin, and its `schema` parsed from those same bytes. A verdict per truth (NATIVE, ADAPTER-I, ADAPTER-II, UNKNOWN-NOT-COMMITTED, REJECTED) and a status per family. The record lists the read set, which must equal the allowlist, each file read once. |
| `test_a0l.py` | `d5737e290e406c5e034ee34a9a0c08f7c0e3fb808cf155261afe698971cbc1da` | 51 tests, each with an expected value (`receipts/tests-v2.txt`). A refusal test turns any other exception into a failure. Covered: the fail-closed AST evaluator of fd_f0_regrade (one test per forbidden node kind, a drift test against the production import, and a check that A0-L never imports fd_f0_regrade); nominal judged by label, model and pin through survey(); the full per-truth record (model, schema, pin, verdict); end-of-run C-CLEAN and HEAD; log == allow; manifest-vs-regrade pin agreement; a guard that also covers os.open and subprocess argv; a Boundary class that asserts the read boundary directly, without run(): the exact static allowlist, in-repo paths only, one test per denylist family, and survey() reading only the manifest's ratio paths; the full survey result; the exact read set; no denied prefix; COVFIX-DECLARATION.md and any covfix reads/ absent; a guard that fails any direct `open()` outside the interpreter's trees (outside-repo reads included); specific refusal messages. |
| `mutants_a0l.py` | `9b6d604d5cb53605b75cd59b07f12fc3c60aa717d75fdde2dae9710f2e2c76b0` | 50 mutants, each killed by an assertion failure (never an error) of its named target test (`receipts/mutants-v2.txt`). The 15 boundary mutants (allowlist, outside-repo and the 10 denylist families) are also run with the Survey class skipped, and their target still fails, so no kill depends on run() completing. |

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
