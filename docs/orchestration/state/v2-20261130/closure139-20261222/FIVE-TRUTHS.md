# CLOSURE-139, section 7: the five full generator truths

By tier3-design, 2026-12-23. **In force only once the director has bound it by this file's sha256.** RECORD.md names the ruling and its date. It is an addition to `DECLARATION.md` in this folder, whose bytes stay as they are.
It is bound before JOINT-139's `setup139.py shifts` runs, because that step prints numbers close to the ones graded here.

**Five truths enter section 7's family, under section 4's rule.**
- **The files are not made for this test.** They are JOINT-139's 80 noise-free half-simulation files, 16 for each truth. JOINT-139 uses the same files for the size of its half-simulation shift. So the two studies are not independent of each other here, and neither may be quoted as confirming the other.
- **Same as at 135 MeV:** 16 noise-free unfoldings per truth, each with one half of the simulation as data and the other half for the unfolding. The noise `N` is their covariance divided by 16.

| truth | ratio file in `joint139-20261223/inputs/ratios/`, sha256 | seeds | left out of the model-spread term | printed beside, no trigger |
|---|---|---|---|---|
| MINERvA Tune v1 (`mnvtune_v1`) | `J-mnvtune_v1-139.json`, `17b443bd47da7fd952a80e00b83cf084b6b280440fcd5203aa50e39241faf747` | 2170000–2170015 | nothing | – |
| GENIE without MEC (`genie_cv`) | `F-genie_cv-139.json`, `b4de0fe12c5dbf3c49a366f777ec0ff9635035a5919af6c6991efddbc9bf8cc7` | 2170100–2170115 | nothing | GENIE with MEC left out |
| GENIE with MEC (`genie_mec`) | `F-genie_mec-139.json`, `2da75e88cf34bed93771404bb6e4e02c71ec107fd40d75875e4a76725c3e54a9` | 2170200–2170215 | GENIE with MEC | nothing left out |
| NuWro (`nuwro_cv`) | `F-nuwro_cv-139.json`, `b9071fcb9fde46c55debd2aec0a568ab83cd741885a877719e601004268f354d` | 2170300–2170315 | NuWro | nothing left out |
| GiBUU hybrid (`gibuu_cv`) | `F-gibuu_cv-139.json`, `b2872e07340088f9eadafe9bf7998d85d98eeccc9118aa79d0e331e622a266ee` | 2170400–2170415 | GiBUU | nothing left out |

- **All five are graded in one read and all five are reported,** whatever they show.
- **Nothing in this text can be chosen after a look.** `setup139.py shifts` prints each generator's shift, which is close to the bias graded here. It must not run before this text is bound.
- **What each result may say:** sections 6 and 7. The note's GiBUU sentence can only be updated by the GiBUU row.
- **Who may open the files before the read:** only `setup139.py shifts`, for JOINT-139's `FREEZE.json`. Nobody else.

**Task list** (section 7, point 2). It has no file of its own; two files fix it:

| file | commit | sha256 |
|---|---|---|
| `nd-unfolding/joint139/setupjobs139.py`, which makes the jobs and seeds | `c7e36f6f3a76a18345505f3be35b66620c3d7233` | `c4ae1e98f3fcd5037c164e461ce099b0cf482907068a1fa2b5a1c47cd1952cbb` |
| `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/joint139-setup-20261223/setup.in.json`: inputs, ratio files, account | added by `1f4ddb1acf2632eb76cd3356d81cb2947dc81e53` | `e3a81a39251e3de033fb03d4d5ef6f4939ec311b0391eef1a41f6160a0f072d7` |

**What the line below allows:** `setup139.py shifts` may open the 80 half-simulation files, for `FREEZE.json` only. It doesn't let the closure reader read. That takes a second line, `GRADE-GENERATORS`, which the director adds to
`ADDED-LINES.md` after `FREEZE.json` is bound. This file isn't changed after binding, because `setup139.py` checks its sha256.

TRUTHS-FIVE BOUND setup.in.json e3a81a39251e3de033fb03d4d5ef6f4939ec311b0391eef1a41f6160a0f072d7 opens the 80 half-simulation files to setup139.py shifts only
