# RC11 of the Zenodo deposit (Joseph, 2026-11-29: "rc11")

These tools build `~/codex-reports/note-measurement/zenodo-draft/package-rc11/` from RC10's package, which stays
unchanged in `package-rc10/` (superseded; see `../UPLOAD-MANIFEST.md`). Joseph chose RC11 for the deposit (to the
director, 2026-11-29). He publishes the Zenodo record himself. Nothing here was uploaded.

RC11 is RC10 with three changes:
- **The refined 3D result's projections** (`result-products-3d-projections/`), at the director's scope (2026-11-29):
  only this work's dσ/dp_T, dσ/dp_∥ and dσ/dE_avail that the note's Figs. 6 (fig:modedecomp) and 19 (fig:3dmodels)
  plot, with their edges, from RE-1 run 2's `xsec_3d_p3.root` (`c16b622b`, landed by RE1F,
  `../../re1-3d4d-fetch-20261129/landing/`). Each array is the whole projection, catch bin included. The package
  README says which bins the figures draw, and that these are central values only: no covariance, no weights, and
  the p_T and p_∥ projections are not the 2D result. Not deposited: the three-axis grid, the 4D result, the generator
  and mode arrays.
- **The replay, rebuilt as RC11**: RC10's tarball with only README.md changed. The README now states the Python
  requirement ("Requires Python 3.11 or 3.12 ..."; `requirements.txt` resolves from wheels only on 3.11 and 3.12),
  names the note by its current title, and opens with the statement on the covariances below. Its references to the
  note are brought up to date (Joseph, 2026-11-29, "yes", to the director, on the candidate `c22a135b`): the note's
  (E_avail, W) generator figure was cut, so `fig_numbers.py`'s inputs are described as the arrays, not that figure's;
  the claim that the replay's Fig. 2 is the note's excess map byte for byte is dropped (the note's copy was
  relabelled, and `verify_rc.py` checks only that the figures are produced); "the article" becomes "the analysis
  note"; and Figs. 1-4 are named as the package's own output files. The replay README is pinned byte for byte.
- **The statement on the covariances**, at the top of both the package README and the replay README, word for word
  (Joseph's wording, relayed by rewrite-helper): "The covariances in this release propagate the specified
  uncertainty sources and do not yet include an unfolding-bias term. ..." (the full sentence is in
  `check_rc11_final.py`).

The DOI line and the version metadata are RC10's, untouched. They are Joseph's.

| step | tool | record |
|---|---|---|
| the RC11 replay tarball, from RC10's (`0ecf8122`) with README.md replaced, built twice | `build_rc11_replay.py REPO RC10_TARBALL README OUT` | `build-rc11-replay.log` |
| the package: RC10's files, the 3D projections (checked against `hXSec3D` and against the plotted points of Figs. 19 and 6), the RC11 replay pair | `build_rc11.py RC10_DIR P3_ROOT TREE README_RC11 REPLAY_DIR OUT_DIR` | `build-rc11.log` |
| the final checks: against the previous build (`rc11-9049fb4c-SHA256SUMS.txt`; only the replay pair may differ), the tarball against RC10's, the replay README against the approved candidate, the statement and the title in both READMEs, and `expected/values.tex`'s 154 macros against main's at build time | `check_rc11_final.py NEW_PKG PREV_SUMS RC10_PKG REPO` | `check-rc11-final.log` (CHECK RC11 FINAL: PASS); three negative controls, each caught by its own check, `check-rc11-final-negctl.txt` |
| verify_rc.py on the packaged tarball, unpacked into an empty directory, in a fresh venv per interpreter (`env -i`, empty HOME, the README's four thread caps) | `verify_rc11_replay.sh TARBALL SCRATCH PYTHON...` | `verify-rc11-replay.txt` |

**Earlier RC11 builds.** Four earlier builds were made and replaced the same day, each at the director's request
before RC11 was final (the `SHA256SUMS` sha of each): `23b48516` (the first), `9cb1b750` (the README's 3D bullets
wrapped and the drawn-bins sentence added), `597976ad` (the Python requirement, the replay rebuilt as RC11) and
`9049fb4c` (the statement on the covariances and the note's title; replay `b9b96d39`, recorded by #1519). Their only
differences from this build are README.md and the replay pair; from `9049fb4c`, only the replay pair.
`check_rc11_final.py` checks that against `9049fb4c`'s `SHA256SUMS`, kept here. `597976ad`'s copy is kept for the
earlier version of the check, in #1519.
`rc11-e3f0833f-SHA256SUMS.txt` is a byte copy of this final build's `SHA256SUMS`, the list that `check-rc11-final.log`'s [1] names (replay tarball `77b63784`), committed 2026-12-01 from the deposit copy, which was read only.

**Build-log paths.** `build_rc11.py` refuses an existing output directory, so each build was written to
`package-rc11.new` and then renamed to `package-rc11`. `build-rc11.log` and `check-rc11-final.log` print the
`.new` path as the run printed it.

`../make_upload_manifest.py` checks every RC11 item against main, and checks RC10's package unchanged.

**The unpaired README pin.** In #1524, `verify_hash_bindings.py`'s path-pairing heuristic read
`sha(m11["README.md"]) == REPLAY_README_SHA` in `../make_upload_manifest.py` as a pin on a repository file named
README.md; the value is the tarball member's bytes. The expression was rewritten to the equivalent
`sha(readme11.encode())`, the same bytes (c22a135b), so the constant is unpaired on purpose and the check is unchanged.
