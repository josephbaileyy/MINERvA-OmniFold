# EAVAIL139: the E_avail definition ratio behind the note's low-recoil comparison (Sec. 5.2)

**By** the eav139 lane, for the director, 2026-12-08. **Status: declaration and package, before any number is read.**
The director's task of 2026-12-08: turn the note's "use different definitions of true E_avail" into a number. Under
[DECISION-20261208d](../../../../DECISION-20261208d-director-oi56-freeze-lifted-for-eavail-definition-ratio.md), OI-56's freeze is
lifted for this computation only (it is truth-only; the rest of OI-56 stays frozen). That record merged as PR #1876.
The run waits for cov2d's fence and window and the director's GO naming this package's sha.

**MEASURES:** on the 4D's own prior rows (MCgen, 32,849,103 rows, MnvTune-v1 `w_truth`), for each of the comparison's
two cells:

- the weighted prior population under our truth E_avail and under Ascencio's Eq. (1), and their ratio, with
  MC-statistics errors. The population is Σ w × POT scale over the cell's rows, which is proportional to the predicted
  cross section. The common normalization (flux, targets, cell width) cancels in every ratio here, so none is applied;
- the 135 → 139.57 part;
- each species class's part, one at a time;
- the bracket over the choices the paper leaves open;
- separately, the muon-gate stand-in.

**CANNOT AUTHORIZE:** any change to the note or the paper; any run beyond the one job below, on its own GO.

**NOT CITABLE FOR:** an unfolded effect, or a statement about the data. Every ratio here is **prior-level and
model-dependent**: it holds under MnvTune-v1's final states (which species appear at low E_avail, and how often).

## 1. The two definitions

**Ascencio *et al.*, arXiv:2110.13372v2** (PRD 106, 032001; `MINERvA:2022incl` in the note). The PDF was fetched on
2026-12-08 (sha256 `d50f142a51d264678becb8dc082e7ef8579e682e8b378cbec9b63dca55cc2f9b`) and read by `pdftotext` and
`grep`, with no model in the loop. PDF p. 3, Eq. (1), verbatim:

> "Eavail = Σ Tproton + Σ Tπ± + Σ Eparticle (1) where Tproton is the proton kinetic energy, and Tπ is the charged pion
> kinetic energy, and Eparticle is the total energy of any other final state particles except neutrons. The
> definition excludes a nucleon mass from strange baryons."

**Ours, as printed in v1:** `CVUniverse::GetEAvailableTrue()` (`MINERvA101/MINERvA-101-Cross-Section/event/CVUniverse.h:361-374`),
a closed list: protons at E − 938.27 MeV, charged pions at E − 135 MeV, π⁰ and photons at total E, nothing else.
**v2** is the same with 139.57 MeV. It is applied as binding 1's exact shift `MC_eavail − 0.00457 × n_π±`
(`nd-unfolding/eavail_pion_mass.py`; the script inlines it, and a test holds the two equal).

**Species by PDG number.** Baryon, meson and strange baryon come from the quark digits of |pdg| mod 10000, so an
excited baryon or meson is one too (13122, Λ(1405), is a strange baryon; 100221 is a meson). The `kaon` class is
narrower (below).

- **Baryon:** three quark digits (n_q1 > 0, n_q3 > 0). **Strange baryon:** a baryon whose heaviest quark is s (n_q1 = 3).
- **Meson:** n_q1 = 0, with n_q2 and n_q3 > 0.
- **Diquark:** n_q3 = 0 (for example 3101). It is neither, and falls in `other` at total E.
- **The `kaon` class** is the ground-state kaons only (K±, K⁰, K⁰_L, K⁰_S). Any other meson, an excited kaon such as
  K*⁰ (313) included, is in `eta_other_meson`. The distinction moves no energy in the full Ascencio sum. It moves
  energy only between two one-at-a-time readings. The rule is for ordinary hadron codes. The JSON's `census_pdg` lists
  every (code, class) pair that occurs, so the readout can see each code's class.

**Where they differ, and what this computation does with each:**

| | ours (v1) | Ascencio Eq. (1) | here |
|---|---|---|---|
| charged pions | E − 135 | kinetic (no mass printed) | E − 139.57 |
| K±, K⁰/K⁰_L/K⁰_S, η and other mesons | excluded | total E ("any other") | total E |
| strange baryons (Λ, Σ, Ξ, Ω and excited states) | excluded | E − m_N ("excludes a nucleon mass") | E − 938.27 |
| e± | excluded | total E ("any other") | total E |
| antibaryons (p̄, anti-hyperons; not n̄) | excluded | silent | total E; **variant `asc_anti`**: E + 938.27 (kEAvail) |
| charm baryons, diquarks, non-primary muons | excluded | total E ("any other") | total E (class `other`) |
| neutrons, antineutrons | excluded | excluded | excluded |
| nuclei and GENIE pseudo-particles (\|pdg\| ≥ 10⁹) | excluded | silent | excluded (declared; kEAvail excludes them); counted in the census |
| neutrinos | excluded | silent | excluded (declared) |
| the primary muon | excluded | excluded (E_avail is hadronic) | excluded: the first particle with pdg 13 and E = `mc_primFSLepton` E |
| a negative sum | kept | silent | kept; **variant `asc_clamp`**: max(0, ·) (kEAvail) |
| protons, π⁰, photons | as Ascencio | kinetic, total, total | the same on both sides |

The new sums, the n_π± count and the K6 threshold run in float64 whatever the stored dtype. K3 alone recomputes v1 in
the producer's own arithmetic. The JSON records the stored dtype (`fs_E_dtype`).

**Not a definition term:** MnvTune-v3's 25 MeV removal energy. PDF p. 8 says "any charged-current resonance process
that produces at least one proton has 25 MeV deducted from Eavail … The shift is made to both the true generator
quantity and the reconstructed quantity in the simulation." It moves truth and reco together, so it shapes their prior
and response, not the observable (the director agreed, 2026-12-08). It is not applied here.

**One-at-a-time:** `v2 + <class>` adds a single class of Ascencio's extra terms to v2. The classes are `kaon`,
`eta_other_meson`, `strange_baryon`, `e_pm`, `antibaryon` and `other`. Each reading is one shift of cell membership on
its own. **The class ratios do not add up to the full ratio.** Membership is a step: a row may leave the cell only
under two classes together, or leave under each alone and be counted twice. So they are not a decomposition.

## 2. The grid and the gates

The two cells are `compare_ascencio_fullcov.py`'s common super-cells, as RE-1's P4 readout used them for the note's
9.2 % and 6.0 % (`RE1-REPORT-2.md:342`): **E_avail ∈ [0, 0.4) GeV, q3 ∈ [0.4, 0.6) and [0.6, 1.2) GeV/c**.

**Precision.** The cell edges and the pz < 20 gate act on each coordinate's float32 value, which is what MCgen holds
(MP-2's cast). `0.5999999999999` is in [0.6, 1.2) after that cast. The row admission below is in float64, as the
producer admitted MCgen rows. The comparison indexes its 4D product through `gmask`. This package does not check
whether `gmask` leaves out any 4D bin in these cells. It reproduces the cells from their edges.

- **Primary gate `pz_lt_20`:** the 4D's phase space with pz < 20 GeV/c, the comparison's stand-in (`PZ_MU_MAX`).
  - The phase space: pT ∈ [0, 4.5], pz ∈ [1.5, 60], θ_μ < 20°, finite coordinates, and a **raw** `w_truth` in
    [0, 10⁴) (the cut is on the raw weight, before the POT scale, as step 0 and the producers apply it).
  - The same gate on both sides, so the ratio is the definition alone.
- **Priced separately, `pmu_lt_20`:** 1.5 < p_μ < 20 GeV/c in place of pz < 20, i.e. Ascencio's muon cut (PDF p. 3:
  "θµ < 20◦ and 1.5 < pµ < 20.0 GeV"), on the physical momentum.
  - **Limit:** MCgen holds only rows inside our box. Events with p_μ > 1.5 but pz < 1.5 GeV/c are in their phase
    space and not in ours, and are absent from both gates.
  - The box's pT ≤ 4.5 edge removes nothing here: pT_μ = |q_T| ≤ q3 < 1.2 GeV/c in both cells.

## 3. Controls, with their pass rules fixed before reading

Any failure exits 3 and writes nothing, including a failure to write the output or a non-finite number in it. It still
reports any input whose atime moved. A changed atime or path identity after an input's complete read exits 4 and also
writes nothing.

| | control | pass rule |
|---|---|---|
| K1 | each S1 dump's sha256 | equals `s1_receipt.json`'s (`PINS`, held equal by a test). Hashed and loaded through **one** O_NOATIME descriptor. Its device, inode, size and mtime are unchanged from the path's stat, both before and after the load. ctime is not compared, since a chmod or chgrp moves it with the bytes unchanged |
| K2 | rows and first MCgen row per dump | equal the receipt's; contiguous; 32,849,103 in all; particle offsets consistent |
| K3 | v1 recomputed from the particle list | equals the stored `MC_eavail` **numerically on every row** (MP-2's own C3; == treats ±0 alike) |
| K4 | the primary muon | found in every row (pdg 13 and E = `mc_primFSLepton` E). The excess matches are counted (`K4_extra_primary_muon_matches`); the first is taken, which leaves the energy sum unchanged |
| K5 | step 0's numbers on the same rows | `rows_kept` exact (32,846,302); `sum_w` and the w-mean of n_π± within 1e-9 relative; each of the 7 fine-bin 135 → 139.57 relative changes within 2e-6 absolute, a NaN failing. Against `eavail-switch-pricing-20261031/step0/step0.json`, read from the 5D omnifile, an independent route to the same rows |
| K6 | charged pions at or below 139.57 MeV, in double | none; refused at the first (step 0 measured 0 of 34,858,834) |
| K7 | v2 against the particle-level recompute at 139.57; Ascencio against ours139 + the class terms | every definition finite on every row, and within 1e-4 GeV per row. That is 0.1 MeV: 1000× below the 100 MeV bins and 45× below the one pion's 4.57 MeV shift that K7 exists to catch. It is above the float32 rounding of one stored energy below 2 TeV. A row of many float32 energies can sum past it (thirty 70 GeV float32 protons give 1.03e-4 GeV, a synthetic case). The JSON records the stored dtype |
| K8 | the energy of every particle a definition counts | finite (a NaN would drop a row from a cell silently). An excluded particle's non-finite energy enters no sum. It is counted (`K8_nonfinite_excluded_particles`), not refused |
| — | each input's atime and identity | unchanged after it is read (every input is opened with O_NOATIME) |

## 4. The readings, fixed before any number is read

Per cell, at prior level:

- **R = σ_v1 / σ_asc**, the primary number: how much higher our printed definition puts the cell than Ascencio's, on
  the same events. It goes beside the measured 1.092 and 1.060 (9.2 % and 6.0 %).
- **σ_v2 / σ_asc** (the 139.57 definition) and **σ_v1 / σ_v2** (the pion-mass term alone).
- The bracket: R with `asc_anti` and with `asc_clamp`.
- The one-at-a-time readings, σ_v1 / σ_(v2+class), which are not additive (section 1).
- **The residual after the definition:** 1.092 / R and 1.060 / R. That is what of the data offset the definition
  difference leaves, under the model. It is **readout arithmetic** on the JSON's R and the note's two numbers. The
  script does not compute it, so that no measured number is hard-coded in the producer.
- **The muon-gate term**, σ(pz < 20) / σ(1.5 < p_μ < 20), for v1, v2 and Ascencio, with errors (the JSON's `gate`).

MC-statistics errors come from the per-row delta method, Var R = Σ w² (a − R b)² / S_b², where a and b are each row's
membership. They are computed as numerator-only, denominator-only and shared sums. A zero denominator gives `null`,
never a division.

**Wording.** No PASS, "explains" or "consistent" wording. The proposed note sentence states R per cell, prior-level
under MnvTune-v1, beside 9.2 % and 6.0 %, with the bracket. The note is the director-note lane's (a later push).

## 5. The run

- **One debug job, `eav139_asc`:** 1 node, 20 minutes (0.33 node-h held, under the director's 0.5 cap). Expected
  about 0.1 node-h.
  - **Basis:** MP-2's S1 job `60045652` read the source ROOT in 230 s (0.064 node-h). This script's `process()` took
    7.8 s per 3M synthetic rows on this laptop at a 2 GiB peak. That is about 90 s for 32.8M rows, plus reading
    13.7 GB twice through one descriptor (sha256, then load).
- **Inputs:** MP-2's twelve S1 dumps, `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1/s1_<pl>.npz`. They are
  unprotected, with a last recorded atime of 2026-10-24.
  - The connect's purge-age gate refuses within 7 days of the 56-day window, i.e. from about **12-12**.
  - The job reads with O_NOATIME, so it does not move their purge exposure. That is the step-0 precedent; whether to
    refresh instead is cov2d's call.
- **Connect:** `eav139_asc_connect.sh` (`submit OUT M`, `fetch JID OUT M`). Its gates are binding U1's connect
  template, copied; a test holds every copied code line equal to the template.
  - **The changes from the template:**
    - No deploy clone: two files are uploaded on stdin and checked by sha256 on the remote.
    - The S1 inputs.
    - The fetch of one JSON.
    - The r1 read's fixes, which the template does not have:
      - the ack id and the exempt pair must appear as whole fields. The ack text is split only at whitespace and at
        `, ; = ( ) " ' < >`, and a field matches exactly or with one final `.` or `:` dropped. So `token=ID,`,
        `token ID: launch_by` and `exempt=PAIR.` match, while `ID-old`, `old/ID/new`, `ID...`, `PAIR.x` and `1PAIR`
        do not (the U-C token read r1 found that the first rule let `/` and repeated periods through);
      - the sacct fence pairs (id, name) exactly. It refuses a row that is not three fields, a row whose name starts
        `eav139_` (padding stripped) with an id or name that is not well-formed, and a log line that is not
        `id limit name` (split at any whitespace). Other lanes' rows may carry any id, name or State, such as
        `CANCELLED by 1001` or `other_eav139_notes`;
      - the purge parser refuses duplicate and malformed lines, and atimes more than 600 s in the future (its clock is
        read before the stats).
  - **The fetch verifies:**
    - the sacct row: COMPLETED 0:0, debug, m3246, within 1200 s, one node;
    - `out/` holds exactly `defratio.json`;
    - the JSON's sha256 equals the job's own line;
    - the job ran M's script and job file;
    - the JSON's code digest and input digests are M's and the pins;
    - the JSON parses with no NaN or Infinity;
    - K3, K5, K6 and K7 are literally `true`;
    - every cell holds every ratio and gate quotient, each well-formed. That means finite S_a ≥ 0 and S_b ≥ 0. When
      S_b > 0, the ratio must equal S_a / S_b, pct must equal 100 (ratio − 1), and the error must be finite and ≥ 0.
      When S_b = 0, all three are null. An empty cell is a valid output, which the readout reports, not a fetch
      refusal.

    The JSON lands as `defratio.unverified.json` and takes its name only after all of that passes.
  - **The fence:** our own jobs refuse unless cov2d's ack exempts them. Of the eav139_ jobs, only U-C's (`eav139_u1c`,
    its id read from EAV139_LOG) may be exempt.

## 6. Files

| file | role |
|---|---|
| `asc_defratio.py` | the computation (self-contained: stdlib + numpy) |
| `eav139_asc.sbatch` | the job |
| `eav139_asc_connect.sh` | the submit and fetch connects |
| `test_asc_defratio.py` | synthetic S1 dumps against an independent per-row reference (explicit PDG tables, scalar sums), designed edge rows (negative sums, the float32 q3 edge, both p_μ edges, raw weights 12000 and 9000 at POT scale 0.25), every refusal, and the pins, step-0 constants, grid and shift held to their sources |
| `test_asc_connect.py` | the connect on a private clone with a stub ssh (binding 3's recorded showquota, iris, pmset and ioreg fixtures) |
| `mutants_asc.py` | mutants of all three files, on a clone |
| `receipts/suites/` | both suites, verbose, at `25e1e2fe` (29 and 20 tests, rc 0) |
| `receipts/mutants.txt` | 98 of 98 mutants killed at `25e1e2fe` |
| `receipts/ack-rule-rev2.md` | the connect's ack and fence rule after the U-C token reads, with the defects found and fixed |
| `receipts/read-r1/` … `read-r3/` | three second reads (codex-school2, codex-school2, codex-school; `gpt-6.2-sol` high), each verbatim with its prompt, header and dispositions. No read found a blocker after r1's raw-weight cut was fixed |
