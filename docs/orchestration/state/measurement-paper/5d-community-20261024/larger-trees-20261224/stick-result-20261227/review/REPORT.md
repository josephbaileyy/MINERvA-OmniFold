# The measuring stick's single biases, calculated again from the fitted cells

By review, 27 December 2026. Closed to COVFIX, tune-generator, data-truth and science.

**Result: they agree.** All 396 single values (3 grids, 11 truths, 2 kinds of events, 6 iterations) are the same as in run/read.json, difference 0. So are the 33 values of "what two halves add", the pooled values and the ratios to our loop (largest difference 3e-17). All three grids fail the first round: ratios 4.23, 1.85 and 1.36; a pass needs at most 0.75.

**Program:** recalc_stick.py (7a58dda94c3cc6e61ab815108f0fcb35e33867a637d8e9f81f869e18f3c2fb8f), output.txt (2c2bf6c78cc80a1622d54cbaaf755ae00704c194dfa94c94d61272999f615f8c). It reads only s.out (4578fdc4...) and checks the sum of fit.npz (8e3886ec...).

**The definition, please add it to the report.** DECLARATION-stick.md doesn't say what a cell's bias is divided by. My first try divided by the truth's own cell and didn't agree. Only then did I look at `bias` in stick.py: it divides by the STARTING SIMULATION's cell, (fitted - true) / start. The job's control against FD-PRR's numbers shows that this is FD-PRR's own definition, so our loop's numbers use it too, and the comparison is like with like. So the program is my own, but this one definition comes from stick.py.

**With the other divisor** (the truth's own cell) the pooled biases would be 20.9, 7.4 and 5.3% instead of 17.1, 7.5 and 5.5%. Our loop's cells aren't in s.out, so I can't give its number that way.

**Your report's numbers** that I compared: the pooled table, the twelve single values, "better at six of the ten truths" (T2), two halves at most 1.3, 2.9 and 2.9%, T2 at 20 iterations 2.60% and 2.71%. All right.

**Not checked:** the fits, the true cells, our loop's and the larger trees' single values (only that their pooled values follow from them), the widths, the empty cells.
