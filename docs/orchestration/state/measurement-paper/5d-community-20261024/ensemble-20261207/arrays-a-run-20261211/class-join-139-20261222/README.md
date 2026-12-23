# Class joins at definition 139 (eav139, 2026-12-22)

A class that was verified in parts gets its verdict here, from `../../class-verifier-20261209/class_join_roster139.py`. It
reads committed files only: each part's report, its roster and its part file, every one at the sha256 in the spec. It reads
no product and connects nowhere.

| class | spec | verdict | result |
|---|---|---|---|
| C_PL,5D, the run periods | `periods-join-spec.json` | `periods-join-verdict.json.txt` | PASS, 33 of 33 members in 2 parts |
| C_stat set A, the 2,000 bootstraps | `setA-join-spec.json` | `setA-join-verdict.json.txt` | PASS, 2,000 of 2,000 members in 4 parts |

- **The run periods' parts:** `periods139-centrals` (3 members, producer 2c96065956d59b29a1ec0e7c611d52536f92a785) and
  `periods139r-replicas` (30 members, producer a4fde1d9cae498d39161dd0478de95258db36c69, the KNOWN_ISSUES 113 fix). Each was
  verified once, so there is no second report to confuse them with.
- **Two code sets are expected for the run periods.** The class's rule allows them (`one_code` false), and the verdict names each part's.
- **Set A's parts:** its four batches, b1 to b50, b51 to b690, b691 to b1330 and b1331 to b2000. All have one producer,
  1a08792570e688c0ff428a5d0c57848559b49531, and one code set (`one_code` true). Batch 1 was verified twice, and both passed.
  The join uses the second report, `setA139-b1-second`, because the first lacks fields that the join compares.
- **The verdict's file name** ends in `.json.txt` for the reason given for the reports (CLASS-REPORT-TXT-1222).
- **To run a join again** from the repository's root, at any commit that holds these files:

```
python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/class_join_roster139.py \
  --spec docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/class-join-139-20261222/periods-join-spec.json \
  --expect-spec-sha256 095337bf3132ec59bb33d5c6eacee00f33658fc60c7a6f45079d54cc9bb0d073 --out NEW-FILE
```

For set A, use `setA-join-spec.json` with 9934a09039919f5cee51a4b75cad768cfb6d5893e6cf796f7588dd1bb6d8229a. Each exits 0 and
writes the same bytes, because a verdict holds no time and no host. `binding-delta.txt` lists the four pins that each spec
adds to `docs/orchestration/verify_hash_bindings.py`.
