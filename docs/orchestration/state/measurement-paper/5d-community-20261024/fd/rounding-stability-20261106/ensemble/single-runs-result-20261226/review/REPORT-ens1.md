# The 96 single runs (ENS1, stage 2), recalculated by review

26 December 2026. The director opened it to estimators and tier3-design on 26 December, after comparing it with estimators' result: they agree. Closed to everyone else.

- **Program:** recalc-ens1.py, sha256 3149c1cdfedd75e34fe3acef2cfecabed310084bcbad5762f25377b456449caa. **Input:** s.out, c06773a7fae5f5064b03b57f7487eabe28b43efad2b4aa82500cd438a64cf128. **Output:** ens1.json in this folder, 120598df6abfdfb379f5714be5079908bee97c120dc61ab32529d25cc89ca72e.
- **How independent:** I wrote the program after reading estimators' program, so only the code is independent, not the choice of method. I hadn't seen estimators' numbers when I wrote this.
- The program first reproduces November's result from the committed file (relative 1e-9); otherwise it writes nothing.

F is November's comparison run: one control closure per truth from FD-STAB, without a shift and in single precision. E is the ensemble. "Place" is F's place among 97 (F and the 96 runs), 1 = smallest bias. "Worse" is the number of the 96 with which November's test, at November's limits, would have called the ensemble worse at that truth.

## The bound numbers
- **GiBUU truth (stage0c_gibuu), rms bias:** F is at place 2 of 97. Case: **unusually good**.
- **November's verdict there** comes out with 4 of the 96 (4.2%, 95% interval 1.1% to 10.3%). Class: **below 10%**.
- **All 17 truths together:** at least one truth is called worse with 67 of the 96 (69.8%, 59.6% to 78.7%).
- **The other 16 truths, how often F is among the best or worst:** rms 0 times best, 2 times worst; largest bias 1 time best, 0 times worst. A single one of the 96 reaches up to 2 to 3 of these. F is above all of them in none of the four counts.

## All 17 truths

| truth | worse, of 96 | place, rms | F rms | E rms | sd of the 96 | sd assumed in November | place, largest | F largest | E largest |
|---|---|---|---|---|---|---|---|---|---|
| A7_genie_cv | 0 | 41 | 0.01719 | 0.01722 | 0.00011 | 0.00011 | 3 | 0.03079 | 0.03147 |
| A7_genie_mec | 0 | 92 | 0.01505 | 0.01489 | 0.00010 | 0.00012 | 7 | 0.02658 | 0.02698 |
| A7_gibuu | 35 | 86 | 0.1305 | 0.1296 | 0.00065 | 0.00013 | 85 | 0.3645 | 0.3610 |
| A7_nuwro | 14 | 41 | 0.0462 | 0.0463 | 0.00040 | 0.00014 | 83 | 0.1034 | 0.1013 |
| P1g | 8 | 97 | 0.04266 | 0.04212 | 0.00024 | 0.00010 | 86 | 0.1009 | 0.1001 |
| P1r | 15 | 49 | 0.03951 | 0.03949 | 0.00031 | 0.00011 | 26 | 0.09298 | 0.09363 |
| P2g | 0 | 29 | 0.06409 | 0.06421 | 0.00018 | 0.00015 | 20 | 0.1755 | 0.1760 |
| P2r | 0 | 60 | 0.06126 | 0.06121 | 0.00014 | 0.00015 | 72 | 0.1572 | 0.1568 |
| P3g | 1 | 53 | 0.01951 | 0.01948 | 0.00012 | 0.00011 | 46 | 0.03609 | 0.03618 |
| P3r | 0 | 56 | 0.00598 | 0.00598 | 0.00006 | 0.00014 | 35 | 0.01347 | 0.01355 |
| W1 | 0 | 95 | 0.02244 | 0.02217 | 0.00013 | 0.00011 | 91 | 0.04288 | 0.04221 |
| W2 | 0 | 51 | 0.00616 | 0.00616 | 0.00007 | 0.00011 | 61 | 0.01081 | 0.01077 |
| W3 | 16 | 48 | 0.03845 | 0.03847 | 0.00030 | 0.00011 | 49 | 0.0884 | 0.08841 |
| closure_nuwro | 8 | 26 | 0.02699 | 0.02723 | 0.00036 | 0.00014 | 18 | 0.06815 | 0.06949 |
| nominal | 0 | 7 | 0.00096 | 0.00103 | 0.00004 | 0.00010 | 69 | 0.00221 | 0.00218 |
| q3 | 5 | 78 | 0.06536 | 0.06516 | 0.00027 | 0.00012 | 63 | 0.1295 | 0.1292 |
| **stage0c_gibuu** | **4** | **2** | 0.05596 | 0.05647 | 0.00022 | 0.00011 | 6 | 0.1058 | 0.1067 |

## What I read from it (not a bound number)
- At the truths with frequent "worse" verdicts, the 96 runs scatter 2 to 5 times as much as November's test assumed for a single run (A7_gibuu: 5.1; W3 and P1r: about 2.8; stage0c_gibuu: 1.9). The 96 runs scatter more there than November's limits assumed.
- So most single runs would have failed November's test at one truth or another.
