# Code and methods of others

Our code is under the MIT license ([LICENSE](LICENSE)). That license does not cover the code of other projects.
The states below are those of 28 December 2026.

## MINERvA 101 Cross Section Tutorial

<https://github.com/MinervaExpt/MINERvA-101-Cross-Section> has no license file. None of its files are here. Our changes to it are a patch,
`MINERvA101/tutorial.patch`; [MINERvA101/README.md](MINERvA101/README.md) says how to fetch the tutorial and apply it. As any patch does,
it quotes the lines of the tutorial that it changes and a few lines around them.

After the patch, `cuts/MaxPtMu.h` is adapted from the tutorial's `cuts/MaxPzMu.h` (see that file for its author),
`runEventLoopOmniFold.cpp` is adapted from its `runEventLoop.cpp`, and `event/CVUniverse.h` and `CMakeLists.txt` are the tutorial's
files with our changes.

## MAT and MAT-MINERvA

<https://github.com/MinervaExpt/MAT> and <https://github.com/MinervaExpt/MAT-MINERvA> are under the MIT license. They are not here; the
event loop needs them.

## unbinned_unfolding

<https://github.com/rymilton/unbinned_unfolding> is under the BSD 3-Clause license. None of its files are here. Our two-step loop follows
its method. Please cite R. Milton et al., *Tools for Unbinned Unfolding*, JINST 20 P05034 (2025).

## omnifold

The optional neural network in `nd-unfolding/omnifold_nn_core.py` was written for this project; it follows the layer sizes,
activation and loss of `omnifold/net.py` in <https://github.com/ViniciusMikuni/omnifold>, which has no license file. The result
uses decision trees, not this network.

## MINERvA's published numbers

Two files here are MINERvA's, and our license does not cover them. Both are unchanged copies of ancillary files of their paper,
arXiv:2106.16210 (version 4):

- `release.root` (under `docs/`), there `cov_ptpl_minerva_inclusive_6GeV.root`: their cross section in p_T and p_∥ and its covariances;
- `2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt`: the prediction of MINERvA Tune v1.

MINERvA posted the paper, with these files, on arXiv under the Creative Commons Attribution 4.0 license
(https://creativecommons.org/licenses/by/4.0/). Please credit their paper if you use them.
