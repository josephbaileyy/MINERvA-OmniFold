# v1 IMD VALIDATION: the IMD term on the EVW5D central, in five of Ref. [7]'s published bins (2026-12-11)

**By** the `ibu-chi` lane (Claude Opus 5.5), under the director's add-on to the IMD readout (2026-12-10, the default
accepted). **RECORD ONLY.**
- It uses the v1 weights (the EVW5D central) and central values only.
- **Our v1 ensemble uncertainty is NOT included.** Every pull here uses Ref. [7]'s total uncertainty alone.
- It is not v1 note text, and no NERSC job ran. No bound blob, writer, input or pin changed.

## What it is

`imd_validation_v1.py` adds the inverse-muon-decay term from `../imd-readout/` (`imd_readout.imd_term`, sha256
`288b0cd6…`, imported unchanged) to the EVW5D-central projection onto Ref. [7]'s grid (`../../proj5d-published-r2-
20261210/proj5d-out.json`). It does this in the five bins named in the add-on, which are the five where IMD carries the
largest share of ours + IMD (`../imd-readout/crosscheck.txt`).

**Columns of `run-evw5d-central/validation.txt`** (densities in cm²/(GeV/c)²/nucleon):
- ours;
- IMD;
- ours + IMD;
- pub;
- rel = value/pub − 1, before and after adding IMD;
- pull = (value − pub) / Ref. [7] total uncertainty, before and after;
- the IMD term's weight spread, √(Σ cᵢ²)/area over its rows, where cᵢ is a row's cross-section contribution;
- the rows' effective count, (Σw)²/Σw².

**About the weight spread.** It is the IMD term's MC-weight size at fixed unfolded weights. It is **not** a
statistical or systematic uncertainty of the unfolding. Those come only from the v2 ensemble, where the term is computed
per member (`../imd-readout/README.md`, "Declared gaps").

## Result (`run-evw5d-central/`, rc 0)

The IMD integral is 1.351947e-42 cm²/nucleon over 1,327 rows, the same as `../imd-readout/run-evw5d-central/`.

| bin | rel now | rel + IMD | pull now | pull + IMD | Ref. [7] unc. (rel) | IMD share | IMD spread / IMD | IMD spread / Ref. [7] unc. | rows (n_eff) |
|---|---|---|---|---|---|---|---|---|---|
| pT [0,0.075) × p∥ [20,40) | −0.2836 | +0.0002 | −2.542 | +0.001 | 0.112 | 0.284 | 0.052 | 0.133 | 386 (366.0) |
| pT [0,0.075) × p∥ [15,20) | −0.3269 | −0.1113 | −2.557 | −0.871 | 0.128 | 0.243 | 0.060 | 0.102 | 289 (275.7) |
| pT [0,0.075) × p∥ [40,60) | −0.4167 | −0.2923 | −2.447 | −1.716 | 0.170 | 0.176 | 0.198 | 0.145 | 26 (25.5) |
| pT [0,0.075) × p∥ [10,15) | −0.0378 | +0.1266 | −0.377 | +1.265 | 0.100 | 0.146 | 0.051 | 0.083 | 415 (392.6) |
| pT [0.075,0.15) × p∥ [20,40) | −0.0552 | +0.0015 | −0.707 | +0.019 | 0.078 | 0.057 | 0.083 | 0.060 | 154 (146.1) |

**Reading it, central values only:**
- Adding IMD moves all five bins up.
- The three bins at pT [0,0.075) with p∥ ≥ 15 GeV/c were about 2.5 published standard deviations low. After adding
  IMD:
  - p∥ [20,40) agrees (+0.001);
  - p∥ [15,20) is −0.87;
  - p∥ [40,60) is −1.72.
- pT [0,0.075) × p∥ [10,15) moves from −0.38 to +1.27.
- pT [0.075,0.15) × p∥ [20,40) moves from −0.71 to +0.02.
- In every bin, the IMD term's weight spread is at most 0.15 of Ref. [7]'s total uncertainty.

These are pulls on the published uncertainty alone. With our own uncertainty included they would be smaller in
magnitude. This record makes no claim of agreement or tension.

## Controls

Each control refuses with exit 3 and writes no output:
- every input is sha-pinned;
- the committed `imd-term.json` and `proj5d-out.json` must name the same weights and constants;
- the recomputed density must equal the committed `imd-term.json` exactly;
- the per-row sum must equal that density;
- "pull now" must equal `proj5d-out.json`'s own `pull_pub`;
- each named bin must be found exactly once;
- `--out` must not exist.

`receipts/controls.sh` breaks each condition in a layout-preserving temporary copy of the five files the script reads.
A passing baseline runs first, and every refusal returns exit 3 (`receipts/controls-run1.txt`: CONTROLS :: PASS).

The per-row-sum check is an internal identity and has no input that breaks it alone. It is not in that run.

**Cross-check.** "rel now" and "rel + IMD" equal `../imd-readout/crosscheck.txt` in all five bins to its printed 4
decimals. That file is a separate script reading the same committed files.

## Files

- `imd_validation_v1.py`: the script (`run-evw5d-central/script-sha256.txt`).
- `run-evw5d-central/`:
  - `COMMAND.txt`, `console.txt`, `rc.txt`, `utc.txt`;
  - `validation.json`: every value, plus the six input pins;
  - `validation.txt`: the table as printed.
- `receipts/controls.sh` and `receipts/controls-run1.txt`.
