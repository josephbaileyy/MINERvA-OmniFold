# Fix study step (iv), P1: the read-only probe of the 110 reused products (receipts at 7b09c214)

**What:** `../STEP4-T0-INTERFACE-SPEC.md` §5 settles premise P1 by a read-only NERSC probe of its own. The (T0,R)
cell's reused products must still be on pscratch at their pinned sha256:
- FD-STAB's 70 control products (S 52, B 18);
- s5e's 40 R nominal products (C3).

This package is that probe: `nd-unfolding/fs4_p1_probe.py`, run from the laptop by `nd-unfolding/fs4_p1_launch.sh`.

**Status: RAN, REUSE for every family.** Merged as #1966 (M_P1 `7a08b965`). cov2d fenced it at M_P1 (FENCE_OUT
`505e7e4f`, CLEAR), and it ran under GO DIR-GO-FS4P1-20261210 on 2026-12-10, 16:12:31–16:12:40Z, on login24, with
O_NOATIME. ssh rc, verify rc and launcher rc were all 0, and no job was created. S REUSE (52 EQUAL), B REUSE
(18 EQUAL), C3 REUSE (40 EQUAL): 110/110 EQUAL, no stop.
- The receipt, which cov2d committed unread, is in `run-20261210T161216Z/`. `p1-probe.json` has sha256 `108920c3…`
  (its SHA256SUMS.txt).
- tier3-design re-ran `fs4_p1_probe.py verify` from M_P1 on that json: rc 0, the same three verdicts.
- This unlocks step (iv)'s T0 full request (`../t0-run/CHAIN-PLAN-full.txt`, precondition (b)).

**By:** the tier3-design lane, 2026-12-10.

## What it does, and what it does not

**The paths come only from committed lists, with no glob.** `LIST` holds 110 rows of (family, path, pin):
- FD-STAB: the `fd/receipts-stab-a1r/full/SHA256SUMS` lines under `runs/control/`, rooted at the `--out` root of the
  control rows in `fd/receipts-stab-a1r/connect/queue.tsv` (`/pscratch/sd/j/josephrb/fd-stab-a1r-20261104/`);
- s5e: the `5d-design-20261023/stage0/INVENTORY.sha256` lines for `nominal_a0_s800000`–`039`.

`list_sha256` is `e1b839a43dbbbbfd57bbc0be85560685d26401e09e48fec88924ea10dba94fb9`. Test 1 rebuilds `LIST` from
those two files. It also checks each C3 pin against the HPSS manifest
`fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b`, which must hold that pin and only that for the path;
all 40 agree. This is the limitation-resolver's P5 ruling (spec §9, #1962 at `fbe3b16e`): an R product is credited
only if its sha256 equals both lists. Before any open, `LIST` checks itself: the counts, unique paths, a plain `.npz` name under its
family's root (no `..`, no glob character), and a 64-hex pin.

**cov2d's answer** (#1962 §2.2): no protected path is under `fd-stab-a1r-20261104`, `s5e-20260925` or
`pv-ladder`. These two roots CLEAR.

**The reads:**
- each path is opened `O_RDONLY | O_NOFOLLOW | O_NOATIME` and hashed;
- the fstat before and after the read, atime included, and the path's inode are compared;
- a refused `O_NOATIME` open is a row status. There is no retry without the flag;
- without `O_NOATIME` on the platform, it stops (exit 3) before any open.

**What it writes:** nothing on the cluster. One JSON document goes to stdout, which the launcher writes to the
laptop's session dir, with stderr beside it. No job, no sbatch, no deploy, nothing on CFS.

**What it reads besides the bytes for the hash:** nothing, no product content. It lists no directory and takes no
path from argv or the environment.

**Per row,** the status is one of:
- EQUAL / UNEQUAL;
- MISSING;
- NOT-REGULAR (a symlink, a directory);
- UNREADABLE;
- MOVED.

**Per family** (S, B, C3), the verdict is one of:
- REUSE (every row EQUAL);
- FALLBACK (only MISSING or UNEQUAL problems: the family is rerun, per the declaration's §4.2);
- INCOMPLETE (anything else: the compute-director rules).

**The launcher:**
- It follows `pfb_copy_launch.sh`, the bound copy launcher, whose BOOT, SSH and HOP lines it copies byte for byte.
  The bootstrap's compile label still reads `pfb_copy_remote.py`; that label is cosmetic.
- It reads the probe once, refuses unless the capture's sha256 is its pin (exit 8, before ssh starts), and sends
  the capture over ssh's stdin with `probe` as the one argument.
- On the laptop it then runs `verify` from the same capture. `verify` re-derives every verdict from the rows.

## The files

| file | sha256 at 7b09c214 | what |
|---|---|---|
| `nd-unfolding/fs4_p1_probe.py` | `f6bf5d385a7eb235fb45e865e8f0225dcb6f937b0cdcfc01abd8ac972bab02c0` | the probe (Python 3.6, stdlib) |
| `nd-unfolding/fs4_p1_launch.sh` | `1fac390718f6e37fe65e82be3c16cc704e4b3e6ca3037a1820d46593b96dad66` | the launcher (pins the probe's sha256) |
| `nd-unfolding/tests/test_fs4_p1_probe.py` | `2984b9e0…` | 23 tests |
| `nd-unfolding/tests/fs4_p1_mutation.py` | `45f5dc46…` | 31 mutants |
| `nd-unfolding/tests/s1_neither_inventory.tsv` | `5eb48c04…` | the launcher's row: OUT-OF-SCOPE |
| `nd-unfolding/tests/test_uq_remediation.py` | `86fb2cbb…` | S1 ratchet at 7b09c214: OUT-OF-SCOPE 127, NEITHER 335, total 355 (`CLASSIFIED_AFTER_A4C` = 5). Re-bumped over main since: 129, 337, 357, 7 at `8d311990` |

**The tests,** each with at least one mutant that it kills:
1. `LIST` equals the committed lists. No protected path or its directory appears in the probe or the launcher; the
   forbidden strings are read from `tests/fb_pilot_s_derived.py` and `relocation.json`, with no literal copy. The
   probe's code names no discovery or environment call.
2. Each refusal, before any open:
   - a duplicate path;
   - a path outside its root;
   - a `..` path;
   - a glob character;
   - a bad pin;
   - a wrong count;
   - no `O_NOATIME`;
   - a bad `LIST`;
   - an extra argument.
3. Each status:
   - every open carries `O_NOATIME` and `O_NOFOLLOW`, read-only;
   - an EPERM is UNREADABLE and is not retried;
   - a file that grows during its read is MOVED, and so is a moved atime;
   - the verdicts.
4. An audit-hook subprocess shows that the probe opens only its listed paths, read-only, and calls no listdir,
   scandir, glob, mkdir, rename or remove.
5. `verify` finds each inconsistency: a flipped verdict, a status against its sha256, reordered rows, a foreign
   `list_sha256`, a stop.
6. The launcher:
   - its pin, its bootstrap and its hops equal the bound launcher's;
   - with a stub ssh it refuses other bytes before ssh, sends exactly the pinned probe, and the real bootstrap runs
     it.
     - On macOS the probe then stops with 3 (no `O_NOATIME`).
     - On Linux every `/pscratch` path reads MISSING, and the verdict is FALLBACK.

## The receipts (`receipts.sh`, from a clean clone at 7b09c214)

| receipt | environment | result |
|---|---|---|
| `tests_laptop.txt` | Python 3.12.2 (miniconda) | 23 OK, none skipped |
| `tests_usr_bin_python3.txt` | Python 3.9.6 (`/usr/bin/python3`, the bootstrap's interpreter family) | 23 OK, none skipped |
| `mutation.txt` | Python 3.12.2, nice 19, one worker | 31 of 31 killed by their named tests; the unmutated suite first, 23 tests, none skipped |
| `syntax.txt` | bash 3.2 | `bash -n` on the launcher; the probe parses as Python 3.6 and compiles under `/usr/bin/python3`; the clone stays clean |
| `pycache.txt` | — | no `__pycache__` in the clone after the direct test runs (the 67ddc6c1 fix) |

**A defect found and fixed in this package.** The first receipts run, at `83474e0f`, had one survivor, "a LIST pin
changed".
- **The cause:**
  - the audit test's `python -I` subprocess ignores `PYTHONDONTWRITEBYTECODE`, so running the suite directly in the
    clone wrote `nd-unfolding/__pycache__/fs4_p1_probe.*.pyc`;
  - the mutation mirror symlinked that `__pycache__`;
  - a same-size mutant written in the same second passed Python's mtime+size check, so the stale bytecode of the
    unmutated probe ran.
- **The fix,** in `67ddc6c1`: the subprocess runs with `-B`, and the mirror links no `__pycache__`.
- **Other harnesses:** `tests/fb_pilot_s_mutation.py` also links `nd-unfolding/__pycache__` into its mirror.
  - Its suites' `-I` subprocesses (`test_fb_pilot_s.py:661`; `test_pfb_copy.py:187, 264, 268, 437, 478, 483`) each
    run a standalone script as `__main__`, or `exec` bytes. Neither writes a `.pyc` for an `nd-unfolding` module.
  - So, at `2741a8b0`, this route does not expose that harness.

## Before it runs (not in this package)

1. The spec (#1962) is merged: done.
2. cov2d fences the committed package at the merge commit.
3. The compute-director's GO names the login node and a cov2d window.
4. The run: `bash nd-unfolding/fs4_p1_launch.sh <new empty dir> <loginNN>`, from the deploy at the merge commit. A
   status check follows at once: the probe is one ssh session, about 110 small reads.
5. The receipt (`p1-probe.json`, `.err`, verify's output) is committed here. Each family's verdict feeds
   §4.2's credit.
