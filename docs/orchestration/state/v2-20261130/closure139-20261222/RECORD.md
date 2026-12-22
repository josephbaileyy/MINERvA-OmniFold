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
