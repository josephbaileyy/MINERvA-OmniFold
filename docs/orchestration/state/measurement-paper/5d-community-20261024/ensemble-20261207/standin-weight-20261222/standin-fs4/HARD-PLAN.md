# The harder synthetic case: plan, written before any run (fs4-readout)

Proposed by tier3-design. One scenario, 12 seeds, 100,000 events: `toy.py` "hard", run by `hard.sh`, read by `analyse_hard.py`.

- **The case:** a hidden interaction class, more common at high W, with universe weight 2, reconstruction rate x 0.5, and measured
  available energy and W both x 0.6. The leftover needs a class that differs in response and in weight; this one does, strongly.
- **No measured result is read.** The pseudo-data's truth is the prior times an invented smooth function (ruling FS4-RATIOS-1222).
- **Two numbers, both on (stand-in minus control), 16 cells:**
  1. the fraction of the universe's shift left over, mean of 12 seeds, with its one-sided 95% limit (Student t, 11 dof);
  2. the largest seed-averaged cell, with its error, and a p-value from flipping the signs of whole runs (all 16 cells, so no
     cell is picked after the fact).
- **How they're read:** p under 0.05 means a leftover is seen; its size is then reported as measured. Otherwise the limit in 1 and
  the cell in 2 are quoted as what the test could see. Both go in the note either way. No other case is added after looking.

**Added 2026-12-22T14:12:50Z, after the runs started (14:02:36Z) and before any output was opened** (asked for by tier3-design). What a seen leftover, p under
0.05, would mean. The ratio is number 2's: the largest seed-averaged cell over the largest seed-averaged shift.
- **Near 1%:** agrees with the exact calculation's closest case (0.0047 / 0.574, about 0.8%) and changes nothing in the note.
- **Above 5%:** contradicts the note's conclusion, and goes to the director at once.
- **In between:** the note's "under 1%" row is reworded to say that the production fit leaves more than the exact calculation.
