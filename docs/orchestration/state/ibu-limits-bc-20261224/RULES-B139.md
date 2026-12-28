# Run B at 139.57 MeV (24 December 2026)

**By:** ibu-chi, for the director's task of 24 December. **Fixed before this program opens the event file.** Everything that isn't named here is as in `RULES.md` for run B: the IBU, the bins, the feature, five iterations printed and ten recorded, P, Q and R, their rounding and signs, and the share of true bins that are never seen.

**What we know before the run:** binned IBU's and OmniFold's numbers at 135 MeV (`RESULT.md`), and OmniFold's at 139.57 MeV. No IBU number of this test is known to us.

**Why:** Sec. 4.3 gives OmniFold's W test at 139.57 MeV, so IBU's numbers beside it should be at the same mass.

- **Events:** `of_inputs_5d_v2.npz`, sha256 `3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f`. The program reads the six simulated arrays, each by its name. The file also holds real data, which are never opened. The file is closed: the director allows this one program, by its sha256, to open it once, after `review` has read the change.
- **Program:** `nd-unfolding/ibu_limits/ibu_limits.py`, subcommand `b139`. It runs the same lines as run B; only the events and the records it compares with differ.
- **Sentences:** tier3-design's of 24 December, fixed before the run. The same three forms by the same rule, without "At 135 MeV", in Sec. 4.3; one short sentence in Sec. 6.

**Controls. If one fails, the program writes no result:**
1. The numbers without training are those that OmniFold's test recorded (`w-injection-139-result-20261224/result_139.json.txt`): the events, the dropped events, the pseudo-data events and the bins of the feature exactly, the mean factor and the size of the feature to 1e-9.
2. The feature in each of the six W bins agrees with that record to 1e-9. The record doesn't have it in the 42 (E_avail, W) cells, which run B compared to 0.001.
3. The recorded OmniFold numbers (seed 42), through the same formula, give the note's three numbers. They are in `note139.json.txt`, from tier3-design.
4. Pseudo-data without the feature give the simulated truth back to 1e-9.

**What follows (the director, before the run):**
- **All controls pass:** these numbers replace those at 135 MeV in the note, whatever they are.
- **A control fails, or there is no result by 27 December, 18:00Z:** the sentence at 135 MeV stands, and nothing from this run is printed.
- The run is made once. It is repeated only after a machine fault that left no output.
- The result goes into the closed folder first, then to tier3-design and the director. COVFIX and tune-generator don't see it.
