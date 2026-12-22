# V2-COVCMP, the projection half (limitation-resolver, 2026-12-22)

The declared test is `../DECLARATION.md`; the inputs are in `../FILE-LIST.md` (both tier3-design's). This half measures the bias, spread and coverage of the
5D result's projection onto the 205 reported muon bins, at 135 MeV, with LL5D's 300 pseudo-experiments per tune. It then applies the declared rules
against the 2D half's tables. **Not run yet.** The result can't change an error bar, a central value or which result leads, and it authorizes no sentence in the paper.

| file | what it is |
|---|---|
| `nd-unfolding/v2_covcmp.py` | the arithmetic; the bias and spread come from cov2d's `covcmp_stats.py`, so both halves use one estimator |
| `nd-unfolding/v2_covcmp_run.py` | the one run: checks, reads, measures and writes |
| `nd-unfolding/tests/test_v2_covcmp.py`, `test_v2_covcmp_run.py` | tests on made-up numbers and made-up files; no real result is opened |
| `COVCMP-FILES.tsv`, `COVCMP-PRODUCTS.tsv` | the 4,969 reruns: union histogram and product, each at its sha256 |
| `COVCMP-ORIGINALS.tsv` | LL5D's 1,054 original files, for control 2 only |

## Before the run

1. The director approves the code at an exact head. Until then nobody on this half opens the reruns or the 2D half's two tables.
2. The files come home by the sets `covcmp` and `covcmptape` of the copy-home package, and its two unpackers check them.
3. ops gives a slot, because the run reads 9,938 files and draws 2,000,000 vectors for each of four targets.

```
python3 -B nd-unfolding/v2_covcmp_run.py --reruns <unpacked covcmp> --originals <unpacked covcmptape> \
    --s1-assembly <the copy at home of version 1's s1_assembly.npz> --half2d <folder of the 2D half's tables> --out <new directory> --jobs 4
```

It exits 0 when everything was written, or 3 with one `STOP` line and no output, whatever the failure. Standard output has only counts and hashes; a failed control 3
or 4 gives the relative size of the mismatch. The run checks at the start, by name only, that the folder for `--out` and every input path exist, the 2D half's two tables included.
Run it from a clean clone of the approved commit, and leave the clone alone until it ends. The run refuses a checkout with changed tracked files, and `controls.json` records the commit.

## Order, and what stops it

1. **Control 5:** rule (a) on made-up numbers.
2. **Classes:** every class of reruns has its committed PASS verdict.
3. **Control 2:** LL5D's committed counts on its sixteen cells, from LL5D's own files. If they aren't reproduced exactly, the run stops before it reads a rerun.
4. **Controls 1 and 3:** each rerun is at its sha256, says it is the member it should be, was made from the 135 MeV input, and its union histogram sums to its fine one.
5. **Control 4:** the bins whose edges our pT binning shares with MINERvA's agree.
6. **Only then** the 2D half's tables are read and the rules applied.

## Output

- `bins-own.tsv`: all 205 bins on our pT edges, with both results and what the rules say. The 7 bins that can't be judged say `not judged`.
- `bins-published.tsv`: the projection on MINERvA's edges, without a verdict.
- `readout.json`: the readings, the joint counts, the conditioning, and the sixteen cells from the reruns (no verdict).
- `controls.json`: each control, the sha256 of every input and output, and of every file of this repository that the program loads.

If the covariance fails the declared conditioning check, only the joint part says `not evaluated`. That also happens if it fails at one tune only.

## Three definitions to know before anyone writes a sentence

- **Sigma relative to the truth** is sigma over the mean truth of the 300 pseudo-experiments, the same divisor as the bias.
- **"Largest difference"** is the largest difference of the two biases' sizes over the named bins and both tunes.
- **"Lowest fraction"** is also over both tunes, although one low tune is enough to name a bin.
