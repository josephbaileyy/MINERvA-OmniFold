# Class joins at definition 139 (eav139, 2026-12-22)

A class that was verified in parts gets its verdict here, from `../../class-verifier-20261209/class_join_roster139.py`. It
reads committed files only: each part's report, its roster and its part file, every one at the sha256 in the spec. It reads
no product and connects nowhere.

| class | spec | verdict | result |
|---|---|---|---|
| C_PL,5D, the run periods | `periods-join-spec.json` | `periods-join-verdict.json.txt` | PASS, 33 of 33 members in 2 parts |

- **The parts:** `periods139-centrals` (3 members, producer 2c96065956d59b29a1ec0e7c611d52536f92a785) and
  `periods139r-replicas` (30 members, producer a4fde1d9cae498d39161dd0478de95258db36c69, the KNOWN_ISSUES 113 fix). Each was
  verified once, so there is no second report to confuse them with.
- **Two code sets are expected here.** The class's rule allows them (`one_code` false), and the verdict names each part's.
- **The verdict's file name** ends in `.json.txt` for the reason given for the reports (CLASS-REPORT-TXT-1222).
- **To run it again** from the repository's root, at any commit that holds these files:

```
python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/class_join_roster139.py \
  --spec docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-run-20261211/class-join-139-20261222/periods-join-spec.json \
  --expect-spec-sha256 095337bf3132ec59bb33d5c6eacee00f33658fc60c7a6f45079d54cc9bb0d073 --out NEW-FILE
```

It exits 0 and writes the same bytes, because the verdict holds no time and no host. `binding-delta.txt` lists the four pins
this spec adds to `docs/orchestration/verify_hash_bindings.py`.

Set A (C_stat set A) is joined here too once its batch 4 is verified.
