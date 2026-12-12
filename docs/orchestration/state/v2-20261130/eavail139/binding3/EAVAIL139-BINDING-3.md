# EAVAIL139 BINDING 3 (DESIGN r1.3, 2026-12-04): the downstream compute binding, (b-compute), 2a-2k and order 3

**By** ibu-chi, for the director's binding and cov2d's fence. **It authorizes nothing.** It is the design the code is
written from. CP1 (the director, 2026-12-04): (b-compute) bound by 2026-12-06 18:00Z. (b-publish), the C-PUBLISH
manifest and the generator switches, is a separate package, bound before order 5.

**Scope of CP1 (the director, 2026-12-04, option (ii); recorded in the binding-3 DECISION):** CP1 (2026-12-06 18:00Z)
means the P job (with the four equivalence units) plus the wave-1 U steps (2a, 2c/2c′, 2e, 2f, order 3) bound; waves 2
and 3 bind by 2026-12-07 18:00Z.

**Governs:** `EAVAIL139-V1-DECLARATION.md` r4, §2 orders 2a-2k and 3, and §4's controls. Joseph's scope (2026-12-04):
Option R plus the cheap set; the cheap set's own bindings follow the core and never delay CP1 or CP2.

## 1. The architecture: patch, then rerun

Binding 1 showed the route: an existing 135 dump is re-expressed at 139.57 by `eavail139_patch.py`, whose own C-NULL
re-reads the dump's source omnifile row by row and refuses on any mismatch, so no byte-reproduction of a re-dump is
needed. (b-compute) does the same wherever a 135 dump still exists on pscratch, and reruns each historical consumer on
the patched inputs with its own launcher:

- **(P) patch jobs** (one compute job, binding 1's driver shape): MP-1's 11 variant lateral dumps, 5B's period dumps and
  RE-1's 3D/4D dumps, each against its recorded source omnifile.
- **(U) unfold and assembly jobs**, each the historical launcher with new input paths and pins (every changed byte to
  the director): 2a/2b (S1), 2c/2c′ (Set A, the (e) CV, O5), 2d (A7, on binding 2's patched laterals), 2e (MP-1
  unfolds), 2f/2h (5B jobs A/B), 2i (RE-1), 2j (EVW5D), 2k (PV prep, J1, J5).
- **Order 3** (A9 generator grids): login builds at 139.57 from the recorded raw samples, `phi-t` EXCLUDED (the
  recorded phi_t reused, sha-checked; the director, 2026-12-04).

## 1a. The driver (eavail139_b3_job.py) carries binding 2 r2.2's fixes

The driver is binding 2's driver plus the verify and redump kinds. Binding 2's r2.2 (codex's delta closure check
b2-r2) is merged into it (a three-way merge from binding 2 r2.1): inputs by full identity, readers bound to staged
inodes, receipt read rows with identity fields, a required verdict from stdout AND the receipt (the C-EXACT digest and
reads checks only on C-EXACT receipts), partial removal while the fd holds the inode, auxiliary STOP writes that never
hide the STOP line, any exception a STOP, the child environment scrubbed with PYTHONPATH inside the env, and the conda
package set recorded (`env_check: "record"`: binding 3 has no pilot). The job script and P connect carry binding 2's
M13 supervisor fix and the N1/N2/M8/M11 fetch fixes, and the D1/D2/D3/B4 gates.

## 1b. The equivalence control units (the director, 2026-12-04: they replace O4 as route (A)'s production check)

**No production record shows "patch ≡ re-dump" for any family.** What exists is binding 1's C-NULL (the patch reader
reproduces the v1 dump bitwise before it shifts); the synthetic-fixture tests `nd-unfolding/tests/test_eavail139_patch.py:207-240`
(a D4 v2 dump of a 135 loop, and unfold_nd at 139.57 on a 135 loop, equal the native-139.57 products); and the code
design's D6 bound (at most 1 float32 ulp). **O4** (`EAVAIL139-DECLARATION.md:80`, one playlist's CV event loop at
139.57 compared row by row) **stays offered and NOT run**; the four units below replace it as the production check.
Search for an O4 receipt: `git grep -l O4 -- docs/orchestration/state/v2-20261130/eavail139` finds only the declaration
and the code design.

**Four units, one per dump family, run FIRST in the P job.** Each re-dumps ONE member at 139.57 through the D4 collector
option (`nn_dump_inputs.py --eavail-pion-mass-mev 139.57`) on the same 135 source omnifile, and compares it with the
patch of that member's existing dump:
1. binding 1's 5D CV family: its cheapest member;
2. MP-1 lateral: one variant (em_p1);
3. 5B period: one period (PA);
4. RE-1 3D/4D: the 3D dump.

**The criteria, fixed here before submit:**
- truth E_avail differs by at most 1 float32 ulp per row, and the count of rows that differ is recorded;
- every other array is bitwise equal;
- in denom_nd, EVERY event that changes bin must have its E_avail within 1 float32 ulp of the bin edge it crossed. A
  move the ulp does not explain is a FAILURE ("counted" alone is not a criterion).

**The 5D CV unit's alignment rule (the director, 2026-12-04; that unit ONLY, `--align-sentinels`).** Binding 1's A1 patch
ran with `--rows legacy`, which keeps the −9999 truth-sentinel rows (KNOWN_ISSUES 76), while a fresh D4 re-dump uses
today's collector, which drops them. So, before E1-E3, the patch's row arrays (MCgen, MCreco, pass_reco, pass_truth,
w_truth, w_reco) are aligned:
- the mask is defined BY VALUE: rows whose truth E_avail equals −9999 in the patch;
- the re-dump must contain ZERO such rows, and the aligned-out count must be exactly 2,801;
- the patch's non-sentinel rows keep their original order (a boolean mask: no sort, no join on keys), so E2's bitwise
  equality on the row arrays is also the proof that the rows line up;
- anything else refuses. Tests: a moved sentinel row and a non-sentinel row dropped from the re-dump both end in a
  refusal or an E2 failure (`test_eavail139_equiv.py`, TestAlign).
- residual (reads b3-p-r1, r2, r3): a sentinel moved between two rows that are equal in every stored field except
  truth E_avail, where the surviving truth values differ by at most one float32 step, passes E1-E3. The patched
  product then differs from the original only within E1-E3's tolerance: it is EQUAL UNDER E1-E3, not byte-identical
  (the alignment filters an in-memory copy and never rewrites the patched npz). That tolerance is the acceptance rule
  for every unit, so this case adds nothing beyond it.
The other three families were dumped with today's collector and compare with no alignment.

**Use:** a family's patch and its U steps are used only if that family's unit passes. A failing unit STOPs that family;
the others continue.

**Price:** about 0.5 node-h added to the P job (one node, serial, no extra queue wait).

## 2. The inputs that already exist at 139.57 (binding 1, run2; binding 2)

| product | path | sha256 | from |
|---|---|---|---|
| A1 | `$P/eav139-b1-run2/out/of_inputs_5d_v2.npz` | `3fcf34c2…` | binding 1 run2 (fetch-run2-20261203/manifest.txt:3) |
| bkg copy | `$P/eav139-b1-run2/out/bkg_dump.npz` | `2addac8f…` | binding 1 run2 (copy of the protected original) |
| A2 | `$P/eav139-b1-run2/out/bank_v2/` (cv.npz `a91ada46…`) | per file | binding 1 run2 |
| A3 | `$P/eav139-b1-run2/out/bank_detector_v2/` | per file | binding 1 run2 |
| A4 | `$P/eav139-b2-{pilot,prod}/<E>/out/lat_<E>_v2.npz` | from binding 2's receipts | binding 2 |

## 3. The (P) patch set (existing 135 dumps; EAVAIL139 inventory run-20261201, stat and sha recorded)

| set | dumps | source omnifiles | consumer |
|---|---|---|---|
| MP-1 (2e) | `$P/measurement-paper/phase1/mp1/s1/lateral/lat_<v>{,_bkg}.npz`, 11 variants | `…/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_<v>.root` (11) | MP-1 unfolds 60046417/19/21 |
| 5B (2f/2h) | `$P/fd-ct-5b-20261030/dumps/{nn,lat}_<X>{,_bkg}.npz`, X in ALL/PA/PB/PC | `$P/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_<X>_zero.root` | 5B jobs A/B |
| RE-1 (2i) | `$P/methods-paper/re1-20261022/out/{3d,4d}/of_inputs_{3d,4d}.npz` | the 3D/4D omnifiles (`7db0c27c…`, `5a1a7b9d…`) | RE-1 jobs |

**The 5B reduction is shown, not asserted** (sha256 and size from the EAVAIL139 inventory, run-20261201,
inventory.jsonl): nn_<X> and lat_<X> are byte-identical for every period, so no nn_<X> is patched (2f's check compares
the originals, as job A did). **ALL is patched against its OWN merge (the director, 2026-12-04, replacing r0's "ALL is
MP-1 zero's patch"):** nn_ALL = lat_ALL = MP-1's lat_zero at 135, but the two OMNIFILES are different bytes, and the
patch recomputes truth E_avail from its omnifile, so equal 135 dumps do not make the 139.57 patches equal. 2f compares
the two independent patches (§5b, R5); a difference refuses and is reported. **The P set is 17:** MP-1 11, 5B 4 (PA,
PB, PC, ALL), RE-1 2 (with the 5D CV unit against A1).

    d44966d21727ade9...  4841279316  fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_ALL_zero.root
    7f9b3f8a94f53a3a...  4841279899  measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_zero.root

    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  fd-ct-5b-20261030/dumps/lat_ALL.npz
    b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3     799215024  fd-ct-5b-20261030/dumps/lat_PA.npz
    33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f     478955123  fd-ct-5b-20261030/dumps/lat_PB.npz
    1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2     270149780  fd-ct-5b-20261030/dumps/lat_PC.npz
    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  fd-ct-5b-20261030/dumps/nn_ALL.npz
    b4e9704a00a454c2f41fe1b7804f8ced97679d04aebfeb917ae3a57d7bb7c4a3     799215024  fd-ct-5b-20261030/dumps/nn_PA.npz
    33c6f685e8bcace223953b0af11cab92fce7c89fbff82a5ae553bf98e078e09f     478955123  fd-ct-5b-20261030/dumps/nn_PB.npz
    1ba4f4fe331f6d5565725114c53992b99507648731d00fb8534fe487a61b7eb2     270149780  fd-ct-5b-20261030/dumps/nn_PC.npz
    6ca02c3d8b09dfd168b5184c03d433a7bd65749f5f6fc4cefecdbed7b6ce052f    1548311762  measurement-paper/phase1/mp1/s1/lateral/lat_zero.npz

OPEN: each set's dumper, so the patch tool's `--rows` choice and reader match (MP-1 and 5B laterals are
`s5p_input_dumps.py lateral`; 5B's `nn_<X>` and RE-1's are `nn_dump_inputs.py`); the patch tool's
`loop_mass_from_tfile` mtime rule on each source (all predate the marker cutoff; to confirm from the inventory).

## 4. Protected reads, and their routes (cov2d's terms; the director's acceptances, 2026-12-04)

- **The original 135 products** (N5 `of_inputs_5d.npz`, B5 `bkg_dump.npz`, the bank, bank_detector) are NOT read: every
  consumer takes binding 1's 139.57 products or a patched dump.
- **Fᵤ** `…/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` (`5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb`: stageB `b-flux/flux_files.json:15` = c04-repair `REPORT.md:90`; S1's `--flux-universe-file`) and **F₀**
  `…/baseline_flux/runEventLoopMC_MEFHC.root` (`d40aea69…`; MP-1, RE-1 inputs) and **cov_ptpl**
  `…/minerva_paper_anc/cov_ptpl_minerva_inclusive_6GeV.root` (`6c6dce72050bb8f128fab8e286349b250bc60d1c767e162bf15a0f009f3573e3`: `RESULT-20260923-issue26-issue5.md:24`; RE-1 F1b/F2): each through `eavail139_patch.py copy` in
  its job (route (A)), passed explicitly, the default never reached (a test, as binding 2).
- **The NuE file** (cov2d's protected path 1): route (A), a staged copy (25,403 B, `e38ad7d2…`), for every Python reader
  in order 4 that the fence names; order 3's `phi-t` excluded and its unreachability tested.
- **cov2d's fence** gets the full read set, both closures (binding 2's closure-scan test, generalised), the 44 NuE-grep
  hits verbatim, and each reader's route.

## 4b. Reused pscratch inputs: in-job sha checks and the purge-age check (the director's condition (b), 2026-12-04)

- **In-job sha check:** every reused dump, omnifile and raw sample is sha-checked inside its job against the EAVAIL139
  inventory (run-20261201) or its producer's record before use. A mismatch or a missing file is a refusal, never a
  fallback.
- **Bound to its readers (read b3-p-r3, item 1):** the identity a verify step recorded (ino, dev, size, mtime, ctime)
  is re-checked immediately before every later step that declares the file as an input (the patch tools, the re-dump)
  and again after it; a change at either point STOPs that family (a same-size rewrite moves ctime).
- **Purge age:** pscratch purges by last ACCESS (atime) after 8 weeks. The 12-01 inventory recorded mtime, not atime.
  The oldest mtimes are: A9 raw samples 68-188 days; the 3D/4D omnifiles 183/188 days; s5p gen5d 68 days; MP-1 45 days;
  5B 35 days; RE-1 out 42 days; s1_assembly 40 days. All still existed on 12-01, so their atime is newer than their
  mtime, but **our own O_NOATIME reads never refresh atime**, so a file read only that way ages toward the purge.
- **The check:** a stat-only atime listing (`stat -c '%X %n'`, which does not move atime) of every reused input,
  riding the next acked connect, compared with the 56-day window. Anything within 7 days of it is staged first (an
  O_EXCL sha-checked copy into the job namespace) before its consumer is bound. Protected paths are not in this
  listing: they are never reused, only copied by route (A) in-job.

## 5b. 2f: job A's `check` for the patched periods (`fd_ct_check_v2.py`, glue only)

The historical `fd_ct_period_inputs.py check` refuses patched inputs at two links the patch breaks (:257, the bkg
meta's npz sha; :275-285, ALL = MP-1 lat_zero's bytes). `fd_ct_check_v2.py` replaces that one step and makes every
other check of `run_check` with that module's OWN functions (`fdc.require`, `fdc.compare`, its POT readers,
`write_json`, `fresh`); the module is not modified. Its receipt is in `run_unfold`'s schema, so `unfold` runs unmodified.
- **R1** each patch receipt read once, its bytes at the pin the sha-pinned 2f config copies from the committed P fetch's
  SHA256SUMS; role paths derived from the period (`b5/out/b5_<X>_v2.npz`, `mp1/out/mp1_zero_v2.npz`, `nn_<X>.npz`, ...).
- **R2** the patch tool's npz record: mode, the exact seven-name C-NULL list, source and its inventory pin, the merge at
  its inventory pin with one final C-NULL pass on it and its byte size, out and its sha now.
- **R3** the unchanged bkg at its pin, `meta` and `bkg_reco` read as :255-256, the meta link re-bound through the source.
- **R4** :251-253 on the ORIGINALS: nn_<X> and lat_<X> at their pins, `compare(nn, lat, NPZ_KEYS)` all true; the patched
  npz holds the source's keys plus only the tool's two provenance keys.
- **R5** (ALL) :280-285 on two independent patches: MP-1 zero's receipt through R1/R2 with source `MP1_ZERO["lat_npz"]`
  and its own merge; `require(lat_zero_bkg, MP1_ZERO["lat_bkg"])`; `compare(patched ALL, patched MP-1 zero, NPZ_KEYS)`
  and `compare(lat_ALL_bkg, lat_zero_bkg, BKG_KEYS)`. **Any difference refuses and is a reported result** (the director):
  the keys and the rows that differ, as path-free counts, in `<out>.all-vs-mp1-zero.json`, brought to the director
  before any fallback.
- **R6** the merge receipt triple, the flux pin, data POT (non-finite and zero refuse), then `s5p_mc_truth_pred.py` on
  the patched npz with its sha.
- **2f's added reads, for cov2d's fence (by inventory pin):** each period's original `nn_<X>.npz` (PA, PB, PC, ALL) and
  MP-1's `lat_zero_bkg.npz` (`f09727d0...`), beside lat_<X>, lat_<X>_bkg, the merges, MP-1's lat_zero.npz and zero merge,
  and the P job's patched files and receipts. All unprotected pscratch.
- **Identity (reads b3-glue-r2/r3):** each merge is opened once (O_NOFOLLOW), hashed through that fd and its identity
  (ino, size, mtime, ctime; not st_dev, a per-client number) compared with P's recorded read and re-checked before the
  receipt is written; no input path is or passes through a symlink.
- **The accepted residual (the director, 2026-12-04):** the glue cannot authenticate its own argument pins. **Condition:**
  the 2f config builder is DETERMINISTIC from the committed P fetch (its SHA256SUMS and manifest reproduce the config
  byte for byte), a test shows it, and the 2f config goes to the director with the exact rebuild command, so the
  director re-runs it and matches the config's sha before any GO. A second, stated residual: fdc's own readers (the
  merge's POT, the merge triple's sha) open by path, so a rename-swap and swap-back of a regular file between two reads
  needs another writer inside our own pscratch tree, which nothing in the job is.
- **Tests and reads:** `test_fd_ct_check_v2.py` (67, against the REAL `fd_ct_period_inputs.py`, with a round trip
  through its unmodified `run_unfold`); `mutants_fd_ct_check_v2.py` (64/64, each killed by its named test; an ERROR or
  a timeout is INVALID). Reads: round 1 (both NOT READY), round 2 (Grok READY, codex NOT READY), round 3 (Grok READY,
  codex NOT READY, no BLOCKER), round 4, the last (codex NOT READY, no BLOCKER; its items fixed in r1.4 and brought to
  the director under the cap), each with its dispositions under `reads/b3-glue-r<k>/`. Read cap: up to 4 rounds (the director);
  the 2026-12-06 06:00Z flag decides 2f/2g/2h's CP2 either way.

## 5. Waves (CP2: wave 1 fetched by 2026-12-08 18:00Z)

- **Wave 1** (no dependency on A4 or order 3): P (MP-1, 5B, RE-1); 2a S1 pilot; 2c/2c′; 2e MP-1 unfolds (after P);
  2f 5B job A (after P); order 3 on login.
- **Wave 2:** 2b (after 2a admitted); 2j (after 2c); 2g (login, after 2e, 2f); 2d (after binding 2); 2i, 2k (after 3).
- **Wave 3:** 2h (after 2g).

## 6. Controls carried from the declaration

C-ZERO-SEED (2b's seed job), C-FLUXW (order 4, S1 assembly), C-PHI (order 4), C-SIZE unfolded (O5, 2c′, local after
fetch).

**C-EXACT is not a P control (the director, 2026-12-04, choice (b); read b3-p-r1 MAJOR 3).** P re-expresses existing
135 products and changes only truth E_avail; C-NULL binds each patch to its own source omnifile. Whether that source's
event population equals or is contained in the CV population is a property of the historical campaign's products,
which P does not change. The residual, per family, with its two links (a sha-chain record of the historical campaign;
what that campaign recorded about population against CV). Search: codex-school2, read-only, 2026-12-04
(`reads/p-popcheck/`), this binding's directory excluded except binding 1's own fetch manifest:

| family | sha chain (the historical record of the pin) | population against CV |
|---|---|---|
| 5D CV | A1: binding 1's fetch manifest, `binding1/receipts/fetch-run2-20261203/manifest.txt:3`; the CV omnifile `b6d2651c…`: `s5c/contract.json:15`, `s5p/contract.json:16` | the CV omnifile IS the CV population; s5c P2 reproduced `of_inputs_5d.npz`'s measured-data coordinates exactly (`s5c/contract.json:11`) |
| MP-1 (11) | the laterals: `measurement-paper/phase1/mp1/s1-receipts/verify/unfold_verify.json:537-617`; the 11 merged omnifiles: **no committed record of their sha** (sizes only, `fd/receipts-ct/retention/ret1.out:63`); P pins them from the EAVAIL139 inventory | measured data only: each lateral dump required its data rows to equal `of_inputs_5d.npz`'s `measured` (`s5p_input_dumps.py:158-165`; `mp1/S1-REPORT.md:124-145`). **No check of the truth or MC population against CV is recorded.** |
| 5B (PA, PB, PC, ALL) | `fd/receipts-ct/5b/run/inputs/check_{PA,PB,PC,ALL}.json` (dumps and merges) | PA, PB, PC: **no such check is recorded** (the recorded equality compared two dumps of each period's own merge, `FD-CT-5B-REPORT.md:89`). ALL: indirect, measured data only, through K1's byte equality with MP-1 `lat_zero.npz` (`FD-CT-5B-REPORT.md:100`, `FD-CT-5B-INPUTS.md:39`). |
| RE-1 (3D, 4D) | the npz: `stageF/methods/re1/run2/receipts/SHA256SUMS.inputs:2,4`; the omnifiles: `RE1-AMENDMENT-DECLARATION.md:145-146` | **no such check is recorded** (each 3D/4D omnifile was paired with its own dimension's npz, `re1_inputs.sbatch:22-27`). |

This is not a gap P introduces, and it is not "already checked": where the table says no check is recorded, none is.

## 6b. The P package: accepted residuals and stated limits (the director, 2026-12-05)

Accepted residuals (reads b3-p-r2/r3; reads/b3-p-r3/DISPOSITIONS.txt):
- **5, the npz size ratio is a fill-time bound:** NEED_BYTES scales every dump by A1's measured patched/original
  ratio, and nothing in the job caps bytes. ACCEPTED: the job sha-verifies every input, so the ratio cannot admit a
  wrong file; the quota is taken one printed unit low, used one unit high, and the 10% margin to full quota remains.
- **9, a job queued between the second fence and sbatch:** one SSH round trip, single operator. ACCEPTED, as for
  binding 2.
- **6, remote git status / a list swap / index flags:** the remote deploy runs under set -eC on a new root, and compute
  checks HEAD, a clean status, the list's sha, plain `H` index flags and sha256sum -c before any driver. ACCEPTED.

Round 4 was the last read. Under the director's STOP RULE a finding reopened code only if it could accept a wrong or
unverified result, read or touch a protected path or bypass the guard, or charge beyond the cap or double-submit. Two
did (rule a) and are fixed: the driver compares the identity each receipt RECORDS for a verified input with the
verify-time identity (a swapped-and-restored directory); and the evidence refuses a steps.json row whose rc its step
does not allow. Stated limits (codex, round 4, MINOR):
- a regular tar member at a family or `<family>/out` path itself (for example `./mp1/out`) is written under OUT/out
  before a STOP is reported; it stays inside OUT/out;
- if caffeinate exits between the second queue snapshot and sbatch, the refusal is reported with exit 6 and a
  "submission failed" line instead of exit 3; no sbatch call is made.

**Addendum (the director, 2026-12-05; docs only, no change to the bound P bytes at M = 95800673).** Binding U1's
round-1 read (`binding-u1/reads/u1-r1/`) found three holes in the P connect that U's copy of it inherited. U fixes
them; for P they are RESIDUALS, by the director's ruling:
- **An extra fetched file through a hard link:** the fetch collects out/ and stage/ regular files with `find -type f`,
  so a same-owner hard link from a protected file into our out/ would be carried and extracted. ACCEPTED for P: P's
  evidence verifies every DECLARED product by sha and nothing reads an undeclared one, and the link needs an
  adversarial same-owner writer inside our own job root.
- **No ElapsedRaw / node check at fetch:** the fetch accepts a COMPLETED 0:0 row without comparing its ElapsedRaw with
  the limit or its AllocTRES with one node. ACCEPTED for P: the job script fixes `-N 1` and `-t` at the submitted sha,
  and the iris gate budgets that limit before sbatch.
- **A second submit after the root is removed:** the queue and accounting fences refuse only a pending/running job or
  an UNLOGGED eav139_ job, so a logged, completed P could be submitted again once its root is gone. ACCEPTED for P:
  only the operator can rerun the submit, and the job root is never removed without the director's OK.

## 7. OPEN for r1

The per-step launcher diffs (from the codex inventory read, verified); the P job's config; each U job's config and
caps; Fᵤ and cov_ptpl pins; the 5B and RE-1 dumper identification; the order-3 build commands (fluxfix-2/-3 recipe minus
`phi-t`); prices per wave from the historical ledgers; the fence request.

## 8. The wave-1 U steps (CP1 scope; r1)

Each U step reruns its historical producer with only its input paths and pins changed (every changed byte goes to the
director). The 135 originals are never read: N5 → A1 (`$P/eav139-b1-run2/out/of_inputs_5d_v2.npz`, `3fcf34c2…`), B5 →
binding 1's unprotected copy (`$P/eav139-b1-run2/out/bkg_dump.npz`, `2addac8f…`, the original's recorded sha), the
bank → A2 (`…/out/bank_v2/`), the detector dump → A3 (`…/out/bank_detector_v2/`), and the patched dumps → the P job's
`$P/eav139-b3-p/<family>/out/<member>_v2.npz` (their shas from the fetched P receipts, committed before use).

| step | historical producer (codex inventory read, verified) | the change | fetched products |
|---|---|---|---|
| 2c + 2c′ | `s5p_numerics.py --npz N5 --bkg B5 --config R --iters 5 --construction data --pairs <b:100+b>` × 50 (Set A) and `--pairs=-:-` (the (e) CV = O5), seed 42, rows of `state/s5p/s2-num-tasks.tsv:2-26` at abdc88c5 (repaired `--pairs=` form, 8af5d746) | N5 → A1, B5 → the copy, both by `--expect-*-sha256` | `data_b<b>_j<100+b>.npz` ×50, `data_b-_j-.npz` (O5: C-SIZE unfolded, the headline) |
| 2a | `s5p_universe.py` rows of `{CM}/s1/tasks-pilot.tsv:2-9` (8 universes; `--npz --bkg --bank --flux-universe-file Fᵤ`, detector rows `--weights-dir`) | N5 → A1; B5 → copy; bank → A2; detector → A3; Fᵤ → route (A) copy (`5eecae84…`) | `S1_<tag>.npz` ×8 |
| 2e | `s5p_numerics.py --npz lat_<v>.npz --bkg lat_<v>_bkg.npz --config R --iters 5 --construction data --pairs=-:- --tag mp1s1_<v>` ×11 | the npz → the P job's `mp1_<v>_v2.npz`; the bkg is unchanged (verified against the inventory) | `mp1s1_<v>_b-_j-.npz` ×11 |
| 3 | login builds: `gen_to_xsec5d.py` (GENIE CV/MEC, NuWro, GiBUU), fluxfix `reweight` / `supplement` / `marginals` with the RECORDED phi_t (sha-checked), Tune v1 via `s5p_mc_truth_pred.py --npz A1` | `phi-t` excluded (its unreachability tested); truth E_avail at 139.57 in the builders | the 5D generator grids |
| 2f | 5B job A: `fd_ct_period_inputs.py` stage-flux → merge → dump → **check** → unfold ALL | the dumps → the P job's patched periods (ALL included); `check` → `fd_ct_check_v2.py` (§5b) | `5b_ALL` unfold |

**Admission order (from the inventory read):** S1's gates G2 and G4 compare against reference CVs (`data_b-_j-.npz`,
`data_R.npz`, `k1_p5_rerun.npz`; the historical (e) CV). At 139.57 those references are 2c′'s O5 and the rebuilt CVs,
so 2a may RUN in wave 1, but its admission is evaluated only after 2c/2c′ are fetched.

**CP1, CP2 and the 2f fallback (the director, 2026-12-04, choice (iii); to be recorded in the binding-3 DECISION —
until then this ruling is the citation):**
- CP1 (2026-12-06 18:00Z): P, the 2a run, 2c/2c′, 2e and order 3 bound (2f too, if its check replacement clears).
- CP2 stays as defined: wave 1, INCLUDING 2f, fetched by 2026-12-08 18:00Z.
- 2f's check replacement is the first item after the P job. It is GLUE ONLY: it calls the patch tool's existing,
  reviewed C-NULL (binding 1) on each patched period against its source, and writes no new comparison. Review covers
  the wiring only: tests, mutants for the wiring, and a two-family delta read.
- **The fallback trigger:** if the replacement has not cleared its reads by the 2026-12-06 06:00Z flag, the plan
  switches to (ii) at CP1 with no further asking: CP2 = wave 1 minus 2f fetched by 12-08 18:00Z; 2f/2g/2h fetched by
  12-09 18:00Z.
- **The wave-2 critical path:** 2c → 2a admission (G2/G4 against the fetched 2c references, shas from those receipts)
  → 2b.

## 9. P revision 2 (2026-12-07, eav139 lane): the amendment after job 62727334's STOP

**It authorizes nothing.** It amends §1b, §3 and §6b for the P job only. A rev-2 submit needs, as rev 1 did, the
director's review and GO naming the merge sha, and then cov2d's fence and window. Rev 1 (job 62727334, 555 s on one
node, receipt `receipts/fetch-20261206/`, PR #1756) STOPped on all four families, with no P product admitted.

| family | rev-1 STOP (`receipts/fetch-20261206/STOP-LINES.txt`) | cause | rev 2 |
|---|---|---|---|
| cv | `equiv-cv5d`: "the patch has 0 sentinel rows (by value), not the expected 2801" | §1b's mask read only the truth E_avail column. The cv read (`cvread/`, `receipts/cvread-20261206/cvread.json`) found A1's 2,801 sentinel rows in q3 (1,327) and W (1,474) and none in E_avail | the mask is `any(MCgen < -9000, axis=1)` (below) |
| mp1 | `patch-mp1_em_p1`: "stdout is not one JSON object" | the patch tool's `--rows current` path calls `collect_signal_nd`, which prints `[INFO] signal: kept=...` on stdout (`unfold_nd_omnifold_unbinned.py:521`) ahead of the JSON. Binding 1's `--rows legacy` path never reached that print | the stdout guard (below) |
| b5 | `patch-b5_PA`: the same | the same | the same |
| re1 | `patch-re1_3d`: exit 1, and the 3D omnifile's atime moved (reported to cov2d) | the 3D/4D omnifiles predate `MC_npip` (OI-210) | **dropped** |

**The stdout guard (both tools: `nd-unfolding/eavail139_patch.py`, `eavail139_equiv.py`).** While `main` works, Python's
`sys.stdout` and fd 1 both point at stderr. Before fd 1 is restored, the Python stdout buffers (the entry `sys.stdout`
and `sys.__stdout__`) and C stdio (`fflush(NULL)`) are flushed, so what they hold drains to stderr. Only after the
restore does `main` print the one JSON line; a refusal prints nothing (patch tool) or its one `refused` JSON (equiv
tool). The driver's strict `json.loads(stdout)` is unchanged: it caught this defect. `[INFO]` lines now land in each
step's `*.stderr.txt`. The driver acts on stderr's `[ATIME]`, `[LEFT-IN-PLACE]` and `[COV2D]` lines, and quotes
stderr's last three lines in a non-zero-exit STOP line. An equiv refusal writes a `[REFUSED]` line to stderr and its
reason in the one `refused` JSON on stdout, which the fetch keeps; a refusal after a read whose atime moved carries
that read in its JSON and an `[ATIME]` line, which the driver STOPs on as an incident (read p-rev2-r1). The STOP line
itself is NOT guaranteed to quote the reason (read p-rev2-r2): diagnostics drained at the guard's exit can follow
`[REFUSED]`, and the driver's atime branch quotes only the `[ATIME]` lines. The reason is then read from the step's
fetched stdout and stderr files.
**Not covered (stated limits, read p-rev2-r1):** output printed while the modules import (before `main`), C++ streams
not synced with stdio, and output from `atexit` handlers or native destructors after `main` returns. Each would put a
line on stdout, and the driver's strict parse would then STOP the family: it fails closed and never admits a
product. Real-input evidence for the patch tool: rev 1's `patch-b5_PA.stdout.txt` and `patch-mp1_em_p1.stdout.txt`
(full runs on the real merges, ROOT teardown included) hold exactly two lines, the `[INFO]` line and the JSON. The
equiv tool's E3 ROOT path has no such evidence yet; rev 1's cv unit refused before it.

**The 5D CV unit's alignment rule, revised** (it replaces §1b's first bullet; the other bullets stand):
- the mask is defined BY VALUE: rows of the patch with ANY truth coordinate (any `MCgen` column) below −9000;
- the re-dump must contain ZERO such rows; the aligned-out count must be exactly 2,801, and the sha256 of the rows'
  indices (`np.flatnonzero(mask)` as `<i8`) must be the cv read's `18df856a…` (`eavail139_equiv.KI76_IDX_SHA256`,
  copied from `cvread.json` by command; `TestCvReadFixture` re-reads it from the fixture);
- the patch's row count minus 2,801 must equal the re-dump's; order is preserved as before.

What the cv read already shows for this unit (`cvread.json`, `redump_overlap.any_lt_minus9000`). After this mask,
A1's remaining 32,846,302 rows equal the re-dump's in order in MCreco, pass_reco and pass_truth, and no MCgen column
differs, E_avail included. So E1 should count 0 differing rows. Not yet measured: E2 on w_truth, w_reco and the
non-row arrays, and E3 (the denominators re-read through both paths). Only the job measures those.

**The P set is now 15 patches** (MP-1 11, 5B 4) plus three equivalence units (5D CV against A1, MP-1 em_p1, 5B PA),
in three family configs run concurrently (PAR = 3), under a NEW job root `eav139-b3-p2`. Rev 1's root `eav139-b3-p`,
with its unadmitted candidates, is left untouched, and nothing in rev 2 reads it. RE-1's 3D/4D at 139.57 needs a
replacement route, a separate package (OI-210).

**Bytes changed against M = `95800673`** (every config sha by command; `make_config_b3.py` at the clean rev-2 commit,
then `fill_connect_b3.py fill`):
- `eavail139_patch.py`, `eavail139_equiv.py`: the guard; `eavail139_equiv.py`: the mask.
- `config-p-{cv,mp1,b5}.json`: only the job root and those two code shas differ from rev 1. `config-p-re1.json` is
  removed. `protected-list.txt` is byte-identical.
- `eavail139_b3p_connect.template.sh`: ROOT. Filled `eavail139_b3p_connect.sh`: ROOT, PAR 3, NEED_BYTES 26,027,552,745
  (was 29,632,563,575), CONFIGS, FILES_SHA. `fill_connect_b3.py`: CONFIGS, PAR, the patched-path root.
- `eavail139_b3p.sbatch.template`: comments only. The driver `eavail139_b3_job.py` is unchanged (`32885249`).

**Tests (fail at `a08982da`, pass at rev 2; receipts under `receipts/local-20261207/`).**
- `test_eavail139_patch.py`, 6 new tests (PyROOT). One runs the real collector on the stub loop through `npz --rows
  current`: stdout is exactly one JSON object and the `[INFO] signal: kept=` line is on stderr. Five are
  `TestStdoutGuard` cases (two added after read p-rev2-r1): a child whose mode writes through `print`, `sys.stdout.write`,
  a buffered `sys.__stdout__.write`, `os.write(1)` and unflushed libc `printf`, on a clean run, a refusal and an
  unexpected exception and with a caller-replaced `sys.stdout`, with fd 1 and `sys.stdout` restored afterwards.
- `test_eavail139_equiv.py`, 30 tests become 45: 15 new and 5 rewritten (by an AST diff against `a08982da`). `TestAlign`
  now uses the q3/W layout and adds the E_avail-column case, a two-sentinel row, the strict threshold, the digest, the
  default digest refusing 2,801 rows at other indices, the digest's encoding against a `struct`-built known answer,
  the default pins and the row balance. `TestCvReadFixture` checks the pins against the read. `TestStdoutGuard` (3) is
  the equiv tool's guard, a replaced `sys.stdout`, and its refusal's atime evidence. The guard children drop `PYTHONUNBUFFERED`, so no kill
  depends on inherited buffering.
- `test_connect_b3p.py`: three families, and the quota literals recomputed for the new NEED_BYTES (17.966 passes,
  17.967 refuses).

**Mutants (at `b79ee981`; receipts `receipts/local-20261207/mutants-{b3,patch}-rev2-run.txt`).** The equiv tool has 15
new ones (`REV2_*` in `mutants_eavail139_b3.py`, each killed by its named test). The full b3 runner, 98 driver and
equiv mutants, killed 98 of 98. The patch tool has 6 new ones (`P_REV2_*` in `eavail139_mutation.py`), and
`P_REPORT_ATIME_OFF` is re-anchored on `_main`'s `return 3, None`. These 7 ran against the full patch test file and
killed 7 of 7. The other 208 patch mutants were NOT re-run. Their anchors sit outside the guard and `main`'s returns
and still occur exactly once (`--check`: 215, none bad), but this is a stated limit, not a measurement. Two mutants
(no Python redirect; no `sys.__stdout__` flush) are equivalent while `sys.stdout` is the fd-1 stream, because the
entry flush then drains both into stderr. The replaced-`sys.stdout` test separates them, and kills both.

**Price (basis: rev 1's measured steps, from the fetched stdout and steps.json).** Rev 1 charged 0.154 node-h
(555 s). Measured rev-1 steps: patch b5_PA 184.3 s (16.8 M rows); patch mp1_em_p1 354.2 s (32.8 M rows); re-dump
cv5d 430.1 s (32.8 M rows). Rev 2 runs 3 families on one node. The longest is MP-1: 11 patches × about 354 s, one
re-dump of about 430 s, the unit's E3 re-read and the check, about 1.3 h. **Expected about 1.3-1.5 node-h; held 4.00
(the -t limit is unchanged).** The iris gate and the quota gate apply as before.

**The second-family read (`reads/b3-p-rev2-r1/`, one round).** agy (gemini-4-hydrogen-high) hit a 429 quota error and
Grok its free usage limit, so the read ran on codex-school (gpt-6.2-sol, high, read-only, a packet of copies). It
returned NOT READY: 1 BLOCKER, 2 MAJOR, 3 MINOR. The BLOCKER was a packet omission (the diff held only the cv config),
not a code defect. The two MAJORs (buffered Python stdout at restore; a refusal's lost atime evidence and hidden
reason) and the three MINORs are fixed or stated above, in `DISPOSITIONS.txt`.

**A second implementation (the director, 2026-12-08).** A Codex lane drafted P's revision independently, without the
real inputs (`~/codex-lane-b/p-revision/`, off-repo; three patches against `d984bdd8`). Compared change by change with
this one:
- **The CV mask** is the same expression, `np.any(MCgen < -9000, axis=1)`, with the same zero-in-re-dump, count and
  row-balance guards and the same order-preserving boolean mask. On the cv read's numbers both give 2,801 rows. The
  draft pins no index digest; this revision adds the cv read's `18df856a…`. That is strictly stronger: it can only
  refuse more, and on A1 it passes by the read's own measurement.
- **The stdout fix:** the draft wraps only the patch tool's mode dispatch in `redirect_stdout(sys.stderr)` (Python
  level). That fixes the observed `[INFO]` print, but not a write to fd 1, a buffered `sys.__stdout__` or C stdio, and
  it leaves the equivalence tool unguarded. This revision's guard is a superset. On the observed defect the two
  behave the same.
- **RE-1 dropped, three drivers, PAR 3, a new root:** the same. The draft names the root `eav139-b3-p-r2` and the job
  `eav139_b3p_r2`. This revision uses `eav139-b3-p2` and keeps the job name `eav139_b3p`, so no fence needs a new
  name. The connect's own fence refuses only a pending or running job of ours, or an `eav139_` job missing from
  EAV139_LOG, and rev 1's 62727334 is logged there (#1756).
- **The size bound:** the draft finds a unit's patched member by its config's own `out/` directory, not by the root's
  name. That rule is adopted here (`fill_connect_b3.py`). NEED_BYTES is unchanged at 26,027,552,745, so both rules
  agree on these configs.
- **Downstream:** its PLAN names the U-B `P_ROOT` repin (`binding-u1/make_config_u1.py:263`), as this lane's
  downstream draft does.

**The delta read (`reads/b3-p-rev2-r2/`, the director's one delta round, 2026-12-08).** Scope: exactly r1's omitted
diffs (the MP-1 and 5B configs, re1's removal) and the fixes for r1's two MAJORs; codex-school, gpt-6.2-sol, high,
read-only, a packet of copies. Verdict **REVISE**, 0 BLOCKERs, so it binds with its dispositions and no re-read (the
director's rule). The reader confirmed the configs: both use `eav139-b3-p2`, the root and the two tool shas account
for the whole delta, the driver pin is unchanged, every pin matches the code copies, and re1 is fully removed. It
found three MAJORs. Each fails CLOSED (a STOP, never an admitted product), and each is STATED here, not fixed, so no
code byte moves after the read:
- *Buffered stdout outside the guard's reach:* a write pending in the entry stream before `main`, a replacement stream
  a helper keeps past `main`, a helper writing through its own dup of fd 1, or a Python flush that raises and so skips
  `fflush(NULL)` during an exception unwind. Any of these puts text on stdout, and the strict parse STOPs the family.
  The real evidence stands: rev 1's real stdout held only the `[INFO]` line and the JSON.
- *The STOP line may not quote an equiv refusal's reason* (the corrected sentence above). The reason stays in the
  step's fetched stdout JSON and stderr.
- *A receipt-write failure after a moved atime:* if the equiv tool's `os.open`/`write` of its receipt fails (e.g.
  ENOSPC) after a ROOT read moved an atime, it exits 1 with no `[ATIME]` line. The driver STOPs on exit 1 and lists the
  namespace, but raises no atime incident. This takes two failures at once: O_NOATIME reads should not move atime, and
  the quota gate holds NEED_BYTES. cov2d's own records also carry these inputs' atimes (CFS copy B lstat'ed the 8
  5B inputs at 2026-12-08T04:51Z, per cov2d's message to this lane), so a later listing can still show a move.

## 10. P revision 3 (2026-12-12, eav139 lane): the amendment after job 63033192's STOP

**It authorizes nothing.** It amends §1b's 5B unit and §9's job root for the P job only. A rev-3 submit needs, as rev 2
did, the director's review and GO naming the merge sha, and then cov2d's fence and window.

**What rev 2 did.** Job 63033192 (`eav139_b3p`, root `eav139-b3-p2`, connect `2bac5f7e` at M `628df344`) FAILED 11:0.
The submit receipts are `receipts/submit-20261211-p2/` (branch `run/eav139-b3p2-submit-20261211`, PR #2091). The
fetch receipts are `receipts/fetch-20261211-p2/` (branch `run/eav139-b3p2-fetch-20261211`, PR #2090). Its one STOP line
was `equiv-b5_PA: the tool exited 3`, with `E1_rows_differing` 0, `E3_moved` 0, `E3_unexplained` 0 and one atime
path. The receipt `out/b5/out/equiv-b5_PA.json` holds the reason the STOP line left out: `E2.arrays_differing ==
["flux"]`. The other two units PASSed: `equiv-cv5d` and `equiv-mp1_em_p1` each have E1 0, E2 `[]` and E3 ok.

**Cause (accepted by the director, 2026-12-11 ~23:5xZ).** `make_config_b3.py` gave every family's unit re-dump the
staged MEFHC copy as `--mcfile` (`stage/runEventLoopMC_MEFHC.root`, copied from `2d-unfolding/baseline_flux/`).
`nn_dump_inputs.py` reads the `flux` array from `--mcfile`. 5B's historical dumps used the period MC file:
`fd-ct-5b-20261030/flux/runEventLoopMC_PA.root` in rows `ct5b_nndump_PA` and `ct5b_lateral_PA` of
`fd/receipts-ct/5b/5b-inputs-steps.tsv` (the patched member `lat_PA.npz` is the lateral row's output). MP-1's lateral
dumps passed no `--mcfile` (`mp1_s1_tables.py`), so they took `s5p_input_dumps.py`'s MEFHC default. The 5D CV unit's
A1 was made on MEFHC. That is why only 5B failed. The atime move was not the cause: the omnifile is an
`exempt_root_inputs` read, and the driver's identity guard held.

**Rev 3.**
- **One new job root, `eav139-b3-p3`, for ALL THREE families** (the director's ruling). Rev 2's `eav139-b3-p2` is left
  untouched, and nothing in rev 3 reads it. **Rev 2's cv and mp1 outputs are SUPERSEDED, not admitted.** Their units
  PASSed, but the run they belong to FAILED, and rev 3 re-produces them.
- **The 5B unit's re-dump `--mcfile` is the period MC file.** `make_config_b3.py` reads it from 5B's step table. The PA
  nn_dump and lateral rows must name the same `--mcfile`, and both must name the unit's omnifile; otherwise it
  refuses. The file (sha256 `927f5af214b15935c1093b83c7e703730b8a5993b5e8f43f60a56eb8f07963fe`, 5,537 B, from the
  EAVAIL139 inventory) is unprotected. It is added to b5's `reused_unprotected` and checked in-job by a verify step
  (`verify-08`) before the re-dump reads it. The redump step already accepts a verified `--mcfile` (§1a's driver is
  unchanged).
- **copy-mc is written only where a unit reads the staged copy** (cv and mp1). b5 no longer copies or reads the
  protected `runEventLoopMC_MEFHC.root`.
- **The equiv tool's summary names `E2_arrays_differing`** (the director's add; rev 2's STOP line pointed everyone at
  the atime). It appears in the one stdout JSON line. On a FAIL, it is also repeated as stderr's LAST line
  (`[FAIL] {...}`), because the driver's STOP line quotes `(err or sout).splitlines()[-3:]`: whenever stderr is
  non-empty, the stdout line never reached it (read p3-r1, MAJOR 1).
- **The connect records the job's registration row.** After sbatch it reads one `sacct -X -n -P -j <id> -o
  JobID,JobName,State` row and requires `<id>|eav139_b3p|<STATE>` (one more read after 10 s). It refuses with rc 6, "IS
  submitted and logged", otherwise. cov2d's guard rev 13 registers a job only from such a row, and rev 2's id-only line
  was refused. The block is U-B's (`lane/eav139-ub-20261211`, `56000af3`), tightened after read p3-r1 (MAJOR 3): the
  reply must hold exactly ONE non-empty row, and its state must be non-empty (`[A-Z_][A-Z_]*`). An empty state or two
  rows refuse. U-B's copy takes the same fix in its own package.

**Fence read-set change (for cov2d).** Added: `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/flux/runEventLoopMC_PA.root`
(b5, verify and re-dump; PA only, the unit's period). Removed from b5 (still read by cv and mp1):
`/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root`. Every other read is
unchanged.

**Bytes changed against M = `628df344`** (configs by `make_config_b3.py` on the clean commit `dfc7d45a`; then
`fill_connect_b3.py fill` and `check`):
- `make_config_b3.py` (ROOT, `hist_mcfile_5b`, the unit tuple's mcfile, conditional copy-mc, `families()` split out of
  `main`); `eavail139_equiv.py` (the summary line); `eavail139_b3p_connect.template.sh` (ROOT, the registration block).
- `config-p-{cv,mp1,b5}.json`: against rev 2, with the root renamed, only the equiv sha and `records.mcfile_5b`
  differ. In b5, copy-mc is replaced by `verify-08`, and the re-dump's `--mcfile` changes. `protected-list.txt` is
  byte-identical.
- Filled `eavail139_b3p_connect.sh`: ROOT, FILES_SHA and the registration block. NEED_BYTES stays 26,027,552,745. It
  still counts one 5,143 B MC copy per family, so it is 5,143 B over for b5: still an upper bound.
- The driver `eavail139_b3_job.py` and `eavail139_b3p.sbatch.template` are unchanged.
- U-B (`EAVAIL139-BINDING-U1.md` §11): `P_ROOT` follows `mb3.ROOT` to `eav139-b3-p3`, and the SYNTHETIC fixture and
  the typed expected root move with it.

**Tests, mutants and the read (receipts `receipts/local-20261212-p3/`, README there).**
- New `test_make_config_b3.py` (10). Every expected value is read from the records by the test's own parsing: 5B's step
  table, `s5p_input_dumps.py`'s `--mcfile` default and the inventory. `test_eavail139_equiv.py` 47 (the summary line;
  the driver's STOP-line formula on a FAIL with a noisy stderr). `test_connect_b3p.py` 62 (the registration row,
  U-B's tests ported, plus an empty state and two rows). `test_make_config_u1.py` at p3.
- Suites: the binding3 + binding-u1 loop passes on the laptop at `f25a40b2`. The Linux-only `test_equiv_source_path.py`
  and `test_sbatch_b3p.py` pass on the VM at `21309fb7`. The VM cannot run the connect suites (macOS) or
  `test_eavail139_b3_job.py`, which fails the same 13 tests at main (numpy absent in the driver's scrubbed child env).
- Mutants: the b3 runner kills 109 of 109 at `21309fb7`, including 10 P3 mutants (a new `config` target for
  `make_config_b3.py`). Among them: MEFHC-back, the 5B file unverified, copy-mc always, an unpinned `--mcfile`, ROOT
  back to p2, the step-table agreement and omnifile checks off, cv/mp1 reading the protected source, and the E2 key
  dropped from the summary or from stderr. The connect template's two registration-row mutants are killed on a
  scratch copy.
- Read: ONE delta read, `reads/b3-p3-r1/` (codex-school2, gpt-6.2-sol, high), REVISE with 3 MAJOR and 1 MINOR. All
  four were fixed, each with a test and a killed mutant (`DISPOSITIONS.txt`). No further read is planned, per the
  read-loop stopping rule.

## 11. P revision 3: the run (2026-12-12, eav139 lane)

**Submit** (`receipts/submit-20261212-p3/`). The submit ran from M `985a981b` under GO `DIR-GO-EAV139-B3P3-20261212`
and cov2d window `ACK-COV2D-EAV139B3P3-20261212T040251Z`.
- Attempt 1 was refused at the fence (rc 5): two jobs of another lane were live with an empty exempt list, so
  nothing was submitted (`attempt1-refused/`).
- ONE retry, with the exempt pairs cov2d confirmed in writing, submitted job 63052658 `eav139_b3p` (`-t 14400`).
  The sacct registration row is in `submitted.txt`.

**Fetch** (`receipts/fetch-20261212-p3/`). The fetch ran under GO `DIR-GO-EAV139-B3P3FETCH-20261212` and window
`ACK-COV2D-EAV139B3P3FETCH-20261212T074106Z`.
- An earlier fetch window lapsed unused; nothing connected on it.
- `sacct-job.txt`: COMPLETED 0:0, ElapsedRaw 4623 s. `STOP-LINES.txt` and `job.err.txt` are empty. All three driver
  logs end `RESULT ok … check` with exit 0. `evidence-{cv,mp1,b5}.txt` say EVIDENCE OK, and `sums-check-b5.txt` says
  SUMS OK (26).

**Equivalence: PASS in every family.**

| unit | E1 rows differing / worst ULP | E2 arrays differing | E3 moved / unexplained; stored hist |
|---|---|---|---|
| `equiv-cv5d` | 0 / 0 | none | 0 / 0; reproduced |
| `equiv-mp1_em_p1` | 0 / 0 | none | 0 / 0; reproduced |
| `equiv-b5_PA` | 0 / 0 | none (rev 2: `flux`) | 0 / 0; reproduced |

- The 5B unit read the period MC file (`verify-08`) and wrote no copy-mc, so rev 2's cause is removed.
- Each summary lists `atime_changed` for its unit's omnifile. These are reads already in the fence read-set.

**Admission.** Rev 3's outputs under `eav139-b3-p3` are the P products U-B reads. Rev 2's cv and mp1 outputs under
`eav139-b3-p2`, which PASSed their own equivalence, are **SUPERSEDED, not admitted**: no later step reads them, and they
are not evidence for any EAVAIL139 result.
