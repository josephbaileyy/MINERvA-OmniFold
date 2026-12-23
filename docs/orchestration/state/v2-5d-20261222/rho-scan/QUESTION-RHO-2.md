# One follow-up question on the correlation scan (your answer ANSWER-RHO.md, row A5)

Your answer stands as written and has been adopted. The lane writing it down asks how one sentence is to be carried out. No scan has been run and nothing has been written out for version 2. Nobody proposes an answer here.

**The sentence:** the new script, given the old inputs, reproduces "the old scan's committed outputs to their printed digits".

**Facts, without any value of a scan:**
- The old scan's committed outputs are two files:
  - `scan.tsv`: 16,016 rows (four curves B, C, C at 10·τ_205, B′; two grids; two cutoffs; 1,001 values of ρ). Per row: validity flags, ranks, T/205, T_s, T_s/r_s, v and z with 10 significant digits; the residual and p_s in the form 1.234567e-01. Some residuals are zero or at roundoff level.
  - `run.txt`: the controls, the sets D_f and N_f of each curve, the joint sets D and N, ρ*, and tables with 2 to 4 decimals (a few with 6 to 10).
- The old run was made on another computer, with Python 3.12.2, numpy 1.26.4 and scipy 1.15.2. The new one runs on our Linux machine with the linear-algebra library fixed to one kernel and one thread.
- The old script is committed unchanged. It can be run in full on the old inputs on the new machine too, so the new script can also be compared with the old one on the same machine.
- The old receipt says that near ρ = 1 the shape matrices of B and B′ are nearly singular. Two algebraically identical orders of assembling the matrix gave values of T_s that differ by 0.13 % at ρ = 1. No set was affected, because those points are far from the bar. For C the two orders agreed to the printed digits. The receipt doesn't say at which ρ the loss of precision begins.
- Taken literally, "to their printed digits" for `scan.tsv` would mean ten digits across two machines, so rounding alone could stop the scan although the code is right.

**Please decide, before anything is run:**
1. Which outputs must be reproduced, and against what: the committed files, a run of the old script on the same machine, or both?
2. The tolerance for each kind of quantity: ranks and flags, sets and ρ*, T values, p_s, z, v, and residuals near zero. Is there a separate rule near ρ = 1, and how is that region defined without looking at the new inputs?
3. What happens if a comparison fails.

**Rules as before:** work only in this folder, open nothing else, and look up no value. Write the answer to `ANSWER-RHO-2.md` in this folder: short, decisions first, reasons in a sentence each. Mark limits that no file fixes as "mine". If the question needs a value that you haven't seen, say so rather than guess.
