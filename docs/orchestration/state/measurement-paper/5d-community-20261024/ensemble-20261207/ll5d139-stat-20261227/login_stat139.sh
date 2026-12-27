#!/bin/bash
# The login step of LL5D-139's new statistical replicas (README.md beside this file), sent on stdin by connect_stat139.sh. One call submits one job:
#   trial <M> <table sha>                                     one CPU node, 8 calls of 4 replicas, in a new folder
#   all   <M> <table sha> <stat folder>                       49 CPU nodes, the other 388 calls, in the trial's folder. Only after a good trial
#   parts <M> <table sha> <stat folder> <k>[,<k>...]          parts of `all` that ended before they made their folder, one CPU node each
#   again <M> <table sha> <stat folder> <name>[,<name>...]    one CPU node, up to 8 calls that passed every check and then crashed at Python's end. Once
# Order: arguments; the queue against the fence, no unended cov2d job; the node-hours used and asked for (200 at most, the repeated blocks' included); balance;
# quota (absolute limits); the main run's folder; the deploy (sparse, at M and at the producer M'); the table and the list, made there and compared with their sha256;
# the trial's result; then sbatch, the job HELD, read back, and released. From sbatch on, any way out but the last line cancels what this call submitted. It deletes no file.
P=/pscratch/sd/j/josephrb
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PRODUCER=a4fde1d9cae498d39161dd0478de95258db36c69
ENS=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207
HERE=$ENS/ll5d139-stat-20261227
C=nd-unfolding/ensemble/ll5d139
J=ll5d139_stat
ACC=m5425
MAIN=ll5d139-main-20261226T094923Z   # the main run
LIST_SHA=bae6214e404a33e738f3a543471b0e45dd7d928a98f092038261e04c1ce45e4b   # stat139.json, made from the table by stat139.py
FENCE="cov2d small139 purity139 met_ missmap fv5d_ ll5d139"   # ens-build's fence, and this test's own jobs
HOURS=200                            # node-hours on m5425 for all steps together, with the repeated blocks' (the director, 26 December 2026)
LIM=(20340965113856 9200000 30000)   # pscratch: 18.5 TiB (the director, 27 December 2026) and 9,200,000 files, 30,000 files kept spare
DEPLOY_CAP=3000                      # files and folders of a new folder's checkouts and tables, as in login139.sh
umask 077
LASTPART=48                          # the list has 49 tasks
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
new='[0-9]{8}T[0-9]{6}Z'; run='stat-(g18|ar23)-[0-9]+-[0-9]+'; part='(0|[1-9][0-9]?)'
ok=
case "$MODE" in
  trial) [ "$#" -eq 3 ] && ok=1 ;;
  all)   [ "$#" -eq 4 ] && ok=1 ;;
  parts) [ "$#" -eq 5 ] && [[ $5 =~ ^$part(,$part)*$ ]] && ok=1 ;;
  again) [ "$#" -eq 5 ] && [[ $5 =~ ^$run(,$run)*$ ]] && ok=1 ;;
esac
[ "$MODE" = trial ] || [[ $4 =~ ^ll5d139-stat-$new$ ]] || ok=
[ -n "$ok" ] && [[ $M =~ ^[0-9a-f]{40}$ && $3 =~ ^[0-9a-f]{64}$ ]] || { echo "STOP usage: see the top of login_stat139.sh"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || stop "ENS_DRY_RUN is set in the login environment"
for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID) stop "Slurm input variable $v in the login environment" ;; esac; done
if [ "$MODE" = parts ]; then
  IFS=, read -r -a K <<< "$5"
  [ -z "$(printf '%s\n' "${K[@]}" | sort | uniq -d)" ] || stop "a part is named twice"
  for k in "${K[@]}"; do [ "$k" -le "$LASTPART" ] || stop "there is no part $k"; done
fi
# each step's time limit, largest node-hours, scratch bytes and new files (README.md has the estimates)
case "$MODE" in
  trial) TL=01:45:00; NODE_H=1.75;  NEED_B=5368709120;  NEED_I=3500;  ARR= ;;
  all)   TL=03:30:00; NODE_H=171.5; NEED_B=10737418240; NEED_I=14000; ARR=0-$LASTPART ;;
  parts) TL=03:30:00; NODE_H=$(( ${#K[@]} * 35 / 10 )).$(( ${#K[@]} * 35 % 10 )); NEED_B=$(( ${#K[@]} * 268435456 )); NEED_I=$(( ${#K[@]} * 300 )); ARR=$5 ;;
  again) TL=03:30:00; NODE_H=3.5;   NEED_B=1073741824;  NEED_I=500;   ARR= ;;
esac
TS=$(date -u +%Y%m%dT%H%M%SZ)
if [ "$MODE" = trial ]; then PW=$P/ll5d139-stat-$TS; else PW=$P/$4; [ -d "$PW" ] && [ ! -L "$PW" ] || stop "no $PW"; fi
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE PW=$PW node_h_at_most=$NODE_H"
fenced() {   # no queued or running job's name starts with one of FENCE's names
  local sq n
  sq=$(squeue --all --me -h -o '%j') || stop "squeue failed"
  echo "squeue: [$(tr '\n' ' ' <<< "$sq")]"
  for n in $FENCE; do ! grep -q "^$n" <<< "$sq" || stop "a job $n* is queued or running"; done
}
fenced
sa=$(sacct -X -n -P -S now-30days -u josephrb -o JobID,JobName,State,ElapsedRaw,NNodes) || stop "sacct failed"
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$cv" ] || stop "a cov2d job is unended: $cv"
awk -F'|' -v n="$NODE_H" -v h="$HOURS" '$2 ~ /^ll5d139_(own|stat)_/ {if ($4 !~ /^[0-9]+$/ || $5 !~ /^[0-9]+$/) bad = 1; s += $4 * $5 / 3600}
  END {printf "node-hours used by earlier steps %.2f, this step at most %s, limit %s\n", s, n, h; exit !(!bad && s + n <= h)}' <<< "$sa" || stop "the node-hours would pass $HOURS: ask the director"
ir=$(iris 2>&1) || stop "iris failed"
awk -v a="$ACC" -v n="$NODE_H" '$1 == a {k++; ok = ($4 ~ /^[0-9.]+$/ && $5 ~ /^[0-9.]+$/ && n <= ($5 - $4) / 2); print} END {exit !(k == 1 && ok)}' <<< "$ir" \
  || stop "iris: $NODE_H node-h is above half the $ACC balance, or iris is unreadable"
T=$(mktemp -d "${TMPDIR:-/tmp}/ll5d139-quota.XXXXXX") || stop "mktemp"
NPY=$PYL
quota_ok "$NEED_B" "$NEED_I" "${LIM[@]}"
[ -f "$P/$MAIN/first/launch-run.json" ] && [ -d "$P/$MAIN/main" ] || stop "the main run's folder $P/$MAIN is not there"
if [ "$MODE" = trial ]; then for d in "$P"/ll5d139-stat-*/stat; do [ ! -e "$d" ] || stop "${d%/stat} already ran a trial"; done; fi
W=$PW/deploy/wrapper; PROD=$PW/deploy/producer-$PRODUCER
if [ "$MODE" = trial ]; then mkdir "$PW" && mkdir "$PW/logs" || stop "could not make $PW"; fi
exec > >(trap '' TERM; exec tee -a "$PW/logs/login-$MODE-$TS.log") 2>&1
echo "M=$M mode=$MODE PW=$PW"
if [ "$MODE" = trial ]; then
  git clone --quiet --filter=blob:none --no-checkout "$URL" "$W" || stop "clone"
  ( set -o pipefail
    git -C "$W" show "$M:$ENS/ll5d-launch-20261209/sparse-paths.txt" | grep -v '^#' || exit 1
    for f in ll5d-launch-20261209/sparse-required.txt ll5d-launch-20261209/sparse-wrapper.txt ll5d139-launch-20261223/sparse139.txt ll5d139-stat-20261227/sparse_stat139.txt; do
      git -C "$W" show "$M:$ENS/$f" | grep -v '^#' | sed 's#^#/#' || exit 1
    done ) > "$PW/sparse-set.txt" || stop "the sparse set at M"
  git -C "$W" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" && git -C "$W" checkout --quiet --detach "$M" || stop "checkout $M"
  git -C "$W" worktree add --quiet --no-checkout --detach "$PROD" "$PRODUCER" && git -C "$PROD" sparse-checkout set --no-cone --stdin < "$PW/sparse-set.txt" \
    && git -C "$PROD" reset --quiet --hard "$PRODUCER" || stop "the producer checkout"
fi
count() { local n; n=$(set -o pipefail; find "$PW" -xdev | wc -l) || stop "count the files of $PW"; echo "files of $PW: $n $1"; N=$n; }
for d in "$W $M" "$PROD $PRODUCER"; do
  h=$(git -C "${d% *}" rev-parse HEAD) && st=$(git -C "${d% *}" status --porcelain) || stop "git in ${d% *}"
  echo "${d% *} head=$h changed=$([ -z "$st" ] && echo 0 || wc -l <<< "$st")"; [ "$h" = "${d#* }" ] && [ -z "$st" ] || stop "${d% *} is not clean at ${d#* }"
done
if [ "$MODE" = trial ]; then (cd "$W" && "$PYL" -I -B "$C/table139.py" --producer-repo "$PROD" --out "$PW/tables") || stop "the table"; fi
s=$(sha256sum "$PW/tables/table139.json") && [ "${s%% *}" = "$3" ] || stop "the table is ${s%% *}, not the GO's $3"
TABLE=$PW/tables/table139.json:$3
if [ "$MODE" = trial ]; then (cd "$W" && "$PYL" -I -B "$C/stat139.py" list --table "$TABLE" --out "$PW/list") || stop "the list"; fi
s=$(sha256sum "$PW/list/stat139.json") && [ "${s%% *}" = "$LIST_SHA" ] || stop "the list is ${s%% *}, not $LIST_SHA"
count "(files and folders, before the job)"
[ "$MODE" != trial ] || [ "$N" -le "$DEPLOY_CAP" ] || stop "the new folder has $N files, over its cap of $DEPLOY_CAP"
if [ "$MODE" != trial ]; then "$PYL" -I -B "$W/$C/drive_stat139.py" trial-ok --pw "$PW" --table-sha "$3" --list-sha "$LIST_SHA" || stop "the trial"; fi
if [ "$MODE" = all ]; then
  ! grep -q " ${J}_all$" "$PW/jobs.txt" || stop "all was submitted before: use parts"
  K=($(seq 0 "$LASTPART"))
fi
if [ "$MODE" = parts ]; then grep -q " ${J}_all$" "$PW/jobs.txt" || stop "all has not been submitted"; fi
case "$MODE" in all|parts) for k in "${K[@]}"; do [ ! -e "$PW/stat/all-$k" ] || stop "part $k has been started before"; done ;; esac
if [ "$MODE" = again ]; then
  [ ! -e "$PW/stat/again-0" ] || stop "runs were repeated here before"
  for k in $(seq 0 "$LASTPART"); do [ -f "$PW/stat/all-$k/launch-run.json" ] || stop "part $k has no record"; done
fi
JOB=$PW/job_stat139-$TS-$$.sh
git -C "$W" show "$M:$HERE/job_stat139.sh" > "$JOB" && chmod 0500 "$JOB" || stop "the job script"
fenced
NAME=${J}_$MODE; o=(); [ -z "$ARR" ] || o=(--array="$ARR"); out=%x_%j.out; [ -z "$ARR" ] || out=%x_%A_%a.out
TRY=$NAME
ID=$(sbatch --parsable -A "$ACC" -C cpu -N 1 --exclusive --no-requeue --licenses=scratch,cfs --hold -q regular -t "$TL" -J "$NAME" -o "$PW/logs/$out" "${o[@]}" \
  "$JOB" "$PW" "$M" "${MODE/parts/all}" "$TABLE" "$P/$MAIN" "$LIST_SHA" $([ "$MODE" != again ] || echo "$5")) || stop "sbatch $NAME"
ID=${ID%%;*}
[[ $ID =~ ^[0-9]+$ ]] || stop "sbatch $NAME printed [$ID]"
JOBS+=("$ID"); TRY=; echo "$ID $NAME" >> "$PW/jobs.txt" || stop "jobs.txt"
kv=$(scontrol show job "$ID") || stop "scontrol show $ID"; kv=" $(tr '\n' ' ' <<< "$kv") "
for w in "JobName=$NAME" "Account=$ACC" "TimeLimit=$TL" "JobState=PENDING"; do [[ $kv == *" $w "* ]] || stop "job $ID does not show $w"; done
spread() { tr ',' '\n' <<< "$1" | awk -F- 'NF == 1 {print $1} NF == 2 {for (i = $1; i <= $2; i++) print i}' | sort -n | tr '\n' ' '; }   # 0-2,5 as 0 1 2 5
if [ -n "$ARR" ]; then
  [[ $kv =~ \ ArrayTaskId=([0-9,-]+)\  ]] && [ "$(spread "${BASH_REMATCH[1]}")" = "$(spread "$ARR")" ] || stop "job $ID does not show the parts $ARR"
fi
[[ $kv =~ \ QOS=regular(_[0-9]+)?\  ]] || stop "job $ID is not in regular"
[[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $ID is not one node per part"
echo "job $ID $NAME regular $TL array=${ARR:--}$([ "$MODE" != again ] || echo " $5")"
count "(files and folders, at the end of this call)"
scontrol release "${JOBS[@]}" || stop "release"
echo "SUBMITTED mode=$MODE jobs=${JOBS[*]} PW=$PW"
DONE=1
echo "end=$(date -u +%FT%TZ) rc=0"
exit 0
