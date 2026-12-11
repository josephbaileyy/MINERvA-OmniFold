# L06 replay: coverage of the 4 live packages
<!-- absence-ok: "not covered" / "no case reaches" rows describe which login gates this local replay exercises, not a claim that a result does not exist -->

**ADVISORY.** This is a local replay. The NERSC login's own gates remain the authority. A PASS here means only that
the committed bytes and the GO's arguments clear the gate on stubbed live state.

## Receipt

- Kit at `ef8fb328af97970a51e6fb1e081ab48bd3c2f57a` (clean tree). The 4 packages replayed at M =
  `ea6d4e4cb10621dc15f9686bd81f7b00bda19bb8` (origin/main at branch creation).
- Host: laptop, conda-forge bash 5.3 + GNU coreutils + gawk, a private temp base, nice 19, BLAS threads 1. The
  run took 13:49:07Z–14:00:00Z on 2026-12-11 (`receipts/meta.txt`).
- VM replication at the same kit head c9b2a6fd (ef8fb328's kit code plus docs): `receipts/vm-run2.txt` (toy 31 OK;
  refree 8/8, ll5d-pilot-part 11/11 MET; copy and verify REFUSED after a mid-run push) and `receipts/vm-run3.txt` (copy
  12/12, verify 12/12 MET, with a fetch before each). The host is bash 5.2.15, GNU Awk 5.2.1 (the VM's default since
  14:18:09Z) and GNU coreutils 9.1. Verdicts and coverage totals match the laptop's.
- `--refs-from advertised`, after `git fetch origin`: one `ls-remote` snapshot per package run, served to every case
  (`HEADS advertised=238 sha256=…` in each `receipts/<pkg>.txt`; refree's differs from the other three because main
  moved between the two runs).
- Toy tests: `Ran 31 tests … OK` (`receipts/toy.txt`).
- `--all-cases`: refree 8/8, ll5d-pilot-part 11/11, copy 12/12, verify 12/12 MET; `ALL-CASES PASS` for each
  (`receipts/<pkg>.txt`, which has every case's GATE, CALL and VERDICT lines). The per-case JSON reports are
  not committed: they name fixture files of the temporary world (`copy.out`, `.table.npz`), which the repo's
  receipt-artifact check reads as citations. They come back with `--json <dir>` from the same command.
- Tables: `receipts/coverage.txt` (all gates), `receipts/uncovered.txt` (C gates not COVERED).

Statuses:

- COVERED: a positive case passed the gate.
- COVERED-NEG: only a planted case reached it, and that case stopped at it as expected.
- DIAG-ONLY: passed only in a `skip-` case, i.e. behind a gate that is red at M.
- NOT-COVERED: no case reaches it.
- LIVE: an L gate, answered or terminal.

## Totals

| package | C COVERED | C COVERED-NEG | C DIAG-ONLY | S COVERED | S other | L LIVE |
|---|---|---|---|---|---|---|
| refree-leg-20261210 | 14 | 1 | 0 | 23 | 0 | 2 |
| ll5d-pilot-part-20261210 | 17 | 1 | 2 | 16 | 9 DIAG-ONLY | 4 |
| copy-20261209 | 15 | 1 | 0 | 28 | 0 | 0 |
| verify-arrays-20261211 | 15 | 0 | 0 | 47 | 4 COVERED-NEG | 0 |

## Committed-file (C) gates not covered by a positive local case

| package | gate | status | why |
|---|---|---|---|
| refree | L49 | COVERED-NEG | the wrong-mode branch: `plant-bad-mode` stops there |
| ll5d-pilot-part | L47 | COVERED-NEG | the wrong-mode branch: `plant-bad-mode` stops there |
| copy | L41 | COVERED-NEG | the wrong-mode branch: `plant-bad-mode` stops there |
| ll5d-pilot-part | L195 | DIAG-ONLY | copies the job script; reached only past the L172 known red |
| ll5d-pilot-part | L197 | DIAG-ONLY | the job script's sha256; reached only past the L172 known red |

Every other C gate in the 4 logins passes in a positive case. The other-mode argc gates (copy L38–L40) and verify's
usage gates (L87–L89) pass in their own modes' cases and are listed in each other case's `c_not_run_ok`.

## Other gates no local case clears

| package | gate | class | what it would take |
|---|---|---|---|
| refree | L148 | L | `FLUX_SCHEDULED=1`: at M, `FLUX_SUBMIT=0` and `FLUX_SMOKE=0` (login lines 35, 37) |
| ll5d-pilot-part | L191 | L | the same Flux branch: `FLUX_SCHEDULED=0` is fixed at line 50 |
| refree | L145 | L | the real preflight (`preflight-real` reaches it on an empty root: STOPPED-LIVE@L145) |
| ll5d-pilot-part | L185, L188, L193 | L | the S7 tape input, the real preflight and `pilot_refs.py` (`preflight-real`: STOPPED-LIVE@L188) |

verify's L310, L320 and L322 (S) are now COVERED-NEG: `plant-record-not-held` (FAIL@L310), `plant-sbatch-cluster-routed`
(FAIL@L320) and `plant-sbatch-not-an-id` (FAIL@L322).

## Observations

- **The LL5D known red is reproduced locally.** In ll5d-pilot-part at M, smoke and submit both FAIL@L172: the
  `check_input_roots` row for data-central. This is the STOP class of the 11:23Z re-smoke, found here with no NERSC
  contact. ens-build's fix is not on main at M. `skip-known-red-L172(-submit)` answer that call and run on to
  COMPLETE; they are diagnostic, not evidence.
- **BASH_ENV passes through every login.** With `BASH_ENV` planted, all 4 logins source it and it reaches every
  sbatch call (refree and ll5d-pilot-part 2 each, copy and verify 1 each), and so the job via `--export=ALL`. No
  login at M mentions `BASH_ENV`. L05 U1 asks whether NERSC sets it.
- **PYTHONPATH=/opt/nersc/pymon** (L05 K1) reaches no call listed in `env_must_not_reach` in any case.
- **The kit found a bug in itself on its first receipt run (5914636f + edits):** the report cut call arguments at 200
  characters, so `call_checks` could not see `run_pilot_part.py` and `s7_refs.py`, whose paths are longer. It is
  fixed in c8849550 and guarded by a toy test.
- **Three more kit faults, found by its own runs and fixed (each with a toy test that the old code fails):**
  - (1a28e1b3) an exit path's unanswered live call made AFTER the stop (verify's `cancel_all` squeue) turned an S
    refusal into STOPPED-LIVE. Each stub call now writes a mark into the trace, and only calls before the traced
    stop count;
  - (ef8fb328) git run from inside PYL cannot see the trace fd, so those marks failed closed on ll5d. A mark is now
    written only to an fd that is the trace file, and nested calls stay with their parent;
  - (ef8fb328) a push to main mid-run changed the advertised heads, and 21 later cases refused. Now there is one
    snapshot per run.
  None of them could turn a FAIL into a PASS: the first turned FAIL into STOPPED-LIVE, and the other two refused.

## ll5d-pilot-part after #2051 (M `e52c0a888c64bb3e2446d03701aeaddfe8a599f5`)

The spec was re-pinned to the #2051 login (`2f83c9fb`, kit `34361e02`), and the run is VM `l06-ll5d-2051-run2`,
`receipts/vm-ll5d-e52c0a88.txt`. Result: 9/9 MET, ALL-CASES PASS. smoke and submit are COMPLETE. The roots gate is
now L173 (`check_input_roots_p.py --ref-root "$PW/refs"`), and it PASSES where L172 stopped at ea6d4e4c.
`preflight-real` is STOPPED-LIVE@L189. Totals: C 19 COVERED + 1 COVERED-NEG (L48, wrong mode), S 25 COVERED, L 4
(L186 tape, L189 preflight, L194 `pilot_refs.py`, and L192 Flux, which is unreachable with `FLUX_SCHEDULED=0`). The job-script
gates (now L196/L198) are COVERED. Not modelled: the login's USED_PW list.

## copy after #2056 (PRE-MERGE: PR head `781a22a046c23d4bda647677c25fc0e835439105`)

#2056 rewrites copy_login.sh (`ba073892` -> `6b970879`): a Slurm-input env gate, `sbatch --hold`, a parsed
`scontrol` record (held, name, account, QOS xfer, TimeLimit, one node, no array, WorkDir = PW, Licenses `scratch:N`),
`scontrol release`, and a cancel by id and by this PW's workdir. The spec was re-pinned to that login. 37 gate classes
carry over by identical line text, and 17 new lines were classified by hand: N L80 and L86, C L145 and L232, and S
for the rest. Every `FAIL@L` and `c_not_run_ok` line was remapped the same way. The positive cases now also require
`--hold` on the sbatch call. There is one new plant, `plant-slurm-var` (`SBATCH_ACCOUNT` set, FAIL@L99).

Three kit changes were needed. Each has a test that is red on the kit before it (`2d9cbf3d`):
- the emulated record has no whitespace-only line (Slurm prints none, and the new parse refuses one);
- an xfer job's record is shaped as NERSC prints it: `Partition=cron`, `NumNodes=1`, the requested licence in lower
  case plus `u2:1,hpss:1`, and an `AdminComment` JSON on its own line. The sources are the copy job 63018083's submit
  `s.out` and the raw record quoted in copy-20261209's `test_nerscs_real_xfer_record_fields_pass`;
- a gate's span now runs back over lines that begin inside a multi-line quote, because xtrace reports such a command
  at its first line. Without this, copy L229 (the end of the `python -c` record parse that starts at L184) showed
  NOT-RUN although the record parsed. The same widening applies to refree L136, ll5d-part L177 and verify-arrays
  L82/L122/L153/L310. Each now starts at its command's first line, and no gate line moved.

Laptop receipt (conda-forge bash 5.3, gawk 5.4.2), `receipts/laptop-copy-781a22a0.txt`: 13/13 MET, ALL-CASES PASS.
list, copy and hpss are COMPLETE (held -> record parsed -> released -> SUBMITTED, tee_rc=0). Totals: C 17 COVERED + 1
COVERED-NEG (L92, a bad mode), S 34 COVERED, none uncovered. This is advisory and pre-merge: the binding run is at
#2056's merge M, on the VM.
VM regression at kit `cdbd7fb3` (`receipts/vm-regress-cdbd7fb3.txt`, vm_campaign l06-regress-cdbd7fb3, 605 s): toy
34/34 green, and all 4 specs ALL-CASES PASS, 42/42 MET. refree and ll5d-part ran at main `117e8dd4`, verify-arrays at
`ea6d4e4c` (its pinned login) and copy at `781a22a0`. The totals did not change, except that the wider spans moved two
verify-arrays S gates from COVERED-NEG to COVERED (S 47 + 4 NEG became 49 + 2 NEG).
Not modelled: the real xfer record's licence order and spacing beyond the quoted record, the cancel path's
`squeue -o '%i|%j|%T|%Z'` answer (no positive case reaches it), and a real hold or release.
Open: verify-arrays' login changed on main (`88190fc9` -> `4947dca3`, the second-reader mode, #2052/#2054). Its spec
still pins `88190fc9` (true at `ea6d4e4c`). It needs a re-pin before the kit can pre-fence the next verify launch.

## verify-arrays re-pinned to `4947dca3` (main `117e8dd4`)

This login changes one line from `88190fc9`: the `second_reader.py` pin in the SUMS block (#2054). `repin_spec.py`
carried all 68 gates; none moved, and only `login_digest` changed. The tool has 3 tests, and each of its 3 planted
mutants is killed. Applied to copy's old spec at #2056's head, it reproduces the hand re-pin above: it carries 37
gates and refuses the same 17 new lines. The local `second-reader` case is COMPLETE. The VM receipt (`receipts/vm-verify-117e8dd4.txt`, vm_campaign l06-verify-4947, kit
`57be47ce`) shows toy OK and 12/12 MET, ALL-CASES PASS. Totals are C 15, S 49 + 2 NEG, the same as at `cdbd7fb3`. LR's ll5d-rerun mode will change this login again: re-pin at its merge M with the same tool.

## #2056 merged (M edee0c28): binding all-cases for every spec

#2056 merged as `edee0c28745873af76a433ecb458b50cd41e8cc9`. `repin_spec.py` prints UNCHANGED for all four specs at that M (copy 6b970879, verify 4947dca3, refree, ll5d-part), so the pre-merge classes stand. The VM receipt (`receipts/vm-merge-edee0c28.txt`, vm_campaign l06-copy-merge-edee, kit `f5a3b3c5`, 608 s, rc 0) shows toy OK and every package at M: ALL-CASES PASS, 42/42 MET. Totals are copy C 17 + 1 NEG, S 34; ll5d C 19 + 1 NEG, L 4, S 25; refree C 14 + 1 NEG, L 2, S 23; verify C 15, S 49 + 2 NEG. No gate is uncovered. This is the binding L06 verdict for ibu-chi's HPSS launch at that M.

## ll5d-part after #2061 (PRE-MERGE: PR head c0e28e54, re-smoke 3)

#2061 changes the login's smoke line (work dir `...-resmoke3-20261211`, QOS regular, THIS 2.0, TL 01:00:00) and two pins (`make_pilot_part.py`, `tables/SHA256SUMS`); no gate line moves or changes. `repin_spec.py` carried all 49 gates with 0 moved, but the smoke and plant-sealed-exists cases still named the resmoke2 dir, `-q debug` and `-t 00:30:00`. With only the digest re-pinned, the all-cases run at c0e28e54 is red (smoke MISS got FAIL; plant-sealed-exists MISS got COMPLETE). After those values were updated it is 9/9 MET, ALL-CASES PASS (`receipts/laptop-ll5d-c0e28e54.txt`), totals unchanged: C 19 + 1 NEG, L 4, S 25.

Kit change: `repin_spec.py` now also refuses when a case value (call_checks, plants, env) names a word that the old login had and the new one lacks. Run on this spec as it stood before the change, it refuses on exactly those resmoke2/debug/00:30:00 values. The new Repin test fails with the check deleted (mutant on a copy: Repin 1 failure).

Binding: at #2061's merge M, repin_spec (expect UNCHANGED if the bytes match c0e28e54), then the VM all-cases, BEFORE cov2d fences re-smoke 3.

## verify-arrays after #2064 (PRE-MERGE: PR head 19bb05f8, the ll5d-rerun mode)

#2064 adds `--mode ll5d-rerun` (`bash -s <M'> ll5d-rerun rerun <PW name> <plan sha256>`); login_verify becomes fc7e9387. `repin_spec.py` carried 65 gate classes (all moved) and refused nine lines. They were classified by hand:

- L93 C, the three-mode usage gate (was L85).
- L102 C, the plan sha256 is 64 hex.
- L107 C, the class is rerun.
- L108 C, the PW name is ensemble-ll5d-rerun-<UTC>.
- L148 S, the mode-aware preflight parse (was L122).
- L179 S, the job rows under the mode's job names (was L153).

plant-bad-usage moves to L93 and plant-unended to L179. The arrays-a positives list L102/L107/L108 as not run; the new positive lists the second-reader and arrays-a lines (L95–97, L112, L113).

The new mode's paths have their own cases:

- `ll5d-rerun` (COMPLETE): submits ensvrfy_l5r with `ll5d-rerun <plan sha256>` in sbatch's argv and publishes `SUBMITTED ll5d-rerun=`.
- plant-l5r-bad-plan-sha (L102), plant-l5r-wrong-class (L107), plant-l5r-arraysa-pw (L108).
- plant-l5r-plan-mismatch (L148: the GO's plan sha is not the record's).
- plant-l5r-arrays-record (L148: an arrays-a record with a class field and no schema).
- plant-l5r-arrays-jobnames (L179: a repeat row named ensarra_rep_l5r).

Laptop at 19bb05f8: 19/19 MET, ALL-CASES PASS (`receipts/laptop-verify-19bb05f8.txt`). Totals C 18, S 49 + 2 NEG; none uncovered.

**Real-input gap (R9).** No ll5d rerun has run (plan.json's sets are all null), so the ll5d-rerun preflight record and sacct rows are SYNTHETIC. They are built in `run_ll5d_launch.base_record`'s shape plus the `plan_summary`/`pass_all` its preflight pass adds (run_ll5d_launch.py:812, :889 at the PR head), with rows in ll5d_login.sh's job names (its L236, L253–266). The plan sha is plan.json's digest at the head. When the first real rerun preflight.json is fetched, replace the fixture with the fetch OUT's bytes (`from_fetch`) and rerun.

Binding: at #2064's merge M, repin_spec (expect UNCHANGED if the bytes match 19bb05f8), then the VM all-cases.

## Read 9 (ens-build, 1121e7ab): how the kit closes B1, B3, M4, M5

- **B1, a replay over a tree that is not M's.**
  - The login and connect come from `git archive M`; the working tree is never read.
  - The URL the login clones is served from the heads GitHub advertises (`git ls-remote`); the replay refuses if
    an advertised head is not in the local objects.
  - M must be on a served head, or the replay REFUSES.
  - The login's own HEAD == M gate then runs as committed.
  - Bonus B2: by default the advertised refs, not stale tracking refs, are served, as one snapshot per run.
- **B3, argument-level checks of the preflight per mode.**
  - Every `PATH:<64 hex>` argument of every stub call, answered L calls included, is hashed at call time.
  - The specs' `call_checks` fix the count and the flag values of each preflight, tape and sbatch call per mode:
    `--roster`, `--refs`, `--wrapper`, `--producers`, `--sealed`, `--s1-npz`, `--dest`/`--work`, `-J`, `-q`, `-t`,
    `-A`, `-N`, `--licenses`.
  - Both GO modes run as cases.
- **M4, the replay running unintended commands or accepting a skipped check.**
  - The whole real script runs, with no extraction.
  - The env is `env -i` plus the committed stub, with a private HOME and TMPDIR.
  - Every path under `/pscratch/` and `/global/` is re-rooted into the private temp root (counted against the spec).
    The stubs come first on PATH: git, PYL, Slurm, iris, lfs and the tape tools are logged at every call, and a
    terminal or unanswered call exits 97.
  - `git status` of the repo must not change during the replay.
  - The stop is located from xtrace, and a printed STOP that was not traced FAILs. Only live calls made before the
    stop can make it STOPPED-LIVE (trace marks; marks that do not match the calls FAIL).
  - A positive case must run every C gate outside its `c_not_run_ok`.
  - The login digest is pinned: a commented-out gate changes it, and the spec REFUSES.
  - bash ≥ 4 and GNU awk are required.
- **M5, an empty replay region.** There are no regions. The whole login runs, and the spec's gate map must match
  the scan of the login at M exactly, so an added, removed or unclassified gate REFUSES.

## Binding runs at the #2061 and #2064 merges

- #2064 merged as `40ec3f413ad8e3c3a1e19d90813798f0c2d188fe`. repin_spec printed UNCHANGED for verify (fc7e9387, the same bytes as head 19bb05f8). The VM all-cases ran at the head (`receipts/vm-verify-19bb05f8.txt`) and at M (`receipts/vm-verify-40ec3f41.txt`, vm_campaign l06-verify-2064-merge, kit `b6691258`): 19/19 MET, ALL-CASES PASS, C 18, S 49 + 2 NEG.
- #2061 merged as `c9e8e3128911b8d52c5f27021c7e8cfbb9409792`. repin_spec printed UNCHANGED for ll5d-part (42e3b3f4, the same bytes as head 29875773), and also for verify, copy and refree. The VM all-cases ran at the head (`receipts/vm-ll5d-29875773.txt`) and at M (`receipts/vm-ll5d-c9e8e312.txt`, l06-ll5d-2061-merge, kit `b6691258`): 9/9 MET, ALL-CASES PASS, C 19 + 1 NEG, L 4, S 25.

## ll5d-launch (LL5D production submit, ll5d_login.sh): new spec, pull-forward before re-smoke 3

`specs/ll5d-launch.json` classifies all 73 scanned gates of ll5d_login.sh (login cf1fa204, unchanged from main 945e90f6 to f8e1f800). The split: 2 N, 23 C, 46 S and 2 L. The two L gates are the run_ll5d_launch.py preflight and the ll5d_refs.py tape fetch, both answered. The class table's regeneration (make_launch_tables.py at the two pinned commits, from the clone) runs for real, as a C gate.

The 23 cases:

- **Positives (COMPLETE):**
  - `debug` and `debug-new`: the debug smoke of each set, ensll5ddbg_<set> on QOS debug, 00:30:00.
  - `submit` (set rerun): first HELD; main `--array=0-3%2 --dependency=afterok:<first>`; repeat `--dependency=aftercorr:<main>`; each read back, then first released.
  - `plant-cov2d-ended`: ended cov2d rows do not refuse.
  - `plant-bash-env`: observation.
- **Negatives:**
  - arguments: mode L96, debug argc L92, submit argc L93, a receipt of the other set L95, set L99;
  - env: ENS_DRY_RUN L101, SBATCH_ARRAY_INX L103;
  - queue and cov2d: a queued ensll5d job L114, an unended cov2d job L118;
  - deploy: a bound blob L158;
  - preflight: refuses (STOPPED-LIVE@L177, no sbatch call); a PASS line with concurrency 0 L188;
  - resources: balance under twice this submit L199, scratch headroom L205;
  - array read-backs: main throttle 4 not 2 L234, repeat range 0-2 L231, first read back as an array L224;
  - sbatch: sbatch main printing a sentence L260.

Totals: C 21 + 1 NEG, L 2, S 47; none uncovered.

Kit change: the Slurm emulator now prints a pending array as NERSC printed arrays-a's: one record, `JobId=<id> ArrayJobId=<id> ArrayTaskId=<range>%<N> ArrayTaskThrottle=<N>` (arrays-a-run-20261211/submit-20261211T033146Z/s.out:45). Two things are not modelled: an array with no %N, and the per-element records Slurm prints once elements leave pending (the same OUT's :50). No other spec's login passes --array. A new SlurmEmulator test fails on the previous emulator.

**Not modelled, and SYNTHETIC:**

- plan.json's sets are all null on main, so no real preflight can PASS. The preflight's PASS line is synthetic, carrying run_ll5d_launch.py:892's keys (4 tasks, 01:30:00 / 00:30:00, concurrency 2, 18.0 node-h, 100 GiB). When the plan is filled, re-take these values from it and the real smoke receipt.
- The submit's debug receipt is a planted fixture file; only its sha is checked here.
- A one-task array (the login's `RANGE=0` branch) is not exercised: Slurm's ArrayTaskId for `0-0%1` has no real OUT.
- **cov2d window guard rev 13 (FAMILIES, R2 pair exclusions): out of the kit's reach.** It runs on NERSC outside ll5d_login.sh, and its code is under this lane's cov2d read ban. The kit models only the login's own cov2d gate: an unended `cov2d*` sacct row stops the login at L118.


VM receipt `receipts/vm-five-f8e1f800.txt` (vm_campaign l06-five-f8e1, kit `46754c00`, 1203 s, rc 0): all five specs at main f8e1f800, ALL-CASES PASS each, 72/72 MET; ll5d-launch 23/23 (C 21 + 1 NEG, L 2, S 47). The four older specs have the same totals as before the emulator change.
