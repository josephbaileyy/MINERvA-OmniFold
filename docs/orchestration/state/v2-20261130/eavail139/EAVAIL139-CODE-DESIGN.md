# EAVAIL139 code package: design (d1, reviewed, ibu-chi, 2026-11-30)

**Under** `EAVAIL139-DECLARATION.md` rev 1 (sha256 `c626634b…`, PR #1540), §7 step 2. Draft d1 (sha256
`d19d159d…`) went to the director before any code. It authorizes nothing: no run, connect or binding.

**The director's rulings on d1 (2026-11-30):**
- **D3 (patch) plus D4 are built.** D3′ is rejected, because it would mix KI 76 into the v1 → v2 difference.
- **D1, D2, D4, D5, D6 and D7 are approved as written.**
- **D2/D5 extension.** "No marker means 135" holds only because every existing omnifile predates the marker. The
  preflight must also refuse an unmarked omnifile written after site 1. Omnifiles record no producing sha, so the
  package judges this by mtime against `MARKER_REQUIRED_SINCE_UTC` = 2026-11-30T00:00Z. That cutoff is earlier than
  any possible merge of site 1, and a copy that resets its mtime refuses too, so the rule can only fail closed.
  It is strict for v2-target runs and for the patch tool. A default (135) run still refuses a file whose marker
  says 139.57, and otherwise behaves as before, so other lanes' v1 commands are unaffected (approved).
- **D8 fix.** There is no v1 tag; tags are Joseph's. v1 reproduces from v1's last main commit, the first parent of
  the merge that lands site 1. A follow-up records it by command (declaration §8).
- **Followers and pins (approved):**
  - MP-2's control takes the loop's constant (`epm.LOOP_MPI_MEV_V1`) and refuses a marked file.
  - PET's truncation validation now differs by 4.57 MeV per π± on 135 files. That is a comment plus an O3 entry.
  - `test_p4_resume_integration`'s pinned closure grows from 7 to 8 files, a real dependency, as the
    seed_offset_policy precedent was.

Read at main `aae9cf15`. Line numbers are at that commit.

## 0. What the mapping found that the declaration did not say

1. **Every dump on the product path reads truth E_avail through one of three readers.**
   - The shared collectors `collect_signal_nd` / `collect_truth_denom_nd` (`unfold_nd_omnifold_unbinned.py:274,351`,
     axis registry `:97-102`). Through them: `nn_dump_inputs.py` (A1 `of_inputs_5d.npz`; 5B's `nn_dump` lane, A11),
     `s5p_input_dumps.py` (A3 detector dump, A4 lateral dumps), and RE-1's 3D and 4D unfolds (A13), which run
     `unfold_nd_omnifold_unbinned.py` on the omnifile inside the job (`RE1-AMENDMENT-DECLARATION.md:60,128`).
   - `sweep_bank_5d.py --dump` (A2, the bank's `cv.npz`), which binds `MC_eavail` itself (`:102,139,159,179`) and
     writes `k_ea` / `td_ea` (`:218-219`).
   - Not yet traced to a step: `3d-unfolding/unfold_3d_omnifold_unbinned.py` binds `MC_eavail` itself (8 sites);
     RE-1 does not use it. It is classified in C-READERS.
   **Traced (before the code):**
   - MP-1's dumps (A8) run `s5p_input_dumps.py lateral` (`state/measurement-paper/phase1/mp1/S1-REPORT.md`), so
     they go through the collectors.
   - F1's pseudo-data (A12) comes through the generator converters (site 2: `gen_to_xsec5d.py` injects
     `MASS_PI_PM` into its C++ E_avail) and the dumps above.
   - CT-3b's closures (A14) read dumps only (`fd_ct_closure.py`).
   C-READERS (§3) enforces the finished map.
2. **A plain re-dump changes more than the shift.** `of_inputs_5d.npz` was written by an earlier collector that kept
   the −9999 truth-sentinel rows. Today's collector drops them (KNOWN_ISSUES 76; `s5p_input_dumps.py:94-104` aligns
   around it: 0.011 % of the reco-passing weight). Re-dumping with today's code would move the 16 cells by the shift
   **and** by KI 76, and C-NULL ("byte for byte") could not pass.
3. **After site 1 changes, a rebuilt event loop is natively 139.57.** A dump-side shift applied to such a file would
   subtract 4.57 MeV × n_π± twice. Nothing in today's omnifiles says which constant built them.

## 1. Design choices (for the director's ruling)

**D1. One helper, one constant.** A new module `nd-unfolding/eavail_pion_mass.py`:
- `LOOP_MPI_MEV_V1 = 135.0`, `MPI_PM_MEV = 139.57`; the shift per pion is computed as their difference (GeV), never
  typed.
- `shift_eavail_gev(eavail_gev, npip, loop_mev, target_mev)`. It returns `eavail − (target − loop)/1000 × npip`
  in float64 when `loop = 135, target = 139.57`; it returns the input unchanged when `loop == target`; it **refuses**
  `loop = 139.57, target = 135` and any other pair.
- Sentinel rows (`eavail ≤ −9000` or non-finite) pass through unchanged and are counted.

**D2. Which constant built a file.**
- Site 1's commit also makes `runEventLoopOmniFold.cpp` write a `TNamed` `eavail_mass_pion_MeV` ("139.57") into
  every new omnifile.
- A reader takes the loop constant from that marker; with no marker it is 135 (every existing file predates it).
- Every dump records `eavail_pion_mass_mev` (the target) in its output. A dump without the key is a 135 dump.

**D3. Patch the existing dumps; don't re-dump them (recommended).** A new tool, `eavail139_patch.py`, one mode per
dump type (`npz`, `lateral`, `detector`, `bank`). Each mode:
1. reads the existing dump and its source omnifile;
2. collects `MC_eavail` and `MC_npip` through the same reader the dump used, aligning rows as
   `s5p_input_dumps.py` does (sentinel rows kept as they are);
3. **C-NULL, built in:** requires the collected, unshifted E_avail (cast as the dump cast it) to equal the dump's
   column bitwise on every aligned row, and requires each truth histogram (`denom_nd`, the detector dump's
   `{tag}_denom_nd.npy`), recomputed at 135, to equal the stored one bitwise. Any miss refuses, with no output;
4. writes a new dump in which only the E_avail truth column(s) and the truth histograms change, plus the
   `eavail_pion_mass_mev` key and the source dump's sha256.

The v2 products then differ from v1 by the shift alone, which is what C-SIZE and O5 measure. The cost is the same
read of each omnifile that a re-dump makes.

**The alternative (D3′):** a target flag on the collectors and re-dump with today's code. It's simpler, but its
products carry KI 76's row change as well, and C-NULL becomes "reproduces today's code's re-dump", not "reproduces
the dump v1 used".

**D4. The readers that run inside a job** (RE-1's 3D and 4D unfolds through the ND collectors; 5B job A's merges and
dumps; MP-1's dumps if the binding remakes them from ROOT): an explicit `--eavail-pion-mass-mev {135,139.57}` flag
on `unfold_nd_omnifold_unbinned.py` and `nn_dump_inputs.py`, passed down to the collectors (default 135, so v1's
commands give v1's bytes), routed through D1 and D2. `MC_npip` is an `int` branch, so it gets its own fail-closed
binder beside `_addr`.

**D5. Fail-closed at the consumer.** The v2 binding's preflight refuses any input dump whose
`eavail_pion_mass_mev` isn't 139.57. That catches a v2 dump made without the flag or the patch.

**D6. Float precision.** A 139.57 event loop computes `Σ(E − 139.57)/1000` in double. The shift computes
`Σ(E − 135)/1000 − 0.00457·n`. These agree to about 1e-16 relative before the float32 cast, and can differ by one
float32 ulp after it. O4's row-by-row comparison uses that tolerance (≤ 1 ulp of float32, counted), declared here
before it runs.

**D7. The seven sites change in one commit,** with their followers: `mp2_s1_dump.py:120` and the "matches
CVUniverse mass_pion=135" comments. At site 7 (PET), `M_PION_EAVAIL` becomes 139.57 and keeps its own name, with a
comment, so a later definition change stays local (`docs/EAVAIL_DEFINITION.md` §3's warning).

**D8. v1 reproducibility after the merge.** Main's event loop and generator converters become v2's. v1 reproduces
from its tag. `appD_reproducibility.tex:133` is v1 text, and it changes only in v2's note pass.

## 2. What is not in this package

- No run, dump, connect or binding.
- No note text, values or figures (those follow the runs, through Joseph and rewrite-helper).
- No change to any v1 product or record.

## 3. Tests, controls, mutants and read

- **C-SITES:** the seven sites carry 139.57 / 0.13957, and no charged-pion 135 / 0.135 remains on them or their
  followers.
- **C-READERS:** every tracked file that binds the `MC_eavail` branch, or reads `EXTRA_AXES["eavail"]["truth"]`, is
  either routed through D1 or listed as off the product path, with a reason. A new reader fails the test until it is
  classified. (Today's list has 27 files outside tests and docs.)
- **The helper's exactness:** on synthetic final states, a 135 sum shifted by D1 equals the 139.57 sum (D6's
  tolerance), with sentinels unchanged and the refusals in D1.
- **The patch tool:** each mode on stub trees and stub dumps, including its refusals: the marker present, misaligned
  rows, a C-NULL miss in a column or a histogram, a sentinel with pions, and an output path that already exists.
- **C-SIZE harness:** reads a patched dump against its source and reports the prior-level shift per cell. It is run
  only under the binding, against #622 §7.2's measured shift.
- **Mutants:** the same discipline as PTMC's. The run waits for your word on load.
- **The read:** one independent read (Grok, from a fresh directory of copied inputs).

**Open, for the binding (not this package):** which A-rows v2 needs (the README's product list); and FDBIAS's order
(your ruling: steps 0–2 on 135; V3 after this code lands; rebuilding versus carrying an adopted term is Joseph's).
