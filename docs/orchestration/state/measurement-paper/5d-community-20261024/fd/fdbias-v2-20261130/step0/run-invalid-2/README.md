# Step 0, launch attempt 2: INVALID (zsh did not word-split the env prefix), 2026-11-30

The director approved one relaunch. It was typed as a zsh one-liner, `E="env -i HOME=... *_NUM_THREADS=1"` followed by
`$E $PY -V`. zsh does not word-split an unquoted parameter, so `$E` was looked up as one command name and failed
(`env.txt` lines 3–4, rc 127). The pre-checks were chained with `&&` and guarded by `grep -q "numpy 1.26.4"`, so the
chain stopped there: **fdbias_step0.py was never invoked**. No `start_utc.txt`, `stdout.txt`, `stderr.txt` or output
JSON exists. `rc.txt` holds the failed pre-check's 127, and `env.txt` the launch line, the code sha and the two
failures.

Nothing was read or computed. The next launch goes through `../launch_step0.sh`, which holds the command as a bash
array, and waits for the director's word.
