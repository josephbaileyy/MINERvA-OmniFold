# Rules for the background-shape test, clarification 1: C1's checks in the runs without subtraction

**By:** the tier3-design lane, 24 December 2026. **Status: DRAFT until the director binds it.**
**Clarifies** one control in section 3 of `RULES.md` (`d38acdc9532e0191609b4f35bef6aa62f6b5fc16d8a11d6eff2d0788e46d7f01`). It changes no run, no limit and no outcome.
**To be bound before** anyone opens the report with C1's G3 and G4. I know no result of C1 beyond G0 to G2.

**The gap:** section 3 asks that "C1's witnesses hold on every fit". In runs S and P nothing is subtracted. So there are no template rows, the refinement never runs, and there is nothing to place its bin edges from. Step (iv) had the same case (erratum 1 to T1's specification).

**The rule, for C1 in runs S and P only:**
- The three models of the loop get their bin edges and all witnesses, as in every other run. The product records for the fourth model: "not fitted: no template rows".
- The check accepts exactly this one missing model, and only with the proof below. Without it, the control fails.

| run | proof |
|---|---|
| **S** | `refinement.ran` is False, `n_template_rows` is 0, and `pseudo_background_events` is 0.0 |
| **P** | `refinement.ran` is False, `n_template_rows` is 0, and the background in the fake data equals the independently calculated sum of \|k − 1\| times its half |

P does hold background events in its fake data; only the subtraction is missing. So S's proof can't be used for it.

In runs N and C all four models have to be there.

**If another main loop** takes C1's place, its own checks apply in the same way: to every model that is fitted.
