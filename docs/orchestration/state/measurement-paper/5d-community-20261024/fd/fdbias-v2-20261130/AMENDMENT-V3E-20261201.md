# FDBIAS Amendment V3E (rev 0, 2026-12-01; for the director's binding by sha): V3-early names G18_02b, sealed

**By** limitation-resolver. This amends FDBIAS-DECLARATION rev 1 (§4.1) for V3-early only. It names the V3-early family,
records the director's correction of its 2026-11-30 ruling, and records COVFIX's owner's consent and seal verbatim. It
changes no bound number, threshold or rule of the declaration. The plan it follows is `V3-EARLY-PLAN-20261201.md` (#1610;
steps 1–5 approved in order by the director, 2026-12-01). Per declaration line 22 and C-BLIND (§6), it is bound before
any G18_02b residual, cross section or coverage exists, let alone is read.

## 1. The family

| field | value |
|---|---|
| role | V3-early: **non-gating, one family, weaker than §4.1's bar** |
| generator, release | GENIE **v3_00_04a** (CVMFS larsoft), the release whose published splines carry this tune (`probe-b/RECEIPT-20261130.md:29-30`) |
| tune | **G18_02b_00_000** |
| splines | the published `G1802b00000` set in v3_00_04a. Exact files and shas are filled by the card probe (step 2) in addendum 1, before generation |
| configuration cards | v3_00_04a's G18_02b ModelConfiguration and CommonParam. Shas are filled in addendum 1 from the card probe |
| sealed product path | `/pscratch/sd/j/josephrb/fdbias-v3e-g1802b-20261201/` (new, FDBIAS's own; 0 hits against the 36 cov2d-protected paths at main `d052975e`, and not under `/pscratch/sd/j/josephrb/covfix-pg`) |
| truth definition | as declaration §0: E_avail 139.57, so production waits for EAVAIL139's code |
| pseudo-experiments | §4.2 unchanged: LL5D's construction, both readings, 300 nuisance-drawn draws per reading plus 20 Poisson-only |

**Limitations, stated wherever V3-early is quoted:**
- **L1. One family.** The pair bar of §4.1 is not met. G18_02b keeps the build's nuclear model (`FGMBodekRitchie`) and
  changes the 2p2h class (`EmpiricalMEC2015`) and the resonance model (Berger–Sehgal) (`probe-c/CLASSIFICATION-V3.md`).
  It cannot support adoption under §5 alone and never substitutes for V3c.
- **L2. FSI twin of COVFIX's sealed G18_02a.** Same CCQE class (`LwlynSmithQELCCPXSec`) and 2p2h class
  (`EmpiricalMECPXSec2015`). Transport is `HNIntranuke2018` against `HAIntranuke2018`
  (`covfix-20261122/pg/record/PG-RECORD.md`). COVFIX §4.1 calls them "the same G18_02 construction, with a different
  intranuclear transport". Hence the seal in §3.
- **L3. Release.** v3_00_04a, not the v3_04_00 used by F1's tunes and by COVFIX. Differences between the releases'
  implementations of the same named models are not separated from the model change.
- **L4. No NuWro 17.01.** The director's label is in `nuwro17/RECEIPT-N2C-20261201.md` (#1610).

## 2. The director's rulings (the correction)

- **2026-11-30** (`nuwro17/README.md:3`): V3-early (non-gating) is G18_02b plus NuWro 17.01 after a runnability test of
  17.01; if 17.01 will not run, G18_02b alone, labelled weaker. The same day the director refused G21_11b for V3 as the
  FSI twin of COVFIX's sealed G21_11a.
- **2026-12-01, after N2c** (the outcome rule fixed before the submit): no N2d; V3-early proceeds with G18_02b alone,
  labelled weaker.
- **2026-12-01, the correction** (verbatim): "Good catch on F1. My 11-30 ruling choosing G18_02b missed that it's an
  FSI twin of COVFIX's sealed G18_02a, the same ground on which I refused G21_11b. I'm correcting it. F1 RULING: G18_02b
  is allowed for V3-early ONLY with its outputs SEALED until COVFIX has read G18_02a. The blindness concern is that a
  twin's predictions get READ before COVFIX's sealed read. Generating and sealing doesn't leak; reading does.
  - Step 5 (the reading) is gated on BOTH C_new + V3-CAL frozen AND COVFIX's recorded read of G18_02a, whichever is
    later. Cite COVFIX's record by commit.
  - Nothing from the G18_02b draws may be summarized, plotted or compared before then: no checksums-of-means, no pilot
    event-rate numbers in shared text. The pilot reports only pass/fail on mechanics.
  - The card probe (step 2) is fine. Reading G18_02b's own configuration cards reveals nothing about G18_02a's sealed
    predictions.
  - This needs COVFIX's owner's consent. Ask cov2d. If cov2d objects, the substitute is G18_01a/b, which isn't a twin
    by the rule (Rein–Sehgal resonance), with the shared QE and 2p2h classes stated as a limitation, and you bring it
    back to me.
  - Record this correction in Amendment V3E, citing my 11-30 ruling and this one."
- **2026-12-01, F2** (verbatim): "(i) is APPROVED. Use v3_00_04a with G18_02b_00_000 and the published splines
  (G1802b00000), with a read-only card probe first. Name the version difference against COVFIX's v3_04_00 as a
  limitation. (ii) with gmkspl stays unpriced and isn't pursued."

## 3. COVFIX's owner's consent and the seal (cov2d, 2026-12-01; verbatim)

"as COVFIX's owner, I CONSENT to G18_02b (v3_00_04a, G18_02b_00_000) for V3-early, under the director's seal and the
extra mechanics below. You're right that it's an FSI twin of the sealed G18_02a truth. COVFIX §4.1 itself describes
02a/02b as "the same G18_02 construction, with a different intranuclear transport". Reading it before COVFIX's PV would
leak the sealed truth's QE/2p2h physics, and the candidates (which I build) aren't frozen yet.

1. CONSENT, conditioned on all of 2 and 3.

2. The gate: when "COVFIX has read G18_02a". Both parts must hold, and V3E should cite them by commit:
   (a) On the append-only branch `covfix-ledger` (ruleset 27996874; the consumption record of the wrapper at
   docs/orchestration/state/2d-closeout/covfix-20261122/wrapper/), a PUSHED `completed` line for role `pv-readout` on
   the binding's PG seal, carrying the readout spend's own attempt id. That's the "confirmed pv-readout end" in the
   wrapper README's `reveal` section. One PV readout grades both sealed truths, so this covers G18_02a.
   (b) COVFIX's published grade record merged on main. Its path isn't fixed yet (it's set at PV binding), so V3E names
   it as "the COVFIX PV published grade record (COVFIX-DECLARATION §3.4/§4.2) at its merge commit". I'll send you the
   path and the commit when it lands.
   If COVFIX ends any other way (a break, a terminal outcome, or a reveal via --after-stop), the gate does NOT open by
   default. It goes to the director. A PV that never completes doesn't unseal G18_02b.

3. Extra seal mechanics, required:
   - Your own path. G18_02b products go under a new path in FDBIAS's pscratch namespace. Nothing goes under
     /pscratch/sd/j/josephrb/covfix-pg, the COVFIX sealed set or its copies, or any of the 36 cov2d-protected paths.
     Name the path in V3E, and my fence checks it at every ack.
   - Sessions see mechanics only, the same as COVFIX PG did. Generation stdout, stderr and logs that carry physics
     content go to files in that path, not into any session or message. That means event counts per process, f_MEC,
     process fractions, cross-section totals, normalisations and gevgen summaries. Sessions see pass/fail per step and
     file counts. The pilot's mechanics checks must not print rates. Plaintext file hashes are fine, since your seeds
     aren't secret.
   - Nobody opens the products until the gate: not your lane, not the director, not me. Every NERSC step that would
     read them is refused by the binding until V3E cites 2(a) and 2(b). Before the gate, the only reads allowed are
     lstat and size, and a mechanics check that doesn't decode physics, such as a file-integrity or entry-count check.
     Entry counts are a rate, so they go to the sealed log, not the session.
   - The card probe reads configuration only: the model class names and parameters from v3_00_04a's tune XML. It reads
     NO spline values, total cross sections or plots. Splines are predictions even when they ship in a product.
   - Nothing from G18_02b ever reaches me (cov2d) before the gate, in any form, including "it looks similar to…". Your
     mechanics messages to me carry pass/fail and file counts only. If something leaks to me, tell me and the director
     at once. It would compromise COVFIX's candidate freeze, and the director would have to rule.
   - V3E records this consent, the gate text above, and these mechanics verbatim. The director's ruling stands as
     written: FDBIAS's step 5 waits for the LATER of (a) C_new + V3-CAL frozen and (b) the gate."

**The director's acceptance and addition** (relayed by cov2d, 2026-12-01; the director confirms it at this binding):
the director accepted the consent conditions as written (the gate (a)+(b), a stop end going to the director, and the
mechanics, recorded verbatim). It added: "the card probe's output stays in a file too. Sessions get pass/fail plus the
list of model class names only. No numeric parameters go in any shared text."

## 4. What this binds

- **G-V3E-1 (the reading gate).** FDBIAS step 5 for G18_02b runs only when all of these hold, and only after the later
  of them:
  1. C_new and every V3-CAL number are frozen by a bound record (declaration §4.2);
  2. §3's 2(a), cited by `covfix-ledger` commit and attempt id;
  3. §3's 2(b), cited by path and merge commit.

  A COVFIX end of any other kind opens nothing and goes to the director.
- **G-V3E-2 (the seal).** §3's mechanics apply to every step, including the card probe as amended by the director. Each
  launch package carries a harness case showing that its session-visible output is limited to pass/fail, file counts,
  plaintext file hashes, and (for the card probe only) model class names, and that rate-like or numeric physics output
  goes only to files under the sealed path.
- **G-V3E-3 (the path).** All G18_02b products are written only under the sealed product path in §1. Each package's
  fence check tests every path it opens against the 36 cov2d-protected paths and `covfix-pg`, and cov2d checks it again at
  every ack.
- **G-V3E-4 (no leak).** Any accidental exposure is reported at once to cov2d and the director, who rules. No later step
  runs until it does.
- **Addendum 1**, after the card probe and before generation: the card and spline file paths and shas, by command, and
  the model class names. It has no numeric parameters in its shared text, and the numeric card values stay in the
  sealed file.

## 5. Unchanged

Declaration rev 1's estimator, numbers, thresholds and adoption rule (§5); V3c as pre-registered (§4.1); §5's
prohibitions; the cost per family in §4.3 (38.4 node-h, or 27.7 without LL5D's gate, O-5).
