# Can the detector tell events with a pion, or with a proton, from those without? Rule for one small job
tier3-design, 29 December 2026. **DRAFT 4**: `review` said yes to draft 2 (66f8d0f2; REVIEW-pion-rule.md). Science said yes to it with one addition, photons (hub/science/answers/PION-RULE.md); it is in, listed at the end. Draft 4 has two changes that I found necessary while writing the programs: which events are used (section 3), and how the size of the sample enters the second verdict (sections 3 and 4). Next: `review` looks at both, then the director binds the rule (by 19 January). **It authorizes nothing.** Simulation only; no data are read. It follows PLAN.md and PROTON-TEST.md in this folder. [E] = estimate.

**What I know:** from the proton run of 26 December, a candidate exists in 29% of the events with a proton and in 5% of those without. I know no number on how well any pion sign works in our events. On made-up events, a sign of 29% against 5% finds 0.3 of a changed share. **So I expect the protons to miss the limit of 0.56 below,** if the full scores aren't much better than that one count. The limit is older than both facts (19 December, `proton-multiplicity-scope-20261219/SCOPE.md`).

## 1. The question
We change the true share of events with a pion, at unchanged values of today's five quantities. How much of the change does an unfolding find? The same for protons. **Two questions, two verdicts, one job. Neither result decides on the other.**

## 2. First part: true particles, all twelve periods
It reads only the lists `s1_<period>.npz` and prints, for each of the seven E_avail bins, weighted with `w_truth`:
- the share of events with a pion, by charge, and with a proton above 110 MeV;
- what "no pion" consists of: quasielastic, 2p2h, and events whose pion was absorbed;
- how many events change class with bias-plan's definitions for the planned test of the detection (charged pions only; protons above 100 MeV; only the twelve particles with the most energy). Same lists, compared once, no decision hangs on it.

**The pion definition is chosen here, by the program, before any detector branch is opened:**
| | "no pion" means |
|---|---|
| **A** | no pion of any charge or energy |
| **B** | no meson of any kind, no heavy baryon (strange or charmed) and no photon above 10 MeV, as in MINERvA's quasielastic-like result (arXiv:1912.09890; the photon limit as in the README of arXiv:2203.08022's data files) |

**A is taken if, in every E_avail bin, at most 5% of the events without a pion hold another meson, a heavy baryon or a photon above 10 MeV. Otherwise B.** Up to 5% the difference is about as small as today's uncertainties, and the simpler name is true. Above it, "no pion" would mislead. The choice doesn't use how well a sign works.

- **Particles as stored:** after the nucleus. In a count over all 32.8 million true events (`defratio.json`, 9e1333b7), the lists hold no eta at all, so etas have decayed there [my inference]. Where they decay to pions, these count. Kaons, neutral ones too, and strange baryons stand there undecayed. With A, an event with only a kaon counts as "no pion", although about half of the neutral ones soon decay to pions in the detector. The same holds for strange baryons: every Λ and Σ⁺ decays to a nucleon and a pion, mostly within centimeters.
- **Photons:** about 39% of etas decay to two photons and leave no meson in the list. In the detector, two photons look like a neutral pion. So a photon above 10 MeV counts like a meson, in the 5% and in B. Neutral pions stand in the lists undecayed, so their photons aren't there. The program prints, for each E_avail bin, the share of events without a pion that only the photons bring over to the other side. Photons that a nucleus sends out count too if they are above 10 MeV; which photon comes from where isn't in the lists.
- **Every E_avail bin decides, however small its part without a pion is,** because that part would be printed under this name too. Only a bin with fewer than 1,000 simulated events without a pion doesn't; it is named.
- **If B is taken,** "a pion" means "a meson, a strange or charmed baryon, or a photon above 10 MeV" everywhere below, in the changed weights and in the true flag, and the verdict says it in these words. The signs stay the same.
- **What I know here:** that count over all events, which has about 7.5 kaons, 3.5 strange baryons and 7.4 photons of any energy per 100 events. I don't know how they spread over the E_avail bins or over events without a pion. I first saw it after the 5% was written, and the 5% hasn't moved. The photons were added after science had seen this count, before anyone read the lists. They can only make B more likely.

**A proton** counts above 110 MeV of kinetic energy, as in the stored number `MC_nproton`. This doesn't change.

## 3. Second part: the test, period 1B
**Events:** the simulated signal events of 1B whose true values lie in the fine grid and whose true muon angle is below 20°, as in the reported result, detected and missed. December's event file also holds events at larger angles; the particle lists of the first part don't. So the number of 1B's events in this phase space has to be 721,082, the same as in the list. An event counts as detected as in the project: selected, all five measured values defined, p_T and p∥ inside the grid. Otherwise it is a missed event. The true E_avail is the reported one: the stored value minus 4.57 MeV for each charged pion. An event with an empty list has no known answer: it is left out of both halves and counted. In December, 7 of 471,121 detected events had one, in another file. More than 0.1%: the job stops.

**Weights:** every event carries the simulation's usual weights, `w_reco` for the first fit and `w_truth` for the second fit and all sums. The factors below multiply them. On made-up events, uneven weights changed R by 0.01.

**The signs are fixed now. All of a set go in together, and none is chosen by its result:**
| set | inputs beside the five measured quantities |
|---|---|
| pion | late electrons: `improved_nmichel`, number of `matched_michel_fitPass` = 1, number of `FittedMichel_michel_fitPass` = 1. Track: `MasterAnaDev_pion_score1`, largest `MasterAnaDev_hadron_piFit_score1`. Separate deposits: `n_nonvtx_iso_blobs`, `nonvtx_iso_blobs_energy` |
| proton | `MasterAnaDev_proton_score1`, largest `MasterAnaDev_sec_protons_proton_scores1` |

The scores go in as they are, without a cut. No candidate or an undefined value: −1.

**One test:**
1. The run blocks (`mc_run`, `mc_subrun`) are divided at random into two halves. One is the simulation, the other plays the data.
2. In the "data", the weight of every event with a pion is multiplied by 1.3, in a second try by 1/1.3. Each fine cell is then scaled back to its old total. So the five true quantities stay the same, and only the pion share changes. Where all events have a pion, or none has, nothing can change.
3. The project's own loop unfolds with five iterations and its usual settings. The first fit gets the five measured quantities and the signs. The second fit and the correction for missed events get the five true ones and "pion or none".
4. The same is done with unchanged "data", and the difference of the two results is taken. This removes most of the statistical scatter.
5. **R = 1 − Σ|found change − true change| / Σ|true change|** over the 14 cells (seven E_avail bins, with and without). The mean over 1.3 and 1/1.3 counts. R = 1: all found. R = 0: nothing.

**Eight random divisions** (seeds 1 to 8) give the mean R and its spread s, the standard deviation of the eight. On made-up events, independent samples scattered 1.4 times as much as divisions of one sample. So the error is taken as **3 s**.

**The size of the sample:** scatter lowers R, and 1B has only 2% of the simulated events. On made-up events with a sign of 45% against 5%, R was 0.33, 0.47, 0.52 and 0.56 with 100,000, 300,000, 720,000 and 1,440,000 events. This follows a − b/√n closely, with 0.64 for very many events. So each of the eight divisions is unfolded again with half of the run blocks, and **R for all twelve periods** is estimated as R + 2.057 (R − R of the half), with the eight estimates' own spread s′. (Tried on 720,000 made-up events: 0.59 with s′ = 0.03, where the line above gives 0.62.) It can only keep us from giving up a sign too early: it enters the second row below and nothing else.

**Chance:** in the first division, the signs are exchanged among events that look alike in the five measured quantities, ten times. "Alike": 100 equal groups of the pion probability that a fit predicts from the five quantities alone; for the proton signs, of the proton probability. All signs of an event stay together, and each half is shuffled by itself.

## 4. The verdict, for pions and for protons separately
**First: can the test judge?** With the true answer in place of the signs, R must be at least **0.90** in the first division. Otherwise there is no verdict, the numbers are reported, and the director decides. (Made-up events: 0.93 to 0.95 with 720,000 events, also when the detector itself reacts to the pion. That was December's difficulty. With 300,000 it was only 0.895. 1B has about as many events as the larger number, so there is little room.)

| result | verdict | what follows |
|---|---|---|
| R − 3 s at least **0.56**, and R at least 0.05 above chance | **good enough to go on** | it goes into the pass over all files (step 2), if the director says yes |
| R + 3 s below 0.56, **and the estimate for all twelve periods + 3 s′ below 0.56 too,** but R at least 0.05 above chance | **the detector says something, but not enough** | not reported and not used as an input with today's signs. A new sign needs a new rule |
| R less than 0.05 above chance | **nothing beyond the five quantities** | out |
| anything else | **too close to the limit to call** | the director decides, and the answer says so |

**"Chance"** is the larger of two numbers from the first division: the best of the ten shufflings, and R without any signs. On made-up events the two agree; in real ones nothing guarantees that.

**Why 0.56:** the project asks the same of a reported E_avail axis (0.5559785, rounded up). Below it, nearly half of the printed share would still be the simulation's.

**The third row is read before the others.** No limit moves after the job. A pass doesn't make this a reported quantity; that stays Joseph's decision, after step 3.

## 5. Printed as well; none of it changes a verdict
- **For each E_avail bin:** the share of the true change that is found, with the signs, without them and with the shuffled ones. Bins below 0.56 are named even if the whole passes. A bin whose true change is below 1% of its cross section is marked "hardly any change to find".
- How often each sign appears with and without a pion (or proton), at equal values of the five quantities.
- R with each group of signs alone, with both sets together, and after 3 and 10 iterations. **These explain. Whoever later chooses a sign or a number of iterations because of them has to test the choice on another period.**
- R if only events with neutral pions alone change, only those with a positive pion, or only those with a negative and no positive one. The mix of charges in nature may differ from ours.
- The share of detected events with and without a pion (or proton).
- **Damage to today's results:** how far the sixteen regions, (E_avail, W) and (E_avail, q3) move although their truth didn't change, in units of today's uncertainty, with and without the signs. If the root mean square of a set is above 0.25 and larger than without the signs, the answer names it, and step 3 must judge it.

## 6. Controls; if one fails, nothing is read
1. File sums and shapes as listed in the form. Every event of 1B is matched, none twice. An event with an empty list counts as matched (section 3).
2. True counts from the lists agree with the stored ones in every event, counted as the event loop does (`CVUniverse.h`): `MC_nproton`, code 2212 with E − 938.272 above 110 MeV; `MC_npip`, codes 211 and −211 with E − 139.57 above 0. Neutral pions aren't in `MC_npip`, so it isn't our "pion". Events with such a particle within 0.01 MeV of its limit are left out of this comparison and counted, because the lists may hold rounded energies.
3. Every fine cell keeps its total to 1e-9.
4. Unchanged "data" give the change 0 exactly.
5. On 720,000 made-up events, before the real ones and in the same job: the true answer gives at least 0.90, shuffled signs differ by less than 0.05 from no signs, and a sign of 45% against 5% lies between them.
6. **Every branch must be filled and vary.** An empty one is left out of its set and named. If a whole set is empty, there is no verdict for it.

A failed control: the cause is written down, and the director decides on a second run.

## 7. What it can't show
- **Whether data and simulation agree** in the signs, or how large their detector uncertainty is. For late electrons and separate deposits we have no shifted versions.
- Whether the branches are filled in data. Step 2 has to check that on its first files, before it reads the rest.
- Anything about periods other than 1B, or background events; they are left out.
- Whether a generator with other pion energies is recovered as well. That is step 3.
- **The statistical error of a later result.** R is the answer to a changed share, taken as the difference of two unfoldings, so the scatter that both share drops out.
- The number of protons or pions. The test only asks "none or at least one".

## 8. The job
- **One job, one node, at most 30 minutes (0.5 node-hours for both parts); about 0.25 expected [E].** Reading takes most of it. The unfoldings are about 220, each 6.5 s with six threads on our own machine, about ten at a time.
- It writes only into a new folder of its own. Home come the text files, not the file with a row per event.
- **Run about 26 January,** after NERSC's outage, with its own form, `review`'s reading of the programs and the director's signature. The original event files must still be there (checked again on 16 January).

**Beside this page:** `tryout/`, the trial on made-up events (programs and output).

## Changed since draft 3 (b6e173ad)
- **Section 3, first paragraph:** the angle, the count of 721,082 as a further check, and what "detected" means.
- **Sections 3 and 4, the size of the sample:** the half samples, the estimate for all twelve periods, and its place in the second row. "Good enough" is as hard to reach as before; "not enough" has become harder.

No real event had been read, and the numbers 0.90, 0.56, 0.05 and 3 s are unchanged.

## Changed in draft 3, since draft 2 (66f8d0f2)
Section 2 only: photons above 10 MeV count like a meson, in the 5% and in B; what strange baryons mean for A; how many events only the photons decide. No limit moved.

## Changed in draft 2, since draft 1 (58f09a78)
Section 2: particles before or after decay, which bins decide, what B means for the rest, what I know. Section 3: empty lists, weights, groups for the proton signs. Section 4: "chance" is the larger of the best shuffling and no signs. Section 6: how the stored counts are formed. Section 7: the statistical error. The 5%, 0.90, 0.56, 0.05 and 3 s are unchanged.
