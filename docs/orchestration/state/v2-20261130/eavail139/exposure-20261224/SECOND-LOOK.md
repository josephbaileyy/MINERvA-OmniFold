**Second look at the exposure comparison (director-assistant, 24 December 2026)**

I downloaded the sources again and compared them with a separately written program.

**1. The table: matches.** All 12 values of "Ascencio 2022" equal Table 5.1, column "Data", of FERMILAB-THESIS-2022-15 (p. 108, PDF 133). The PDF has the sha256 in sources-sha256.txt. Summing our file rows again gives the report's POT_Used, differences and percentages for every playlist. Totals: 1.0608146e21 and 1.0573943e21, difference 3.42e18 (0.32%).

**2. The run lists: match.** In each of the 12 playlists, all three public lists hold exactly the runs of our files, without duplicates: 1A 253, 1B 47, 1C 102, 1D 283, 1E 219, 1F 260, 1G 233, 1L 15, 1M 202, 1N 138, 1O 26, 1P 40; 1,818 in total. CCQENu also has a second list for 1N ("_fixed"), which names files from a different processing; its 138 runs are the same.

**3. The other sources: page numbers and totals match** for the paper, Ascencio p. 106, Srivastava, Fine, Syrotenko, Filkins, Souza Correia, Ramírez Delgado, Messerly and Norrick. Two additions:
- Norrick's Table C.1 also gives a total, 1.040e21 (POT Used). That is below the report's range "between 1.05 and 1.061e21".
- Norrick's 2.116e20 for 1M is "POT Used"; the same table has 2.261e20 as "Total POT".

**4. Wording.** The "Answer" says "The runs are the same as ours, all 1,818, so the difference arises inside the runs". The lists show this for the CCQENu, CCQENuNeutron and NuETKI files. None of the sources I checked lists the runs behind the paper or behind Ascencio's table. "What stays open" says this for the paper's files, but the answer states it as a fact. Suggestion: "Three public MINERvA run lists hold the same 1,818 runs as ours, so the difference probably arises inside the runs."

**The 1A comparison with the older copy matches** triage/REPORT.md, sections 1, 2: 253 runs, selected events per exposure -0.0009%, subruns added or dropped together with their exposure. That file prints the exposure as 8.9728e19 -> 8.9689e19, a difference of 3.9e16 from rounded values; its event counts and the -0.0009% give 3.8e16, as in the report.
**Not checked:** the arXiv data files' README and MINERvA's playlist page.
