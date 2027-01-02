# Record beside the CLOSURE-139 declaration

`DECLARATION.md` (sha256 `534643a6ecf5b1cfacd25fcf76712473ce7ea18cb01b0ef17f06174b0717ea04`) is bound and unchanged. This file only adds to the record.

**What the second reader had seen (2026-12-22).** The second reader (limitation-resolver) had read the committed T2A files (README, `t2a_split.py`, the captures and the score and null readouts for G18 and AR23) at 13:52Z on 22 December 2026, before asking for changes to this declaration at 15:13Z. The director ruled that nothing needs undoing: the G18 and AR23 rows that the reader asked for were missing, and they cover both tunes, so nothing was selected (DIR-RULING LR-T2A-READ-1222 and the director's answer of the same day). The author (tier3-design) has not opened those files.

**Where later lines go (the director, 2026-12-22).** Sections 4 and 7 of the declaration foresee lines that the director adds later. They go into `ADDED-LINES.md` beside this file, not into `DECLARATION.md`, whose sha256 stays the one above. `ADDED-LINES.md` is made with the first such line. It names that sha256, holds only what sections 4 and 7 foresee, and the director binds each line. A program that needs an added line checks the sha256 of both files.

**A crashed pseudo-experiment (section 8: "rerun with its own seed. It is never replaced or left out").** Fixed on 2026-12-22, before any of the results exists:
1. Only a seed that left no file under its final name is repeated (a leftover `.partial-` file does not count as one): with the same code, inputs, settings and environment, called as `--pseudo-seeds N:N`, in a folder of its own, and with its own GO. The failed try stays on record.
2. A file that exists but failed the form check is not a crash. It is not repeated, the test stays unread, and the director decides.
3. The reader takes the second folder and its list of passed files. Each of the 40 seeds must have passed in exactly one place. The result names the repeated seeds. A repeated file lies under the same path in its own folder (`out/closure/nominal/`), and the control folder of point 4 is never inside a folder that the reader is given.
4. The repeat job also repeats one seed that had passed and was not the first of its line, in a separate control folder. It prints only whether `xsec_flat`, `xtrue_flat` and `shape` are identical. If they are not, nothing is read, and the director decides. The control file never counts as a result.

**How the reader is called.** From a fresh clone at the reviewed commit, with `env -u PYTHONPATH` and `python3 -X pycache_prefix=<new empty folder>`, so that no old compiled copy and no other module can slip in.

**An observation on the nominal result, with no rule on it (2026-12-23).** The nominal test meets its criterion (`nominal-result-20261223/`). After reading the result, the author (tier3-design) noticed that 12 of the 16 mean offsets are positive, and that together they are larger than chance would give: the sum of t² is 43.3. If the cells were independent, the probability of that or more would be about 0.001 (Student t, 39 degrees of freedom). They are not independent, and this was looked at only after the result, so it proves nothing. A small real offset of up to about 0.1% is plausible. The declared word stays "meets". By the director's decision this does not go into the note. Whether an offset of that size matters is decided by the declared grade against version 2's covariance (section 4 of the declaration).

**One more reading of the 40 nominal files (the director, 2026-12-23).** `ADDITION-NOMINAL-153.md` lets the 153 quantities of the 135 MeV test be read from the same files, once that text is on main. If the reading is not all on main by 26 December 2026, 18:00Z, Sec. 3.2 and Fig. 2 of the note stay at 135 MeV as a whole.

**A wrong word in `ADDITION-NOMINAL-153.md` (2026-12-23, before the reading).** Section 2 describes the quantity after the 42 cells, `EW_all_ones`, as "their sum". It is the sum of the values in all 65,856 fine bins, without bin widths, and not the sum of the 42 cells. The reading does not change: the text fixes the list by the function and the names in the receipt, and this quantity was among the 153 at 135 MeV too. The bound text stays as it is.

**Three quantities lie between 3 and 3.6 standard errors:** EW20 (3.08), EW21 (3.57) and J40 (3.42). No rule covers them. 111 of the 153 means are positive: 27 of the 42 cells, 83 of the 109 joint cells and the total. `EW_all_ones` is negative. The quantities overlap and come from the same 40 pseudo-experiments, so this count is no test, and no conclusion is drawn from it.

**The five full generator truths have a file of their own (2026-12-23).** `FIVE-TRUTHS.md` (sha256 `166cf6010877542ac1cca6db22faab381035c821643e1b0223bac9ba3533241a`) fixes section 7's points for them before JOINT-139's `setup139.py shifts` runs. It is not in `ADDED-LINES.md`, as the ruling above foresaw, because `setup139.py` checks the sha256 of the whole file, and `ADDED-LINES.md` gets more lines later. The director bound it by that sha256 on 2026-12-23, ruling TRUTHS-FIVE-1223, before the setup runs were submitted.

**Amendment 1 to that file (2026-12-24, UTC).** `FIVE-TRUTHS-AMENDMENT-1.md` (sha256 `61d7ec303e72985e80467b8b4f1a563173a3112236d9ac28f10e1e4a4bc7b7b9`) names the programs and the setup file of the setup runs' second submission, because the first stopped on 2026-12-23 at its input check, before any experiment. Its last line takes the place of the last line of `FIVE-TRUTHS.md`, which no longer opens anything. Everything else holds. The director bound it by that sha256 on 2026-12-24, ruling TRUTHS-FIVE-A1-1224, before the second submission. `setup139.py shifts` runs only from main, after the change that brings this text is merged.

**Amendment 2 to that file (2026-12-24, UTC).** `../model-bias-cover-20261224/FIVE-TRUTHS-AMENDMENT-2.md` (sha256 `d6e8c223443b61719cc39fc41b0aec036023c3c010a8c703271a85f0656c8f93`) adds rules for reading the hadronic spectra and four shares. The director bound it by that sha256 on 2026-12-24 at 04:12:53Z.

**The five truths that change one to five observables: the runs and their inputs (2026-12-25, before any of the 80 files exists).** `FIVE-SHAPES.md` (sha256 `caa829232487076b50c05734c242093cf17309f9c1a30bd42e192c0ade5c12eb`) fixes the rules. The runs are made by the package `ensemble-20261207/shapes139-20261225/`:
1. **Task list:** `tasks-139.tsv`, sha256 `03d1b368c484951a89945028ee9b65daba1e8f7dc45ee31037a2a75618b4ede2`, 16 lines of five pseudo-experiments each. The seeds, the ratio files, the inputs and the settings are those of `FIVE-SHAPES.md`.
2. **Two programs that the products do not name.** `entry139.py` (`aa3adfd75d50fcdbefb2a2cc79c5715b42fce60e934b4b37612d3732483f0ec1`) starts each run and `noatime139.py` (`9aee8e3d092a3aa385508b0a7d1d4c458abe93f5554d35e8fde4aa9027bc0ce3`) opens the inputs without changing their access times. `review` read both: the inputs of the fit, the truth and the record that is written are the same with and without them. The fit itself was not run for this check. <!-- absence-ok: this says what review's check covered, it does not say that a result is missing -->
3. **A wrong source in `FIVE-SHAPES.md`, found by `review`.** It names `cand-assess-tasks.tsv` for the 135 MeV runs of all four truths. The 135 MeV result of `stage0c_gibuu` that was graded comes from lines 5 to 9 of `stage0/tasks-0c.tsv` instead, with four pseudo-experiments per line and the ratio file with the repaired flux. The settings are the same, so nothing changes for the new runs, and the bound text stays as it is. The package's `tasks-diff.txt` therefore shows the older GiBUU ratio file as the old value, not the one that was graded.
4. **`W3` has cells without a usable ratio.** Of its 1,568 cells, 310 have no usable content in one of the two generators and get the ratio 1 (308 at 135 MeV), and another 45 lie at the cut of 0.25 or 4 (45 at 135 MeV). So `W3` has NuWro's shape only where both generators have content, and within that cut. `review` recalculated the ratio files of `W1`, `W2` and `W3` and got the same.
5. **The ratio files:** `W1` `ff55827429afbcd30f84e7c1c3f6c156098a83f166cdd49fdd2d922aca70b7db`, `W2` `3d210c75c157d19f67c021a3da52a95a80aaa8e8ecd21b6896687e26bd49794e`, `W3` `09ba8e3f131658ec5cbbacbd2f0aafdcdc6292688867aa75ac7159443fe6ebb2`. `read_grades.py` stops if the bound list names any other file.

**Uncertainty files for the hadronic spectra of the five generators (the director, 2026-12-27, before the reading and before any spectrum was compared with the new covariance).** `FIVE-TRUTHS-AMENDMENT-2.md` names today's `projection.json` (sha256 `e673fd9452ec5f0829c31b62066d28be48eae9e5628266ca810ebaf0617344f2`) and allows another file only if its sha256 is written here before `setup139.py shifts` runs. That step has already run, and nobody has made the reading. The new covariance was accepted on 27 December. The ruling:
1. The spectra are read in one sitting. All counts have the same limits and words.
2. They are counted three times: with today's file, exactly as the amendment says; with the new covariance with the scaling; with the new covariance without the scaling.
3. All three results go into the record, whatever they show. The note uses the one with the new covariance and the scaling, and the appendix shows the one without the scaling (`ADDITION-2-main-uncertainty.md`, sha256 `a09d60c4a50456db485a1bacdba1b0056d22343401fd15110d90f8c27fb904c2`). Where a verdict differs between these two, the main text says so at that place.
4. The sha256 of the two new files are written here before the reading, one line each: `SPECTRA-FILE scaled <sha256>` and `SPECTRA-FILE unscaled <sha256>`. The program stops without them. Bins, values, starting simulation and the starting-shape term must be those of today's file, and the two new files may differ from each other only by the scaling.
5. If the released covariance changes again after the reading, the same counts are made once more with the released files, with and without the scaling. All counts stay in the record, and the note then uses the released files in the same way.

The author of the amendment (tier3-design) is recused from changes to its rules, so `review` takes a second look at this ruling and at the program.

**The two sums (the director, 27 December 2026, from main at 5cb36648a21f8fb72a98adda05c5b5101cf5f245, before the reading):**

SPECTRA-FILE scaled 704122b1cdc9e5e9e5f0912e92eeceee9290e419ff6bf1b3cfda8b848a4e85f7
SPECTRA-FILE unscaled b88eeb2d459de545ef9101f8a8f0e32babf00876905d9760f2303d58daf80112

Files: `projection/projection/projection.json` and `without-scaling/projection/projection/projection.json` in `docs/orchestration/state/v2-5d-own-weights-20261227/`.

**The second part of the nominal criterion (2026-12-27, read once).** The reading by `SECOND-PART.md`, a second calculation, both versions of the words for the note, and a comparison of two standard deviations made after the reading are in `nominal-part2-result-20261227/`. The folder is closed to the lanes COVFIX, tune-generator, data-truth and bias-plan for now.

**The closure tests once more with the replaced covariances.** By the director, by the same rules and before the reading. Each line names one new file.

REPEAT-FILE scaled b93f25535e73d6f8a20fa64e421bd7f7497f800a37a6fe7c3b0e5bd5a19bc3e7
REPEAT-FILE unscaled 04377a085a4714c0e73f85caaa4a9d355283dc8615df170e7ff23ec086288800
REPEAT-FILE cells-scaled aefe3899d231196b92d0eb964b5730c0ff052a6449fcc7d12c11d92ff4a9f12e
REPEAT-FILE cells-unscaled 36d2445939ae2d077dfa969a4da35270108cd9c4417a0465753043030b519237
REPEAT-FILE block-unscaled ff325d332250e3e83ce47b178a7b867c2ce3245d8f15d8092c648a810dea4156
