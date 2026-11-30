# FDBIAS V3 option B: the availability probe package (for the director's review; NOT RUN)

**By** limitation-resolver, 2026-11-30, under FDBIAS-DECLARATION rev 1 §4.1 (open item O-3), at the director's request:
"prepare the B availability probe as a read-only listing package (CVMFS/SciSoft configuration metadata only) for my
review". Nothing here has contacted NERSC or SciSoft. Each part runs only after the director's GO naming its sha256.

**What it answers:** which generator products and versions, and which GENIE v3 tune directories, the CVMFS client on a
Perlmutter login node lists, and which packages SciSoft's public index lists. That is enough to name candidate V3
families against the bar in rev 1 §4.1. Classifying a candidate as fresh needs its configuration (initial state, 2p2h,
FSI), which a follow-up package reads from the named candidates' configuration files only. That package also reads
GDNu2001a's model card, and NEUT's, if step 2 lists a NEUT product (rev 1 §4.1).

**CANNOT AUTHORIZE:** naming a V3 family (that is the bound amendment; Joseph chose option B on 2026-11-30); any generation or
compute; any reading of a data file.

## The files

| file | sha256 | what it does |
|---|---|---|
| `probe-remote.sh` | `e4bacdc7…` | fed to `bash -s` on one login node: directory listings and CVMFS extended attributes only, each under `timeout 60` and `head -n 400`; prints each listing's rc and goes on |
| `connect-probe.sh` | `785bac22…` | one ssh session (`saul.nersc.gov`, `ControlPath=none`, `BatchMode=yes`); refuses unless the GO sha equals `probe-remote.sh`'s and its pinned `BOUND`, and the output directory is new; writes `remote-command.txt`, `listing.out`, `listing.err`, `ssh-rc.txt`, `connect.log`, `SHA256SUMS` |
| `probe-scisoft.sh` | `5b291476…` | four HTTPS fetches of SciSoft's directory-index pages (`genie`, `genie_xsec`, `nuwro`, `gibuu`), at most 2 MB each, no package download; refuses unless the GO sha equals its own and the output directory is new |

Full shas: `shasum -a 256 probe-b/*.sh`.

## What `probe-remote.sh` lists

1. `/cvmfs` (the mounted repositories), and `user.fqrn`, `user.revision`, `user.root_hash` for larsoft and nova, one
   attribute per `getfattr` call (the 11-24 listing found that getfattr honours a single `-n`).
2. larsoft's product names, and the versions of `nuwro`, `genie`, `genie_xsec`, `gibuu`, `neut`.
3. `genie_xsec/<v>/NULL/` for each v3 version the 11-24 listing found, except v3_04_00, which it already listed.
4. Each NuWro version's flavour directories, and each flavour's `data/` file names.
5. NOvA externals' product names, and `externals/gibuu/`.

No file is opened for reading, no `find` runs, nothing is written on the cluster. The `[ -d ]` tests in step 4 are
directory checks.

## Tests (local, nothing contacted)

A harness put stub `ssh` and `curl` first on PATH (`scratchpad/probe-b-harness.1XEF/`), under macOS /bin/bash 3.2:

| case | result |
|---|---|
| wrong GO sha | REFUSED rc 3; no output directory; ssh not called |
| no arguments | usage, rc 2 |
| output directory exists | REFUSED rc 3; ssh not called |
| a copy whose `probe-remote.sh` was changed, GO naming the changed sha | REFUSED rc 3 on `BOUND`; ssh not called |
| correct GO | rc 0; ssh argv `-o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov bash -s`; the stdin it received is byte-equal to `probe-remote.sh`; `SHA256SUMS` checks OK |
| scisoft, wrong GO sha | REFUSED rc 3; curl not called |
| scisoft, correct GO | four fetches with `--proto =https`; codes recorded; `SHA256SUMS` checks OK |
| `probe-remote.sh` run locally with a stub `timeout` and `getfattr` | 23 labelled listings, each printing its rc (all 1, no /cvmfs on the Mac); bash rc 0; nothing written |

## Cost and fences

About 0 node-h: one login-node session of a few seconds, and four web requests. It submits no job and reads no file
that any lane's fence protects.
