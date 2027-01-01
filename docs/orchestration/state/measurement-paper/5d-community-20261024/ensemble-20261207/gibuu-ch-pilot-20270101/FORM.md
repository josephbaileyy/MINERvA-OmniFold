# GiBUU v2019 • carbon and hydrogen pilot • 1 January 2027

**Unsigned.** ORDER-20 with additions 1 through 3. Science, review and cov2d read first. Only limitation-resolver in a separately signed window may run this. No production, data comparison or dependency on the other carbon study.

One submission of `gibuuch` to m5425, debug, one whole CPU node, 30 minutes, at most 0.5 node-hours. No repeat. Check sent hashes, room and a fresh short node copy of 238 CVMFS inputs. Check both grids and print all card differences before any event. Probe 3000 uses 400 C ensembles, the copied shipped flux and original 20 GeV cut for at most 300 s. Only a nonzero probe exit or missing, empty or unreadable event file stops startup. Then run all four below together for at most 1080 s each.

| Step in GeV | Lines | Carbon task / seed | Hydrogen task / seed |
|---|---:|---|---|
| 0.1 | 1000 | 3001 / 23777264 | 3101 / 24569164 |
| 0.5 | 200 | 3002 / 23785183 | 3102 / 24577083 |

One Run each. Set seed to 7919 × task + 12345, input and flux to node paths, upper cut to 100. C has Z=6, A=12, 4000 ensembles. H has Z=A=1, 48000 ensembles, 2p2h off. Keep all other frozen settings. Integrate source bin contents over each uniform cell, write density at its centre. Verify steps, cells, total and all original bins to relative 10⁻⁶, grouping five narrow bins at a time only for coarse. Record all 85 coarse residuals. No flux correction in this pilot.

**Decision per pair.** T1 requires both exits zero, event files present and no exact case-sensitive `ERROR opening`, `STOP:`, `Fortran runtime error` or `forrtl: severe`. Other matches are diagnostic. T2 requires each maximum above 80 and uncut sigma fraction above 20 in [0.02, 0.12]. T3 requires every energy within grid support [0,100] and upper cut + 10⁻⁶. T4 requires a single run and one muon per event, positive QE, 2p2h and DIS counts on C, zero QE and 2p2h and exactly one zero-weight spectator proton per H event. T5 requires uncut sigma per nucleon in 10⁻³⁸ cm² within [2.5,5] C, [1.5,3.5] H and H/C in [0.50,0.80].

Choose fine if it passes T1–T5, else coarse if it passes, else stop and send cause to director. Report T6 counts and shares above 1% to director for either pair. Inspect T7 five-sub-bin χ²/ndf above 1.5 and both sides of 20. Keep cards, logs, events, sums and one pilot JSON.

| SHA256 | File |
|---|---|
| `66a2521edc16198440606a065ecff5a47c2a6386668df2fe13c73262785dcf7a` | connect_gibuuch.sh |
| `b2a2a7f963440f46f523828de7baf431c61974abedfb2bb565282bc01ce92709` | submit_remote.sh |
| `9198ac6bba14e7ad9d197e8a10711e8d9c34fbe8d42f3af5101cdbb9d995a639` | fetch_remote.sh |
| `b66ea57a7a8b3a45f25f385414ef0865630a98f2d66183f45dd49c7fe052cbe4` | job.sh |
| `bb29ba1959602125136db2e07ccd069e1ccfd81126bc8846123e0d9ff2bfc291` | f.dat |
| `4adb9627aa0080102921bc6c0cdc07953293764dc5b53b71a746e6beecd03365` | c.dat |
