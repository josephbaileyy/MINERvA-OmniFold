# Addition to the page on sums and shares

Decided by the director on 30 December 2026. The page itself (`RULE-sums.md`, sha256 `e8d014d23b35489d82f22fdf6da3c86e4ce51c495306cecca734ae97863ad180`) stays as it is. This addition changes no count, entry, program or number. It only adds what has to be said with the results. It is committed before anybody opens the output.

## Why it exists
The page asks for a second yes from somebody who knows no result. A first blind reader gave it for the 26 entries that the page had then (A1 to A5, B1 to B4). After that, 60 muon entries were added (C1, C2, B5, B6), and the director forgot to show them to such a reader. This was noticed after the program had run, while its output was still closed. A second blind reader then said yes to the 26 entries, and yes to the 60 on the four conditions below. All four are accepted.

**The order on 30 December (UTC):**
| time | what |
|---|---|
| 08:10 | the first blind reader's yes, for 26 entries |
| 09:19 to 09:23 | the 60 entries and their sentences are added; `review` reads them |
| 09:31 | the page with all 86 entries is bound, and the program is fixed by commit and sha256 |
| 09:33 | first reading that uses the 3,900 new replicas (the joint tests of the two pairs). Before that, they had only been checked for completeness |
| 09:37 | the result of the pairs is opened |
| 09:56 to 10:01 | this program runs |
| by 10:05 | the output's sha256 and size are pushed (commit `0639e7d2f2dfda56cb6f9c003e6c510625aa1ff6`) |
| after that | the output stays closed until this addition is pushed too |

So the page was bound and the program was fixed in time, as the page demands. Only the second yes for the 60 entries came late.

## What is added

**a) Wherever a result of C1, C2, B5 or B6 is quoted, and in the table, this is said:**
"The 60 muon entries (C1, C2, B5, B6) and their rules were added after a reader who knew no result had approved the other 26. The people who decided on and reviewed the addition knew earlier coverage results, but none of these counts. Rule and program were fixed before the run. A reader who knew no result saw the addition only after the run, while the output was still closed and its checksum published."
Where the main rule's sentence on who knew what stands, this is added: "The author of the page and the director also knew the results of the 135 MeV coverage tests of the muon bins."

**b) If any of the four muon sets is quoted, all four are reported.** For each tune and each reading:
- the lowest count of each of the four sets, with its expected count and every bin that has it;
- the bin with the smallest low chance in each set, because the lowest count needn't be the one furthest below its expectation;
- how many of the 172 counts of the reading have a low chance of 2.5% or less.

**c) The three shares that were quoted after our result on data was known are:** p_T 0 to 0.075, p_T 2.5 to 4.5, and p_par 40 to 60 (GeV/c). They were chosen because they show the largest differences there. The note gives a number for the first and the third; the second is part of the same statement. In `entries-86.json` they are "C1 p_T 0 to 0.075, share", "C1 p_T 2.5 to 4.5, share" and "C2 p_par 40 to 60, share".
A share and the cross section of the same bin come from the same events. They aren't independent evidence, and the text says so where both are mentioned.

**d) The sentence on events without a defined q3 or W** ("The test doesn't cover the events without a defined q3 or W, which this bin's cross section includes.") also stands, with "these bins' cross sections include", beside every statement about a whole muon set, because each set has such bins.

**Tables of C1, C2, B5, B6 and B1 say "reported muon bins only".** Section 1's "An axis that isn't named has no limit" doesn't change that: for these entries section 4 holds.

## If a condition is broken
If anybody has seen a count of the 86 entries before this addition is pushed, the second reader's yes for the 60 no longer holds. Then their table is committed, but the note quotes none of them.
