#!/bin/bash
# The director, 2026-12-28: delete finished places on scratch, those named in TARGETS and no other:
#   resmoke2   ensemble-ll5d-pilot-part-resmoke2-20261211/deploy   ONLY this folder, the code copy; the rest of that run stays
#   smoke-r    ensemble-final-smoke-reval-20261220                 all of it
#   submit-r   ensemble-final-reval-20261220                       all of it
# A place that the list rules out is taken out of TARGETS, with its lines in FACTS, before this is signed.
# Sent by connect_cleanup.sh as `bash --noprofile --norc -s delete` under `env -i`.
# PRECHECK of ALL places before the first removal (one failure: STOP, nothing removed):
#   KEEP: the place isn't, doesn't contain, and doesn't resolve to or into, a folder that must stay;
#   MUST: every line that must() prints is among the facts, whatever the list said: all ours and writable, nothing outside the
#     checkouts that isn't on the known list, in the checkouts nothing but the commits' files and Python cache files, no commit of its
#     own, exactly the known worktrees, no link into it, no checkout that borrows from it (and both looks
#     could read everything), and of the first run 105 entries that stay;
#   FACTS: all facts are, byte for byte, those of the committed list. PENDING until that list has run and been read.
# Then, one place after the other: KEEP again, rm -rf --one-file-system -- "${PW:?}", and a STOP if the place still exists or if what
# stays of the first run has changed. After a STOP nothing further is removed.
set -u -o pipefail
[ "$#" -eq 1 ] && [ "$1" = delete ] || { echo "STOP usage: delete"; exit 2; }
export LC_ALL=C GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_OPTIONAL_LOCKS=0
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
TARGETS='resmoke2 smoke-r submit-r'
KEEP='/pscratch/sd/j/josephrb/ensemble-refree-leg-20261211
/pscratch/sd/j/josephrb/ensemble-arraysa-universes139-20261221T031354Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds-20261219T135543Z
/pscratch/sd/j/josephrb/ensemble-arraysa-seeds139-20261219T223544Z
/pscratch/sd/j/josephrb/ensemble-arraysa-laterals139-20261218T142603Z
/pscratch/sd/j/josephrb/ensemble-arraysa-periods139-20261219T061733Z
/pscratch/sd/j/josephrb/fs4-20261210b
/pscratch/sd/j/josephrb/ensemble-arraysa-universes-20261211T033148Z
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/main
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs-tar
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs-s7
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/refs-s7-tar
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/tables
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/logs
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/job
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211.sealed
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-20261210
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-smoke-20261210
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke-20261211
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke3-20261211
/pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke4-20261212
/pscratch/sd/j/josephrb/ensemble-final-20261211
/pscratch/sd/j/josephrb/ensemble-final-p-20261211
/pscratch/sd/j/josephrb/ensemble-final-ponly-20261211
/pscratch/sd/j/josephrb/ensemble-final-smoke-20261211
/pscratch/sd/j/josephrb/ensemble-final-smoke-p-20261211'
resolve() {   # resolve <path>: its real path; nothing, rc 0, if it is absent; rc 1 if it cannot be resolved
  local r
  if r=$(realpath -e -- "$1" 2>&1); then printf '%s\n' "$r"; return 0; fi
  [[ $r == *": No such file or directory" ]] && [ ! -e "$1" ] && [ ! -L "$1" ]
}
keep_guard() {   # keep_guard <path>: STOP unless the path is clear of every KEEP path (see the header)
  local p=$1 k q rp rk
  case "$p" in /*) ;; *) stop "KEEP: $p is not an absolute path" ;; esac
  case "$p" in *//*|*/./*|*/../*|*/.|*/..|*/) stop "KEEP: $p is not a canonical path" ;; esac
  rp=$(resolve "$p") || stop "KEEP: $p cannot be resolved"
  rp=${rp:-$p}
  while IFS= read -r k; do
    for q in "$p" "$rp"; do
      case "$q" in "$k"|"$k"/*) stop "KEEP: $p is or lies inside KEEP $k" ;; esac
      case "$k" in "$q"/*) stop "KEEP: $p contains KEEP $k" ;; esac
    done
    rk=$(resolve "$k") || stop "KEEP: KEEP $k cannot be resolved"
    [ -n "$rk" ] || continue
    case "$rp" in "$rk"|"$rk"/*) stop "KEEP: $p resolves into KEEP $k" ;; esac
    case "$rk" in "$rp"/*) stop "KEEP: KEEP $k resolves inside $p" ;; esac
  done <<< "$KEEP"
}
# >>> facts: the same block in list_deploy.sh and delete_deploy.sh (a test compares them)
SCR=/pscratch/sd/j/josephrb
# what lies outside the checkouts of smoke-r and submit-r: type, size (files only), path. From the fetches of 26 and 27 December,
# which name every file there
EXPECT_SMOKE='d	-	deploy
d	-	deploy/producer-4f5a613f383d3776db0be64eccc05e2d89af4a86
d	-	deploy/producer-66cf3129a10742c633842ca5c5ef0840a3039562
d	-	deploy/producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7
d	-	deploy/producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677
d	-	deploy/wrapper
d	-	job
d	-	logs
d	-	main
d	-	main/logs
d	-	main/logs-table
d	-	main/m4e
d	-	main/m4e/ensemble-union
d	-	main/m5
d	-	main/m5/ensemble-union
d	-	main/m6
d	-	main/m6/ensemble-union
d	-	main/m7
d	-	main/m7/ensemble-union
d	-	main/table
d	-	refs
d	-	refs-tar
d	-	refs/pscratch
d	-	refs/pscratch/sd
d	-	refs/pscratch/sd/j
d	-	refs/pscratch/sd/j/josephrb
d	-	refs/pscratch/sd/j/josephrb/pv-ladder-20261024
d	-	refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal/GENIE_2_12_10_CV
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half
d	-	repeat
d	-	repeat/logs
d	-	repeat/m4e
d	-	repeat/m4e/ensemble-union
d	-	repeat/m5
d	-	repeat/m5/ensemble-union
d	-	repeat/m6
d	-	repeat/m6/ensemble-union
d	-	repeat/m7
d	-	repeat/m7/ensemble-union
f	0	main/logs-table/make-table.err
f	10170	repeat/pilot-run.json
f	1020	cone-wrapper.txt
f	10629	main/m5/ensemble-union/RUN-s5p_nullexp-63944357-63149.json
f	10631	repeat/m5/ensemble-union/RUN-s5p_nullexp-63944360-1035104.json
f	10691	main/m4e/ensemble-union/RUN-s5p_nullexp-63944357-63146.json
f	10693	repeat/m4e/ensemble-union/RUN-s5p_nullexp-63944360-1035102.json
f	11552	main/pilot-run.json
f	1164	exact-wrapper.txt
f	1215420643	main/table/of_inputs_5d.table.npz
f	1287870	main/m6/ensemble-union/nominal_a0_s800000.union.npz
f	1287870	repeat/m6/ensemble-union/nominal_a0_s800000.union.npz
f	1287890	main/m7/ensemble-union/L-5D-PV_e_closure_nuwro.union.npz
f	1287890	repeat/m7/ensemble-union/L-5D-PV_e_closure_nuwro.union.npz
f	1287902	main/m4e/ensemble-union/f4_genie_cv_half_s970000.union.npz
f	1287902	repeat/m4e/ensemble-union/f4_genie_cv_half_s970000.union.npz
f	1287922	main/m5/ensemble-union/cal_GENIE_2_12_10_CV_s1220000.union.npz
f	1287922	repeat/m5/ensemble-union/cal_GENIE_2_12_10_CV_s1220000.union.npz
f	149	main/logs/m4e.out
f	149	repeat/logs/m4e.out
f	154	main/logs/m5.out
f	154	repeat/logs/m5.out
f	1590736896	refs-tar/0.tar
f	160	main/logs-table/make-table.out
f	183934	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800000.npz
f	183936	main/m6/nominal_a0_s800000.npz
f	183937	repeat/m6/nominal_a0_s800000.npz
f	184022	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970000.npz
f	184086	repeat/m4e/f4_genie_cv_half_s970000.npz
f	184089	main/m4e/f4_genie_cv_half_s970000.npz
f	185035	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal/GENIE_2_12_10_CV/cal_GENIE_2_12_10_CV_s1220000.npz
f	185165	repeat/m5/cal_GENIE_2_12_10_CV_s1220000.npz
f	185167	main/m5/cal_GENIE_2_12_10_CV_s1220000.npz
f	188455	main/m7/L-5D-PV_e_closure_nuwro.npz
f	188455	refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz
f	188457	repeat/m7/L-5D-PV_e_closure_nuwro.npz
f	1932	exact-patterns.tsv
f	211	main/logs/m7.out
f	211	repeat/logs/m7.out
f	235	main/logs/m6.out
f	235	repeat/logs/m6.out
f	2975	repeat/c-repeat.json
f	315	main/m6/RUN-s5n_pseudo-63944357-63153.SHA256SUMS
f	317	repeat/m6/RUN-s5n_pseudo-63944360-1035109.SHA256SUMS
f	328	main/m4e/RUN-s5p_nullexp-63944357-63146.SHA256SUMS
f	330	repeat/m4e/RUN-s5p_nullexp-63944360-1035102.SHA256SUMS
f	338	main/m5/RUN-s5p_nullexp-63944357-63149.SHA256SUMS
f	3385	main/logs/m7.err
f	3385	repeat/logs/m7.err
f	340	repeat/m5/RUN-s5p_nullexp-63944360-1035104.SHA256SUMS
f	349	main/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944357-63154.SHA256SUMS
f	351	repeat/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944360-1035103.SHA256SUMS
f	3611	main/logs/m4e.err
f	3611	main/logs/m5.err
f	3611	main/logs/m6.err
f	3611	repeat/logs/m4e.err
f	3611	repeat/logs/m5.err
f	3611	repeat/logs/m6.err
f	3778	job/sbatch_c.sh
f	38	exact-66cf3129a10742c633842ca5c5ef0840a3039562.txt
f	38	exact-abdc88c52b909cfc1eb658ae97bd9defc8f640e7.txt
f	476	logs/env-main.log
f	476	logs/env-repeat.log
f	5859	logs/enspilotfsr_repeat_63944360.out
f	6124	logs/enspilotfsr_main_63944357.out
f	627	main/m6/RUN-s5n_pseudo-63944357-63153.done
f	63	exact-ee299e106ca0a79fc5710666a9bcb3a9587f4677.txt
f	633	repeat/m6/RUN-s5n_pseudo-63944360-1035109.done
f	642	main/m4e/RUN-s5p_nullexp-63944357-63146.done
f	648	repeat/m4e/RUN-s5p_nullexp-63944360-1035102.done
f	652	main/m5/RUN-s5p_nullexp-63944357-63149.done
f	658	repeat/m5/RUN-s5p_nullexp-63944360-1035104.done
f	69	cone-producer.txt
f	709	main/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944357-63154.done
f	715	repeat/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944360-1035103.done
f	7684	bound.sha256
f	83	exact-4f5a613f383d3776db0be64eccc05e2d89af4a86.txt
f	8786	main/m6/ensemble-union/RUN-s5n_pseudo-63944357-63153.json
f	8788	repeat/m6/ensemble-union/RUN-s5n_pseudo-63944360-1035109.json
f	9	main.jobid
f	9	repeat.jobid
f	9034	logs/login.log
f	9442	main/m7/ensemble-union/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944357-63154.json
f	9444	repeat/m7/ensemble-union/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63944360-1035103.json'
EXPECT_SUBMIT='d	-	deploy
d	-	deploy/producer-4f5a613f383d3776db0be64eccc05e2d89af4a86
d	-	deploy/producer-66cf3129a10742c633842ca5c5ef0840a3039562
d	-	deploy/producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7
d	-	deploy/producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677
d	-	deploy/wrapper
d	-	job
d	-	logs
d	-	main
d	-	main/logs
d	-	main/logs-table
d	-	main/m4e
d	-	main/m4e/ensemble-union
d	-	main/m5
d	-	main/m5/ensemble-union
d	-	main/m6
d	-	main/m6/ensemble-union
d	-	main/m7
d	-	main/m7/ensemble-union
d	-	main/table
d	-	refs
d	-	refs-tar
d	-	refs/pscratch
d	-	refs/pscratch/sd
d	-	refs/pscratch/sd/j
d	-	refs/pscratch/sd/j/josephrb
d	-	refs/pscratch/sd/j/josephrb/pv-ladder-20261024
d	-	refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess
d	-	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal/GENIE_2_12_10_CV
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4
d	-	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half
d	-	repeat
d	-	repeat/logs
d	-	repeat/m4e
d	-	repeat/m4e/ensemble-union
d	-	repeat/m5
d	-	repeat/m5/ensemble-union
d	-	repeat/m6
d	-	repeat/m6/ensemble-union
d	-	repeat/m7
d	-	repeat/m7/ensemble-union
f	0	main/logs-table/make-table.err
f	10043	repeat/pilot-run.json
f	1020	cone-wrapper.txt
f	10461	main/m5/ensemble-union/RUN-s5p_nullexp-63988577-449193.json
f	10463	repeat/m5/ensemble-union/RUN-s5p_nullexp-63988579-997950.json
f	10523	main/m4e/ensemble-union/RUN-s5p_nullexp-63988577-449188.json
f	10525	repeat/m4e/ensemble-union/RUN-s5p_nullexp-63988579-997956.json
f	11401	main/pilot-run.json
f	1164	exact-wrapper.txt
f	1215420643	main/table/of_inputs_5d.table.npz
f	1287870	main/m6/ensemble-union/nominal_a0_s800000.union.npz
f	1287870	repeat/m6/ensemble-union/nominal_a0_s800000.union.npz
f	1287890	main/m7/ensemble-union/L-5D-PV_e_closure_nuwro.union.npz
f	1287890	repeat/m7/ensemble-union/L-5D-PV_e_closure_nuwro.union.npz
f	1287902	main/m4e/ensemble-union/f4_genie_cv_half_s970000.union.npz
f	1287902	repeat/m4e/ensemble-union/f4_genie_cv_half_s970000.union.npz
f	1287922	main/m5/ensemble-union/cal_GENIE_2_12_10_CV_s1220000.union.npz
f	1287922	repeat/m5/ensemble-union/cal_GENIE_2_12_10_CV_s1220000.union.npz
f	149	main/logs/m4e.out
f	149	repeat/logs/m4e.out
f	154	main/logs-table/make-table.out
f	154	main/logs/m5.out
f	154	repeat/logs/m5.out
f	1590736896	refs-tar/0.tar
f	183934	refs/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal/nominal_a0_s800000.npz
f	183937	main/m6/nominal_a0_s800000.npz
f	183939	repeat/m6/nominal_a0_s800000.npz
f	184022	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/s3r/f4/genie_cv_half/f4_genie_cv_half_s970000.npz
f	184080	main/m4e/f4_genie_cv_half_s970000.npz
f	184080	repeat/m4e/f4_genie_cv_half_s970000.npz
f	185035	refs/pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal/GENIE_2_12_10_CV/cal_GENIE_2_12_10_CV_s1220000.npz
f	185158	main/m5/cal_GENIE_2_12_10_CV_s1220000.npz
f	185161	repeat/m5/cal_GENIE_2_12_10_CV_s1220000.npz
f	188455	refs/pscratch/sd/j/josephrb/pv-ladder-20261024/products/L-5D-PV_e_closure_nuwro.npz
f	188455	repeat/m7/L-5D-PV_e_closure_nuwro.npz
f	188457	main/m7/L-5D-PV_e_closure_nuwro.npz
f	1932	exact-patterns.tsv
f	211	main/logs/m7.out
f	211	repeat/logs/m7.out
f	235	main/logs/m6.out
f	235	repeat/logs/m6.out
f	2975	repeat/c-repeat.json
f	316	main/m6/RUN-s5n_pseudo-63988577-449189.SHA256SUMS
f	316	repeat/m6/RUN-s5n_pseudo-63988579-997953.SHA256SUMS
f	329	main/m4e/RUN-s5p_nullexp-63988577-449188.SHA256SUMS
f	329	repeat/m4e/RUN-s5p_nullexp-63988579-997956.SHA256SUMS
f	3385	main/logs/m7.err
f	3385	repeat/logs/m7.err
f	339	main/m5/RUN-s5p_nullexp-63988577-449193.SHA256SUMS
f	339	repeat/m5/RUN-s5p_nullexp-63988579-997950.SHA256SUMS
f	350	main/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988577-449184.SHA256SUMS
f	350	repeat/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988579-997959.SHA256SUMS
f	3611	main/logs/m4e.err
f	3611	main/logs/m5.err
f	3611	main/logs/m6.err
f	3611	repeat/logs/m4e.err
f	3611	repeat/logs/m5.err
f	3611	repeat/logs/m6.err
f	3778	job/sbatch_c.sh
f	38	exact-66cf3129a10742c633842ca5c5ef0840a3039562.txt
f	38	exact-abdc88c52b909cfc1eb658ae97bd9defc8f640e7.txt
f	452	logs/env-main.log
f	452	logs/env-repeat.log
f	5667	logs/enspilotfr_repeat_63988579.out
f	5944	logs/enspilotfr_main_63988577.out
f	63	exact-ee299e106ca0a79fc5710666a9bcb3a9587f4677.txt
f	630	main/m6/RUN-s5n_pseudo-63988577-449189.done
f	630	repeat/m6/RUN-s5n_pseudo-63988579-997953.done
f	645	main/m4e/RUN-s5p_nullexp-63988577-449188.done
f	645	repeat/m4e/RUN-s5p_nullexp-63988579-997956.done
f	655	main/m5/RUN-s5p_nullexp-63988577-449193.done
f	655	repeat/m5/RUN-s5p_nullexp-63988579-997950.done
f	69	cone-producer.txt
f	712	main/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988577-449184.done
f	712	repeat/m7/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988579-997959.done
f	7684	bound.sha256
f	83	exact-4f5a613f383d3776db0be64eccc05e2d89af4a86.txt
f	8672	main/m6/ensemble-union/RUN-s5n_pseudo-63988577-449189.json
f	8674	repeat/m6/ensemble-union/RUN-s5n_pseudo-63988579-997953.json
f	9	main.jobid
f	9	repeat.jobid
f	9036	logs/login.log
f	9322	main/m7/ensemble-union/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988577-449184.json
f	9324	repeat/m7/ensemble-union/RUN-pvl_unfold-L-5D-PV_e_closure_nuwro-63988579-997959.json'
FOUR='4f5a613f383d3776db0be64eccc05e2d89af4a86 66cf3129a10742c633842ca5c5ef0840a3039562 abdc88c52b909cfc1eb658ae97bd9defc8f640e7 ee299e106ca0a79fc5710666a9bcb3a9587f4677'
target() {    # target <name> sets: TR its run's folder; PW what goes; DD where the checkouts lie; WM the clone's commit; PC the
              # commits of the clone's worktrees; EXPECT all that may lie in PW outside the checkouts
  case "$1" in
    resmoke2) TR=$SCR/ensemble-ll5d-pilot-part-resmoke2-20261211; PW=$TR/deploy; DD=$PW; WM=e52c0a888c64bb3e2446d03701aeaddfe8a599f5
              PC='a08982dab5109e8f8037c9dd3319235bf46a6f1c abdc88c52b909cfc1eb658ae97bd9defc8f640e7'
              EXPECT=$(printf 'd\t-\t%s\n' wrapper $(printf 'producer-%s ' $PC)) ;;
    smoke-r)  TR=$SCR/ensemble-final-smoke-reval-20261220; PW=$TR; DD=$PW/deploy; WM=b5ee4f7fde9f60e590c2e6565de74afd3232e956
              PC=$FOUR; EXPECT=$EXPECT_SMOKE ;;
    submit-r) TR=$SCR/ensemble-final-reval-20261220; PW=$TR; DD=$PW/deploy; WM=b5ee4f7fde9f60e590c2e6565de74afd3232e956
              PC=$FOUR; EXPECT=$EXPECT_SUBMIT ;;
    *) echo "UNKNOWN TARGET $1"; return 1 ;;
  esac
  W=$DD/wrapper; CO=("$W")                                          # CO: the clone and its worktrees
  for c in $PC; do CO+=("$DD/producer-$c"); done
}
g() { git -c core.hooksPath=/dev/null -c core.fsmonitor=false -C "$@" < /dev/null; }
count() { find "$@" -printf . | wc -c; }
locked() { count "$@" \( ! -user "$(id -u)" -o -type d ! -perm -u=rwx \); }   # entries that aren't ours, directories not open to us
others() {    # others <checkout>: a line for every path that is neither the commit's, git's own (.git) nor a Python cache file. What
              # git status names; and after "-- " what it doesn't: empty directories, and what is no file, directory or link
  local s h
  s=$(g "$1" status --porcelain --no-renames --ignored --untracked-files=all) \
    && h=$(find "$1" -xdev -path "$1/.git" -prune -o \( -type d -empty -o ! -type f ! -type d ! -type l \) -printf '%P\n') || return 1
  awk 'NF && !/^([?][?]|!!) ([^"]*\/)?__pycache__\/[^\/"]+[.]pyc$/' <<< "$s" && awk 'NF {print "-- " $0}' <<< "$h"
}
outside() {   # every difference between EXPECT and what is there, outside the checkouts
  local h c p=()
  for c in "${CO[@]}"; do p+=(-o -path "$c"); done
  h=$(find "$PW" -xdev -mindepth 1 \( -type d -printf 'd\t-\t%P\n' -o -printf '%y\t%s\t%P\n' \) \( "${p[@]:1}" \) -prune) || return 1
  { diff <(sort <<< "$EXPECT") <(sort <<< "$h") || [ $? = 1 ]; } | sed -n 's/^</MISSING/p; s/^>/EXTRA/p'
}
kept() {      # what stays of the run's folder: the number of entries, and a digest of their types, names, link texts and file sizes
  local h
  h=$(find "$TR" -xdev -path "$PW" -prune -o \( -type d -printf 'd\t-\t%P\n' -o -printf '%y\t%s\t%P\t%l\n' \)) || return 1
  h=$(sort <<< "$h")
  echo "$(wc -l <<< "$h") $(sha256sum <<< "$h" | cut -d' ' -f1)"
}
# where links into the places and borrowers of their git objects are looked for, by name: our launch programs' folders, and all with a date
# since 11 December, when the oldest of the three was made. cov2d compared these patterns with its protected folders: none is among them
LOOK=('ensemble-*' 'fs4-*' 'eav139-*' '*2026121[1-9]*' '*202612[23]*' '*2027*')
look() {
  local p d
  for p in "${LOOK[@]}"; do for d in "$SCR"/$p; do if [ -d "$d" ] && [ ! -L "$d" ]; then echo "$d"; fi; done; done | sort -u
}
survey() {    # once, for all places. LINKS: links among the entries of our scratch, of those folders and of their deploy/. ALTS: of the checkouts
              # at the top of those folders, one level down and in deploy/, the lists of borrowed objects, and a worktree's .git file, which
              # names its clone. LOOKED: those folders. UNREAD: what couldn't be read
  local d q c=() s=() p=()
  LOOKED=0 UNREAD=0 LINKS='' ALTS=()
  while IFS= read -r d; do
    LOOKED=$((LOOKED + 1))
    if [ -r "$d" ] && [ -x "$d" ]; then c+=("$d"); else UNREAD=$((UNREAD + 1)); fi
  done < <(look)
  [ "${#c[@]}" -gt 0 ] || return 1
  q=$(find "${c[@]}" -ignore_readdir_race -mindepth 1 -maxdepth 1 -type d -print) || return 1
  mapfile -t s <<< "$q"
  for d in "${s[@]}"; do
    [ "${d##*/}" = deploy ] || continue
    if [ -r "$d" ] && [ -x "$d" ]; then p+=("$d"); else UNREAD=$((UNREAD + 1)); fi
  done
  LINKS=$(find "$SCR" "${c[@]}" "${p[@]}" -ignore_readdir_race -maxdepth 1 -type l -print) || return 1
  if [ "${#p[@]}" -gt 0 ]; then
    q=$(find "${p[@]}" -ignore_readdir_race -mindepth 1 -maxdepth 1 -type d -print) || return 1
    while IFS= read -r d; do s+=("$d"); done <<< "$q"
  fi
  for d in "${c[@]}" "${s[@]}"; do
    [ -n "$d" ] && [ "${d##*/}" != .git ] || continue
    if [ "${d##*/}" = deploy ] && [ ! -x "$d" ]; then continue; fi          # counted above
    for q in "$d" "$d/.git" "$d/.git/objects" "$d/.git/objects/info"; do
      if [ -d "$q" ] && [ ! -x "$q" ]; then UNREAD=$((UNREAD + 1)); continue 2; fi
    done
    q=$d/.git/objects/info/alternates
    [ ! -f "$d/.git" ] || q=$d/.git
    [ -s "$q" ] || continue
    if [ -r "$q" ]; then ALTS+=("$q"); else UNREAD=$((UNREAD + 1)); fi
  done
}
all_links() { # the survey's links; and, at any depth, those in what stays of the run's folder
  echo "$LINKS"
  [ "$TR" = "$PW" ] || find "$TR" -xdev -path "$PW" -prune -o -type l -print
}
links_in() {  # those of them that lead into what goes
  local l r
  r=$(readlink -m -- "$PW") && [ -n "$r" ] || return 1
  while IFS= read -r l; do
    [ -n "$l" ] || continue
    case "$(readlink -m -- "$l")" in "$r"|"$r"/*) echo "$l" ;; esac
  done <<< "$( { all_links || echo "$PW/unreadable"; } | sort -u)"
}
borrowers() { # checkouts outside the place that take git objects from the run's folder, or are worktrees of a clone there
  local a t
  for a in "${ALTS[@]}"; do
    case "$a" in "$PW"/*) continue ;; esac
    t=$(dd if="$a" iflag=noatime status=none) || return 1
    case "$t" in *"${TR##*/}"*) echo "${a%/objects/info/alternates}" ;; esac
  done
}
lines() { awk 'NF' <<< "$1" | wc -l; }
names() { awk -v k="$1" 'NF && ++n <= 200 {print k "-PATH " $0}' <<< "$2"; }
facts() {     # facts <target>: all that the delete compares; rc 1 if one thing cannot be made out
  local k n l c x
  echo "TARGET $1"; target "$1" || return 1
  [ ! -L "$TR" ] && [ ! -L "$PW" ] && [ -d "$PW" ] || { echo "MISSING-OR-LINK $PW"; return 1; }
  echo "FOLDER $PW"
  l=$(locked "${PW%/*}" -maxdepth 0) || { echo "PARENT unreadable"; return 1; }; echo "PARENT LOCKED $l"
  if [ "$TR" != "$PW" ]; then x=$(kept) || { echo "KEPT unreadable"; return 1; }; echo "KEPT $x"; fi
  for k in $(sed -n 's/^d\t-\t\([^/]*\)$/\1/p' <<< "$EXPECT"); do
    n=$(count "$PW/$k" -xdev) && l=$(locked "$PW/$k" -xdev) || { echo "KIND $k unreadable"; return 1; }
    echo "KIND $k $n LOCKED $l"
  done
  n=$(count "$PW" -xdev -maxdepth 1 \( ! -type d -o -path "$PW" \)) && l=$(locked "$PW" -xdev -maxdepth 0) || { echo "KIND top unreadable"; return 1; }
  echo "KIND top $n LOCKED $l"
  n=$(count "$PW" -xdev) && l=$(locked "$PW" -xdev) || { echo "KIND all unreadable"; return 1; }
  echo "KIND all $n LOCKED $l"
  x=$(outside) || { echo "OUTSIDE unreadable"; return 1; }
  echo "OUTSIDE $(lines "$x")"; names OUTSIDE "$x"
  [ ! -L "$W/.git" ] && [ -d "$W/.git" ] || { echo "NOT-A-CLONE $W"; return 1; }
  for c in "${CO[@]:1}"; do [ ! -L "$c/.git" ] && [ -f "$c/.git" ] || { echo "NOT-A-WORKTREE $c"; return 1; }; done
  for c in "${CO[@]}"; do
    k=${c##*/}
    [ -z "$(g "$c" config --name-only --get-regexp '^filter[.]')" ] || { echo "FILTER $k has a filter of its own"; return 1; }
    n=$(g "$c" rev-parse HEAD) || { echo "HEAD $k unreadable"; return 1; }; echo "HEAD $k $n"
    x=$(g "$c" status --porcelain --ignored --untracked-files=all) || { echo "DIRTY $k unreadable"; return 1; }; echo "DIRTY $k $(lines "$x")"
    x=$(others "$c") || { echo "OTHER $k unreadable"; return 1; }; echo "OTHER $k $(lines "$x")"; names "OTHER-$k" "$x"
    n=$(g "$c" rev-list --count --all --reflog HEAD --not --remotes --tags) || { echo "UNPUSHED $k unreadable"; return 1; }; echo "UNPUSHED $k $n"
  done
  for x in "$W"/.git/worktrees/*; do n=$(cat -- "$x/gitdir") || { echo "WORKTREE unreadable"; return 1; }; echo "WORKTREE $n"; done
  x=$(links_in) || { echo "LINKS-IN unreadable"; return 1; }; echo "LINKS-IN $(lines "$x")"; names LINKS-IN "$x"
  x=$(borrowers) || { echo "BORROWERS unreadable"; return 1; }; echo "BORROWERS $(lines "$x")"; names BORROWERS "$x"
  echo "UNREAD $UNREAD"
}
# <<< facts
must() {      # the lines that must be among a place's facts, as patterns
  local c
  [ "$TR" = "$PW" ] || echo 'KEPT 105 [0-9a-f]{64}'
  echo 'KIND all [0-9]+ LOCKED 0'
  echo 'PARENT LOCKED 0'
  echo 'OUTSIDE 0'
  echo "HEAD wrapper $WM"
  for c in $PC; do echo "HEAD producer-$c $c"; echo "WORKTREE $DD/producer-$c/[.]git"; done
  for c in "${CO[@]##*/}"; do echo "OTHER $c 0"; echo "UNPUSHED $c 0"; done
  echo 'LINKS-IN 0'
  echo 'BORROWERS 0'
  echo 'UNREAD 0'
}
# the committed list's facts, for TARGETS
FACTS='TARGET resmoke2
FOLDER /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/deploy
PARENT LOCKED 0
KEPT 105 44589ba0c0e93bfa24b40afc7c2fd0c18606c97328cae091aa9898a810da6e87
KIND wrapper 54098 LOCKED 0
KIND producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c 48976 LOCKED 0
KIND producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 2947 LOCKED 0
KIND top 1 LOCKED 0
KIND all 106022 LOCKED 0
OUTSIDE 0
HEAD wrapper e52c0a888c64bb3e2446d03701aeaddfe8a599f5
DIRTY wrapper 0
OTHER wrapper 0
UNPUSHED wrapper 0
HEAD producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c a08982dab5109e8f8037c9dd3319235bf46a6f1c
DIRTY producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c 0
OTHER producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c 0
UNPUSHED producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c 0
HEAD producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 abdc88c52b909cfc1eb658ae97bd9defc8f640e7
DIRTY producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
OTHER producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
UNPUSHED producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
WORKTREE /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/deploy/producer-a08982dab5109e8f8037c9dd3319235bf46a6f1c/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-ll5d-pilot-part-resmoke2-20261211/deploy/producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7/.git
LINKS-IN 0
BORROWERS 0
UNREAD 0
TARGET smoke-r
FOLDER /pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220
PARENT LOCKED 0
KIND deploy 1784 LOCKED 0
KIND job 2 LOCKED 0
KIND logs 6 LOCKED 0
KIND main 44 LOCKED 0
KIND refs 24 LOCKED 0
KIND refs-tar 2 LOCKED 0
KIND repeat 40 LOCKED 0
KIND top 12 LOCKED 0
KIND all 1914 LOCKED 0
OUTSIDE 0
HEAD wrapper b5ee4f7fde9f60e590c2e6565de74afd3232e956
DIRTY wrapper 0
OTHER wrapper 0
UNPUSHED wrapper 0
HEAD producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 4f5a613f383d3776db0be64eccc05e2d89af4a86
DIRTY producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
OTHER producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
UNPUSHED producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
HEAD producer-66cf3129a10742c633842ca5c5ef0840a3039562 66cf3129a10742c633842ca5c5ef0840a3039562
DIRTY producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
OTHER producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
UNPUSHED producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
HEAD producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 abdc88c52b909cfc1eb658ae97bd9defc8f640e7
DIRTY producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
OTHER producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
UNPUSHED producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
HEAD producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 ee299e106ca0a79fc5710666a9bcb3a9587f4677
DIRTY producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
OTHER producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
UNPUSHED producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220/deploy/producer-4f5a613f383d3776db0be64eccc05e2d89af4a86/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220/deploy/producer-66cf3129a10742c633842ca5c5ef0840a3039562/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220/deploy/producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-smoke-reval-20261220/deploy/producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677/.git
LINKS-IN 0
BORROWERS 0
UNREAD 0
TARGET submit-r
FOLDER /pscratch/sd/j/josephrb/ensemble-final-reval-20261220
PARENT LOCKED 0
KIND deploy 1784 LOCKED 0
KIND job 2 LOCKED 0
KIND logs 6 LOCKED 0
KIND main 44 LOCKED 0
KIND refs 24 LOCKED 0
KIND refs-tar 2 LOCKED 0
KIND repeat 40 LOCKED 0
KIND top 12 LOCKED 0
KIND all 1914 LOCKED 0
OUTSIDE 0
HEAD wrapper b5ee4f7fde9f60e590c2e6565de74afd3232e956
DIRTY wrapper 0
OTHER wrapper 0
UNPUSHED wrapper 0
HEAD producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 4f5a613f383d3776db0be64eccc05e2d89af4a86
DIRTY producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
OTHER producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
UNPUSHED producer-4f5a613f383d3776db0be64eccc05e2d89af4a86 0
HEAD producer-66cf3129a10742c633842ca5c5ef0840a3039562 66cf3129a10742c633842ca5c5ef0840a3039562
DIRTY producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
OTHER producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
UNPUSHED producer-66cf3129a10742c633842ca5c5ef0840a3039562 0
HEAD producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 abdc88c52b909cfc1eb658ae97bd9defc8f640e7
DIRTY producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
OTHER producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
UNPUSHED producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7 0
HEAD producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 ee299e106ca0a79fc5710666a9bcb3a9587f4677
DIRTY producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
OTHER producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
UNPUSHED producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677 0
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-reval-20261220/deploy/producer-4f5a613f383d3776db0be64eccc05e2d89af4a86/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-reval-20261220/deploy/producer-66cf3129a10742c633842ca5c5ef0840a3039562/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-reval-20261220/deploy/producer-abdc88c52b909cfc1eb658ae97bd9defc8f640e7/.git
WORKTREE /pscratch/sd/j/josephrb/ensemble-final-reval-20261220/deploy/producer-ee299e106ca0a79fc5710666a9bcb3a9587f4677/.git
LINKS-IN 0
BORROWERS 0
UNREAD 0'
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
[ -n "$TARGETS" ] || stop "no target"
for t in $TARGETS; do target "$t" || stop "unknown target"; keep_guard "$PW"; done
[ "$FACTS" != PENDING ] || stop "the list's facts are not pinned yet (FACTS is PENDING)"
survey || UNREAD=$((UNREAD + 1))
all=
for t in $TARGETS; do
  target "$t"
  have=$(facts "$t") || stop "$t cannot be checked: $(tail -n 1 <<< "$have")"
  while IFS= read -r m; do grep -qxE -- "$m" <<< "$have" || stop "$t: not among the facts: $m"; done <<< "$(must)"
  [ "$(grep -c '^WORKTREE ' <<< "$have")" = "$(wc -w <<< "$PC")" ] || stop "$t: another folder is a worktree of $W"
  all+=${all:+$'\n'}$have
done
[ "$all" = "$FACTS" ] || stop "the facts differ from the list's: $(diff <(echo "$FACTS") <(echo "$all") | sed -n 2p)"
for t in $TARGETS; do target "$t"; echo "PRECHECK OK $PW"; done
for t in $TARGETS; do
  target "$t"
  keep_guard "${PW:?}"
  rm -rf --one-file-system -- "${PW:?}" || stop "rm $PW failed"
  [ ! -e "$PW" ] && [ ! -L "$PW" ] || stop "$PW still exists"
  echo "REMOVED $PW"
  [ "$TR" = "$PW" ] && continue
  x=$(kept) || stop "what stays in $TR cannot be read"
  grep -qxF -- "KEPT $x" <<< "$FACTS" || stop "what stays in $TR has changed: KEPT $x"
  echo "KEPT $x"
done
echo "end=$(date -u +%FT%TZ) rc=0"
