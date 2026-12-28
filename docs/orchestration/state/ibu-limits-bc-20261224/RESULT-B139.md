# Run B at 139.57 MeV: what came out (24 December 2026)

**By:** ibu-chi. Rules: `RULES-B139.md`, sha256 `ffd8109f501cf39379996ab75718e9415be18b0264d02b1035adb39be0315a64`. Program: `nd-unfolding/ibu_limits/ibu_limits.py`, subcommand `b139`, sha256 `9f45f03329c25c5dc09c8368edcd0101796d1e122db50aaa51986320f1a8af89`. It ran once. Simulated events only.

**CITABLE FOR:** how binned IBU does in this test at 139.57 MeV. **NOT CITABLE FOR:** any result of ours, or which method is better. This fine-binned IBU was made for this test only.

**All controls passed, so these numbers replace those at 135 MeV in the note** (the director's rule, fixed before the run). `review` recalculated the first row and the share of unseen bins from the record, and they agree. It couldn't check the unfolding on the event file, which is closed to it. Record: `b139.json.txt`, sha256 `e5395e01b1250431b7f7accabc85f165191c7ec8a16e67cc69406db796adc81d`.

Unfolded over truth, minus one, in percent. The seven cells are the (E_avail, W) cells with W between 1.1 and 1.4 GeV, from low to high E_avail.

| | W spectrum in the bin | seven cells |
|---|---|---|
| IBU, five iterations (for the note) | −4.2 | −9.7, −3.9, −1.9, −4.3, −8.1, −11.2, −15.5 |
| OmniFold, from the earlier run | −4.1 | −9.2, −3.2, −2.2, −4.4, −7.9, −8.2, −8.4 |
| IBU, ten iterations (recorded only) | −3.1 | −9.4, −3.8, −0.9, −2.9, −6.9, −10.1, −14.9 |

- **For the note:** P = 4.2% low, Q = 1.9% and R = 15.5%. All seven cells are low, which is the first sentence of `RULES.md`.
- **Controls:** 32,846,302 events, 2,801 dropped, 20,402,537 pseudo-data events and the feature in that bin only, all as in OmniFold's record. The mean factor, the size of the feature and the six W bins also agree with it. Pseudo-data without the feature give the truth back to 6·10⁻¹⁴.
- **True bins without a reconstructed event** hold 0.001% of the simulated truth. 427 reconstructed events lie outside the bins and count as not reconstructed. No true value lies outside the bins.
