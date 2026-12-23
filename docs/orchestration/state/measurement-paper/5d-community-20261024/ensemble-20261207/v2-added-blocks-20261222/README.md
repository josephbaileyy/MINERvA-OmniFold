# C_resp and the run-period block of the version-2 result, on the 16 reporting cells

Owner: ens-build, 2026-12-22. **Status: code and synthetic tests. It holds no version-2 number and has read no real product.**

| file | what |
|---|---|
| `nd-unfolding/v2_cresp.py` | C_resp. It runs version 1's `build_cresp.main` unchanged and gives it the version-2 pins, taken from committed records |
| `nd-unfolding/v2_run_periods.py` | the run-period block, written in version 1's 5B readout form (`fd-ct-5b-periods/1`) |
| `nd-unfolding/tests/test_v2_cresp.py`, `test_v2_run_periods.py` | the tests |
| `mutants_v2_added_blocks.py`, `mutants-run1.txt` | the mutation run: 48 mutants, all killed, one of them after its test was extended |
| `mutants-run2-parts.txt` | the run periods' members were then split into two classes: the 23 mutants on those lines, all killed. With them the script has 68 |
| `mutants-run3-periods139r.txt` | all 68 again, after the test began to read `periods139r`'s real table: all killed (2026-12-22T19:40:31Z to 2026-12-22T19:42:57Z, with `OPENBLAS_CORETYPE=Zen`). Its first lines give the sha256 of each file tested. The run periods' test was made stricter after a review (PR #2676). That only added conditions, so of the mutants only `table of the old class` was run again: killed |
| `mutants-run4-code-record.txt` | 2026-12-23, after the correction below: the 26 mutants of the two parts' checks, three of them new: all killed. For the others, run 3 stands, on the version before |
| `trial_end_to_end.py`, `trial_end_to_end.txt` | the chain on made-up files: assembler, converter to version 1's layout, C_resp, run periods |

From `nd-unfolding`:

    python3 -I -B v2_run_zen.py v2_cresp.py       --inputs INPUTS.json --expect-inputs-sha256 SHA --out-dir NEW_DIRECTORY
    python3 -I -B v2_run_zen.py v2_run_periods.py --inputs INPUTS.json --expect-inputs-sha256 SHA --out NEW.json

On this machine every real run goes through `nd-unfolding/v2_run_zen.py`, and the receipt quotes the lines it prints about the
processor setting. Its record is in `../v2-projection-20261222/zen-20261222/`.

Each program's docstring lists the keys of its inputs file.

## How the results are tied to version 1's

- **C_resp:** on the same synthetic products, every array and every readout number equals version 1's exactly.
- **Run periods:** the test runs version 1's own reader (`fd_ct_periods.py`) on its synthetic directory, then gives the same
  unfolds and truths to this program. Every shared number agrees to 1e-12.

## A correction before the first real run (2026-12-23)

The run-period program would have refused all 33 real members. A real product records ten producer files and its estimator
(`candidate` R with 400 trees and 31 leaves); the program expected eight files and nothing else, and the made-up products had that form
too. It now expects exactly what the real ones record, and is as strict as before: the ten files must be the table's, and the
estimator must be R. A test pins the sha256 of the real records. With the correction, `load_members` and `load_truths` accept the
real files: 33 members and three truths, read on 2026-12-23. That run formed no cell value.

## What is refused

- An assembly that isn't the converter's output for this definition, from the named version-2 file.
- For C_resp, a class manifest that its run record doesn't certify, 11 of 11.
- For the run periods, a class that its verifier didn't pass, or that isn't exactly the 33 declared members.
- **The 30 old run-period replicas.** `periods139` made them at producer `2c960659`, without the fix of KNOWN_ISSUES 113, and
  `periods139r` reruns them at `a4fde1d9`. The 3 centrals stay `periods139`'s. An old replica is refused in three ways: its
  table is another class's, that table names another producer, and the product's own code digests aren't the new table's
  (`s5n_pseudo.py`, `s5c_pseudo.py` and `s5c_unfold.py` differ).
- A member made from other input files than its table names.
- A period's truth that is missing, that was made from another input than that period's members, or that another version of
  the truth tool wrote.

## The two run-period classes

The inputs file has one table, manifest and class report for the centrals and one of each for the replicas, plus the verdict
that joins them. The reports are `ensemble-class-verify-part/1` and the verdict `ensemble-class-join-verdict/1`, both
eav139's (`../class-verifier-20261209/class_join_roster139.py`). The verdict must be a pass of all 33
members, made of exactly these two reports, each at its producer commit.

One test reads both real tables, `arrays-a-periods139.json` and `arrays-a-periods139r.json`. The 30 replicas have the same
input files in both. Of the 11 producer files that each table names, three differ: `s5n_pseudo.py`, `s5c_pseudo.py` and
`s5c_unfold.py`. Each table is refused in the other's place.

## The order of the real runs

C_resp, then 5A, then the run periods with the 5A readout, then the audit (infra-247's order, 2026-12-22). `readout_5a` may be
null in the inputs file. The comparison with 5A is then left out, and nothing else changes.

- **Exposure shares** come from the committed definition 135 readout. The definition 139 inputs were patched from the same
  dumps, and their check records name the same flux files and POT
  (`docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub/out/lane0/out/check_P*/`).
- **Only the 16 cells.** They are unions of whole fine cells, so the fine-grid truths are enough. A projection onto MINERvA's
  p_T edges needs the split truths of `period-truth-union-20261222`, and this program doesn't read those.
