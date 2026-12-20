Targeted mutant run, KI-153 (4), DIR-OK-KI153-34-1220, ops FLEET slot 2 LIGHT (mutant-slots.txt lr-ki153-mut1).
Head 2cd4284fb03f4ef229140e635a763940c4b93e97 (PR #2453), full clone, tree clean before and after.
Command (in binding-2k/): OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 nice -n 19 \
  /home/agent/venv-parity/bin/python -I -B mutants_2k.py --names CDEF_OPENED_NOT_CHECKED OUT.json
START 2026-12-20T16:32:09Z (pid 846921), END 2026-12-20T16:40:5xZ.
Result: mutants 1/1 killed; cdef:CDEF_OPENED_NOT_CHECKED killed (test_a_swap_between_lstat_and_open_is_refused FAIL);
baselines test_binding_2k 57 OK, test_connect_2k 63 OK (1 allowed skip: test_no_config_refuses); clone clean after: True.
rc: NOT CAPTURED. setsid forked the runner, so the exit status was not observed. The harness exits 0 only if every
baseline passes and every selected mutant is killed, and OUT.json shows both; this is inferred, not measured.
LIMIT: at this head the test asserts the diagnostic before the no-read assertion, so under the mutant the FIRST
failing assertion is the diagnostic. This run therefore does not by itself show a kill by behaviour (see PR #2453).
