# F0 launch mutants at d8b8705a (2026-12-14, fleet)

- Head d8b8705a0da62e093166461d124dd830694b4465, tree clean. Ops slot GO 2026-12-14T05:46Z.
- START 2026-12-14T05:46:51Z, END 2026-12-14T05:54:13Z.
- Run: `TMPDIR=/home/agent/.t-eav139 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 timeout 900 nice -n 19 python3 -I tests/mutants_f0_launch.py`.
  The interpreter was /usr/bin/python3 3.12.3.
- Output: `full-run.txt`, verbatim. BASELINE rc=0 OK; 28/32 killed; rc=1.

## Survivors and dispositions (fixed in the next commit; re-run receipt beside this one)

| mutant | why it survived | disposition |
|---|---|---|
| D3-sums-once (`-eq 1` to `-ge 1`) | Equivalent in behavior: a duplicate line makes TH two hashes joined by a newline, and the next regex gate STOPs. The old test appended to SHA256SUMS without re-binding it, so it stopped at "bound blobs differ" first. | The count line is folded into the regex gate, which has its own STOP. A new test binds a SHA256SUMS that names the table twice and asserts that STOP. The new mutant D3-fold-reverted is the pre-fold code without its count line, which is the director's condition; D4-once-gate-off is added too. |
| P2-pf-rc | No test paired a PASS line with a non-zero rc. | New test: the canned PASS lines with rc 3 STOP. |
| S7-sbatch-gate | The smoke lines come from the bound f0_gates.py and are always valid, so no test fed a line the gate refuses. | Test hook T_SMOKE_SED applies sed to the REAL smoke output. The new test turns the gpu line's account into m3246, which must STOP before any sbatch. |
| S8-name-gate | Same cause as S7. | New test: the cpu line carries the gpu name. It passes f0_gates sbatch, which does not read -J, and it passes NAME_RE, but the pool rule must STOP it before any sbatch. |
