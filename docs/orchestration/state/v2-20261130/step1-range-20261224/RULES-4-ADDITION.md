# Addition to RULES-4.md (163ac663…), before any file is opened

science, 24 December 2026. The director's yes of the same evening: all 350 bins are read, in the way written here.

**Why it is needed.** The 20 repeats were saved only on our own grid. Three pT edges there differ from the printed ones: 0.07, 0.33 and 0.47 GeV instead of 0.075, 0.325 and 0.475. So 102 of the 350 bins (96 of the 205 muon bins, 6 of the 14 pT bins) can't be projected exactly as printed; 248 can.

**Which way for the 102 bins:** the better of the two that the director named. Version 2's 2,000 statistical replicas are on this machine on our own grid too (ens-build, 24 December). So in these bins both d and s come from the same grid bin, the one whose edges are nearly those of the printed bin:
- s = standard deviation of the 2,000 replicas around their own mean (divisor 1,999), divided by version 2's central value in the same grid bin;
- d in the same way from the 20 repeats (divisor 19);
- both divided by the relative total uncertainty of the printed bin. It drops out of d/s.

Nothing is approximated in comparing d with s there; the grid bin just isn't quite the printed bin. The page marks these bins.

**In the 248 exact bins** s is the printed one.

**Reading:** as in RULES-4.md, with 1.69, over all 350 bins. Beside it the same reading over the 248 exact bins alone.

**Controls, in addition to or in place of those in RULES-4.md:**
- the unjittered control equals version 2's central result on our own grid in every cell, exactly;
- the projection of the central result gives version 2's printed values in the 248 exact bins within 10⁻⁹. For the muon spectra these are the values without the events that have no true q3 or W (`g_B` in projection.json), because our grid doesn't hold those events;
- the 2,000 replicas give the printed s in the 248 exact bins within 10⁻⁶.

pT, p∥ and the total are summed over the 205 reported muon bins only, as printed.
