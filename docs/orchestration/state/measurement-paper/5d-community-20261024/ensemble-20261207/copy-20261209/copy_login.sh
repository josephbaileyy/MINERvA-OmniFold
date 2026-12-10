#!/bin/bash
# ENSEMBLE §7 item 3: the class copy's login step (saul), sent on stdin by connect_ensemble_copy.sh as
#   bash -s <M> <class> list
#   bash -s <M> <class> copy <list sha256>
#   bash -s <M> <class> hpss <list sha256> <sums sha256>
# M is the commit that holds this package and the class's row of copy-specs.json (named in the director's GO, with
# the two shas the earlier phases' fetches recorded). In order, each refusing with STOP:
#   1. the arguments; PW=$CR/<class>/<mode> is new; for copy and hpss, the list phase's list.tsv on pscratch is at the
#      GO's list sha; for hpss, the copy phase's pscratch copy of COPY.SHA256SUMS is at the GO's sums sha and its
#      copy.out ends in the DONE line naming it. NOTHING ON CFS IS READ HERE (cov2d, 2026-12-09: never login x CFS,
#      not even a stat): the copy job itself refuses an existing CFS destination;
#   2. no enscopy_ job is queued; no cov2d job is unended (squeue, sacct);
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir;
#   5. the deploy: a fresh clone at M, clean, the bound blobs; the class row (copy_spec.py) reads;
#   6. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one, as ONE xfer-QOS job (no CPU or GPU
#      node-h is charged), its TimeLimit read back; a failure after the job id exists cancels it.
# Writes only under PW. Not under set -u.
M=$1; C=$2; MODE=$3; LSHA=$4; SSHA=$5
J=enscopy
P=/pscratch/sd/j/josephrb
CR=$P/ensemble-copy-20261209
PW=$CR/$C/$MODE
DD=$PW/deploy; W=$DD/wrapper
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
NEED_KIB=4194304                   # 4 GiB on pscratch: the deploy clone, the list, the logs and the HPSS receipts
JOBS=()
stop() {
  echo "STOP $*"
  if [ "${#JOBS[@]}" -gt 0 ]; then
    if scancel "${JOBS[@]}"; then echo "cancelled ${JOBS[*]}"; else echo "CANCEL FAILED rc=$? for ${JOBS[*]}: check squeue by hand"; fi
  fi
  echo "end=$(date -u +%FT%TZ)"; exit 2
}
case "$MODE" in
  list) [ "$#" -eq 3 ] || { echo "STOP usage: <M> <class> list"; exit 2; } ;;
  copy) [ "$#" -eq 4 ] || { echo "STOP usage: <M> <class> copy <list sha256>"; exit 2; } ;;
  hpss) [ "$#" -eq 5 ] || { echo "STOP usage: <M> <class> hpss <list sha256> <sums sha256>"; exit 2; } ;;
  *) echo "STOP mode must be list, copy or hpss"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ $C =~ ^[a-z][a-z0-9_-]{0,40}$ ]] || { echo "STOP the class is not a class name"; exit 2; }
[ "$MODE" = list ] || [[ $LSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the list sha256 is not 64 hex"; exit 2; }
[ "$MODE" != hpss ] || [[ $SSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the sums sha256 is not 64 hex"; exit 2; }
# no symlink on the way down from $CR (an lstat of each name, top-down, so nothing is followed): every pscratch read
# below is of a regular file in real directories, never a link that could reach CFS from this login node
# -L first: a link is refused on its own lstat, so its target is never stat'd
pdir() { [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; [ -d "$1" ] || { echo "STOP $1 is not a directory"; exit 2; }; }
pfile() { [ -L "$1" ] && { echo "STOP $1 is a symlink"; exit 2; }; [ -f "$1" ] || { echo "STOP $1 is not a regular file"; exit 2; }; }
for d in "$CR" "$CR/$C"; do
  [ -L "$d" ] && { echo "STOP $d is a symlink"; exit 2; }
  [ ! -e "$d" ] || pdir "$d"
done
{ [ -e "$PW" ] || [ -L "$PW" ]; } && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M class=$C mode=$MODE"
if [ "$MODE" != list ]; then
  pdir "$CR/$C/list"; pfile "$CR/$C/list/list.tsv"
  s=$(sha256sum < "$CR/$C/list/list.tsv") || { echo "STOP cannot hash the list phase's list.tsv"; exit 2; }
  [ "${s%% *}" = "$LSHA" ] || { echo "STOP the list phase's list.tsv is ${s%% *}, not the GO's $LSHA"; exit 2; }
fi
if [ "$MODE" = hpss ]; then
  pdir "$CR/$C/copy"; pfile "$CR/$C/copy/COPY.SHA256SUMS"; pfile "$CR/$C/copy/copy.out"
  s=$(sha256sum < "$CR/$C/copy/COPY.SHA256SUMS") || { echo "STOP cannot hash the copy phase's COPY.SHA256SUMS"; exit 2; }
  [ "${s%% *}" = "$SSHA" ] || { echo "STOP the copy phase's COPY.SHA256SUMS is ${s%% *}, not the GO's $SSHA"; exit 2; }
  last=$(tail -n 1 "$CR/$C/copy/copy.out") || { echo "STOP cannot read the copy phase's copy.out"; exit 2; }
  [[ $last =~ ^ENS-COPY\ DONE\ .*\ sums_sha256=$SSHA\  ]] || { echo "STOP the copy phase did not end DONE at $SSHA: $last"; exit 2; }
fi
sq=$(squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(printf '%s\n' "$sq" | awk -v j="${J}_" 'index($2, j) == 1 {n++} END {print n + 0}') || stop "awk on squeue"
[ "$nq" = "0" ] || stop "an ${J}_ job is queued or running"
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(printf '%s\n' "$sa" | awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/') \
  || stop "awk on sacct"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(echo "$q" | awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}')
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
mkdir -p "$CR/$C" || stop "mkdir $CR/$C"
mkdir "$PW" || stop "could not reserve $PW (exists?)"
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
exec > >(tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M class=$C mode=$MODE pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
f30f857ff7ffe2cd768966208b61e581c8124993c82c2a7630523123e5b422ec  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/ensemble_class_verify.py
ba3a6bd00991f48715c42017ad3d7a705b7cf5b335079620268a7670f3965acb  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/copy-specs.json
b3310eaf1d65b6708ca8f39a118bbce658bf5d901b6261c691a8477c1dc07559  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/copy_spec.py
c05b2bd19f51325c0ed6c5fc76fe5c4941628647f2be8a17bf4155cc573b488a  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_copy.py
22c5ce97cba77bb93d6ccaf7abc503312e6bf091565cdff76265f553a2f8fa76  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_copy_list.py
c4a84b2d8b4f33908274bdf76d1ee6eb48b7ad75043ed1b4896b50f714432c16  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_hpss.py
f7c4189f95f57d2cc952c4d66d8fabb2b567c99362083848d5a077d918e51e72  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_hpss.sh
6f78f4664522c3687f97201369dab417e593203ff9aaa7a01950f85f6db7d0ec  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/sbatch_ensemble_copy.sh
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
SUMS
[ -s "$PW/bound.sha256" ] || stop "no bound blobs"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
spec=$("$PYL" -I -B -S "$W/$HERE/copy_spec.py" "$W/$HERE/copy-specs.json" "$C" "$P") || stop "the class row (copy_spec.py)"
echo "$spec"
tl=$(printf '%s\n' "$spec" | awk -F= -v k="S_tl_$MODE" '$1 == k {print $2}')
[[ $tl =~ ^[0-9]{2}:[0-5][0-9]:[0-5][0-9]$ ]] || stop "no time limit for $MODE in the class row"
JOB=$PW/job/sbatch_ensemble_copy.sh
cp "$W/$HERE/sbatch_ensemble_copy.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_ensemble_copy.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
args=("$PW" "$M" "$C" "$MODE")
[ "$MODE" = list ] || args+=("$LSHA")
[ "$MODE" = hpss ] && args+=("$SSHA")
id=$(sbatch --parsable -A m3246 -q xfer --licenses=SCRATCH --no-requeue -t "$tl" -J "${J}_$MODE" \
     -o "$PW/logs/%x_%j.out" "$JOB" "${args[@]}") || stop "sbatch"
id=${id%%;*}; [[ $id =~ ^[0-9]+$ ]] || stop "sbatch printed [$id]"
JOBS+=("$id"); echo "$id" > "$PW/$MODE.jobid" || stop "$MODE.jobid"
sj=$(scontrol show job "$id") || stop "scontrol show $id"
got=$(printf '%s\n' "$sj" | grep -oE "TimeLimit=[^ ]*"); echo "$id $got"
[ "$got" = "TimeLimit=$tl" ] || stop "job $id's time limit is ${got#TimeLimit=}, not $tl"
printf '%s\n' "$sj" | grep -oE "(JobId|JobName|JobState|Reason|TimeLimit|Partition|QOS|NumNodes|Account)=[^ ]*" | tr '\n' ' '; echo
echo "SUBMITTED $MODE=$id"
echo "end=$(date -u +%FT%TZ)"
