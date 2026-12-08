#!/bin/bash
# The ENSEMBLE pilot's login step (saul), sent on stdin by connect_pilot.sh as `bash -s <M> submit`.
# M is the commit that merges this package (named in the director's GO). In order, each refusing with STOP, and every
# command whose output a gate reads must itself succeed (second read 1, B2):
#   1. M is 40 hex; PW is new; no enspilot_ job is queued; no cov2d job is unended (squeue, sacct);
#   2. iris: this submit's reservation THIS (2 jobs x 1 node x TL) is at most half the m3246_g balance;
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir (two concurrent submits cannot share it);
#   5. the deploy: a fresh clone at M, clean, the bound blobs, each table's digest; one detached worktree per producer
#      commit the tables schedule, each clean at its commit;
#   6. the PREFLIGHT (run_pilot.py --pass preflight): the exact ROSTER, committed inputs, producer code pins, every read
#      fenced before it is touched, receipted reads by size and mtime_ns;
#   7. if the Flux member is scheduled: the staged flux file's sha256; then the tape references of members 5-7
#      (pilot_refs.py: hsi get + Python tarfile, never htar), each by size and sha256;
#   8. sbatch of a PRIVATE copy of the job script whose sha256 is the bound one: the main job HELD (its id written at
#      once), the repeat job after it (afterany, its id written at once), both TimeLimits read back, the main job
#      released. Any failure after a job id exists cancels every job submitted.
# Writes only under PW. Reads, besides the deploy: the staged inputs (6, 7: lstat; the flux file hashed) and the
# reference tar on HPSS (7). Not under set -u.
M=$1; MODE=$2
J=enspilot
P=/pscratch/sd/j/josephrb
PW=$P/ensemble-pilot-20261208
DD=$PW/deploy; W=$DD/wrapper
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
ROSTER=m1-float32,m1-float64,m2-float32,m3-float32,m4-float32,m5,m6,m7   # declaration §6: members 1-7
# --- TABLES (written by fill_pins.py from the committed tables; its --check fails on any drift)
TABLES="$HERE/tables/lr-members.json:82867f79fe8c5c72f4752911585bd03de2791d1e39f3357280b66c8d74eb430c $HERE/tables/pilot-members.json:b8d233124155169310d61422f8a6ab68c6b97d210c66dfba843b59af94ab26db"
FLUX_SCHEDULED=0
# --- end TABLES
FLUX=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs-flux/flux_integral_universes_MEFHC.root
FLUX_SHA=5eecae84509ba8ededbe8fdee63508d8e36cd057cc0547a940383f80248580eb
THIS=3.0; TL=01:30:00
NEED_KIB=52428800                  # 50 GiB: one 1.1 GB table, 2 x 8 attempts' products, columns and side files
JOBS=()
stop() { echo "STOP $*"; [ "${#JOBS[@]}" -gt 0 ] && { scancel "${JOBS[@]}"; echo "cancelled ${JOBS[*]}"; }; echo "end=$(date -u +%FT%TZ)"; exit 2; }
[ "$MODE" = submit ] || { echo "STOP mode must be submit"; exit 2; }
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ $FLUX_SCHEDULED =~ ^[01]$ ]] || { echo "STOP FLUX_SCHEDULED is not filled"; exit 2; }
for t in $TABLES; do [[ ${t##*:} =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a table digest is not filled"; exit 2; }; done
[ -e "$PW" ] && { echo "STOP $PW exists"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M"
sq=$(squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
[ "$(printf '%s\n' "$sq" | awk -v j="${J}_" 'index($2, j) == 1' | wc -l | tr -d ' ')" = "0" ] || stop "an ${J}_ job is queued or running"
sa=$(sacct -X -n -P -S 2026-11-04 -u josephrb -o JobID,JobName,State) || stop "sacct failed"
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
exec > >(tee -a "$PW/logs/login.log") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
c3a9d969ac3e24e048409f64be5af031873dca636689807d69420bf5b277c5f3  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/pilot_refs.py
359e80a72331d9943711f19d1a6fe32f7debc6604d41f7dbad16b9602de46333  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/run_pilot.py
8a2d212437cacf95960f217364e1b8b19eeda6ff6259e1f333deb8d577df42ab  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/sbatch_pilot.sh
eeb5b285956e1072edb12ffd3bdd7e5b7412b37f2243b83c1838edd108c2d321  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m1-float32/argv.json
eeb5b285956e1072edb12ffd3bdd7e5b7412b37f2243b83c1838edd108c2d321  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m1-float64/argv.json
d9437b34dfdde627e8eac1fcb7c7286b1fcc98b7f744443b5bee1018d4f89002  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m2-float32/argv.json
3119caf132ac6eb37f82b10b39c36c0bc81cad0743d0885bef8289a90d945e48  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m2-float32/relocation.json
1687da65704f49908cf49120e09151aa0f0ba0cbf2164c6b88a7807e66ce5b7d  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m3-float32/argv.json
4f1e5a49efa4ae30b9a09cf78d442bb735d32bac88a6bccb5fad933eb6277ba9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m3-float32/read-pins.json
3119caf132ac6eb37f82b10b39c36c0bc81cad0743d0885bef8289a90d945e48  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m3-float32/relocation.json
7a65534571a576758cdc82890b36f338bf13cda0f3e39ac37851218be7eb17bc  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m4-float32/argv.json
3119caf132ac6eb37f82b10b39c36c0bc81cad0743d0885bef8289a90d945e48  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/attempts/m4-float32/relocation.json
82867f79fe8c5c72f4752911585bd03de2791d1e39f3357280b66c8d74eb430c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/lr-members.json
b8d233124155169310d61422f8a6ab68c6b97d210c66dfba843b59af94ab26db  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/pilot-members.json
2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f  nd-unfolding/ensemble/ens_capture.py
ef8da27061d648343826f5b3efba17a09c928158273d2694f9dd6131f02d365b  nd-unfolding/ensemble/ens_ll5d_b.py
4b9748877d13c21dc4750ad0f33c031fbdf335c71bfb2f7e3d6286648c9e1f83  nd-unfolding/ensemble/ens_ll5d_lat.py
00f3ebd4ad88e53fbb488c4b6bb36b986a64b66d7f164f2822fe516ddd42399a  nd-unfolding/ensemble/ens_pvl_unfold.py
e1fcb022246bc59722f422371a47926b8aabfbc92c2023acf7e61798e9b0b52f  nd-unfolding/ensemble/ens_s5n_pseudo.py
d410275575d25324ad5aaa2088c895213975c79205cb309b1906ee87e7756634  nd-unfolding/ensemble/ens_s5p_nullexp.py
136a81171f6d27b1151b11fa007aff631e44fbaaf42159cca3462d9a45fce3c3  nd-unfolding/ensemble/ensemble_common.py
ca611e55b48f75d76a399d24652cd621220b54a837f745ffe19ea6f7a4630e8e  nd-unfolding/ensemble/ensemble_data.py
5152658a3a9e478affc64e751b37935f9bd4a2dd0b631794ebb110bcc0c3a22c  nd-unfolding/ensemble/overlay_check.py
4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da  nd-unfolding/ess_e/ess_capture.py
f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990  nd-unfolding/evw5d/evw5d.py
ea3c6998d33f45c831b80da5e5228032a19fc392018ede54a7f52f2f283d1d48  setup_salloc_env.sh
SUMS
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
TF=(); RT=()
for t in $TABLES; do
  [ "$(cd "$W" && sha256sum "${t%:*}" | cut -d' ' -f1)" = "${t##*:}" ] || stop "${t%:*} is not ${t##*:}"
  TF+=("$W/${t%:*}"); RT+=(--tables "$W/${t%:*}:${t##*:}")
done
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
(cd "$PW" && "$PYL" -I -B "$W/$HERE/run_pilot.py" --pass preflight --wrapper "$W" --producers "$DD" --roster "$ROSTER" \
  --refs "$PW/refs" "${RT[@]}") || stop "the preflight"
if [ "$FLUX_SCHEDULED" = 1 ]; then
  f=$(sha256sum "$FLUX" | cut -d' ' -f1); echo "flux $f"
  [ "$f" = "$FLUX_SHA" ] || stop "the staged flux file is not $FLUX_SHA (the Flux member is scheduled)"
fi
(cd "$PW" && "$PYL" -I -B "$W/$HERE/pilot_refs.py" "${RT[@]}" --dest "$PW/refs" --work "$PW/refs-tar") || stop "the tape references"
JOB=$PW/job/sbatch_pilot.sh
cp "$W/$HERE/sbatch_pilot.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_pilot.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -q regular -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -t "$TL")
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
echo "SUBMITTED main=$main repeat=$rep"
echo "end=$(date -u +%FT%TZ)"
