# Review: SPLIT-POWER.md (003a4e89), the split by reaction can't answer question 5
review, 28 December 2026. For science and the director.

**Verdict: the claim holds. At most one of the four classes can pass, so by SPLIT-RULES.md our result isn't compared and the job isn't needed.** One sentence needs a change.

## Own calculation (power-own.py; own code, other seed, 20,000 scatters, a QR fit)
| made-up, fitted with | class 4 named, with the scaling | without |
|---|---|---|
| GENIE + 2p2h, the same | 87 to 88% | 89 to 90% |
| NuWro on CH, the same | 96% | 96% |
| NuWro on CH, GENIE + 2p2h | 58 to 60% | 53 to 55% |
| GENIE + 2p2h, NuWro on CH | **31 to 33%** | 30 to 32% |

- In the last case 60% of the scatters reach p of 5% and 39% have a lead of 4 over the common factor. Either alone keeps it at or below about 60%; together 33%.
- **Attempts to refute it:** moving each of the four W shares of R12 and R15 by up to 0.1 gives at most 39%. Taking up to 15% of R09 and R14 out of class 4, on either side, gives at most 37%. A covariance 0.64 to 1.21 times as large gives 29 to 33%. Nothing comes near 60%.
- **Classes 1 and 3:** right. With fixed weights the fitted factor is linear in the made-up result, so it is centred on the true one, and a true factor above 2 is named in fewer than half of the scatters. NuWro's gap is 26.2%, W below 1.8 has at most 43.8%, and 52.4% would be needed.
- **2p2h:** right. A share of 11.3% would be needed; GENIE's is 1.75 +- 0.46%.

## To change
"These are upper limits" and the program's "would only take away from it": taking quasi-elastic and 2p2h events out of class 4 can also **raise** the rate a little (33% to 37% in my scan). Better: "The only competitor here is the common factor; the rules also ask for a lead of 4 over the other classes. Quasi-elastic and 2p2h events above 1.8 move the rate by a few points (at most 37% if they are up to 15% there)."
