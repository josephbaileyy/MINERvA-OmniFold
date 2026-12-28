# Shares of the uncertainty by source, new covariance: PRELIMINARY (2026-12-27)

`shares.md` is the table, `shares.json` holds every bin. The set without the scaling is in `../without-scaling/shares-by-source/`.

    v2_shares_by_source.py OUT_FOLDER projection.json=SHA256 fd_data_product_vf.json=SHA256 s1_assembly.json=SHA256

The program is `nd-unfolding/v2_shares_by_source.py` (sha256 f1e607280b9116801c18662b4339b3f2d3b3f79962144295d520b6bd0e525ff8). `shares.json` names the three inputs of each set with their sha256.
Both sets read the same `s1/readout/s1_assembly.json`, because the event part before the scaling is the same.
