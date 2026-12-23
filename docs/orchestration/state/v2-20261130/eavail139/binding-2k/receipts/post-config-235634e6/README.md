# binding-2k: the 2k tests after config-139.json and the connect are committed (head 235634e6)

FC1 light run (one process at a time, nice 19, BLAS/OMP/MKL 1, no NERSC, no tracked writes) at
`235634e6c440963945e11a3ca0ef044f13c24753`, clean before and after; START 2026-12-17T20:11:53Z, END 20:20:15Z
(`run.txt`). `binding-2k/README.md` ("Still to come before the GO") asks for this re-run once the real config and
connect are committed: the committed-connect check then runs instead of skipping.

| suite | result |
|---|---|
| `test_connect_2k.py` | OK (skipped=1: `test_no_config_refuses`, "config-139.json is committed", by design); the committed `eav139_2k_prep_connect.sh` (2882e204) is the derivation of the order 3 connect at `b39bf579` |
| `test_binding_2k.py` | 30 OK |
| `docs/orchestration/test_check_login_pins.py` | 51 OK (the new ACTIVE-FILES entry; `check_login_pins.py`: LOGIN-PINS OK, 18 active) |
