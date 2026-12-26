# Simulated events outside the window: the count for version 2

science, 24 December 2026. Simulated events only. Rules: RULES.md (643c6490…). All numbers taken again from the output by `review`; the event file itself has been read by this program alone.

**Reading: the share is below 0.1 of the printed uncertainty in all 350 reported bins of version 2.** The largest is 0.0045, in two muon bins. By the director's rule of 24 December: an entry in KNOWN_ISSUES.md, and the release goes on, as far as the count can tell. The indirect effect is tested by four runs (RULES-2.md), which are still waiting for the computer.

- 428 of 20,404,292 selected simulated events lie outside the window, 2.05·10⁻⁵ of the selected weight. 218 have a reconstructed E_avail below zero, 210 a reconstructed q3 of 100 GeV or more; none is outside in pT, p∥ or W.
- Largest share divided by the uncertainty, per spectrum:

| spectrum | bins | largest | with missed events, same bin |
|---|---|---|---|
| muon, two-dimensional | 205 | 0.0045 | 0 and 0.0042 |
| E_avail and W | 42 | 0.0013 | 0.0013 |
| E_avail and q3 | 34 | 0.0012 | 0.0012 |
| q3 | 7 | 0.0012 | 0.0011 |
| E_avail | 7 | 0.0010 | 0.0009 |
| low recoil | 2 | 0.0009 | 0.0009 |
| pT | 14 | 0.0007 | 0.0007 |
| sixteen cells | 16 | 0.0006 | 0.0006 |
| p∥ | 16 | 0.0005 | 0.0005 |
| W | 6 | 0.0004 | 0.0004 |
| total | 1 | 0.0004 | 0.0004 |

- The second number includes the missed events; its largest value over all bins is 0.0042. In one of the two muon bins (1/14) it is 0, because the outside weight there belongs to events without a true value inside the grid.
- Version 2's file and the 135 MeV file hold the same number of selected simulated events, and the same numbers lie outside on each side. The shares per bin differ only slightly. So the four runs in the 135 MeV simulation test nearly the same events.

**What it can't say:** the share is about the size of the direct loss, not a strict upper limit, and it doesn't show how these events act on others.

**Files:** window.py 6e6a4808…, bins.tsv 102fd6cc…, event file 3fcf34c2… (opened once, 24 December, about 17:10Z), output window-v2.txt cd05fb1eee0b38e77c66e6feac1f191c4861bf40f61f9b759ac68d3657a45bd5.
