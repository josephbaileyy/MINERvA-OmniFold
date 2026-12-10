# COSTING: how v2 should treat the 2,801 undefined-truth events (2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), the lead on Joseph's request of 2026-12-10, which the director relayed.
**Production side** by `ens-build`: its message to this lane at about 16:05Z, quoted as "ens-build" below.

**Kinds of number used here:**
- MEASURED: from a committed receipt or run.
- EST: from a calendar analogue.
- UNMEASURED: no basis exists.
<!-- absence-ok: a legend for the cost labels used below, not a claim that a result is missing -->

PT dates come from `hub/when.sh`. Nothing here is a GO, and nothing here changes a pin.

## 0. What the events are (IMD verdict)

From `imd-query/run-20261210/VERDICT.md`, MEASURED:

- **q3 group (1,327 rows).** Every row is inverse muon decay, ν_μ e⁻ → μ⁻ ν_e on an atomic electron. The final state is
  {ν_e, μ⁻} plus the spectator nucleus, the energy balances to 1 keV in 1,327 of 1,327 rows, and the rows carry no
  hadrons.
  - Modes and targets: `mc_intType` 6 in all 1,327 rows (a code only these rows carry), `mc_current` 1 (CC),
    `mc_incoming` 14, `mc_targetNucleon` 0. Target Z: {6: 1113, 0: 174, 8: 22, 22: 13, 14: 3, 13: 1, 7: 1}.
    E_ν ≥ E_th = 10.9231 GeV in every row (minimum 11.489 GeV, median 29.82 GeV).
  - Truth Q² is a sentinel, which is why MAT's q3 is NaN.
  - E_avail is 0.
  - Their stored truth W (`g2_MC_W`, the nucleon-target formula) is finite but has no physical meaning, since the
    target is an electron.
- **W group (1,474 rows).** These are ν_μ CC nucleus events: QE 1,092, then codes 2 (190), 3 (133) and 8 (59). The
  experimenters' W² is below 0 (bound-nucleon kinematics).
- **Weight.** The two groups hold 4.41e-5 and 5.55e-5 of the unfolded weight.
- **Size of the effect** (`README.md` §6).
  - Leaving out the q3 group takes 28.4 %, 24.3 % and 17.6 % of the unfolded weight out of the pT 0–0.075 bins at p∥
    20–40, 15–20 and 40–60 GeV/c.
  - The W group moves no published bin by more than about 0.07 %.

## 1. Which definition is physically right, per group

From `imd-query/run-20261210/recompute-probe.txt` (MEASURED, from the committed `s.out.txt` only):

| | q3 = \|p_ν − p_μ\| | W |
|---|---|---|
| **q3 / IMD** | **Defined and right.** It is the momentum transferred to the electron. Finite in 1,327/1,327 rows, median 8.0 GeV, and 1,116 of them in the q3 2–100 GeV bin. | **No physical W exists.** There is no hadronic system: W_had is undefined in 1,327/1,327 rows, with 0 hadrons. The stored `g2_MC_W` is finite (median 3.99 GeV; 922 rows have W > 3), but it is the nucleon formula applied to an electron. |
| **W group** | **Already defined.** The stored `g2_MC_q3` is finite and equals \|p_ν − p_μ\| to 1.8e-13 GeV at most. So the q3 formula is MAT's own wherever MAT's is defined. | **The axis's W (experimenters' W, struck nucleon at rest) does not exist here.** The physically right quantity is the true hadronic mass W² = (p_N + q)². It needs the struck nucleon's 4-vector, which the S1 dumps' field list does not include, so it would take a new ntuple read (cost UNMEASURED). The only W the S1 data allows is W_had of the final-state hadrons. That is a different observable: it is measured after final-state interactions, and only 583 of 1,474 rows land in the first bin, although 1,092 are QE. |
<!--
Search: mc_initNucleonVec; mc_w; initNucleon; nucleon four-vector; the mc_* field set written by measurement-paper/phase1/mp2/mp2_s1_dump.py (mc_current mc_FSPart* mc_incoming mc_incomingE mc_incomingPartVec mc_intType mc_nFSPart mc_primFSLepton mc_Q2 mc_target{A,Nucleon,Z} ...; no struck-nucleon vector, no mc_w) @ fa6345435c6dfddb519366f966ec64595259d3b5
-->

Recompute (b) is physically wrong for the q3/IMD group. A finite q3 would move those rows into fine cells at E_avail 0
and a meaningless W, mostly W > 3 GeV. For the W group, (b) has no right definition available inside v2. The rows
would get either a post-final-state-interaction W, mixed onto an axis that is otherwise the experimenters' W, or a
convention such as "W² < 1.21 GeV² goes to the first bin".

## 2. The cost cells

**Basis.**
- Rates: ens-build, citing `ENSEMBLE-DECLARATION.md` §4. A data unfold costs 0.028559 GPU node-h, MEASURED.
- v2 production's own size is the same under every option, about 472 GPU node-h at median (ens-build, MEASURED rates).
  It is not counted as an increment below, assuming no production array has run when a switch is made. ens-build has
  no dated start on record.
- Plan window: the product and its tests are planned for 2026-12-11 to 12-13 PT (`DECISION-20261207b` item 8, a
  ceiling, not a measured schedule).
- Slip is given in calendar days, counting weekends as worked.

**Incremental vs baseline (the director's point 1).**
- The about 472 GPU node-h (ens-build: A + replicas + B at median) is v2 production itself, and it is spent under
  EVERY option. It is not a cost of (b) or (c).
- No production array start is on record (ens-build), so the real delta of (b) is the input remake, the dumps and the
  re-pilot: about 20 node-h plus the re-pilot, and the slip days.
- v2 work that has already run, and what (b) would do to it:
  - The U-A products on the 139.57 inputs (binding U1) are C-ANCHOR references. A patched input set would turn them
    into declared differences (`ENSEMBLE-DECLARATION.md` C-ANCHOR row). Their node-h are UNMEASURED here.
  - The pilot-c smoke (PASS 12-09) and the T0 smoke ran on today's inputs. Under (b), the re-pilot replaces them as
    same-input evidence. This lane's EST.
  - The §8 lateral dumps (run 2 dump PASS, job 62951478, about 0.9 node-h MEASURED) come from the dumper path, which
    drops these rows. They re-run only if (b) also changes that drop.
<!-- absence-ok: "no production array start is on record" is ens-build's stated scope of its own records, cited as such; UNMEASURED labels a cost -->

**Row alignment (the director's point 2), MEASURED.**
- The IMD reader chose the rows from S1's own non-finite `g2_MC_q3` / `g2_MC_W`. Their global row indices and float32
  (pT, p∥) reproduced the EVW5D sentinel-row pins exactly (`imd_remote.py` control Q3; `imd_verify.py` V5; run rc 0,
  VERIFY OK).
- For every one of the 2,801 rows, S1 holds `mc_incomingPartVec` and `mc_primFSLepton` (n × 4) and the `fs_*` list,
  with offsets equal to `mc_nFSPart` (control Q4). So q3 can be recomputed row-aligned, and so can the
  post-final-state-interaction W_had (§1).
- All 32,849,103 rows are aligned by S0-S1 C1 (MCgen bitwise; `README.md` finding 3).
- Those fields for the 2,801 rows are now off scratch in the committed `imd-query/run-20261210/s.out.txt`, so a (b)
  patch would not need S1 again, and S1's purge (about 12-19) does not bind it.
- The caveat on ens-build's 4–7 days is therefore settled for q3. It is not settled for the right W, which S1 cannot
  give (§1).

### q3 / IMD group (1,327)

| option | what changes | node-h (increment) | hours: machine + gate lane-h + waiting | slip to v2 production |
|---|---|---|---|---|
| **(a) EXCLUDE + App. A.1** | Nothing in production. No producer byte, npz, edge or pin (ens-build Q3). Only text changes: A.1 already says the 2,801 have undefined truth; add that the 1,327 are ν_μ–electron IMD, outside a ν-nucleus signal. | 0 | 0 + ~0.5 note lane-h (EST) + 0 | **0 days.** Production can start 2026-12-11 (Fri) PT. |
| **(a′) = (a) + a readout term for IMD** | Nothing in production. After production, one readout over the stored per-event weights (DECISION-20261207b item 2) adds the 1,327 rows' unfolded weight back as a separate "ν_μ e⁻ IMD" term, only in the muon-kinematics (pT, p∥) comparison with Ref. [7]. No fine cell, product or pin changes. | < 1 CPU node-h (EST: 1,327 rows per stored column; UNMEASURED) | < 1 + 3–5 lane-h (EST: code, tests, one read) + waits on production's end | **0 days to production.** The term follows production, 2026-12-13 (Sun) PT or later. |
| (b) RECOMPUTE q3 | A new patch family on the npz/bank inputs (the shape of EAVAIL139 binding 1). It moves npz pin 3fcf34c2, probably bank cv.npz a91ada46 (UNMEASURED whether that file carries gen columns), the C-INPUT manifest, the 0fceefcd weights pin, and every reference product. `s5p_universe.py:73-76` hard-pins `SENTINEL_ROWS`. A re-pilot is needed. The patch source is already off scratch (the committed `s.out.txt`, row-pinned), so S1's purge (about 12-19) does not bind. | about 14.9 MEASURED remake (A3–A14) + ≤ 4 cap (A1–A2) + about 0.9 MEASURED dumps (job 62951478) + re-pilot (UNMEASURED) ≈ **20 node-h + re-pilot** | about 20 + gate lane-h UNMEASURED (analogues: binding 1 took 12-01→12-03, U1 12-05→12-09, pilot-c 11 h; about 4 h of calendar time per producer change, #1984) + about 32 min of hosted CI per head (run 48550039393) | **4–7 days (EST, ens-build).** Production would start 2026-12-15 (Tue) to 12-18 (Fri) PT instead of 12-11, and the product would end 12-17 to 12-20 instead of 12-13. It is also physically wrong (§1). |
| (c) catch bin | Changes flat_index and the union grid. Every product's shape moves, along with C-UNION/C-IDX/C-GRID, the EVW5D pins and all ACTIVE login pins, and each class needs reference-free re-validation and a full pilot (ens-build Q3). | everything in (b) + re-validation (UNMEASURED) | > (b) | **at least 7–14 days (EST).** Production would start 2026-12-18 PT or later. The director ruled out a catch bin this week. |
<!-- absence-ok: UNMEASURED labels a cost number for which neither ens-build nor this lane holds a record; it scopes the estimate and claims no result is missing -->

### W group (1,474)

| option | what changes | node-h | hours | slip |
|---|---|---|---|---|
| **(a) EXCLUDE + App. A.1** | Nothing in production. Text: these are ν_μ CC nucleus events whose experimenters' W² < 0, and they move no published bin by more than about 0.07 %. | 0 | 0 + included in the IMD sentence (EST) + 0 | **0 days** |
| (b) RECOMPUTE W | The same patch family as the q3 row; patching one group moves every pin (ens-build). The physically right W needs a new ntuple read: UNMEASURED and longer. | ≈ 20 + re-pilot (shared with q3 (b)); the ntuple read is UNMEASURED | as q3 (b) | **4–7 days (EST)** for a W that is not the right one; more for the right one |
| (c) catch bin | As for the q3 row | > (b) | > (b) | **at least 7–14 days (EST)** |
<!-- absence-ok: UNMEASURED labels a cost number for which no record exists here; it scopes the estimate and claims no result is missing -->

**The two groups cost the same in production.** Any input change moves every pin, so treating one group alone saves
nothing (ens-build).

## 3. A path split found on the way

ens-build reports that the two input paths already treat these rows differently:
- The npz/bank path keeps them as −9999. That path serves central, stat, seeds, universes, F0, A7, PV, the model spread
  and LL5D. These rows go into OmniFold's step 2 as truth features, and fine_index < 0 keeps them out of every cell.
- The dumper path drops them (`s5p_input_dumps.py:94-100`). That path serves laterals, C_resp and run periods.

Under (a), every class excludes these rows from the cells. The npz classes still pass them through step-2 training at
−9999. Changing that would be an estimator-input change (DECISION-20261207b, "What this does not do"). It is listed
here as a limitation to price, not as a fix.

## 4. Recommendation (by Joseph's rule: the most physically correct treatment in v2 unless it slips "way too much")

- **q3/IMD, (a′):** exclude the rows from the 5D cells, and report IMD as its own term in the muon-kinematics
  comparison.
  - It is the most physically correct option on the table. IMD is not ν-nucleus scattering and has no hadronic
    coordinates, so no 5D cell is right for it, and (b) would put it in a wrong one.
  - Restoring it only where its coordinates exist (pT, p∥) keeps the comparison with Ref. [7] honest at the 17–28 %
    bins.
  - The slip is 0 days.
  - Open, as a MINERvA-definition question: whether Ref. [7]'s signal counts IMD decides whether that comparison adds
    the term or only discloses it.
- **W group, (a):** exclude, and disclose that these are ν_μ CC events with experimenters' W² < 0.
  - Inside v2 there is no physically right W to recompute: the true W needs a new ntuple read.
  - The effect is at most about 0.07 % per published bin.
  - The slip is 0 days.
- **Not recommended:**
  - (b) slips 4–7 days and is physically wrong for IMD.
  - (c) slips at least 7–14 days and is outside the director's ruling for this week.
- The default if nobody rules: (a) for both groups, which is the current plan. (a′) can be added after production
  without touching it.

## Files

- `imd-query/run-20261210/VERDICT.md`, `verify.txt`, `band-and-posthoc.txt`, `recompute-probe.txt`: §0–§1.
- `README.md` (this directory): the populations and the bin effects.
- ens-build's message: production rates, pins and slips (§2–§3). Its numbers are cited as it gave them.
