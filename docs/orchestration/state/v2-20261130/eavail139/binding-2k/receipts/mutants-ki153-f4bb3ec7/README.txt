Targeted mutant re-run, KI-153 (4), after the assertion reorder. DIR-OK-KI153-34B-1220; ops FLEET slot 2 LIGHT
(mutant-slots.txt lr-ki153-mut2, ops 834717). Supersedes nothing: ../mutants-ki153-2cd4284f/ stays as the first run.
Head f4bb3ec7c4ec7b7b9d3e0c316410c0712e1217e5 (PR #2453), full clone, tree clean before; porcelain 0 after.
Env: OPENBLAS/OMP/MKL_NUM_THREADS=1, nice -n 19, /home/agent/venv-parity/bin/python -I -B, cwd binding-2k/.
Step 1, foreground child of a waiter shell (wait $! -> rc file), pid 936444, START 2026-12-20T16:47:25Z:
  mutants_2k.py --names CDEF_OPENED_NOT_CHECKED OUT.json  -> rc 0 (measured)
  mutants 1/1 killed (test_a_swap_between_lstat_and_open_is_refused FAIL); baselines test_binding_2k 57 OK,
  test_connect_2k 63 OK (1 allowed skip test_no_config_refuses); clone clean after: True.  (out.txt, the .json)
Step 2, the probe probe_first_assert.py.txt (sha256 c738173fb65c7d5b..., scratch, applies the SAME anchor/replacement
in memory only, no file written), run as a .py -> rc 0 (measured; rc 0 only if exactly that assertion fails):
  FIRST FAILING ASSERTION = reads == [] at test_binding_2k.py:669: "Lists differ: [(3, 'rb')] != []" -- the
  swapped-in file was read (os.fdopen called) before any refusal. The kill is by behaviour.  (probe.txt)
END 2026-12-20T16:55:13Z.
