# FDBIAS V3 config-only follow-up, probe-c (2026-11-30; for the director's review; NOT RUN)

**By** limitation-resolver. The director approved the scope on 2026-11-30: "named config files and listings only from
larsoft and NOvA CVMFS, plus NuWro 17.01's public tarball from SciSoft as a read-only HTTPS download into a dir of its
own (scan nothing executable). To me by sha before any connect."

**Why:** probe-b (`../probe-b/RECEIPT-20261130.md`) listed which generator products exist. Classifying a V3 candidate
against rev 1 §4.1's freshness bar needs each candidate's model configuration (nuclear model, 2p2h, FSI, resonance),
beside the build's own:
- GENIE 2.12.10 `DefaultPlusValenciaMEC` and `Default+CCMEC`;
- NuWro 21.09;
- GiBUU 2019.

**CANNOT AUTHORIZE:** naming a V3 family (that is the bound amendment), any generation, or reading any data file.

## The files

| file | sha256 | what it does |
|---|---|---|
| `cfg-remote.sh` | `e962ca3b…` | fed to `bash -s` on one login node: listings, and the contents of named configuration files; every call under `timeout 60` and `head` (300, or 400–600 for the XML) |
| `connect-cfg.sh` | `5fdb21b9…` | the bound `../probe-b/connect-probe.sh` (`785bac22`) with only its remote file, its BOUND pin and its labels changed |
| `nuwro-scisoft.sh` | `e59fc45e…` | NuWro v17_01 and v21_09_1 from SciSoft over HTTPS. One tarball per version is chosen by a fixed rule, downloaded (cap 1.5 GB) and its sha256 and member list recorded; only `params*.txt` members are extracted, refusing absolute and `..` paths; nothing is executed |
| `harness.sh` | `e4b091b7…` | the local harness (stub ssh and curl, real small tarballs) |

## What `cfg-remote.sh` reads

1. **GENIE** v2_12_10c (the build's), v3_04_00 and v3_06_02h:
   - each release's directory and UPS table (`ups/genie.table`, which defines where `$GENIE` and its config live);
   - each prof flavour's top level;
   - the first existing of `config/`, `genie/config/`, `share/genie/config/`, `source/config/`, listed.
2. **The named model configurations,** under that config directory, for G00_00b, G18_01a/b, G18_02b, G18_10a/b/i/j,
   G21_11b, AR23_20i and AR25_20i/22i where present: the directory listing and `ModelConfiguration.xml`,
   `TuneGeneratorList.xml` and `CommonParam.xml`.
   - **G18_02a and G21_11a are left out.** They are COVFIX's sealed validation truths, and under option B they are V3c,
     so V3 does not need their cards. Leaving them out avoids any question about the seal.
3. **The build's v2 configuration:** `UserPhysicsOptions.xml` and `EventGeneratorListAssembler.xml`, where present.
4. **genie_phyopt:** its versions, one level.
5. **GiBUU** v2016 and v2019 on NOvA externals: each top level, one level below, and its UPS table.
6. **NuWro** v21_09_1 on larsoft: its UPS table and one level inside each flavour. NuWro 17.01 is not on CVMFS, which
   is why `nuwro-scisoft.sh` exists.

Not read: any data file, spline or event file, pscratch, CFS, HPSS or `$HOME`. Nothing is written on the cluster, and no
job is submitted.

## Where the NuWro output goes

`nuwro-scisoft.sh` writes into a new directory **outside the repository** (the scratchpad). The tarballs stay there and
are not committed. The receipt commits only the small text:
- `log.txt`, `candidates.txt`, `members.txt`, `selected.txt`;
- `tarball.sha256` and `extract.sha256`;
- the extracted `params*.txt` files.

## Harness (`receipts/harness.txt`; nothing contacted)

| case | result |
|---|---|
| C1 connect, wrong GO sha | REFUSED rc 3; no output; ssh not called |
| C2 connect, output exists | REFUSED rc 3; ssh not called |
| C3 connect, a changed remote copy with a GO naming it | REFUSED rc 3 on BOUND; ssh not called |
| C4 connect, good | rc 0; ssh argv `-o ControlPath=none -o BatchMode=yes -o ConnectTimeout=30 saul.nersc.gov bash -s`; the stdin it received is byte-equal to `cfg-remote.sh`; 5 SHA256SUMS lines OK |
| C5 `cfg-remote.sh` run locally (stub timeout and getfattr) | bash rc 0; 14 labelled calls, each printing its rc |
| N1 NuWro, wrong GO sha | REFUSED rc 3; curl not called |
| N2 NuWro, output exists | REFUSED rc 3; curl not called |
| N3 NuWro, good | the prof tarball picked over the debug one; only `data/params.txt` and `data/params_all.txt` extracted (not the binary, not the `.dat`) |
| N4 NuWro, a planted `nuwro/../params_evil.txt` member | REFUSED; nothing extracted anywhere |
| N5 NuWro, no tarball matches the rule | logged as a failure; nothing downloaded |

All 11 curl calls carried `--proto =https`, and the 5 downloads carried the 1.5 GB cap.

## Cost and fences

About 0 node-h: one login-node session, and HTTPS requests to SciSoft. The CVMFS part needs cov2d's ack (guard rev 4,
`0fb862c8…`) and the director's GO. The SciSoft part is public web only.
