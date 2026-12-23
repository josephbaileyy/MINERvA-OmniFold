# binding-2k: KNOWN_ISSUES 153 item (5), full 2k mutant run at 35c5ded9

The harness fix under test makes test_connect_2k.py's setUpModule re-render the connect from the clone's
make_connect_2k.py and commit it whenever it differs from the committed connect. A connect mutant therefore reaches
the connect under test. Before the fix, PRE_HASH_OFF and INPUT_ROWS_TWO_PINS_OK SURVIVED at 86dc767d.

- Head 35c5ded923decea5cc4fd3f168fcf7c2968c53ec (lane/ki153-5-20261218).
- Runner mutants_2k.py sha256 5139a92e71efe98a9baef36696431c647c0b19e14349737318a84b35c0ba6921.
- Harness test_connect_2k.py sha256 51f13687bce887c4a4b489f20f7ce36cba30bea0ee706ffb92f5d35241e1cad6.
- Fleet slot 1 (ops GATED GO, re-OKs 19:2xZ and 20:53Z). One python each, nice 19, BLAS/OMP/MKL 1.
- `slot-rows.txt` holds this lane's KI-153 rows from hub/mutant-slots.txt.

## Run 1: all 119, gate `gated_ki153.sh.txt` (9d4dab01, DIR-OK-KI153-5-GATE)

- The first arm (17:05Z) refused because a START row appeared after arming (`run1-gate-refused-1721Z.txt`). The same gate was then re-armed.
- START 2026-12-18T17:21:44Z. The python ran under `timeout -k 30 12600`. END 20:51:44Z, rc 124: the timeout stopped it.
- PEAK_RSS_KB=198160. The lr-ki tree was clean after.
- Baselines: test_binding_2k 56 ok; test_connect_2k 63 ok, with the allowed skip test_no_config_refuses.
- Then 40 mutants, all connect, all **killed**. They were the first 40 in the runner's order.
- The runner writes its JSON only at the end, so run 1's record is `run1-run.txt` (its stdout) and `run1-gate.txt`.

## Run 2: the 79 run 1 did not reach, gate `gated_ki153_run2b.sh.txt` (5edf02df, DIR-OK-KI153-5-RUN2B)

- `gated_ki153_run2.sh.txt` (d1ebe84f, DIR-OK-KI153-5-RUN2) refused at 20:51:54Z: 8 other-lane START rows had appeared after arming (`run2-gate-refused-2051Z.txt`). Nothing ran.
- 2b differs from d1ebe84f only in HARD_STOP (19T03:30Z). The director withdrew the 23:48Z rule.
- The gate derived `run2-names.txt` from `run1-run.txt`. It refuses on any non-killed run-1 verdict, and it requires run 1's names to be the runner's own prefix (40 + 79 = 119).
- START 20:53:11Z. END 22:51:58Z, rc 1. PEAK_RSS_KB=198184. Clone clean after.
- Baselines as in run 1. Then 78/79 **killed** and 1 **INVALID** (`mutants-2k-run2.json`):
  connect:DERIVE_DROPS_A_KEPT_LINE, "the output names IndentationError".

## Measured rate (director: record it)

- About 4.1 min per connect mutant with slot 2 idle: run 1, 26 mutants by 19:18Z, the run.log mtime.
- About 6.3 min per connect mutant with ibu-chi's run in slot 2 from 19:45Z: 14 more by 20:46Z.
- Run 2: 79 mutants (35 connect + 44 binding-file) plus both baselines in 1 h 59 min.
- The 12-14 receipt (mutants-3184767c) ran ~1 min per connect mutant. Since the fix, each class-only run pays the
  harness's re-render and commit, and there is fleet contention.

## The one INVALID: spot check (`spot/`, DIR-OK-KI153-5-SPOT, ops GO slot 1)

- `spot/spot_derive.py.txt` (0cbc1748) reuses the runner's own clone setup, M, TARGETS, run(), class_of and BROKEN.
- It applied DERIVE_DROPS_A_KEPT_LINE (make_connect_2k.py `k = j + 1` → `k = j + 2`) in a temp clone and ran its class, TestDerivation.
- It saved what the runner discards. START 22:53:42Z, END 22:53:45Z, rc 0.
- `spot/spot.json`: rc 1. **target test_kept_lines_byte_for_byte_in_order = FAIL.** 6 FAIL, 12 ok, 1 allowed SKIP. Clone clean after.
- `spot/broken-context.txt`: the one broken-class line, `IndentationError: unexpected indent`, comes from
  `File "<string>", line 16`. That is the rendered connect's embedded python, run by
  test_gate_binds_checks_the_launchers_long_forms. It does not come from make_connect_2k.py.
- So the mutant is detected. Before the fix (3184767c) this mutant was killed. Since the fix, the mutated render
  reaches the behaviour tests, and the runner's BROKEN check ran before its target-FAIL check.
- The director ruled fix (a), not a ruling by decree. The runner's BROKEN check is narrowed to tracebacks whose
  nearest frame is the mutated file (or no file), and a runner self-check keeps make_connect_2k.py broken in its own
  code INVALID. Then `--names DERIVE_DROPS_A_KEPT_LINE` is re-run with both baselines. That run's receipt is a sibling directory.

Total at 35c5ded9: 118/119 killed, 0 SURVIVED, 1 INVALID pending that re-run.
