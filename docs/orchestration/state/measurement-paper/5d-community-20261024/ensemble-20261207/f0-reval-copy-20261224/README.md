# The smaller code copy for F0's re-validation (eav139, 2026-12-24)

**Nothing here has run at NERSC, and nothing here authorizes a run.** F0 is suspended until the director's own line.

The two re-validation runs, `smoke-r` and `submit-r`, copy the code by exact file patterns instead of whole folders. The
director approved this on 24 December 2026 for these two modes only, with a cap of 2,033 files and folders. How it works is
in `../final-members-20261210/README.md`, section "The exact copy". This folder holds the evidence.

| copy | files and folders |
|---|---|
| by folders, until now | 22,797 |
| by exact patterns, at 06351d64 | 1,694 |
| by exact patterns, at main 81058456 | 1,767 (wrapper 922; producers 218, 203, 190, 233) |

## What the director asked for, and where it is

1. **A program makes the list.** `../sparse-deploy-20261220/make_exact_copy.py`; 155 needed files in five copies.
2. **The login compares all five copies with it before any job,** and stops with the missing names. `login_f.sh`, the block
   "every file these modes read must be in its copy".
3. **The code runs in a real copy of this kind, traced, and once more with a needed file left out.**
   `../sparse-deploy-20261220/trace_exact_copy.py`; its output is in `receipts/`.
4. **Files whose absence nobody would notice.** `VERDICTS.tsv`, below.
5. **`submit-r` waits for `smoke-r`'s result.** `connect_f.sh` runs `check_reval.py` on `smoke-r`'s committed receipt.

## VERDICTS.tsv: every place where the code tolerates a missing file

A program listed the places in the Python code that the two modes run: a test such as `exists()`, a folder listing, or a
`try` that catches a missing file or import. There are 132. Each was judged by reading it. Line numbers are those of the
commits named in the row; none of the wrapper's files has changed between 06351d64 and main 81058456. `E/` stands for
`docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/`.

| verdict | places | meaning |
|---|---|---|
| IN COPY | 2 | The file is needed and is in the copy. The generator refuses a list without it. |
| STOPS | 27 | An absent file stops the run. |
| SAME | 5 | A folder is searched for modules. Every `.py` file directly in it is copied, and it holds no package folder; the generator checks that. |
| INPUT | 6 | A staged input on pscratch, not a file of the copy. |
| OUTPUT | 60 | The run's own output, reference or temporary file. |
| GIT | 6 | Git's own files in the clone. |
| NOT CALLED | 26 | These two modes don't reach the place. |

**The staged inputs.** Three of these places list the bank folder and take what is there. A missing bank file would change
the calculation without an error. The copy doesn't affect that. The login's two checks before the jobs stop if one of the
listed files is missing (737 for m5 and for m4e). They don't compare checksums. A changed file would show in the products,
which `check_reval.py` compares with the references for m6, m7 and m4e.

**The shell scripts** were read by hand. `setup_salloc_env.sh` loads two setup files, `unbinned_unfolding/build/setup.sh` and
`MINERvA101/opt/bin/setup.sh`, that git doesn't hold. So they are absent from every copy, the old one included. The script goes
on without them, and the job then checks the python version. The smaller copy changes nothing here.

## Limits

- The trace covers the code up to the point where the inputs are read, because the inputs are only at NERSC. After that
  point, the evidence is the followed imports and `VERDICTS.tsv`.
- m5 has no comparison with its reference in `check_reval.py`: that reference's bytes are not committed. It has the code
  check, the wrapper's own controls and the repeat on a second node.
