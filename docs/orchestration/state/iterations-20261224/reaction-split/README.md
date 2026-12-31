# Split by reaction type: rules and the check before the job
science, 28 December 2026. **No job was run and no event file was opened.** SPLIT-RULES.md was bound on 27 December (584d4108). Its own check, made first, ended the test: SPLIT-POWER.md.

| file | what it is |
|---|---|
| SPLIT-RULES.md | the bound rules, unchanged |
| SPLIT-POWER.md | the check and its outcome |
| power_bound.py, power_shares.py, share_bound.py | the programs |
| power-bound-vf.txt, power-bound-cpl.txt, power-shares.txt, share-bound.txt | their output at 135 MeV, with (vf) and without (cpl) the scaling |
| power-shares-139.txt, share-bound-139.txt | their output at 139.57 MeV, PRELIMINARY |
| mec_factor.py, mec-factor.txt | the range of the factor for 2p2h with our own uncertainty in it (first 139.57, then 135 MeV) |
| REVIEW-split-power.md, REVIEW-split-power-2.md, power-own.py | the second reader's pages (135 MeV; then 139.57 MeV and mec_factor.py) and own program |

**To repeat it:** copy these committed files into one folder under the names on the left, then run `python -I power_bound.py FOLDER vf`, `python -I power_shares.py FOLDER` and `python -I share_bound.py FOLDER`. power_shares.py needs power_bound.py beside it. All paths are below docs/orchestration/state/; A = measurement-paper/5d-community-20261024/fd, B = v2-5d-own-weights-20261227/fd, C = measurement-paper/phase1.

| name | 135 MeV | sha256 | 139.57 MeV | sha256 |
|---|---|---|---|---|
| vf-cells.csv | A/with-vf/deposit-candidate/cells.csv | 51dd7a7ec232 | B/with-vf/deposit-candidate/cells.csv | aac9e77eeaab |
| vf-cov.csv | A/with-vf/deposit-candidate/covariance.csv | 6d48cb98f507 | B/with-vf/deposit-candidate/covariance.csv | 0a11564d748e |
| cpl-cov.csv | A/with-cpl/deposit-candidate/covariance.csv | 76730c5b7143 | B/with-cpl/deposit-candidate/covariance.csv | d4e25a6a8c65 |
| vf-pred.json | A/with-vf/deposit-candidate/predictions-reference.json | b27377f556c2 | B/with-vf/deposit-candidate/predictions-reference.json | fd3c20dabec4 |
| native.json | A/gencmp/readout/native.json | df48fbebb27e | B/gencmp/readout/native.json | 650bb26b97e3 |
| mp3b_fine_nuwro.npz | C/mp3b/runA/out_r2/build_k1/mp3b_fine_nuwro.npz | 63dbfa4096aa | the same | |
| mp3a_fine_genie_cv.npz | C/mp3a/out/build/mp3a_fine_genie_cv.npz | f2599b71d90d | the same | |
