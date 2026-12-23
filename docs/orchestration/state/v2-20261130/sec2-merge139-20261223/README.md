# The merge rule of the sixteen cells at 139.57 MeV

**The rule gives the same sixteen cells at a pion mass of 139.57 MeV as at 135 MeV, by the same 12 merges in the same order.** So Section 2 doesn't change. PRELIMINARY; simulation only.

Joseph asked for the check, and the director fixed beforehand what follows from each result (SEC2-MERGE-139-1223). Made by note-exec on 2026-12-23.

- **Program:** `nd-unfolding/pv-ladder/h2_merge_139.py`, sha256 `883abfe9a1521895aafabb52734530c93f8d7bbb9b739dab2156ebdd484d1b03`, at commit `e65d04e9a5b93e1f77212298b3852d2cb8abda1a`. It calls the committed `merge()` and
  `stats_from_rows()` of `h2_definition.py` as they are. The director read it before the run. It ran once at each mass, and no other setting was tried.
- **Control:** `control_135.json`, sha256 `0c73626185d77a89caf318fdb7bc5646524bde1166a4902f9abe684bbacd96ae`. The 135 MeV event file (sha256 `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f`) gives the committed cells,
  merges and map again, and every number to 1e-9.
- **Result:** `sec2_merge_139.json`, sha256 `85658b2f30dcb418b7a2e361b66663a89dbbb9676ddea0838010f135a4ca8e6e`, from the 139.57 MeV event file (sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`).
- **Read later:** both outputs were committed (`89a51c7572de36441c93c5c363eb46a411783442`) before anyone read them. `run.txt` is what the runs printed.
- **Arrays opened:** six in each file, all simulated.
- **The map of the fine cells** has the committed sha256, `930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c`. Boxes 2, 6, 10 and 14 are not reported, as before.

## How close the rule came to choosing otherwise, at 139.57 MeV

- **Which neighbor to join:** the best union is ahead of the runner-up by at least 0.161 in purity (merge 10).
- **Whether to merge:** no purity on the way is closer to the threshold of 0.1 than 0.0196. That is boxes 17 and 19 together, at 0.0804, which are then merged.
- **Whether a box is reported:** no yield is closer to the support limit than 45% of it (box 17).
- **Which box goes first:** the closest call is 0.0015 in purity, between boxes 1 and 21 at merge 4. This decides only the order of the two.

## The merges

Purity is the bin purity. The last column is the lead over the runner-up in the purity of the union, at 139.57 MeV; box 19 has only one neighbor left when its turn comes.

| merge | box | joins | purity, 135 | purity, 139.57 | of the union, 135 | of the union, 139.57 | lead |
|---|---|---|---|---|---|---|---|
| 1 | 25 | 24 | 0.0069 | 0.0070 | 0.5839 | 0.5856 | 0.514 |
| 2 | 11 | 15 | 0.0117 | 0.0118 | 0.4458 | 0.4458 | 0.414 |
| 3 | 9 | 8 | 0.0281 | 0.0286 | 0.8456 | 0.8467 | 0.573 |
| 4 | 1 | 0 | 0.0349 | 0.0354 | 0.7142 | 0.7156 | 0.444 |
| 5 | 21 | 23 | 0.0369 | 0.0369 | 0.6948 | 0.6945 | 0.312 |
| 6 | 3 | 7 | 0.0409 | 0.0412 | 0.7154 | 0.7154 | 0.656 |
| 7 | 27 | 31 | 0.0512 | 0.0515 | 0.7795 | 0.7795 | 0.698 |
| 8 | 26 | 30 | 0.0655 | 0.0660 | 0.3122 | 0.3122 | 0.234 |
| 9 | 29 | 28 | 0.0740 | 0.0738 | 0.4759 | 0.4734 | 0.178 |
| 10 | 18 | 16 | 0.0750 | 0.0755 | 0.5097 | 0.5116 | 0.161 |
| 11 | 19 | 17 | 0.0793 | 0.0798 | 0.0799 | 0.0804 | none |
| 12 | 17, 19 | 21, 23 | 0.0799 | 0.0804 | 0.7189 | 0.7189 | 0.225 |

## The cells

The 139.57 MeV purities are those of the recount (`../sec2-139-20261223/`).

| cell | boxes | purity, 135 | purity, 139.57 |
|---|---|---|---|
| R00 | 0, 1 | 0.7142 | 0.7156 |
| R01 | 3, 7 | 0.7154 | 0.7154 |
| R02 | 4 | 0.3921 | 0.3889 |
| R03 | 5 | 0.2741 | 0.2735 |
| R04 | 8, 9 | 0.8456 | 0.8467 |
| R05 | 11, 15 | 0.4458 | 0.4458 |
| R06 | 12 | 0.4545 | 0.4502 |
| R07 | 13 | 0.3065 | 0.3058 |
| R08 | 16, 18 | 0.5097 | 0.5116 |
| R09 | 17, 19, 21, 23 | 0.7189 | 0.7189 |
| R10 | 20 | 0.3826 | 0.3806 |
| R11 | 22 | 0.3187 | 0.3184 |
| R12 | 24, 25 | 0.5839 | 0.5856 |
| R13 | 26, 30 | 0.3122 | 0.3122 |
| R14 | 27, 31 | 0.7795 | 0.7795 |
| R15 | 28, 29 | 0.4759 | 0.4734 |
