# EAVAIL139 order 3 (A9 generator grids at 139.57): scoping note for v2 planning (ibu-chi, 2026-12-06)

Accepted by the director on 2026-12-06. Step (1), the stat-only atime listing, runs now rather than in v2, because of
the purge risk (the director, 2026-12-06). Steps (2)-(5) are v2 work, after #1771 and the P fix.

The director, DECISION-20261206 ruling 3: order 3 is unbound, ibu-chi owns it, and the note is due by 2026-12-07T06:00Z.
**Owner since 2026-12-11: the limitation-resolver lane (LR).** The director moved order 3 and STEP 2k from ibu-chi to LR on
2026-12-11; see `ORDER3-PREMISES-20261211.md` for the premises receipt.
Under ruling 1 it is v2 work, rebuilt together with the core chain.

## What order 3 is
- Declaration §2 (`v1-declaration/EAVAIL139-V1-DECLARATION.md`, order 3 row): login, "A9 generator grids, including
  NuWro re-flattened and the GENCMP arms | raw samples fenced | 0 | 15-140 s per build".
- Its consumers:
  - order 4's Stage G and its diagnostics (generator comparisons);
  - F1, Option F's precondition, which runs only after order 3 because it needs A9's GENIE v3 conversion at 139.57
    (declaration §2, "F1 has left the core");
  - PV 2k ("3 done");
  - RE-1 2i ("3 done");
  - C-PUBLISH's generator rows, now all LABEL-135.

## What changes, by generator (traced to the line that computes E_avail, at main 8aaa17b5)
| arm | code path | where E_avail is computed | needs at 139.57 |
|---|---|---|---|
| GENIE CV / MEC | `3d-unfolding/genie/gen_to_xsec5d.py:88-99` `EAVAIL_CPP` over the gst final-state arrays (`nf`, `pdgf`, `Ef`) | per event, from the raw gst | **a rebuild only.** The constant is `g3d.MASS_PI_PM = 0.13957` (`genie_to_xsec3d.py:42`), already at 139.57 on main |
| GiBUU | `gen_to_xsec5d.py:259-300`, from the raw text final states (pid/charge/E) | per event, from the raw files | **a rebuild only.** `gib3d.MASS_PI = 0.13957` (`gibuu_to_xsec3d.py:53`) |
| NuWro | `gen_to_xsec5d.py:209-246` reads the precomputed `eavail` branch of the flattened `nuwro_obs` tree | at flatten time, in `nuwro_to_flat_5d.C:44,65` (`MPI = 0.13957` on main) | **re-flatten first**, from the raw `treeout` files, then rebuild |
| Tune v1 | `s5p_mc_truth_pred.py --npz A1` | from A1's MCgen E_avail column (already 139.57) | a rebuild on A1 (U-A's input, fetched and accepted) |
| fluxfix reweight/supplement | `gen5d_flux_reweight.py`, `gen5d_flux_supplement.py`, with the RECORDED phi_t (sha-checked); `phi-t` is EXCLUDED | on the grids above | rerun on the new grids. The NuWro supplement (`gen5d_fluxfix/supp/nuwro`) also needs a re-flatten of `nuwro_supp.root` |

## Real-input premises (the P lesson: each premise cites a real receipt or a real-input read)
1. **The GENIE gst carries `nf`/`pdgf`/`Ef`.** Evidence: the September builds from these exact files, whose products
   are on pscratch (`gen5d/`, `mnvtune_v1_xsec5d.npz` bf7bd278; 12-01 inventory). The constant change touches no
   branch read. STATUS: supported by a real run at 135. A binding should cite that product's `meta.json`.
2. **The GiBUU raw text has the pid/charge/E columns.** The same evidence: the September builds. STATUS: supported.
   The 80 GiBUU task dirs were listed but not descended in the 12-01 inventory, so their per-file hashes are a binding
   precondition.
3. **The NuWro re-flatten needs the NuWro UPS env** (`NUWRO_FQ_DIR/bin/event1.so`, `nuwro_to_flat_5d.C:19-20`) **and
   the raw `nuwro_p{1..8}.root`.**
   - The raw files exist: about 310 MB each, sha in the 12-01 inventory, mtimes 2026-06-08.
   - The September flatten ran: `nuwro_flat5d/flat5d_p*.log`, 260 B each, mtimes 2026-09-26.
   - STATUS: PARTLY SUPPORTED (2026-12-06). The environment is CVMFS UPS NuWro v21_09_1, e20-debug build: the two
     `gen5d/code/nuwro_home_dbg/{bin/nuwro,data}` links point at
     `/cvmfs/larsoft.opensciencegrid.org/products/nuwro/v21_09_1/Linux64bit+3.10-2.17-e20-debug/...`
     (`hpss/receipts/hpss-20261206d`, links.txt; created by `3d-unfolding/genie/setup_nuwro.sh:42-45`). Which host ran
     the September flatten is still in the flat logs, which are now archived (below) and still to be read.
4. **Tune v1 on A1.** The cv read (#1770) shows A1's 2801 legacy rows carry -9999 in MCgen q3 and W (cols 3 and 4),
   never in E_avail. A histogram over the fine edges drops them, exactly as for the 135 original, which holds the same
   rows. STATUS: to confirm in `s5p_mc_truth_pred.py`'s binning code (out-of-range handling) before binding.
5. **GENCMP raw samples** (`fd/gencmp{,-e}/INPUTS.sha256`, 313 lines) are not in the 12-01 inventory (its README:
   "Not in the list"). They are needed only if Stage G's GENCMP arms are remade from raw. STATUS: OPEN, scope with
   Stage G's owner.

## Fence and purge
- **Read set:** all pscratch (`3d-unfolding/genie/`, `s5p-20260926/gen5d*`, `eav139-b1-run2/out/`), so login is
  allowed. No CFS. Each path is to be tested against cov2d's 36 protected paths (EQUAL/UNDER/ABOVE) and the atime files
  before any connect.
- **PURGE:** the raw A9 samples' mtimes are 68-188 days old (binding3:150, and the 2026-06-08 NuWro raws above).
  pscratch purges by atime after 56 days, and O_NOATIME reads do not refresh atime. A stat-only atime listing of
  every order-3 input is the first step of any binding. Anything within 7 days of the window gets staged first, under
  the same rule as U1's PURGE-AGE gate.
- **Cost:** 0 node-h (login, 15-140 s per build per the declaration). The NuWro re-flatten adds 8 short ROOT runs plus
  the supplement. Their wall time comes from the flat logs once read.

## Step (1) now: the stat-only atime listing (`eavail139_order3_atime.py`)
- One fenced login connect. It lists directories and lstat()s entries, and opens no file. Links are recorded and not
  followed.
- Roots: the 12-01 inventory's A9 entries (the five genie files, `work_nuwro_p1..8` at depth 1, `work_gibuu_arr` at
  depth 2), plus `gen5d` and `gen5d_fluxfix` at depth 2 (the September flat logs and the meta.json files, existence
  and size only), plus A1.
- cov2d's 36 protected paths are embedded and pinned by sha (8573f1f7). Any EQUAL, UNDER or ABOVE relation refuses
  before anything is touched.
- cov2d's fence (2026-12-06), the director's choice (a): before any listing, every root must satisfy
  `os.path.realpath(root) == root` (no symlinked component), and the 36-path relation check also runs on each
  realpath; otherwise exit 3. Listing a directory moves that directory's own atime (readdir), never a file's.
- It flags every regular file whose atime age is at least 49 days (the 56-day window less 7) or at least 56 days.
- Tests: `test_eavail139_order3_atime.py`, 10 tests. Mutants: `mutants_eavail139_order3_atime.py`, 12/12 killed (the
  first pass was 10/11; an atime-versus-mtime test gap was fixed).
- Launch, after the director's GO and cov2d's ack:

```
OUT=/Users/josephbailey/eavail139-draft/order3/connects/atime-<date>
ssh -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 saul.nersc.gov 'ulimit -v 2097152 && env -i PATH=/usr/bin:/bin HOME=/tmp nice -n 19 /global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 -I -B -' < eavail139_order3_atime.py > "$OUT/atime.json" 2> "$OUT/atime-err.txt"; echo $? > "$OUT/rc.txt"
```

## HPSS cover of the A9 inputs (committed records only)
- The committed HPSS archives hold the 135 PRODUCTS only:
  - `gen5d_fluxfix/{genie_cv,genie_mec,nuwro_cv}_xsec5d_full.npz` and `gibuu_cv_xsec5d_fluxfix.npz`
    (`fd/gencmp-e/rerun1/hpss/htar_files.txt`, `fd/gencmp-e2/{run1,rerun1}/hpss/`);
  - `gen5d/mnvtune_v1_xsec5d.npz` (the same, and `fd/receipts-ct/preserve/decl1.out`).
- None of those records lists a raw input: the genie gst files, `xsec_graphs.root`, the flux files,
  `work_nuwro_p*/nuwro_p*.root`, the `work_gibuu_arr` task files, `nuwro_flat5d/*` or the fluxfix supplements.
- Losing a raw input to the purge would therefore mean regenerating it.
Search: git grep -E 'genie_mefhc_(cv|mec)_ALL\.gst\.root|work_nuwro_p[1-8]|work_gibuu_arr|nuwro_flat5d|gen5d_fluxfix|mnvtune_v1_xsec5d|xsec_graphs|flux_mefhc_numu' over paths matching *hpss*, *htar*, *HPSS*, *preserv*, *PRESERVE* @ 339c4489

## The A9 raws are on HPSS (2026-12-06, accepted by the director)
- `/home/j/josephrb/mnv-eav139-a9-hpss-20261206/eav139-a9-raw-20261206d.tar`, 7,463,485,440 bytes: 353 regular files
  (7,463,207,179 content bytes). The tar stream's sha256 is
  `3352e242623695d8329300e313b89e74b4b3506e9e62795e4624bf71d3d9098a`.
- How it was checked: the put and read-back streams have the same sha; the member list equals the file list; a
  31-file sample was retrieved, and each file equals its manifest line.
- Receipt: `hpss/receipts/hpss-20261206d/` (commit `a4e06f65`), including the per-file manifest `pinned.sha256` and
  links.txt (2 in-root links to /cvmfs, recorded and not archived).
- It took four connects. Three earlier ones stopped safely before any archive was written:
  - dtn01 has no htar on a non-interactive PATH;
  - links at depth 3, which the depth-2 atime listing had missed;
  - htar is user-blocked on login nodes (probe `0b88b68c`).
  Rev 3 is a GNU tar stream piped to `hsi put -`.

## Proposed v2 sequence
1. A stat-only listing (atime/mtime/size): one login connect, fenced. DONE (receipts/atime-20261206), and the
   raws were archived on HPSS (above).
2. Read the September flat logs and gen5d `meta.json` files, to close premises 1-3.
3. Confirm premise 4 in code.
4. Bind order 3: NuWro re-flatten, then the GENIE/GiBUU/NuWro/Tune v1 rebuilds, then fluxfix. Each product is
   hash-recorded and committed unread.
5. Then F1, PV 2k and RE-1 2i, with the core chain.
