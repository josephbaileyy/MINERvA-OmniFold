# EAVAIL139 order 3: the premises closed from committed records (limitation-resolver, 2026-12-11)

**Ruling:** the director, 2026-12-11. Order 3 and step 2k move to limitation-resolver from ibu-chi. The director also
asked to settle the NuWro host question (P3) first.
**Governs:** `ORDER3-SCOPING.md` §"Real-input premises" P1-P5, and its proposed v2 sequence, steps (2) and (3).
**Method:** every premise below is closed from a committed real receipt or from committed code. No NERSC connect was
made, and none is needed for steps (2) and (3).

| premise | status | evidence (committed) |
|---|---|---|
| P1: the GENIE gst carries `nf`/`pdgf`/`Ef` | **SUPPORTED** by a real 135 build | `state/s5p/gen5d/gen5d-build.json` (`gen5d-build/v1`, code export of `81d94a95`): the genie_cv build read `genie_mefhc_cv_ALL.gst.root`, 2,000,000 events, 938,141 in the grid, with per-axis range accounting including `eavail`. Its `meta_json_sha256` `bd330251…` equals the archived `s5p-20260926/gen5d/genie_cv_xsec5d.meta.json` in the HPSS manifest `hpss/receipts/hpss-20261206d/hpss-stdout.txt`. The 139.57 rebuild changes no branch read: the constant is `g3d.MASS_PI_PM` (ORDER3-SCOPING, table row 1) |
| P2: the GiBUU raw text has pid/charge/E; the per-file hashes are a binding precondition | **SUPPORTED; the precondition is MET** | the same build record's gibuu_cv entry. The per-file sha256 of all 80 `work_gibuu_arr` files are in `hpss-20261206d/hpss-stdout.txt` (the A9 raw tar's manifest, `3352e242…`). The binding pins them from there |
| P3: the NuWro re-flatten needs the NuWro UPS env and the raw `nuwro_p{1..8}.root` | **CLOSED: it runs in a compute job and reproduces the September flatten bit for bit** | see P3 below |
| P4: Tune v1 on A1, with the −9999 q3/W legacy rows | **CONFIRMED in code** | see P4 below |
| P5: GENCMP raw samples | **OPEN, and off the 2k path** | needed only if Stage G's GENCMP arms are remade from raw. PV 2k consumes the four A9 grids (tune_v1, genie_mec, nuwro, gibuu: `pv-ladder/tasks.tsv:26-31`), not GENCMP. To be scoped with Stage G's owner before order 4 |

## P3: the NuWro host

**The record:** MP-3b job `60022605`, `phase1/mp3b/logs/mp3b-60022605.out`.
- **Where:** compute node `nid004146`, 2026-10-20T03:19:35Z.
- **Environment:** it sourced `setup_nuwro.sh` (`15007d6f…`, the same file as main's `3d-unfolding/genie/setup_nuwro.sh`
  today). The NuWro binary was CVMFS `nuwro/v21_09_1/Linux64bit+3.10-2.17-e20-debug`.
- **What it ran:** `nuwro_to_flat_5d.C` at `01e89fb2…`, the September macro (`gen5d-build.json` `code.files`), on:
  - the raw `work_nuwro_p1/nuwro_p1.root` (`4707a56f…`);
  - the supplement `nuwro_supp.root` (`81de8415…`).
  It logged `[parity] flat rc=0/0`.
- **Result:** `phase1/mp3b/runA/out_r2/build_k0/mp3b_build.json` `C1_converter`. Both re-flattened files equal the
  frozen September files, branch by branch, BITWISE:
  - `nuwro_flat5d_p1.root` `385d5ba6…`: 250,000 entries;
  - `nuwro_supp_flat5d.root` `2a4ad552…`: 100,000 entries;
  - in both, the twelve branches (`cc pt pz eavail W weight Enu Q2 q0 q3 dyn hitnuc`) are equal and `pass` is true.
- **Timing:** the job's steps started at 03:19:44Z, and the parity flatten of both files had ended by 03:20:49Z,
  within 65 s.
- **Not inherited from this job:** its NuWro *generation* steps (H_main, H_supp) aborted with rc 134. Order 3 does not
  generate events; it re-flattens the recorded raws. The flatten is ROOT plus NuWro's `event1.so`, and it succeeded.

**Consequence for the binding:**
- The re-flatten runs as ONE short compute job in the same environment, not on login. Declaration §2 lists order 3 as
  login at 0 node-h.
- Cost: 8 raws plus the supplement at that rate (at most about 33 s per file) is under 10 min. One debug-QOS node for under 0.25 node-h.
- Whether login has the env stays untested, and the binding does not depend on it.
  <!-- absence-ok: scoping statement about where the job runs (compute, not login); it claims no missing result -->
- **The ~6 h risk named on 2026-12-11 is retired.**
- The 139.57 macro is main's `nuwro_to_flat_5d.C` (`f4d79dac…`; `MPI = 0.13957` at `:44`, changed only in the constant
  by `2953727f`, whose parent's macro is `01e89fb2`). The job's C-NULL control is to run the 135 macro (`01e89fb2`) on the same raw in the same job and
  require bitwise equality with the frozen September file. MP-3b showed that equality holds.

## P4: −9999 rows

`nd-unfolding/s5p_mc_truth_pred.py:41-45` builds the truth prediction with `np.histogramdd(samp, bins=edges,
weights=w)`. The sample is masked by `pass_truth` alone. `numpy.histogramdd` drops a sample with any coordinate
outside `[edges[0], edges[-1]]`. So A1's 2801 legacy rows, with −9999 in MCgen q3 and W (ORDER3-SCOPING P4; #1770), fall out of every
cell. That is the same treatment as the 135 original, which holds the same rows.

## The v2 sequence after this record

ORDER3-SCOPING steps (2) and (3) are DONE by this record. Step (4), binding order 3, is next:
- the NuWro re-flatten as one compute job (above), with its C-NULL control;
- the GENIE CV/MEC, GiBUU and Tune v1 rebuilds, then fluxfix, on login;
- each product hash-recorded and committed unread.
Then 2k: PV prep from the new grids, then J1/J5, which are the model spread (B) package's six rows at 139.

## Correction (2026-12-11, LR, while writing the order 3 binding)

"Whether login has the env stays untested" (under P3) is wrong. `state/s5p/gen5d/README-gen5d-build.md:152-153`
records that the September work, the NuWro re-flatten included, ran single-core on login nodes, "about 30-60 s per
file in the NuWro UPS env". So login ran that environment in September; MP-3b's 2026-10-20 compute run is the most
recent bitwise check. P3's verdict (CLOSED) and its consequence (one short compute job) are unchanged: the director
required compute and a declared deviation (`../binding-order3/ORDER3-BINDING.md` §0).
<!-- absence-ok: this paragraph withdraws an earlier absence claim (it quotes it to correct it); it asserts no absence -->

## Correction 2 (2026-12-17, LR, after job 63352965)

P3 above says the C-NULL control should "require bitwise equality with the frozen September file". That is wrong as
stated. MP-3b's C1 compared the twelve branches (`np.array_equal`) and `nTotal`, not the file bytes, and MP-3b's own
re-flattened files had other file digests (`state/measurement-paper/phase1/mp3b/runA/gen/output_sha256.txt:61-62`:
`bfb84479…` vs the frozen `385d5ba6…`). The order 3 job that compared whole-file digests failed for that reason
(`../binding-order3/receipts/fetch-r7-20261217T093524Z/DIAGNOSIS.txt`). P3's verdict, that the re-flatten runs and
reproduces the September trees in a compute job, stands as "branch for branch, by C1". The control is now C1
(`../binding-order3/ORDER3-BINDING.md` §19).

