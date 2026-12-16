#!/bin/bash
# laterals139 stage 1: the login script (laterals139-rebind-20261215), sent by connect_rebind.sh as its verified
# snapshot:   bash -s <M> run      ONE job: rebind_139.py on the ten binding-2 lateral and three run-period backgrounds, in a NEW PW
# Built from verify-arrays' login_verify.sh: its cancel, stop, traps, publish, finish, iris, quota and jobcheck code
# is carried over VERBATIM (generator mk_login.py; a test compares the ranges), with a NEW PW in place of a VDIR
# inside an existing one. In order, each refusing with STOP before any sbatch:
#   1. the arguments; ENS_DRY_RUN and Slurm input variables are not in the environment;
#   2. no ensrbd job is queued (all partitions, hidden ones too) and no job of the protected lane is unended;
#   3. iris: this job's node-h within half the m3246_g balance (exact); pscratch headroom for the clone AND the
#      outputs, checked BEFORE anything is written (read 1);
#   4. PW = $P/ensemble-rebind139-<UTC>, made NEW (exclusive mkdir, 0700): the only place anything is written;
#   5. a fresh clone at M into PW/deploy/wrapper, clean, and the bound blobs (the BOUND block), the table's digest;
#   6. the PREFLIGHT (rebind_139.py --pass preflight): the table, the tool blob, the fence, every input lstat'd (no
#      input is opened on the login; no CFS path is named);
#   7. sbatch --hold of a PRIVATE copy of the bound job script with arrays-a's flags VERBATIM
#      (login_arrays_a.sh:279 `SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)`), QOS debug,
#      TL 00:30:00, read back (ONE record, name, account, QOS debug or gpu_debug, time limit, one node, not an array,
#      gres/gpu:4, held); just before the release, no OTHER ensrbd job may be queued (read 1: two concurrent logins
#      both stop, and both jobs are cancelled); then released. A cluster-routed sbatch answer (<id>;<cluster>) is
#      cancelled at once with scancel -M and the queue read back (read 1).
# SUBMITTED is published LAST (arrays-a's publish). Any way out before DONE cancels the job. Not under set -u.
M=$1; MODE=$2
J=ensrbd
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
# --- TABLE (written by fill_rebind_pins.py from the committed table; its --check fails on any drift)
TSPEC="$HERE/tables/rebind139.json:e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488"
# --- end TABLE
TL=00:30:00; THIS=0.5                       # one GPU node, 30 min (README, "Account"); estimate 13 x 10.7 s (U-B rerun-bkg_ALL) = 139 s
NEED_KIB=5242880                            # 5 GiB: the clone (4 GiB, verify-arrays' bound) and thirteen outputs, ~29 MB each (estimate: sources' bkg sizes)
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; RELOCK=
NAME_RE='^ensrbd_[a-z0-9_]{1,3}$'           # this package's job names, and only those
cancel_all() {   # idempotent; never stops on its own output (PIPE ignored); nothing once the run is DONE
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || return 0
  local rc=0 n left msg
  local q=
  if [ "${#JOBS[@]}" -gt 0 ]; then timeout 20 scancel "${JOBS[@]}" || rc=1; fi
  for n in "${NAMES[@]}"; do
    [[ $n =~ $NAME_RE ]] || { rc=1; continue; }
    timeout 20 scancel -u josephrb -n "$n" || rc=1
  done
  if [ "${#NAMES[@]}" -gt 0 ]; then
    q=$(timeout 20 squeue -u josephrb -h -o '%i %j %T' -n "$(IFS=,; echo "${NAMES[*]}")") || { rc=1; q="(squeue failed)"; }
    left=$(awk '$3 != "CANCELLED" && $3 != "COMPLETING" && NF' <<< "$q") || { rc=1; left="(awk failed)"; }
    [ -z "$left" ] || rc=1
  fi
  q=${q//$'\n'/;}; left=${left//$'\n'/;}
  if [ "$rc" -eq 0 ]; then msg="cancelled ids=[${JOBS[*]}] names=[${NAMES[*]}] queue after=[$q]"
  else msg="CANCEL FAILED ids=[${JOBS[*]}] names=[${NAMES[*]}] still queued=[$left] queue after=[$q]"; fi
  [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"
  echo "$msg"
}
wbits() {   # wbits <path>: its write bits (octal mode & 0222), from the mode itself, not from access(2)
  local m; m=$(stat -c %a -- "$1") && [[ $m =~ ^[0-7]+$ ]] || return 1
  echo $(( 8#$m & 8#222 ))
}
relock_pending() {   # a PW root reopened for the mkdir is relocked on EVERY way out (reads 3, 4)
  [ -n "$RELOCK" ] || return 0
  if chmod a-w "$PW" && [ "$(wbits "$PW")" = 0 ]; then RELOCK=; echo "PW root relocked"
  else echo "WARNING the PW root $PW could not be relocked: run chmod a-w on it by hand"; fi
}
stop() {
  trap '' PIPE; relock_pending; cancel_all
  if [ -n "$DONE" ]; then
    msg="AFTER SUBMITTED: ids=[${JOBS[*]}] stay queued (the submit completed); STOP $*"
    [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"; echo "$msg"
  fi
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
trap 'stop "signal TERM"' TERM
trap 'stop "signal INT"' INT
trap 'stop "signal HUP"' HUP
trap 'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"
      stop "SIGPIPE (the log tee or the connection is gone)"' PIPE
trap 'relock_pending; [ -n "$DONE" ] || cancel_all' EXIT
{ [ "$MODE" = run ] && [ "$#" -eq 2 ]; } || { echo "STOP usage: <M> run"; exit 2; }
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
[[ ${TSPEC##*:} =~ ^[0-9a-f]{64}$ ]] && [ "${TSPEC##*:}" != "$(printf '0%.0s' {1..64})" ] || { echo "STOP the table digest is not filled"; exit 2; }
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF|SLURM_CONF_SERVER) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || { echo "login env: $v=[${!v}] (unset)"; unset "$v"; }; done
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M mode=$MODE pid=$$"
sq=$(squeue --me -a -h -o '%i %j %T %l %D') || { echo "STOP squeue failed"; exit 2; }
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(awk -v j="$J" 'index($2, j) == 1 {n++} END {print n + 0}' <<< "$sq") || { echo "STOP could not count the queued jobs"; exit 2; }
[ "$nq" = 0 ] || { echo "STOP an $J job is queued or running"; exit 2; }
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || { echo "STOP could not read sacct's rows"; exit 2; }
[ -z "$cv" ] || { echo "STOP a cov2d job is unended: $cv"; exit 2; }
ir=$(iris 2>&1) || stop "iris failed"
row=$(awk '$1 == "m3246_g" {print; exit}' <<< "$ir") || stop "could not read iris's rows"; echo "== iris"; echo "$row"
bal=$("$PYL" -I -B -c 'import re, sys
from fractions import Fraction
rows = [l.split() for l in sys.stdin.read().splitlines() if l.split()[:1] == ["m3246_g"]]
dec = re.compile(r"\d+(\.\d+)?")
assert len(rows) == 1 and len(rows[0]) >= 5 and dec.fullmatch(rows[0][3]) and dec.fullmatch(rows[0][4]), rows
assert dec.fullmatch(sys.argv[1]), sys.argv[1]
b = Fraction(rows[0][4]) - Fraction(rows[0][3])
print(f"{rows[0][4]} - {rows[0][3]}")
sys.exit(0 if Fraction(sys.argv[1]) <= b / 2 else 3)' "$THIS" <<< "$ir"); brc=$?
echo "balance_node_h=$bal this=$THIS rc=$brc"
[ "$brc" = 0 ] || stop "iris: this job's $THIS node-h is above half the m3246_g balance [$bal], or iris is unreadable (rc $brc)"
q=$(lfs quota -q -u josephrb /pscratch 2>&1) || stop "lfs quota failed"
echo "== lfs quota"; echo "$q"
head=$(awk 'NR==1 && NF>=4 {u=$2; gsub(/\*/,"",u); if ($3 > 0 && u ~ /^[0-9]+$/) print $3-u}' <<< "$q") \
  || stop "could not read the pscratch quota"
[[ $head =~ ^-?[0-9]+$ ]] || stop "could not read the pscratch quota"
[ "$head" -ge "$NEED_KIB" ] || stop "pscratch headroom $head KiB is under $NEED_KIB"
JN=${J}_lat
TS=$(date -u +%Y%m%dT%H%M%SZ)
PW=$P/ensemble-rebind139-$TS
[[ $PW =~ ^/[A-Za-z0-9_./-]+$ ]] || stop "PW [$PW] is not a plain absolute path"
mkdir -m 0700 "$PW" || stop "could not make $PW (exists?)"
mkdir "$PW/deploy" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/cancel.txt
exec 3>&1
exec > >(tee -a "$PW/login.log"; echo "$?" > "$PW/tee.rc") 2>&1
TRC=
publish() {   # arrays-a's publish: drain the tee, write SUBMITTED straight to the connection (checked), DONE at once
  exec 1>&3 2>&3
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    [ -s "$PW/tee.rc" ] && { TRC=$(cat "$PW/tee.rc"); break; }; sleep 1
  done
  echo "RELAYED tee_rc=${TRC:-none}" || stop "the connection is gone (RELAYED)"
  echo "$1" || stop "the connection is gone (SUBMITTED not delivered)"
  DONE=1
  echo "$1" >> "$PW/login.log" || echo "WARNING login.log append failed (this output is the receipt)"
}
finish() {
  [ "$TRC" = 0 ] && exit 0
  echo "AFTER SUBMITTED: the job stays queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  exit 4
}
echo "PW=$PW"
W=$PW/deploy/wrapper
for v in $(compgen -e); do case "$v" in GIT_*) echo "login env: $v unset before the clone"; unset "$v" ;; esac; done
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null    # no system or user config reaches the clone
git -c core.hooksPath=/dev/null clone --quiet "$URL" "$W" && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" \
  || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "clone porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the clone is not clean at M"
# --- BOUND (written by fill_rebind_pins.py from the files at this commit; its --check fails on any drift)
cat > "$PW/bound.sha256" <<'SUMS'
82ac1e62935c7b7d6e83019cba79227a14a10f0613d25fa1b047bf5fedf1af0e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/rebind_139.py
efc38d4715674c31af77f2af66cdc99fe3c24b0a0303aa144592986866f54340  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/sbatch_rebind.sh
e5b6dce58ebd77d10e007de1b656ed054fae1ed41567a0fdc44633d68bf80488  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/laterals139-rebind-20261215/tables/rebind139.json
f92d034df0db5bf487f689b0efc1eb8862396303647fa1172ad5e6eaa3f4c47a  docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/production-config.ready.json
2398410e6d29c8b282540e1694f581fea63de8fc8da2155b450ba6001c861207  docs/orchestration/state/v2-20261130/eavail139/binding-u1/eavail139_bkg_rebind.py
SUMS
# --- end BOUND
[ "$?" = 0 ] && [ -s "$PW/bound.sha256" ] || stop "the BOUND block is empty (fill_rebind_pins.py was not run)"
(cd "$W" && sha256sum -c "$PW/bound.sha256") || stop "bound blobs differ"
[ "$(cd "$W" && sha256sum "${TSPEC%:*}" | cut -d' ' -f1)" = "${TSPEC##*:}" ] || stop "${TSPEC%:*} is not ${TSPEC##*:}"
(cd "$PW" && /usr/bin/env -i PATH=/usr/bin:/bin "$PYL" -I -B "$W/$HERE/rebind_139.py" --pass preflight --wrapper "$W" \
  --table "$W/$TSPEC" --root "$PW/out") || stop "the preflight"

JOB=$PW/job/sbatch_rebind.sh
cp "$W/$HERE/sbatch_rebind.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_rebind.sh" '$2 == f {print $1}' "$PW/bound.sha256")
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(sha256sum "$JOB" | cut -d' ' -f1)" = "$want" ] || stop "the job script copy is not the bound one"
SB=(-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue)
jobcheck() {   # arrays-a's jobcheck, non-array form, plus id/GPU/held: <job id> <qos> <time limit> <job name>
  local sj n kv
  sj=$(scontrol show job "$1") || stop "scontrol show $1"
  n=$(awk '/^JobId=/ {n++} END {print n + 0}' <<< "$sj") || stop "could not count job $1's records"
  kv=" $(tr '\n' ' ' <<< "$sj") "
  echo "$1 records=$n$(grep -oE ' (JobName|Account|QOS|TimeLimit|ArrayJobId|ArrayTaskId)=[^ ]*' <<< "$kv" | tr -d '\n')"
  [ "$n" = 1 ] || stop "job $1 has $n records, not one"
  [[ $kv == *" TimeLimit=$3 "* ]] || stop "job $1's time limit is not $3"
  [[ $kv == *" QOS=$2 "* || $kv == *" QOS=gpu_$2 "* ]] || stop "job $1's QOS is not $2"
  [[ $kv == *" JobName=$4 "* && $kv == *" Account=m3246_g "* ]] || stop "job $1 is not $4 on m3246_g"
  [[ $kv =~ \ NumNodes=1(-1)?\  ]] || stop "job $1 does not ask for exactly one node"
  [[ $kv != *" ArrayJobId="* && $kv != *" ArrayTaskId="* ]] || stop "job $1 is an array"
  # The same ONE record, parsed (reads 3-7): lines that start with a whole-line free-text field (Command, SubmitLine,
  # WorkDir, StdIn, StdOut, StdErr) never enter the token parse, and only SubmitLine may hold whitespace; every other
  # line is split into Key=value tokens; a comment-type field anywhere refuses; each checked key occurs exactly once
  # and is compared by exact value, so no free-text value can supply a field.
  "$PYL" -I -B -c 'import re, sys
jid, qos, tl, name = sys.argv[1:5]
WHOLE = {"Command", "SubmitLine", "WorkDir", "StdIn", "StdOut", "StdErr"}
FREE = {"Comment", "AdminComment", "SystemComment", "Extra", "Container", "ContainerID"}
KEY = re.compile(r"([A-Za-z][A-Za-z0-9_:/]*)=(.*)\Z", re.S)
CHECKED = ("JobId", "TresPerNode", "JobState", "Reason", "JobName", "Account", "QOS", "TimeLimit", "NumNodes")
seen, vals = {}, {}
for line in sys.stdin.read().split("\n"):
    s = line.strip()
    if not s:
        continue
    m = KEY.match(s)
    if m and m.group(1) in WHOLE:
        seen[m.group(1)] = seen.get(m.group(1), 0) + 1
        assert m.group(1) == "SubmitLine" or not re.search(r"\s", m.group(2)), f"{m.group(1)} holds whitespace"
        continue
    for tok in s.split():
        m = KEY.match(tok)
        if not m:
            continue                                  # e.g. a bare NtasksPerTRES:0: it supplies no key
        k, v = m.groups()
        assert k not in FREE and k not in WHOLE, f"field {k} inside a token line"
        vals.setdefault(k, []).append(v)
assert all(n == 1 for n in seen.values()), f"a whole-line field more than once: {seen}"
for k in CHECKED:
    assert len(vals.get(k, [])) == 1, f"{k} occurs {len(vals.get(k, []))} times"
kv = {k: vals[k][0] for k in CHECKED}
assert kv["JobId"] == jid, "JobId " + kv["JobId"]
assert kv["TresPerNode"] == "gres/gpu:4", "TresPerNode " + kv["TresPerNode"]
assert kv["JobState"] == "PENDING" and kv["Reason"] in ("JobHeld", "JobHeldUser"), "not held"
assert kv["JobName"] == name and kv["Account"] == "m3246_g", "name or account"
assert kv["QOS"] in (qos, "gpu_" + qos) and kv["TimeLimit"] == tl and kv["NumNodes"] in ("1", "1-1"), "QOS/TL/nodes"
assert "ArrayJobId" not in vals and "ArrayTaskId" not in vals, "an array"
print("record parsed:", " ".join(f"{k}={kv[k]}" for k in CHECKED))' "$1" "$2" "$3" "$4" <<< "$sj" \
    || stop "job $1's parsed record is not the requested held one-node 4-GPU job"
}
NAMES=("$JN")
[[ ${NAMES[0]} =~ $NAME_RE ]] || stop "job name ${NAMES[0]} is not this package's"
vj=$(sbatch --parsable --hold "${SB[@]}" -q debug -t "$TL" -J "$JN" --chdir "$PW" -o "$PW/job-%j.out" \
     "$JOB" "$PW" "$M" "$W/$TSPEC") || stop "sbatch rebind"
if [[ ! $vj =~ ^[0-9]+$ ]]; then
  if [[ $vj =~ ^([0-9]+)\;([A-Za-z0-9_-]+)$ ]]; then
    cid=${BASH_REMATCH[1]}; cl=${BASH_REMATCH[2]}; NAMES=()
    echo "$vj" > "$PW/rebind.jobid-cluster"
    timeout 20 scancel -M "$cl" "$cid"; crc=$?
    cq=$(timeout 20 squeue -M "$cl" -h -j "$cid" -o '%T' 2>&1); cqrc=$?
    left=$(awk '!/^CLUSTER:/ && NF && $1 != "CANCELLED" && $1 != "COMPLETING"' <<< "$cq")
    if [ "$crc" = 0 ] && [ "$cqrc" = 0 ] && [ -z "$left" ]; then
      stop "sbatch rebind printed [$vj]: a cluster-routed job, cancelled (scancel -M $cl $cid; queue after [${cq//$'\n'/;}])"
    fi
    stop "sbatch rebind printed [$vj]: a cluster-routed job stays HELD; the cancel was not confirmed (scancel rc $crc, squeue rc $cqrc [${cq//$'\n'/;}]): cancel it by hand with scancel -M $cl $cid"
  fi
  stop "sbatch rebind printed [$vj], not a job id (the name-based cancel runs)"
fi
JOBS+=("$vj"); echo "$vj" > "$PW/rebind.jobid" || stop "rebind.jobid"
jobcheck "$vj" debug "$TL" "$JN"
sq2=$(squeue --me -a -h -o '%i %j') || stop "squeue (the re-check before release) failed"
others=$(awk -v j="$J" -v me="$vj" 'index($2, j) == 1 && $1 != me' <<< "$sq2") || stop "could not read the re-check"
[ -z "$others" ] || stop "another $J job is queued beside $vj: [${others//$'\n'/;}]"
scontrol release "$vj" || stop "release $vj"
sqs=$(squeue -j "$vj" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
publish "SUBMITTED rebind=$vj PW=$PW"
finish
