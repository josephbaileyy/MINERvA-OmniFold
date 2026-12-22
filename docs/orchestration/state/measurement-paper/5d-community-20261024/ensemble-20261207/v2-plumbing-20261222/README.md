# The version-2 plumbing run: the assembler and its checker on real members

Owner: ens-build, 2026-12-22. **It is a test of the readers, not a result: plumbing mode (`../v2-assembly-20261222/FORMAT.md` section 6)
writes no cross section and no uncertainty.**

**Outcome: both programs pass on all 316 real definition 139 members that were at hand:** every class complete, except that the
statistical class has its first 50 of 2,000. They ran on main at `594de24e`. An earlier run on 141 members, before the universes' report
was on main (at `8b4d713c`), passed too, with the same program files.

| class | members | largest relative C-UNION (a) difference (limit 1e-12) | class report |
|---|---|---|---|
| central | 1 | 2.16e-14 | `../central139-20261222/class-verify-20261222T111355Z/` |
| statistical replicas, batch 1 of 2,000 | 50 | 2.40e-14 | `../arrays-a-run-20261211/class-reports-139-20261222/setA139-b1/` |
| seeds | 80 | 2.20e-14 | the same folder, `seeds139/` |
| laterals | 10 | 2.89e-14 | the same folder, `laterals139/` |
| universes | 175 | 3.62e-14 | the same folder, `universes139/` |

**What it shows:** both programs accept the real files of these classes with their manifests, reports, rosters and input digests, and
count the same members. The checker requires float64 cross sections, so the products of all five classes have them.

**What it does not show:** anything about the covariance arithmetic on real members, or about replica batches 2 to 4.

| file | what |
|---|---|
| `mk_inputs.py` | makes the inputs file. It checks every pinned file, each class's report, and that every member in a manifest is a file of the copy list (`../copyhome-20261222/files.tsv`) at the same sha256 |
| `run_plumbing.sh` | the whole run: updates a small checkout to origin/main, makes the inputs file, runs the assembler, then the checker. Its paths are this machine's |
| `run-316/` | the run on all 316. `plumbing.json` is the assembler's output and `check.json` the checker's |
| `run-141/` | the earlier run, without the universes |
| `rehearsal-central/` | the same two programs on the central member alone, earlier the same day, at main `4569e6cb` |

The members were read from `/home/agent/ibu-chi-data/copyhome/v2members-20261222T115224Z/unpacked` and from the central's own root; neither
is in git. The inputs files are committed with `.txt` added to their names; the bytes are the ones that ran, and their relative paths
are from the folder on this machine where they were made (`~/director-tools/hub/v2-plumbing-b1-20261222/`).
