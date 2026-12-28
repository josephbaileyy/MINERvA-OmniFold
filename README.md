# MINERvA OmniFold

Neutrinos with a mean energy of about 6 GeV hit a target of plastic scintillator (hydrocarbon) in the MINERvA detector. We
measure the charged-current cross section for muon neutrinos, unfolded without bins with
[OmniFold](https://arxiv.org/abs/1911.09107).

**This is work in progress.** Nothing is published yet and results may still change. Treat every number here as preliminary.

## What is measured

| Dimensions | What |
|---|---|
| 2D | the muon's momentum along and across the beam, compared with MINERvA's published result ([arXiv:2106.16210](https://arxiv.org/abs/2106.16210)) |
| 3D | adds the available energy: roughly, what the detector can see of the other particles |
| 4D and 5D | add the momentum transfer q3 and the invariant mass W |
| Full event | studies of methods that use the particles themselves; not a publication uncertainty |

## Try the code

A small example runs one unfolding of each kind that the five-variable result needs, on invented events, and checks the numbers.
It needs no ROOT and no real data, and takes a few minutes. The versions below are the ones it was tested with, on Python 3.11.

```
git clone --depth 1 https://github.com/josephbaileyy/MINERvA-OmniFold.git
cd MINERvA-OmniFold
python3 -m venv /tmp/unfold
/tmp/unfold/bin/pip install numpy==1.26.4 scipy==1.17.1 scikit-learn==1.9.1 lightgbm==4.6.0
/tmp/unfold/bin/python reproduction/minimal/export.py /tmp/minimal
/tmp/unfold/bin/python reproduction/minimal/small_case/run_case.py --root /tmp/minimal --out /tmp/small-example
```

The last line is `PASS` or `FAIL`. [More about it](reproduction/minimal/README.md). `--depth 1` leaves the history out: where a
page reads an older file with `git show`, clone without it. Even without the history, the download is about 0.7 GB and the files
take 2.7 GB.

## Where to go

| If you want | Read |
|---|---|
| the measurement and its limits | the analysis note: [START_HERE.md](START_HERE.md) shows where its text, figures and numbers are |
| a number | [VALIDATION_LEDGER.md](VALIDATION_LEDGER.md), then the record it cites |
| which program made which result | [the repository map](docs/REPOSITORY_MAP.md#which-program-made-which-result) |
| the folders, the setup and the full chain | [docs/REPOSITORY_MAP.md](docs/REPOSITORY_MAP.md) |
| to replay the tests of event generators | [reproduction/s5p/README.md](reproduction/s5p/README.md) |
| to work here as an AI agent | [AGENTS.md](AGENTS.md) |

## Citing, license, questions

- **The method:** A. Andreassen, P. T. Komiske, E. M. Metodiev, B. Nachman and J. Thaler, Phys. Rev. Lett. **124**, 182001
  (2020), [arXiv:1911.09107](https://arxiv.org/abs/1911.09107).
- **The published measurement we compare with:** D. Ruterbories *et al.* (MINERvA Collaboration), Phys. Rev. D **104**, 092007
  (2021), arXiv:2106.16210.
- **License:** [MIT](LICENSE) for our code and documentation. Other software keeps its own terms:
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
- **Questions:** Joseph Bailey, <josephrb@stanford.edu>, or an issue on GitHub.
