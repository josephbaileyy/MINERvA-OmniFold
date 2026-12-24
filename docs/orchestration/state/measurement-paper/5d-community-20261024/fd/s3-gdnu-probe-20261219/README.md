# S3 gate (a): the GDNu2001a00000 model-card probe (s3-gdnu-probe-20261219)

Owner: tier3-design. Status: **RAN on 2026-12-19 at 16:56Z, once** (GO DIR-GO-S3-GDNU-PROBE-20261219). Record: `receipts/probe-20261219T165630Z/`. Tests: `test_gdnu_probe.py` OK on the fleet.
- Mutants: 66/66 killed at c085e03c, on an ops slot (`mutant-runs/run1-c085e03c/`). No outside read is needed (the
  director, 2026-12-19).
- Planned before the run: the launcher sha to the director (due 2026-12-20T12:00Z), then a cov2d window and the director's GO. No NERSC
  contact is made without them.

## Why

`../../../../../DECISION-20261219-director-s3-gate-a.md` (DIR-RULING-S3-GATEA-1219) names B4's tune as
GDNu2001a00000 (genie_xsec v3_04_00, k120-e200) IF a listing-only CVMFS probe of its ModelConfiguration shows:

- (i) a standard neutrino-nucleus model set, not a BSM-only configuration; and
- (ii) a difference from each of the four excluded tunes that is not FSI-only.

Otherwise B4 has no eligible tune in this campaign. Both branches were fixed before this probe. It reads only published
configuration files, so no data value can move them. tier3-design chooses nothing here.

Scope (DIR-RULING-S3-GATEA-PROBE-SCOPE-1219):

- The probe also reads the ModelConfiguration.xml of the G18_02a and G21_11a CMCs. It reads them from the PUBLIC CVMFS
  GENIE-Generator config tree at v3_04_00, the same tree probe-c read for G18_10a. It never reads the covfix-pg
  private products.
- The comparison is a NO-LLM diff. For each excluded CMC against GDNu20_01a, it prints ONLY the differing
  `<param name>` keys, with no values.
- (ii) passes iff, for EACH of the four, those keys include at least one other than HadronTransp-Model.
- No one reads those two files by eye.

## What it reads (all on CVMFS; `gdnu_probe.sh`)

1. The larsoft repository's revision (`getfattr`).
2. GENIE-Generator v3_04_00 `config/GDNu20_01a`:
   - its `ls -la`;
   - the contents of ModelConfiguration.xml, TuneGeneratorList.xml and CommonParam.xml, each only if it is a regular
     file and not a link;
   - the same for each plain subdirectory the listing names, at most 8.
   This is the text criterion (i) is read from.
3. `keydiff`, for each of AR23_20i, G18_10a, G18_02a and G21_11a: that CMC's ModelConfiguration.xml against
   GDNu20_01a's.
   - It prints `K <key>` lines (sorted), then one `S` count line, and nothing else from either file.
   - XML comments are removed and whitespace is collapsed before values are compared. A key given twice keeps all its
     values, in order.
   - A missing, empty or linked file is refused with an `S keydiff-refused` line and is not read.
4. `ls -la` of genie_xsec v3_04_00 `NULL/GDNu2001a00000-k120-e200`. It is listed only; no file in it is read.

Every command runs under `timeout 60`, and printed output is bounded by `head`. There is no find, no glob and no spline
or data file. Nothing is written on the cluster.

## Deciding (ii): `criterion_ii.py`

`python3 -I -B criterion_ii.py <listing.out>` prints, per CMC, the differing keys and whether any is other than
HadronTransp-Model. It ends with `VERDICT: (ii) PASS` (exit 0) or `FAIL` (exit 1).

It returns INCOMPLETE (exit 2), never PASS, unless all of these hold:

- the listing ends with `PROBE DONE`;
- each of the four has exactly one clean block, with an `S` line of `unparsed 0`, both sides non-empty, the key count
  equal to the number of `K` lines, and `rc=0`;
- there is no block for any other CMC.

Criterion (i) is a judgement from GDNu20_01a's own files (item 2). It is not automated here.

## The launcher: `connect_gdnu_probe.sh`

`connect_gdnu_probe.sh <sha256 of the launcher named in the GO> <cov2d token> probe [--check-only]`

- It is `../s3-npz-fetch-20261217/connect_s3_fetch.sh` (FETCH DONE 2026-12-18), ported. `port-vs-s3fetch.diff` holds
  the whole port, and `make_gdnu_probe.py --diff` rewrites it.
- It has one mode, `probe`, and the token family `ACK-COV2D-GDNUPROBE-<UTC>`.
- It makes ONE attached ssh connect to saul. The remote command is
  `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /bin/bash -s probe`, with the script's
  sha-verified snapshot on stdin.
- The gates, in order:
  - usage and token family (exit 2);
  - the launcher's sha256 equals the GO's (exit 3);
  - the snapshot equals the pinned `SCRIPT_SHA` (exit 3);
  - the fleet power predicate (exit 3);
  - the held cov2d window, rev 13, 7 lines, families `-` (exit 3);
  - the NERSC cert, by the one automated `certleft` form (exit 4);
  - no `.tape` path in the snapshot (exit 6).
- Before the connect it writes `$OUTROOT/probe-<UTC>/`: preflight.txt, remote-commands.txt, script-sha256.txt,
  launcher-sha256.txt, window.txt and utc.txt. The step then writes listing.out (stdout), s.err.txt and s-rc.txt.
- The OUT dir is committed before it is read.
- `make_gdnu_probe.py` fills `SCRIPT_SHA` and renders the fleet blocks. `--check` catches drift.

## Tests

`python3 -I -B test_gdnu_probe.py` makes no network or NERSC contact. It covers:

- **Fence:** no file names a protected path, pscratch, CFS or a covfix path. The probe names only its R/G/X roots and
  makes no writes, globs or redirects.
- **Generator:** `--check`, the pin, the port diff, and drift, CRLF and mode refusals.
- **Probe:** the script runs on a fixture tree.
  - Only the named files are printed.
  - The key diff prints keys only. The test plants SECRET values in the excluded fixtures, and none reach the output.
  - Comments, whitespace and repeated keys are handled, and links and missing files are refused.
- **Criterion:** FSI-only fails and identical fails. All four differing beyond FSI passes. Every damaged listing is
  INCOMPLETE.
- **Launcher:** the gates of the ported launcher, each with a fake ssh and ssh-keygen.
