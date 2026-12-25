# Is the trees' sensitivity inside the printed statistical uncertainty? Rules, before the comparison

science, 24 December 2026. Question, comparison and reading: the director, 24 December, after the reading of the ten controls (read-runs-3.json ea46a6f9…) and before anyone set the two numbers side by side. I haven't seen version 2's statistical uncertainties per bin; bins.tsv holds only the total ones. No new run.

**For each of the 350 printed bins of version 2:**
- r = root mean square of the ten controls' shifts x (K1 to K10, RULES-2.md), taken about zero, in units of the bin's printed total uncertainty;
- s = the bin's printed statistical uncertainty in version 2, divided by its printed total uncertainty.

**Reading, fixed:**
- **r ≤ s in every bin:** "no larger than the statistical uncertainty that we print, which comes from replicas that change the input far more". One sentence in the KNOWN_ISSUES entry.
- **r > s in any bin:** a list of those bins with r, s and the event counts, no conclusion, to the director before anyone else.

**Known beforehand, changes nothing in the reading:** ten runs give r to about 20%. Half of the simulation is unfolded, which probably makes r larger than in version 2. Each shift is the difference of two runs that both carry the trees' reaction, so r can be up to about 1.4 times the scatter of a single run. A few bins just above s would not yet prove that an uncertainty is too small.

**Controls of the program:** checksums of all inputs; exactly ten controls; the total uncertainty taken from the same source as s must agree with bins.tsv in every bin within 10⁻⁶ (relative); every bin has an s above zero, otherwise it stops.
