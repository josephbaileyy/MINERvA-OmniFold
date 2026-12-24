# V2-COVCMP, the projection half: its one run (2026-12-23)

**PRELIMINARY.** A test of the method, made with the 135 MeV version. It changes no error bar, no central value and no choice of leading result. The rules are in `../../DECLARATION.md`.

**Don't read `bins-own.tsv`, `readout.json` or the results below if your lane must not see T2A results** (`tune-generator` and COVFIX, for example). The 2D half's numbers are made from the
T2A pseudo-experiments, and rule (a)'s verdicts depend on them.

Run once by limitation-resolver under GO-V2-COVCMP-RUN-1223, from 05:01:10Z to 05:05:19Z: exit 0, controls 1 to 5 passed, 11,024 files read at their sha256. The code is the frozen commit
74a3d520e2eabe555dfb50201000933d68f15362. The output was committed before anyone read it, and the director read it first.

## What it says

| Rule | Result |
|---|---|
| (a) Accuracy, 198 judged bins | Projection less accurate in 2 bins, more accurate in none, no difference seen in 196. The largest difference in bias is 3.3 % |
| (b) Coverage per bin, 198 judged bins | Low in 2 bins. The lowest fraction is 55 % (165 of 300) |
| (c) Joint coverage, 205 bins | **Low: 0 of 300 at both tunes.** The target is 68 % |

- **Less accurate:** pT 0.15–0.25 GeV/c with p∥ 20–40 and 40–60 GeV/c (cells 46 and 47).
- **Low coverage:** pT 0.25–0.33 with p∥ 6–7 (cell 56), and pT 2.5–4.5 with p∥ 40–60 (cell 223).
- **The seven bins that aren't judged** say so in `bins-own.tsv`.

Section 5 of the declaration fixes what the paper says for each of these results. This file words no sentence for it.

## Was the joint χ² computed as section 3 says?

**Yes, by reading the frozen code.** The director asked for this check because of the 0 of 300. Nothing was rerun or changed.

| Question | Answer | Where |
|---|---|---|
| Which covariance? | The 205-bin one, rebuilt at each tune from that tune's own flux and band universes and 2,000 replicas, with the lateral, normalization and model blocks | `v2_covcmp_run.py`, `one_tune`; `v2_covcmp.py`, `rebuild` |
| Which X? | X **after** the two drawn steps, the lateral shifts and the 1.4 % normalization, minus the same pseudo-experiment's own truth | `one_tune`, `after_the_steps`; `measure` passes `after − T` |
| Which region? | (X − T)ᵀ C⁻¹ (X − T) at or below the 68.27 % point of χ² with 205 degrees of freedom | `v2_covcmp.py`, `counts` |
| Same matrix for σ, the joint χ² and the target? | Yes, one matrix per tune | `measure` |

**What the output itself shows:**
- `controls.json` records the commit and the sha256 of every program file, so this is the code that ran. It does **not** record which matrix or which X went into the χ². That rests on reading the code.
- Control 2 used the same `counts` function on the sixteen cells and reproduced LL5D's committed joint counts exactly, at both tunes.
- `readout.json` gives rank 205 of 205 for both matrices. Their correlation form has a smallest over largest eigenvalue of 3 × 10⁻⁶, and the declared limit is 10⁻¹⁰.
- The additive model's own vectors fall inside the same region 68.5 % (G18) and 68.6 % (AR23) of the time. So the matrix and the region fit each other. The pseudo-experiments don't fit them.
- MINERvA's bin edges also give 0 of 300 at both tunes. The same pseudo-experiments on the sixteen cells give 16 and 3 of 300.

**Not shown here:** why the joint coverage fails while most single bins pass. No output holds the 300 χ² values or the directions that cause it, and the declaration asks for neither.

## Files

`bins-own.tsv` (all 205 bins on our own pT edges, with the 2D half's bias, standard error and spread beside), `bins-published.tsv` (the projection alone on MINERvA's edges), `readout.json`, `controls.json.txt`
(the program's `controls.json`, same bytes; under its own name the commit check refuses it, because it names the untracked input `s1_assembly.npz`),
the run's standard output, error output, exit code and times, and `run_once.sh.txt`, the script that started it.
