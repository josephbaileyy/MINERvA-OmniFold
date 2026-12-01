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
