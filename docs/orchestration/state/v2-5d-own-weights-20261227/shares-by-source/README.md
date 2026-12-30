# Shares of the uncertainty by source, new covariance: PRELIMINARY (2026-12-27)

`shares.md` is the table, `shares.json` holds every bin. The set without the scaling is in `../without-scaling/shares-by-source/`.

    v2_shares_by_source.py OUT_FOLDER projection.json=SHA256 fd_data_product_vf.json=SHA256 s1_assembly.json=SHA256

The program is `nd-unfolding/v2_shares_by_source.py` (sha256 d77432cdeedb00cac55c3bf9b7550f56ed290915713da805cd6eb29809afb5ee). `shares.json` names the three inputs of each set with their sha256.
Both sets read the same `s1/readout/s1_assembly.json`, because the event part before the scaling is the same.

**Corrected on 30 December 2026: the name of one row, no number.** The row with two bins was called "E_avail below and above 0.8 GeV". It holds the two low-recoil sums: E_avail below 0.4 GeV,
with q3 from 0.4 to 0.6 GeV and from 0.6 to 1.2 GeV, and p∥ below 20 GeV. Both sets were made again from the same three inputs; every other character of the four files is the same.
The first version of the program had the sha256 f1e607280b9116801c18662b4339b3f2d3b3f79962144295d520b6bd0e525ff8.
