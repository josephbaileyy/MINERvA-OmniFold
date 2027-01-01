# Normalization test of the starting simulation: the record (PRELIMINARY)

Does the 5D result change if the starting simulation's total cross section is 20 % lower or 25 % higher? The question, the four unfoldings, the limit and the controls were fixed before any of them ran:

| What | File | sha256 |
|---|---|---|
| Declaration | `../DECLARATION.md` | 7b1cf31a5c6ef0e6e7b621de905d306b1056ed29c9bd7ae6ebb5b0e8aef3ab4c |
| Amendment 1, bound on 28 December 2026 (its first line still says "draft") | `../AMENDMENT-1.md` | c41455b9fcc40b24a78bfc12b792cd571f266b814320c80617e9d085bf09efd1 |
| Reading program | `nd-unfolding/prior_norm/norm_read.py` | 58532e5313b24e9ccf901ff8f5be85ac6931771300a29bb60cff2aad7a79d3ef |
| Its output, as written | `result.json.txt` | 4b9175a7cc2ed77ce7c3567c86d3241f32404df2dececaa41b0ef8f0d25a353f |

NERSC job 64290723 made the four unfoldings on 1 January 2027. They were read once, at 01:18:05 UTC the same day. Every control passed: the arm with factor 1 equals version 2's central value bit for bit, and the sixteen reported values come out again to 2 parts in 10¹⁵. The receipts of the submit and the fetch are on `lane/pn139-receipts-20270101` (5e569ff0b88f098adc4f33dfb5577517bf52ab9f and 0bf23b3d9734d345bd1d7db8c57c4bd63274c71f). The four products stay on our machine; their sums are in `result.json.txt`.

"Over our uncertainty" means: the change divided by the reported total uncertainty of version 2. "With the scaling" and "without the scaling" are its two sets; the first one decides (Amendment 1).

**Second calculation:** review repeated the calculation on 1 January 2027 with its own program (sha256 cf8e5e7eddcacb3a68eb83f8f476135138ef1e3b2048b59dbf9fcbb457010e44), before it opened this result. Review had read `norm_read.py` before, so only the code is independent, not the method. All changes of the three arms agree to 10⁻¹² with both uncertainties, and so does the outcome.

**Result: both factors stay within the limit of 0.1, with both uncertainties.** By the declaration's words, the limitation is replaced by the measured size.

| | with the scaling (decides) | without the scaling |
|---|---|---|
| largest change, start x 0.8, over our uncertainty | 0.0509 (R08) | 0.0536 (R08) |
| largest change, start x 1.25 | 0.0394 (R06) | 0.0456 (R06) |
| largest change, noise arm | 2.9e-6 | 3.3e-6 |
| outcome | within the limit | within the limit |

The wider uncertainty with the scaling makes the limit easier to meet, but the outcome doesn't depend on it.

**Size (rounded up):** at most 0.48 % in a region, and at most 0.023 % for the sum.

| region | x 0.8, % | x 1.25, % | x 0.8 over unc., with / without | x 1.25 over unc., with / without |
|---|---|---|---|---|
| R00 | -0.060 | -0.084 | -0.0080 / -0.0083 | -0.0112 / -0.0117 |
| R01 | -0.041 | -0.075 | -0.0053 / -0.0055 | -0.0097 / -0.0100 |
| R02 | +0.441 | -0.328 | +0.0312 / +0.0323 | -0.0232 / -0.0240 |
| R03 | +0.200 | +0.069 | +0.0151 / +0.0161 | +0.0052 / +0.0055 |
| R04 | +0.056 | +0.174 | +0.0111 / +0.0115 | +0.0349 / +0.0360 |
| R05 | +0.256 | +0.237 | +0.0313 / +0.0331 | +0.0291 / +0.0307 |
| R06 | -0.261 | +0.289 | -0.0356 / -0.0412 | +0.0394 / +0.0456 |
| R07 | -0.461 | +0.099 | -0.0474 / -0.0535 | +0.0102 / +0.0115 |
| R08 | -0.351 | -0.174 | -0.0509 / -0.0536 | -0.0253 / -0.0266 |
| R09 | -0.265 | -0.183 | -0.0380 / -0.0389 | -0.0262 / -0.0268 |
| R10 | -0.101 | -0.296 | -0.0111 / -0.0117 | -0.0323 / -0.0339 |
| R11 | -0.403 | -0.480 | -0.0299 / -0.0308 | -0.0356 / -0.0366 |
| R12 | +0.148 | +0.126 | +0.0205 / +0.0214 | +0.0175 / +0.0182 |
| R13 | -0.068 | +0.065 | -0.0057 / -0.0059 | +0.0054 / +0.0057 |
| R14 | +0.149 | -0.076 | +0.0252 / +0.0261 | -0.0129 / -0.0133 |
| R15 | +0.019 | +0.241 | +0.0022 / +0.0023 | +0.0281 / +0.0293 |
| sum | -0.019 | -0.022 | -0.0038 / -0.0040 | -0.0045 / -0.0047 |

**Two cautions for the wording**
1. In 11 of the 16 regions both factors move the result in the same direction. So the change isn't proportional to the factor, and the numbers shouldn't be scaled to other factors. **A guess, not shown by the test:** the trees split at other places.
2. The noise arm changed each event's weight by at most 1 in 10,000 and moved nothing above 4e-6 of our uncertainty. It doesn't show how large the trees' jumps can be after a larger change. So I wouldn't write that the changes above are "larger than the fit's noise", only print it beside them, as the declaration says.

**What it can't show** (declaration, point 8): a wrong shape of the starting simulation, other factors, a scaled background, version 1, the 2D result.
