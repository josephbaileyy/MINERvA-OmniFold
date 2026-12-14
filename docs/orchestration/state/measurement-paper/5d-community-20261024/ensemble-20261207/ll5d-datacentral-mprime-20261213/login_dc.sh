#!/bin/bash
# The LL5D data-central M' check's login step (saul), sent on stdin by connect_dc.sh as `bash -s <M> run`. GENERATED
# by ll5d-datacentral-mprime-20261213/make_dc.py from ll5d-pilot-part-20261210/login_part.sh. The differences: one
# mode (run), its PW and job prefix (ensdcm, also the queue gate's), TL 00:45:00 and NEED_KIB; ONE attempt (the
# data central at M', README.md); its table is REGENERATED from the clone (make_dc.py --out) and checked against the
# committed tables/SHA256SUMS; no class table, endpoint manifest, sealed directory or S7 input; the roots check is
# check_input_roots_dc.py; the preflight and the job's driver are pilot-c's FROZEN run_pilot_c.py; the job script is
# sbatch_dc.sh. M is the commit that merges this package (named in the director's GO). In order, each refusing
# with STOP, and every command whose output a gate reads must itself succeed:
#   1. M is 40 hex; PW is new; no ensdcm* job and no enspilot* job (a pilot's, on the same inputs) is queued; no
#      cov2d job is unended (squeue, sacct);
#   2. iris: this submit's reservation THIS (2 jobs x 1 node x TL) is at most half the m3246_g balance;
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it);
#   5. the deploy: a fresh clone at M, clean, the bound blobs; the table REGENERATED and checked against its committed
#      SHA256SUMS; one detached worktree per producer commit the preflight resolves (the attempt's, M', and the table
#      step's, pilot-c's table entry), clean at its commit; the --input-root
#      pairs (check_input_roots_dc.py: the data central's {REF} root compared on its expanded path, $PW/refs);
#   6. the PREFLIGHT (run_pilot_c.py --pass preflight): the exact ROSTER, committed inputs, every read fenced before it
#      is touched, receipted reads by size and mtime_ns, the producer clone's code_sha256;
#   7. no Flux member is scheduled; the data central's tape reference (pilot_refs.py: hsi get + Python tarfile, never
#      htar), by size and sha256;
#   8. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one: the main job HELD (its id written at
#      once), the repeat job after it (afterany, its id written at once), both TimeLimits read back, the main job
#      released. Any failure after a job id exists cancels every job submitted.
# Writes only under PW. Reads, besides the deploy: the staged inputs (6, 7: lstat) and the reference tar on HPSS (7).
# Not under set -u.
M=$1; MODE=$2
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208
HC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209
HDC=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
FLUX=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/flux_integral_universes_MEFHC.root
FLUX_SHA=5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb
NEED_KIB=10485760                  # 10 GiB: one 1.1 GB table, 2 x one product, its column and side file
JOBS=()
stop() { echo "STOP $*"; [ "${#JOBS[@]}" -gt 0 ] && { scancel "${JOBS[@]}"; echo "cancelled ${JOBS[*]}"; }; echo "end=$(date -u +%FT%TZ)"; exit 2; }
case "$MODE" in
  run) J=ensdcm; PW=/pscratch/sd/j/josephrb/ensemble-ll5d-datacentral-mprime-20261213; QOS=regular; THIS=1.5; TL=00:45:00 ;;
  *) echo "STOP mode must be run"; exit 2 ;;
esac
ROSTER=data-central
FLUX_SCHEDULED=0; TABLES=
DD=$PW/deploy; W=$DD/wrapper
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M"
sq=$(squeue --all --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
qj=$(printf '%s\n' "$sq" | awk 'index($2, "ensdcm") == 1 || index($2, "enspilot") == 1') || stop "the queue filter failed"
[ -z "$qj" ] || stop "an ensdcm* or enspilot* job is queued or running: $qj"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(printf '%s\n' "$sa" | awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/') || stop "the cov2d filter failed"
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
exec > >(tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
64ee77fcde32ed50f9986ab2f6f34ed396db49bba32bb81211dd83b041a6e66b  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/check_input_roots_dc.py
a1db4975cac09e7790a909992a6f36cd7cf4e91e6ef023250dfe2ab4cf0ccd5f  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/ens_data_delta.py
957e6abfb620224af7940a77d159ea8e470289275b4332b054cf086a3c73f113  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/make_dc.py
ac7f568bad436bacfe79f73c463d6c05e70fa5d217f92954dbd41a966d013a06  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/sbatch_dc.sh
edaae6cec67914277c8925705093843e2865e55e1ce9b6c355fd594116e47eb6  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/tables/SHA256SUMS
4129ccb8642bff5a9bd49f17e119408de43e573681da46fd868ef5a8995c47b4  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-datacentral-mprime-20261213/tables/code-delta.json
8b17882cecd5f4260d79ac2a1e73f3123fe952d8e5fb3c97ca750ee746d515ba  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/check_input_roots_p.py
f7e85865a34ff95f79d424d7004a12390b3f4f7f6a24521c9c15775d326c5bc3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/make_pilot_part.py
2c08b798a336d7356c9de441712195ac46f740cdd0c872e6e5dfd7230ffbb6f2  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-20261210/tables/central/argv.json
7cbe6a1b54557942e7685ccaa1f348f97839e05ea083c12adee5e047c35372ae  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-pilot-part-run-20261211/fetch-smoke-20261212T054149Z/s.out
c3a9d969ac3e24e048409f64be5af031873dca636689807d69420bf5b277c5f3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/pilot_refs.py
eeb5b285956e1072edb12ffd3bdd7e5b7412b37f2243b83c1838edd108c2d321  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m1-float32/argv.json
c7e735e2d00a348f2b20935df9249b891f1813a5e8e82a89bd29b57b26eab4bd  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/run_pilot_c.py
1ba17edad993c4f2f5006c476dd048d001500b208fcef3f5649aad1af08e12af  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/tables/pilot-members.json
c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b  docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv
5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f  nd-unfolding/ensemble/ens_capture.py
5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f  nd-unfolding/ensemble/ens_ll5d_b.py
a9b41ee6d98fccc962c0f0c52a885046fa9a18c2556ea80af87ab0463217eb60  nd-unfolding/ensemble/ens_ll5d_lat.py
4acaf5d7b410a4df1271b1e63ac6b11e212bd2a76f64d9da65b0e727d296ff0b  nd-unfolding/ensemble/ens_pvl_unfold.py
313e8dcdfc43cbfc8f0cd8a3f7ffec37fd4620319d4f73ade4856cb4e392d255  nd-unfolding/ensemble/ens_s5n_pseudo.py
c18af2dea0e80d89bc0d597fa7c3038f6584364f5231b83652374fd96ebac2ee  nd-unfolding/ensemble/ens_s5p_nullexp.py
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6  nd-unfolding/ensemble/ensemble_data.py
579560eea43c278536bc54ced6cbe3c7ab14443b54876051205511b0cd5c5fad  nd-unfolding/ensemble/fixval/ens_data_fix.py
29a3abb120d9f38e91b01740f649ab1c4b6b198d1ea617bd377d0d30b1a251f7  nd-unfolding/ensemble/fixval/ens_identity.py
4b5dc7a6f9ab96169ad44c00f3c9c078e1889107fe9a22d73837ebcc99bdf613  nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py
f2613c3f069dccfc36353a69a2bf7f3de4c41468d6265445215a92f3f5766074  nd-unfolding/ensemble/fixval/ens_ll5d_fix.py
0d787a85a56aced284f0dcbf96ee2e5e598ec04f605b7068ddea42063c73f5a8  nd-unfolding/ensemble/fixval/fixval_core.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
"$PYL" -I -B "$W/$HDC/make_dc.py" --out "$PW/tables/dc" || stop "the data-central table"
(cd "$PW/tables/dc" && sha256sum -c "$W/$HDC/tables/SHA256SUMS") || stop "the regenerated table is not tables/SHA256SUMS"
msha=$(awk '$2 == "dc-members.json" {print $1}' "$W/$HDC/tables/SHA256SUMS")
[[ $msha =~ ^[0-9a-f]{64}$ ]] || stop "tables/SHA256SUMS names no single dc-members.json digest"
TABLES=$PW/tables/dc/dc-members.json:$msha
echo "tables $TABLES"
TF=(); RT=()
for t in $TABLES; do
  [ "$(sha256sum "${t%:*}" | cut -d' ' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"
  TF+=("${t%:*}"); RT+=(--tables "$t")
done
"$PYL" -I -B "$W/$HDC/check_input_roots_dc.py" --ref-root "$PW/refs" "${TF[@]}" || stop "the committed tables' --input-root pairs"
PRODUCERS=$("$PYL" -I -B -c 'import json, re, sys
d = [json.load(open(t)) for t in sys.argv[1:]]
c = {a["producer_commit"] for x in d for a in x["attempts"] if not a.get("deferred")}
c |= {x["table"]["producer_commit"] for x in d if x.get("table")}
assert c and all(re.fullmatch(r"[0-9a-f]{40}", x) for x in c), c
print(" ".join(sorted(c)))' "${TF[@]}") || stop "could not list the producer commits"
echo "producers: $PRODUCERS"
for c in $PRODUCERS; do
  git -C "$W" worktree add --quiet --detach "$DD/producer-$c" "$c" || stop "worktree $c"
  st=$(git -C "$DD/producer-$c" status --porcelain) || stop "git status $c"; h=$(git -C "$DD/producer-$c" rev-parse HEAD) || stop "git rev-parse $c"
  echo "producer $c porcelain=[$st] head=$h"
  [ -z "$st" ] && [ "$h" = "$c" ] || stop "producer $c is not clean at its commit"
done
(cd "$PW" && "$PYL" -I -B "$W/$HC/run_pilot_c.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \
  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"
if [ "$FLUX_SCHEDULED" = 1 ]; then
  f=$(sha256sum "$FLUX" | cut -d' ' -f1); echo "flux $f"
  [ "$f" = "$FLUX_SHA" ] || stop "the staged flux file is not $FLUX_SHA (the Flux member is scheduled)"
fi
(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" --work "$PW/refs-tar") || stop "the tape references"
JOB=$PW/job/sbatch_dc.sh
cp "$W/$HDC/sbatch_dc.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HDC/sbatch_dc.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -q "$QOS" -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")
main=$(sbatch --parsable --hold "${SB[@]}" -J "${J}_main" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" main "$ROSTER" $TABLES) || stop "sbatch main"
main=${main%%;*}; [[ $main =~ ^[0-9]+$ ]] || stop "sbatch main printed [$main]"
JOBS+=("$main"); echo "$main" > "$PW/main.jobid" || stop "main.jobid"
echo "main $main (held)"
rep=$(sbatch --parsable "${SB[@]}" --dependency="afterany:$main" -J "${J}_repeat" -o "$PW/logs/%x_%j.out" "$JOB" "$PW" "$M" repeat "$ROSTER" $TABLES) \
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
