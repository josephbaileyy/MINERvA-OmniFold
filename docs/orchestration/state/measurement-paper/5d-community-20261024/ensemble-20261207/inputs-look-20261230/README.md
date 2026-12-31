# inputs-look-20261230: are the January runs' input files still there?

A read-only look at 777 files on NERSC's scratch disk: does each exist, how big is it, when was it last changed and last read, and does its sha256 still match the recorded one? Nothing of their content comes home.

## Why

The 2D pseudo-experiments (pT and p∥ alone, at the coverage test's two known truths) should run between 16 January and 2 February 2027. They use the coverage test's files, about 80 GB, most of them made on 3 December 2026. NERSC deletes scratch files that nobody has read for 8 weeks. The director asked for a look before 11 January, so that there is time to make something again.

## Which files

`files.tsv` has every path, with its size where one is recorded, its sha256, and the list or receipt on `main` where they stand. `mk_look.py` collects it from there.

| use | files |
|---|---|
| pseudo-experiments: event file, background, weights of all variations, both tunes' ratios, flux tables, two stored clipping files | 752 |
| the 2D unfolding's own detector weights and its flux file | 17 |
| the split replicas: the weights that two earlier fits stored | 2 |
| the larger GENIE and NuWro samples: the generated-event pool | 6 |

The list for the pseudo-experiments is the coverage test's own list of inputs, all of it: some of its files may turn out not to be needed. The runs' own programs check their inputs again when they start; this look only gives an early warning.

## How

1. `connect_inputs_look.sh <its sha256> <cov2d's token> look` makes one connection and sends `inputs_look_sent.py`, which is `inputs_look.py` with the list in it. No job and no new file at NERSC. On a login node it reads about 80 GB once, four files at a time, at the lowest priority, for at most 25 minutes.
2. The program takes only the 777 full paths. It lists no folder. Each file is opened once with `O_NOATIME`, so that the look doesn't change when it was last read; if that's refused, the file isn't read. A missing or changed file is reported, and the look goes on.
3. The output's checksums are committed before anybody reads it.
4. `read_inputs_look.py <s.out>` checks that the output is whole, and names every file that is missing, changed or wasn't read.

**The look keeps nothing alive.** Reading with `O_NOATIME` doesn't count for NERSC's clean-up. If a file is due, cov2d copies it.

## Files

- `inputs_look.py`: the program. `mk_look.py`: writes `files.tsv`, `inputs_look_sent.py` and the launcher; `--check` compares them. The launcher's gates are those of an earlier look at one file.
- `read_inputs_look.py`: reads the output at home.
- `tests/test_inputs_look.py`: both programs on made-up files, and the launcher with a stand-in for `ssh`.
