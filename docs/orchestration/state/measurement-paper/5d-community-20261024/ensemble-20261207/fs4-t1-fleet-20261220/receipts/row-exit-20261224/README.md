# A row ends with its own exit code (T1-EXIT-1224, 2026-12-24)

`nd-unfolding/fs4_row_exit.py` runs a row's program and then ends the process without the exit routines. In job 63796800
ROOT had crashed in one of them after the row was done (KNOWN_ISSUES 176). The job script differs in one line: that file
stands in front of the row's program. Every row program, the gate, the readout and its checks are unchanged.

| the director's point | shown by |
|---|---|
| The row's own exit code comes through; no failure becomes 0 | `test_fs4_row_exit.py`: numbers, a text, an exception with its message in the log, five signals. `test_fs4_t1_runner.py`: seven kinds of failure each stop the whole job, and a row that crashes only in an exit routine is done |
| Output is complete, product and sidecar are written and closed | `test_fs4_row_exit.py`: Python's and C's buffered output, a product and a sidecar written as the rows write them, output that can't be written (exit code 120) |
| No skipped exit routine is needed | the list below |
| A real row gives the same product with and without it | `real-row.json` |
| What a product records about its own program stays the same | `real-row.json`: every other field is the same, and none names the wrapper |

One code differs from python3's on purpose: `sys.exit(256)` gives 1. python3 gives 0.

## Real rows (`fs4_row_exit_real_row.py`, `real-row.json`)

A stability, a closure and a C3 row ran as the job runs them, with real ROOT 6.28.12 and LightGBM 4.6.0, on a small made-up
input. Each ran twice without the wrapper and once with it, into the same paths. All arrays are the same. Of the 562 to 692
fields, only the times differ, and the sidecar's sum of the product that holds those times. Two runs without the wrapper
differ from each other in the same way.

Not the same as at NERSC: the input, the paths, and the versions (`env-explicit.txt`; there it is Python 3.11.14). ROOT's
crash itself did not occur here. The tests plant a crash at the same moment instead.

## The exit routines that are skipped

The same run lists every routine the rows register, and what is left when the wrapper ends the process.

| routine | what it does | needed? |
|---|---|---|
| `ROOT.cleanup` | takes down ROOT's objects | no: the rows write no ROOT file |
| `logging.shutdown` | flushes log handlers | no: the rows' programs log nothing to a file, and stderr is flushed |
| `multiprocessing.util._exit_function` | ends child processes | no: no child process was left |
| `weakref.finalize._exitfunc` | runs finalizers that haven't run, here `TemporaryDirectory`'s | no: `fb_pilot_gates.py` closes its folder itself, and no temporary file was left |

No file was open for writing. The row programs and their own modules register no exit routine, and they write only files that
they close themselves. ROOT's and other C++ libraries' own teardown is skipped as well.

## Planted faults

`mutants-row-exit.txt`: 19 of 19 caught. `mutants-runner-new.txt`: the 6 that concern the changed line, 6 of 6. The other 93
of the runner's list were not run again for this commit. <!-- absence-ok: says which planted faults this commit ran, not that a result is missing -->

`mutants-package-shard0.txt` to `-shard2.txt`: the launch package's 49 new and changed faults at 23a80d16, 49 of 49 caught.

## Notes from the reads (`review` and the director, 2026-12-24)

- **The last flush:** if it raised something other than OSError or ValueError, a row's 0 would stay 0. The product and its sidecar are
  closed by then, and nothing in the job is known to raise one. The file stays as it was read; if it ever changes, this goes with it.
- **`aside` also refuses if a `.partial-` file lies under the root.** `FORM-REST.md` doesn't list that. The fetch of 05:17Z counted none.
- **Expect one `NEITHER` line,** for `fs4_T1R_stability_j51`, which was cut off before it wrote a product.
- **`submit-rest` prints "SUBMITTED: bad array subscript" on stderr** for its first job, because the list of jobs is still empty. The value
  it uses is right.
