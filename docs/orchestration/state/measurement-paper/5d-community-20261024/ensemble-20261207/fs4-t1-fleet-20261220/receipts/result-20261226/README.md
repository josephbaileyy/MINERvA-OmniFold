# T1's readout (job 63918811): the report, and review's own calculation

**The report here is a copy with one field left out.** `g4.b.sigma_abs` held 153 numbers in cross-section units: absolute cross sections of an unpublished draft result. A sentence stands in its place. Everything else is the original, byte for byte.

| file | sha256 |
|---|---|
| the original report, not published | `330ebbcaf80d1c9fe35f67ff939d59166875f71365006644e11d8e520c849fd3` |
| `fs4t1-readout-main.public-copy.json.txt` | `1a3ea1bc509ca18fb2e93bded17ee979f40acbbb6205fcf1268e6b0941295515` |

- **The program:** `public_copy.py` made the copy. It takes out this one field and stops if anything else would change. Tests: `test_public_copy.py`.
- **Its name ends in `.json.txt`** so that `tools/registry/results_index.py` leaves it out. Otherwise, the index and the note's list of results would show its values, and some lanes mustn't know them yet. It can be renamed to `.json` and indexed once they may.
- **The other numbers:** fs4-readout looked at every number field of the report, at review's files and at the login steps' records of 26 December that come with this folder. They hold relative biases, percentages, ratios, counts and seeds. None of them is in cross-section units, and the absolute scale doesn't follow from them.

## review's calculation
- `ANSWER.md`, `recalc_t1_grades.py` and `output.txt` are review's files of 26 December, unchanged. review's program read the **original** report.
- fs4-readout ran the same program on the **copy** on 30 December. Only the report's path and checksum were changed in it. Its output is the same as `output.txt`, byte for byte.
- The program also needs two other files: T0's readout (sha256 `51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a`, on main in T0's records) and T1's manifest (sha256 `2061541be01ddf5da72576fac5638519fcc5a12cf3acd63665f81c4f8e51bd3b`, not published). So it can't be run from this repository alone.

The fetch's own records and the original report stay on the machine where the fetch ran.
