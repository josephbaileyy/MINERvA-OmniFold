# ENS1's single runs: the reading and its recalculation (single-runs-result-20261226)

By estimators, 26 December 2026, for the director. **Closed** to science, COVFIX, tune-generator and data-truth, and to bias-plan until its page of 30 December. Please pass nothing on to them.

**What was asked.** Where do the 96 single runs of ENS1's stage 2 lie, and where among them do the comparison run F and the average E lie? The rules were bound before any run was opened. They change no rule and no verdict: ENS1's outcome stays as recorded (`docs/orchestration/OUTCOME-20261109-ens1-stab-pass-bias-worse.md`).

**The order of steps, 26 December**
1. Rules bound by the director: `RULES.md`, 779f81fa….
2. Reading program read and approved by review: `program/read_runs.py`, 9120da40….
3. One read-only fetch, exit code 0: `../single-runs-fetch-20261226/`, logs in `receipts/`. The tar isn't in the repository, only its sha256 and size.
4. All six checks passed, then the numbers.
5. Recalculation by review.

| file | what it is |
|---|---|
| `ANSWER.md` | the answer, one page |
| `result.txt`, `result.json.txt` | all numbers, as the program wrote them |
| `RULES.md` | the rules |
| `program/` | the reading program and its 20 tests on made-up runs |
| `review/` | review's report, output, program and test |
| `receipts/` | the launcher's small logs, checked by cov2d (commit 80a4a5ee) |

**What the checks can't show.** November's two noise vectors come from the committed `ens1_stage2.json`; the runs behind them weren't fetched. review wrote its program after reading estimators', so only the code is independent.

**To run review's recalculation again:** `review/recalc-ens1.py` loads `review/recalc-five.py` (sha256 8f8a4dc129c88803b8cf2dd74900316dbe52357735ff7587143232bd74786cab) from its own folder for the map of the 16 cells, and stops if that file has another sha256. Both have to stay side by side, unchanged. It also needs the fetched tar, which isn't in the repository.

**To run it again:** `read_runs.py` expects two folders beside it: `in/` with `FILES.sha256`, `ens1_stage2.json` and `h2_definition.json`, and `nd-unfolding/` with the ten programs in its `PINS`, all as on main at f3913384. It stops if one of them has another sha256. The test also reads `RULES.md` from the hub.
