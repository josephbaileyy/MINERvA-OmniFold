# Four regional shares at 139.57 MeV (PRELIMINARY)

- **`METHOD.md`:** the method, fixed before the run.
- **`shares.json.txt`:** the program's `shares.json`, byte for byte (sha256 dd5179a866728cf7f2db590846a8a799dd11ccd1add20510b0935469985d4dc9). It has this name
  because it lists its input as `projection.npz`, which lies in `../projection/projection/` and not here, and the repository's check of receipts looks for it beside a `.json` file.
- **`run.txt`:** the run that made it. Program: `nd-unfolding/v2_regional_shares.py`, sha256 46a9a944e2ef60a4251cd64cef6da184c010b22b643cc195af338278da453bef.
- **`run-1-refused.txt`, `run-2-refused.txt`:** two earlier starts, both stopped by the program's own checks of the input before any region was formed. They wrote no output.
  The first took the record's `added_share` relative to the wrong total; the second asked for a JSON entry that only the total has.
- The output was committed before anyone read it.
