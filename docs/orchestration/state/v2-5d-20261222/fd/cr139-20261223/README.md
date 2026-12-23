# Version 2: the 5D result beside the 2D result, in four quadrants

**PRELIMINARY (not released), version 2, 139.57 MeV definition. infra-247, 23 December 2026.** The director approved bringing this record to main (CR139-1223).

The sixteen regions of the 5D result are added up in each of the four (pT, p∥) quadrants and set beside the 2D result there. Both sums are in cm² per nucleon.

| quadrant | regions | 5D sum | its σ | 2D sum | its σ | 5D − 2D |
|---|---|---|---|---|---|---|
| QA: pT below 0.7 GeV, p∥ 1.5 to 4.5 GeV | R00–R03 | 7.992e-39 | 0.57e-39 | 7.980e-39 | 0.53e-39 | +0.15% |
| QB: pT below 0.7 GeV, p∥ 4.5 to 60 GeV | R04–R07 | 6.776e-39 | 0.34e-39 | 6.790e-39 | 0.33e-39 | −0.20% |
| QC: pT 0.7 to 4.5 GeV, p∥ 1.5 to 4.5 GeV | R08–R11 | 6.703e-39 | 0.37e-39 | 6.791e-39 | 0.35e-39 | −1.30% |
| QD: pT 0.7 to 4.5 GeV, p∥ 4.5 to 60 GeV | R12–R15 | 9.182e-39 | 0.52e-39 | 9.126e-39 | 0.52e-39 | +0.61% |

**These are differences only, without a verdict** (GENREC-SCOPE-1222). The record holds no combined uncertainty and no significance: that would need the correlation between the two results, which isn't worked out here.

- **5D side:** version 2's data product, `../with-vf/data-product/fd_data_product_vf.json`. The σ in the table is from the reported covariance, C_total + C_resp + C_PL5D + ΔC_e. The record also gives it without C_PL5D.
- **2D side:** version 1's sums and σ, unchanged, because version 2 keeps the 2D result.
- **QA and QB** each have two unreported boxes. They count at their central value, with an uncertainty of 100%. That is about 1e-7 of the sum in QA and zero in QB.

**How it was made:** on 23 December, by `nd-unfolding/v2_cr.py` in version 2's closed run. `cr139.json` is that file, byte for byte. It names the sha256 of its inputs and programs. It wasn't brought to main with the other version 2 records; this folder adds it.

**Who uses it:** nothing in the note prints from this file. The note takes its quadrant sums from the data product.
