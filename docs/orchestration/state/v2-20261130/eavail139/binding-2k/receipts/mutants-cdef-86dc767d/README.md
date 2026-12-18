# binding-2k: C-DEF provenance mutants at the PR head (DIR-RULING-2K-CDEF-PROVENANCE-1218, term 2)

The run is THE FC3 run under DIR-WAIVE-FC3-2KCDEF-ORDER-1218. The director extended the waiver to 86dc767d; r3 was the
last read.
- Ops slot: fleet SLOT 2 ("QUEUE ops SLOT 2 ORDER", 2026-12-18T01:39Z).
- Driver: `run.sh.txt`, sha256 bfc98aa3bcfee539d045cea4f9e816835e300d17451b8caa19a08fd66ae379f8. The director OK'd
  it before START. Its diff against the OK'd bf615404 is in `run-vs-bf615404.diff.txt`.
- Run: one python, nice 19, BLAS/OMP/MKL 1, timeout 3000.
- Head 86dc767ddebd4d4f65d81c8253366847a96a4f14 (lane b8d8afe7 + main 58be010f).
- `run.txt` (verbatim):
  START 2026-12-18T02:11:37Z, runner pid 145037; END 02:23:51Z, rc=1; peak RSS 194880 kB (`time.txt`).

| target | mutants | killed |
|---|---|---|
| cdef (`check_def139_inputs.py`, `test_binding_2k.py`) | 24 | 24 |
| prep_sh (`sbatch_pvl_prep139.sh`) | 7 | 7 |
| connect (`make_connect_2k.py`, `test_connect_2k.py`) | 2 | 0: SURVIVED (see below) |

Baselines: test_binding_2k 56 ok; test_connect_2k 62 ok, with the allowed skip `test_no_config_refuses` (read from the
clone). The clone was clean after the run. `mutants.txt` is the runner's stdout. `mutants-2k-cdef-86dc767d.json` is
its record, including the clone's file sha256s.

## The 2 connect survivors: a pre-existing harness gap, not a C-DEF defect

`connect:PRE_HASH_OFF` and `connect:INPUT_ROWS_TWO_PINS_OK` mutate the generator `make_connect_2k.py`.
- `test_connect_2k.py` renders the connect from the generator only while config-139.json is uncommitted
  (setUpModule, the fixture path). Since #2250 committed it, the harness runs the committed `eav139_2k_prep_connect.sh`.
- The runner scores only the named test's class, so a template mutation reaches no named test. Only
  `test_committed_connect_is_the_derivation`, in another class, sees it.
- The same two mutants were killed on 2026-12-16/17 in the fixture state
  (`binding-order3/ki122-123-129-20261216/receipts/`). No connect mutant has run since #2250, so the gap covers every
  `connect` mutant.

The gate on the job's bytes holds:
- `make_connect_2k --check` ties the committed connect byte-for-byte to the generator;
- the behaviour tests run the committed connect;
- the template's only change since those kills is the FILES_SHA :51 value.

The harness fix and a full connect mutant run are tracked in KNOWN_ISSUES KI-153 item (5). The director accepted
this (option B, 2026-12-18), due 2026-12-19T12:00Z, right after the 2k fetch: "the job's bytes are tied to the generator by make_connect_2k
--check and the behaviour tests, and the gap is in the scoring."

## Earlier, void attempts at this term (kept for the record)

- 01:10Z at c36f6a64, driver da9582f0: rc=3, no mutant ran. The baseline skip `test_no_config_refuses` was not in the
  runner's allowed list; the list now follows config-139.json's state, read from the clone
  (`void-0110Z-run.txt`, `void-0110Z-mutants.txt`).
- 01:30Z at 8125d769, driver 5fec5677: stopped with TERM at 01:32:50Z, rc=143, after the baseline only. Delta read r2
  was NOT YET (1 blocking) (`void-0130Z-run.txt`, `void-0130Z-run.sh-5fec5677.txt`).
  **Changed-byte miss:** driver 5fec5677 differed from the OK'd da9582f0 in names, W and timeout only. It started
  before its sha reached the director. The director accepted it after the fact: "a driver that differs from the one I
  OK'd gets its sha to me BEFORE it starts, even when the change is only names and a timeout." Every later driver went
  to the director first: bf615404 (diff in `run-bf615404-vs-5fec5677.diff.txt`) and bfc98aa3.
- 01:48Z: runner 3949643 at 157e5900 (driver bf615404, OK'd) was ARMED on the ibu-chi gate. It was stopped at 01:50:05Z
  BEFORE START, with no run.txt, because delta read r3 had found a reproduced blocker.
