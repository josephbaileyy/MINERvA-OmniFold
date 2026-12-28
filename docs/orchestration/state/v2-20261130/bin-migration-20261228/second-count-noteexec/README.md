# The two shares of signal that stay in their bin, counted a second time

PRELIMINARY. Simulation only. By note-exec, 28 December 2026, with a program of its own, written and run before `../README.md` and `../bin_migration_139.json` were opened. The director read the program and approved the one run.

**Question.** Of the signal that passes the truth and the reconstruction selections and whose true values lie in one of the sixteen regions, which share is reconstructed in the bin it comes from?

| bins | this count | `../bin_migration_139.json` | relative difference |
|---|---|---|---|
| the sixteen regions | 0.6773928635095828 | 0.6773928635095786 | 6e-15 |
| the 65,856 fine bins | 0.12704132097452095 | 0.12704132097452062 | 3e-15 |

Compared with: `regions` and `fine`, `in_regions`, `stability`, `overall`. The weight in the denominator agrees to 2e-14.

**Control:** each region's own share equals `stability_139` of `../../sec2-139-20261223/sec2_counts_139.json`; the largest relative difference is 7e-14 (limit 1e-9).

| input | sha256 |
|---|---|
| version 2's events, five simulated arrays | 3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f |
| edges of the fine bins (`edges.npz` of `weights-pack-20261227`) | f2fa29529bd33859513c4b7bb22d921fdf115fa74d0605dd133953832aa75e91 |
| the regions, `nd-unfolding/pv-ladder/readouts/h2_definition.json` | b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89 |
| the control, `sec2_counts_139.json` | 47adc862e787425e9866d29561cb94f254179f59826302a5f9223f11fdfd5157 |

`migration.py` is the program and `result.json.txt` its output. `test_migration.py.txt` compares it with a count event by event on made-up events; it uses local paths.
