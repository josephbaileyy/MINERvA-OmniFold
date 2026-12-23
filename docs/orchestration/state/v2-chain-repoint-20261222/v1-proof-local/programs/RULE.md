# How the local version 1 proof is judged (written before the run, 2026-12-22)

Ruling V1-PROOF-LOCAL-1222 (director). The run: version 1's V_F chain, at version 1's commit c0fa0d01, started through the
new driver, on omni-fleet, without F0, F0b, F1 and the figures. Version 1's run: 214 committed files (`fd/receipts-vf/p1/run`).

1. **What is compared.** All 214 files but the 62 that the four left-out steps wrote (listed by name in `compare.json`), so
   152. From six files that quote left-out readouts (`chain.json`, the table's two files, its two pins files, its log),
   version 1's side loses exactly those entries.
2. **Replaced before comparing, and nothing else:** this proof's three folders by version 1's names; the sha256 of a file
   made here by the sha256 of version 1's file of the same name; the start time and the duration in `chain.json`.
3. **First: bit for bit.** The proof holds if all 152 files are equal and no file is missing or extra.
4. **If a number differs:** every such number is listed with its absolute and relative difference (`numbers.tsv`), and the
   largest of each per file. No tolerance is applied. The director judges.
5. **If text, a structure, a file name or an exit code differs,** that is reported as such, not as a small difference.
6. **The chain's own controls stay as they are.** They stop the run when a readout differs from version 1's by more than
   1e-12 relative. If one stops it, that is the result, and nothing is changed to get past it.
7. **One run.** The settings below are fixed now. A second run needs the director.

**Settings:** python 3.11.14, numpy 1.26.4, matplotlib 3.10.8 (version 1's), scipy 1.16.3, one thread, and
`OPENBLAS_CORETYPE=Zen`. That last one was chosen on the dry run, before any readout was made here: this machine's processor
makes the matrix library pick other code than NERSC's login nodes do, and the chi2 values in the deposit check's log then
differ from version 1's by up to 6e-11. With `Zen` or `Haswell` they are bit for bit version 1's (`blas-settings.txt`).
