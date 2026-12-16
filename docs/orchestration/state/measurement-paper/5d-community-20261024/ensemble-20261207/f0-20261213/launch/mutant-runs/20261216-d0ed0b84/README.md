# F0 step-4 mutant run at d0ed0b84 (2026-12-16, fleet): the read-4 run

- **Head:** d0ed0b841fbef5491a5a1aec46791d2988e53f80 (pushed; lane/eav139-f0-step4-20261215), tree clean before each runner and after the run.
- **Ops slot GO (2026-12-16, D17):** the VM dry ran first and was REFUSED. `vm-dry.txt`: "VM-CAMPAIGN REFUSED/UNREACHABLE (ssh rc 127; no verified marker)", rc 2; omni-fleet has no gcloud. Per the GO's DRY FAIL branch, the run went to FLEET slot 2, serial, one process at a time.
- **Run:** `chain.sh.txt` (chain pid 2841095). Each runner was `TMPDIR=/home/agent/.t-eav139 OMP/OPENBLAS/MKL_NUM_THREADS=1 timeout <cap> nice -n 19 ~/miniconda3/bin/python3 -I <runner>`, with mirrors only. `slot-log.txt` holds the START, END and census lines.
- **gates** (`../../gates/mutant-runs/20261216-d0ed0b84/gates-full-run.txt`): 03:40:59Z–04:04:53Z. BASELINE rc=0, **134/135**, survivor P1-pack-unbounded.
- **launch** (`launch-full-run.txt`): 04:04:53Z–07:58:07Z. BASELINE rc=0, skips=0, **88/90**, survivors S9-mode-name and U1-quota-nine-fields.
- **connect** (`connect-full-run.txt`): 07:58:07Z–08:27:32Z. BASELINE rc=0, skips=0, **53/54**, survivor F7-newline-walk.
- **The director's B1–B4 mutants are all KILLED:** P25–P29 (gates), V2, V3, N2–N4 and C1–C6 (login). So are every other new read-4 mutant: R8–R10, S8, F9 (login), U4–U7, K9 and K10 (gates), and F9, F10 and F20–F25 (fetch).

## Survivors and dispositions (fixed in the next commit; FC2 targeted rerun beside this one)

| mutant | why it survived | disposition |
|---|---|---|
| P1-pack-unbounded (gates: `1 <= k <= PACK_MAX[pool]` to `1 <= k`) | Read 3 added `k <= v["pack"]`, and the verdict's pack must equal PACK_MAX. So a pack above the bound is still refused, and the test's regex `pack 5` also matches that later message ("pack 5 is above the packed smoke's 4"). | Both checks stay. The test now pins the first gate's own message: `pack 5 is not 1..4 for cpu` and `pack 4 is not 1..2 for gpu`. |
| S9-mode-name (login: the per-mode name rule off) | Since read 4 the names come from the plan. No test fed a plan whose name and `-J` agree but name the other pool. | New test `test_a_plan_job_named_for_another_pool_stops_before_any_sbatch`: a cpu packsmoke plan named `eav139_f0k_gpu`, and a cpu submit plan named `eav139_f0p_gpu_NNN`. Each must STOP before any sbatch. |
| U1-quota-nine-fields (login: `NF == 9` off) | The ten-field fixture intended for U1 was never written to the test file; the edit that was meant to add it did not save it. | The fixture is added: a receipt-shaped row with a tenth field must STOP. |
| F7-newline-walk (fetch: walk's newline refusal off) | EQUIVALENT. Since read 4, every path given to `walk` is built from validated words: the mode's NRE job names, digit ids, members matching `[A-Za-z0-9_.-]+`, the pool, and fixed names. No member glob remains, so no path can hold a newline. The MANIFEST loop refuses newline names itself, and the test still asserts that. | Dropped from `mutants_f0_connect.py` with a comment (as gates C8 was). The check stays. Connect mutants: 53. |
