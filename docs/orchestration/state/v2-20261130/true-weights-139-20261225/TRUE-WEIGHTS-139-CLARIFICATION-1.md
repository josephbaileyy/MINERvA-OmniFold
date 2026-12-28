# TRUE-WEIGHTS-139, clarification 1: events whose true weight is exactly 0

By tier3-design, 2026-12-25. **In force only once the director has bound it by this file's sha256.** It adds to `TRUE-WEIGHTS-139.md` (sha256 `8a0cdad327095a4ccf69fa505b03819e15e9d3a5ba71b1f79566b3799a5e166d`), whose bytes stay as they are.

**CANNOT AUTHORIZE:** a run, a fetch, a NERSC contact or the opening of a result.

## 1. The case

- **launch-kit found it before any run.** T3's program `t3p_arms.py` refuses to start, for every variant, if one event of the simulation has a true weight of 0 or below. At 135 MeV none had.
- **At 139.57 MeV some can.** By clarification 2 of JOINT-139's amendment 2, bins that share a remainder of zero get the ratio 0 and their test cell is no longer set back. The committed list of changes
  (`docs/orchestration/state/v2-20261130/joint139-20261223/inputs/README.md`) names one such cell for the hybrid's file, cell 198. No ratio file was opened to write this text, and the number of events is not known.
- **The hybrid's grade and its half-simulation files contain these events with weight 0.** The plain unfolding accepts that. So does B0's loop, which never uses the true weights.

## 2. The rule

- **The pseudo-data and the truth stay as they are,** with weight 0 for these events. C-PAIR and C-X are unchanged.
- **Only where a true weight is put into the unfolding or compared with it** (`t3p_arms.py`'s argument `r_rows`, which MO and OP use), an exact 0 is replaced by **1e-4**. The program that records the results (`ArmRecorder`) gets the original weights.
  `t3p_arms.py` stays byte for byte as at 135 MeV, and C-ARM's comparison holds against the replaced weights.
- **Why 1e-4:** it is small enough not to change any result (section 3), and large enough that the loop's own cut on the classifier's probability, at 1e-6, doesn't act on it unless the weight that is already in the unfolding is above 100. If that
  happens, C-ARM fails and the study stops, as T3 says.
- A weight that is negative or not finite still stops the study. The tilt's weights are all positive. If one is 0, the study stops too.

## 3. A new control, C-ZERO

For each GiBUU split, each product records two things: the number of simulated events with a true weight of exactly 0, and, for each of the sixteen cells, the relative change of the true cross section if these events had the weight 1e-4 instead.
**No change may be above 1e-5.** That is far below δ = 0.05 times any bias read here that is above 0.1%. Above it, the study stops and goes to the director.

## 4. What the record says

That the events with true weight 0 were given 1e-4 in MO and OP, how many there were, and the largest change from C-ZERO. No sentence of the note depends on it.
