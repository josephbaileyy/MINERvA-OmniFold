# NuWro on CH, stitched against native, at DEF 139 (2026-12-22)

**PRELIMINARY, not released.** No measured value enters. This is the one run of GO-GNAT-AGREE-1222: `nd-unfolding/fd_gencmp139_agree.py`
(`032f04ce...`) at main `16ec7b4842e13e55a650496a0e5697a40ea6ad08`, exit code 0. `agree139.json`, `stdout.txt` and `run.txt` are as written.

The test compares NuWro made separately on carbon and hydrogen, then combined, with NuWro run directly on CH, in Table IV's 16 cells. They
agree if the sum of z² is below 32.0 and no |z| is above 3.5.

| event definitions | mass | sum of z² | largest \|z\| | agree |
|---|---|---|---|---|
| generator (primary) | 135, control | 17.87 | 2.24 | yes |
| analysis | 135, control | 16.92 | 2.23 | yes |
| generator (primary) | 139 | 17.63 | 2.24 | yes |
| analysis | 139 | 16.78 | 2.23 | yes |

Both controls reproduced their 135 answers, so both 139 rows may be quoted. The analysis control used the five carbon arrays of the
`carbon135` copy (`copyhome-20261222/receipts/carbon135-20261222T091803Z`).

**Say this wherever a 139 row is quoted:** no earlier native NuWro-on-CH product at 139 exists. The 139 arrays rest on their job's checks at
135 and on the driver's own event-alignment test.

The 139 and 135 rows are not independent tests. The hydrogen, carbon and native events are the same at both masses, and only their E_avail changes.
