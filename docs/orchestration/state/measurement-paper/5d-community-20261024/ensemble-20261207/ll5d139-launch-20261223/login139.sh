#!/bin/bash
# LL5D-139's login step, sent on stdin by connect139.sh. One call submits one kind of job:
#   step   <M> calib|vicheck|gate-g18|gate-ar23 [<calibration PATH:SHA:NPZSHA>]    one CPU node, in a new folder
#   debug  <M> <table sha>                                                         one debug GPU node, in a new debug folder
#   pilot  <M> <table sha> <debug folder>:<sha of debug/launch-run.json>           the census job, then 3 tasks, in a new folder
#   main   <M> <table sha> <debug folder>:<sha> <pilot folder>                     the census job, then 265 tasks, in a new folder
#   repeat <M> <table sha> <main folder> [jobs=K,...]                              68 repeat jobs, each excluding its originals' nodes
#   redo   <M> <table sha> <main folder> tasks=K,...                               tasks that did not finish: old folders moved to set-aside/
#   redo   <M> <table sha> <main folder> jobs=K,...                                the same for repeat jobs
# Order: arguments; no unended job of cov2d or of this test (for a step: of the same name, so that both gates can run at once); balance; quota (absolute limits); no earlier main run; the deploy (sparse, at M and at the producer M'); the table, made there
# and compared with the sha256 in the GO; the earlier records (login139.py); then sbatch, every job HELD, read back, and released together.
# From the first sbatch on, any way out but the last line cancels what this call submitted. It deletes no file.
P=/pscratch/sd/j/josephrb
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d139-launch-20261223
OLD=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-launch-20261209
C=nd-unfolding/ensemble/ll5d139
J=ll5d139
CONC=64
LIM=(20231013951078 9200000 30000)   # pscratch: 18.4 TiB and 9,200,000 files, 30,000 files kept spare (the director, LL5D-ROOM-1223: this script's steps only)
DEPLOY_CAP=3000                      # files and folders of a new folder's checkouts and tables; 2,253 at 135
umask 077
MODE=$1; M=$2; JOBS=(); DONE=; TRY=   # TRY: the name of a job whose sbatch has not given its number yet
cancel() {
  trap '' PIPE TERM INT HUP
  [ -z "$DONE" ] || return 0
  if [ "${#JOBS[@]}" -gt 0 ]; then
    if timeout 60 scancel "${JOBS[@]}"; then echo "cancelled ${JOBS[*]}"; else echo "CANCEL FAILED ${JOBS[*]}: tell cov2d and the director"; fi
  fi
  if [ -n "$TRY" ]; then   # Slurm may hold a job that sbatch did not report. No job of this name was there when this call began
    if timeout 60 scancel -u josephrb -n "$TRY"; then echo "cancelled any job named $TRY"; else echo "CANCEL FAILED, name $TRY: tell cov2d and the director"; fi
  fi
  JOBS=(); TRY=
}
stop() { cancel; echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
trap 'stop signal' TERM INT HUP PIPE
trap cancel EXIT
# --- quota_ok: fs4-t1-fleet-20261220/login_t1.sh's, byte for byte (#2732; the director: reuse it). It uses T, NPY and stop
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
# --- end of quota_ok
new='[0-9]{8}T[0-9]{6}Z'; list='(0|[1-9][0-9]{0,2})(,(0|[1-9][0-9]{0,2})){0,67}'
ok=
case "$MODE" in
  step)   [[ $3 =~ ^(calib|vicheck)$ && $# -eq 3 ]] && ok=1; [[ $3 =~ ^gate-(g18|ar23)$ && $# -eq 4 && $4 =~ ^$P/[A-Za-z0-9_./-]+:[0-9a-f]{64}:[0-9a-f]{64}$ ]] && ok=1 ;;
  debug)  [ "$#" -eq 3 ] && ok=1 ;;
  pilot)  [ "$#" -eq 4 ] && [[ $4 =~ ^ensemble-debug-$J-$new:[0-9a-f]{64}$ ]] && ok=1 ;;
  main)   [ "$#" -eq 5 ] && [[ $4 =~ ^ensemble-debug-$J-$new:[0-9a-f]{64}$ && $5 =~ ^$J-pilot-$new$ ]] && ok=1 ;;
  repeat) [[ $4 =~ ^$J-main-$new$ ]] && { [ "$#" -eq 4 ] || { [ "$#" -eq 5 ] && [[ $5 =~ ^jobs=$list$ ]]; }; } && ok=1 ;;
  redo)   [ "$#" -eq 5 ] && [[ $4 =~ ^$J-main-$new$ && $5 =~ ^(jobs|tasks)=$list$ ]] && ok=1 ;;
esac
[ -n "$ok" ] && [[ $M =~ ^[0-9a-f]{40}$ ]] && { [ "$MODE" = step ] || [[ $3 =~ ^[0-9a-f]{64}$ ]]; } || { echo "STOP usage: see the top of login139.sh"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the login environment"
for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;; esac; done
# each mode's largest node-hours (jobs x time limit), scratch bytes and new files. The file numbers are caps near the estimates in README.md
ACC=m3246_g; NEED_B=5368709120; NEED_I=3500
case "$MODE" in
  step)   ACC=m5425; TL=31:00:00; NODE_H=31
          [ "$3" = calib ] && { TL=05:00:00; NODE_H=5; }; [ "$3" = vicheck ] && { TL=01:00:00; NODE_H=1; } ;;
  debug)  TL=00:30:00; NODE_H=0.5 ;;
  pilot)  TL=00:45:00; NODE_H=2.75 ;;
  main)   TL=00:45:00; NODE_H=199.25; NEED_B=12884901888; NEED_I=22000 ;;
  repeat) TL=00:45:00; NODE_H=51; NEED_I=5000 ;;
  redo)   TL=00:45:00; n=${5//[^,]/}; NODE_H=$(awk -v n="${#n}" 'BEGIN{print 0.75 * (n + 1)}'); NEED_I=$((110 * (${#n} + 1))) ;;
esac
TS=$(date -u +%Y%m%dT%H%M%SZ)
case "$MODE" in
  step) PW=$P/$J-$3-$TS ;; debug) PW=$P/ensemble-debug-$J-$TS ;; pilot|main) PW=$P/$J-$MODE-$TS ;; *) PW=$P/$4; [ -d "$PW" ] && [ ! -L "$PW" ] || stop "no $PW" ;;
esac
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW node_h_at_most=$NODE_H"
sq=$(squeue --all --me -h -o '%i %j %T') || stop "squeue failed"
echo "squeue: [$(tr '\n' ';' <<< "$sq")]"
STEP=${J}_${3//-/_}                    # a step's job name: cov2d's guard and register take only a-z, 0-9 and _
if [ "$MODE" = step ]; then awk -v j="$STEP" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $STEP job is queued or running"
else awk -v j="$J" 'index($2, j) == 1 {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running"; fi
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
ir=$(iris 2>&1) || stop "iris failed"
awk -v a="$ACC" -v n="$NODE_H" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
T=$(mktemp -d "${TMPDIR:-/tmp}/ll5d139-quota.XXXXXX") || stop "mktemp"
NPY=$PYL
quota_ok "$NEED_B" "$NEED_I" "${LIM[@]}"
if [ "$MODE" = main ]; then for d in "$P/$J"-main-*/main; do [ ! -e "$d" ] || stop "${d%/main} already ran production tasks: finish it with redo and repeat"; done; fi
W=$PW/deploy/wrapper; PROD=$PW/deploy/producer-$PRODUCER
if [ "$MODE" = repeat ] || [ "$MODE" = redo ]; then
  exec > >(trap '' TERM; exec tee -a "$PW/logs/login-$MODE-$TS.log") 2>&1
else
  mkdir "$PW" && mkdir "$PW/logs" || stop "could not make $PW"
  exec > >(trap '' TERM; exec tee -a "$PW/logs/login-$MODE-$TS.log") 2>&1
  echo "M=$M mode=$MODE PW=$PW"
  [ "$MODE" != debug ] || printf '{"schema": "ensemble-debug-pw/1", "package": "ll5d139", "M": "%s"}\n' "$M" > "$PW/ENS-DEBUG-PW.json" || stop "the debug marker"
  git clone --quiet --filter=blob:none --no-checkout "$URL" "$W" || stop "clone"
  { git -C "$W" show "$M:$OLD/sparse-paths.txt" | grep -v '^#' && git -C "$W" show "$M:$OLD/sparse-required.txt" | grep -v '^#' | sed 's#^#/#' && \
    git -C "$W" show "$M:$OLD/sparse-wrapper.txt" | grep -v '^#' | sed 's#^#/#' && git -C "$W" show "$M:$HERE/sparse139.txt" | grep -v '^#' | sed 's#^#/#'; } \
    > "$PW/sparse-set.txt" || stop "the sparse set at M"
  git -C "$W" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" && git -C "$W" checkout --quiet --detach "$M" || stop "checkout $M"
  git -C "$W" worktree add --quiet --no-checkout --detach "$PROD" "$PRODUCER" && git -C "$PROD" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" \
    && git -C "$PROD" reset --quiet --hard "$PRODUCER" || stop "the producer checkout"
fi
count() { local n; n=$(set -o pipefail; find "$PW" -xdev | wc -l) || stop "count the files of $PW"; echo "files of $PW: $n $1"; N=$n; }
for d in "$W $M" "$PROD $PRODUCER"; do
  h=$(git -C "${d% *}" rev-parse HEAD) && st=$(git -C "${d% *}" status --porcelain) || stop "git in ${d% *}"
  echo "${d% *} head=$h changed=$([ -z "$st" ] && echo 0 || wc -l <<< "$st")"; [ "$h" = "${d#* }" ] && [ -z "$st" ] || stop "${d% *} is not clean at ${d#* }"
done
TABLE=-
if [ "$MODE" != step ]; then
  if [ ! -d "$PW/tables" ]; then
    (cd "$W" && "$PYL" -I -B "$C/table139.py" --producer-repo "$PROD" --out "$PW/tables") || stop "the table"
  fi
  s=$(sha256sum "$PW/tables/table139.json") && [ "${s%% *}" = "$3" ] || stop "the table is ${s%% *}, not the GO's $3"
  TABLE=$PW/tables/table139.json:$3
  L=("$PYL" -I -B "$W/$C/login139.py")
fi
count "(files and folders, before the jobs)"
case "$MODE" in repeat|redo) ;; *) [ "$N" -le "$DEPLOY_CAP" ] || stop "the new folder has $N files, over its cap of $DEPLOY_CAP" ;; esac
if [ "$MODE" = pilot ] || [ "$MODE" = main ]; then
  "${L[@]}" debug-ok --table "$TABLE" --head "$M" --receipt "$P/${4%:*}/debug/launch-run.json:${4##*:}" || stop "the debug run"
fi
[ "$MODE" != main ] || "${L[@]}" pilot-ok --table "$TABLE" --head "$M" --pw "$P/$5" || stop "the pilot"
JOB=$PW/job139-$TS-$$.sh
git -C "$W" show "$M:$HERE/job139.sh" > "$JOB" && chmod 0500 "$JOB" || stop "the job script"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue --kill-on-invalid-dep=yes --licenses=scratch --hold)
[ "$MODE" != step ] || SB=(-A m5425 -C cpu -N 1 --exclusive --no-requeue --kill-on-invalid-dep=yes --licenses=scratch --hold)
submit() {   # submit <name> <qos> <time limit> <indices of an array, or -> <more sbatch options, or -> <job script arguments>: sets ID
  local name=$1 qos=$2 tl=$3 arr=$4 more=$5 kv o=() h shown q got; shift 5
  [ "$arr" = - ] || o+=(--array="$arr%$CONC"); [ "$more" = - ] || o+=("$more")
  TRY=$name
  ID=$(sbatch --parsable "${SB[@]}" -q "$qos" -t "$tl" -J "$name" -o "$PW/logs/%x_%A_%a.out" "${o[@]}" "$JOB" "$PW" "$M" "$@") || stop "sbatch $name"
  ID=${ID%%;*}
  [[ $ID =~ ^[0-9]+$ ]] || stop "sbatch $name printed [$ID]"
  JOBS+=("$ID"); TRY=; echo "$ID $name" >> "$PW/jobs.txt" || stop "jobs.txt"
  kv=" $(scontrol show job "$ID" | tr '\n' ' ') " || stop "scontrol show $ID"
  h=$((10#${tl%%:*})); shown=$tl                        # Slurm prints 31:00:00 as 1-07:00:00
  [ "$h" -lt 24 ] || shown=$(printf '%d-%02d:%s' $((h / 24)) $((h % 24)) "${tl#*:}")
  for w in "JobName=$name" "Account=${SB[1]}" "TimeLimit=$shown" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $ID does not show $w"; done
  q=" QOS=gpu_$qos "; [ "$MODE" != step ] || q=" QOS=$qos(_[0-9]+)? "      # a CPU job in regular reads back as regular_1, a GPU job as gpu_regular
  [[ $kv =~ $q ]] || stop "job $ID is not in $qos"
  if [[ $more == --exclude=* ]]; then                      # every node by name: Slurm prints a list like nid[001000-001003]
    got=${kv#* ExcNodeList=}; got=$(scontrol show hostnames "${got%% *}" | LC_ALL=C sort | paste -sd,) || stop "job $ID: excluded nodes not read"
    [ "$got" = "${more#--exclude=}" ] || stop "job $ID excludes [$got], not [${more#--exclude=}]"
  fi
  echo "job $ID $name $qos $tl array=$arr $more"
}
case "$MODE" in
  step)  submit "$STEP" regular "$TL" - - step 0 - "$3" ${4:+"$4"} ;;
  debug) submit "${J}_debug" debug "$TL" - - debug 0 "$TABLE" ;;
  pilot|main)
    n=2; [ "$MODE" = pilot ] || n=264
    submit "${J}_first" regular 00:30:00 - - first 0 "$TABLE"
    submit "${J}_$MODE" regular "$TL" "0-$n" "--dependency=afterok:$ID" "$MODE" array "$TABLE" ;;
  redo)
    "${L[@]}" set-aside --table "$TABLE" --pw "$PW" "--${5%%=*}" "${5#*=}" || stop "set-aside" ;;&
  redo) if [ "${5%%=*}" = tasks ]; then submit "${J}_main" regular "$TL" "${5#*=}" - main array "$TABLE"; fi ;;&
  repeat|redo)
    if [ "$MODE" = repeat ] || [ "${5%%=*}" = jobs ]; then
      rows=$("${L[@]}" nodes --table "$TABLE" --pw "$PW" ${5:+--jobs "${5#*=}"}) && [ -n "$rows" ] || stop "the repeats' nodes"
      while IFS=$'\t' read -r k ns; do submit "${J}_repeat" regular "$TL" - "--exclude=$ns" repeat "$k" "$TABLE" < /dev/null; done <<< "$rows"
    fi ;;
esac
count "(files and folders, at the end of this call)"
scontrol release "${JOBS[@]}" || stop "release"
echo "SUBMITTED mode=$MODE jobs=${JOBS[*]} PW=$PW"
DONE=1
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
