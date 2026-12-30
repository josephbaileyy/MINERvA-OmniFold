# The small example

One case of each kind of run that version 2's five-variable result and the new unbinned two-variable result (p_T, p_∥) need,
with their uncertainties, on invented events. It shows that a small set of files is enough to run them. Its numbers mean
nothing for physics. The programs stay where they are.

## Run it

Install the packages as in the README's [Try the code](../../README.md#try-the-code). Then, from the top of a checkout:

```
python3 reproduction/minimal/export.py /some/new/folder
python3 reproduction/minimal/small_case/run_case.py --root /some/new/folder --out /some/other/new/folder
```

- Both folders may be new or empty. Keep them outside the checkout and apart from each other.
- The last line is PASS or FAIL; check the exit status too. Allow one to three minutes with one thread. No ROOT is needed.
- The last digits of a result depend on the number of threads and the processor type (recorded relative differences are about
  1e-11 to 6e-11), so the comparison allows 1e-9.
- `--only central,flux` runs those two cases. Selecting any `muon_...` case also runs `central`. `--only covariance` runs both
  covariance checks; `--only covariance_own` compares only the second.
- The stored numbers were made with Python 3.11.14, NumPy 1.26.4 and LightGBM 4.6.0. GitHub's check uses Python 3.12 with
  `numpy==1.26.4 scipy==1.15.2 scikit-learn==1.6.1 lightgbm==4.6.0`.

## The cases

| Case | Kind of run |
|---|---|
| `central` | the result itself |
| `replica`, `seed_replica` | a bootstrap replica; the same replica with another random seed of the trees |
| `varied`, `flux` | other event weights; a variation of the neutrino flux, which also has its own integrated flux |
| `shifted`, `response` | a detector variation; a member of the response term |
| `period` | one run period |
| `start` | another starting shape, for the model term |
| `muon_central`, `muon_replica`, `muon_seed_replica`, `muon_varied`, `muon_flux`, `muon_shifted`, `muon_period`, `muon_start` | the corresponding runs in p_T and p_∥ through `few_vars/fv_member.py`. The `response` fixture varies only E_avail and has no muon case |
| `two_central`, `two_replica`, `two_shifted`, `two_varied` | runs on two-variable input tables with the older programs. `two_varied` is expected to be refused |
| `wrapped_central`, `wrapped_varied`, `wrapped_shifted` | checks through `ensemble/ensemble_data.py` that rerun the corresponding cases and store each event's weight |
| `covariance`, `covariance_own` | the covariance from made-up results; the same with the missed events' own weights in the 167 weight variations |

`seed_replica` gives the same numbers as `replica`: these trees draw nothing at random, so their seed changes nothing. The case shows only
that the option runs.

`seed_replica` gives the same numbers as `replica`: these trees draw nothing at random, so their seed changes nothing. The case
shows only that the option runs. A `wrapped_...` check runs automatically with its base case.

## What is checked

The comparison takes every fortieth bin, the sum and the number of positive bins. The `wrapped_...` checks also repeat their
case bit for bit. The run also fails if a program opens a file that isn't on the list. That check sees what Python's audit
hook records in the runs' processes, not what a native library reads by itself.

## The files

| File | What it is |
|---|---|
| `FILES.tsv` | the list: every file, its job, how it was checked, its checksum |
| `export.py` | copies exactly these files, unchanged and with their paths, into an empty folder |
| `small_case/run_case.py` | runs the cases from that folder alone and compares them with stored numbers |
| `small_case/make_inputs.py` | makes the simulated events (invented functions, no real data) |
| `small_case/covariance.py` | the covariance steps on made-up results |
| `small_case/expected.json` | the stored numbers |

## The labels

The column `checked` in `FILES.tsv`:

| Word | Meaning |
|---|---|
| `ran` | ran in the small case, from the exported folder alone |
| `own test` | ran only in its own test, in the full repository |
| `read` | only read. The programs that make the input tables need ROOT, MINERvA's software and the experiment's files |

## More

[DETAILS.md](DETAILS.md) says how the list was made, which programs have changed since version 2's runs, which numbers the
programs carry, what isn't in the set and how the two-variable runs work.
