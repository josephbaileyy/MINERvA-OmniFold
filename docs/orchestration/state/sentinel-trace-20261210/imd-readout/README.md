# IMD READOUT: the inverse-muon-decay term for v2's comparison with Ref. [7] (2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), under the director's GO of 2026-12-10, which followed its ruling (a′)
(`../ref7-imd/README.md`, "DIRECTOR RULING"). Local code only: no NERSC, and no change to `ensemble_common`, any bound
blob, writer, input or pin.

## What it does

The 1,327 IMD rows (ν_μ e⁻ → μ⁻ ν_e; `../imd-query/run-20261210/VERDICT.md`) have no true q3, so they enter no fine cell.
- The union-grid side file bins only `fine_index >= 0` rows (`nd-unfolding/ensemble/ensemble_common.py:189-197`), so it
  can never carry them.
- They are, however, in every data unfolding's per-event weight column (one column over the shared kinematics rows,
  `ensemble_common.py:243-262`).

`imd_readout.py` turns one set of per-event weights into the IMD term on Ref. [7]'s published (pT, p∥) grid, in
cm²/(GeV/c)² per nucleon. Each row contributes `cm2_per_m2 · w / (flux[fine pT bin] · n_nucleons · data_pot)`, and
each bin is divided by its area. This is the EVW5D formula (`constants.json` "formula") with completeness set to 1.
- On the EVW5D central, completeness is 0.99959–1.00037 on all 10,694 good cells (`receipts/completeness.txt`, from
  `receipts/completeness_probe.py` on the pinned constants).
- The flux is equal across the 14 pT bins to about 2e-16 relative: 2 distinct float64 values (same receipt).
- The script still uses each row's own fine-pT-bin flux, so it does not rely on that.

For v2, the comparison with Ref. [7] is then `project_pt_pz(union side) + IMD_m` for each member m, so the term's
variance and correlations come from the same replicas.

**Row selection.**
- The rows are the committed `imd-rows.txt`. As sorted little-endian int64, its sha256 equals `ROW_PINS["q3_undefined"]`
  (`../imd-query/imd_remote.py`; a test holds the two equal). They are NEVER selected by `fine_index < 0`, which also
  holds the 1,474 W rows (`../imd-query/run-20261210/VERDICT.md:13,39`).
- Controls on each input:
  - every pinned row carries the q3 sentinel and has `fine_index < 0`;
  - the q3-sentinel population is exactly these rows;
  - the float32 (pT, p∥) digest equals the pin;
  - weights are finite and non-negative;
  - every row lies inside the published grid;
  - a row whose bin changes when the edges are compared in float32 rather than float64 is refused (the truth columns
    are float32; no real row is refused, as the central run passes);
  - each per-event column's `dtype` meta equals its stored dtype.

**Sources.**
- `--evw5d` takes an EVW5D-style `weights.npz`.
- `--table` takes a v2 kinematics table (`ensemble-kinematics/1`), with `--column PATH=SHA` for each per-event column
  (`ensemble-column/1`).
- Every input is sha-pinned. `--out` must not exist.
- Exit codes: 0 OK, 2 usage, 3 refused, in which case no output is written.

## Declared gaps (director ruling, 2026-12-10)

1. **Dumper classes: the IMD term is UNVARIED.** This covers laterals 10 (including §8), C_resp 11 and run periods 34
   (`../../measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md:215-217`).
   - Their MC has no IMD rows at all: `und.collect_signal_nd` drops non-finite truth
     (`nd-unfolding/unfold_nd_omnifold_unbinned.py:494-498`), and `s5p_input_dumps.lateral` calls it (`:160`).
   - `make_column` writes 0 for a row the member lacks (`ensemble_common.py:243-259`), so such a column would silently
     give an IMD term of 0. The script therefore REFUSES any column with `n_rows_present` below the table's row count,
     or with a different row-set digest.
   - Those members take the central's IMD term.
   - **Where this matters:** the term is large in three published bins at pT 0–0.075 GeV/c: p∥ 20–40 (IMD carries
     28.4 % of ours + IMD), 15–20 (24.3 %) and 40–60 (17.6 %), plus p∥ 10–15 (14.6 %) (`crosscheck.txt`). In those bins,
     the muon-energy-scale lateral variation of the IMD term is not propagated.
2. **Pseudo-experiments: declared, not fixed, in v2.** They keep no per-event weights (DECISION-20261207b item 3), so
   closure and coverage on the published edges do not test the IMD term.

## v2.1 price: an IMD-only lateral readout

The cost is bounded from the code and the measured rates, for the director to decide.
- **What it needs.**
  - Lateral dumps that keep the sentinel rows. That means a sentinel-keeping variant of the signal collector in a NEW
    function, with `collect_signal_nd` left unchanged.
  - The 10 lateral unfoldings re-run on those dumps.
  - This readout, run on their columns.
- **Machine, MEASURED rates.**
  - 10 lateral dumps: 3,217 s on 1 CPU node, about 0.894 CPU node-h (§8 run 2, job 62951478, ens-build).
  - 10 unfolds at 0.028559 GPU node-h each: 0.29 GPU node-h at the median, or 0.35–0.37 at the measured step wall of
    507–528 s (`gpu-timing-20261023/REPORT.md`, as cited in `ENSEMBLE-DECLARATION.md` §4).
  - Total: about 0.9 CPU + 0.3–0.4 GPU node-h.
- **Gates** (calendar analogue, ens-build): about 4 h per producer change (#1984), plus a new PW, a fence and a GO for the
  dumps and the unfolds.
- **The other dumper classes:** C_resp and run periods add 45 unfolds, about 1.29 GPU node-h at the median, plus their
  input dumps (UNMEASURED).
  <!-- absence-ok: UNMEASURED labels a cost for which no run record exists; it scopes the price -->

## Comparison wiring (for routing the amendment read)

The Ref. [7] comparisons on main that would take the IMD input:
- **QUAD4-PUB** (`../../measurement-paper/5d-community-20261024/fd/quad4-pub-20261205/`). Owner: limitation-resolver;
  design for the director to bind (`DESIGN.md`). It sums the sixteen cells into muon quadrants, so it carries no IMD. It
  is the source of the "within 2.5 % in each muon quadrant" sentence, which is to be recomputed (`main_note.tex:55`).
- **proj5d-published** (`../../proj5d-published-20261207/`, `../../proj5d-published-r2-20261210/`). Owner: ibu-chi. A
  PROVISIONAL side product, not bound. It is the 205-bin comparison and the prototype of this term.
- **The ensemble's published-edge union products** (`ENSEMBLE-DECLARATION.md` C-UNION). Owner: ibu-chi for the writers;
  the five-observable lane for closure, coverage and the like-for-like wrapper. These are bound, so adding the IMD input
  to the v2 comparison is an amendment with one delta read.

Search: v2 Ref [7] comparison package; project_pt_pz; PUB_PT; quad4; proj5d over docs/orchestration/state and nd-unfolding @ 20a9f87a016ed94fecfdd6cfa53698c441c7821b

## Result on the EVW5D central (v1 weights, a validation, not a v2 number)

`run-evw5d-central/` (inputs pinned in `../../proj5d-published-r2-20261210/INPUTS-MANIFEST.tsv`; `COMMAND.txt`;
rc 0).
- The IMD integral is 1.352e-42 cm²/nucleon over 1,327 rows (Σ w_unfolded = 288.75), in 9 published bins, all among
  the 205 reported.
- `crosscheck.txt` (`crosscheck_vs_prototype.py`, committed files only) restores the term into the 12-10 comparison.

| bin | rel now | rel with IMD | Ref. [7] total unc. |
|---|---|---|---|
| pT [0,0.075) × p∥ [20,40) | −0.2836 | +0.0002 | 0.112 |
| pT [0,0.075) × p∥ [15,20) | −0.3269 | −0.1113 | 0.128 |
| pT [0,0.075) × p∥ [40,60) | −0.4167 | −0.2923 | 0.170 |
| pT [0,0.075) × p∥ [10,15) | −0.0378 | +0.1266 | 0.100 |
| pT [0.075,0.15) × p∥ [20,40) | −0.0552 | +0.0015 | 0.078 |

- The formula-based term equals the prototype's per-weight-factor estimate to 4.4e-16 in every affected bin. That is
  expected, given completeness 1 and a flat flux, and it confirms both.
- These are central values only. They show the term's size; they are not a fit or a claim of agreement.

## Files and checks

- `imd_readout.py` (sha256 `288b0cd6…`), `imd-rows.txt` (`f87efdae…`; `run-evw5d-central/script-sha256.txt`).
- `test_imd_readout.py`: 45 tests. The expected values come from an independent per-row loop. They cover the
  fine-bin flux, the half-open edges at exact edges, every refusal, the real pin and the grid constants
  (`receipts/tests-run3.txt`).
- `mutants_imd_readout.py`: 34/34 killed in a layout-preserving temp copy, after a passing baseline
  (`receipts/mutants-run3.txt`). Run 1 left M2 (the bin `side`) alive, because float32 0.075 is not exactly on the
  edge. A row at pT exactly 0.25 now kills it (`receipts/mutants-run1.txt`, `-run2.txt`). Run 3 adds M33 and M34 for
  the two checks read r1 asked for.
- Second read: see `read-r1/`.
