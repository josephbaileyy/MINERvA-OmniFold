# T0 GPU re-bind of the job script (DIR-ORDER-T0-GPU-REBIND-20261215)

Owner: power-predicate. Adopted into step A by tier3-design.

What changed in `nd-unfolding/sbatch_fs4_t0.sh` (regenerated from the `SBATCH_T0` table in
`nd-unfolding/tests/fs4_t0_derived.py`; sha256 b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e):

- **QOS readback.** The smoke also accepts exactly `gpu_debug`. The full run is unchanged: its GO names the readback
  form, so a GO of `gpu_regular` accepts `gpu_regular`, and a GO of `regular` refuses it.
- **Lanes.** `P=${T0_LANES-8}` must be an integer from 1 to 8, or the job exits 2 before the queue is read. Unset
  gives 8. Empty-but-set refuses.
- **GPUs.** `--gres=none` on both srun lines, so the steps do not inherit the bind's GPUs.
- **env.log.** It records the effective P and `MemTotal`. The MemTotal test is a STOP test: it rejects the fallback,
  so on macOS (no /proc/meminfo) it fails.

## Reads and runs

There were two outside reads, run by tier3 (codex-school gpt-6.2-sol high via outside_read.sh). Their records are on
tier3's step-A branch. Every finding was fixed or ruled on by the director.

`mutation-targeted-bd859262.txt` is the targeted mutant run at bd859262adc91db275e4d8bc98864b7c86ac7fec (ops slot 1
GO, 2026-12-16). The unmutated suite passed 83 OK with none skipped. Result: 12/12 mutants killed.

## Login side (open)

`fs4-t0-fleet-20261214` is FROZEN in `docs/orchestration/login-pins.txt` until power-predicate's refill PR on
tier3's new STEP_A_M. That PR also carries the login-side GPU bind:

- the verbatim SB flags from login_arrays_a.sh:275;
- a `gpu_debug` / `gpu_regular` readback with `Account=m3246_g`;
- `T0_LANES` passed through `env -i`.

Until then, the job script's header (`--constraint=cpu`) governs any submit without overrides.
