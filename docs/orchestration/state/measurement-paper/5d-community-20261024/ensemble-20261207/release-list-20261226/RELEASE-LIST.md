# Where the files behind version 2's printed numbers lie: 26 December 2026

**In short**
- **Every file behind a printed number now exists in two verified places, except five small ones.** Two tries to upload them broke off on 26 December. That rests until after the release, which doesn't wait for them (the director).
- **The copy of the 62 input files (#2920) is done and good:** 62 of 62 have the accepted size and sha256 in the project folder. One line for each file is below.
- **The permanent copies:** rows 1 to 5 and version 2's new runs are done (27 December). The order, the results and the director's decisions of 26 December are at the end.

Made from records. At home the generator files and the event file of the central value were also checked against their sums on 26 December. Nothing was connected to.

**Rule (director, 24 December):** every file behind a printed number needs two verified places, here and on scratch at NERSC. A checked copy in the project
folder at NERSC, or for small home-made files the repository on GitHub, also counts as the second place. The per-event weights don't count.

- **Home** is `/home/agent/ibu-chi-data/copyhome/<set>-<UTC>/unpacked`. **Scratch** is `/pscratch/sd/j/josephrb/`.
- **Record:** `ensemble-20261207/copyhome-20261222/receipts/<set>-<UTC>/` and `receipts/UNPACKED-20261222.md`. Every file was compared with its sha256 after unpacking.
- **Last access on scratch:** no record has it for any file. The column "written" gives what is known instead.

## In two places

| class | files | bytes | home (set) | scratch | written |
|---|---:|---:|---|---|---|
| central value, its weights and event table | 3 | 1,347,466,379 | central-20261222T053427Z | ensemble-refree-leg-20261211 | 11 Dec |
| set A, batch 1 | 100 | 37,146,418 | v2members-20261222T115224Z | ensemble-arraysa-setA139-20261222T091021Z | 22 Dec |
| set A, batch 2 | 1,280 | 475,485,736 | v2b2-20261222T222434Z | ensemble-arraysa-setA139b2-20261222T150600Z | 22 Dec |
| set A, batch 3 | 1,280 | 475,493,711 | v2b3-20261222T222745Z | ensemble-arraysa-setA139b3-20261222T165400Z | 22 Dec |
| set A, batch 4 | 1,340 | 497,775,239 | v2b4-20261223T003138Z | ensemble-arraysa-setA139b4-20261222T200502Z | 22 Dec |
| training seeds | 160 | 59,436,930 | v2members | ensemble-arraysa-seeds139-20261219T223544Z | 19 Dec |
| shifted inputs (laterals) | 20 | 7,425,280 | v2members | ensemble-arraysa-laterals139-20261218T142603Z | 18 Dec |
| universes | 350 | 130,031,560 | v2members | ensemble-arraysa-universes139-20261221T031354Z | 21 Dec |
| detector response | 22 | 8,163,922 | v2added-20261222T125204Z | ensemble-arraysa-cresp139-20261222T060231Z | 22 Dec |
| run periods, central values | 6 | 2,214,267 | v2added | ensemble-arraysa-periods139-20261219T061733Z | 19 Dec |
| run periods, replicas | 30 | 2,671,817 | periods139r-20261223T002924Z | ensemble-arraysa-periods139r-20261222T215543Z | 22 Dec |
| run periods, 2D unfoldings | 36 | 2,188,824 | period2d-20261222T100615Z | 2d-closeout-period-unfold-20261014 | by 16 Oct |
| run periods, playlist term and others | 5 | 1,870,073 | run5a-20261222T095516Z | five folders, two of them from September and October | 27 Sep to 11 Dec |
| truths of the periods, fine grid | 4 | 859,578 | ptruth-20261222T090537Z | eav139-u1b | 13 Dec |
| model spread | 36 | 5,942,216 | ms139-20261222T045637Z | ensemble-ms139-20261218 | 18 Dec |
| repeat of the central value | 2 | 112,889 | dnrepeat-20261222T095825Z | ensemble-refree-leg-20261211, ibu1-20261022 | 23 Oct, 11 Dec |
| comparison with generators, tunes | 2 | 1,085,899 | tunes139-20261223T040631Z | tunes139-20261223T022822Z | 23 Dec |
| comparison with generators, carbon, hydrogen, native | 35 + 42 + 21 | 134,861,388 | gencmp, gencmpH, gencmpN of 22 Dec | gencmp139-…, gencmpH139-…, gencmpN139-… of 22 Dec | 22 Dec |
| event file of the central value | 1 | 1,548,458,731 | events139-20261223T044411Z (`s.out`, sha256 3fcf34c2…; receipt `fetch-events139-…`) | eav139-b1-run2 | 3 Dec |
| converted assembly and C_resp (receipt `ll5d139-launch-20261223/receipts/stage-20261223T135807Z`) | 2 | 132,697 | `/home/agent/ens-build-closed/runs` | ll5d139-staged-20261224 | 23 Dec |
| assembly (.npz and .json) and four small text files | 6 | 1,028,057 | `/home/agent/ens-build-data/v2-assembly/real-2` (3), `/home/agent/ens-build-closed/runs` (3) | the repository on GitHub: `v2-5d-20261222/home-made-20261224/` (#2929) | 23 Dec |
| closures at 135 MeV | 224 | 288,487,404 | closure-20261222T054338Z | three folders of 13 to 18 Dec | 13 to 18 Dec |
| order test | 14 | 18,470,544 | order3-20261223T021125Z | eav139-order3-20261215 | 15 Dec |
| pool of the 2D measurement | 6 | 1,596,996,224 | pool-20261222T050401Z | measurement-paper | by 22 Oct |
| replay of version 1 | 3 | 1,743,981,974 | v1replay-20261222T121940Z | evw5d-20261125-r2, also on HPSS | 25 Nov |
| closures at 139.57 MeV, small set | 82 | 13,053,988 | small139-20261223T070045Z, stays closed | small139-20261223T021656Z | 23 Dec |
| purity test | 16 | 2,469,642 | purity139-20261223T065220Z, stays closed | purity139-20261223T022327Z | 23 Dec |

The 692 universe input files equal the ones of 135 MeV. Their permanent copies are in the project folder and on HPSS (director.md:1860); they aren't here.

## In two places since 26 December (62 files), and the five that aren't yet

| class | files | bytes | place | second place |
|---|---:|---:|---|---|
| detector response, event files | 22 | 17,345,085,527 | scratch | project folder (#2920) |
| shifted event files | 20 | 15,766,674,604 | scratch | project folder (#2920) |
| universes, central weights and denominators | 9 | 2,167,865,456 | scratch, written 3 Dec | project folder (#2920) |
| run periods, event files | 6 | 1,576,952,843 | scratch | project folder (#2920) |
| common background | 1 | 16,017,221 | scratch | project folder (#2920) |
| model spread, inputs | 4 | 2,082,178 | scratch | project folder (#2920) |
| **together, #2920** | **62** | **36,874,677,829** | | project folder, copied and read back twice on 26 Dec, job 63913771 |
| truths of the periods on the published edges, and their histograms | 5 | 6,991,412 | here | none yet. The upload broke off twice on 26 Dec (exit 255, the same memory error both times) and isn't repeated with this program |

**The release doesn't wait for these five files** (director, 24 and 26 December). By 8 January there is a proposal: make them again at NERSC and compare the sums, or repair the upload. Their inputs exist in two places, and one recorded login step
(`period-truth-union-20261222/connect_ptruth.sh`, step `ptruth`) with `build_ptruth.py` makes them again.

## Not counted

- **Per-event weights:** 2,299 files, about 131 MB each, about 300 GB, on scratch only. Permanent copies by 15 January 18:00Z.
- **`eav139-u1c`** (272 files, 408,081,137 bytes): an earlier run of the universes, on scratch only. The final programs' input files don't name it.
- **COVCMP's copies** stay closed.

## When NERSC could start deleting on scratch

The rule on record is 56 days without a read. Files of 3 December could go from 28 January, and those of 22 December from mid-February. The files written in October
and before are past 56 days since writing. Whether they've been read since isn't on record, so they could go at any time. All of them in the table above have a copy here.

**Room in the project folder:** 8,050 GB free of 102,400 (24 December, 17:02Z, cov2d). The fence keeps 5,120 GB free, so 300 GB fit.

## Permanent copies in the project folder: order

Due by 15 January, 18:00Z. No record has the last access of any file, so the order goes by the day of writing. "Could go from" is that day plus 56 days.

| | what | files | size | written | could go from |
|---|---|---:|---:|---|---|
| **1** | run periods in 2D, playlist term and others, pool of the 2D measurement, both files of the central value's repeat | 49 | 1.6 GB | September to 11 December | **any time** |
| 2 | event file of the central value | 1 | 1.5 GB | 3 December | 28 January |
| 3 | central value, its weights and event table; the periods' truths on the fine grid; closures at 135 MeV | 231 | 1.6 GB | 11 to 18 December | 5 February |
| 4 | order test, shifted inputs, model spread, training seeds, central values of the periods | 236 | 0.1 GB | 15 to 19 December | 9 February |
| 5 | universes, set A, detector response, period replicas, generators, converted assembly, small closures, purity test | 4,602 | 1.8 GB | 21 to 23 December | 15 February |
| 6 | per-event weights | 2,299 | about 302 GB | 11 to 22 December | 5 February |

Not in the table: version 1's replay (already on HPSS), the 62 files of #2920, and the assembly (on GitHub). Copying the closed sets of row 5 doesn't open them.

**First line, by 31 December: row 1.** Its files are small, they also lie here, and they are the only ones that could already be deleted.

**Does the old copy tool (`copy-20261209`) fit the 139.57 MeV classes? No.** Its table has only two entries: the universes at 135 MeV, and nine inputs that #2920 now copies.
Each class would need an entry of its own with the accepted list, its sums and every other file in its folder, and a write lock on that folder.
**The tool of #2920 fits rows 1 to 5:** it takes a plain list of files with their sums, and those are on record. It needs a new list and your signature for each run.
**For row 6 it first needs the six tests** that you asked for. The runs' own logs give the weights' sums (looked up for batch 4 of set A only). Estimate: about 12 hours of transfer, from
the measured speed of the copy on 11 December, so several jobs.

**Done on 27 December 2026: rows 1 to 5, 14 event files for the 2D run, and the new runs with the missed events' own weights.** Each file was read at the source and read back from its copy; all sums are the accepted ones
(`../permanent-copy-20261226/receipts/COMPARED.txt`). The folders lie under `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/`; below them the paths are those on scratch.

| | files | bytes | folder | job |
|---|---:|---:|---|---|
| row 1 | 49 | 1,601,168,010 | `permanent139-1-20261226` | 63919393 (26 December) |
| rows 2 to 5 | 5,070 | 5,057,133,346 | `permanent139-2to5-20261226` | 63987240 |
| event files for the 2D run | 14 | 58,095,346,741 | `permanent139-events2d-20261226` | 63991164 |
| new runs: archives, tables, logs | 30 | 140,017,359 | `permanent139-newruns-20261227` | 64033451 |

Row 6, the per-event weights, isn't copied. The new runs wrote their own 360 weight files (23,671,902,313 bytes) straight into the project folder
(`missed-weights-20261226/`). The job of the last line read each of them once; all have their accepted sha256.

**Can be deleted later:** the inputs of the 2D run, `/pscratch/sd/j/josephrb/inputs2d-20261227T112133Z` (21.0 GiB, 106 files), from 21 February 2027 (ibu-chi). They can be made
again in 15 minutes as long as their sources exist. 14 of the sources lie only on scratch and could go from 6 February.

## The two choices, decided by the director on 26 December

1. **Row 1 alone by 31 December (#2964), then rows 2 to 5 in one step by 8 January.**
2. **Row 6, the per-event weights, in any case,** whichever estimator is chosen: list and the six tests ready by 7 January, copy from 8 January, done by 15 January.

## The 62 files of #2920, one line each

Source: `/pscratch/sd/j/josephrb/<path>`. Copy: `/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209/inputs139-20261227/<path>`. **In all 62 lines three sums are the
same:** the one read at the source, the one read from the copy at the end, and the accepted one. The full lines, with the record of each accepted sum, are in
`COPY-62-FILES.tsv` beside this file. It is the job's own report (sha256 bedd3659903629342211ebc217e8fa7a67e61f7f7c0b84243b6bae45bb9eba46; receipt commit a1c69667a1477f0b61e37d00398e47662c4ff66c).

| | class | path | bytes | sha256 (all three) |
|---:|---|---|---:|---|
| 1 | common background | `eav139-u1a/lane4/out/bkg/bkg_dump.npz` | 16,017,221 | d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a |
| 2 | detector response | `eav139-b3-p3/mp1/out/mp1_em_m1_v2.npz` | 1,548,321,923 | 6076dfacd4aac5e671097cc3d0fc1c43ec4cf878eff03e6d42dd3f35e81be104 |
| 3 | detector response | `eav139-b3-p3/mp1/out/mp1_em_p1_v2.npz` | 1,548,344,807 | 76f1f97d5acbdf301bd78c5ce8cddccafd09cc83608b692e6d32c12638574e45 |
| 4 | detector response | `eav139-b3-p3/mp1/out/mp1_meson_m1_v2.npz` | 1,548,313,485 | 3615ac6930cd879eb90135ba529d14dce6301b61c2f150e6c178ea1913db989b |
| 5 | detector response | `eav139-b3-p3/mp1/out/mp1_meson_p1_v2.npz` | 1,548,346,639 | 2b0ebf0ebe2284400435b2397b1f12944b8736ab9642cc13418b25cd712ba51b |
| 6 | detector response | `eav139-b3-p3/mp1/out/mp1_other_m1_v2.npz` | 1,548,322,369 | 1b71c6c4181954960e52c796ba1fa78268e6dac92517826cc0cde229e96c7d16 |
| 7 | detector response | `eav139-b3-p3/mp1/out/mp1_other_p1_v2.npz` | 1,548,343,910 | 8f9cfdbf144bef9d7f54a1d3b8ce8bc53e932495a6b140e6eb7e67ba9cf7a517 |
| 8 | detector response | `eav139-b3-p3/mp1/out/mp1_proton_m1_v2.npz` | 1,548,357,802 | 8910f6b8ca8acc7c291bf0774aa3c7cb0b4af00acef6a05c35d6daae4f75cfce |
| 9 | detector response | `eav139-b3-p3/mp1/out/mp1_proton_p1_v2.npz` | 1,548,301,812 | abbc3bbd1c2ce8b2b4d0df531243c83eb8d1ec6a3c831813e0cda8a992cf32a6 |
| 10 | detector response | `eav139-b3-p3/mp1/out/mp1_xtalk_m1_v2.npz` | 1,548,340,721 | 1118340caa3ed045736ac3c776f4b3e1b40d016bfd292b32fff719a321b8c3d7 |
| 11 | detector response | `eav139-b3-p3/mp1/out/mp1_xtalk_p1_v2.npz` | 1,548,318,580 | 7b1fd3305f81cff52978e22859e7b5e21b1d38f25a8ac559fef01b03542a8f9d |
| 12 | detector response | `eav139-b3-p3/mp1/out/mp1_zero_v2.npz` | 1,548,332,866 | 68635d041220c3e910f5ff191f85467d2a3fefe584aac170686ff369a2400aad |
| 13 | detector response | `eav139-u1b/lane1/out/bkg_proton_m1/lat_proton_m1_bkg.npz` | 28,494,232 | ca897eb57c8cda1a1fb354d93cc2c802d222579f0fc6368a6cc11f16f311b301 |
| 14 | detector response | `eav139-u1b/lane1/out/bkg_zero/lat_zero_bkg.npz` | 28,494,718 | eab253b750f547e5ed95e9083cddc80e3e1ba5bed6f4708f2f5a354628749179 |
| 15 | detector response | `eav139-u1b/lane2/out/bkg_meson_m1/lat_meson_m1_bkg.npz` | 28,493,621 | 460de921974c7b8f2f714827c6d9302aeb4cd1a0422fd196233262640775a122 |
| 16 | detector response | `eav139-u1b/lane2/out/bkg_proton_p1/lat_proton_p1_bkg.npz` | 28,494,702 | 7959a99fb86abd32834c218f40b6e89838fa14683984c5f3f34fb2563f5703a5 |
| 17 | detector response | `eav139-u1b/lane3/out/bkg_em_m1/lat_em_m1_bkg.npz` | 28,493,957 | cc47768e38e1d587db27b3b2d9474379d418936ae70eb1ebffb981f565f21b2c |
| 18 | detector response | `eav139-u1b/lane3/out/bkg_meson_p1/lat_meson_p1_bkg.npz` | 28,495,809 | d7841f1c046724752bb6b2ca4ba710aa1e3e3f0c36e8f41a7f3f2c744c16fbc4 |
| 19 | detector response | `eav139-u1b/lane4/out/bkg_em_p1/lat_em_p1_bkg.npz` | 28,495,001 | 09d7d503fe6d3a46000bbbae793225179ae6b27da9df6bf853414a6d6df8e707 |
| 20 | detector response | `eav139-u1b/lane4/out/bkg_other_m1/lat_other_m1_bkg.npz` | 28,494,449 | d4b03e5dec0d52f6bb717a4af607c9c67a5abfe8717743b2f02d2297e231b7d4 |
| 21 | detector response | `eav139-u1b/lane5/out/bkg_other_p1/lat_other_p1_bkg.npz` | 28,494,896 | e9a1261274754af2ede80005b316fc52b383746428ab35f823b9a0be8d2d5c30 |
| 22 | detector response | `eav139-u1b/lane6/out/bkg_xtalk_m1/lat_xtalk_m1_bkg.npz` | 28,494,594 | 1dd1ecd35c8b89e8e945e9ee7574dd1f69f9840072170e2bfc03fe086fac5e78 |
| 23 | detector response | `eav139-u1b/lane7/out/bkg_xtalk_p1/lat_xtalk_p1_bkg.npz` | 28,494,634 | 26731745bb86597432b3786dacc234aae274f5445ba12eef0b1f303bf3ef3904 |
| 24 | shifted inputs | `eav139-b2-pilot2/BeamAngleX_1/out/lat_BeamAngleX_1_v2.npz` | 1,548,325,971 | 1294b808c8c2272716a6af6ad684bc67e27f3534b05e79f97c060573fff08b2b |
| 25 | shifted inputs | `eav139-b2-prod/BeamAngleX_0/out/lat_BeamAngleX_0_v2.npz` | 1,548,339,274 | 74cb5d57652f09089fc8981d803f00072909315223cdfaaf8321f91279c24571 |
| 26 | shifted inputs | `eav139-b2-prod/BeamAngleY_0/out/lat_BeamAngleY_0_v2.npz` | 1,548,336,304 | ba711b4c0aee915b5d7e5f4cab2a6facca6b03e542d9fe616485dda0910a6f89 |
| 27 | shifted inputs | `eav139-b2-prod/BeamAngleY_1/out/lat_BeamAngleY_1_v2.npz` | 1,548,320,865 | 9cb72bf2ea5e88e140d91ee81d2975dd2c45fb4f50a7a868a428288112fe3cdb |
| 28 | shifted inputs | `eav139-b2-prod/MuonResolution_0/out/lat_MuonResolution_0_v2.npz` | 1,548,323,781 | ac5c85f3411de19ae130cbbc6bae458f8956d404b5ba1ea38438c79c49cbf79b |
| 29 | shifted inputs | `eav139-b2-prod/MuonResolution_1/out/lat_MuonResolution_1_v2.npz` | 1,548,339,244 | 7c044444ad58f296171b4b787049365b69e2fa3aea53e64160f787a7e124f4e9 |
| 30 | shifted inputs | `eav139-b2-prod/Muon_Energy_MINERvA_0/out/lat_Muon_Energy_MINERvA_0_v2.npz` | 1,548,265,470 | 51cad054e1fd9a512618f27d43df055ba24a19fcf1d6bd3a5f8e3780adf8cb1d |
| 31 | shifted inputs | `eav139-b2-prod/Muon_Energy_MINERvA_1/out/lat_Muon_Energy_MINERvA_1_v2.npz` | 1,548,355,493 | 9748c615f5784845cbe64b06d4fe8b00099e1934cd18677a4df2c06ab6c7611f |
| 32 | shifted inputs | `eav139-b2-prod/Muon_Energy_MINOS_0/out/lat_Muon_Energy_MINOS_0_v2.npz` | 1,546,180,089 | 5e091b83151f01eb28ad5879b7eb0924a307e0f0f8c196b18517210b9c7b3044 |
| 33 | shifted inputs | `eav139-b2-prod/Muon_Energy_MINOS_1/out/lat_Muon_Energy_MINOS_1_v2.npz` | 1,548,916,515 | e4f5269bb283aa0437de2aca4db7f49b37c11b3744a0ffbbe895deb32fa89768 |
| 34 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/BeamAngleX_0/lat_BeamAngleX_0_bkg.npz` | 28,513,000 | 5ba16a00b2a4fdddaf1c271a1e7491ffd2dd31a04b962000cb08238cbe27cda0 |
| 35 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/BeamAngleX_1/lat_BeamAngleX_1_bkg.npz` | 28,481,431 | 422af7d92b12979dff9872a60ef7c5162a5cfc2882e497ac0028a344a1623f1d |
| 36 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/BeamAngleY_0/lat_BeamAngleY_0_bkg.npz` | 28,500,986 | e1a4669788b16ee4d8e1db87bddb3a0cc1bec2749cbfa9e7b2f2951a9302450b |
| 37 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/BeamAngleY_1/lat_BeamAngleY_1_bkg.npz` | 28,494,468 | ea4284f3944d33f9a6a56dad8f6ba1fa3d786b8e5deaa61eee616318676b41e5 |
| 38 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/MuonResolution_0/lat_MuonResolution_0_bkg.npz` | 28,483,134 | e19a21a4cda6c5e41117660f53b8ab9de591e5323e6ab505e77db3b3cc5f83b9 |
| 39 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/MuonResolution_1/lat_MuonResolution_1_bkg.npz` | 28,504,492 | 2a463755c77be89bb2c055ec791fbeb54dfd4071ad70cb75bd04703ac6a721d7 |
| 40 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/Muon_Energy_MINERvA_0/lat_Muon_Energy_MINERvA_0_bkg.npz` | 28,271,309 | 225230e46ff7e47426deee922bb86e9de937b574cf7b6fc3bceb88509bbb037a |
| 41 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/Muon_Energy_MINERvA_1/lat_Muon_Energy_MINERvA_1_bkg.npz` | 28,738,507 | c66a3067060ba9682fa7b0b46e7ac43408b6f9ac70d515d631a926054c67edf2 |
| 42 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/Muon_Energy_MINOS_0/lat_Muon_Energy_MINOS_0_bkg.npz` | 28,462,672 | d308fff14bfdd02cd49a5fafedb04e137ee8aaa52048587343c99897a7375cf8 |
| 43 | shifted inputs | `ensemble-rebind139-20261217T082416Z/out/Muon_Energy_MINOS_1/lat_Muon_Energy_MINOS_1_bkg.npz` | 28,521,599 | f2724b3896d816d0e722ed2d08b6450624423de8cd94bb716f5a6c7fb751ea70 |
| 44 | run periods | `eav139-b3-p3/b5/out/b5_PA_v2.npz` | 799,226,077 | 481518587f4e29c8a07af6245452f8f92560b14e12b65a6a42415076e3114263 |
| 45 | run periods | `eav139-b3-p3/b5/out/b5_PB_v2.npz` | 478,961,618 | 30577b0c42cc862406f53806c9428642fb9767070e93edadbf2899fb10f622b9 |
| 46 | run periods | `eav139-b3-p3/b5/out/b5_PC_v2.npz` | 270,153,626 | 69764378107e187db7821f3087ffe7274a4fc157ad317b8499353cea550a5736 |
| 47 | run periods | `ensemble-rebind139-20261217T082416Z/out/PA/lat_PA_bkg.npz` | 14,311,006 | 91ac863cabf1693fef8419fe4aa2ddc72ca43c6a0dd432ee69ce9e9c715ac3a0 |
| 48 | run periods | `ensemble-rebind139-20261217T082416Z/out/PB/lat_PB_bkg.npz` | 8,936,996 | 3233665989fa79e663cc12e852ce94c7e9a1cb7fe441ee1b83e5ee75c645b743 |
| 49 | run periods | `ensemble-rebind139-20261217T082416Z/out/PC/lat_PC_bkg.npz` | 5,363,520 | 9c51bc627000e8fe32aeaca033545365aa314399dd051ba1dd70b0513dff1e40 |
| 50 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Neutron_0_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 51 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Neutron_1_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 52 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Pion_0_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 53 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Pion_1_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 54 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Proton_0_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 55 | universes | `eav139-b1-run2/out/bank_detector_v2/GEANT_Proton_1_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 56 | universes | `eav139-b1-run2/out/bank_detector_v2/MinosEfficiency_0_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 57 | universes | `eav139-b1-run2/out/bank_detector_v2/MinosEfficiency_1_denom_nd.npy` | 526,976 | 166d840be15d7a122d7f894c161975faa8f778dd6bf068199f7acd7ec28434e1 |
| 58 | universes | `eav139-b1-run2/out/bank_v2/cv.npz` | 2,163,649,648 | a91ada468314a2183bdd77d17cbcee6ef6357c58dee7c7377838f38d758ea8cd |
| 59 | model spread | `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/genie_mec.json` | 545,333 | ed06b388aaa2cef0cb823f307adef44ee6da041dd43595b72cef95d670d53b77 |
| 60 | model spread | `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/gibuu.json` | 526,131 | 99b3c379485d8034bfacefc83529abbe7772925f58c3e7728b43b7ae11ff860a |
| 61 | model spread | `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/nuwro.json` | 548,970 | 87c87d6919d7687aec1ccc52c24be5368000a0bacfc91347000105919debe6b0 |
| 62 | model spread | `eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/tune_v1.json` | 461,744 | 13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b |
