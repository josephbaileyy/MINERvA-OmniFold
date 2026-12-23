# NuWro's three χ² values: are their differences statistical?

**PRELIMINARY (not released), version 2, 139.57 MeV definition. infra-247, 23 December 2026, on the director's request.**

Yes. None of the three differences is larger than the statistics of the NuWro samples allow.

| NuWro prediction | χ² for 16 regions |
|---|---|
| **direct:** run directly on hydrocarbon (the main prediction, NUWRO-CH-1223) | 88.257 |
| **sum:** the carbon sample plus a separate hydrogen sample, 12 to 1 | 83.773 |
| **carbon:** the carbon sample alone | 83.518 |

| difference | Δχ² | its statistical standard deviation |
|---|---|---|
| direct − sum | +4.48 | 7.0 |
| direct − carbon | +4.74 | 7.2 |
| sum − carbon (the same carbon sample in both) | +0.25 | 0.8 |

- **Hydrocarbon against carbon:** these numbers don't show that NuWro fits worse on hydrocarbon. The sensitive comparison is the last row, because both values use the same carbon sample. There, adding the hydrogen changes χ² by 0.25 ± 0.8.
- **Direct against sum:** if both had the same true prediction, half of the repeats would differ by at least 4.48. Region by region they agree: Σz² = 16.78 for 16 regions, largest |z| 2.23. That is the comparison declared before the direct run (limits 32.0 and 3.5), as recorded in `with-vf/p2/gnat.vf.json`.
- **Where the 4.48 comes from:** mostly R07 (+3.6), R05 (−3.4) and R09 (−2.4). The table for all sixteen regions is in `differences.txt`.

**What was varied:** only the NuWro samples, each within its own statistical error, 40,000 times. Our result and its covariance stay the same in every repeat. The covariance is the one version 2 reports, C_total + C_resp + C_PL5D + ΔC_e, plus the prediction's own statistical part.

**Run it again** from the top of the repository; it reads three committed files, checks their sha256, and stops unless it finds the recorded χ² and z values:

```
OPENBLAS_CORETYPE=Zen OPENBLAS_NUM_THREADS=1 python3 -I -B docs/orchestration/state/v2-5d-20261222/fd/nuwro-chi2-differences-20261223/differences.py
```
