# Outside read 1 of JOINT-139 (Codex, report 5505a288…): what was done with each finding

By tier3-design, 2026-12-23. "Draft 2" is DECLARATION-DRAFT.md as sent with this file.

| No. | Finding | Done |
|---|---|---|
| 1 | what the 5% covers; shifts only one at a time and at their ends | Accepted. 15 versions instead of 5: both shifts together, with points in between. Section 5 says what the 5% covers. The scheme's error rate was recomputed with a separate program: 0.002421 at 0.005 and 0.042205 at 0.05, below the threshold at all ten levels |
| 2 | open choices: seeds, shift direction, retries, limit, access | Accepted. The shift direction was indeed worked out again at every look (`s5p_joint.py:200`). It now comes from the setup and is frozen. Repeats, a third failure and a round above its estimate have fixed outcomes. The pilot's power is no longer in FREEZE.json |
| 3 | the factor is a sensitivity scale, not a bound | Accepted. The assumption and the missed cases are stated. MnvTune is exempt in words |
| 4 | weighted flux draw | Accepted: controls 2 to 4. The independence of the constraint from this sample is stated as an assumption, not tested |
| 5 | input lineage; numbers that are not finite | Accepted: controls 5 and 8, and a stop in the evaluation. Confirmed in today's code: 1,999 empty numbers give k = 0 and p = 0.0005. The 135 MeV result is not affected: its medians and spreads are finite in every version, which one empty number would prevent |
| 6 | paper claims too wide | Accepted: sections 2 and 7 |
| 7a | control 1 seems to demand the same 109 cells | The control tests the rule on the old simulation only. The text now says so, and that all programs read the new list |
| 7b | factor 3: added or replaced | "Replaced", as ruled for the 135 MeV labels (RULING-20260929-s5p-A7-robustness-flag.md). "Would add nothing" is gone |
| 7c | data that enter V | Accepted: listed in section 6 |
