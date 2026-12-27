# REF-G1-139: the limits, fixed before the central difference

ibu-chi, 27 December 2026. The rule is in `../DECLARATION.md` (readings R1, section 1) and `../AMENDMENT-1.md`. **Nobody has formed the central difference between binned IBU and OmniFold for version 2 at the time of this commit.**

| T is | reading |
|---|---|
| up to 27.87 (95 %) | agree |
| above 27.87 and up to 38.78 (99.7 %) | marginal |
| above 38.78 | differ |

- **Made from** the 2,000 paired replicas and the 175 paired variations alone; in 167 of them the missed events have their own weights, for both methods. 10^6 draws with the declared seed.
- **Controls:** G-draw and G-pair pass, and the self-check passes at both levels.
- **The units:** job 64033304, 2,180 of 2,180 pass; output in `../../../measurement-paper/5d-community-20261024/ensemble-20261207/refg1units-20261224/receipts/`. The units themselves stay in a closed folder.
- **Two starts:** the first stopped at once, because the reduced checkout lacked a committed file (the flux weights). It formed no difference and wrote nothing. With the file there, the second start ran to its end.
- **`bars.json`:** sha256 `1030e3d989d5c6c119c890e56370bd4eb6d7aded241ab8196065961e7984a06c`. The central read asks for this sum and refuses other products.

Exact limits: 27.872061941273593 and 38.78027222070632.
