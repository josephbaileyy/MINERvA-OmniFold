# Question about two words in fixed rules: "GiBUU" and "NuWro"

The two attached texts are fixed. They say which simulated truths the final test of a new method uses. Two of them, "the two complete models used earlier: GiBUU and NuWro", serve only as a guard: harm there stops the new method, a gain there doesn't help it.

**The open point.** In our files each of these two models exists in two versions, and the texts don't say which one is meant. We noticed it only now. No run of the final test has been made, and its program isn't written yet.
[Added for this repository, not part of the question. Search: final-test; final_test, file names in docs and nd-unfolding, the closed result folders left out @ ec1933c97e832e38b0de100f46eabd1293866f79. It found only a README of the rules and the file list.]

GiBUU and NuWro are physics programs that predict the cross section. Our starting simulation is made with a third program, GENIE, and then tuned. In both versions the simulated events are those of the starting simulation, with new weights that depend on the five quantities.

| | version A | version B |
|---|---|---|
| each fine cell's weight | the model's cross section divided by that of our starting simulation | the model's cross section divided by that of GENIE before tuning |
| so the truth is | the model's own cross section | our starting simulation with the model's change relative to untuned GENIE on top |
| total cross section | the model's | unchanged, that of our starting simulation |
| where the weight stays 1 | in coarse regions that the simulation fills too thinly | in thinly filled cells, and for GiBUU also at muon p∥ above 10 GeV |
| used so far | in an earlier study of today's method and of changes to it | in the first round's check for harm, and in the first tests of the second round |

- Both versions of both models are ready, with the same pion mass.
- The director named GiBUU and NuWro as the two models after attachment 1 was written, because the first round uses both and neither is built on GENIE. The version wasn't mentioned then.
- The guard runs the new method and today's at each of its truths, on ten splits: 40 runs for one version of both models. Both versions would take 40 more, about a third more computing for the final test.

**When the reader of the rule wrote attachment 1,** the question had described the kinds of truths in these words:

> **How the simulated truths are made.** There is one starting simulation. A truth of the first kind, a **shape**, is that simulation with the distribution of one or two of the five quantities changed by a chosen function. Everything else about the events stays as it was. A truth of the second kind, a **complete model**, takes the distribution of all five quantities together from another physics program. In both kinds the simulated events themselves are those of the starting simulation, with new weights.

**Please decide:**
1. Which version do the texts mean for the guard: A, B or both? If the texts don't settle it, say so, and choose.
2. Attachment 1 says that an earlier comparison "there" stands under certain conditions. Does a comparison made at one version count for the other?
3. What must the report say about the version?

Please settle this from the texts and the facts above, and give one sentence of reason for each point. If you miss a fact, name it and say how the answer depends on it. Please change nothing else in the rules. At most one page.
