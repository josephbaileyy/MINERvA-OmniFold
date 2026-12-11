# RC12 of the Zenodo deposit: the note's symbols as the deposit's names (2026-12-09)

Joseph asked for the deposit's notation to be fixed while the deposit can still change. The note-director recommended
it. The deposit is the compute-director's, the note text the note-director's, and the upload Joseph's only
(DECISION 2026-12-09 e). These tools build `~/codex-reports/note-measurement/zenodo-draft/package-rc12/` from RC11's
package, which stays unchanged in `package-rc11/` (superseded; see `../UPLOAD-MANIFEST.md`). Nothing here was uploaded.

**RC12 is RC11 renamed.** App. D.3 of the note (`docs/analysis-note/appD_reproducibility.tex`, "Deposit notation", at
`bddd2bec`) maps 11 of the records' symbols to the note's. RC12 gives the deposit's files and arrays the note's names,
and changes no number: every renamed file's bytes and every renamed array's `.npy` bytes are RC11's.

| file | what it is |
|---|---|
| `RENAMES.tsv` | **The old → new table.** One row per renamed file or npz key (package and replay), and one `-` row for each D.3 pair that names nothing in the deposit (C_Z, C_total, "the baseline covariance"). Columns `d3_old` and `d3_new` are D.3's LaTeX verbatim. `symbol` is the ASCII stem RC12 uses. |
| `rc12_names.py` | D.3's pair parser, the table reader, and the byte-exact npz key rename (members' bytes, compression and order kept) |
| `build_rc12_replay.py` | the RC12 replay tarball from RC11's (`build-rc12-replay.log`) |
| `build_rc12.py` | package-rc12 from package-rc11 (`build-rc12.log`) |
| `check_rc12.py` | **the proof** (`check-rc12.log`: CHECK RC12: PASS), and `negctl_rc12.py`, its negative controls (`negctl-rc12.log`: 23 mutants, each caught at its own check, and the unmutated baseline passes) |
| `verify_rc12_replay.sh` | `verify_rc.py` on the packaged tarball, in a fresh venv per interpreter (`verify-rc12-replay.txt`) |
| `fig7_from_subset.py` | the note's Fig. 7 drawn from the figure subset alone (`fig7-from-subset.log`) |
| `fig-subset/` | cov2d's export of the subset (2026-12-09): `fig_arrays_fig2fig3.npz` (sha256 `1c5072b3`), `check_subset.py`, and cov2d's `README.txt` |
| `src/` | the edited sources: the package README, and the replay's README, `code/twod_numbers.py`, `code/verify_rc.py` and `code/figs/make_figs.py` |
| `rc12-21f3cfad-SHA256SUMS.txt` | a byte copy of package-rc12's `SHA256SUMS` |

## The names

| D.3: records' symbol | D.3: the note's symbol | RC12 name | renamed in the deposit (RC11 → RC12) |
|---|---|---|---|
| `$Q_R$` | `$\CrepTwoD$` = V^(2D) | `V_2D` | 2D npz keys and CSVs `Q_R`, `Q_R_systematic`, `Q_R_statistical`, `Q_R_training_seed`, `Q_R_run_period`, `Q_R_without_run_period` → `V_2D`, `V_2D_systematic`, ... (package and replay) |
| `$C_{\mathrm{rep}}$` | `$\CrepFiveD$` = V^(5D) | `V_5D` | `sixteen-cell/C_rep.csv`, key `C_rep` |
| ``` ``the baseline covariance'' ``` | `$\CrepFiveDzero$` = V_0^(5D) | `V_0_5D` | not deposited |
| `$C_e$` | `$V_{\mathrm{stat+syst}}$` | `V_stat_syst` | `sixteen-cell/C_e.csv`, key `C_e` |
| `$C_e^{\mathrm{infl}}$` | `$V_{\mathrm{stat+syst}}^{\mathrm{infl}}$` | `V_stat_syst_infl` | `sixteen-cell/C_e_infl.csv`, key `C_e_infl` |
| `$C_{\mathrm{total}}$` | `$\Csub$` = V_stat+syst + V_prior | `V_stat_syst+V_prior` | not deposited |
| `$C_{\mathrm{model}}$` | `$V_{\mathrm{prior}}$` | `V_prior` | 2D `C_model_fractional`, `C_model_abs` → `V_prior_fractional`, `V_prior_abs` (package and replay); `sixteen-cell/C_model.csv`, key `C_model` → `V_prior` |
| `$C_{\mathrm{resp}}$` | `$V_{\mathrm{resp}}$` | `V_resp` | `sixteen-cell/C_resp.csv`, key `C_resp` |
| `$C_{\mathrm{PL,5D}}$` | the five-dimensional `$\Crun$` = V_run | `V_run_5D` | `sixteen-cell/C_PL5D.csv`, key `C_PL5D` |
| `$C_Z$` | `$V_Z$` | `V_Z` | not deposited |
| `$C_{EW}$` | `$V_{EW}$` | `V_EW` | key `C_eavailW` of `result-products-5d/covariance_eavailW.npz` |

The macros are `docs/analysis-note/preamble.tex`'s: `\CrepTwoD` = `V^{(2\mathrm{D})}`, `\CrepFiveD` = `V^{(5\mathrm{D})}`,
`\CrepFiveDzero` = `V_0^{(5\mathrm{D})}`, `\Csub` = `V_{\mathrm{stat+syst}}+V_{\mathrm{prior}}`, `\Crun` = `V_{\mathrm{run}}`.
Suffixes are kept (`Q_R_systematic` → `V_2D_systematic`). Not renamed: `projection_matrix_M_eavailW` (the note's P; not
one of D.3's pairs), the file name `covariance_eavailW.npz`, and `result-products-5d/_build_report.json`, the five-axis
build record, byte-identical to RC11's. That record keeps the records' names, and its `files` entry for
`covariance_eavailW.npz` is RC11's file's sha256. The package README says so.

## What else changed

- **The replay** (`minerva-omnifold-article-release-rc12.tar.gz`, `ce1b5859`), against RC11's (`77b63784`):
  `data/twod/result_2d.npz` with the 2D renames, and `code/twod_numbers.py` reading them; README.md;
  `expected/values.tex` (below); the figure subset `data/figs/fig_arrays_fig2fig3.npz` with `code/figs/check_subset.py`;
  `code/figs/make_figs.py --figs` (default `1,2,3`); and `code/verify_rc.py` step 7, which runs `check_subset.py` (no
  `--parent`) and requires Figs. 2 and 3 drawn from the subset to be byte-identical to those drawn from
  `data/figs/fig_arrays.npz`. The other 30 members are RC11's bytes.
- **`data/figs/fig_arrays.npz` stays** (72394a2b, RC11's bytes). Its `cov_*` arrays are on cov2d's protected list. The
  compute-director ruled that RC12 is rename-only and removing content is a separate decision. cov2d cleared running
  `verify_rc.py` here (local, shipped code paths only, the sha checked by command first, logs quoting only the compared
  numbers). It also cleared `../make_upload_manifest.py` section E unchanged apart from renames: its diff went to
  cov2d first.
- **`expected/values.tex`** is the note's `docs/analysis-note/values.tex` at main `93efb0d2` (the compute-director's
  ruling (a), the RC10 precedent). It defines RC11's 154 macros with the same values, plus `\tuneVoneTot`, which no
  replay step checks. No number the replay checks changes.
- **The package**: README.md (file rows, "Covariance names", the reading example, the replay's name) and the replay pair.

**Delta: the final build.** `values.tex` may change again before Joseph uploads, for example in the note-director's
App. D pass after RC12. So the final build must run at the latest main before the hand-off. `build_rc12_replay.py`
takes `values.tex` from `origin/main` and records M and the sha. `../make_upload_manifest.py` checks it against main
when it runs, and it reports drift as gap E. A rebuild changes the replay's sha256 and the package's `SHA256SUMS`.
Before the rebuild, the replay README's "main <M8>" line is updated and `build_rc12_replay.py`'s `SRC_SHA` pin for
`README.md` is refilled from the file. That pin is the reviewed version, so the README diff goes to review with it.
After the rebuild, `build_rc12.py`'s `RC12_REPLAY_SHA` and the manifest's pins are refilled from the logs.

## Commands (miniconda3 Python 3.12.2, numpy 1.26.4; `ZD=~/codex-reports/note-measurement/zenodo-draft`)

```
python3 -I rc12/build_rc12_replay.py REPO $ZD/package-rc11/replay/minerva-omnifold-article-release-rc11.tar.gz rc12/fig-subset $ZD/work/rc12/replay-<M8>
python3 -I rc12/build_rc12.py $ZD/package-rc11 $ZD/work/rc12/replay-<M8> rc12/src/package-README.md $ZD/package-rc12
python3 -I rc12/check_rc12.py $ZD/package-rc11 $ZD/package-rc12 REPO
python3 -I rc12/negctl_rc12.py $ZD/package-rc11 $ZD/package-rc12 REPO <scratch>
bash rc12/verify_rc12_replay.sh $ZD/package-rc12/replay/minerva-omnifold-article-release-rc12.tar.gz <scratch> ~/miniconda3/bin/python3 ~/.local/bin/python3.11
python3 -I rc12/fig7_from_subset.py REPO rc12/fig-subset/fig_arrays_fig2fig3.npz <scratch>   # in the replay's venv, SOURCE_DATE_EPOCH=0
python3 -I -B make_upload_manifest.py REPO $ZD/package-rc12 $ZD/package-rc11
```

`build-rc12-replay.log` and `build-rc12.log` print absolute output paths. cov2d's export directory was
`~/director-tools/hub/exports/fig_arrays-20261209/`, byte-identical to `fig-subset/`.

## Fig. 7 from the subset

`fig7_from_subset.py` loads the repository's `publication/release/figs/make_figs.py` unchanged (`fd138d37`, the producer
note-figlabels-20261129 used) and calls its `fig2()` on the 8-array subset. The checks:
- the printed text (`pdftotext -raw`, 167 tokens: every cell value, tick and colour-bar label) equals the installed
  `docs/analysis-note/figures/paper_fig2_joint.pdf`'s (`2d599dea`);
- the 200 dpi grey renders are identical pixel for pixel.

The PDF bytes differ (`df4861de` rebuilt, with the same matplotlib 3.11.2 and the same embedded fonts). The installed
file was drawn in an environment this lane may not open (`~/cov2d-work/figenv/mpl3112`), so the cause of the stream
difference was not pursued. The note's figure is unchanged.

## Second read (2026-12-09)

One full read of both commits (codex-school, gpt-6.2-sol, high effort; codex-school2 was at its usage limit). Its
findings and what was done:
- **Fixed, with a negative control each** (four ways `check_rc12.py` passed a wrong package): README.md or the replay
  companion could be missing; a row could move to another D.3 pair, or systematic and statistical could swap;
  removing the replay's rows let a changed replay array through; duplicate or symlink tar members were not seen.
  `negctl_rc12.py` has the controls, including those three passing cases.
- **Fixed**: the builders now check each renamed npz and the companion's digests; the edited replay sources are
  pinned by sha256; values.tex's added macros must be exactly `\tuneVoneTot`; the runner counts every failed step;
  the manifest's `e_ok` requires values.tex at M, and the proof's and the controls' logs must name the current
  RENAMES.tsv and `check_rc12.py`; `make_figs.py --only` became `--figs`, so RC11's `--o` (for `--outdir`) still
  works; `rename_npz` refuses a non-.npy member.
- **Not changed**: a re-encoded npz stream can differ from RC11's file bytes. The member bytes are what is proved,
  and the manifest's section D, which hashes a fresh encoding, can only report a false NO, never a false yes.
  `fig-subset/check_subset.py` is cov2d's file, and its set of keys would hide a duplicate member. The shipped
  verifier pins the subset's sha256, so it still rejects any other subset. This is reported to cov2d through the
  compute-director, not edited here.
- **The note's text, the note-director's**: D.3 still says the deposit keeps the earlier symbols; RC12 makes that
  sentence wrong, and the App. D rewrite fixes it.

**The delta read** (one, codex-school, gpt-6.2-sol, high) confirmed that those four cases are closed. It found these,
now fixed:
- a directory under a file path (`README.md/extra`) passed, and the changed and added replay members were accepted
  by name alone. `check_rc12.py` [5] now inventories directories (`rc12_names.tar_inventory`: none under a file, none
  empty, RC12's directories are RC11's). It requires the edited sources and the subset pair to match
  `build_rc12_replay.py`'s sha256 pins, and values.tex to keep RC11's macros and add exactly `ADDED_MACROS`;
- `\renewcommand`, `\def` or `\let` could change a macro after its `\newcommand`. `rc12_names.macros` now refuses
  them, for both the builder and the proof;
- the logs now name every file the proof runs (`rc12_names.py`, `build_rc12_replay.py`). The controls' log also names
  `negctl_rc12.py` and the package's `SHA256SUMS`. The manifest requires all of them and exactly 23 passing controls;
- the rebuild steps above now include the README's `SRC_SHA` pin; the runner also counts its version probe and
  `pip freeze`; `OLD_NAME` accepts any suffix that `stem_of` does;
- 5 more controls (README.md twice, a symlink, a directory under README.md, a changed RC11 macro, a line added to
  `verify_rc.py`). Each names a message its own guard prints, so one guard cannot stand in for another.

Not changed after the delta read, because no further read is allowed: `make_figs.py`'s "wrote" list stats existing
`fig*.pdf` entries, so a dangling `fig*.pdf` symlink already in the output directory stops a run, and a rewrite with
an unchanged nanosecond mtime would be left out of the list. Both are cosmetic, in a scratch output directory.
