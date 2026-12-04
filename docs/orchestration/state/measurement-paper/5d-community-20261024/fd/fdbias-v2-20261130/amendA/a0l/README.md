# FDBIAS Amendment A, step A0-L v2.2: the local truth-adapter schema check (2026-12-03; RUN once, as run-2)

## v2.3: closure_nuwro classified ADAPTER-III (DRAFT, NOT RUN, NOT BOUND; package v2.3 step 4)

**By** limitation-resolver, 2026-12-04, under the director's rulings of that day ((5): the verdict is an A0-L v2.3
re-run with the ADAPTER-III class, local and read-only, on the director's GO naming the launcher sha). run-2 stays as
the record of v2.2.

| file | sha256 | what changed |
|---|---|---|
| `a0l.py` | `937c5e23cbd9c77dea5a3039dd990eceb1bf4108a0196e26c2a4d71fe59c65a4` | ADAPTER-III = model closure with schema pvl-ratio/1; `MANIFEST_SHA256` → manifest v2.3 `33cf9d5f`; `pvl_lib.py` (`f8a7d2c2…`) added to CODE_PINS, with two C-CAP needles (`RATIO_SCHEMA = "pvl-ratio/1"`, `def row_weight(gen, names, ratio, pass_truth):`); `sums_name` is recorded for every pinned truth found in the prep sums (so closure_nuwro keeps `ratios/L-5D-PV/nuwro.json`, as Amendment A requires of A0-L, now that it has a committed path); the record's schema is `fdbias-a0l/3`. |
| `test_a0l.py` | `d00ce3338621d2333d87ae5dd16fb67b3be1bfe66adbabe79cf5b1a707b02b8d` | closure_nuwro expected as (closure, pvl-ratio/1, `38e47eb6…`) → ADAPTER-III; NuWro still HAS-NATIVE-MEMBER (W3); the static allowlist gains `pvl_lib.py`; three classify cases and a family assertion added; the record's schema `fdbias-a0l/3` asserted; a C-CAP test for the pvl loader; the read set's count is 10 + 10. |
| `mutants_a0l.py` | `e5dc42123fa6c4ada8e3032a718b2a419caec96f9a8879d4b41a48acab927eb4` | Five ADAPTER-III mutants; `classify-default-native` re-pointed to the new last branch; a baseline per pass; the round-2 runner rule (below). 88 mutants. |
| `test_mutant_runner.py` | `d88ff3e915ccd56df4e39c369dddc4b9db0e945d82160d624d647071cea34260` | New: 7 tests of the runner's verdicts, including each pass's own baseline count and round 2. |

**Runner rule, round 3** (read v23-1, findings 11 and 12; the director's rulings of 2026-12-04). Every mutant
and baseline run goes through `../unittest_json_shim.py`, which runs the test file (imported, never as __main__) and
writes its exact result as JSON: testsRun and the failing and erroring test ids. `../mutant_verdicts.py` judges each run
on that result, never on stderr text. A run is INVALID, and the campaign stops (exit 3), on: "No space left on device"
or "Disk quota exceeded" anywhere in either stream (no bare token); an exception line `^[\w.]+: \[Errno (-?\d+)\]`
with an infrastructure errno (by symbolic name: EIO, ENOMEM, ENFILE, EMFILE, EFBIG, ENOSPC, EROFS, ENOBUFS, EDQUOT,
EAGAIN) or a negative one, while any other errno line counts nowhere; a missing or malformed result, a testsRun other
than the baseline's, or a return code other than 0 or 1 (a signal included); an ERROR of the named target; free bytes
below 2 GiB or free inodes below 100 000 at any 0.5 s sample; the deadline (600 s per run: each runner cites its measured
baseline wall, three times which is below that floor); or an OSError while preparing or running. A kill is the named
target in the parent's failures. The baseline passes the same checks on both streams; the campaign refuses to start
below 30 GiB or 100 000 inodes free. Limits: a fill that comes and goes between two samples; an infrastructure ENOENT or
EACCES that fails a named test would be credited as a kill. `../test_mutant_verdicts.py` (14 tests) runs real child
processes for the deadline, a signal after a printed tally, and an embedded child FAIL header.

`../adapters/fdbias_core.py` re-pins `a0l.py` (it compiles A0-L's AST evaluator from those bytes).

**By** limitation-resolver, under Amendment A rev 2 (bound `105d826a`, on main by #1634) and the director's rulings of
2026-12-02. **A0-L binds no retained set.** Its verdict is HELD until the adapter package returns to the director.

**v1 and why v2.** v1 (`a0l.py` 7f7e1c48) ran once, as record b5d82620 (`run/`). Its verdicts stand. Its lookup hashed
the bytes of every tracked JSON under two roots, so its "opens no residual" was false as written (see `run/ERRATUM.md`).
v2 reads only an allowlist through `../manifest/readset.py`. Its one re-run is **run-2** (`run-2/`, record b179fb3f; the
director's GO of 2026-12-03; launcher `launch-a0l-run2.sh` e36871ba; head f486d006; rc 0). **b5d82620 is SUPERSEDED-BY
run-2** (`run/SUPERSEDED-BY.md`). run-2's read set is exactly the 18 allowlisted git objects, each read once. Every
truth's verdict and every family's status equal v1's. v1's code was replaced at the same paths. Its bytes are in git at
b00fac6e (`a0l.py` 7f7e1c48, `test_a0l.py` f1500c7e, `mutants_a0l.py` 33944bf6). Its receipts stay unchanged as
`receipts/tests.txt` and `receipts/mutants.txt`, SUPERSEDED-BY the v2 receipts (`receipts/tests-v2.txt`, `receipts/mutants-v2.txt`),
which are in turn SUPERSEDED-BY the v2.2 receipts (`receipts/*-v2.2.txt`, round 4's inputs) and then by the final
receipts (`receipts/*-v2.2-final.txt`), all recording one head with the adapter and manifest receipts.

| file | sha256 | what it does |
|---|---|---|
| `a0l.py` | `937c5e23cbd9c77dea5a3039dd990eceb1bf4108a0196e26c2a4d71fe59c65a4` | For each of the 11 build truths: the weight model and ratio pin (from `fd_f0_regrade`), the manifest's ratio file read with `git show <HEAD>:` and hashed against the pin, and its `schema` parsed from those same bytes. A verdict per truth (NATIVE, ADAPTER-I, ADAPTER-II, UNKNOWN-NOT-COMMITTED, REJECTED) and a status per family. The record lists the read set, which must equal the allowlist, each file read once. v2.2 (F7): the evaluator (`EVALUATOR`, self-contained) refuses any statement other than a name's one plain assignment that changes HYP, RATIO or TRUTHS, TRUTHS before RATIO, an undefined RATIO key and an unhashable key; the adapter core compiles exactly these definitions from this file's verified bytes. Round 4 (G1): the scanner is fail-closed. Stores and method calls are checked at the root of any chain, anywhere, and any non-plain binding of the names is refused. At module level, any other read of the names, and calls of globals/vars/locals/exec/eval/compile/setattr/delattr/__import__ or of local functions, are refused; the `__main__` block (exactly `==`) is not scanned; order is by statement position. Last pass (G1b): only a function's or lambda's body is deferred; top-level statements, module-level bare-name calls and decorators are allowlisted to the forms fd_f0_regrade uses, as measured (`../reads/round4/CLOSURE-GB.md`). C-CLEAN covers `CLEAN_PATHSPECS` only (G2). |
| `test_a0l.py` | `d00ce3338621d2333d87ae5dd16fb67b3be1bfe66adbabe79cf5b1a707b02b8d` | 88 tests, each with an expected value (`receipts/tests-v2.2-closure.txt`). A refusal test lets any other exception propagate as an ERROR, which the runner never credits. v2.2 adds one test per F7 refusal, and a survey test under the guard with AGENTS.md allowlisted, so only the read-log comparison can catch an extra read. The guard now checks git's repo, verb and revision/path, and every `os.open`, by realpath. Covered: the fail-closed AST evaluator of fd_f0_regrade (one test per forbidden node kind, a drift test against the production import, and a check that A0-L never imports fd_f0_regrade); nominal judged by label, model and pin through survey(); the full per-truth record (model, schema, pin, verdict); end-of-run C-CLEAN and HEAD; log == allow; manifest-vs-regrade pin agreement; a guard that also covers os.open and subprocess argv; a Boundary class that asserts the read boundary directly, without run(): the exact static allowlist, in-repo paths only, one test per denylist family, and survey() reading only the manifest's ratio paths; the full survey result; the exact read set; no denied prefix; COVFIX-DECLARATION.md and any covfix reads/ absent; a guard that fails any direct `open()` outside the interpreter's trees (outside-repo reads included); specific refusal messages. |
| `mutants_a0l.py` | `e5dc42123fa6c4ada8e3032a718b2a419caec96f9a8879d4b41a48acab927eb4` | 83 mutants, each killed by an assertion failure (never an error) of its named target test (`receipts/mutants-v2.2-closure.txt`). `outside-via-readset` was retired in v2.2 (the director, 2026-12-02): its only possible kill was readset's own refusal, which `mutants_readset.py` mutates and kills (`outside-check-gone`, `outside-allows-tilde`); `outside-direct-ibucov-data` still covers the direct route. The 14 boundary mutants (allowlist, outside-repo and the 10 denylist families) are also run with the Survey class skipped, and their target still fails, so no kill depends on run() completing. |

**Controls** (it refuses on any failure; every byte comes from one commit through readset):
**The v2.2 controls (run-2's record; v2.3 re-pins the manifest to `33cf9d5f` and adds the two pvl_lib C-CAP needles, above):**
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

**Run (done, once):** `python3 -I a0l.py --out run-2/a0l.json` on the clean committed tree at f486d006, through
`run-2/launch-a0l-run2.sh` (e36871ba: fail-closed gates on the GO head, a clean tree and the a0l.py and readset.py shas;
`env -i`; `nice -n 10`). The record was committed (b179fb3f) before it was read.
