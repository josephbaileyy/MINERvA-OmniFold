#!/bin/bash
# The §8 lateral re-dump's login step (saul), sent on stdin by connect_latredump.sh as `bash -s <M> submit`.
# M is the commit that merges this package (named in the director's GO). In order, each refusing with STOP, and every
# command whose output a gate reads must itself succeed:
#   1. M is 40 hex; PW is new; no enslat_ job is queued; no cov2d job is unended (squeue, sacct);
#   2. iris, CPU (m3246): the dump job's reservation THIS_CPU leaves at least CPU_RESERVE node-h (the brief: about 53
#      left, 20 reserved); GPU (m3246_g): the two GPU jobs' THIS_GPU is at most half the balance;
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir;
#   5. the deploy: a fresh clone at M, clean, the bound blobs, the table's digest; one detached worktree at the
#      table's producer commit, clean;
#   6. the PREFLIGHT (run_latredump.py --pass preflight): the table, the producer's dumper and code pins, the
#      references, every path fenced before it is touched, the staged --cv-npz by size and mtime_ns. No CFS access;
#   7. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one: the dump job HELD (its id written at
#      once), the main job after it, the repeat job after the main job (afterany: each pass refuses at once unless its
#      predecessor's record is a PASS), every TimeLimit read back, the dump job released. Any failure after a job id
#      exists cancels every job submitted.
# Writes only under PW. Reads, besides the deploy: the staged --cv-npz (lstat). Not under set -u.
M=$1; MODE=$2
J=enslat
P=/pscratch/sd/j/josephrb
PW=$P/ensemble-latredump-20261210b
DD=$PW/deploy; W=$DD/wrapper
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
# --- TABLE (written by fill_pins.py from the committed table; its --check fails on any drift)
TSPEC="$HERE/tables/latredump.json:1bbb5fc0297a1d0d207dd6e7cb6c04746600b5dfb05a13f4b19f9eab86dce959"
PRODUCER=c1cba7bfb214a82abde5580c72c9ef3c4704e73f
# --- end TABLE
TL_DUMP=01:15:00; TL_GPU=01:30:00
THIS_CPU=1.25                      # 1 CPU node x 1.25 h (the cap stated in the README)
THIS_GPU=3.0                       # 2 GPU jobs x 1 node x 1.5 h
CPU_RESERVE=20                     # node-h of m3246 that this submit must leave (the director's brief, 2026-12-09)
NEED_KIB=41943040                  # 40 GiB: 10 dumps (~12 GB), 10 tables (~12 GB), 2 x 10 products, columns, side files
JOBS=()
stop() {
  echo "STOP $*"
  if [ "${#JOBS[@]}" -gt 0 ]; then
    if scancel "${JOBS[@]}"; then echo "cancelled ${JOBS[*]}"; else echo "CANCEL FAILED rc=$? for ${JOBS[*]}: check squeue by hand"; fi
  fi
  echo "end=$(date -u +%FT%TZ)"; exit 2
}
[ "$MODE" = submit ] || { echo "STOP mode must be submit"; exit 2; }
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ ${TSPEC##*:} =~ ^[0-9a-f]{64}$ ]] && [ "${TSPEC##*:}" != "$(printf '0%.0s' {1..64})" ] || { echo "STOP the table digest is not filled"; exit 2; }
[[ $PRODUCER =~ ^[0-9a-f]{40}$ ]] && [ "$PRODUCER" != "$(printf '0%.0s' {1..40})" ] || { echo "STOP the producer commit is not filled"; exit 2; }
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M"
sq=$(squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(printf '%s\n' "$sq" | awk -v j="${J}_" 'index($2, j) == 1 {n++} END {print n + 0}') || stop "awk on squeue"
[ "$nq" = "0" ] || stop "an ${J}_ job is queued or running"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(printf '%s\n' "$sa" | awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/') \
  || stop "awk on sacct"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
echo "== iris"; printf '%s\n' "$ir" | grep -E '^(Project|m3246 |m3246_g )'
crow=$(printf '%s\n' "$ir" | grep -E '^m3246 ' | head -1); grow=$(printf '%s\n' "$ir" | grep -E '^m3246_g ' | head -1)
# both charged and allocated must be numbers: awk reads "n/a" as 0, and 20000 - 0 would pass (#1898 read 1)
NUM='/^[0-9]+([.][0-9]+)?$/'
cbal=$(echo "$crow" | awk "NF>=5 && \$4 ~ $NUM && \$5 ~ $NUM {printf \"%.1f\", \$5-\$4}") || stop "awk on iris"
[[ $cbal =~ ^-?[0-9]+\.[0-9]$ ]] || stop "could not read the m3246 balance"
gbal=$(echo "$grow" | awk "NF>=5 && \$4 ~ $NUM && \$5 ~ $NUM {printf \"%.1f\", \$5-\$4}") || stop "awk on iris"
[[ $gbal =~ ^-?[0-9]+\.[0-9]$ ]] || stop "could not read the m3246_g balance"
echo "cpu_balance_node_h=$cbal this_cpu=$THIS_CPU reserve=$CPU_RESERVE gpu_balance_node_h=$gbal this_gpu=$THIS_GPU"
awk -v b="$cbal" -v t="$THIS_CPU" -v r="$CPU_RESERVE" 'BEGIN{exit !(b - t >= r)}' || stop "the CPU balance $cbal less $THIS_CPU is under the $CPU_RESERVE node-h reserve"
awk -v b="$gbal" -v t="$THIS_GPU" 'BEGIN{exit !(t <= b/2)}' || stop "this submit's $THIS_GPU GPU node-h is above half the balance $gbal"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(echo "$q" | awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}')
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
exec > >(tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
b6759e506f4463542cd0994f913283288ed575f89713d7cc4cdeb8138eed9fc3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/run_latredump.py
dcedb4f6741c71c1b4a7bacba477a8d5318bc897e8dd2cf1bd20e57f9e206830  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/sbatch_latredump.sh
1bbb5fc0297a1d0d207dd6e7cb6c04746600b5dfb05a13f4b19f9eab86dce959  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/lateral-redump-20261209/tables/latredump.json
fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
4b9748877d13c21dc4750ad0f33c031fbdf335c71bfb2f7e3d6286648c9e1f83  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
[ -s "$PW/bound.sha256" ] || stop "no bound blobs"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
[ "$(cd "$W" && sha256sum "${TSPEC%:*}" | cut -d' ' -f1)" = "${TSPEC##*:}" ] || stop "${TSPEC%:*} is not ${TSPEC##*:}"
tp=$("$PYL" -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["producer_commit"])' "$W/${TSPEC%:*}") || stop "read the table's producer"
[ "$tp" = "$PRODUCER" ] || stop "the table's producer $tp is not $PRODUCER"
git -C "$W" worktree add --quiet --detach "$DD/producer-$PRODUCER" "$PRODUCER" || stop "worktree $PRODUCER"
st=$(git -C "$DD/producer-$PRODUCER" status --porcelain) || stop "git status $PRODUCER"; h=$(git -C "$DD/producer-$PRODUCER" rev-parse HEAD) || stop "git rev-parse $PRODUCER"
echo "producer $PRODUCER porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$PRODUCER" ] || stop "producer $PRODUCER is not clean at its commit"
(cd "$PW" && "$PYL" -I -B "$W/$HERE/run_latredump.py" --pass preflight --wrapper "$W" --producer "$DD/producer-$PRODUCER" \
  --table "$W/$TSPEC") || stop "the preflight"
JOB=$PW/job/sbatch_latredump.sh
cp "$W/$HERE/sbatch_latredump.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_latredump.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SC=(-A m3246 -q regular -C cpu -N 1 --exclusive --no-requeue -t "$TL_DUMP")
SG=(-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL_GPU")
dump=$(sbatch --parsable --hold "${SC[@]}" -J "${J}_dump" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" dump "$TSPEC") || stop "sbatch dump"
dump=${dump%%;*}; [[ $dump =~ ^[0-9]+$ ]] || stop "sbatch dump printed [$dump]"
JOBS+=("$dump"); echo "$dump" > "$PW/dump.jobid" || stop "dump.jobid"
echo "dump $dump (held)"
main=$(sbatch --parsable "${SG[@]}" --dependency="afterany:$dump" -J "${J}_main" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" main "$TSPEC") \
  || stop "sbatch main"
main=${main%%;*}; [[ $main =~ ^[0-9]+$ ]] || stop "sbatch main printed [$main]"
JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"
echo "main $main (after $dump)"
rep=$(sbatch --parsable "${SG[@]}" --dependency="afterany:$main" -J "${J}_repeat" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" repeat "$TSPEC") \
  || stop "sbatch repeat"
rep=${rep%%;*}; [[ $rep =~ ^[0-9]+$ ]] || stop "sbatch repeat printed [$rep]"
JOBS+=("$rep"); echo "$rep" > "$PW/repeat.jobid" || stop "repeat.jobid"
echo "repeat $rep (after $main)"
for pair in "$dump:$TL_DUMP" "$main:$TL_GPU" "$rep:$TL_GPU"; do
  j=${pair%%:*}; tl=${pair#*:}
  sj=$(scontrol show job "$j") || stop "scontrol show $j"
  got=$(printf '%s\n' "$sj" | grep -oE "TimeLimit=[^ ]*"); echo "$j $got"
  [ "$got" = "TimeLimit=$tl" ] || stop "job $j's time limit is ${got#TimeLimit=}, not $tl"
done
scontrol release "$dump" || stop "release $dump"
for j in "$dump" "$main" "$rep"; do
  scontrol show job "$j" | grep -oE "(JobId|JobName|JobState|Reason|Dependency|TimeLimit|Partition|QOS|NumNodes|Account|OverSubscribe|TresPerNode)=[^ ]*" | tr '\n' ' '; echo
done
echo "SUBMITTED dump=$dump main=$main repeat=$rep"
echo "end=$(date -u +%FT%TZ)"
