Batch R11 v4 (REGCOV regional shares), journal-editor, 2026-12-05

Source: LR's v4 text, which the director approved with his added clause, "This share lies close to the two-uncertainty
threshold." There is no further read under the stop rule, because v4 only applies the two read families'
corrections (records: fd/regcov-20261205/shape/reads/r1/ and shape/resp/reads/r1/). It replaces the withdrawn R11
v1.1 ("a low-recoil discrepancy", "a kinematic excess"), which was removed from #1739 (see ../r10-r11/README.txt).

JE's fit edits, all approved by the director (2026-12-05) as clarity only, with no number or claim changed:
- mandatory: the four semicolons become commas or sentence breaks; LaTeX; the ll5d count macros; \ref; a % Search
  line for "No coverage test";
- (1) "the data's" becomes "the result's" (four times);
- (2) "the integrated cross section of the five-dimensional result" (the 2D ratio is 1.118);
- (3) z is defined once ("$|z|<2$, with $z$ the share difference over its uncertainty");
- (4) region (b)'s two uncertainties are told apart ("the ratio of the two shares has an uncertainty of 2.8%");
- (5) "These $z$ values are not calibrated significances. For comparison, ..." before the coverage count.

Every printed number was verified against shape.json and resp.json (main 5ba6a4f7, byte-equal to LR's PR head
d5b7a9d1). check_sec4 block R11 (R11-1..16 and R11-GONE) pins shape.json, resp.json, shape/README.md and
regions-2/regions.json, and recomputes each value. 34 self-test plants.
