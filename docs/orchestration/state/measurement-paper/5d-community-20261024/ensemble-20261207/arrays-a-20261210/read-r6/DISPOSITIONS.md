# Read 6 (closure) of the §7 (A) array package: dispositions (ibu-chi, 2026-12-10)

**The read**
- Reader: codex-school, gpt-6.2-sol, reasoning high, read-only sandbox (`reader-header.txt`); 104,895 tokens.
- Material: the package at `956aeffa`, reads 1–5, and the delta `9e168906..956aeffa`, which includes the merge of
  main (`prompt.txt`).
- Scope: the closure scope, plus bar (d): the launcher's own static gates run against the committed files.
- Verdict: **BLOCK** (`report.txt`, verbatim) on ONE new finding, MAJOR (a). Read 5's rows: 8 CLOSED, r3 #2
  RECORDED-OK, r3 #8 RECORDED-NOT-OK.
- Bar (d) was checked by the reader with the launcher's exact selector: 7 package files, every hash and both script
  pins match, and `TAPE_RE` finds nothing in the 7 files or the login.

| item | read 6 | disposition |
|---|---|---|
| new 1 | MAJOR (a): `export PYTHONPATH=$cl` would export a PYTHONPATH the setup had set but not exported, exposing its directory (e.g. a `ROOT.py`) to every Python child | **FIXED.** A plain assignment `PYTHONPATH=$cl` keeps the variable's own export attribute. Checked under bash, with the job script's own block: an exported `:/a` becomes `/a` in the shell and the child; an unexported `:/a` becomes `/a` in the shell, and the child sees it UNSET |
| r3 #8 | RECORDED-NOT-OK: a `.pth` inside the conda prefix can run code before the probe | **RECORDED, for the director.** Unchanged from read 5. The bound conda environment is trusted as the environment itself: it is pilot-c's, pinned by path and identity. A refusal of executing `.pth` lines inside it would refuse standard packaging files. **Recommendation:** accept. If the director wants it closed, the remedy is a pinned inventory (sha256 list) of the prefix's `site-packages/*.pth`, checked by the job. That inventory would be taken on NERSC under its own GO |
| r3 #2 | RECORDED-OK | — (the TERM window between the write and DONE leaves the ids fetchable, as recorded) |
| all other rows | CLOSED | — |
