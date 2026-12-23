# Outside read 2 of JOINT-139 (Codex, report 70eedf34…): what was done with each finding

By tier3-design, 2026-12-23. The answers are in draft 3. Its verdict on draft 2 was "fit after the changes below".

| No. | Finding | Done |
|---|---|---|
| 1 | what the 5% assumes; the dates of what the author saw | Accepted: sections 1, 5 and 7. The old sentences that a p-value "stays valid" are replaced |
| 2 | cost limit, a generator that fails inside a round | Accepted: sections 4 and 5. At 240 no new job starts; running jobs finish and the excess is reported. A failed generator closes at its last complete batch, and the others keep theirs. Not taken: a check that a repeat gives the same bytes, because an experiment that passed is never repeated |
| 3 | more versions or a larger factor aren't always stricter | Accepted. My claim was wrong. The column "pushes towards" is gone, and section 3 says why the direction isn't known |
| 4 | the frozen shift when b is zero | Accepted: the shift is zero then, as in today's code. Section 3 has the formula and says that it is a scale, not a bound |
| 5 | cell count, order of the ten tests, factor 3, pilot | Accepted: sections 3, 5 and 6. With r of 1 or more, that generator gets no simulated experiments |
| 6 | flux weights: right version, tails, independence | Accepted: control 3 and section 7. The tails and the independence are stated as not tested |
| 7 | shape test, "undetermined", power, coarser projections | Accepted: sections 2 and 7. Power is quoted only for complete sets. The sentence on coarser projections goes when the new outcome comes in |
| 8 | "could": a number that goes bad only after a shift | Taken: control 8 |

**No third full read.** The rest is code: note-exec checks that sections 4 to 6 can be programmed as written, and the code gets its own outside read.
