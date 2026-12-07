# File inputs for the per-event ensemble rerun

Evidence is pinned to `371679058658acd8f957484ccf082ffcd0c4abe4`. The inventory records application data and configuration reads for the named producer classes and the upstream dumps explicitly routed by the work order. It counts each `(class, input_path)` once. `producer_read` cites the reader or the call into a reader. `path_evidence` cites a representative task row, launch line, report or input manifest for the path. Shared inputs can appear in multiple classes.

`filesystem` describes the producer's recorded operand. `off_scratch_copy` describes a committed archive member, a matching CFS copy, or a tracked blob. A whole-file SHA-256 match permits a differently named copy. A verified archive receipt and exact member inventory support an HPSS copy. Hashes of arrays inside files, same-name files from other campaigns, and archive plans alone provide no copy credit. The inventory uses `unrecorded` independently for bytes and SHA-256. Git-blob citations give values measured from the pinned object. This is a local record review. Current storage availability awaits a restore or a direct observation.

Lane A owns the inventory. The director can review the two files against the pinned receipts. The decision is which operands need a preservation or regeneration route before the rerun. The terminal deliverable is a validated table and an itemized set of unresolved storage routes. This work used local document inspection only, with no cluster or independent review budget.

## File families

- **S1 statistical and seed inputs.** Study N and S1's seed jobs read the same nominal 5D event and background files. Seed values come from task arguments. The assembly separately reads the central product, 50 set-A replicas, 80 recast seed products, 175 universe products and ten historical lateral unfolds. The report explains why the assembly JSON lists only the 20 set-A replicas reused by the seed block. See `S1-DECLARATION.md:125-135` and `S1-REPORT.md:217-244` under the S1 source directory.
- **S1 flux and detector.** The integrated-universe ROOT file is 6,396 B and has its full SHA-256 in the stage-flux receipt. It is a distinct input from the 5,143 B baseline `--mcfile`, whose CFS copy carries the same source digest. The vertical bank and detector dump members come from the verified 734-file S1 preserve tar. The detector dumper uses the background-aware merged ROOT file. The original nominal NPZ dumper used the non-background-aware merged ROOT file, with its own HPSS listing. See `S1-PRESERVE-REPORT.md:60-64`, `FD-CT-5B-INPUTS.md:22-27` and `FD-CT-RETENTION.md:63-65` in the S1 source directory.
- **Lateral shifts and response.** `s2-dump-tasks.tsv:3` binds the `BeamAngleX_0` merged file. Its source SHA-256 equals the CFS copy's digest in the Stage B copy receipt. The other nine active-universe source ROOTs have the same kind of CFS receipt. The ten s5p lateral unfold pairs use `s3-latunfold-tasks.tsv`. The MP-1 families are distinct. Each of the ten shifted MP-1 `lat_<variant>.npz` files and `lat_zero.npz` is read with its matching `_bkg.npz` by the real-data R unfold that writes `mp1s1_<variant>_b-_j-.npz`. `measurement-paper/phase1/mp1/mp1_s1_tables.py:43-58` names the readers. The 3b response closures also read `lat_zero.npz` as the response, and the shifted dumps as pseudo-data. All 22 MP-1 dumps are members of the verified 3b HPSS tar. The MP-1 merged ROOT files have a separate retention disposition. See `FD-CT-PRESERVE-REPORT.md:25-49` and `FD-CT-RETENTION.md:29-39,61-65`.
- **5B run periods.** The 5B steps name the four staged flux ROOT files, four merged ROOT files, and each period's NN, lateral and background dumps. The period unfold reads its check receipt then opens the lateral and background arrays pinned there. The archive contains the four merge JSON receipts and the ALL lateral pair. The ALL NN dump matches the archived ALL lateral NPZ by whole-file SHA-256. The 5B report expressly scopes the scratch retention of the period merges and remaining dumps. See `FD-CT-5B-REPORT.md:80-93,228-235` and the committed `check_{ALL,PA,PB,PC}.json` records.
- **Model vertices and pseudo-data.** W1 is the NuWro/GENIE E_avail shape ratio. W2 is the GENIE MEC/CV (E_avail,W) ratio. W3 is the NuWro/GENIE (p_T,p_parallel,E_avail) ratio. The W1–W3 readers in the table are invoked by `s5e_candidate.py`, which forwards to `s5n_pseudo.py`. GiBUU's E_avail ratio also occurs in s5n's own launch table. A7 reads committed hypothesis/alternative JSONs. A fine hypothesis opens the embedded `rho_npz.path` and checks its digest. The embedded generator `num`/`den` paths and alternative input provenance describe how the ratios were built. The inventory separately records generator NPZs when the PV ratio builder reads those files.
- **PV ladder.** The ladder tasks expand by rung and vertex, including declared fallback jobs. Operand pins come from `config.json` and `prep-SHA256SUMS`. The HPSS receipt for 2026-11-12 verifies every member of the 36-file prep and 30-file product groups. The gate markers are launcher operands. A fallback gate marker denotes a conditional input.
- **Like-for-like toys.** The SF1 manifest declares bank-member SHA-256s and separately verifies the six GEANT truth-denominator references. The LL5D launch also names the pins JSON, the derived flux table, the original constraint text, and the two F1 bridged truth ratios. The two sealed gate-2 clip-prep NPZs are read by the clipmean pilot and clipcheck. Their receipt gives sizes and digests, and `LL5D-BINDING-3.md:106-107` explicitly excludes sealed clip-prep files from that archive. Their contents were not opened for this inventory.

## Searches

Operand discovery used `git ls-tree -r --name-only` and `git show` on the pinned commit. For a TSV, each non-comment line was split into argv fields. For the bank the read-site filename templates were expanded against the committed SHA-256 inventory and LL5D pins. For JSON, the relevant input fields were joined by path and SHA-256 to the archive manifests and receipt reports. Only the ten active-universe ROOTs were matched by the paired Stage B source/destination manifest and its copy log. The two identically named 5D inputs with and without `_bkgaware` were checked separately.

Search A used the following commands to look for additional evidence for the `none` rows. The pattern list uses the recorded path, basename, and recorded SHA-256 for each row. Review the candidate lines against the archive membership and verification record before assigning copy credit. Exclusions were applied to committed paths before content reads. The search paths cover the repository's orchestration records, release preservation, reproduction and producer trees.

```sh
base=371679058658acd8f957484ccf082ffcd0c4abe4
out=docs/orchestration/state/ensemble-inputs-inventory-20261207
lane=/Users/josephbailey/codex-lane-a
inventory_search() {
  args=()
  while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do
    args+=("$1")
    shift
  done
  shift
  git grep "${args[@]}" "$base" -- "$@" ':(exclude,glob)**/*ibu-coverage*' ':(exclude,glob)**/*ibu-coverage*/**' ':(exclude,glob)**/*ibucov*' ':(exclude,glob)**/*ibucov*/**' ':(exclude,glob)**/*cov2d-*' ':(exclude,glob)**/*cov2d-*/**' ':(exclude,glob)**/*COV2D*' ':(exclude,glob)**/*COV2D*/**' ':(exclude,glob)**/*T2A*' ':(exclude,glob)**/*T2A*/**' ':(exclude,glob)**/*G2R*' ':(exclude,glob)**/*G2R*/**' ':(exclude,glob)**/*REGRADE*' ':(exclude,glob)**/*REGRADE*/**' ':(exclude,glob)**/*readout-bulk*' ':(exclude,glob)**/*readout-bulk*/**' ':(exclude,glob)**/*auth.json*' ':(exclude,glob)**/*auth.json*/**' ':(exclude,glob)**/*[Tt]oken*' ':(exclude,glob)**/*[Tt]oken*/**' ':(exclude,glob)**/*[Cc]redential*' ':(exclude,glob)**/*[Cc]redential*/**' ':(exclude,glob)**/*[Pp]rivate[Kk]ey*' ':(exclude,glob)**/*[Pp]rivate[Kk]ey*/**' ':(exclude,glob)**/*.ssh*' ':(exclude,glob)**/*.ssh*/**' ':(exclude,glob)**/*.aws*' ':(exclude,glob)**/*.aws*/**' ':(exclude,glob)**/*[Kk]eychain*' ':(exclude,glob)**/*[Kk]eychain*/**'
}
awk -F '\t' '$9=="none" {print $3; n=split($3,a,"/"); print a[n]; if ($6!="unrecorded") print $6}' "$out/INPUTS.tsv" | sort -u > "$lane/.task1-needles.txt"
inventory_search -I -n -F -f "$lane/.task1-needles.txt" -- docs/orchestration publication/release reproduction nd-unfolding measurement-paper 2d-unfolding 3d-unfolding > "$lane/.task1-hits.txt"
git ls-tree -r --name-only "$base" | rg -v 'ibu-coverage|ibucov|cov2d-|COV2D|T2A|G2R|REGRADE|readout-bulk|(^|/)(\.ssh|\.aws|auth\.json|[^/]*[Tt]oken[^/]*|[^/]*[Cc]redential[^/]*)(/|$)' | awk -F/ 'NR==FNR{wanted[$0]=1;next} $NF in wanted' "$lane/.task1-needles.txt" - > "$lane/.task1-blobs.txt"
rg -i '(/global/cfs/|\bhpss\b|HTAR: [av]|hsi |sha256sums\.active|INVENTORY\.sha256|/archive/|\.tar[#./ ])' "$lane/.task1-hits.txt" > "$lane/.task1-copy-hits.txt"
wc -l "$lane"/.task1-{needles,hits,blobs,copy-hits}.txt
```

Source paths for the primary evidence checks were read using the following commands from the worktree root. `git show` operands were the allowed committed paths selected by the lists. One-based locations in the TSV correspond to the pinned files.

```sh
m=docs/orchestration/state/measurement-paper/5d-community-20261024
s=docs/orchestration/state
for f in "$m/s1/tasks-pilot.tsv" "$m/s1/tasks-prod.tsv" "$m/s1/tasks-seed.tsv" \
         "$m/s1/PRESERVE-INVENTORY.sha256" "$m/S1-PRESERVE-REPORT.md" \
         "$m/fd/receipts-ct/preserve/INVENTORY.sha256" "$m/FD-CT-PRESERVE-REPORT.md" \
         "$m/fd/receipts-ct/5b/5b-inputs-steps.tsv" "$m/fd/receipts-ct/5b/run/preserve/INVENTORY.sha256" \
         "$m/FD-CT-5B-REPORT.md" "$m/FD-CT-RETENTION.md" "$m/LL5D-BINDING-3.md" \
         "$s/s5p/s2-dump-tasks.tsv" "$s/s5p/s3-latdump-tasks.tsv" "$s/s5p/s3-latunfold-tasks.tsv" \
         "$s/s5e/cand-assess-tasks.tsv" "$s/s5p/prod/spec.json" \
         nd-unfolding/pv-ladder/config.json nd-unfolding/pv-ladder/tasks.tsv nd-unfolding/pv-ladder/prep-SHA256SUMS; do
  git show "$base:$f" | nl -ba
done
inventory_search -n -E 'np\.load|read_text|read_bytes|open\(|TFile\.Open|load_inputs|load_json|load_fine_rho' -- \
  nd-unfolding/s5p_universe.py nd-unfolding/s5p_numerics.py nd-unfolding/s5p_nullexp.py \
  nd-unfolding/s5n_pseudo.py nd-unfolding/s5p_input_dumps.py nd-unfolding/s5p_truths.py \
  nd-unfolding/pv-ladder/pvl_unfold.py nd-unfolding/ll5d_b.py nd-unfolding/ll5d.py
```

## Counts

| Producer class | Rows | With a recorded copy | `none` |
| --- | ---: | ---: | ---: |
| `S1_assembly` | 324 | 324 | 0 |
| `S1_detector_dump` | 3 | 2 | 1 |
| `S1_flux_universes` | 404 | 403 | 1 |
| `S1_lateral_shifts` | 65 | 34 | 31 |
| `S1_model_vertices` | 28 | 24 | 4 |
| `S1_other_universes` | 303 | 303 | 0 |
| `S1_response` | 26 | 26 | 0 |
| `S1_run_periods` | 42 | 29 | 13 |
| `S1_shared_dumps` | 4 | 3 | 1 |
| `S1_statistical_replicas_and_seeds` | 2 | 2 | 0 |
| `ll5d_b` | 704 | 701 | 3 |
| `pvl_unfold` | 34 | 25 | 9 |
| `s5n_pseudo` | 6 | 6 | 0 |
| `s5p_nullexp` | 742 | 742 | 0 |
| **Total** | **2,687** | **2,624** | **63** |

## NO OFF-SCRATCH COPY

Each row below uses Search A. The final column gives the additional source check where applicable. `none` means the allowed committed records searched did not establish a copy of the bytes. The two J2/J3 gate blobs found by basename belong to the later RSN run. The 5B ROOT-name hits in the preserve inventory are merge JSON sidecars. The A9 reference to the LL5D flux table is in a protection list. The LL5D flux table and the S1 integrated flux ROOT are separate artifacts.

| Class | Input path | Bytes | Additional check |
| --- | --- | ---: | --- |
| `S1_detector_dump` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root` | 171,117,093,365 | `FD-CT-RETENTION.md:64-74` and 2026-12-01 inventory. The documented HPSS member is the non-bkgaware merge. |
| `S1_flux_universes` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root` | 6,396 | Stage-flux receipt, S1 preserve and Stage 0 manifests, and Git tree. The 2D dump baseline is a different ROOT file. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_em_m1.root` | 4,841,248,446 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_em_p1.root` | 4,841,306,646 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_meson_m1.root` | 4,841,200,503 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_meson_p1.root` | 4,841,357,201 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_other_m1.root` | 4,841,258,485 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_other_p1.root` | 4,841,297,915 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_proton_m1.root` | 4,841,244,620 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_proton_p1.root` | 4,841,310,559 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_xtalk_m1.root` | 4,841,265,824 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_xtalk_p1.root` | 4,841,291,202 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_zero.root` | 4,841,279,899 | `FD-CT-RETENTION.md:29-39,63` and the 42-member 3b HPSS inventory. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleX_0.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleX_0_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleX_1.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleX_1_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleY_0.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleY_0_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleY_1.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_BeamAngleY_1_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_MuonResolution_0.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_MuonResolution_0_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_MuonResolution_1.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_MuonResolution_1_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINERvA_0.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINERvA_0_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINERvA_1.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINERvA_1_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINOS_0.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINOS_0_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINOS_1.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_lateral_shifts` | `/pscratch/sd/j/josephrb/s5p-20260926/lateral/lat_Muon_Energy_MINOS_1_bkg.npz` | unrecorded | S1 preserve, SF1 and Stage 0 manifests, and the s5p archive inventory. The ten fine-grid unfold products are distinct files. |
| `S1_model_vertices` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/of_inputs_3d.npz` | 1,131,573,395 | RE-1 pinned operand/central receipts and PV prep/product archive membership. |
| `S1_model_vertices` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/p3.npz` | unrecorded | RE-1 pinned operand/central receipts and PV prep/product archive membership. |
| `S1_model_vertices` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/of_inputs_4d.npz` | 1,341,266,457 | RE-1 pinned operand/central receipts and PV prep/product archive membership. |
| `S1_model_vertices` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/p4.npz` | unrecorded | RE-1 pinned operand/central receipts and PV prep/product archive membership. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PA.npz` | 799,215,024 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PA_bkg.npz` | 14,310,842 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PB.npz` | 478,955,123 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PB_bkg.npz` | 8,936,843 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PC.npz` | 270,149,780 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PC_bkg.npz` | 5,363,360 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/nn_PA.npz` | 799,215,024 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/nn_PB.npz` | 478,955,123 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/nn_PC.npz` | 270,149,780 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_ALL_zero.root` | 4,841,279,316 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_PA_zero.root` | 2,489,987,585 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_PB_zero.root` | 1,500,873,366 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_run_periods` | `/pscratch/sd/j/josephrb/fd-ct-5b-20261030/merged/runEventLoopOmniFold_5D_PC_zero.root` | 850,424,490 | `FD-CT-5B-REPORT.md:228-235` and the 51-member 5B HPSS inventory. |
| `S1_shared_dumps` | `/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/runEventLoopOmniFold_5D_MEFHC.root` | 4,825,716,683 | Pinned s5c dump task, retention records and Git tree. |
| `ll5d_b` | `/pscratch/sd/j/josephrb/fd-1b-staged-20261102/stage1/in/flux_universes.npz` | unrecorded | Staged-flux receipt and LL5D/late retention manifests. A9 protected it in place. |
| `ll5d_b` | `/pscratch/sd/j/josephrb/ll5d-gate-2-ar23-20261110/gate-ar23.clipprep.npz` | 535,686,808 | `LL5D-BINDING-3.md:106-107` and the corresponding gate-2 receipt. |
| `ll5d_b` | `/pscratch/sd/j/josephrb/ll5d-gate-2-g18-20261110/gate-g18.clipprep.npz` | 535,686,808 | `LL5D-BINDING-3.md:106-107` and the corresponding gate-2 receipt. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/bkg_3d.npz` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/3d/of_inputs_3d.npz` | 1,131,573,395 | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/bkg_4d.npz` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/methods-paper/re1-20261022/out/4d/of_inputs_4d.npz` | 1,341,266,457 | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/F.ok` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J2.ok` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J3.ok` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J4.ok` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |
| `pvl_unfold` | `/pscratch/sd/j/josephrb/pv-ladder-20261024/gates/J5.ok` | unrecorded | RE-1 input hashes and PV prep/product archive membership. Launcher gates are per-run checks. |

Across the 61 distinct paths above, 31 have recorded byte counts totaling 245,548,906,868 B. The total is by path. It includes each path of the 5B NN/lateral equal-digest pairs and excludes rows with unrecorded sizes.
