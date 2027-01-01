# MINERvA neutrino cross sections, unfolded without bins with OmniFold

This is the code for an unbinned measurement of inclusive charged-current muon-neutrino cross sections, flux-averaged and per
nucleon, made from [the open data of the MINERvA experiment](https://doi.org/10.15484/3022562). It is for people who want to use the
result, check it, or repeat the method.

**Whose analysis this is.** It was made by Joseph Bailey and Benjamin Nachman (Stanford University) from data that the MINERvA
collaboration has made public. It is not an official result of the MINERvA Collaboration, which has not approved it. MINERvA's own
measurement of the same process is Phys. Rev. D **104**, 092007 (2021), [arXiv:2106.16210](https://arxiv.org/abs/2106.16210).

This is version 1.0. Internal records and some file names call this analysis version 2.

## What was measured

Neutrinos with a mean energy of about 6 GeV hit a target of plastic scintillator (hydrocarbon) in the
[MINERvA detector](https://arxiv.org/abs/1305.5199). We measure how often a muon comes out, as a function of

- **two variables:** the muon's momentum across the beam (p_T) and along it (p_∥);
- **five variables:** these two, the available energy (E_avail), the three-momentum transfer (q3), and the hadronic mass W, computed as if the neutrino had hit a free nucleon at rest.

The main result is the cross section in sixteen regions of the five variables, with its uncertainties.

The unfolding, which corrects for the detector, uses no bins. It gives a weight to every simulated event. A cross section in bins
is made from these weights afterwards, so other people can choose other bins.

## Where the result is

*Not public yet. With version 1.0, this place gets a figure of the result and the links to:*

- *the note, which describes the measurement and its limits;*
- *the data package: the cross sections, their covariance, the weight of every event, and the ten files of predictions of the event*
  *generator GENIE.*

<!-- @@RESULT@@ -->

## Try the code: a small example

It needs no ROOT, no download and no real data. The versions below are ones it was tested with, on Python 3.11.

```
git clone --single-branch --depth 1 -b v1.0 https://github.com/josephbaileyy/MINERvA-OmniFold.git
cd MINERvA-OmniFold
python3.11 -m venv /tmp/unfold && /tmp/unfold/bin/pip install numpy==1.26.4 scipy==1.17.1 scikit-learn==1.9.1 lightgbm==4.6.0
/tmp/unfold/bin/python reproduction/minimal/small_case/run_case.py --root . --out /tmp/small-example
```

It makes 20,000 invented events, runs one case of each kind of step that the result needs, and compares the numbers with stored ones. It takes
a few minutes with one thread. The last line is `PASS` or `FAIL`. The invented events are not a physics model, so the numbers mean nothing.
[reproduction/minimal/README.md](reproduction/minimal/README.md) says what each run is and which program does what.

## Draw the note's figures

You need Python 3 with numpy, matplotlib, scipy and uproot, and the programs `pdffonts` and `pdfinfo` (poppler). No ROOT.

```
/tmp/unfold/bin/pip install numpy==1.26.4 matplotlib==3.11.2 uproot==5.7.9 awkward==2.15.1
/tmp/unfold/bin/python reproduction/figures/draw_figures.py --out /tmp/figures --package DATA_PACKAGE
```

`DATA_PACKAGE` is the unpacked data package. Without `--package`, the sixteen regions' figure and the comparison of the four muon results are left out.

## Make the note's tables

With the data package and the file `comparison.zip` of the weights:

```
/tmp/unfold/bin/python reproduction/tables/print_tables.py --package DATA_PACKAGE --comparison comparison.zip --out /tmp/tables
```

It writes three of the note's tables of numbers: the uncertainty budget of the muon bins, the cross sections of the sixteen regions, and
how far each muon result, passed back through the simulated detector, misses the measured counts. It needs numpy only. It reads every
number from those files and checks the data package's against its list of sums. This code does not remake the note's other tables.

## Use the event weights

*The weights are a record of their own, not public yet. With version 1.0, its link stands here.*

<!-- @@WEIGHTS@@ -->

Start with the section "To check your setup" of that record's README: it makes our 205 muon bins from the weights and compares them with
ours. For your own bins, write a `.json` file with your edges in the form of its `comparison/pt_pz.json`, and use it in place of that file.
The folders `weights-sixteen-cells/` and `weights-muon-only/` in the data package do something else: they make the sixteen regions and the
muon-only result.

## Which program does what

| Step | Program |
|---|---|
| event selection (C++) | `runEventLoopOmniFold.cpp`, one of the files that [the tutorial patch](MINERvA101/README.md) makes |
| the refinement of the background weights, and the muon bins, for the unfoldings below | `2d-unfolding/unfold_2d_omnifold_unbinned.py` |
| five-variable unfolding | `nd-unfolding/s5c_unfold.py`, with the OmniFold loop in `nd-unfolding/omnifold_nn_core.py` |
| the muon-only OmniFold result, its covariance and its files in the data package | `nd-unfolding/few_vars/fv_member.py` and `fv_batch.py`, then `cov_2d.py` and `muon_only_products.py` (both under `docs/`) |
| the replay archive's own checks: the joint generator tests (135 MeV) and 18 numbers of an earlier muon-only unfolding, which the note does not show | `code/verify_rc.py` inside the archive in the package's `replay/` |

### The two muon results

Both give the cross section in p_T and p_∥, and they are made in different ways:

- `result-products-muon/` in the data package is the five-variable result, summed over the other three variables. Its numbers are the view
  `M205` of `projection.json` (under `docs/`), which `nd-unfolding/v2_projection.py` writes. In `muon_values.csv`, `value_cm2_per_nucleon` is
  `f_B` and `sigma_cm2_per_nucleon` is `sigma`, both integrated over the bin; `muon_correlation.csv` is `correlation`.
- `result-products-muon-only/` is a separate unfolding of p_T and p_∥ alone, the muon-only OmniFold of the table above.

Neither comes from running `unfold_2d_omnifold_unbinned.py` by itself: these unfoldings take from it the refinement of the background
weights and the fine muon bins of the inputs. Its p_T edges 0.07, 0.33 and 0.47 GeV/c are those of the fine grid; the results are reported
at 0.075, 0.325 and 0.475 GeV/c.

### What holds now

| Result | Cross sections | Uncertainties |
|---|---|---|
| sixteen regions | `sixteen-cell/cells.csv` | `sixteen-cell/covariance.csv` |
| muon bins, from five variables | `result-products-muon/muon_values.csv` | the same file, with `muon_correlation.csv` beside it |
| muon-only | `result-products-muon-only/muon_only_values.csv` | two covariances in that folder, see below |

The muon-only result has two covariances, and neither goes without the other. `covariance_without_scaling.csv` is without scaling, and its
coverage is not tested. In `covariance_with_scaling_carried_over.csv` the scaling is carried over from the five-variable result, by
assumption. The note gives both (Table 14). Say that a prediction agrees or disagrees with this result only if it does so with both.

The settings profile that holds is `nd-unfolding/profiles/v2_own_weights.json`: it names the inputs of the result and of its covariance.
`nd-unfolding/profiles/v2.json` is an earlier one, whose covariance of 22 December 2026 was replaced; the small example still reads it.

## What is in this branch

| Folder or file | What it is |
|---|---|
| `reproduction/minimal/` | the small example, and `FILES.tsv`, the list of all programs with one line for each |
| `nd-unfolding/`, `2d-unfolding/` | the programs: input tables, unfolding, uncertainties |
| `MINERvA101/` | our changes to MINERvA's public tutorial, for the event selection, as a patch ([how to apply it](MINERvA101/README.md)) |
| `reproduction/figures/` | one command that draws the note's figures |
| `reproduction/tables/` | one command that makes three of the note's tables |
| `docs/` | settings files and the numbers behind the figures, which the programs read from there |

The real input files are MINERvA's and are not here. The event files we used were public until MINERvA replaced them; the present ones
hold the same runs, processed again. Ours were downloaded in December 2025 (playlist 1A) and April 2026 (playlists 1B to 1P). We have not
studied how the new files would change our result. The programs that make the input tables need ROOT and MINERvA's software.

[The list of the input files](https://github.com/josephbaileyy/MINERvA-OmniFold/blob/main/publication/release/preservation/anatuple-checksums/ANATUPLE-SHA256.tsv)
gives the size and SHA-256 of each of the 2,307 original event files, and of 67 flux, reweighting and parameter files.

Some comments in the programs name our computing center's paths and internal issue numbers; a reader can ignore them.

The branch `main` of the same repository is where we work. It holds the full history and is not made for reading.

## Cite, reuse, ask

- **Cite:** see [CITING.md](CITING.md).
- **License:** our code is under the MIT license ([LICENSE](LICENSE)). Some files come from other projects:
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
- **Questions:** Joseph Bailey, <josephrb@stanford.edu>, or an issue on GitHub.
