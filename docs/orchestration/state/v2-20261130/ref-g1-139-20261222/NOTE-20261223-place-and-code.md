# Dated note to the declaration of REF-G1-139: where the steps run, and how the code follows it

**By** ibu-chi, 2026-12-23. For `fs4-readout` to read, with the code. `tier3-design` saw this note on 2026-12-23
and is not a reader, because it had seen central values. The bound text `DECLARATION.md` (sha256 bcad6b52…) is unchanged. **No version-2 input, product value or assembly was opened to write this or the code.** The products
were hashed, and the metadata of five of them was read.

## 1. One place for the limits and the central read (the director's decision, 2026-12-23)

Section 4 of the declaration says "Where: NERSC". For two steps this changes:

| step | where |
|---|---|
| replay units (`central`, `gibu1`) and version 2's IBU units | NERSC, as declared |
| **the limits and the central read** | **the fleet machine only:** node `omni-fleet`, Python 3.12.16, NumPy 1.26.4, one thread for OMP, OpenBLAS and MKL |

- **Why:** every OmniFold product they read is already on that machine. It saves two jobs and about 4,400 staged files at NERSC.
- **Only there.** The program refuses on another machine, version or thread setting (`reader_environment` in `config.json`), so nobody
  can choose between two runs.
- **The order shows in the commits.** The limits file is committed and pushed first. The read refuses unless that file, at the given
  sha256, is in the checked-out commit and that commit is on the remote.
- **No limit is widened.** Every control must pass there at the limit already fixed. If one fails, it is a stop to the director.
- The read opens version 2's assembly for G-cells, so it comes after the director's V2-OPEN. The limits step doesn't open it.

**The replay's comparison** (two small unit files against the committed 135 record and IBU-1's reference) also runs there, by the same
program: allowed by the director, 2026-12-23. Its limits (`config-replay135.json`) are committed before the two unit files come home.
The units themselves run in A1's environment, as declared.

## 2. How the code follows the declaration

- **Its own folder.** The code is in `nd-unfolding/ref_g1_139/`, copied from `nd-unfolding/ref_g1/` and changed. The old folder stays
  as it was, because the missed-event test, the measurability study and the prior-retention study pin its files by sha256.
- **Two configurations, one program.** `config-replay135.json` allows only `central` and `gibu1`, on the 135 MeV inputs. `config.json`
  is version 2. Its units, the limits and the read refuse until the replay's PASS is committed, pinned, and made with the same code.
- **Completeness (KNOWN_ISSUES 113).** A replica's IBU completeness now uses the un-resampled truth weights, taken from the same
  function as set A's. Prior, response and within-cell shares keep the resampled ones. G-draw compares these weights too.
- **The statistical covariance** in the limits is drawn from its exact Wishart law (Bartlett's decomposition).
- **Pins.** Three modules have changed since IBU-1: `s5c_pseudo.py`, `s5n_pseudo.py` and `s5c_unfold.py`. The declaration names the last
  two. All three are pinned again, and G-IBU1 tests them bit for bit.
- **Listing.** `listing-139.json` names the 2,181 OmniFold products with the sha256 that each class report accepted. All 2,181 files on
  the machine matched on 2026-12-23. `make_listing_139.py` writes and checks it.
- **Units.** Each records the program and the settings it was made with. The limits and the read refuse a unit of any other origin. A
  verdict pinned later leaves finished units valid.
- **R2** is not made while the closures have no class verdict; the readout then says so.
- **Class verdicts.** The central value, set A and the universes are pinned. The model unfolds' verdict is still open (null), and
  version 2's units refuse until it is filled in.

- **Tests.** 59 tests on made-up data. All 72 planted faults were caught, and the two changes that cannot alter a result were not
  (`code/mutants-result.txt`).

## 3. Still open before a run

1. The outside read of this code.
2. The replay, under its own GO; then its record is pinned in `config.json`. Its launch checks the size and sha256 of the staged copies of
   the two 135 MeV inputs before it submits, so no separate look is needed. `config-replay135.json` names one copy
   (`ensemble-stage-20261208/inputs`). Nobody has checked yet that it is still there; if it isn't, nothing is submitted.
3. The model unfolds' class verdict.
4. The launch packages for the replay and the units, with their own checks. One universe unit is timed first; a projection above 5 node-hours is a stop.
