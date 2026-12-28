# Third-Party Code and Data Notice

This repository contains original analysis code plus selected modified files
derived from upstream research software. The top-level MIT license applies to
the original code and documentation in this repository. It does not relicense
third-party code, third-party data, published-paper ancillary files, or
external software that must be obtained from its original source.

## MINERvA 101 and MINERvA Analysis Toolkit

Upstream projects:

- MINERvA 101 Cross Section Tutorial:
  <https://github.com/MinervaExpt/MINERvA-101-Cross-Section>
- MAT:
  <https://github.com/MinervaExpt/MAT>
- MAT-MINERvA:
  <https://github.com/MinervaExpt/MAT-MINERvA>
- GENIEXSecExtract:
  <https://github.com/MinervaExpt/GENIEXSecExtract>
- UnfoldUtils:
  <https://github.com/MinervaExpt/UnfoldUtils>

The local working tree may contain full upstream clones under `MINERvA101/`
for building and running the analysis, but the outer repository tracks only
selected modified files in `MINERvA101/MINERvA-101-Cross-Section/`.

License state of the upstream repositories on 28 December 2026:

- MAT: MIT License, copyright MinervaExpt.
- MAT-MINERvA: MIT License, copyright MinervaExpt.
- GENIEXSecExtract: MIT License, copyright MINERvA Experiment.
- MINERvA-101-Cross-Section: no license file.
- UnfoldUtils: no license file.

Files in `MINERvA101/MINERvA-101-Cross-Section/` that began as the tutorial's:

- `cuts/MaxPtMu.h` is adapted from the tutorial's `cuts/MaxPzMu.h`; see that file for its author.
- `runEventLoopOmniFold.cpp` is adapted from the tutorial's `runEventLoop.cpp`.
- `event/CVUniverse.h` and `CMakeLists.txt` are the tutorial's files with our changes.

## RooUnfold-Based unbinned_unfolding

Upstream project:

- rymilton/unbinned_unfolding:
  <https://github.com/rymilton/unbinned_unfolding>

The local working tree may contain the full upstream package under
`unbinned_unfolding/`, but the outer repository tracks only selected modified
files under `unbinned_unfolding/python/`.

On 28 December 2026 the upstream repository is under the BSD 3-Clause License
(its `LICENSE` file, added on 9 October 2025):

> Copyright (c) 2007–2025, CERN and the authors’ respective research institutions.
> All rights reserved.
>
> Redistribution and use in source and binary forms, with or without
> modification, are permitted provided that the following conditions are met:
>
> 1. Redistributions of source code must retain the above copyright notice,
>    this list of conditions and the following disclaimer.
>
> 2. Redistributions in binary form must reproduce the above copyright notice,
>    this list of conditions and the following disclaimer in the documentation
>    and/or other materials provided with the distribution.
>
> 3. Neither the name of CERN, the names of the authors, nor the names of
>    their affiliated institutions may be used to endorse or promote products
>    derived from this software without specific prior written permission.
>
> THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS “AS IS”
> AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
> IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
> ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDERS, CERN, OR THE
> CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
> EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO,
> PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS;
> OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY,
> WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR
> OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF
> ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.

The upstream README requests citation of:

- R. Milton et al., "Tools for Unbinned Unfolding", JINST 20 P05034 (2025).

## omnifold (ViniciusMikuni)

The optional neural network in `nd-unfolding/omnifold_nn_core.py` was written for this project; it follows the layer sizes,
activation and loss of `omnifold/net.py` in <https://github.com/ViniciusMikuni/omnifold>, which on 28 December 2026 has no
license file. The result uses decision trees, not this network.

## Published Paper Ancillary Files

The files in `2d-unfolding/minerva_paper_anc/` are small text ancillary files
used to compare this analysis to the published MINERvA result. They should be
cited to the corresponding publication or public source rather than treated as
original code from this repository.

## Non-Redistributed Files

Large generated outputs, ROOT files, plots, logs, local paper PDFs, and full
upstream working trees are intentionally excluded by `.gitignore`. Recreate or
obtain them from their documented sources.
