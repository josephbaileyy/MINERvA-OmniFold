# FDBIAS V3-early with G18_02b alone: plan (2026-12-01; for the director's ruling, before any run)

**By** limitation-resolver. **Why now:** N2c ended OTHER-FAIL (`nuwro17/RECEIPT-N2C-20261201.md`), so under the outcome
rule fixed before the submit, V3-early proceeds with G18_02b alone, labelled weaker (the director, 2026-12-01). This
plan names the steps, what each depends on, and two facts the director should rule on before any G18_02b work starts.
It changes no bound number. Anything run under it goes to the director by sha first.

## 1. What V3-early is, and what it is not

- **Non-gating** (the director's ruling of 2026-11-30, `nuwro17/README.md:3`). The gating V3 is V3c: COVFIX's tunes
  after COVFIX's read, frozen, with no refit (FDBIAS-DECLARATION §4.1).
- **One family.** §4.1's bar asks for a pair, at least one of which is a new generator code or a joint
  nuclear-plus-2p2h change. G18_02b alone meets neither: it keeps the build's nuclear model (`FGMBodekRitchie`) and
  changes the 2p2h class (`EmpiricalMEC2015` against Nieves or none) and the resonance model (Berger–Sehgal against
  Rein–Sehgal) (`probe-c/CLASSIFICATION-V3.md`). Its result is therefore labelled **weaker** wherever it is quoted, and
  it cannot support adoption under §5 on its own.
- **No NuWro 17.01.** The director's label for NuWro 17.01 is in `nuwro17/RECEIPT-N2C-20261201.md`. A possible N3 is a new,
  separately priced proposal after V3-early and does not block it.

## 2. Two facts for the director before anything runs

**F1. G18_02b looks like an FSI twin of COVFIX's sealed G18_02a.** From `covfix-20261122/pg/record/PG-RECORD.md`
(classes per tune, and the transport line under it):

| tune | CCQE class | 2p2h class | intranuclear transport |
|---|---|---|---|
| G18_02a_00_000 (COVFIX sealed, PG slot) | LwlynSmithQELCCPXSec | EmpiricalMECPXSec2015 | `genie::HAIntranuke2018/Default` |
| G18_02b_02_11b | LwlynSmithQELCCPXSec | EmpiricalMECPXSec2015 | `genie::HNIntranuke2018/Default` |

COVFIX's Grok rev 3 (N3-10) reads the pair as "same G18_02 construction, different intranuclear transport". The nuclear
and resonance slots of G18_02a were not read by this lane (its cards are sealed), so "only FSI differs" is inferred from
the construction name, as it was for G21_11b. On 2026-11-30 the director refused G21_11b because it is the FSI twin of the
sealed G21_11a: its residuals would be strongly correlated with those of COVFIX's blind truth. The same reasoning
seems to apply to G18_02b and G18_02a. Non-gating status does not change that, because the concern is COVFIX's
blindness, not FDBIAS's gate. **Ruling needed** (the director, with COVFIX's owner): is G18_02b allowed before COVFIX's
read?
- **If yes:** the plan below runs as written.
- **If no:** the nearest substitutes in `probe-c/CLASSIFICATION-V3.md` are G18_01a/b (Empirical MEC and Rein–Sehgal,
  hA or hN). They differ from the sealed G18_02a in the resonance model as well as transport, so they are not FSI twins
  by the rule. They still share its QE and 2p2h classes, so the correlation concern is smaller but not zero. G00_00b is
  the other option. Choosing among them is the director's call.

**F2. Splines and release.** CVMFS has G18_02b splines only as `G1802b00000` (and `G1802b0211a`) in GENIE
**v3_00_04a** (`probe-b/RECEIPT-20261130.md:29-30`). PG-RECORD's table marks `G18_02b_02_11b` "no" for a published
v3_04_00 spline. F1's tunes ran on v3_04_00, so the release choice changes the comparison:
- **(i) v3_00_04a with `G18_02b_00_000`:** uses the published splines. It needs the build's GENIE v3 setup and gevgen
  scripts extended to that release, and the tune is `_00_000`, not `_02_11b`, so the card must be read from v3_00_04a
  (probe-c read only v3_04_00 and v3_06_02h).
- **(ii) v3_04_00 with `G18_02b_02_11b`:** the same release as F1, but splines must be made with `gmkspl` for the
  target's nuclei. That cost is not priced.
- I recommend (i), if F1 allows G18_02b: it needs no new splines, and a read-only card probe settles what the tune
  selects.

## 3. Steps (each one by sha to the director first; NERSC steps under a cov2d ack)

1. **Amendment V3E (local).** It names the family, its release and tune, its card shas, and its non-gating, weaker
   status, and binds it before any of the family's residuals, cross sections or coverage are read (declaration line 22;
   C-BLIND, §6). It also states the build's and the family's shared components, as §4.1 asks.
2. **Card probe (NERSC, read-only, minutes).** The v3_00_04a `G18_02b` ModelConfiguration and CommonParam, the
   `G1802b00000` spline file's sha and size, and the release's product tree. This follows probe-c run 2's pattern and
   covers only paths outside cov2d's protected list (fence check first; login×CFS stays banned).
3. **Generation package.** Extend the v3 setup and gevgen scripts by counted, reviewed edits, with a harness and
   mutants. Then a pilot, then generation of the nominal truth, with its content frozen and committed before any draw
   is read.
4. **Pseudo-experiments (NERSC, CPU).** LL5D's construction, both readings, 300 nuisance-drawn draws per reading plus
   20 Poisson-only ones, as §4.2. The draws are committed sealed.
5. **The reading (local), later.** §4.2's decision rule needs C_new and V3-CAL's frozen numbers. Step 1 of FDBIAS is
   stopped (O-4 PERSISTS) until amendment A, so C_new does not yet exist. Until it does, V3-early's draws stay **sealed
   and unread**. When C_new and V3-CAL are frozen, the reading is computed for C_rep and C_new on the same draws and
   reported paired, labelled non-gating and weaker.

## 4. Dependencies and order

- **F1's ruling** comes before step 2.
- **EAVAIL139.** V3 truths are defined on E_avail 139.57 and run only after EAVAIL139's code lands (declaration §0).
  Steps 1 to 3 can be prepared before that. Generation (step 3's production) and step 4 wait for it.
- **Amendment A and step 1.** These gate step 5's reading, not the generation. Amendment A stays the v2 priority. This
  plan must not delay it.

## 5. Cost (from §4.3; one family)

| part | node-h |
|---|---:|
| 829 items × 0.031298 | 25.95 |
| LL5D's large-sample gate (O-5; optional for a non-gating family) | 10.68 |
| calibration and pilot, halves | 0.84 |
| generation and the 20 Poisson-only draws | 0.94 |
| **total** | **38.4**, or **27.7** without the gate |

Spline generation under option (ii) would be extra and is unpriced. Wall time is about one day after the GO, as in
§4.3. CPU only, since the gate's tie to its calibration needs the same BLAS order (§4.3).

## 6. What would be written at the end

- "V3-early (non-gating, one family, weaker than §4.1's bar): G18_02b …" with the paired C_rep and C_new statistics, or
  "sealed, unread" if C_new is not frozen by the arXiv version.
- It never substitutes for V3c, and never repairs a failed primary (§5's prohibitions).
