# FDBIAS A0-N: package draft (NOT RUN, NOT BOUND; the read set is final once the reader exists)

**DEADLINE: A0-N's NERSC read must happen before about 2026-12-24** (director, 2026-12-06; kept for margin).

The basis is measured. The stat-only probe, run-1 (`probe-run-1/out-probe.BpbAmj/probe.json`, record f99053c3, 206 of
206 present), recorded every atime; pscratch purges after 56 days unread:
- the four fine-ρ files and the bank copy have atime 2026-11-09 (earliest 13:28Z), so they are purge-exposed from about
  2027-01-04T13:28Z;
- the 201 products have atime 2026-11-26T00:36Z or later, so about 2027-01-21;
- closure_nuwro's atime is 2026-11-26 (not 2026-11-05, as REF-G1's snapshot had it).

An O_NOATIME read leaves these clocks unchanged. **If A0-N slips past about 2026-12-28, preserve the ρ files and the bank
copy first.** The director slots A0-N after U-A and the IBUCOV-F bulk.

A0-N is Amendment A §7's truth-array check (`../../AMENDMENT-A-DRAFT-20261202.md:226-263`). It is FDBIAS's open item
(`../RECORD-20261206-a0l-held-label-and-a0n-open-item.md`).
- It is a pre-release step, under rev 2 §7.
- Its production pass waits for EAVAIL139's 139.57 products.
- Every NERSC step needs cov2d's fence of the full read set, an ack, and the director's GO naming the launcher sha.

## What is here

| file | what | state |
|---|---|---|
| `bank_rowid.py` (sha256 be3a80f5…) | The bank row-id hash from FD-PRR's pin-verified staged copy, done remotely: lstat (regular file, nlink 1, size), a single literal path, streaming sha256 equal to the pin, then the row-id hash, then lstat again. | Accepted by the director (2026-12-06). cov2d's pre-fence agreement: its three conditions are coded and tested. |
| `test_bank_rowid.py`, `mutants_bank_rowid.py` | 14 tests; 12/12 mutants killed (`receipts/tests-bank-rowid-1.txt`, `receipts/mutants-bank-rowid-1.txt`). | |
| `make_readset.py` | Derives the read set from committed inventories only, and fences it against cov2d's 36 protected paths and every tracked atime-named file. Any hit is a refusal. | DRAFT |
| `receipts/readset-1.txt` | The builder's first run: **REFUSED, rc 3**. One atime-snapshot hit (below). | |
| `receipts/readset-2.txt`, `readset.tsv` | After the agreed exception: **rc 0**. 206 rows (201 products, 4 fine-ρ, the bank), 0 fence hits, closure_nuwro `strict-A`. | |
| `make_readset.py` SELF_RECORDS | The runs' own closed atime records, exempt from the fence by exact path and sha256 (job-run-1; A0 coverage run 2 under the coverage rule, see `cov-run-2/README.md`). Any unreadable record refuses and names its file. | Ruling C, 2026-12-07 |
| `compare_submit_atimes.py`, `test_compare_submit_atimes.py` | After any later fdb_a0* submit: compares its atime.txt with run 2's on the 201 product rows of readset-job.tsv at M; prints `equal`, or each product path that moved, changed size or is missing. The coverage rule's roots and the later-entry condition are in `cov-run-2/README.md` ("What the Fence sees") and enforced in `_coverage_closable`. | Ruling C, 2026-12-07; read #1806; ruling on cov2d's (a), (b) |
| `connect-a0cov.sh`, `connect-a0n-job.sh` | Both print the submission log's path, non-empty line count and sha256 before any connect, also under `--check-only` (F5): the log is a launch input. | F5, 2026-12-07 |

## A0-N §7 premise false for legacy products (part 1 run-1; the director's ruling, 2026-12-06)

**Part 1 run-1** (`a0n-run-1/out-a0n.ePNvo3/a0n.jsonl`, record b43925c5; GO DIRECTOR-GO-20261206-A0N-P1-533e3abe; ack
ACK-COV2D-A0NP1-20261206T070022Z):
- **10 of 11 truths FAIL.** In every failing truth, every non-reference product disagrees with the reference.
  - The failing bins equal the support-mask mismatches (about 345–367 bins).
  - The totals differ by 1e-6 to 1e-5 relative.
- **closure_nuwro PASSES.** It is a single product, its own reference, so the pass tests no agreement.

**The diagnosis, from code.** Each product's `xtrue_flat` is a seed-chosen half-MC estimate:
- `s5n_pseudo.build_pseudo` sets `is_b = s5c_pseudo.half_mask(n, split_key)` (`nd-unfolding/s5n_pseudo.py:128`) and
  `x_true = true_xsec(inputs, is_b, r)` (`:156`). `true_xsec` histograms only half B's truth-passing rows (`:170-186`).
- `split_key = s5c_pseudo.split_key_for(seed)`: "an MC split per experiment … deterministic in the seed"
  (`nd-unfolding/s5c_pseudo.py:278-281`; `half_mask` at `:44-51`).
  - s5e and Stage 0c use it at `s5n_pseudo.py:469-470`.
  - The A7 f4 products use it at `s5p_nullexp.py:318-320` → `build` (`:240-248`).
- The five A7 truths share seeds 970000–970015, so they share splits and mask patterns (first failing bin 83).
- §7's cross-product rule (`../../AMENDMENT-A-DRAFT-20261202.md:234-238`) came from reads that assumed the products'
  truths were copies (`../../reads/amendA-2/codex/report.txt:18`, `../../reads/amendA-3/grok/report.txt:28`). It was
  never checked on real products. The only exercise of the rule was `test_a0n_truth.py`'s synthetic fixtures.
  Search: every other product; reference per truth; lowest seed; seed-invariant; same truth; half split; split key; split_key (fdbias-v2-20261130, outside a0n/) @ 6670ab857497
- FD-F0 itself grades each product against its own truth (`nd-unfolding/fd_f0_regrade.py:715-724`).

**The director's ruling: option (a), PAIRED with a deterministic recompute.** Joseph may veto.
- §7:234-238 is replaced by a per-product rule:
  - keep the pin, the xtrue-only allow-list, and X_T finite and positive;
  - recompute each product's xtrue from the pinned inputs and its own `split_key_for(seed)` via
    `s5n_pseudo.true_xsec`;
  - require agreement to 1e-9 per bin, on the mask, on the norm and on the 16 integrals.
- Cross-product agreement is not a premise.
- The recompute reads FD-PRR's staged `of_inputs_5d.npz` in `bank_rowid` style. The protected original's committed pin
  is `07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f` (`5d-design-20261023/stage0/INVENTORY.sha256:424`;
  size 1,548,438,020 in the HPSS file lists). The read is pin-verified and needs cov2d's design agreement.
- It runs under the conda Python with numpy, on a login node, under ulimit 8 GiB and nice 19.
- It is first tested locally on a small real-shaped case.
- (b), a seed-averaged reference, is post hoc. (c), seed-invariant producers only, would mean a legacy re-run.
- Part 1's record b43925c5 stands.

## The stat-only existence probe (director, 2026-12-06)

Its purpose is to find purge losses before A0-N time.
- `stat_probe.py` checks the TSV pin and the 36-path fence locally (`check`), then runs `os.lstat` on each of the 206
  literal paths remotely (`probe`).
  - It needs no open, readdir or glob; a test asserts none happens.
  - It runs under the login node's /usr/bin/python3, 3.6: no annotations, standard library only, guarded by a test.
- `make_remote.py` builds `probe-remote.py`, which embeds `stat_probe.py` and `readset.tsv` with their digests, so
  nothing is written remotely.
- `connect-probe.sh` is built from the closure fetch's `connect-cnf.sh` (its ssh options and process-group wall). It
  refuses before contact on any of: the GO or BOUND sha, the sources, the local check, or AC power.
  - It pipes `probe-remote.py` to `exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C /usr/bin/python3 -I -B -S -`.
  - The JSON is committed before it is read.
- Receipts:
  - `tests-stat-probe-2.txt`: 8 tests;
  - `mutants-stat-probe-2.txt`: 14/14;
  - `harness-probe-1.txt`: 9 cases, with fake ssh and pmset; every refusal is shown to happen before ssh;
  - `stat-probe-check-2.txt`: 0 hits; probe-remote equals a fresh build.

**HPSS cover for every row,** if the probe finds any ABSENT. No recall without a design.
- The 11-11 retention archive `fd/retention-20261110/hpss-20261111/` covers all rows:
  - `htar-f0b`: s5e assess, new_gibuu, closure_nuwro and the f4 products;
  - `htar-tier3_inputs`: the fine-ρ files.
- Earlier copies:
  - Stage 0's `mnv-5d-stage0-inputs-20261023/stage0-inputs.tar` holds the s5e products, and `stage0-0c-products-20261024.tar`
    holds new_gibuu (`STAGE0-REPORT.md:147`);
  - FD-F0's `mnv-5d-fd-f4-20261025` holds the f4 products.

## The read set (final once the reader exists)

- **Products, 201,** matching Amendment A exactly. Each comes from a committed inventory:
  - row 1, s5e assessment (`5d-design-20261023/stage0/INVENTORY.sha256`, 267c6c7c): nominal 40, and W1, W2 and W3 20
    each;
  - row 2, Stage 0c GiBUU (`stage0/receipts-A/products.sha256`, e7148c9d): 20;
  - row 3, closure_nuwro (`cmodel_5d.json` `inputs.products_sha256`, fff9030e): 1;
  - row 4, A7 f4 (`fd/F4-PRESERVE-INVENTORY.sha256`, c3c245cf): 80.
- **The four fine-ρ npz,** from the committed `nullsF` ratio files' `rho_npz` fields.
- **The bank:** FD-PRR's staged copy, read only by `bank_rowid.py`.

**The fence at main 7c947380:**
- Against the 36 protected paths: 0 hits.
- Against the 296 atime-named files: **1 hit.** `$P/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz` is named in
  `fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt`, REF-G1's atime snapshot of 2026-11-05.

**The director's ruling (2026-12-06):**
- (C) first: search for a committed or already-fetched copy of closure_nuwro's truth array. **None was found.** It is not
  among the tracked files, and only FD-PRR task logs name it.
  Search: L-5D-PV_e_closure_nuwro; closure_nuwro npz; local Spotlight @ e1c519ef
- Otherwise, (A): read it with O_NOATIME (this lane owns the file), lstat before and after, refuse on any st_atime
  change, and record it in the receipt. This needs cov2d's explicit design agreement, including whether REF-G1's
  evidence still depends on that atime.
- Stat-only (B) is out, because A0-N needs the array.

**Resolved, 2026-12-06.**
- cov2d: "REF-G1 atime dependence lapsed (audit closed 2026-11-05)".
  - The snapshot is this lane's own metadata audit of REF-G1's reads, and REF-G1 itself moved that atime on 11-05.
  - The path is not in the 36.
- (A) as designed is acceptable, and is stricter than needed: lstat (regular, nlink 1, size and digest), O_NOATIME with
  NO fallback, the sha256 against fff9030e… before the truth keys, st_atime_ns unchanged.
- No extra snapshot is needed; the receipt's before and after lstat values suffice.
- `make_readset.py` admits that one path through `ATIME_AGREED`, citing the snapshot file and this basis, and marks it
  `strict-A`. Any other atime hit still refuses.
- **Purge exposure applies to every pscratch path here,** not only closure_nuwro. The connect therefore stats every path
  first and records any purged file as ABSENT, which makes that truth FAIL under §7. It never substitutes another
  file.

## Still to draft

- The A0-N reader: a truth-array-only key allow-list (`xtrue_flat` and the truth-side arrays, never `xsec_flat` or
  `r_*`), and per-truth reference and comparison rules (per-bin tolerance, exact masks, normalization, the 16 integrals).
- Row alignment against the committed row-id hash.
- Ratio coverage, the no-draw path, and the one paired draw at seed 4,814,000.
- Its tests, mutants and launcher.

## Atime note (2026-12-18, DIR-RULING-F0SMOKE-NAMED-B-1218)

The F0 GPU smoke of 2026-12-18 (job 63424185, receipts `ensemble-20261207/f0-20261213/smoke-run-20261218/`) read the
four fine-ρ references `rho-genie_cv-F.npz`, `rho-genie_mec-F.npz`, `rho-gibuu_cv-F.npz` and `rho-nuwro_cv-F.npz`
(F0's IP3–IP6). Their atimes, and any purge dates computed from them, may therefore be refreshed from that day. The
committed atime records here stay as they are: each is a point-in-time record.
