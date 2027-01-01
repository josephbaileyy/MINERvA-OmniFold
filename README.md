# MINERvA OmniFold

Neutrinos with a mean energy of about 6 GeV hit a target of plastic scintillator (hydrocarbon) in the
[MINERvA detector](https://arxiv.org/abs/1305.5199). We measure the inclusive charged-current cross section for muon
neutrinos, flux-averaged and per nucleon, from [MINERvA's open data](https://doi.org/10.15484/3022562), unfolded without bins
with [OmniFold](https://arxiv.org/abs/1911.09107).

**This is work in progress, and it is not an official result of the MINERvA Collaboration.** Nothing is published yet and
results may still change. Treat every number here as preliminary.

## What is measured

| Dimensions | What |
|---|---|
| 2D | the muon's momentum across and along the beam, p<sub>T</sub> and p<sub>∥</sub>, compared with MINERvA's published result ([arXiv:2106.16210](https://arxiv.org/abs/2106.16210)) |
| 3D | adds the available energy: roughly, what the detector can see of the other particles |
| 4D and 5D | 4D adds the three-momentum transfer q3; 5D also adds the invariant mass W, computed as if the neutrino had hit a free nucleon at rest |
| Full event | studies of methods that use the detector's clusters and the simulated particles one by one, for comparison only; they are not counted in the measurement's uncertainties |

The main result of the coming release, version 1.0 (version 2 in our records), is the one in five variables: the cross section
in sixteen regions of them, with its uncertainties. The numbers in fewer variables, the muon's two among them, are summed
from it, and a separate two-variable unfolding is compared with those two.

## Where the result is

It isn't released yet. When it is, this page will link the analysis note and the data package with its numbers and
uncertainties. The release will also give the unfolded data without bins, as a weight for each simulated event. Until then
the current note is here as LaTeX source, without a PDF, and [START_HERE.md](START_HERE.md) shows where its text, figures and
preliminary numbers are.

## Try the code

A small example runs one case of each kind that the five-variable result and its uncertainties need, on invented events, and
compares the numbers with stored ones. It says nothing about the result itself. It needs no ROOT and no real data, and takes
one to three minutes on one processor core. The versions below are the ones it was tested with, on Python 3.11.

```
git clone --depth 1 https://github.com/josephbaileyy/MINERvA-OmniFold.git
cd MINERvA-OmniFold
python3.11 -m venv /tmp/unfold
/tmp/unfold/bin/pip install numpy==1.26.4 scipy==1.17.1 scikit-learn==1.9.1 lightgbm==4.6.0
/tmp/unfold/bin/python reproduction/minimal/export.py /tmp/minimal
/tmp/unfold/bin/python reproduction/minimal/small_case/run_case.py --root /tmp/minimal --out /tmp/small-example
```

The last line is `PASS` or `FAIL`. [More about it](reproduction/minimal/README.md). `--depth 1` leaves out the history. Where a
page reads an older file with `git show`, clone without `--depth 1`. Even without the history, the download is about 0.7 GB and the files
take 2.7 GB.

## Where to go

| If you want | Read |
|---|---|
| the measurement and its limits | the analysis note: [START_HERE.md](START_HERE.md) shows where its text, figures and numbers are |
| a number | [VALIDATION_LEDGER.md](VALIDATION_LEDGER.md), then the record it cites. It doesn't hold the numbers of version 1.0; for those see [START_HERE.md](START_HERE.md) |
| which program made which result | [the repository map](docs/REPOSITORY_MAP.md#which-program-made-which-result) |
| what each folder is for | [docs/REPOSITORY_MAP.md](docs/REPOSITORY_MAP.md) |
| the setup and the full chain | [docs/REPOSITORY_DETAILS.md](docs/REPOSITORY_DETAILS.md) |
| to replay the tests of event generators (at NERSC only, on files that aren't in the repository) | [reproduction/s5p/README.md](reproduction/s5p/README.md) |
| to work here as an AI agent | [AGENTS.md](AGENTS.md) |

## Citing, license, questions

- **The data:** MINERvA Collaboration, *MINERvA Experiment Open Data Release* (2025),
  [doi:10.15484/3022562](https://doi.org/10.15484/3022562), [released under CC0](https://minerva.fnal.gov/opendata/). We used
  an earlier production of these files, so a download today doesn't give exactly our input.
- **The detector:** L. Aliaga *et al.* (MINERvA Collaboration), *Design, Calibration, and Performance of the MINERvA
  Detector*, Nucl. Instrum. Meth. A **743**, 130 (2014), [arXiv:1305.5199](https://arxiv.org/abs/1305.5199).
- **Acknowledgement:** The authors thank the MINERvA Collaboration for making their data, simulated data, and analysis tools
  available to the community.
- **The method:** A. Andreassen, P. T. Komiske, E. M. Metodiev, B. Nachman and J. Thaler, Phys. Rev. Lett. **124**, 182001
  (2020), [arXiv:1911.09107](https://arxiv.org/abs/1911.09107).
- **The published measurement we compare with:** D. Ruterbories *et al.* (MINERvA Collaboration), Phys. Rev. D **104**, 092007
  (2021), [arXiv:2106.16210](https://arxiv.org/abs/2106.16210).
- **License:** [MIT](LICENSE) for our code and documentation. Other software keeps its own terms:
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
- **Questions:** Joseph Bailey, <josephrb@stanford.edu>, or an issue on GitHub.
