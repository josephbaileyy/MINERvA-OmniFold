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
