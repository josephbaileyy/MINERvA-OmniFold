#!/bin/bash
# The fs4 T1 cells' login script (fs4-t1-fleet-20261220; DIR-RULING-T1-FLEET-PKG-1220): connect_fs4_t1.sh sends it as
# its verified snapshot on stdin, `bash -s <mode> <M> [<STEP_LEFT> <RUN_TL>]` on a NERSC login node. Derived from
# fs4-t0-fleet-20261214/login_t0.sh (its gates, pins, quota and readback kept) for the T1 chain of
# fix-study-20261209/step4/t1-code/README.md ("The sbatch lines the chain plan must carry") at the shapes of errata 6 and
# 8 (STEP4-T1-INTERFACE-SPEC-ERRATUM-6.md, -8.md): run jobs GPU regular, RUN_TL = 00:45:00; prep and the
# readouts GPU debug, 00:30:00; all -A m3246_g -C gpu, 8 lanes per node, one row per lane. Modes:
#   deploy:          a sparse clone at M (the CONE block's folders only, at most DEPLOY_CAP files) as the NEW root's deploy;
#                    checks the folders, the count and the bound files;
#   queue:           fs4_t1_queue.py writes the queue at the root; its 60 committed sums; the input pins;
#   pilot:           (erratum 8 section 3) the second one-node pilot, fs4t1_pilot, GPU regular 01:15:00, in its own directory;
#                    it needs the deploy only, not the queue at the root
#   pilot-clean:     only if the pilot was ended before its own clean-up: deletes its products/, unread; logs/ stays
#   submit:          the pre-checks (T1's 121 at-risk scratch files among them), then ONE connect's six sbatch lines, each afterok on the one before:
#                    fs4t1_prep (8 nodes) -> fs4t1_run_0, _1, _2 (10 each) -> fs4t1_run_3 (8) -> fs4t1_readout_main (1);
#   aside:           (T1-EXIT-1224) after run job 1 of the first chain failed (RUN1): compares each of its products with its
#                    sidecar, prints the result, then moves them and log-run-1 out of the root into ASIDE. It deletes nothing;
#   submit-rest:     (T1-EXIT-1224) the pre-checks, prep and run_0 done, run_1 set aside, no product of run jobs 1 to 3 there, then
#                    fs4t1_run_1, _2 (10 nodes each) -> fs4t1_run_3 (8) -> fs4t1_readout_main (1), each afterok on the one before;
#   aside-readout:   (T1-READOUT-1227) after the readout of the chain failed (READ1): renames its log folder and read/ out of the
#                    root into ASIDE_R. It deletes nothing, and refuses if a report is there;
#   submit-readout:  (T1-READOUT-1227) prep and run_0 to run_3 done, the failed readout set aside; the readout's two exact
#                    comparisons repeated here (fs4t1_tie_check.py), and only if both are equal fs4t1_readout_main (1), on no other job;
#   submit-fallback: (its own later GO) fs4t1_run_fallback (5 nodes) -> fs4t1_readout_fallback (1).
# Every sbatch line is read back with scontrol (JobId, JobName, Account, QOS, NumNodes, TimeLimit, Features,
# Dependency); any mismatch scancels EVERY job this connect submitted, newest first, then STOPs (LR's ruling 2,
# 2026-12-20). Job names are cov2d's FAMILIES (fence_t1_fleet r0.1). STEP_LEFT (submit modes) is t1-go.txt's
# step_left, checked by the launcher; the same value goes to every job under the root (t1-code README).
# Any failed check prints "STOP: <why>" and exits nonzero; a pass ends "<MODE>-OK ...".
# The SUMS and CONE blocks and T0M_SHA/T0R_SHA below are GENERATED (make_t1_fleet.py): the deploy's bound files' blobs at M,
# checked against M by the launcher before it connects and against the clone here, in every mode; and the sha256 of
# T0 FULL's two read/ files as committed in its fetch receipt.
# The whole body is one { ...; exit; } group: bash reads it all from stdin before running any of it, so a child that
# reads stdin cannot eat the rest of the script (bash -s), and every child's stdin is /dev/null.
{
set -u
shopt -u nocasematch nocaseglob   # read6 (A2): an inherited BASHOPTS cannot make a match case-blind
MODE=${1:-}; M=${2:-}; STEP=${3:-}; RUN_TL=${4:-}
exec < /dev/null
# --- environment-bound constants (the test rewrites only this block)
OUT=/pscratch/sd/j/josephrb/fs4-t1-20261222
D=/pscratch/sd/j/josephrb/fs4-t1-20261227-deploy         # the three before, fs4-t1-20261222-deploy, -20261223- and -20261224-, are still there
ASIDE=/pscratch/sd/j/josephrb/fs4-t1-20261222-aside-run1   # beside the root, so nothing that lists the root sees it
ASIDE_R=/pscratch/sd/j/josephrb/fs4-t1-20261222-aside-readout1   # the same for the failed readout
PILOT=/pscratch/sd/j/josephrb/fs4-t1-pilot-20261223
CLEAN=/pscratch/sd/j/josephrb/fs4-t1-pilot-20261223/products   # the one folder pilot-clean deletes
PS=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold.git
NHOME=/global/homes/j/josephrb
JPATH=/usr/bin:/bin
QBASH=/bin/bash
NPY=/usr/bin/python3
NPZ=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/of_inputs_5d.npz
BKG=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs/bkg_dump.npz
NPZ_SHA=07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f
BKG_SHA=2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955
T0OUT=/pscratch/sd/j/josephrb/fs4-20261210b
# --- end of the block
T0M_SHA=7ae20ea015d23ca11eb08ba1b8f642c6caa17549059f5204d032b361513bdb26
T0R_SHA=51fddc1adf1410a441b5e2bd447c1bcd3abe640bbe297ec3a75b95b7a142ef9a
PILOT1=63735228           # erratum 7's pilot, which ran out of memory: its job is still in sacct's last 14 days
CHAIN1="63796798 63796799 63796800"   # the first chain's jobs that started: prep, run_0, run_1
RUN1=63796800             # its run job 1, which failed: one row crashed in an exit routine (KNOWN_ISSUES 176)
CHAIN2="$CHAIN1 63818823 63818824 63818825 63818826"   # and the second submit's: run_1, run_2, run_3, the readout
READ1=63818826            # its readout, which stopped before it computed anything (#2926)
QN=60                     # fs4_t1_queue.sha256's files at the root (48 before erratum 8's 38 nodes)
ARN=121                   # T1's at-risk scratch files (the copy receipt of 2026-12-22): 100 sigma, 21 stability
# The GPU bind of T0 FULL (login_t0.sh SB) with each line's -N, -q, --time, name and dependency: on the command line
# they override sbatch_fs4_t1.sh's #SBATCH --account=m3246 --constraint=cpu --qos=debug --nodes=8 --time=00:30:00.
SB=(-A m3246_g -C gpu --gpus-per-node=4 --exclusive --no-requeue)
# The readouts' threads. The readout requires two results bit for bit, and numpy's products can differ in the last bits with the
# number of threads: its job and the check before it use the same single one (the director, 2026-12-24). A run job sets its own.
ONE_THREAD=(OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1)
TIE_S=660                 # the check ends itself after 600 s; this is the outer limit
LANES=8                   # the job's T0_LANES: 8 lanes per node, one row per lane (erratum 6)
FRE='^gpu(&a100)?$'       # Slurm's Features readback of -C gpu: "Features=gpu&a100" on Perlmutter (T0 receipts)
# The shapes of errata 6 and 8, read back exactly: run jobs regular at RUN_TL (t1-go.txt's run_tl, 00:45:00 only, also
# the runner's eighth argument), prep and readouts debug 00:30:00, the pilot regular 01:15:00.
RUN_Q=regular; RUN_QRE=gpu_regular
DBG_Q=debug; DBG_QRE=gpu_debug; DBG_TL=00:30:00
PILOT_TL=01:15:00
# CAP_LEFT per job: 0.6 node-h per run node (LR's ruling 6, 2026-12-20): it leaves 240 s before the first task. 0.3 per
# prep node.
# The readouts' 0.1 is LR's later ruling (2026-12-20, from infra-247's read of #2459): at 0.3 on one node fits() left
# <= 120 s before T0, less than the product sha256 check plus a lagging sacct; 0.1 leaves 840 s (no gate in a readout).
CAP_PREP=2.4; CAP_READ=0.1; CAP_RUN=6.0; CAP_RUN3=4.8; CAP_FB=3.0
# pscratch NEED per set (LR's ruling 5): main 3 GiB / 12000 inodes, fallback 0.5 GiB / 1500. The pilot leaves records only; the fallback's
# figures cover its 5 products while it runs.
MAIN_NEED_B=3221225472; MAIN_NEED_I=12000; FB_NEED_B=536870912; FB_NEED_I=1500
# one readout: its list, manifest (2.1 MB), report and logs, in at most 20 files and folders
RD_NEED_B=104857600; RD_NEED_I=100
# The deploy's NEED: its inode cap (a sparse clone, about 3,700; a full one is about 66,000) and 1.5 GiB (.git about 0.8).
DEPLOY_NEED_B=1610612736; DEPLOY_CAP=3750
# The limits are ABSOLUTE (the director, 2026-12-23): deploy, pilot and the main chain stay at or under 18.4 TiB and
# 9,200,000 files with 30,000 files kept spare below that. The fallback is not in that ruling: it keeps the 90% rule's
# own edge on a 20.00TiB / 10.00M quota (90% of one display unit less: 17.991 TiB, 8,991,000 files).
T1_LIM=(20231013951078 9200000 30000); FB_LIM=(19781313695318 8991000 0)   # bytes, files, spare files
stop() { local rc=$1; shift; echo "STOP: $*"; exit "$rc"; }
echo "fs4-t1 login: mode=$MODE M=$M host=$(hostname) start=$(date -u +%FT%TZ)"
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop 2 "M is not 40 hex"
case "$MODE" in
  deploy|queue|pilot|pilot-clean|aside|aside-readout) [ -z "$STEP$RUN_TL" ] || stop 2 "mode $MODE takes no STEP_LEFT and no RUN_TL" ;;
  submit|submit-rest|submit-readout|submit-fallback)
    { [[ $STEP =~ ^[0-9]{1,2}(\.[0-9]{1,4})?$ ]] && awk -v s="$STEP" 'BEGIN { exit !(s > 0 && s <= 40) }'; } \
      || stop 2 "STEP_LEFT [$STEP] is not a decimal in (0, 40]"
    [ "$RUN_TL" = 00:45:00 ] || stop 2 "RUN_TL [$RUN_TL] is not 00:45:00" ;;
  *) stop 2 "unknown mode [$MODE]" ;;
esac
[[ $T0M_SHA =~ ^[0-9a-f]{64}$ && $T0R_SHA =~ ^[0-9a-f]{64}$ ]] || stop 9 "the generated T0 pins are not filled"
[ -z "${SLURM_JOB_ID-}" ] || stop 3 "inside a job"
# cov2d parity with login_arrays_a.sh and login_f0.sh (director 2026-12-15): in every mode, before anything is written,
# refuse while a cov2d job of ours from the last 14 days is in a non-terminal state. The three lines are theirs.
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop 3 "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || stop 3 "could not read sacct's rows"
[ -z "$cv" ] || stop 3 "a cov2d job is unended: $cv"
echo "cov2d: no unended cov2d job in sacct's last 14 days"
T=$(mktemp -d "${TMPDIR:-/tmp}/fs4t1.XXXXXX") || stop 3 "mktemp -d"
trap 'rm -rf -- "${T:?}"' EXIT
ATRISK=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/t1-atrisk-copy-20261222/receipts/files-20261222/COPY.tsv
cat > "$T/bound.sha256" <<'SUMS'
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
3630d89794b0b8de1e14dd9d2f265bc4469245ce8775c2ad902789595baa8e16  nd-unfolding/sbatch_fs4_t1.sh
f797dff22648d2218390df09fff31c44a92689160c22a136ae483db3ac339e43  nd-unfolding/fs4_row_exit.py
b5db39b979ee4146e89eabec18541971a386b3b25956b2eb152d9a7e93f4df0e  nd-unfolding/sbatch_fs4_t0.sh
950c6aab3c61f97ae55ceaac920ef36c7a45c027e4cfa400c575cc8699b1858c  nd-unfolding/fs4_t1_queue.sha256
1688f1a3f6d34f73759c4cc4c140b0ec7ceda80d8d1c7cc33d21b37d9f88776f  nd-unfolding/fs4_t1_entry.py
0999ef93c4106879d94da16b60faecbfb762cbba951534fc87d3d5d43679f13f  nd-unfolding/fs4_t1_members.py
1dc5543f8550016b7cef78baf739bc08d7ffa4ccea7bb0a17fceeb50e3c290ef  nd-unfolding/fs4_t1_queue.py
3bfbfd9c260059e97387092f1eb7b6718659db88a31ddfb903c0a65b9d73cbfb  nd-unfolding/fs4t1_manifest.py
53dfc3cf4c5930edc9f2a11bd1e6c3d050d1b6510e6187602b556371009a732b  nd-unfolding/fs4t1_readout.py
070ad6087bc9a8fe91c2b3d37c1ca86e663f459e5c4d6413199f39996789561c  nd-unfolding/fs4t1_tie_check.py
d9d7a017d2aac296232bb66682c741987982f4543250aa0fed79c679e8a83d52  nd-unfolding/sbatch_fs4_t1_pilot.sh
e0125b29599fc003a2334d1e83e36cd97a546f5f4d258150ee87925eaee06420  nd-unfolding/fs4_t1_pilot.py
e1260e8dec2d39cb4653a8b4b02a198d04ea103d548a2d90b5f003f0b8044c35  nd-unfolding/adopt_unified_5d.py
f151eb9dcf286e4ce0bd2d514f2e6b367591d6515445ab6f4930b20850af8c85  nd-unfolding/eavail_pion_mass.py
391fdc82d57357433c52c723599aec86a846564a83d09b70378d5c0fb7a3677b  nd-unfolding/estimator_stability_analyze.py
03b85a6fb5d9ee97cb4e489ee69186f208a4d7d8c261b40dd9d64e4e41b81415  nd-unfolding/estimator_stability_probe.py
439e92262c85a86b4aca6b7e368972d2cc0a12bca3c55eb02e5ec019b927965a  nd-unfolding/fb_pilot_edges.py
b55ea40d3691521248813b1702d7c3442aa7564e9956d1a8d211a1522371cd09  nd-unfolding/fb_pilot_gates.py
478316c13b2d902cebbb56e68c3e2762ecc49f57063a545ff87c0fdf9678e464  nd-unfolding/fb_pilot_probe.py
72fafe733e2e2f5a40497ebead904f19b671b1291efb0f4d0fc5fe0b4fa7b6b5  nd-unfolding/fb_pilot_s.py
0dfa722c2b74abed09fb255ccb7c0e80e6c55eb922ea1326dd74e6c880697aa2  nd-unfolding/fd_f0_regrade.py
75cb60531ea87f0738d26842183babbe16c3bdab9817548326492e7e675bd28c  nd-unfolding/flux_universe.py
6ed3cd5425553f40615705e8ebf3d98d1c728ccefdb0d5c1f73902cd84f4fda2  nd-unfolding/fs4_manifest.py
5fba18cc764d95d1f61a5847d67f66465bd84ad9e7565f07d94711b1a0c23898  nd-unfolding/fs4_readout.py
3e2d33e3bd07d6bca62af48ddd7000c883fd15f83a5d43f2ba9a0d5e889fd601  nd-unfolding/fs4_t0_entry.py
a1b4c60bf7c790deeaabbf859ab37273858bacf7c6944bbbb82661c28d684a6a  nd-unfolding/fs4_t0_queue.py
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582  nd-unfolding/omnifold_nn_core.py
11435361c800cbe08c823953403f731a4911cd19da86200841c30997d0121d29  nd-unfolding/p4_lib.py
c70319c06907d2e099cca908b012025b6343b5d52cf380444a2fcacb594ab976  nd-unfolding/project_cov_nd.py
b2e6785837470d8ea815061e39df071e007a48459eb6b178d84e86ec03bde471  nd-unfolding/rounding_mechanism_probe.py
b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7  nd-unfolding/s1_assemble.py
043f5234841a7f768523a2ca9f1a6f0aef0ee5f4c1cf99cac8b75b16cea12c27  nd-unfolding/s5c_assemble.py
e47f0d8f5677f53fe80f8d9d44b461788e0677992574877922b462d0e25ce37c  nd-unfolding/s5c_coverage.py
b2b6de988660a9d914ea6dc2aa5a8f042ffac7fb4ed70a24552dc779d7ec206c  nd-unfolding/s5c_pseudo.py
3e0b3975c0893f1e7506359b1ea956d2beadc0025bc494afca4b4ba8d4c0b6df  nd-unfolding/s5c_samplesize.py
1e25d57bd862c84169d9edd4abd57e8aa0e7deb1b35c7cbe3332cc9b14c362de  nd-unfolding/s5c_unfold.py
cc00829eb7baf2e64cbeb9165fd89a3ef232c54fdb7d354c3688542d6e73514a  nd-unfolding/s5e_analyze_candidate.py
bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7  nd-unfolding/s5e_candidate.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f  nd-unfolding/s5e_deform.py
c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1  nd-unfolding/s5e_trace.py
029745a40c0b35edd313fd03c19ae1524d774f14ce4842e6e60728cbd69f9945  nd-unfolding/s5n_pseudo.py
789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab  nd-unfolding/s5p_nullexp.py
7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185  nd-unfolding/s5p_numerics.py
26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71  nd-unfolding/s5p_stage1_inspect.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913  nd-unfolding/s5p_truths.py
805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80  nd-unfolding/s5p_universe.py
2161e7ca3c5bbacdac69b6b59456c8a5d5fba2e4b9c3047a531d6467f01b6d22  nd-unfolding/seed_offset_policy.py
c5ab5ca49e9b766140f26891a33b5665099daee33816f3a0247a23869a884267  nd-unfolding/unfold_nd_omnifold_unbinned.py
dde84d0a36b9bb7b2b747b27f3d6b3aa86e9bc004003d20a9f3ac0c0d6bb4977  nd-unfolding/uq_math.py
6f08a1b0e358c48340295eadf877a0ab538a4d3afcbf78092417df39a9c5d9cc  nd-unfolding/writer_temp.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5  nd-unfolding/xsec_nd.py
6090dca4d191066fdcd768dd9770dd269e78b94f0c47a24cde66d9fbd3b71d64  nd-unfolding/z_assembly.py
1fbc7cf625e848cf55337a63525ac6e50a727cecb5a7174ae5dee78d10268c0f  nd-unfolding/z_contract.py
827679e265e38c70d75ee2a6e2bfcca6f833225000a90f59cbd9aadbcf155212  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix/ratio-relocation.json
0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208/pins.json
b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208/relocation.json
653356ae56087ea74621e61a60c829d63be9a9f15b0b35941e641b22f0be8ea3  docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/readout/readout-2/fd_stab.json
d54fd7c9641901736e58430e666db1ee782a54d9c95bf4439541872567c39c93  docs/orchestration/state/s5c/contract.json
84266e309d1aae0d2db1db315750b8164413a7d0125fcaa4a6c9b25834261a2c  docs/orchestration/state/s5e/cand/assess_receipt.json
f08807257df15b440fc1b4737296cda07eeead4dcf1bbee0b10de0a24d8d490c  docs/orchestration/state/s5e/diag/diag_receipt.json
3d65e628432f40a2804cc90646d52242c9381e085dc5c3b7bf2d01c3520c3c6a  docs/orchestration/state/s5e/cand-assess-tasks.tsv
b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89  nd-unfolding/pv-ladder/readouts/h2_definition.json
267c6c7cd2ad22bb857e024c382a75b29d1079845cbf692c97ff6e315ab85666  docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/INVENTORY.sha256
4aa24612dd1f87921ba07ce8f0846c66ff3b718cb91e3428fdd02b7f2d531ad7  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/t1-atrisk-copy-20261222/receipts/files-20261222/COPY.tsv
SUMS
NB=$(awk 'END { print NR }' "$T/bound.sha256")
[ "$NB" -gt 0 ] || stop 9 "the bound list is empty"
# The deploy's folders (GENERATED, make_t1_fleet.CONE): a cone-mode sparse checkout holds each one whole, and the files
# directly in each of its parents. cone_check.py shows it holds every repo file the pilot and the main chain import or open.
cat > "$T/cone.txt" <<'CONE'
2d-unfolding
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step3/rerun/receipts/fetch-62950872
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/t0-fix
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-package/newpins-20261208
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/t1-atrisk-copy-20261222/receipts/files-20261222
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/connect
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/full
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/readout/readout-2
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/manifests
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rounding-stability-20261106/pilot-fb/code7
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/stab
docs/orchestration/state/measurement-paper/5d-design-20261023/stage0
docs/orchestration/state/s5c
docs/orchestration/state/s5e
docs/orchestration/state/s5n
docs/orchestration/state/s5p/ratios/altR
docs/orchestration/state/s5p/ratios/nullsF
docs/orchestration/state/s5p/ratios/nullsJ
lib
nd-unfolding/pv-ladder/readouts
nd-unfolding/uq_4d
unbinned_unfolding/python
CONE

cone_ok() {   # the deploy's sparse checkout is the CONE block, not one folder more or less, with a full index
  local sl si
  sl=$(git -C "$D" sparse-checkout list) || stop 9 "git sparse-checkout list in the deploy"
  [ "$sl" = "$(cat "$T/cone.txt")" ] || stop 9 "the deploy's folders are not the CONE list"
  si=$(git -C "$D" config --get index.sparse) || stop 9 "git config index.sparse in the deploy"
  [ "$si" = false ] || stop 9 "the deploy has a sparse index [$si]"
  echo "cone: the deploy holds the $(awk 'END { print NR }' "$T/cone.txt") folders of the CONE list"
}

bound_ok() {   # the deploy is at M, clean, and holds the bound files' bytes
  local h st ok n
  [ -d "$D" ] && [ ! -L "$D" ] || stop 9 "no deploy $D"
  h=$(git -C "$D" rev-parse HEAD) || stop 9 "git rev-parse in the deploy"
  [ "$h" = "$M" ] || stop 9 "the deploy is at $h, not M"
  cone_ok
  st=$(git -C "$D" --no-optional-locks status --porcelain) || stop 9 "git status in the deploy"
  [ -z "$st" ] || stop 9 "the deploy is not clean: ${st:0:300}"
  ok=$(cd "$D" && sha256sum --strict -c "$T/bound.sha256" 2>&1) || stop 9 "the bound files differ: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$NB" ] || stop 9 "$n of $NB bound files OK"
  echo "bound: the $NB bound files in the deploy are their bytes at M"
}
queue_ok() {   # the queue at the root: QN files, each OK against the deploy's committed sums
  local ok n
  n=$(awk 'END { print NR }' "$D/nd-unfolding/fs4_t1_queue.sha256") || stop 4 "the deploy's fs4_t1_queue.sha256"
  [ "$n" = "$QN" ] || stop 4 "fs4_t1_queue.sha256 lists $n files, not $QN"
  ok=$(cd "$OUT" && sha256sum --strict -c "$D/nd-unfolding/fs4_t1_queue.sha256" 2>&1) || stop 4 "queue sums: ${ok:0:600}"
  n=$(printf '%s\n' "$ok" | grep -c ': OK$')
  [ "$n" = "$QN" ] || stop 4 "$n of $QN queue files OK"
  echo "queue: the $QN queue files at $OUT are OK against the deploy's sums"
}
pins_ok() {   # pins_ok <path> <sha256> ...: each read with O_NOATIME, never followed through a link
  "$NPY" -I -c 'import hashlib, os, sys
a = sys.argv[1:]
for p, w in zip(a[::2], a[1::2]):
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME); h = hashlib.sha256()
    while True:
        b = os.read(fd, 1 << 24)
        if not b: break
        h.update(b)
    os.close(fd); g = h.hexdigest(); print(g, p, "ok" if g == w else "MISMATCH")
    if g != w: sys.exit(4)' "$@" || stop 4 "input pins"
  echo "pins: $(( $# / 2 )) input files ok"
}
atrisk_ok() {   # T1's at-risk scratch files (NERSC may delete a file 56 days after its last read), each at the sha256 of
  # the committed copy receipt, which the deploy holds at its bound bytes. EVERY missing or different file is named, then
  # it STOPs. Read with O_NOATIME, as the copy was, and never through a link
  "$NPY" -I -c 'import errno, hashlib, os, sys
base, lst, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
with open(lst) as fh:
    rows = [l.rstrip("\n").split("\t") for l in fh]
if rows[0] != ["set", "sha256", "bytes", "mtime", "atime", "path"] or len(rows) - 1 != n:
    print("the at-risk list is not the receipt of %d files" % n); sys.exit(1)
bad = 0
for r in rows[1:]:
    p = os.path.join(base, r[5]); why = None
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)
    except OSError as e:
        why = "MISSING" if e.errno == errno.ENOENT else "UNREADABLE (%s)" % errno.errorcode.get(e.errno, e.errno)
    else:
        h = hashlib.sha256()
        while True:
            b = os.read(fd, 1 << 24)
            if not b: break
            h.update(b)
        os.close(fd)
        if h.hexdigest() != r[1]: why = "DIFFERENT"
    if why: print("%s\t%s" % (why, r[5])); bad += 1
print("at-risk files: %d of %d at the receipt sha256" % (n - bad, n))
sys.exit(1 if bad else 0)' "$PS" "$D/$ATRISK" "$ARN" || stop 4 "at-risk files are missing or different (named above): the put-back step has its own GO"
}
SUBMITTED=()              # this connect's job ids, oldest first
cancel_all() {   # cancel_all <why>: scancel every job this connect submitted, newest first, then STOP 5
  local why=$1 k id sc bad=0
  for (( k=${#SUBMITTED[@]}-1; k>=0; k-- )); do
    id=${SUBMITTED[$k]}
    if scancel "$id"; then sc=0; else sc=$?; fi
    echo "scancel $id rc=$sc"
    [ "$sc" = 0 ] || bad=1
  done
  [ "$bad" = 0 ] || stop 5 "$why; a scancel failed: a job may still be queued (submitted: ${SUBMITTED[*]})"
  stop 5 "$why: cancelled ${SUBMITTED[*]}"
}
submit() {   # submit <job name> <QOS ERE> <nodes> <TimeLimit> <afterok job id or -> <sbatch args...>: one sbatch, Slurm's
  # readback, and on any mismatch cancel_all (this job and every earlier one of this connect)
  local jn=$1 qre=$2 nn=$3 tl=$4 dep=$5 out rc id q n t j i a f y src prc dre thr=()
  shift 5
  # the sbatch and its readback are not split by a signal; timeout's -k 10 still ends us. PIPE too (infra-247's read,
  # F1): under ssh -T stdout is a pipe, and a client gone mid-chain would kill bash at its next echo, after a job is
  # queued and before its readback or cancel_all; ignored, the echo fails and the chain runs to its end or its cancel
  trap '' INT TERM HUP PIPE
  case "$jn" in fs4t1_readout_*) thr=("${ONE_THREAD[@]}") ;; esac
  # every status is taken in an if (read5: nothing here depends on bash -e being off), and once a job id exists every
  # path either prints SUBMITTED after a full match or reaches cancel_all
  if out=$(/usr/bin/env -i HOME="$NHOME" PATH="$JPATH" T0_LANES="$LANES" ${thr[@]+"${thr[@]}"} sbatch "$@" 2>&1); then rc=0; else rc=$?; fi
  echo "$out"; echo "sbatch_rc=$rc"
  id=$(printf '%s\n' "$out" | sed -n 's/^Submitted batch job \([0-9][0-9]*\)$/\1/p')
  if [ -z "$id" ]; then   # sbatch may have made the job and printed no id (an rc!=0 timeout): squeue by name finds it
    if lost=$(squeue --me -h -n "$jn" -o '%i'); then
      for x in $lost; do [[ $x =~ ^[0-9]+$ ]] && SUBMITTED+=("$x"); done
    else
      lost="squeue failed: a $jn job may exist"
    fi
    [ "${#SUBMITTED[@]}" = 0 ] && stop 5 "no job id from sbatch for $jn (rc $rc); squeue by name: ${lost:-none}"
    cancel_all "no job id from sbatch for $jn (rc $rc); squeue by name: ${lost:-none}"
  fi
  [ "$(printf '%s\n' "$id" | awk 'END { print NR }')" = 1 ] || { [ "${#SUBMITTED[@]}" = 0 ] && stop 5 "sbatch printed more than one job id for $jn"; cancel_all "sbatch printed more than one job id for $jn"; }
  SUBMITTED+=("$id")
  if [ "$dep" = - ]; then dre='\(null\)'; else dre="afterok:$dep(\((unfulfilled|fulfilled)\))?"; fi
  # read4/read5 (A2): scontrol's stdout only, from a file; its exit must be 0; the bytes must be printable ASCII or
  # newline; tokens split on space and newline, and each of the eight keys must be exactly one token's key.
  if scontrol show job "$id" > "$T/scontrol.out" 2> "$T/scontrol.err"; then src=0; else src=$?; fi
  echo "scontrol_rc=$src"
  if [ -s "$T/scontrol.err" ]; then echo "scontrol stderr:"; head -c 4096 "$T/scontrol.err" | cat -v || true; fi
  if "$NPY" -I -c 'import sys
K = ("JobId", "JobName", "Account", "QOS", "NumNodes", "TimeLimit", "Features", "Dependency")
with open(sys.argv[1], "rb") as fh:
    raw = fh.read(65537)
if len(raw) > 65536:
    print("readback over 64 KiB"); sys.exit(1)
if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)):
    print("readback has a byte outside printable ASCII"); sys.exit(1)
seen = dict((k, []) for k in K)
for tok in raw.decode("ascii").split():
    k, eq, v = tok.partition("=")
    if eq and k in seen:
        seen[k].append(v)
for k in K:
    for v in seen[k]:
        print(k + "=" + v)
bad = [k for k in K if len(seen[k]) != 1]
if bad:
    print("readback keys not exactly once: " + " ".join(bad)); sys.exit(1)
with open(sys.argv[2], "w") as fh:
    fh.write("".join(seen[k][0] + "\n" for k in K))' "$T/scontrol.out" "$T/readback.vals" > "$T/readback.txt" 2>&1; then prc=0; else prc=$?; fi
  cat "$T/readback.txt" || true
  squeue -h -j "$id" -o '%i|%j|%T|%r|%S|%q|%l|%D' || echo "squeue_rc=$?"
  # read6 (A2): the values come only from the parser's own file, read by builtins inside the if
  if [ "$rc" = 0 ] && [ "$src" = 0 ] && [ "$prc" = 0 ] && { IFS= read -r i && IFS= read -r j && IFS= read -r a && IFS= read -r q && IFS= read -r n && IFS= read -r t && IFS= read -r f && IFS= read -r y; } < "$T/readback.vals" && [ "$i" = "$id" ] && [ "$j" = "$jn" ] && [ "$a" = m3246_g ] && [[ $f =~ $FRE ]] && [[ $q =~ ^($qre)$ ]] && [[ $n =~ ^$nn(-$nn)?$ ]] && [ "$t" = "$tl" ] && [[ $y =~ ^$dre$ ]]; then
    echo "SUBMITTED JobId=$id JobName=$jn Account=$a QOS=$q NumNodes=$n TimeLimit=$t Features=$f Dependency=$y"
    return 0
  fi
  cancel_all "Slurm's readback of $id is not $jn / m3246_g / $FRE / $qre / $nn nodes / $tl / dependency $dep, one of each (rc $rc, scontrol $src, parse $prc)"
}
quota_ok() {   # quota_ok <need bytes> <need inodes> <limit bytes> <limit inodes> <spare inodes>: showquota's one pscratch
  # row, read afresh by each step; used + NEED (+ the spare files) stays <= the ABSOLUTE limit in space AND inodes. The
  # limits were set on a quota of 20 TiB and 10,000,000 files, so a smaller printed quota STOPs. Each printed figure may
  # be rounded, so used counts one display unit more (eav139 order3, read b3-p-r2). Read4-6 (A2): stdout and stderr each to its own file (no byte
  # dropped by a command substitution, and never merged, so one stream cannot splice into a line of the other: read6);
  # the table may be on either (the receipts were captured 2>&1, so either is accepted: the director, 2026-12-17) but on
  # exactly one; each stream at most 64 KiB of printable ASCII. That stream must hold ONE table: a border, the header,
  # a border, rows that each match every cell, a closing border; no table-shaped line (| or +, however indented)
  # outside it; exactly one row whose filesystem cell is pscratch.
  # Figures are bounded decimals compared in exact integers; the pscratch row's printed percents must agree with its
  # figures (a sanity check on columns, deliberately loose: one display unit on each of the three values). Anything
  # else STOPs (no override). Every status is taken in an if.
  local rc v
  if showquota > "$T/showquota.out" 2> "$T/showquota.err"; then rc=0; else rc=$?; fi
  head -c 65536 "$T/showquota.out" 2> /dev/null | cat -v || true
  if [ -s "$T/showquota.err" ]; then echo "showquota stderr:"; head -c 65536 "$T/showquota.err" 2> /dev/null | cat -v || true; fi
  [ "$rc" = 0 ] || stop 6 "showquota exited $rc"
  if v=$("$NPY" -I -c 'import re, sys
from fractions import Fraction as F
def no(why):
    print(why); sys.exit(1)
opath, epath = sys.argv[1:3]
if len(sys.argv) != 8 or not all(re.match(r"^[0-9]{1,14}\Z", x) for x in sys.argv[3:]): no("quota_ok arguments are not five small integers")
nb, ni, lb, li, sp = map(int, sys.argv[3:])
def stream(path, name):
    with open(path, "rb") as fh:
        raw = fh.read(65537)
    if len(raw) > 65536: no("showquota printed more than 64 KiB on " + name)
    if any(not (32 <= c < 127 or c == 10) for c in bytearray(raw)): no("showquota printed a byte outside printable ASCII on " + name)
    return raw.decode("ascii").split("\n")
def tabled(l):   # a table-shaped line, however indented (read6)
    return l.lstrip(" ").startswith(("|", "+"))
out, err = stream(opath, "stdout"), stream(epath, "stderr")
# read6 (A2): the streams are never merged, so no write on one can land inside a line of the other. The table must be
# on exactly one stream (stdout, or stderr alone); the other may carry only lines that are not table-shaped.
has = [n for n, ls in (("stdout", out), ("stderr", err)) if any(tabled(l) for l in ls)]
if len(has) != 1: no("showquota table lines on %s, not exactly one stream" % (" and ".join(has) or "neither stream"))
lines = out if has == ["stdout"] else err
c = r"\s*\|\s*"
head = "^\\|" + c.join(["\\s*File system", "Space used", "Space quota", "Space used \\(%\\)", "Inode used", "Inode quota",
                         "Inode used \\(%\\)"]) + "\\s*\\|$"
border = re.compile(r"^\+(-+\+){7}$")
num = r"(0|[1-9][0-9]{0,5})(?:\.([0-9]{1,4}))?"
pc = r"(0|[1-9][0-9]{0,2})(?:\.([0-9]))?%"
row = re.compile("^\\|\\s*([a-z]+)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)" + c + num + "(B|KiB|MiB|GiB|TiB|PiB)" + c + pc + c
                 + num + "(K|M|G|)" + c + num + "(K|M|G|)" + c + pc + "\\s*\\|$")
hs = [i for i, l in enumerate(lines) if re.match(head, l)]
if len(hs) != 1: no("showquota has no single header line")
h = hs[0]
if h < 1 or h + 1 >= len(lines) or not border.match(lines[h - 1]) or not border.match(lines[h + 1]):
    no("showquota header is not between two border lines")
e = h + 2
while e < len(lines) and not border.match(lines[e]):
    e += 1
if e >= len(lines): no("showquota table has no closing border")
ms = []
for l in lines[h + 2:e]:
    m = row.match(l)
    if not m: no("showquota table row not read: " + l[:200])
    ms.append(m)
for i, l in enumerate(lines):
    if (i < h - 1 or i > e) and tabled(l): no("showquota has a table line outside its one table: " + l[:200])
ps = [m for m in ms if m.group(1) == "pscratch"]
if len(ps) != 1: no("showquota table has %d pscratch rows, not 1" % len(ps))
m = ps[0]
BU = {"B": 1, "KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40, "PiB": 2**50}
IU = {"": 1, "K": 10**3, "M": 10**6, "G": 10**9}
def fig(i, d, u, units):   # (value, one display unit), exact
    q = F(10) ** -len(d or "")
    return (F(int(i)) + (F(int(d)) * q if d else 0)) * units[u], q * units[u]
def pcf(i, d):
    return F(int(i)) + (F(int(d), 10) if d else 0)
def agrees(u, q, p):   # the printed percent, +- one printed unit, meets used/quota, each +- one display unit
    (uv, uu), (qv, qu), (pv, pu) = u, q, p
    lo, hi = (uv - uu) * 100, (uv + uu) * 100
    return lo <= (pv + pu) * (qv + qu) and hi >= (pv - pu) * (qv - qu)
g = m.groups()
su, sq = fig(g[1], g[2], g[3], BU), fig(g[4], g[5], g[6], BU)
iu, iq = fig(g[9], g[10], g[11], IU), fig(g[12], g[13], g[14], IU)
ub, ui = su[0] + su[1], iu[0] + iu[1]
if sq[0] < 20 * 2**40 or iq[0] < 10**7: no("showquota pscratch quota is under 20 TiB or 10,000,000 files, which the limits were set on: " + m.group(0)[:200])
spc = (pcf(g[7], g[8]), F(1, 10) if g[8] else F(1)); ipc = (pcf(g[15], g[16]), F(1, 10) if g[16] else F(1))
if not (agrees(su, sq, spc) and agrees(iu, iq, ipc)): no("showquota pscratch percents disagree with its figures: " + m.group(0)[:200])
ab, ai = ub + nb, ui + ni + sp
ok = ab <= lb and ai <= li
print("pscratch after +%d bytes and +%d inodes, %d spare (one display unit added): space %.3f of %.3f TiB, inodes %d of %d: %s"
      % (nb, ni, sp, float(ab / 2**40), lb / 2.0**40, int(ai), li, "ok" if ok else "over"))
sys.exit(0 if ok else 1)' "$T/showquota.out" "$T/showquota.err" "$@" 2>&1); then rc=0; else rc=$?; fi
  printf '%s\n' "$v"
  [ "$rc" = 0 ] || stop 6 "pscratch quota: $(printf '%s\n' "$v" | tail -n 1)"
}

none_queued() {   # no fs4t1_ job of ours is pending or running. squeue's own status gates (unpiped: login_t0.sh's
  # `squeue | awk` took awk's status, so a failed squeue read as "none queued")
  local q
  q=$(squeue --me -h -o '%i %j') || stop 3 "squeue"
  q=$(awk '$2 ~ /^fs4t1_/' <<< "$q") || stop 3 "could not read squeue's rows"
  [ -z "$q" ] || stop 3 "an fs4t1_ job is already queued: $q"
}
log_done() {   # log_done <log dir>: its DONE is there, with no STOP or FAILED in it or in a node's directory
  local J=$OUT/$1 s
  [ -s "$J/DONE" ] || stop 4 "$1 left no DONE"
  for s in "$J/STOP" "$J/FAILED" "$J"/node-*/STOP "$J"/node-*/FAILED; do [ ! -e "$s" ] || stop 4 "$1 left $s"; done
}
run_tail() {   # run_tail <run job>...: those run jobs, then the main readout, each afterok on the job submitted before it (the
  # first on none, if this connect has submitted nothing yet)
  local k nn cap dep=()
  for k in "$@"; do
    nn=10; cap=$CAP_RUN; [ "$k" != 3 ] || { nn=8; cap=$CAP_RUN3; }
    dep=(); [ "${#SUBMITTED[@]}" = 0 ] || dep=(--dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes)
    submit "fs4t1_run_$k" "$RUN_QRE" "$nn" "$RUN_TL" "${SUBMITTED[-1]:--}" "${SB[@]}" -N "$nn" -q "$RUN_Q" --time="$RUN_TL" \
      --job-name="fs4t1_run_$k" ${dep[@]+"${dep[@]}"} \
      --output="$OUT/%x_%j.out" "$JOB" run "$D" "$M" "$OUT" "$cap" "$STEP" "$k" "$RUN_TL"
  done
  submit fs4t1_readout_main "$DBG_QRE" 1 "$DBG_TL" "${SUBMITTED[-1]}" "${SB[@]}" -N 1 -q "$DBG_Q" --time="$DBG_TL" \
    --job-name=fs4t1_readout_main --dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes \
    --output="$OUT/%x_%j.out" "$JOB" readout "$D" "$M" "$OUT" "$CAP_READ" "$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"
}
no_products() {   # no_products <run job>...: no row of them has a product or a sidecar under the root (a row refuses to overwrite)
  local k ps p n=0
  for k in "$@"; do
    ps=$(awk -F '\t' 'NR == FNR { if ($1 !~ /^#/) ids[$1]; next } ($5 in ids) { print $6 }' "$OUT/job-$k.tsv" "$OUT/products.tsv") || stop 4 "read products.tsv"
    [ -n "$ps" ] || stop 4 "products.tsv names no product of run job $k"
    while IFS= read -r p; do
      for p in "$OUT/$p" "$OUT/${p%.npz}.pfb.json"; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists"; done
      n=$((n + 1))
    done <<< "$ps"
  done
  echo "products: none of the $n rows of run jobs $* has one"
}
tie_ok() {   # the readout's two exact comparisons, on this node with one thread (fs4t1_tie_check.py: the 100 sigma files, T0's 18
  # closures and T0's two read/ files; nothing of T1). Both must be equal. Only lines of the check's own fixed forms are shown
  local rc want form
  /usr/bin/env -i HOME="$NHOME" PATH=/usr/bin:/bin "${ONE_THREAD[@]}" "$QBASH" --noprofile --norc -c 'source "$1/setup_salloc_env.sh" > /dev/null 2>&1 && cd "$1" && exec timeout -k 10 "$2" python3 -B nd-unfolding/fs4t1_tie_check.py --t0-manifest "$3/read/fs4-manifest-full.json" --t0-manifest-sha256 "$4" --t0-readout "$3/read/fs4-readout-full.json" --t0-readout-sha256 "$5" --repo .' \
    _ "$D" "$TIE_S" "$T0OUT" "$T0M_SHA" "$T0R_SHA" > "$T/tie.out" 2> "$T/tie.err"
  rc=$?
  form='^((sigma|T0 closures): (equal \([0-9]+ values\)|not equal, [0-9]+ of [0-9]+ values differ, largest relative difference [0-9][.][0-9]e[-+][0-9]+)|check not made: .{1,200})$'
  grep -E "$form" "$T/tie.out"
  echo "tie_rc=$rc; lines not shown: stdout $(grep -vcE "$form" "$T/tie.out"), stderr $(awk 'END { print NR }' "$T/tie.err")"
  want=$'sigma: equal (153 values)\nT0 closures: equal (36 values)'
  [ "$rc" = 0 ] && [ "$(cat "$T/tie.out")" = "$want" ] || stop 7 "the two comparisons are not both equal here, or were not made: nothing is submitted, and this goes to the director"
  echo "ties: both equal on $(hostname) with one thread"
}
JOB="$D/nd-unfolding/sbatch_fs4_t1.sh"
PJOB="$D/nd-unfolding/sbatch_fs4_t1_pilot.sh"

case "$MODE" in
deploy)
  [ ! -e "$D" ] && [ ! -L "$D" ] || stop 3 "$D exists"
  gv=$(git --version) || stop 3 "git --version"
  [[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] && [ $(( 10#${BASH_REMATCH[1]} * 1000 + 10#${BASH_REMATCH[2]} )) -ge 2036 ] \
    || stop 3 "git [$gv] is not 2.36 or later (the sparse deploy needs it)"
  quota_ok "$DEPLOY_NEED_B" "$DEPLOY_CAP" "${T1_LIM[@]}"
  git -c core.hooksPath=/dev/null clone -q --no-checkout "$URL" "$D" || stop 3 "git clone"
  git -C "$D" merge-base --is-ancestor "$M" origin/main || stop 9 "M is not on origin/main"
  git -C "$D" sparse-checkout set --cone --no-sparse-index --stdin < "$T/cone.txt" || stop 3 "git sparse-checkout set"
  git -C "$D" -c core.hooksPath=/dev/null -c advice.detachedHead=false checkout -q --detach "$M" || stop 3 "git checkout M"
  ni=$(set -o pipefail; find "$D" -xdev | wc -l) || stop 9 "count the deploy's files"
  echo "deploy_inodes=$ni cap=$DEPLOY_CAP"
  [ "$ni" -le "$DEPLOY_CAP" ] || stop 9 "the deploy holds $ni files, over $DEPLOY_CAP"
  bound_ok
  # git's status is captured before the count: the piped form took awk's status, so a failed git status printed 0
  pi=$(git -C "$D" --no-optional-locks status --porcelain --ignored) || stop 9 "git status --ignored in the deploy"
  npi=0; [ -z "$pi" ] || { mapfile -t pil <<< "$pi"; npi=${#pil[@]}; }
  echo "porcelain_ignored=$npi"
  echo "du: $(du -sh "$D" | cut -f1)"
  echo "DEPLOY-OK M=$M deploy=$D files=$NB" ;;
queue)
  [ ! -e "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "$OUT exists"
  bound_ok
  /usr/bin/env -i HOME="$NHOME" PATH=/usr/bin:/bin "$QBASH" --noprofile --norc -c 'source "$1/setup_salloc_env.sh" > /dev/null 2>&1 && cd "$1" && python3 -c "import lightgbm, scipy, numpy" && python3 -B nd-unfolding/fs4_t1_queue.py --root "$2" --out "$2"' _ "$D" "$OUT"
  qrc=$?; echo "queue_rc=$qrc"
  [ "$qrc" = 0 ] || stop 4 "fs4_t1_queue.py rc $qrc"
  queue_ok
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA"
  ls -la "$OUT"
  echo "QUEUE-OK M=$M root=$OUT files=$QN" ;;
pilot)
  bound_ok
  for p in "$PILOT" "$PILOT"_*.out; do [ ! -e "$p" ] && [ ! -L "$p" ] || stop 3 "$p exists: the pilot runs once"; done
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA"
  quota_ok "$FB_NEED_B" "$FB_NEED_I" "${T1_LIM[@]}"
  none_queued
  submit fs4t1_pilot "$RUN_QRE" 1 "$PILOT_TL" - "${SB[@]}" -N 1 -q "$RUN_Q" --time="$PILOT_TL" --job-name=fs4t1_pilot \
    --output="${PILOT}_%j.out" "$PJOB" "$D" "$M" "$PILOT"
  echo "PILOT-OK M=$M jobs=${SUBMITTED[*]}" ;;
pilot-clean)   # the director's condition (2026-12-22): the pilot has ended and its products/ is still there. Nothing is opened
  none_queued
  pj=$(awk -F'|' -v first="$PILOT1" '$2 == "fs4t1_pilot" && $1 != first { n++; if ($3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/) b++ } END { print n + 0, b + 0 }' <<< "$sa") \
    || stop 3 "could not read sacct's rows"
  [ "$pj" = "1 0" ] || stop 3 "sacct does not show exactly one fs4t1_pilot job after $PILOT1, ended (jobs, not ended: $pj)"
  [ "$CLEAN" = "$PILOT/products" ] || stop 9 "the folder to delete is not the pilot's products/"
  [ -d "$PILOT/records" ] && [ ! -L "$PILOT" ] && [ ! -L "$PILOT/records" ] || stop 3 "$PILOT is not a pilot's directory"
  [ -d "$CLEAN" ] && [ ! -L "$CLEAN" ] || stop 3 "no $CLEAN, or it is a link: nothing to delete"
  n=$(find "$CLEAN" -type f -printf . | wc -c) || stop 3 "find"
  rm -rf -- "${CLEAN:?}" || stop 5 "rm"
  [ ! -e "$CLEAN" ] || stop 5 "$CLEAN is still there"
  echo "PILOT-CLEAN-OK deleted $CLEAN unread ($n files); logs/ not touched" ;;
aside)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  none_queued
  r1=$(awk -F'|' -v id="$RUN1" '$1 == id { print $2 "|" $3 }' <<< "$sa") || stop 3 "could not read sacct's rows"
  [ "$r1" = "fs4t1_run_1|FAILED" ] || stop 3 "sacct shows job $RUN1 as [$r1], not fs4t1_run_1|FAILED"
  for L in log-prep log-run-0; do log_done "$L"; done
  [ -d "$OUT/log-run-1" ] && [ ! -L "$OUT/log-run-1" ] || stop 3 "no $OUT/log-run-1"
  [ ! -e "$OUT/log-run-1/DONE" ] || stop 3 "$OUT/log-run-1/DONE exists: run job 1 is done, and nothing is moved"
  for p in log-run-2 log-run-3 log-run-fallback log-readout-main log-readout-fallback read; do
    [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists"
  done
  [ ! -e "$ASIDE" ] && [ ! -L "$ASIDE" ] || stop 3 "$ASIDE exists: this step runs once"
  # A rename each, within one filesystem. The list is printed and written before the first one. The signals are ignored, so a
  # lost connection can't stop it half-way; whatever stops it, every file is under OUT or under ASIDE, and ASIDE/LIST.tsv names it.
  trap '' INT TERM HUP
  "$NPY" -I -c 'import hashlib, json, os, stat, sys
out, aside = sys.argv[1:3]
def no(why):
    print("NOTHING MOVED: " + why); sys.exit(1)
def rows(name):
    with open(os.path.join(out, name)) as fh:
        return [l.rstrip("\n").split("\t") for l in fh if l.strip() and l[0] != "#"]
ids = [r[0] for r in rows("job-1.tsv")]
path = {}
for r in rows("products.tsv"):
    if r[4] in ids:
        if r[4] in path: no("products.tsv names %s twice" % r[4])
        path[r[4]] = r[5]
if sorted(path) != sorted(ids) or len(set(path.values())) != len(ids): no("products.tsv does not name one product for each row of job-1.tsv")
for p in path.values():
    if os.path.isabs(p) or os.path.normpath(p) != p or not p.endswith(".npz") or p.split("/")[0] in ("..", "prep", "sets", "charge", "read") or p.startswith("log-"):
        no("[%s] is not a run row product" % p)
def digest(p):   # (sha256, bytes); the access time stays, a link is refused
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME); h = hashlib.sha256(); keep = []
    try:
        while True:
            b = os.read(fd, 1 << 24)
            if not b: return h.hexdigest(), b"".join(keep)
            h.update(b)
            if p.endswith(".json"): keep.append(b)
    finally:
        os.close(fd)
def tree(skip):   # every other file and folder under the root: name -> what a touch or a move would change
    got = {}
    for d, ds, fs in os.walk(out, onerror=lambda e: no("cannot list %s" % e.filename)):
        ds[:] = [x for x in ds if os.path.join(d, x) not in skip]
        for x in fs + ds:
            p = os.path.join(d, x)
            if p in skip: continue
            s = os.lstat(p)
            got[p] = (s.st_ino, s.st_mode) if stat.S_ISDIR(s.st_mode) else (s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns)
    return got
move, table, count = [os.path.join(out, "log-run-1")], [], {}
for i in ids:
    p = os.path.join(out, path[i]); s = p[:-4] + ".pfb.json"
    have = [os.path.lexists(p), os.path.lexists(s)]
    for q in (p, s):
        if os.path.lexists(q) and not stat.S_ISREG(os.lstat(q).st_mode): no("%s is not a plain file" % q)
    got = want = "-"
    if have[0]: got = digest(p)[0]
    if have[1]:
        try: want = json.loads(digest(s)[1].decode())["product_sha256"]
        except (ValueError, KeyError, TypeError): want = "unreadable"
    what = {(True, True): "SAME" if got == want else "DIFFERENT", (True, False): "NO-SIDECAR", (False, True): "NO-PRODUCT", (False, False): "NEITHER"}[tuple(have)]
    count[what] = count.get(what, 0) + 1
    table.append("\t".join([what, i, got, str(want), path[i]]))
    move += [q for q, h in zip((p, s), have) if h]
part = [os.path.join(d, x) for d, _, fs in os.walk(out) for x in fs if ".partial-" in x]
if part: no("%d partial files under the root: %s" % (len(part), part[:3]))
text = "result\trow\tproduct_sha256\tsidecar_says\tpath\n" + "\n".join(table) + "\n"
print(text + "compared: " + ", ".join("%s %d" % kv for kv in sorted(count.items())), flush=True)
before = tree(set(move))
os.mkdir(aside, 0o700)
fd = os.open(os.path.join(aside, "LIST.tsv"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as fh:
    fh.write(text + "".join("move\t%s\n" % os.path.relpath(q, out) for q in move)); fh.flush(); os.fsync(fh.fileno())
for q in move:
    t = os.path.join(aside, os.path.relpath(q, out))
    os.makedirs(os.path.dirname(t), exist_ok=True)
    if os.path.lexists(t): sys.exit("%s exists: stopped, nothing overwritten" % t)
    os.rename(q, t)
left = [q for q in move if os.path.lexists(q)]
gone = [q for q in move if not os.path.lexists(os.path.join(aside, os.path.relpath(q, out)))]
after = tree(set())
if left or gone or after != before:
    sys.exit("after the move: %d still in the root, %d not in the new folder, %d other entries changed" % (len(left), len(gone), sum(before.get(k) != after.get(k) for k in set(before) | set(after))))
with open(os.path.join(aside, "DONE"), "x") as fh:
    fh.write("%d\n" % len(move))
print("moved: log-run-1 and %d files; the other %d entries under the root are as before" % (len(move) - 1, len(before)))' "$OUT" "$ASIDE" || stop 5 "the move (its own words are above)"
  echo "ASIDE-OK M=$M from=$OUT to=$ASIDE; nothing deleted" ;;
submit)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT (queue first)"
  queue_ok
  for p in charge log-prep log-run-0 log-run-1 log-run-2 log-run-3 log-run-fallback log-readout-main log-readout-fallback members.json read; do
    [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists: the main chain runs once, on a fresh root"
  done
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$T0OUT/read/fs4-manifest-full.json" "$T0M_SHA" "$T0OUT/read/fs4-readout-full.json" "$T0R_SHA"
  atrisk_ok
  quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"
  none_queued
  submit fs4t1_prep "$DBG_QRE" 8 "$DBG_TL" - "${SB[@]}" -N 8 -q "$DBG_Q" --time="$DBG_TL" --job-name=fs4t1_prep \
    --output="$OUT/%x_%j.out" "$JOB" prep "$D" "$M" "$OUT" "$CAP_PREP" "$STEP"
  run_tail 0 1 2 3
  echo "SUBMIT-OK M=$M jobs=${SUBMITTED[*]}" ;;
submit-rest)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  for L in log-prep log-run-0; do log_done "$L"; done
  [ -s "$ASIDE/DONE" ] || stop 4 "run job 1 is not set aside (no $ASIDE/DONE)"
  for p in log-run-1 log-run-2 log-run-3 log-run-fallback log-readout-main log-readout-fallback read; do
    [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists"
  done
  no_products 1 2 3
  led=$(cd "$OUT/charge" && ls | tr '\n' ' ') || stop 4 "read the charge ledger"
  [ "$led" = "$CHAIN1 " ] || stop 4 "the charge ledger holds [$led], not the first chain's $CHAIN1"
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$T0OUT/read/fs4-manifest-full.json" "$T0M_SHA" "$T0OUT/read/fs4-readout-full.json" "$T0R_SHA"
  atrisk_ok
  quota_ok "$MAIN_NEED_B" "$MAIN_NEED_I" "${T1_LIM[@]}"
  none_queued
  run_tail 1 2 3
  echo "SUBMIT-REST-OK M=$M jobs=${SUBMITTED[*]}" ;;
aside-readout)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  none_queued
  r1=$(awk -F'|' -v id="$READ1" '$1 == id { print $2 "|" $3 }' <<< "$sa") || stop 3 "could not read sacct's rows"
  [ "$r1" = "fs4t1_readout_main|FAILED" ] || stop 3 "sacct shows job $READ1 as [$r1], not fs4t1_readout_main|FAILED"
  for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done
  [ ! -e "$ASIDE_R" ] && [ ! -L "$ASIDE_R" ] || stop 3 "$ASIDE_R exists: this step runs once"
  for p in log-readout-main read; do
    [ -d "$OUT/$p" ] && [ ! -L "$OUT/$p" ] && [ -O "$OUT/$p" ] || stop 3 "$OUT/$p is not a folder of ours: nothing is moved"
  done
  # every entry below the two folders, hidden ones too, as "<type> <path>". tasks is the empty folder the job script makes in every log folder
  got=$(set -o pipefail; cd "$OUT" && find log-readout-main read -mindepth 1 -printf '%y %p\n' | LC_ALL=C sort) || stop 3 "list the two folders"
  [ "$got" = $'d log-readout-main/tasks\nf log-readout-main/READOUT\nf log-readout-main/env.log\nf log-readout-main/readout.log\nf read/fs4t1-manifest-main.json\nf read/products-main.tsv' ] \
    || stop 3 "the two folders do not hold exactly the failed readout's five files and the empty folder tasks: nothing is moved. They hold (d folder, f file, l link): ${got//$'\n'/, }"
  [ "$(cat "$OUT/log-readout-main/READOUT")" != 0 ] || stop 3 "the readout ended with 0: nothing is moved"
  # Two renames, within one filesystem (os.rename never copies). The signals are ignored, so a lost connection can't stop it half-way.
  trap '' INT TERM HUP PIPE
  mkdir -m 700 -- "$ASIDE_R" || stop 5 "mkdir $ASIDE_R: nothing is moved"
  moved=none
  for p in log-readout-main read; do
    i=$(stat -c %i -- "$OUT/$p") && "$NPY" -I -c 'import os, sys; os.rename(sys.argv[1], sys.argv[2])' "$OUT/$p" "$ASIDE_R/$p" 2> /dev/null \
      && [ ! -e "$OUT/$p" ] && [ "$(stat -c %i -- "$ASIDE_R/$p")" = "$i" ] \
      || stop 5 "$p was not renamed; renamed before it: $moved. Do not start this step again: it goes to the director"
    [ "$moved" = none ] && moved=$p || moved="$moved, $p"
    echo "renamed: $OUT/$p -> $ASIDE_R/$p"
  done
  echo "$moved" > "$ASIDE_R/DONE" || stop 5 "both were renamed, but $ASIDE_R/DONE was not written"
  echo "ASIDE-READOUT-OK M=$M from=$OUT to=$ASIDE_R; nothing deleted" ;;
submit-readout)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done
  [ -s "$ASIDE_R/DONE" ] || stop 4 "the failed readout is not set aside (no $ASIDE_R/DONE)"
  for p in log-run-fallback log-readout-main log-readout-fallback read; do
    [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists"
  done
  led=$(cd "$OUT/charge" && ls | tr '\n' ' ') || stop 4 "read the charge ledger"
  [ "$led" = "$CHAIN2 " ] || stop 4 "the charge ledger holds [$led], not the two chains' $CHAIN2"
  pins_ok "$T0OUT/read/fs4-manifest-full.json" "$T0M_SHA" "$T0OUT/read/fs4-readout-full.json" "$T0R_SHA"
  atrisk_ok
  quota_ok "$RD_NEED_B" "$RD_NEED_I" "${T1_LIM[@]}"
  none_queued
  tie_ok
  submit fs4t1_readout_main "$DBG_QRE" 1 "$DBG_TL" - "${SB[@]}" -N 1 -q "$DBG_Q" --time="$DBG_TL" --job-name=fs4t1_readout_main \
    --output="$OUT/%x_%j.out" "$JOB" readout "$D" "$M" "$OUT" "$CAP_READ" "$STEP" main "$T0OUT" "$T0M_SHA" "$T0R_SHA"
  echo "SUBMIT-READOUT-OK M=$M jobs=${SUBMITTED[*]}" ;;
submit-fallback)
  bound_ok
  [ -d "$OUT" ] && [ ! -L "$OUT" ] || stop 3 "no root $OUT"
  queue_ok
  [ -d "$OUT/charge" ] && [ ! -L "$OUT/charge" ] || stop 4 "no charge ledger: the main chain has not run"
  for L in log-prep log-run-0 log-run-1 log-run-2 log-run-3; do log_done "$L"; done   # infra-247 F4: prep too
  [ "$(cat "$OUT/log-readout-main/READOUT" 2> /dev/null)" = 0 ] || stop 4 "the main readout's READOUT is not 0"
  for p in log-run-fallback log-readout-fallback; do [ ! -e "$OUT/$p" ] && [ ! -L "$OUT/$p" ] || stop 3 "$OUT/$p exists"; done
  pins_ok "$NPZ" "$NPZ_SHA" "$BKG" "$BKG_SHA" "$T0OUT/read/fs4-manifest-full.json" "$T0M_SHA" "$T0OUT/read/fs4-readout-full.json" "$T0R_SHA"
  atrisk_ok
  quota_ok "$FB_NEED_B" "$FB_NEED_I" "${FB_LIM[@]}"
  none_queued
  submit fs4t1_run_fallback "$RUN_QRE" 5 "$RUN_TL" - "${SB[@]}" -N 5 -q "$RUN_Q" --time="$RUN_TL" \
    --job-name=fs4t1_run_fallback --output="$OUT/%x_%j.out" "$JOB" run "$D" "$M" "$OUT" "$CAP_FB" "$STEP" fallback "$RUN_TL"
  submit fs4t1_readout_fallback "$DBG_QRE" 1 "$DBG_TL" "${SUBMITTED[-1]}" "${SB[@]}" -N 1 -q "$DBG_Q" --time="$DBG_TL" \
    --job-name=fs4t1_readout_fallback --dependency="afterok:${SUBMITTED[-1]}" --kill-on-invalid-dep=yes \
    --output="$OUT/%x_%j.out" "$JOB" readout "$D" "$M" "$OUT" "$CAP_READ" "$STEP" fallback "$T0OUT" "$T0M_SHA" "$T0R_SHA"
  echo "SUBMIT-FALLBACK-OK M=$M jobs=${SUBMITTED[*]}" ;;
esac
echo "end=$(date -u +%FT%TZ)"
exit
}
