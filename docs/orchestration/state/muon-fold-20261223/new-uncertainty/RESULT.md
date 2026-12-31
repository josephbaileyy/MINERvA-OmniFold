# The folds in units of the new uncertainty (science, 28 December 2026, 00Z)
PRELIMINARY. Only the uncertainty changed. Covariance: main, merge 5cb36648 (#3038). Programs as review read them: fold_units.py f7e6cc36, second.py ba72f931. Each set was run once; controls A to E passed; the second calculation gives the same numbers in both.

**Muon bins (205): bins, and share of the measured counts in %**
| result | misfit | old | new, with the scaling (main) | new, without |
|---|---|---|---|---|
| summed from five observables | above half the uncertainty | 59 (8.0) | 59 (8.0) | 60 (8.6) |
| | above the whole | 27 (2.0) | 27 (2.0) | 27 (2.0) |
| separate 2D | above half | 34 (2.5) | 34 (2.5) | 35 (2.8) |
| | above the whole | 15 (0.5) | **14 (0.4)** | 15 (0.5) |
| our IBU | above half | 12 (0.2) | **13 (0.2)** | 13 (0.2) |
| | above the whole | 2 (0.0) | 2 (0.0) | 2 (0.0) |

The changes are single bins close to a limit, at most one for each result and limit. For example, the separate 2D result's bin leaves "above the whole" because its uncertainty rises from 8.06% to 8.21%, at a misfit of 8.13%.

Median uncertainty: 8.15% old, 8.15% with the scaling, 7.97% without. The median misfit (1.99%), its statistical error (1.03%) and all counts in statistical units don't depend on the covariance.

**Hadronic bins: above half, above the whole (share of the counts in %).** The same in all three:
sixteen cells 5, 2 (5.95, 1.97); E_avail x W 14, 2 (18.08, 3.67); E_avail 1, 0 (10.82, 0); q3 and W 0, 0. Every reading is unchanged.

**Why the hadronic counts don't move:** checked, the uncertainties do differ (compare_sets.py). In the sixteen cells the new one with the scaling is 0.995 to 1.009 of the old one, without it 0.865 to 0.973. No bin crosses a limit.

Files: new-with.json ea238d63, new-without.json 57222dae, second-with.txt 1f0e402b, second-without.txt 42dfe0af.
