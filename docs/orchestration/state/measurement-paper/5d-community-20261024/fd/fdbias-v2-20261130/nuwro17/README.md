# FDBIAS V3-early: NuWro 17.01 runnability, step N1 (2026-11-30; for the director's review; NOT RUN)

**By** limitation-resolver. The director's ruling (2026-11-30, DECISION-20261130c): V3-early (non-gating) is G18_02b plus
NuWro 17.01, after a small runnability test of 17.01's SLF6/e10 build on Perlmutter. If it will not run, V3-early is
G18_02b alone, labelled weaker. N1 is the dependency probe; N2 (a 100-event run) comes only if N1 shows everything
resolves.

**The director's change:** no `ldd` on the untrusted binary, because ldd can execute it through its ELF interpreter.
N1 uses `file` and `readelf -d` only, and resolves the NEEDED libraries by name itself.

| file | sha256 | what it does |
|---|---|---|
| `n1-remote.sh` | `99545739…` | fed to `bash -s` on one login node; see below |
| `connect-n1.sh` | `37b050bf…` | the bound `../probe-c/connect-cfg2.sh` (`9a430c7f`) with only its target, BOUND and labels changed |
| `harness-n1.sh` | (receipt) | the local harness; nothing contacted |

## What `n1-remote.sh` does, in order

1. Refuses (rc 9) if `/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130/` is already present; otherwise creates it. **That
   namespace is the only place it writes.**
2. Fetches `https://scisoft.fnal.gov/scisoft/packages/nuwro/v17_01/nuwro-17.01-slf6-x86_64-e10-prof.tar.bz2`
   (`--proto =https`, cap 1.5 GB) into `dl/`. It refuses (rc 4) unless its sha256 is probe-c run 1's `9e566115…`; the
   pin was copied by command from `../probe-c/out-nuwro-20261130/v17_01/tarball.sha256`.
3. Lists its members, refuses any absolute or `..` path, and untars it into `products/`, a private UPS products
   directory (no owner or permission bits kept).
4. Prints `nuwro/v17_01/ups/nuwro.table`, and for each `setupRequired`/`setupOptional` product and version reports
   FOUND (with its flavour directories) or MISSING under `/cvmfs/larsoft.opensciencegrid.org/products`.
5. Runs `file` and `readelf -d` on `nuwro/v17_01/Linux64bit+2.6-2.12-e10-prof/bin/nuwro`, printing NEEDED and
   RPATH/RUNPATH. **The binary is never executed, and ldd is not used.**
6. Looks up each NEEDED library by name in four places, reporting FOUND with its path or MISSING, then a count:
   - the product's own lib and bin directories;
   - each FOUND dependency's flavour `lib/` directories;
   - `/lib64`;
   - `/usr/lib64`.

- Every external call is bounded by `timeout` and `head`. Nothing is submitted.
- `FDBIAS_N1_TEST_NS` overrides the namespace for the local harness only. ssh passes no environment, so it cannot
  apply on the cluster.

## Harness (`receipts/harness-n1.txt`; nothing contacted)

| case | result |
|---|---|
| C1–C3 connect: wrong GO; output exists; a changed remote copy against BOUND | REFUSED rc 3; ssh not called |
| C4 connect, good | rc 0; ssh argv `-o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov bash -s`; stdin byte-equal to `n1-remote.sh` |
| R1 remote, the namespace exists | STOP rc 9 before anything else |
| R2 remote, the real pin against a fake tarball | STOP rc 4 "not probe-c run 1's tarball"; nothing extracted |
| R3 remote, a test copy pinned to a good fake tarball | table printed; both dependencies MISSING (no CVMFS on the Mac); NEEDED: one FOUND in the product's lib, one MISSING; count line printed; **the fake binary, which writes a marker if executed, was not executed** |
| R4 remote, a test copy pinned to a tarball with a `nuwro/../../evil.txt` member | STOP rc 4; nothing extracted, and no evil.txt anywhere |

No file was written outside the test namespaces. All 3 curl calls carried `--proto =https` and the cap.

## Cost and fences

About 0 node-h: one login-node session. The tarball download is 30.4 MB. It writes only the new pscratch namespace and
reads /cvmfs. It needs cov2d's ack (guard rev 4) and the director's GO. Nothing reads or writes a protected path.

## N1b: a flavour-correct, read-only re-resolution (the director's GO and conditions of 2026-11-30; NOT RUN)

N1's resolver matched libraries by name in the first directory holding them, and Darwin flavours sorted first
(`RECEIPT-N1-20261130.md`). N1b redoes the resolution under the director's seven conditions.

| file | what it does |
|---|---|
| `n1b-remote.sh` | Fed to `bash -s` on one login node. It reads N1's namespace and /cvmfs, downloads nothing and **writes nothing anywhere**; it never executes the binary or any library, and never uses ldd. Steps: refuse (rc 9) unless the namespace and the binary exist; report the binary's RPATH/RUNPATH and flag out-of-chain entries without following them; resolve each NEEDED name only in the e10:prof chain's Linux directories (listed below); `file -L` each hit, which must say ELF 64-bit LSB and x86-64; take the transitive closure through every root, pythia and gcc hit; print the verdict. |
| `connect-n1b.sh` | `connect-n1.sh` with only its target, BOUND and labels changed. |
| `harness-n1b.sh` | The local harness (`receipts/harness-n1b.txt`). |

**The chain,** first hit wins. Debug and Darwin flavours never count, so a name found only there is MISSING.
1. root v6_06_08: `Linux64bit+3.10-2.17-e10-nu-prof/lib`, then `Linux64bit+2.6-2.12-e10-nu-prof/lib`.
2. pythia v6_4_28e: `Linux64bit+3.10-2.17-gcc493a-prof/lib`, then `Linux64bit+2.6-2.12-gcc493a-prof/lib`.
3. gcc v4_9_3a: `Linux64bit+3.10-2.17/lib64` and `/lib`, then `Linux64bit+2.6-2.12/lib64` and `/lib`.
4. The product's own lib, then `/lib64`, then `/usr/lib64`.

**The verdict:** PASS only if the closure is non-empty and every name resolves to an ELF 64-bit x86-64 file in that
chain. Anything else is FAIL, with the list.

**Harness** (nothing contacted):

| case | result |
|---|---|
| C1–C3 connect: wrong GO; output exists; a changed remote copy against BOUND | REFUSED rc 3; ssh not called |
| C4 connect, good | stdin byte-equal to `n1b-remote.sh` |
| T1 good chain (libCore → libstdc++ → libgcc_s) | 6 names FOUND; **VERDICT PASS**; RPATH `/nonexistent/lib` reported OUT-OF-CHAIN and not followed |
| T2 Darwin-first trap (libCore only in the Darwin flavour) | libCore MISSING; **VERDICT FAIL** |
| T3 debug-only trap (libCore only in Linux e10-nu-debug) | libCore MISSING; **VERDICT FAIL** |
| T4 empty NEEDED | closure 0; **VERDICT FAIL (empty)** |
| T5 transitive missing (libCore needs libZ) | libZ MISSING; **VERDICT FAIL** |
| T6 non-ELF hit (Mach-O) | NON-ELF; **VERDICT FAIL** |
| T7 wrong arch (aarch64) | WRONG-ARCH; **VERDICT FAIL** |
| T8 namespace absent | STOP rc 9 |

The fake binary, which writes a marker if executed, was never executed, and the script wrote no files into the test
trees.

## N1c: N1b with the build's compat shim (the director's GO and conditions of 2026-12-01; NOT RUN)

N1b failed on two names only, `libssl.so.10` and `libcrypto.so.10`. These are two of the four libraries the build's own
setup links from the MINERvA SL6 container into `$HOME/.genie_compatlibs` (`3d-unfolding/genie/README.md:20-22`,
`setup_genie.sh:49-57`; NuWro 21.09 ran with it, `README.md:116-120`). cov2d confirmed on 2026-12-01 that reading that
one directory overlaps nothing it protects.

| file | what it does |
|---|---|
| `n1c-remote.sh` | N1b's script, read-only (no download, no write, nothing executed, no ldd), with the changes below |
| `connect-n1c.sh` | `connect-n1b.sh` with only its target, BOUND and labels changed |
| `harness-n1c.sh` | the local harness (`receipts/harness-n1c.txt`) |

**Changes from N1b** (the director's conditions):
1. **The shim directory comes first in the chain,** where the build puts it: `setup_nuwro.sh:38` and `setup_genie.sh:64`
   do `export LD_LIBRARY_PATH="${GENIE_COMPAT}:${LD_LIBRARY_PATH}"`, ahead of the UPS products.
2. **A whitelist:** only the README's four libraries may resolve from the shim, as the file names `setup_genie.sh:51-53`
   links: `libpcreposix.so.0[.0.0.0]`, `libpcre.so.0[.0.0.1]`, `libssl.so.10`, `libcrypto.so.10`. Any other name that
   resolves there is OUT-OF-POLICY, a FAIL. `setup_nuwro.sh:33-34` also links `libxxhash.so.0` into that directory;
   it is not on the README's list, so it would be OUT-OF-POLICY if the closure needed it from there.
3. **Parents:** every closure name prints the library that NEEDs it.
4. **For each shim hit:** its symlink target (one readlink), `file -L`, sha256 and readelf NEEDED, which joins the
   transitive closure.
5. **After the run, locally,** from committed outputs:
   - the shim shas are compared with the build's record, `3d-unfolding/genie/pg_pins.json`
     (`compat_libs.libs.libssl.so.10.sha256`, `…libcrypto.so.10.sha256`);
   - the rest of the closure is diffed against N1b's resolutions.

**Harness** (nothing contacted):

| case | result |
|---|---|
| C1–C3 connect: wrong GO; output exists; a changed remote copy against BOUND | REFUSED rc 3; ssh not called |
| C4 connect, good | stdin byte-equal to `n1c-remote.sh` |
| T1 shim present | libssl and libcrypto FOUND via the shim, with parent libCore and their sha and NEEDED printed; **VERDICT PASS** |
| T2 shim directory absent | both MISSING; **VERDICT FAIL** |
| T3 `libxxhash.so.0` resolving from the shim | **OUT-OF-POLICY**; **VERDICT FAIL** |
| T4 a shim library that NEEDs a missing library | MISSING one level down; **VERDICT FAIL** |
| T5 a non-ELF shim target | NON-ELF; **VERDICT FAIL** |
| T6 Darwin-first trap (from N1b) | MISSING; **VERDICT FAIL** |
| T7 empty NEEDED | **VERDICT FAIL (empty)** |
| T8 namespace absent | STOP rc 9 |

The fake binary was never executed, and the script wrote no files.

## N2: the first execution of the 17.01 binary (a runnability test, debug QOS) — package `n2/`; RAN 2026-12-01: OTHER-FAIL (see RECEIPT-N2-N2B-20261201.md)

**What it is:** one Slurm job, `fdbias_n2` (1 CPU node, debug QOS, 30 min wall, `--no-requeue`, `--export=NONE`). It
generates 100 events with seed 1 on C12 from the MINERvA ME FHC numu flux, after the build's 50,000 flux-driven test
events (`n2/n2-job.sh`). It tests runnability only: no N2 output enters V3-early's comparison. The setup follows
`3d-unfolding/genie/setup_nuwro.sh` (lines 18-21, 31 and 36-38), with v17_01's flavour and qualifier
(`-H Linux64bit+2.6-2.12 … -q e10:prof`). Lines 32-34 write into `$HOME` and are omitted. The shim is read and never
written. UPS's scripts are sourced with nounset off, with their stderr kept in `run/ups.err`. Errexit is cleared after them, and
the traps are reinstalled.

**The home** (README gotcha ii, `setup_nuwro.sh:43-46`): the binary is **copied** into `run/home/bin/` and its sha256
is checked against UPS's. `run/home/data` is a symlink to 17.01's `nuwro/data`, which is listed in
`probe-c/out-nuwro-20261130/v17_01/members.txt`. `event1.so` and `event1dict_rdict.pcm` are symlinked beside the
copy. So `<bin>/../data` resolves to the data dir whether NuWro reads argv[0] or `/proc/self/exe`. (The 21.09 build
used a symlinked binary, invoked from another cwd.)

**Declared outcomes** (each is written to `run/outcome.txt` and is the job's exit code; the director rules the next step):

| outcome | exit | condition | next |
|---|---|---|---|
| PASS | 0 | nuwro rc 0 and 100 entries in `treeout` (segmentation text in the log, if any, is noted in `rc.txt`) | the V3-early config design |
| PREFLIGHT-FAIL | 3 | the in-job pre-flight fails (below); the binary does not run | the director rules |
| PROF-SEGFAULT | 4 | rc 139; or rc ≠ 0 with `segmentation violation\|fault` in the log (ROOT's handler prints it, then exits 1 or hangs until the timeout) | N3, an e10:debug probe |
| TIMEOUT | 5 | rc 124 (`timeout -k 30 1440`: 1470 s of the 1800 s wall), or 137 after ≥ 1440 s, with no segmentation text | reported; no retry |
| OTHER-FAIL | 6 | anything else: a gate (tarball pin, flux pin, shim present, data dir, binary copy), UPS failure, an unreadable `nuwro.log`, a signal (TERM/INT), or any exit before an outcome is declared (the EXIT trap writes it and exits 6) | STOP; reported verbatim |

A second start of the job (`run/started` exists) exits 6, appends a line to `run/refused.txt`, and leaves the first
run's `outcome.txt` as it was. The fetch also refuses unless exactly one `fdbias_n2` job exists.

**Pre-flight** (on the copy, against the `LD_LIBRARY_PATH` UPS produced, then `/lib64` and `/usr/lib64`). It fails
closed on any of:
- an empty or relative `LD_LIBRARY_PATH` entry (`ld.so` reads an empty one as the cwd; the shim is prepended only
  when UPS's path is non-empty, so no trailing `:`);
- a Darwin or debug flavour directory;
- a readelf failure on any closure object;
- a MISSING name;
- a shim hit that is off the README whitelist, has no pin, or does not match its pin. The pins are copied by
  `make_n2.py` from `3d-unfolding/genie/pg_pins.json` at the same ref: libssl `09014658…`, libcrypto `e2d490bd…`, the
  shas N1c measured;
- a non-ELF or non-x86-64 file;
- an RPATH/RUNPATH entry that is neither absolute nor `$ORIGIN`, or an empty field (the cwd to `ld.so`);
- any closure name that also exists, as a different file, in an RPATH/RUNPATH directory of any closure object (a
  conservative shadow test).

`ld.so.cache` is not consulted, so a name only the cache would supply counts as MISSING (it fails closed). N1c found no
RPATH or RUNPATH on the binary.

**Pins** (filled by `n2/make_n2.py <ref>`, never typed; `n2/receipts/make-n2.txt` at #1574's merge commit d1174366):
- TB_PIN comes from `probe-c/out-nuwro-20261130/v17_01/tarball.sha256`;
- FLUX_PIN comes from the EAVAIL139 inventory (`inventory.jsonl`) row for `3d-unfolding/genie/flux_mefhc_numu_nuwro.root`;
- SHIM_PINS comes from `pg_pins.json`;
- JOB_PIN is the filled job script's sha256.

**Connects** (each takes its own cov2d ack and the director's GO):
1. `connect-n2-submit.sh <GO sha> <new dir>` sends `submit-remote.sh`. That script:
   - checks the embedded job script against JOB_PIN **before** making `run/`;
   - gates on: N1's namespace present; `run/` absent; squeue succeeds and shows no `fdbias_` job; sacct succeeds and
     returns at least one row of any name since 2026-11-30 (the liveness check); every `fdbias_` row is well-formed;
     the cap, compared exactly in node-seconds (`fdbias_` node-s charged since 2026-11-30, plus 1800, must be ≤ 2160,
     i.e. 0.6 node-h);
   - then makes `run/`, writes the job script, checks it against JOB_PIN again and runs sbatch.
   - If sbatch fails, `run/` remains and the director rules.
2. `connect-n2-fetch.sh <GO sha> <new dir>` sends `fetch-remote.sh`, which is read-only. It needs exactly one
   `fdbias_n2` job, in a terminal state. It prints the fixed `run/` files with their sha256s (`preflight.txt` carries
   the shim shas), the Slurm out tail and the symlinks.

**Fence (T11):** `n2/fence-check-n2.sh <ref>` tests the 12 NERSC paths (the shim under its `/global/homes`, `u1` and
`u2` spellings) against the union of `cov2d_protected_paths` from all 12 READY configs (36 entries), for equal, under or
above. It also greps the 212 atime-named files (cov2d's 131 are a subset) for 6 path fragments. Any `git show` or JSON
failure STOPs it.
- At main 436baaa0: 0 hits (`n2/receipts/fence-n2.txt`).
- Negative controls (`n2/receipts/fence-n2-negative.txt`): two protected paths plus the fragment bank_detector gave
  106 hits and rc 1; a failing config reader gave STOP and rc 2; a bad ref gave STOP and rc 2.

**Job family `fdbias_n2`** was raised with the fence holders before any ack (2026-12-01). Each fence they hold matches
named families only, so none refuses or counts `fdbias_n2`, and none of them reads the N2 paths:
- cov2d: `cov2d_condb_guard.sh` (FAMILIES; rev 5 `9989b902…`) and `cov2d_fence.sh` (`^(cov2d|t2a)`); no entry needed;
- ibu-chi: the PTMC fence (`^(cov2d|t2a)`, `^ptmc_`); EAVAIL139 Part 2 will be `eav139_`;
- tier3-design: IBUCOV-F (`ibucov_f_jobs.py:26` FENCED, plus its own `ibucovf_` log) and `center2d_fetch.sh:29`;
- tune-generator: PG reads no job names, and it pins the shim by sha256, not by atime.

**Harness** (`n2/harness-n2.sh`, nothing contacted). Every case states its expected result, and the harness exits
non-zero on any mismatch. At the current package: **194 checks, 0 fails** (`n2/receipts/harness-n2.txt`). The cases:
- connects: wrong GO; output dir exists; a changed remote copy against BOUND. Each refuses with rc 3 and ssh is not
  called. The good case's stdin is byte-equal to the remote script;
- submit S1–S11: namespace absent; `run/` exists; an `fdbias_` job pending; the cap, and its exact edge (361 node-s); good; the 0.6 boundary; squeue
  fails; sacct fails; sacct answers nothing; a malformed row; sbatch fails; the embedded job not its pin;
- job J1–J22: every outcome, plus the UPS errexit, nounset, empty-LD, empty-entry and Darwin cases, and each
  pre-flight rule above;
- fetch F1–F5: not terminal; two jobs; no job; sacct fails; good, with 0 files written.

No job case created a path outside `run/`. **Mutants** (`n2/mutants-n2.sh`, `n2/receipts/mutants-n2.txt`): 20 one-line
mutants of the gates, each applied to a copy. All 20 are KILLED, each by its own case, not only by the pin or BOUND
cross-checks.

What the harness cannot show locally: the real `timeout -k` killing a hung process; ROOT's real entry count (the root
stub reads a count the stand-in writes); and the real `ld.so` search (what is tested is the pre-flight's model of it).

**Review:** two Grok reads (grok 1.0.92, `-m grok-4.7 --reasoning-effort high`, `--sandbox read-only`, each run from a
directory of copied inputs; no sandbox warning on stderr). Prompts and reports are in `n2/receipts/grok-read-{1,2}/`.
- **Read 1** (the first draft): READY AFTER FIXES. Its three blockers were nounset around UPS, RPATH/RUNPATH and empty
  `LD_LIBRARY_PATH` entries, and the cap's fail-open sacct parse. All are fixed as described above.
- **Read 2** (commit f71d3433a, confirming): **READY**. It confirmed the read-1 fixes and raised one MAJOR (the EXIT
  trap left exit status 1) and seven MINORs. Fixed since: the trap exits 6, and both traps are reinstalled after UPS;
  an empty RPATH field is refused; an unreadable log is OTHER-FAIL; the cap is exact in node-seconds; the timeout is
  1440 s, leaving margin under the wall.
- **Accepted as documented:**
  - the data and dictionary symlinks point into N1's own `products/` tree (NuWro reads its data);
  - a nuwro that itself exits 124 reads as TIMEOUT;
  - a SIGKILL from the Slurm wall runs no trap (the 1470 s bound leaves 330 s for setup and pre-flight);
  - ROOT may create files under `/tmp`.

## N2-diag and N2b (2026-12-01; the director's rulings) — RAN: N2b PREFLIGHT-FAIL (RECEIPT-N2-N2B-20261201.md)

**N2-diag** (`n2/n2diag-remote.sh`, read-only; harness `n2/harness-n2diag.sh`, 47 checks, 0 fails). It listed the
private products and printed the version file, the table, any `.upsfiles` and CVMFS's dbconfig. It also ran UPS's own
`ups list -aK+ nuwro` against the private db, the private db plus CVMFS, and CVMFS alone: the real-resolver probe of
the director's reuse rule. **Found:** no `.upsfiles`, so the version file's relative `PROD_DIR` had no
`PROD_DIR_PREFIX`. ups printed ERROR with rc 0.

**N2b** (generated by `n2/make_n2b.py` from N2's reviewed bytes by counted replacements, every pin by command):
- `submit-remote-n2b.sh` copies CVMFS's `.upsfiles/dbconfig` into `$NS/products/.upsfiles/`. The copy is pinned at
  `accaf71b…` (the PG lane's pin too, `pg_pins.json`), noclobber, mode exactly 444. An existing `.upsfiles` is accepted
  only if it is a plain directory holding exactly that file. A symlinked `$NS` or `$NS/products` is refused.
- Then the resolver gate runs `ups list -aK+ nuwro -z $NS/products` with the diag's binary. It requires exactly one
  line starting `"nuwro" "v17_01" "Linux64bit+2.6-2.12" "e10:prof"` and no line containing ERROR. ups's rc is never
  trusted. Otherwise the outcome is **RESOLVER-REFUSED** (exit 7; the listing is printed verbatim; nothing is
  submitted).
- The job is `n2-job.sh` with three changes: `fdbias_n2b`, `RUN=$NS/run-n2b` and the header. The cap counts every
  `fdbias_` job.
- Harness `n2/harness-n2b.sh`: 277 checks, 0 fails. Its stub ups output, its fake dbconfig and N2's `ups.err` are
  derived by command from the committed diag and N2 outputs. G1 checks that the generator reproduces all five files.
- Mutants `n2/mutants-n2b.sh`: 39 of 39, each killed by its own target case.
- Fence `n2/fence-check-n2b.sh`: CLEAR, 17 paths.
- Grok read `n2/receipts/grok-read-n2b-1/`: READY, with 5 MINOR. Three are fixed; two are accepted residuals, written
  in the template header (a symlink race on the owner's scratch, and a half-failed copy needing manual removal).

**Result:** the resolver gate passed, and in the job `setup` returned 0. The pre-flight, run against the path UPS
produced (the 2.6-2.12 flavour only), found `libpcre.so.0` from the shim with no pin and `liblzma.so.0` missing, both
NEEDed by the SL6 `libCore.so`. **PREFLIGHT-FAIL**; the binary did not run. N1c's PASS had used a modelled chain with
the 3.10-2.17 dirs first (see the correction in RECEIPT-N1C-20261201.md).

**Next (the director's ruling):** N2c is the last attempt, after a read-only N2c-diag. Route (a), with no `$HOME`
write: pin `libpcre.so.0` from the N2b record, and append the SL6 container's lib dir for `liblzma.so.0`, pinned and
whitelisted for exactly those two names. Route (b), the SL7 chain, only if (a) cannot resolve. If N2c fails, V3-early
proceeds with G18_02b alone, labelled weaker, and NuWro 17.01 is recorded as "not shown runnable on Perlmutter within
the cap".

## N2c-diag and N2c (2026-12-01; the last attempt under the director's cap) — RAN: OTHER-FAIL at the run card (RECEIPT-N2C-20261201.md)

**N2c-diag** (`n2/n2cdiag-remote.sh`, read-only; harness `n2/harness-n2cdiag.sh`, 37 checks, 0 fails). It found
`liblzma.so.0` only in the SL6 container's `usr/lib64` (sha256 `5add1705…`) and `libpcre.so.0` already in the shim
(`0cb6c08a…`). 25 of the 54 closure names are also in the container's lib dirs, so a whole container dir on the path
would shadow system libraries.

**N2c** (generated by `n2/make_n2c.py` from N2b's reviewed bytes; harness `n2/harness-n2c.sh` 322/0; mutants
`n2/mutants-n2c.sh` 44/44; fence CLEAR; Grok `n2/receipts/grok-read-n2c-1/` READY):
- `libpcre.so.0` is pinned in `SHIM_PINS`.
- `$RUN/compat/` holds exactly one symlink, `liblzma.so.0`, its target pinned, appended last; the pre-flight accepts
  only that name from it, at its pin.

**Result:** job 62377628, `FAILED|6:0`, 41 s. Every gate passed and `PREFLIGHT PASS (54 names)`. The binary loaded,
ROOT 6.06's cling started, and NuWro exited rc 14 at `params.txt:6: unknown parameter "beam_inputroot"`: N2's run card
had copied a 21.09 key. **The director's label:** "NuWro 17.01 (e10:prof, UPS Linux64bit+2.6-2.12) loads and starts on
Perlmutter: its 54-library closure resolved under policy and ROOT 6.06 started. It was not shown to generate events
within the cap, because the run card, copied from 21.09's genie-run_nuwro.sh, used a parameter 17.01 rejects
(params.txt:6, "beam_inputroot"). The cling "Missing FileEntry for event1.h" autoload messages are unresolved."

**Next (the outcome rule, fixed before the submit):** no N2d. V3-early proceeds with G18_02b alone, labelled weaker
(`../V3-EARLY-PLAN-20261201.md`). A possible N3, from 17.01's own parameter template, is on the follow-up list as a new,
separately priced proposal after V3-early.
