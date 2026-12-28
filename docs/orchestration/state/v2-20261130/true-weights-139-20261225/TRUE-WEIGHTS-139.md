# TRUE-WEIGHTS-139: the replacement with true weights, repeated at 139.57 MeV

By tier3-design, 2026-12-25. **In force only once the director has bound it by this file's sha256.** No job for it starts before that. No version 2 number depends on any result here.

**CANNOT AUTHORIZE:** a run, a fetch, a NERSC contact, the opening of a result, or a change to the unfolding method.

## 1. The rule: that of 135 MeV

`T3-PIPELINE-TESTS-DECLARATION.md`, rev 4 (`docs/orchestration/state/measurement-paper/5d-community-20261024/fd/tier3-20261110/`, sha256 `f96ed6f29a155e978bf449fdcb9810670202e0a3d74fb2f96afe48098b63cae1`), called T3 below.
**Its sections 2 to 8 hold word for word, except for what section 2 of this text lists.** That covers the question, the six variants, the quantities, the ten primary readings and their limits, the classes, the labels, the single reading, and
what may not be concluded.

In particular, unchanged: 36 unfoldings; six variants (B0, MU, MW, MO, SO, OP) at both truths on the first split and at GiBUU on four more; 50 iterations, 2 for OP; δ_A = max(0.05, 8.6103 · s_A), with s_A measured anew on the five splits
here; δ = δ_R = 0.05; δ_t = 0.0211, still carried over from 135 MeV.

## 2. What changes

| T3 | here | why |
|---|---|---|
| input files at 135 MeV | `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f` (events) and `d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a` (background) | version 2's own |
| truth "A7 GiBUU" | the GiBUU hybrid at 139.57 MeV, `F-gibuu_cv-139.json`, `b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee` | the file of the hybrid's grade at 139.57 MeV |
| truth "q3" | the same formula and amplitude (`q3_given_eavail_w`, 0.3), computed from the new available energy | as for the tilt's grade |
| first split 991000, four more 994001–994004 | first split 2170400, four more 2170401–2170404, for both truths | these are the first five splits of the hybrid's half-simulation files, so part of C-PAIR can be kept |
| **C-PAIR:** B0 equals the earlier study's files bit by bit at 5, 10, 20 and 50 iterations for both truths, and at 5 and 20 on the four other splits (16 comparisons) | **kept for GiBUU at 5 iterations on all five splits (5 comparisons),** with the files in section 3. **Lost:** GiBUU at 10, 20 and 50 iterations, and the tilt at every iteration | the earlier study has no 139.57 MeV files |
| **C-X:** each variant's truth equals the earlier study's | for GiBUU, equals the truth in the same five files, bit by bit. For the tilt, all six variants' truths are equal to each other, bit by bit | the same |
| **C-P:** the prior equals the earlier study's file | the reader computes the prior on each split a second time, from the event file and the split key, without the unfolding's own code for it. The two agree to 1e-12, relative | the same |
| **C-CT** and the χ² of T3's section 4.2: the 135 MeV covariance | version 2's covariance, without the added fluctuation term, and beside it with the term. GiBUU is left out of the model-spread term for the hybrid, nothing for the tilt. The control is `read_grades.py`'s own check against the 135 MeV values | section 4 of CLOSURE-139 |
| **C-PINS:** the pinned programs | the package's own list of pinned files, which `review` compares with T3's. Each difference is named with its reason | the programs changed |
| price 10 node-hours at most | the same limit. The three jobs may run at the same time, but the two others start only after the first job's C-PAIR has passed | – |

**What the lost part of C-PAIR means.** At 135 MeV it showed that following the unfolding step by step doesn't change it, at every iteration count that was compared. Here that is shown at five iterations, for GiBUU only. For more iterations, and for the
tilt, it rests on C-TRACE, which rebuilds the weights at every iteration, and on the 135 MeV comparison with the same loop. The record says this. **If one of the five comparisons fails, the study stops** and goes to the director.

## 3. The five files for C-PAIR and C-X

They are JOINT-139's half-simulation files for the hybrid, made with the same settings (configuration R, 5 iterations, estimator seed 42, 32 threads, half of the simulation, no fluctuations). Sums from `half-80.sha256`:

| file | sha256 |
|---|---|
| `pair_gibuu_cv_half_s2170400.npz` | `9c7c6243466ba18d2673999443b29acc813685f26f0ca4c8688ea7d8883795b7` |
| `pair_gibuu_cv_half_s2170401.npz` | `6e996d6349608201d762f0664de840156457b7ec881fadbe0cf78ee5c10a7b4c` |
| `pair_gibuu_cv_half_s2170402.npz` | `6cd9d82573a6e4f56da8fb6f46b38376532ddfb0c2588ac53e0b39ead2eee881` |
| `pair_gibuu_cv_half_s2170403.npz` | `50870d64494b9cf760a008613bbbab20e1e8a3e9561413afb79830ed9bc62028` |
| `pair_gibuu_cv_half_s2170404.npz` | `eeb64886ff8cde8445a7b07294236ad8cca6ee62d803c6b3b90f2247766d8a6c` |

**The director's binding of this text also allows this one use:** a program compares the arrays `xsec_flat` and `xtrue_flat` byte by byte and prints "equal" or "not equal" for each file, and nothing else. These files are also behind the hybrid's grade
and the joint test. So the results here and there are not independent, and neither may be quoted as confirming the other.

## 4. What the text may say

Three places in the note rest on this study's 135 MeV version. Each may change only as listed. "Limit" is δ_A or δ_OP as measured here.

| place | from this reading | outcome | the text may say, for the reported version |
|---|---|---|---|
| Sec. 4.1, missing fractions | ρ of B0 after five iterations, first split, both truths | any | the two new values in place of the old ones. A fraction whose absolute value is below 0.05 is given as "less than 0.05" |
| Sec. 4.4, GiBUU: "this points to the weights given to events that fail the selection" | MO against B0 at 50 iterations | lowers the limit | the same sentence |
| | | no effect | that giving the missed events their true weights changes the missing fraction by less than our limit, with the limit's size, and that it reduced it at 135 MeV. "Points to" goes |
| | | raises the limit | that it makes the loss larger. "Points to" goes |
| Sec. 4.4, tilt: "part of the loss remains even when the second classifier is given the true weights" | OP at the tilt | does not carry the truth, with ρ above 0 | the same sentence |
| | | does not carry the truth, with ρ below 0 | that the result then goes beyond the truth. The old sentence goes |
| | | carries the truth | that no loss above our limit remains with the true weights. The old sentence goes, and the record names the change from 135 MeV |
| Sec. 3.1: "going from five to fifty iterations removes less than a tenth of the bias" | root mean square of B0's bias at 5 iterations and at each count from 6 to 50, first split, both truths | the smallest one is less than a tenth below that at 5, for both truths | the same sentence |
| | | a tenth or more below, for one of them | the largest share that is removed at any count up to 50, with that count and that truth |

- **Nothing else in the note changes from this reading.** The sentence that no change in inputs, classifier capacity or training statistics removes the loss stays with the 135 MeV version, named as such. So does the conclusion's sentence on a
  related GiBUU truth, which comes from another study.
- **If C1's or another method's tests are mentioned nearby,** no result here ranks methods.
- Both truths are reported, whatever they show. All readings of T3's section 5 go into the record, also those that no sentence uses.
- **Not read and recalculated by 2026-12-29T18:00Z:** the present text stays, and the study is read in January under this text.

## 5. Reading

- One read, after all 36 files exist and every control has passed, with the director's start. **`review` recalculates** the values in section 4's table with a program of its own. Both must agree before anything goes into the note.
- The changed reader must first give T3's committed 135 MeV readings again from the committed or stored 135 MeV files, or, if those files are not here, from made-up files with known answers. The record says which.

**What its author knows:** I have read T3's 135 MeV result. At 139.57 MeV I have read the biases of the hybrid (the mean of 16 splits, these five among them) and of the tilt (20 pseudo-experiments with noise) after five iterations.
The two missing fractions at five iterations are therefore not unknown to me. The ten primary readings, at 50 iterations or with true weights, are. The splits were chosen for C-PAIR only: the first five of the hybrid's list.
