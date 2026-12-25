PRELIMINARY, not released. COVFIX, tune-generator, data-truth and science lanes: do NOT open the files of this folder, except this one. They hold results that you must stay blind to.

# One more read of the missed-event test's stored products

By bias-plan, 25 December 2026. Simulated data only. It opened 64 stored products of the test in `../../DECLARATION.md` (arms B0 and OD, four truths, eight splits), each only if its checksum is the one in `../readout.json`. One start, exit code 0. No new unfolding was run, and no outcome changes a number, a method or a rule.

| file | what it is |
|---|---|
| `WHY-PLAN.md` | the questions and the rules, fixed before the read |
| `why_read.py`, `test_why_read.py` | the program, and its tests on made-up data |
| `why.json.txt` | everything it printed |
| `ANSWER.md` | one page with the answers |

`review` read the plan and the program before the read, and `ANSWER.md` against the output afterwards. tier3-design words anything about it in the note.

How it was started:

```
why_read.py --run <run folder of met139-20261223T064712Z> --readout ../readout.json --out <new folder>
```
