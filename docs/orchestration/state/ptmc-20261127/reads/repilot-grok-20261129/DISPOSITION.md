# PTMC re-pilot code: Grok's independent read and its disposition (2026-11-29)

**The read.**
- **Reader:** Grok 1.0.92 (`grok-version.txt`), model `grok-4.7`, reasoning high.
- **Settings:** `--sandbox read-only`, the write tools disallowed, web search off. stderr was empty, so the sandbox
  applied and there was no "sandbox could not be applied" warning.
- **Inputs:** it ran from a fresh directory holding only copied inputs (`inputs-sha256.txt`):
  - the git archive of `2d-unfolding/ptmc` at `3931658590f6fe744fea7d86c1a9c3c05d1dc9b3`, without `bound/`;
  - the diff from M `ace6e5552` to that head;
  - the design (`14f5cc38`), the pilot-diag README and fetch output, and the declaration.
- **The prompt** is `prompt.txt`, and the report is `grok-report.txt`, verbatim.

**Verdict:** `0 BLOCKER, 0 MAJOR, 2 MINOR, 2 NIT`.

| # | finding | disposition (the director's ruling, 2026-11-29) |
|---|---|---|
| 1 | MINOR: `sleep 1`'s status was ignored. The sleep is what makes `find -newer` strict at Lustre's one-second mtime | **Fixed** in `7f0ddcca`: `sleep 1 \|\| stop "the activation check's sleep"`. Harness: a `sleep` stub records the order (the check sleeps 1 s after its marker and before the activation), and a failed sleep STOPs before the claim. Mutants `RP_SLEEP_STATUS`, `RP_SLEEP_DELETED` |
| 2 | MINOR: no case with a symlinked `$HOME`, so a raw string compare instead of `readlink -f` would stay green. That compare would false-refuse NERSC's `/global/homes` → `/global/u2` layout. A deleted `sleep 1` would also survive on ext4's ns mtimes | **Fixed**: in both harnesses, `CONDA_CANON` makes the stub export the canonical prefix, and new cases run with `HOME` a symlink (remote pilot; sbatch pilot and replicas). Mutants `RP_READLINK_REMOTE`, `RP_READLINK_PILOT`, `RP_READLINK_REPS`. The sleep's role is covered by finding 1's order case |
| 3 | NIT: a mutant dropping `mv -T` survives, because the target's absence is a precondition | **Waived**, as defence in depth behind the precondition. This is an accepted equivalent-under-precondition and has no mutant |
| 4 | NIT: nothing recorded that the login check's activation runs in a subshell | **Fixed**: the harness's `sbatch` stub records `CONDA_PREFIX` at submit, and the submitted environment has none. Mutant `RP_SUBSHELL_PARENT` |

**Checked and sound, per the reader:**
- the activation pattern;
- the `readlink -f` logic;
- B1, kept;
- `activation_check`'s subshell and pruning;
- every `retool` precondition before the claim, and every stop after the claim leaving `done` absent;
- the charge arithmetic (144, 143, the STOP at 4500, 11.9467);
- setup, prestage and stage unchanged;
- the new mutants not equivalent.
