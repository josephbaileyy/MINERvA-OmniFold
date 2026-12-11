#!/bin/bash
# Fix study step (ii), the divergence test (fix-study-20261209/FIX-STUDY-DECLARATION.md §2, §8 row (ii)): the staging and
# the submission, on a login node, from a /dev/shm copy of itself whose path is $1 (deleted at exit). $2 is M, the merge
# commit on main that the director names (the deploy is M, not a branch pin; the director's condition (a), 2026-12-09).
# In order:
#   no fs2_div job queued or running; the NEW root absent;
#   the COV2D fence: STOP if any cov2d-* job is queued or running (fail closed). The inputs are the ensemble stage's
#     own copies (ensemble-stage-20261208/inputs/, the same sha256s), never the originals, which are on cov2d's
#     protected list (cov2d's condition A, the director's condition (e), 2026-12-09);
#   iris against the half-balance rule;
#   a stat of both staged inputs and of RS1's pinned A0 base; each one's sha256, read O_NOATIME (system python3 -I),
#     must be its pin (the inputs: the stability input's 07fccc1a…/2addac8f…; the base: RS1's runs-SHA256SUMS);
#   a fresh clone into the NEW root at M, clean, M an ancestor of origin/main, with its blobs and the declaration's
#     sha256 at their pins;
#   the queue from the probe's own tasks, at the digest computed on the laptop from the same arguments;
#   the environment pre-check: python, lightgbm, scipy and numpy must be RS1's recorded versions (G0 (a) reads RS1's
#     base bitwise, so a changed environment is a STOP here, at 0 node-h, not a NOT REPRODUCED after the job);
#   the smoke: sbatch --test-only with the real entry point and arguments (no job);
#   one sbatch: sbatch_fs2.sh, --time=TLIMIT --qos=QOS (the command line overrides the script's #SBATCH --qos=regular;
#     the director's debug-QOS fallback, 2026-12-10: debug allows 0.5 h on Perlmutter CPU); scontrol's TimeLimit and
#     QOS must read TLIMIT and QOS, or the job is cancelled at once.
# $3 is cov2d's window token: the submit runs only inside a window cov2d holds (cov2d's rule, 2026-12-10), so the
# token must be present and well formed, and it is written to the log for cov2d's release --register.
# Writes only under the NEW root (refused if it exists). RS1's root and the staged inputs are read, never written.
# No set -u.
SELF=$1
PIN=$2
TOKEN=$3
NEW=/pscratch/sd/j/josephrb/fs2-debug-20261210
PRICE=0.34
TLIMIT=00:20:00
QOS=debug
JOB=fs2_div
STAGE=/pscratch/sd/j/josephrb/ensemble-stage-20261208/inputs
NPZ=$STAGE/of_inputs_5d.npz
BKG=$STAGE/bkg_dump.npz
NPZ_SHA=07fccc1abc7204bc29349b4ba96850986fe91e909e83fc54e8d1a6b3922a649f
BKG_SHA=2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955
RS1=/pscratch/sd/j/josephrb/rs1-a1-20261107/runs/A0/rs1_A0_b-_j-.npz
RS1_SHA=fd9f4b353915916a4af97e9594ce0c6507ebc9698c31519a5488a0eb635af7b8
QSHA=3d703489299604305c9cac6b818825b8ad48d237280f81590a0bcb404af60a2d
DECL=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/FIX-STUDY-DECLARATION.md
DECL_SHA=1ac714959105b9faca4d8d9f270648f3187bd1e5603ee3e9cd7cf175d754880f
ENV_WANT="python 3.11.14 lightgbm 4.6.0 scipy 1.16.3 numpy 1.26.4"
bail() { rm -f -- "$SELF"; exit 9; }
[ -n "$SELF" ] && [ -f "$SELF" ] || exit 9
case "$PIN" in *[!0-9a-f]*|"") rm -f -- "$SELF"; exit 9 ;; esac
[ "${#PIN}" -eq 40 ] || { rm -f -- "$SELF"; exit 9; }
[[ $TOKEN =~ ^ACK-COV2D-[A-Za-z0-9-]{1,80}$ ]] || { rm -f -- "$SELF"; exit 9; }
[ ! -e "$NEW" ] || bail
[ -z "$(squeue --me -h -n "$JOB" -o %i)" ] || bail
mkdir "$NEW" && mkdir "$NEW/logs" || bail
LOG=$NEW/logs/connect.log
exec > "$LOG" 2>&1
finish() { echo "fs2 submit rc=$1"; date -u +%FT%TZ; echo "$1" > "$NEW/logs/connect.done"; rm -f -- "$SELF"; exit "$1"; }
echo "node $(hostname) nproc=$(nproc) loadavg $(cut -d' ' -f1-3 /proc/loadavg)"
date -u +%FT%TZ
echo "connect script sha256 $(sha256sum "$SELF" | cut -d' ' -f1)"
echo "cov2d window token $TOKEN"
cp "$SELF" "$NEW/logs/fs2_submit.sh"

echo "== COV2D fence"
squeue -u josephrb -h -o '%i|%j|%T|%M|%l' > "$NEW/logs/squeue-before.txt" 2>&1 || { echo "STOP: squeue failed"; finish 9; }
cat "$NEW/logs/squeue-before.txt"
hits=$(awk -F'|' '$2 ~ /^cov2d-/' "$NEW/logs/squeue-before.txt")
[ -z "$hits" ] || { echo "STOP: cov2d jobs present:"; printf '%s\n' "$hits"; finish 9; }
echo "FENCE: no cov2d-* job queued or running"

echo "== iris"; timeout 120 iris < /dev/null > "$NEW/logs/iris.txt" 2>&1; head -2 "$NEW/logs/iris.txt"
row=$(grep -E '^m3246 ' "$NEW/logs/iris.txt" | head -1); echo "$row"
bal=$(echo "$row" | awk 'NF>=5 {printf "%.1f", $5-$4}')
[ -n "$bal" ] || { echo "STOP: could not read the m3246 balance"; finish 9; }
echo "balance_node_h=$bal half=$(awk -v b="$bal" 'BEGIN{printf "%.1f", b/2}') price=$PRICE"
awk -v b="$bal" -v c=$PRICE 'BEGIN{exit !(c <= b/2)}' || { echo "STOP: the price is above half the balance"; finish 9; }

echo "== stat, then the sha256 of each input, read O_NOATIME (system python3 -I)"
for f in "$NPZ" "$BKG" "$RS1"; do stat -c '%n size=%s mtime=%y atime=%x' "$f" || { echo "STOP: input missing"; finish 9; }; done
noatime_sha() {
  /usr/bin/python3 -I -c '
import hashlib, os, sys
fd = os.open(sys.argv[1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME)
h = hashlib.sha256()
while True:
    b = os.read(fd, 1 << 22)
    if not b:
        break
    h.update(b)
os.close(fd)
print(h.hexdigest())' "$1"
}
for pair in "$NPZ $NPZ_SHA" "$BKG $BKG_SHA" "$RS1 $RS1_SHA"; do
  f=${pair% *}; want=${pair#* }
  got=$(noatime_sha "$f") || { echo "STOP: the O_NOATIME read of $f failed"; finish 4; }
  echo "sha256 $got $f"
  [ "$got" = "$want" ] || { echo "STOP: $f is not its pin $want"; finish 4; }
  stat -c '%n atime=%x (after)' "$f"
done

echo "== the clone"
git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git "$NEW/deploy" > "$NEW/logs/clone.log" 2>&1 || { echo "STOP: clone"; finish 3; }
git -C "$NEW/deploy" -c advice.detachedHead=false checkout -q "$PIN" || { echo "STOP: checkout"; finish 3; }
[ "$(git -C "$NEW/deploy" rev-parse HEAD)" = "$PIN" ] || { echo "STOP: HEAD is not $PIN"; finish 9; }
n=$(git -C "$NEW/deploy" status --porcelain --ignored | wc -l); echo "deploy at $PIN; porcelain --ignored lines: $n"
[ "$n" -eq 0 ] || { echo "STOP: the deploy is not clean"; finish 9; }
git -C "$NEW/deploy" merge-base --is-ancestor "$PIN" origin/main || { echo "STOP: $PIN is not on origin/main"; finish 9; }
echo "M $PIN is on origin/main ($(git -C "$NEW/deploy" rev-parse origin/main))"
bad=0; nb=0
while read -r b p; do
  nb=$((nb + 1))
  [ "$(git -C "$NEW/deploy" hash-object "$p")" = "$b" ] || { echo "MISMATCH $p"; bad=$((bad + 1)); }
done <<BLOBS
52a29ae543d67976f8e63d2339b700ab5a5d25b5 nd-unfolding/fs_divergence_probe.py
70e28c102a4831e284883b4c4b159b0d4bdcfb7f nd-unfolding/fs_divergence_analyze.py
d5baf234cbba929568aa44211b5e88119159af20 nd-unfolding/sbatch_fs2.sh
8465d84f08e99ad12f2c4fb3afca2ea7efbe485b nd-unfolding/rounding_mechanism_probe.py
fa4781edab2447793156fc92ec71aacbba2470cd nd-unfolding/s5p_numerics.py
1a1898fe6b5a2c6b66d7b77d4d1f02e1fbb81f59 nd-unfolding/s5n_pseudo.py
21ba1cc953c49d0a754cbf40b4ef0036a881ce58 nd-unfolding/s5e_trace.py
e21c033b779fc604fa6cda72f1fc71d7f58b1e9c nd-unfolding/s5c_unfold.py
7e60ee2b262d686a7c96c18bb936b762c2835a20 nd-unfolding/omnifold_nn_core.py
25179f9f704e61a920c9d0005283b4fcd357d825 nd-unfolding/estimator_stability_probe.py
592e66601ad3742e2e38a4627406cf680d075089 nd-unfolding/fb_pilot_gates.py
62753383ec7dacb8d895b545cfe133e8857bf690 nd-unfolding/s5e_candidate.py
1a0c4a99ddf0ef715c02e48c605ddc03fb2c0647 2d-unfolding/unfold_2d_omnifold_unbinned.py
BLOBS
decl=$(sha256sum "$NEW/deploy/$DECL" | cut -d' ' -f1)
echo "blobs: $nb checked, $bad mismatches; declaration $decl"
[ "$bad" -eq 0 ] && [ "$nb" -eq 13 ] && [ "$decl" = "$DECL_SHA" ] || { echo "STOP: bound bytes"; finish 9; }

echo "== the queue"
( source "$NEW/deploy/setup_salloc_env.sh" > "$NEW/logs/env-tasks.log" 2>&1
  cd "$NEW/deploy" && PYTHONDONTWRITEBYTECODE=1 python3 -B nd-unfolding/fs_divergence_probe.py tasks \
    --out "$NEW/queue.tsv" --npz "$NPZ" --bkg "$BKG" \
    --expect-npz-sha256 "$NPZ_SHA" --expect-bkg-sha256 "$BKG_SHA" --runs "$NEW/runs" ) \
  || { echo "STOP: tasks"; finish 5; }
qs=$(sha256sum "$NEW/queue.tsv" | cut -d' ' -f1); echo "queue.tsv $qs"
[ "$qs" = "$QSHA" ] || { echo "STOP: the queue is not the one sent"; finish 5; }

echo "== the analysis entry point under the deploy's environment (an import check, no read)"
( source "$NEW/deploy/setup_salloc_env.sh" > "$NEW/logs/env-help.log" 2>&1
  cd "$NEW/deploy" && PYTHONDONTWRITEBYTECODE=1 python3 -B nd-unfolding/fs_divergence_analyze.py --help ) > "$NEW/logs/analyze-help.out" 2>&1 \
  || { cat "$NEW/logs/analyze-help.out"; echo "STOP: the analysis does not import under the deploy's environment"; finish 6; }
head -3 "$NEW/logs/analyze-help.out"

echo "== the environment"
envline=$( source "$NEW/deploy/setup_salloc_env.sh" > "$NEW/logs/env-precheck.log" 2>&1
  python3 -B -c "import lightgbm, scipy, numpy, sys; print('python', sys.version.split()[0], 'lightgbm', lightgbm.__version__, 'scipy', scipy.__version__, 'numpy', numpy.__version__)" ) \
  || { echo "STOP: the environment lacks lightgbm/scipy"; finish 7; }
echo "$envline"
[ "$envline" = "$ENV_WANT" ] || { echo "STOP: the environment is not RS1's ($ENV_WANT)"; finish 7; }

echo "== the smoke: sbatch --test-only (no job)"
cd "$NEW" || finish 9
sbatch --test-only --time=$TLIMIT --qos=$QOS --job-name=$JOB --output="$NEW/logs/%x_%j.out" \
  "$NEW/deploy/nd-unfolding/sbatch_fs2.sh" "$NEW/deploy" "$PIN" "$NEW" "$RS1" "$RS1_SHA" > "$NEW/logs/test-only.out" 2>&1
trc=$?; echo "test-only rc=$trc"; cat "$NEW/logs/test-only.out"
[ $trc = 0 ] || { echo "STOP at the smoke"; finish 8; }

date -u +%FT%TZ
sbatch --time=$TLIMIT --qos=$QOS --job-name=$JOB --output="$NEW/logs/%x_%j.out" \
  "$NEW/deploy/nd-unfolding/sbatch_fs2.sh" "$NEW/deploy" "$PIN" "$NEW" "$RS1" "$RS1_SHA" > "$NEW/logs/submit.out" 2>&1
rc=$?; echo "sbatch rc=$rc"; cat "$NEW/logs/submit.out"
[ $rc = 0 ] || { echo "STOP at sbatch"; finish $rc; }
job=$(sed -n 's/^Submitted batch job \([0-9][0-9]*\)$/\1/p' "$NEW/logs/submit.out")
[ -n "$job" ] || { echo "STOP: no job id"; finish 9; }
echo "fs2 job $job"; echo "$job" > "$NEW/logs/fs2.jobid"
scontrol show job "$job" | head -1   # "JobId=<id> JobName=fs2_div": the line cov2d's release --register cites
tl=$(scontrol show job "$job" | sed -n 's/.*TimeLimit=\([^ ]*\).*/\1/p' | head -1)
qos=$(scontrol show job "$job" | sed -n 's/.*QOS=\([^ ]*\).*/\1/p' | head -1)
echo "scontrol TimeLimit=$tl (declared $TLIMIT) QOS=$qos (declared $QOS)"
# Perlmutter maps a requested QOS to a site name with a suffix (regular -> regular_1, seen on job 62939335), so the
# check accepts QOS itself or QOS_<suffix>, and nothing else.
case "$qos" in "$QOS"|"$QOS"_*) qos_ok=1 ;; *) qos_ok=0 ;; esac
if [ "$tl" != "$TLIMIT" ] || [ "$qos_ok" != 1 ]; then
  scancel "$job"; echo "STOP: TimeLimit $tl / QOS $qos is not $TLIMIT / $QOS; job $job cancelled (rc $?)"; sleep 5
  sacct -j "$job" -X -n -P -o JobID,State,Elapsed; finish 6
fi
sleep 5
squeue -j "$job" -h -o "%i %j %T %M %l %D %q %a"
echo "deploy porcelain --ignored after: $(git -C "$NEW/deploy" status --porcelain --ignored | wc -l)"
finish 0
