# L05: the NERSC login environment, from committed OUTs only

This is the director's pull-forward (2) of 2026-12-11. It is read-only: nothing here contacted NERSC. The cites are
committed files at origin/main `ea6d4e4cb10621dc15f9686bd81f7b00bda19bb8`. `E/` is
`docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/`.

The proposed stub is [`env-stub-nersc-login.json`](env-stub-nersc-login.json), which `replay_login.py` uses under
`env -i`. It sets only the KNOWN rows below. Every UNKNOWN row is left out of the env, so a gate that depends on one
of them is not exercised; the replay does not pretend to cover it.

## How the login shell is started

Every connect sends the login on stdin as `exec timeout -k 10 <s> nice -n 19 bash -s <args>`. One example is
`E/refree-leg-20261210/connect_refree.sh:52`. The command runs through the account's login shell over a
non-interactive ssh, so two things reach the login's `bash -s` before its first line:

- the remote startup files: bash sources `~/.bashrc` when sshd runs it;
- `$BASH_ENV`: a non-interactive bash sources it.

The kit shows what happens to `BASH_ENV` (case `plant-bash-env`, all 4 packages). The login shell sources it at
start, and no login removes it, so it reaches both `sbatch` calls. With Slurm's default `--export=ALL`, the job's
bash sources it as well, before the job script's first line, where the script cannot defend against it.

## KNOWN (a committed OUT shows it)

| # | What | Value | Evidence |
|---|---|---|---|
| K1 | `PYTHONPATH` at login | `/opt/nersc/pymon` | `E/arrays-a-run-20261211/debug-20261211T022918Z/s.out:1`; `E/arrays-a-run-20261211/submit-20261211T033146Z/s.out:1` (login04); `E/verify-arrays-run-20261211/verify-20261211T071433Z/s.out:1` (login38) |
| K2 | `PYTHONHOME`, `PYTHONSTARTUP`, `PYTHONUSERBASE`, `PYTHONINSPECT`, `PYTHONEXECUTABLE` | unset (login38, 07:14Z) | the login at M' `02e258e4` prints each one that is set (`login_verify.sh:86-87` at that commit); the OUT prints only PYTHONPATH |
| K3 | `SBATCH_*`, `SALLOC_*`, `SRUN_*`, `SLURM_JOB_ID/JOBID/CLUSTERS/CONF/CONF_SERVER`, `ENS_DRY_RUN` | unset (login38) | the same login STOPs on any of them (`:83-85` at `02e258e4`); the OUT ran on to `SUBMITTED` (`s.out:27`) |
| K4 | `GIT_*` | none (login38) | the same login prints a line per `GIT_*` before its clone (`:187` at `02e258e4`); the OUT has none |
| K5 | `iris` row format | `m3246_g  1337.8  90000.0  162522.7  180000.0` | `E/ll5d-pilot-part-run-20261211/smoke-20261211T044307Z/s.out:4` |
| K6 | `lfs quota -q -u josephrb /pscratch` format | the `/pscratch` row, then a `uid ... default block quota` line | same OUT `:7-8` |
| K7 | `scontrol show job` record | `QOS=gpu_<qos>`, `Partition=gpu_ss11`, `OverSubscribe=NO`, `TresPerNode=gres/gpu:4`, `NumNodes=1-1` | `E/arrays-a-run-20261211/submit-20261211T033146Z/s.out:48` |
| K8 | Several login nodes | login04, login16, login38 on 12-11 | the `host=` lines of the OUTs above |
| K9 | GNU userland | `sha256sum`, `stat -c`, `timeout`, and bash >= 4 (`${x,,}`, `compgen -e`) | `login_verify.sh` uses all of them and ran to `SUBMITTED` (K3's OUT) |
| K10 | PYL's python (compute jobs; the same env on login is assumed, not shown) | 3.11.14, conda-forge, `/global/homes/j/josephrb/.conda/envs/root_6_28` | `docs/orchestration/state/2d-closeout/stageF/methods/ibu1/receipts/inventory/D_N.jsonl` (`interpreter`); `E/arrays-a-run-20261211/fetch-20261211T051000Z/s.out` preflight `"python": "3.11.14"` |
| K11 | `awk` numeric output on the `lfs quota` line | integers printed exactly (GNU-awk-like): the quota gate passed | `E/ll5d-pilot-part-run-20261211/smoke-20261211T044307Z/s.out:7-10` (login16 ran on past the quota block); on the VM, mawk prints the same value as `2.53036e+09` and every positive case FAILs at the quota parse (VM run `l06-replay-run1`). The kit therefore REFUSES a non-GNU `awk` on `--tool-path`: GNU awk numeric formatting is a host-toolchain requirement. Since 14:18:09Z the VM's default awk is GNU Awk 5.2.1, and the 4 specs pass there (`receipts/vm-run2.txt`, `vm-run3.txt`) |

## UNKNOWN (one line in the next windowed login would settle it)

| # | What | Why it matters to a login gate | Kit behaviour today |
|---|---|---|---|
| U1 | `BASH_ENV` and `ENV` at login (an Lmod site often exports `BASH_ENV`) | It is sourced by the login's own bash and, via `--export=ALL`, by every job's bash | not set in the stub; `plant-bash-env` shows it would pass through every login |
| U2 | `PATH` order: which `git`, `python3`, `awk` and `sort` (awk numeric output is known: K11; its path and version are not) | The logins use bare `git`, `awk`, `sort`, `sha256sum` | the host's tools (VM: GNU Awk 5.2.1 since 2026-12-11 14:18:09Z, mawk before; laptop kit: conda-forge gawk) |
| U3 | Conda state at login: `CONDA_SHLVL`, `CONDA_PREFIX`, whether `~/.bashrc` runs `conda init` | It changes `PATH` and `python3`; the logins use an absolute PYL, so only bare tools are exposed | unset |
| U4 | Module state: `LOADEDMODULES`, `MODULEPATH`, `LMOD_*` | It changes `PATH` and `LD_LIBRARY_PATH` | unset |
| U5 | `LD_LIBRARY_PATH`, `LD_PRELOAD` (pymon may preload) | They reach every python the login starts (not cleared by `-I`) | unset; watched at every stub call |
| U6 | `~/.gitconfig` present, and its content | The copy and ll5d-part logins clone with the account's HOME, so user config applies (refree's `bgit` and verify's `GIT_CONFIG_GLOBAL=/dev/null` do not use it) | HOME is empty |
| U7 | bash, git and coreutils versions on the login nodes | Option and quoting behaviour | VM: bash 5.2.15, git 2.39.5 |
| U8 | `umask`, `TMPDIR`, `LANG`/`LC_ALL` | file modes of PW and VDIR; `sort` order in pins | the host's |
| U9 | Whether the env is the same on every login node (K8) | A gate that passed on login38 may not pass on login04 | one stub for all |

### The proposed dump (read-only; prints into the OUT; needs the window's GO like any login)

Placed first in the next windowed login (before any gate), it is one block that changes nothing:

```bash
echo "L05-ENV host=$(hostname) bash=$BASH_VERSION umask=$(umask) shlvl=$SHLVL"
env | grep -E '^(BASH_ENV|ENV|PATH|PYTHON[A-Z]*|LD_[A-Z_]*|CONDA_[A-Z_]*|LOADEDMODULES|MODULEPATH|LMOD_(VERSION|SYSTEM_NAME)|TMPDIR|LANG|LC_[A-Z]*|GIT_[A-Z_]*|SBATCH_[A-Z_]*|SLURM_[A-Z_]*|NERSC_HOST)=' | LC_ALL=C sort | sed 's/^/L05-ENV /'
for t in git python3 awk sort sha256sum stat timeout; do echo "L05-ENV which $t=$(command -v $t)"; done
echo "L05-ENV git=$(git --version) awk=$(awk --version 2>&1 | head -1) gitconfig=$([ -e ~/.gitconfig ] && echo present || echo absent)"
```

It prints names and values for an allowlist of variable families only, and never prints `~/.gitconfig`'s content.
Once it has run, each U row becomes a K row with an OUT cite, and the stub file gains exactly those values.
