# The hidden-property test: does the selection depend on more than the five observables, and what does that cost?

**State, 30 December 2026:** written and tested on made-up events only. `review` has read the counting programs; the job script and `hp_inputs.py` are new. It authorizes no run: opening a real event file needs the director's signed form, which names these programs by their sums.

**Rules,** all three bound by the director: `HIDDEN-PLAN.md` (`e49b62967d30de259d2e1f3be9bfe35f50783b181ac03f82b68d2e3da2d05af7`, in `docs/orchestration/state/measurement-paper/5d-community-20261024/missed-event-20261222/readout/other-truths/`), `ADDENDUM-1.md` (`1f843f14b6c7e3e52674f7ca363cf80ee9984e15ea6da8041269fd4d30dea523`) and `ADDENDUM-2.md` (`ee2006c7a5f3ac0db7c4e77d300b92a87ef3e8a7dd3884692d93cd3047b3eace`). The addenda aren't in the repository yet.

**Tests:** `python3 -B test_hp_cost.py`, and the same for `test_hp_count.py`, `test_hp_sim.py`, `test_hp_gen.py` and `test_hp_job.py`.

| file | what it does |
|---|---|
| `hp_count.py` | the same for all sources: list of 12 particles, classes, match, controls, fine cells, tables |
| `hp_sim.py` | step 1: our simulation, from December's event file and the particle file |
| `hp_gen.py` | step 2: one generator, with gen_to_xsec5d.py's selection, observables and weights |
| `nuwro_particles.C` | writes NuWro's particles in the form of GENIE's tree (review tried it with a made-up library; NuWro's real one is untested) |
| `inputs.tsv`, `hp_inputs.py` | the 102 input files with their sums, and their copy into the node's memory; `--look` only checks that all are there |
| `sbatch_hp.sh` | the one job, `hidden_count`: copy, NuWro's particles, then the five counts side by side |
| `hp_answer.py` | step 3, at home: costs, outcomes and the report's numbers |
| `hp_cost.py` | bound with ADDENDUM-2.md |

**On screen:** the output's name and whether the controls pass, or a refusal. Numbers go only into the output files.

**The job:** if one generator stops, the others' tables stay and the job ends with STOP; nothing is repeated by itself. NuWro's flat files are the ones the closure truths were made from (sums in `eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z/job.out.txt`), so the control compares with exactly those. The other sums are from order 3's `inputs.json`, and those of the two files of the simulation are the ones `hp_sim.py` asks for.

**Choices the plan leaves open**
1. Generator events are counted as generated: no flux correction, and no extra events above 50 GeV. At equal pT, p∥, q3 and W the neutrino's energy is fixed, so within a fine cell the correction is nearly the same for all classes.
2. The proton angle uses only protons above 100 MeV, like the proton count. "None" means no such proton.
3. Two photons whose mass is within 5 MeV of the neutral pion's count as a neutral pion.
4. The angle to the neutrino: the beam's direction in the simulation is measured from the first million events (their summed hadron momentum). In the generators it is z.
5. The energy of the fastest charged pion is its kinetic energy.

**The report must also say** (review, 28 December):
- If the cost changes with p∥, q3 or W halved, the missing flux correction is one possible reason. The generators' events above 50 GeV are missing too; that touches only the last p∥ cells.
- The share of events with a full list and the share with a nucleus in the list, for the simulation and each generator: the lists may treat nuclei differently, which matters only for full lists.

- For GiBUU, the share of events with a charmed hadron in the list. GiBUU leaves them undecayed; the simulation and the other generators decay them, often to a kaon. The answer gives this share for each of the sixteen cells. It counts the listed twelve particles, as the properties do. By the plan's words they aren't strange, so such an event is counted by its protons and pions.

**GiBUU's codes** come from `code/database/IdTable.f90`, 10,751 bytes, sha256 `67b31fd56cfa0293197e051da2d6a326df02ec97da96e7d8035b6578c12c7b76`. Taken on 29 December 2026 from https://raw.githubusercontent.com/gibuu/GiBUU_2017/master/code/database/IdTable.f90, the GiBUU team's public repository of the 2017 version, because the download page of the 2019 version refuses programs. It is the same file: the 2019 version at NERSC has the same size, and `S2-IMPLEMENTATION.md` (measurement-paper/phase1/mp2), line 578, records its sha256 as `67b31fd5…`. Short-lived resonances in a final state are refused, and so is every unknown code. All codes that the preflight of 2026 saw in final states (`PREFLIGHT-S2.md`, section 4) are covered, the antiproton (1, −1) included.
