# Four regional shares at 139.57 MeV (PRELIMINARY)

- **`METHOD.md`:** the method, fixed before the run.
- **`shares.json.txt`:** the program's `shares.json`, byte for byte (sha256 dd5179a866728cf7f2db590846a8a799dd11ccd1add20510b0935469985d4dc9). It has this name
  because it lists its input as `projection.npz`, which lies in `../projection/projection/` and not here, and the repository's check of receipts looks for it beside a `.json` file.
- **`run.txt`:** the run that made it. Program: `nd-unfolding/v2_regional_shares.py`, sha256 46a9a944e2ef60a4251cd64cef6da184c010b22b643cc195af338278da453bef.
- **`run-1-refused.txt`, `run-2-refused.txt`:** two earlier starts, both stopped by the program's own checks of the input before any region was formed. They wrote no output.
  The first took the record's `added_share` relative to the wrong total; the second asked for a JSON entry that only the total has.
- The output was committed and pushed (4c9d8ed223d8bfdd133590710ef75e1a9779839d) before anyone read it, and before Codex started.
- **`codex-prompt.txt`, `codex-answer.txt`:** Codex's separate calculation. It saw only `METHOD.md` and `projection.json`, not our program or output, and had no network. ops ran it on 2026-12-23.
- **`compare.txt`:** the two agree in every digit that Codex printed, for all four regions and the total.

## Result
All four shares are within two standard uncertainties of MINERvA Tune v1's; the largest |z| is 1.37, in region b. The total is 1.133 +- 0.055 times Tune v1's, over the 205 reported muon bins.

## Limits
- z is not a calibrated significance: this record calculates the shares and does not examine their coverage.
- The uncertainty is that of the reported covariance, with the inflation. Version 1's shares left the inflation out, so the two versions' z values must not be compared.
- Tune v1's finite-simulation error is left out.

Codex's three remarks on `METHOD.md` concern its wording only: the npz's `g` and `f` (equal in the two regional views, different in the total, where `f` is meant), the word
"reporting threshold" (it flags a region; all four are reported anyway), and the caveat on coverage that `projection.json` itself carries.
