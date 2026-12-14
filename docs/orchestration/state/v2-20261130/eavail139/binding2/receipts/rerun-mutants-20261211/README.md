# MINOS_0 rerun mutants (2026-12-11), hub VM via vm_campaign.sh

These are the mutants the rerun package adds or re-anchors, run on the hub VM (omnifold-hub, venv-parity, nice 19,
BLAS=1) under the >30-minute rule. Each run's own worktree was detached at a pushed sha.

| run | sha | start - end (UTC) | harness sha256 | set | verdict |
|---|---|---|---|---|---|
| eav139-rr0-mut9 | 3610fa5fd54ab616adf647caf03e41424d32c2f8 | 13:02:56Z - 14:16:33Z (4417 s) | 371865fe… | lstat 10, make 5, fill 20 | 34 killed, 1 INVALID (below) |
| eav139-rr0-mut10 | 5d85359b2a9db3c07b6b750cf6afbe6c8595dbab | 13:23:02Z - 13:31:47Z (525 s) | dfbaa609… | fill 2 | 2 killed |
| local (laptop, temp copy) | 5d85359b2a9db3c07b6b750cf6afbe6c8595dbab | 14:19:43Z - 14:25:47Z | dfbaa609… | fill 1 | 1 killed |

The local run used the same subset runner (`../release-mutants-20261211/subset.py.txt`) with miniconda python
3.12.2, nice 19, BLAS=1, under a 6-minute run while the VM was held for ops' awk switch.

Each harness sha256 equals that of `mutants_eavail139_b2.py` at its run's sha. In every run the controls (the
unmutated suites) passed: lstat 14 tests, fill 121 tests, `not_ok` empty. Every run ended with a clean tree
(`tree: []`).

- `RR_CAP_NOT_RAISED` scored INVALID in mut9 (a SystemExit ERROR in the cap test's positive assertion), which was
  read rr0-8's MINOR. It was fixed at 5d85359b; mut10 re-ran it at that head: **killed**, alongside the new
  `RR_NO_OVERRUN_ROOM`: **killed**.
- From 3610fa5f to 5d85359b, code changed only in fill_connect_b2.py's cap gate (`rerun_cap_gate`, RERUN_CAP_S
  9900, RERUN_OVERRUN_S 120, the cap message) and in three TestRerun tests:
  - the constants test, named by RR_CAP_NOT_RAISED;
  - the spent-cap test, named by RR_NO_OVERRUN_ROOM;
  - the boundary test, named by RR_RELEASE_JOB_NOT_CHARGED.
  All three mutants were re-run at 5d85359b and are **killed**: the first two in mut10, the third locally
  (`rr0-fill-local.json`, `local-out.txt`). No other mutant names a changed test or anchors in the changed
  lines.
- **Result: all 36 rerun mutants are KILLED** at the head their run tested: 34 new (lstat 10, make 5, fill 19) and
  the 2 re-anchored (A1_FILL_S8_NOT_PINNED, RL_S8_DEMANDED). There are no EXPECTED survivors.
- Superseded runs, NOT evidence:
  - mut3 (0e3293c6), mut5 (199534a3), mut6 (257fd85b) and mut7 (e1e99997) ran earlier heads. Their INVALIDs were
    test ERRORs, each fixed in the commit after them: LS_BAD_BEFORE_ACCEPTED (mut5), RRM_* (mut6, mut7).
  - mut8 (2a9b71b5) was killed at ops-director's request (2026-12-11) to free the VM for the awk switch.

Files: `rr0-{lstat,make,fill}.json` (mut9), `rr0-fill-cap.json` (mut10), `mut{9,10}-out.txt`,
`mut{9,10}-cmd.sh.txt` (the campaign commands) and `mut{9,10}-rc.txt`, each copied verbatim from
/home/agent/campaigns/eav139-rr0-mut{9,10}/.
