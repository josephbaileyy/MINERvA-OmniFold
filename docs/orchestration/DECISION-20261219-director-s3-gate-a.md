# DECISION 2026-12-19: S3 gate (a), B4's tune: GDNu2001a00000 if a listing-only probe of its model card qualifies it, else no eligible tune

Decided by the director (DIR-RULING-S3-GATEA-1219, 2026-12-19). Recorded by tier3-design at the director's request.
tier3-design chose nothing here. Operational and design scope was delegated by Joseph on 2026-11-30 (c).

## The ruling, verbatim

Copied byte for byte from the director's ledger `~/director-tools/hub/resume/director.md`, lines 4700-4707 (under
"2026-12-19T12:57Z RULING FULL TEXT:"). The eight lines' sha256 is `e8a808d91a275602b656dc75edc1a46a0a589a3f4b04eca527516c722175e63c`.

```text
DIR-RULING-S3-GATEA-1219 (compute-director, gate (a) of the S3 tunes-vs-data rows; closes gate (a) once committed).
RULE (DIR-RULING-S3-GATEA-RULE-1219): B4's tune is not a held-out tune (AR23_20i_00_000, G18_10a_02_11b), not a COVFIX PG truth slot (G21_11a_00_000, G18_02a_00_000), and not an FSI-only twin of any of those four; a set present in genie_xsec v3_04_00 is required (k250-e1000 preferred).
FACTS (tier3-design fact check, committed records at 6f31e16d): v3_04_00/NULL holds exactly AR2320i00000-k250-e1000, G1802a00000-k250-e1000, G1810a0211a-k250-e1000, G1810a0211b-k250-e1000, GDNu2001a00000-k120-e200 (fd/genie-xsec-listing-20261124/listing.out 281a5660, lines 7-11; corroborated by receipts-f1 probe9.out 89c88b78 :130-136). The first four are excluded by the rule (G1810a0211a = FSI-only twin of the held-out G18_10a_02_11b: probe-c 59bfc581 :2383 vs :2611; FDBIAS-DECLARATION :266). GDNu2001a00000 passes by name, but no committed source gives its model card.
NAMED, decided now and before any S3 row is put beside data, by a branch that no data value can move:
- B4's tune = GDNu2001a00000 (genie_xsec v3_04_00 GDNu2001a00000-k120-e200) IF a listing-only CVMFS probe of its ModelConfiguration shows (i) a standard neutrino-nucleus model set (not a BSM-only configuration) and (ii) a difference from every one of the four excluded tunes that is not FSI-only. Limit stated with it: k120-e200 spline knots, not F1's k250-e1000.
- ELSE B4 has NO eligible tune in this campaign and the model block stays rank 3. That changes Joseph's 12-07 default (B4 YES), so it goes to Joseph via desk as information with the reason; private spline production for another tune is out of B4's 1.4 node-h budget and would need its own pricing and his yes.
The probe outcome cannot depend on data: it reads a published configuration file only.
ACTIONS: tier3-design commits this ruling verbatim as DECISION-20261219-director-s3-gate-a.md (one PR, records only) and builds the probe as a listing-only package reusing FDBIAS probe-c's form (sha to director; cov2d window; director GO). Step 4 opens only after this DECISION is merged AND the probe branch is recorded; its owner is decided then with COVFIX exposure weighed (DIR-RULING-S3-ROWS-OWNER-20261217).
```

## Sources the ruling cites (committed, at `6f31e16da9f89dde41a7084147755c8cea60601a`)

Each sha256 below is of `git show <commit>:<path>`. Paths are relative to
`docs/orchestration/state/measurement-paper/5d-community-20261024/`.

- `fd/genie-xsec-listing-20261124/listing.out`, `281a566034d71413913a871745c3b99e7a76d16734341ebebac5ab2c0bea433e`, lines 7-11.
- `fd/receipts-f1/declaration/probes/probe9.out`, `89c88b783796a77bf5197090eab2213f8437215ca64e5aecf89866e96b520af0`, lines 130-136.
- `fd/fdbias-v2-20261130/probe-c/out-cvmfs2-20261130/listing.out`, `59bfc58103f8cf7f6c7d167dfb45bbafbce59f0bcd47aeb5da4db3b4a9a1a948`, lines 2383 and 2611.
- `fd/fdbias-v2-20261130/FDBIAS-DECLARATION.md`, `1c59e3cafb9b84ddc6e6d10b658978fe9aa20e35ecf957c5984bcffaf0a7a70a`, lines 266 and 268.

## When gate (a) closes, and what comes next

- Gate (a) closes when this record is merged. Both branches are fixed now. The probe reads only a published
  configuration file, so no data value can move either branch.
- The probe is a listing-only package in FDBIAS probe-c's form, reading GDNu2001a00000's ModelConfiguration and its
  tune dir only. Its sha goes to the director by 2026-12-20T12:00Z. It then needs a cov2d window and a director GO.
- S3 step 4 opens only after this record is merged AND the probe branch is recorded. Its owner is decided then
  (DIR-RULING-S3-ROWS-OWNER-20261217).

## What this does not do

- It authorizes no run, NERSC contact, probe or grading. The probe needs its own director GO.
- It changes no reported number and no bound file.

## Addendum 2026-12-19: the probe's outcome (recorded by tier3-design; the director rules on the branch)

The probe ran under DIR-GO-S3-GDNU-PROBE-20261219, in cov2d window ACK-COV2D-GDNUPROBE-20261219T165609Z (families `-`,
manual FENCE_OUT 52bd0be4, released 16:58:31Z).

- It ran from main 812eb271 with a clean tree. `--check-only` passed (rc 0). Then ONE connect (ssh rc 0), on login12
  at CVMFS larsoft revision 1285, 16:56:32–16:56:33Z.
- The OUT was committed unread at f15d070c:
  `state/measurement-paper/5d-community-20261024/fd/s3-gdnu-probe-20261219/receipts/probe-20261219T165630Z/`.
  listing.out sha256 is `f4f118bfbf8227836d97be68c5a939056ebb34bb5271eeaf57254fabca03984a`.

**(ii), by rule** (`criterion_ii.py` on that listing): `VERDICT: (ii) PASS`, rc 0.

- Each of the four excluded CMCs differs from GDNu20_01a in keys other than HadronTransp-Model: AR23_20i in 28 of 29,
  G18_10a in 29 of 30, G18_02a in 29 of 30, and G21_11a in 29 of 30.
- The pass is trivial. GDNu20_01a's ModelConfiguration.xml sets only 1 parameter (`params-a 1` in every count line),
  so almost every differing key is one GDNu lacks.

**(i), tier3-design's judgement: NOT MET.** GDNu20_01a is a BSM-only configuration. Its own files, as printed in the
listing:

- `ModelConfiguration.xml`: one parameter, `XSecModel@genie::EventGenerator/COHDNu` =
  `genie::BertuzzoDNuCOHPXSec/Default`. This is a coherent dark-neutrino production model.
- `TuneGeneratorList.xml`: `NGenerators` 1, `Generator-0` `genie::EventGenerator/COHDNu`.
- There is no `CommonParam.xml` and there are no subdirectories. No QEL, MEC, RES, DIS or COH-pion model is set.
- The genie_xsec v3_04_00 directory `GDNu2001a00000-k120-e200` holds `data/` and `ups/` only (listed, not read).

So the ruling's IF branch, which needs (i) AND (ii), does not hold on (i). By the ruling's own fixed ELSE branch, B4
has NO eligible tune in this campaign and the model block stays rank 3. That goes to Joseph via desk as information.
The director records the branch.
