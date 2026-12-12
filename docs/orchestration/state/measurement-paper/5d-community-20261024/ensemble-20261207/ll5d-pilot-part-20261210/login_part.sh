#!/bin/bash
# The LL5D pilot part's login step (saul), sent on stdin by connect_part.sh as `bash -s <M> submit|smoke`. GENERATED
# by ll5d-pilot-part-20261210/make_pilot_part.py from pilot-c-20261209/login_c.sh. The differences: the package's PWs
# and job prefixes, one roster (ENSEMBLE §6 members 8 and 9, the clipmean extra, the data central) in both modes; the
# tables are REGENERATED from the clone (make_launch_tables.py at the LL5D launch package's pinned COMMIT and PRODUCER,
# then make_pilot_part.py --out), each checked against its committed SHA256SUMS, and passed as absolute PATH:SHA; the
# sealed directory <PW>.sealed is created 0700 beside PW; the preflight is run_pilot_part.py's (rll.gates whole, the
# endpoints re-hashed in place); the job script is sbatch_part.sh. M is the commit that merges this package (named in
# the director's GO). In order, each refusing
# with STOP, and every
# command whose output a gate reads must itself succeed (second read 1, B2):
#   1. M is 40 hex; PW is new; no enspilot* job (any pilot's, either mode's) is queued; no cov2d job is unended (squeue, sacct);
#   2. iris: this submit's reservation THIS (2 jobs x 1 node x TL) is at most half the m3246_g balance;
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it), and <PW>.sealed beside it (0700);
#   5. the deploy: a fresh clone at M, clean, the bound blobs; the class table and the pilot part's tables REGENERATED
#      and checked against their committed SHA256SUMS; one detached worktree per producer commit the tables
#      schedule, each clean at its commit; the tables' --input-root pairs (check_input_roots_p.py: the data central's
#      {REF} root compared on its expanded path, $PW/refs);
#   6. the PREFLIGHT (run_pilot_part.py --pass preflight): the exact ROSTER, committed inputs, every read fenced
#      before it is touched, receipted reads by size and mtime_ns; rll.gates() whole (which=debug: all but the plan);
#      the ten endpoint side files re-hashed in place;
#   7. no Flux member is scheduled; the tape references of the four attempts (pilot_refs.py: hsi get + Python
#      tarfile, never htar), each by size and sha256;
#   8. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one: the main job HELD (its id written at
#      once), the repeat job after it (afterany, its id written at once), both TimeLimits read back, the main job
#      released. Any failure after a job id exists cancels every job submitted.
# Writes only under PW. Reads, besides the deploy: the staged inputs (6, 7: lstat; the flux file hashed) and the
# reference tar on HPSS (7). Not under set -u.
M=$1; MODE=$2
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209
HPP=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210
HL=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209
COMMIT=bd11b5940010bf7bc1c9d5e40b4b389e8db229df
PRODUCER=a08982dab5109e8f8037c9dd3319235bf46a6f1c
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
FLUX=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/flux_integral_universes_MEFHC.root
FLUX_SHA=5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb
NEED_KIB=52428800                  # 50 GiB: one 1.1 GB table, 2 x 8 attempts' products, columns and side files
JOBS=()
stop() { echo "STOP $*"; [ "${#JOBS[@]}" -gt 0 ] && { scancel "${JOBS[@]}"; echo "cancelled ${JOBS[*]}"; }; echo "end=$(date -u +%FT%TZ)"; exit 2; }
case "$MODE" in
  submit) J=enspilotp; PW=$P/ensemble-ll5d-pilot-part-20261210; QOS=regular; THIS=3.0; TL=01:30:00 ;;
  smoke)  J=enspilotps; PW=$P/ensemble-ll5d-pilot-part-resmoke4-20261212; QOS=regular; THIS=2.0; TL=01:00:00 ;;
  *) echo "STOP mode must be submit or smoke"; exit 2 ;;
esac
ROSTER=ll5d_ar23_toy_all_4761060,ll5d_ar23_central_T,ll5d_ar23_clipmean_all,data-central
FLUX_SCHEDULED=0; SEALED=$PW.sealed; TABLES=
DD=$PW/deploy; W=$DD/wrapper
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }
[[ $COMMIT =~ ^[0-9a-f]{40}$ && $PRODUCER =~ ^[0-9a-f]{40}$ ]] || { echo "STOP the table commits are not filled"; exit 2; }
[ -e "$SEALED" ] && { echo "STOP $SEALED exists"; exit 2; }
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M"
sq=$(squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
[ "$(printf '%s\n' "$sq" | awk -v j=enspilot 'index($2, j) == 1' | wc -l | tr -d ' ')" = "0" ] || stop "an enspilot* job is queued or running"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(printf '%s\n' "$sa" | awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/')
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
echo "== iris"; row=$(printf '%s\n' "$ir" | grep -E '^m3246_g ' | head -1); echo "$row"
bal=$(echo "$row" | awk 'NF>=5 {printf "%.1f", $5-$4}'); [ -n "$bal" ] || stop "could not read the m3246_g balance"
echo "balance_node_h=$bal this=$THIS"
awk -v b="$bal" -v t="$THIS" 'BEGIN{exit !(t <= b/2)}' || stop "this submit's $THIS node-h is above half the balance $bal"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(echo "$q" | awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}')
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
mkdir -m 0700 "$SEALED" || stop "could not reserve $SEALED (exists?)"
exec > >(tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
fc95f53459a5caafea4aa05a24a406535968e25b0bcca52567a38caf4caf3de5  2d-unfolding/uq/coverage_fixed_truth/score_coverage.py
8912376ef2a6cfce8bed515cc945d9d5778cf5c838154a685435c3c7ce25416d  docs/orchestration/state/2d-closeout/c04-repair/products/minos_rescaled.npz
3a50f502b5a425bc4d116245c36f79bbc279cbd876b87aa72bd0298b001b5031  docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt
d931bfd7991861e432d6ff02ea638e5ff25f7907fa9773cfc6054ec5c5900db2  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md
daa668879b02ea9785b41ed28bd2b646dbe8f1f7ae2fe05ed99e79a347174015  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out
7b3e576d9bd39da3530128e60800e4cdbeb6484f9ba1af7c2dd0230719b511c9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/ll5d_login.sh
d592e92f792134e8cca37a3bdee92509af8965b7ed9947d092195254e71d13ce  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/ll5d_step.py
c80e260d54968956d87744419f934423404cc196c645ca4be047ca9522836396  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/make_launch_tables.py
eacdd56e4393f91b9df6db06e307352837da5976433cc20dc06ddc99cf4d9c58  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/run_ll5d_launch.py
23af60edc59561b7eba7e2ada12471ffbf71e638c8a57af35f11295a4507977d  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/SHA256SUMS
04cd289e66c4a465b923f37e6ecee140546f818b31618df9158af19a09972392  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209/tables/rerun-manifest.tsv
8b17882cecd5f4260d79ac2a1e73f3123fe952d8e5fb3c97ca750ee746d515ba  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/check_input_roots_p.py
f7e85865a34ff95f79d424d7004a12390b3f4f7f6a24521c9c15775d326c5bc3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/make_pilot_part.py
3d3c36fdb7d79aa3b0ce20700851eeb99b842509a430a18cc61e7b18117530d9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/run_pilot_part.py
c57510ce06a4a0354273153bb0a46a6ab394b23b6ff34973ce2b0b30b2dce490  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/s7_refs.py
516aa8cf9adb5717f8847dc2b39451d8ecac90e336133b6206d9b1e11b3fd920  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/sbatch_part.sh
47536ba651e84a379c85bfe2423c486f595b91e20a152e34b185cde3b535307c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/tables/SHA256SUMS
2c08b798a336d7356c9de441712195ac46f740cdd0c872e6e5dfd7230ffbb6f2  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/tables/central/argv.json
c3a9d969ac3e24e048409f64be5af031873dca636689807d69420bf5b277c5f3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/pilot_refs.py
108246335f7cbba7cd16bba16d99b41011710e7760daa52b37c208cd5222812c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py
eeb5b285956e1072edb12ffd3bdd7e5b7412b37f2243b83c1838edd108c2d321  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m1-float32/argv.json
1ba17edad993c4f2f5006c476dd048d001500b208fcef3f5649aad1af08e12af  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/tables/pilot-members.json
c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b  docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv
2e9613f9c464ddf957cc41d960dccfb6c6d28be5c45a4e3ad91535cd3fd79309  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_BeamAngleX_0_b-_j-.npz
a0045ee1ae10af3abb520f2a47ac38316c0d9ac87218fc2254974b30fbdf3cef  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_BeamAngleX_1_b-_j-.npz
5d6cc2707dfb982f8290c5df965d48dc26d35d6081f83a7c864beb7baf619c7a  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_BeamAngleY_0_b-_j-.npz
90e212a3b69d8e661a61c8bc1903725f314c17c132a17548a008b74ab2925398  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_BeamAngleY_1_b-_j-.npz
960c807c4c8910ebc2a71410e6634486cc3ecfbffb20dec6bf1f1ea51bc4418f  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_MuonResolution_0_b-_j-.npz
ad166a54c1d1d97aa2b8216368852faa96be19d5957e52269e18a6543df97c1f  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_MuonResolution_1_b-_j-.npz
31f12699b808dc9c5d6576bd4c38cb3fbb4d044a4ab95cc5d5a6c5a96844a0af  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_Muon_Energy_MINERvA_0_b-_j-.npz
6ce24a9d1e71a1c15d16ced1c6cc3b4bb862d46d880bec4b7107a32d72a4d4a8  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_Muon_Energy_MINERvA_1_b-_j-.npz
6c7587e0ce1f74a3fa25afbd67940e81f24ad670c854f84f479c31ee78c203b9  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_Muon_Energy_MINOS_0_b-_j-.npz
c255b855376bc0bbe2a1edc829db6224f3ce0e71eecb2b5143cea8260ec1c51b  docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/lat_Muon_Energy_MINOS_1_b-_j-.npz
5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
96d72445033705be70be888c94b7bac2a47b81df2ee1cc3fc479c45e1ac66389  nd-unfolding/fd_1b_diag.py
71b3903aa1329807af7e48b29b4ffd3336ad637d4b8c7e43ae0a6cbe28bcdf1f  nd-unfolding/fd_1b_inv.py
ec1402db5cbb5ca3002d7e45a714319d90a8b93654005d688b304a69caab4d38  nd-unfolding/fd_1b_null.py
c6c9a45fa93c6590c4fdf0d9b7d29f01cccf97b281e469fa29a3d2f34b4618fd  nd-unfolding/fd_1b_score.py
8889fcb9128abdddc1a50f1f68f02ce554ba6b9e23546b2d739be798170437f7  nd-unfolding/fd_1b_tasks.py
869a65c3bcce1a3b56ecd197ecdf3b6cf2741e0611f91b582c3064f67967bc08  nd-unfolding/fd_1b_toys.py
3cdf9f0d69e2eb6477b06209b96e676144f36003d052b9e25912f51e80f4f7a9  nd-unfolding/fd_f1_tasks.py
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582  nd-unfolding/omnifold_nn_core.py
b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89  nd-unfolding/pv-ladder/readouts/h2_definition.json
b157250af21a2ef74e4164db6009a40ac596e225f33ac655475798ef49f613f7  nd-unfolding/s1_assemble.py
d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d  nd-unfolding/s5c_pseudo.py
510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968  nd-unfolding/s5c_unfold.py
bda8c48ce2365e173bbba083b18233d6f6b7c2dfbab5179156073860c8281ec7  nd-unfolding/s5e_candidate.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f  nd-unfolding/s5e_deform.py
c47e9dd3feef9eab323e40f4e0da770ad67e86431a1ce95f99a10007decc66c1  nd-unfolding/s5e_trace.py
8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c  nd-unfolding/s5n_pseudo.py
789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab  nd-unfolding/s5p_nullexp.py
7ad8ca0f73989128b783b59d55670687c293d186b2643ea799a3e67c047bf185  nd-unfolding/s5p_numerics.py
26569afc0da46f21167e0908014712cd800c1e14ac63a4b245a0b493c76d3d71  nd-unfolding/s5p_stage1_inspect.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913  nd-unfolding/s5p_truths.py
805a00063a6136e25c6f8f57d228ec996c85a9bc997981632643baeee6c13d80  nd-unfolding/s5p_universe.py
ed2a2d1f498a95fc62d40319f52fc935659e52fecd653d9b55e12c2cd2eb250a  nd-unfolding/v2_f2d_grade.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5  nd-unfolding/xsec_nd.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
"$PYL" -I -B "$W/$HL/make_launch_tables.py" --repo "$W" --commit "$COMMIT" --producer "$PRODUCER" --out "$PW/tables/class" \
  || stop "the class table's regeneration"
(cd "$PW/tables/class" && sha256sum -c "$W/$HL/tables/SHA256SUMS") || stop "the regenerated class table is not the LL5D launch package's tables/SHA256SUMS"
"$PYL" -I -B "$W/$HPP/make_pilot_part.py" --out "$PW/tables/part" || stop "the pilot part's tables"
(cd "$PW/tables/part" && sha256sum -c "$W/$HPP/tables/SHA256SUMS") || stop "the regenerated pilot-part tables are not tables/SHA256SUMS"
pick() { awk -v f="$2" '$2 == f {print $1}' "$1"; }
csha=$(pick "$W/$HL/tables/SHA256SUMS" ll5d-launch.json); esha=$(pick "$W/$HPP/tables/SHA256SUMS" endpoints.json)
msha=$(pick "$W/$HPP/tables/SHA256SUMS" pilot-part-members.json); ssha=$(pick "$W/$HPP/tables/SHA256SUMS" s7-inputs.json)
for s in "$csha" "$esha" "$msha" "$ssha"; do [[ $s =~ ^[0-9a-f]{64}$ ]] || stop "a SHA256SUMS names no single table digest"; done
CT=$PW/tables/class/ll5d-launch.json:$csha; EP=$PW/tables/part/endpoints.json:$esha
TABLES=$PW/tables/part/pilot-part-members.json:$msha; S7T=$PW/tables/part/s7-inputs.json:$ssha
S1NPZ=$PW/refs-s7/pscratch/sd/j/josephrb/s1-20261024/s1_assembly.npz
echo "class table $CT"; echo "endpoints $EP"; echo "tables $TABLES"
TF=(); RT=()
for t in $TABLES; do
  [ "$(sha256sum "${t%:*}" | cut -d' ' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"
  TF+=("${t%:*}"); RT+=(--tables "$t")
done
"$PYL" -I -B "$W/$HPP/check_input_roots_p.py" --ref-root "$PW/refs" "${TF[@]}" || stop "the committed tables' --input-root pairs"
PRODUCERS=$("$PYL" -I -B -c 'import json, re, sys
c = {a["producer_commit"] for t in sys.argv[1:] for a in json.load(open(t))["attempts"] if not a.get("deferred")}
assert c and all(re.fullmatch(r"[0-9a-f]{40}", x) for x in c), c
print(" ".join(sorted(c)))' "${TF[@]}") || stop "could not list the producer commits"
echo "producers: $PRODUCERS"
for c in $PRODUCERS; do
  git -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"
  st=$(git -C "$DD/producer-$c" status --porcelain) || stop "git status $c"; h=$(git -C "$DD/producer-$c" rev-parse HEAD) || stop "git rev-parse $c"
  echo "producer $c porcelain=[$st] head=$h"
  [ -z "$st" ] && [ "$h" = "$c" ] || stop "producer $c is not clean at its commit"
done
(cd "$PW" && "$PYL" -I -B "$W/$HPP/s7_refs.py" --tables "$S7T" --dest "$PW/refs-s7" --work "$PW/refs-s7-tar") \
  || stop "S7's tape input (S1's assembly)"
(cd "$PW" && "$PYL" -I -B "$W/$HPP/run_pilot_part.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \
  --refs "$PW/refs" "${RT[@]}" --class-table "$CT" --endpoints "$EP" --sealed "$SEALED/preflight" \
  --s1-npz "$S1NPZ") || stop "the preflight"
if [ "$FLUX_SCHEDULED" = 1 ]; then
  f=$(sha256sum "$FLUX" | cut -d' ' -f1); echo "flux $f"
  [ "$f" = "$FLUX_SHA" ] || stop "the staged flux file is not $FLUX_SHA (the Flux member is scheduled)"
fi
(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" --work "$PW/refs-tar") || stop "the tape references"
JOB=$PW/job/sbatch_part.sh
cp "$W/$HPP/sbatch_part.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HPP/sbatch_part.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -q "$QOS" -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")
main=$(sbatch --parsable --hold "${SB[@]}" -J "${J}_main" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" main "$ROSTER" "$CT" "$EP" $TABLES) || stop "sbatch main"
main=${main%%;*}; [[ $main =~ ^[0-9]+$ ]] || stop "sbatch main printed [$main]"
JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"
echo "main $main (held)"
rep=$(sbatch --parsable "${SB[@]}" --dependency="afterany:$main" -J "${J}_repeat" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" repeat "$ROSTER" "$CT" "$EP" $TABLES) \
  || stop "sbatch repeat"
rep=${rep%%;*}; [[ $rep =~ ^[0-9]+$ ]] || stop "sbatch repeat printed [$rep]"
JOBS+=("$rep"); echo "$rep" > "$PW/repeat.jobid" || stop "repeat.jobid"
echo "repeat $rep (after $main)"
for j in "$main" "$rep"; do
  sj=$(scontrol show job "$j") || stop "scontrol show $j"
  tl=$(printf '%s\n' "$sj" | grep -oE "TimeLimit=[^ ]*"); echo "$j $tl"
  [ "$tl" = "TimeLimit=$TL" ] || stop "job $j's time limit is ${tl#TimeLimit=}, not $TL"
done
scontrol release "$main" || stop "release $main"
for j in "$main" "$rep"; do
  scontrol show job "$j" | grep -oE "(JobId|JobName|JobState|Reason|Dependency|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | tr '\n' ' '; echo
done
# the start estimate, into the OUT (as the LR re-pilot's); the jobs exist now, so a failure is reported, not a STOP
sqs=$(squeue -j "$main,$rep" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "SUBMITTED mode=$MODE main=$main repeat=$rep"
echo "end=$(date -u +%FT%TZ)"
