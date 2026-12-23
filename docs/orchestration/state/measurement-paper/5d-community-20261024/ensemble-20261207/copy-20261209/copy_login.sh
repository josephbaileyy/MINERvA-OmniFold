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
#   2. no Slurm input variable (SBATCH_*, SALLOC_*, SRUN_*, SLURM_JOB_ID, ...) is set in the login environment (the
#      siblings' gate; the PYTHON* variables are shown, and every python here runs -I); no enscopy_ job is queued; no
#      cov2d job is unended (squeue, sacct);
#   3. lfs quota: the pscratch headroom holds NEED_KIB;
#   4. PW is reserved by an exclusive mkdir;
#   5. the deploy: a fresh clone at M, clean, the bound blobs; the class row (copy_spec.py) reads;
#   6. sbatch --hold of a PRIVATE copy of the job script whose sha256 is the bound one, as ONE xfer-QOS job (no CPU or
#      GPU node-h is charged); a bare job id only; its ONE scontrol record parsed and checked (held, JobName, Account,
#      QOS, TimeLimit, one node, no array; Licenses shown), and only then released. Any STOP or signal before the
#      release cancels it: by its armed id, and by this PW's working directory for the armed name (never another
#      launch's job), then a second look after a pause; every Slurm client call runs under timeout -k 5; what is still
#      queued is reported. SUBMITTED goes straight to the connection, after the log tee has drained (verify-arrays').
# D01 (the director, 2026-12-13/14): a STOP after this login reserved PW renames that PW aside to
# <PW>.stopped-<UTC>-<pid>, if it is still the directory this login made (the same inode, not a link), so a retry is
# not blocked; nothing is deleted and the aside keeps the attempt's logs. Only when (i) the STOP came before sbatch
# ran, or (ii) sbatch ran and printed nothing AND the cancel came back clean (both looks read, no live job left on the
# second). Once sbatch printed anything, PW stays.
# Writes only under PW (and the rename of PW itself, D01). Not under set -u.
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
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; TRC=; ROUTED=
PWINO=; SBRAN=; CANCEL_CLEAN=   # D01: PW's inode once THIS login made it; sbatch was invoked; the cancel came back clean
NAME_RE='^enscopy_(list|copy|hpss)$'       # this package's job names, and only those
TO="timeout -k 5"                          # every Slurm client call: TERM at the limit, KILL 5 s later (read r1 B5)
PAUSE=5                                    # the cancel's second look, for a job the controller registers late (B3)
mine() {   # mine: this user's queue as 'id|name|state|workdir' rows that are THIS launch's (B2, B3)
  # an armed id, or an armed name whose working directory is this PW (sbatch --chdir "$PW"): never another launch's;
  # a name row must have exactly 4 fields (%Z prints a WorkDir verbatim, so a '|' in it cannot pose as this PW: r2)
  local q
  q=$($TO 20 squeue -u josephrb -h -o '%i|%j|%T|%Z') || return 1
  awk -F'|' -v ids=" ${JOBS[*]} " -v names=" ${NAMES[*]} " -v pw="$PW" \
    'index(ids, " " $1 " ") || (NF == 4 && index(names, " " $2 " ") && $4 == pw)' <<< "$q"
}
cancel_all() {   # idempotent; never stops on its own output (PIPE ignored); nothing once the receipt is delivered
  [ -n "$CANCELLED" ] || [ -n "$DONE" ] && return 0
  CANCELLED=1
  trap '' PIPE TERM INT HUP
  [ "${#JOBS[@]}" -gt 0 ] || [ "${#NAMES[@]}" -gt 0 ] || [ -n "$ROUTED" ] || return 0
  local rc=0 n rows= ids left= msg pass r2=-
  for n in "${NAMES[@]}"; do [[ $n =~ $NAME_RE ]] || rc=1; done
  if [ -n "$ROUTED" ]; then   # a cluster-routed id: cancelled on its own cluster (B4)
    $TO 20 scancel -M "${ROUTED#*;}" "${ROUTED%%;*}" || rc=1
  fi
  live() { awk -F'|' '$3 != "CANCELLED" && $3 != "COMPLETING" && $3 != "COMPLETED" {print $1}' <<< "$1"; }
  ids=$(printf '%s\n' "${JOBS[@]}")                                   # the armed ids are cancelled whatever squeue says
  if rows=$(mine); then ids=$(printf '%s\n' $ids $(live "$rows") | awk 'NF && !s[$1]++')
  else rc=1; rows="(squeue failed)"; fi
  # shellcheck disable=SC2086
  [ -z "$ids" ] || $TO 20 scancel $ids || rc=1
  if [ -n "$ids" ] || [ "${#NAMES[@]}" -gt 0 ]; then                # the second look (B3): a late or surviving job
    sleep "$PAUSE"
    if rows=$(mine); then
      left=$(live "$rows")
      # shellcheck disable=SC2086
      [ -z "$left" ] || { rc=1; $TO 20 scancel $left; r2=$?; }
    else rc=1; rows="(squeue failed)"; fi
  fi
  rows=${rows//$'\n'/;}; left=${left//$'\n'/ }; ids=${ids//$'\n'/ }
  # the report names every id acted on (armed or found: r2), and what the second look found and its re-cancel's rc
  if [ "$rc" -eq 0 ]; then msg="cancelled ids=[${JOBS[*]}] names=[${NAMES[*]}] routed=[$ROUTED] scancelled=[$ids] queue after=[$rows]"
  else msg="CANCEL FAILED ids=[${JOBS[*]}] names=[${NAMES[*]}] routed=[$ROUTED] scancelled=[$ids] second look=[$left] rescancel rc=$r2 queue after=[$rows]: check squeue by hand"; fi
  [ -n "$CLOG" ] && echo "$(date -u +%FT%TZ) $msg" >> "$CLOG"
  echo "$msg"
  [ "$rc" -eq 0 ] && CANCEL_CLEAN=1                  # D01: both looks read, and the second found no live job
}
setaside() {   # D01: rename the PW this login made aside (never delete, never another's) while no job id was printed
  [ -n "$PWINO" ] || return 0
  if [ -n "$SBRAN" ] && [ -z "$CANCEL_CLEAN" ]; then
    echo "PW NOT set aside: sbatch ran and printed nothing, and the cancel did not come back clean"; return 0
  fi
  local aside; aside="$PW.stopped-$(date -u +%Y%m%dT%H%M%SZ)-$$"
  if [ -d "$PW" ] && [ ! -L "$PW" ] && [ "$(ls -di -- "$PW" | awk 'NR == 1 {print $1}')" = "$PWINO" ] \
     && [ ! -e "$aside" ] && [ ! -L "$aside" ] && mv -n -- "$PW" "$aside" && [ ! -e "$PW" ] && [ -d "$aside" ]; then
    echo "PW set aside (no job id): $PW -> $aside"
  else
    echo "PW NOT set aside: $PW is not the directory this login made, or the rename failed"
  fi
}
stop() {
  trap '' PIPE; cancel_all
  setaside                                           # D01: acts only while PWINO is set (no sbatch output yet)
  echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2
}
trap 'stop "signal TERM"' TERM
trap 'stop "signal INT"' INT
trap 'stop "signal HUP"' HUP
trap 'trap "" PIPE; exec >> "${CLOG:-/dev/null}" 2>&1; echo "SIGPIPE: the console is gone; the rest is here"
      stop "SIGPIPE (the log tee or the connection is gone)"' PIPE
trap '[ -n "$DONE" ] || cancel_all' EXIT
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
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF|SLURM_CONF_SERVER|SLURM_HINT) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
# the query and cancel clients' own settings (a state filter could hide or skip a held job): removed, and shown (B1)
for v in $(compgen -e); do case "$v" in SQUEUE_*|SCANCEL_*|SACCT_*|SCONTROL_*|SLURM_TIME_FORMAT) echo "login env: $v unset (a Slurm client setting)"; unset "$v" ;; esac; done
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE; do
  [ -z "${!v+x}" ] || echo "env $v is set (ignored: every python here runs -I)"
done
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
sq=$($TO 20 squeue --me -h -o '%i %j %T %l %D') || stop "squeue failed"
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(printf '%s\n' "$sq" | awk -v j="${J}_" 'index($2, j) == 1 {n++} END {print n + 0}') || stop "awk on squeue"
[ "$nq" = "0" ] || stop "an ${J}_ job is queued or running"
sa=$($TO 60 sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || stop "sacct failed"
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
PWINO=$(ls -di -- "$PW" | awk 'NR == 1 {print $1}')    # D01: made by this login (a failed ls leaves it unset: kept)
mkdir "$PW/logs" "$PW/job" || stop "mkdir under $PW"
CLOG=$PW/logs/cancel.log
[[ $PW =~ ^/[A-Za-z0-9_./-]+$ ]] || stop "PW [$PW] is not a plain absolute path (it is the job's --chdir)"
exec 3>&1
exec > >(tee -a "$PW/logs/login.log"; echo "$?" > "$PW/logs/tee.rc") 2>&1
echo "host=$(hostname) start=$(date -u +%FT%TZ) M=$M class=$C mode=$MODE pid=$$"
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "wrapper porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"
cat > "$PW/bound.sha256" <<'SUMS'
b174e4a64e6f71f591c50d1aeaf079c2b0803b4a5fc937180e8d638af4c4071c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/ensemble_class_verify.py
d71b2f37912aae75d8ea2ca3020d45edd145d6bacdc9155ed98bdadbb33a6107  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/copy-specs.json
c3f74c3c4e96fcb743e855a00c4cae07906f0f766c4be1a6837e2bc6453b76f0  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/copy_spec.py
46fb775d99aaf819a1f6a2135a29b4091eaed585d18b10471bde327154351d90  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_copy.py
d5053cf6997501e32c27c33ab2afd16ee9023ec4af36d98c76f34f82a3545bd9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_copy_list.py
c4a84b2d8b4f33908274bdf76d1ee6eb48b7ad75043ed1b4896b50f714432c16  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_hpss.py
f7c4189f95f57d2cc952c4d66d8fabb2b567c99362083848d5a077d918e51e72  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/ensemble_hpss.sh
57bb56212fc032554e6445a86c3d86c02fb7a0957f837cd10f15b79b054bf3bc  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209/sbatch_ensemble_copy.sh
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
jobcheck() {   # verify-arrays' parsed jobcheck for this job: <job id> <time limit> <job name>
  local sj
  sj=$($TO 20 scontrol show job "$1") || stop "scontrol show $1"
  printf '%s\n' "$sj" | grep -oE "(JobId|JobName|JobState|Reason|TimeLimit|Partition|QOS|NumNodes|Account|Licenses)=[^ ]*" | tr '\n' ' '; echo
  # ONE record, parsed: whole-line free-text fields never enter the token parse (Slurm prints Comment= and
  # AdminComment= each on a line of its own; NERSC's xfer jobs carry an AdminComment JSON); a comment-type field in a
  # token line refuses; each checked key occurs exactly once and is compared by exact value, so no free text can supply a field
  "$PYL" -I -B -c 'import re, sys
jid, tl, name, pw = sys.argv[1:5]
WHOLE = {"Command", "SubmitLine", "WorkDir", "StdIn", "StdOut", "StdErr"}
FREE = {"Comment", "AdminComment", "SystemComment", "Extra", "Container", "ContainerID"}
KEY = re.compile(r"([A-Za-z][A-Za-z0-9_:/]*)=(.*)\Z", re.S)
CHECKED = ("JobId", "JobState", "Reason", "JobName", "Account", "QOS", "TimeLimit", "NumNodes")
seen, vals, whole = {}, {}, {}
text = [l.strip() for l in sys.stdin.read().strip().split("\n")]
assert all(text), "a blank line inside the record (Slurm separates records with one)"
assert text and re.match(r"JobId=" + re.escape(jid) + r"(\s|\Z)", text[0]), "the first line is not JobId=" + jid
assert sum(1 for l in text if l.startswith("JobId=")) == 1, "not exactly one record"
for line in text:
    s = line.strip()
    if not s:
        continue
    m = KEY.match(s)
    if m and m.group(1) in FREE:
        seen[m.group(1)] = seen.get(m.group(1), 0) + 1
        continue
    if m and m.group(1) in WHOLE:
        seen[m.group(1)] = seen.get(m.group(1), 0) + 1
        whole[m.group(1)] = m.group(2)
        assert m.group(1) == "SubmitLine" or not re.search(r"\s", m.group(2)), f"{m.group(1)} holds whitespace"
        continue
    for tok in s.split():
        m = KEY.match(tok)
        if not m:
            continue
        k, v = m.groups()
        assert k not in FREE and k not in WHOLE, f"field {k} inside a token line"
        vals.setdefault(k, []).append(v)
assert all(n == 1 for n in seen.values()), f"a whole-line field more than once: {seen}"
for k in CHECKED:
    assert len(vals.get(k, [])) == 1, f"{k} occurs {len(vals.get(k, []))} times"
kv = {k: vals[k][0] for k in CHECKED}
assert kv["JobId"] == jid, "JobId " + kv["JobId"]
assert kv["JobState"] == "PENDING" and kv["Reason"] in ("JobHeld", "JobHeldUser"), "not held"
assert kv["JobName"] == name and kv["Account"] == "m3246", "name or account"
assert kv["QOS"] == "xfer" and kv["TimeLimit"] == tl and kv["NumNodes"] in ("1", "1-1"), "QOS/TL/nodes"
assert "ArrayJobId" not in vals and "ArrayTaskId" not in vals, "an array"
assert whole.get("WorkDir") == pw, "WorkDir %r is not the PW" % whole.get("WorkDir")
assert len(vals.get("Licenses", [])) == 1, "Licenses occurs %d times" % len(vals.get("Licenses", []))
assert any(re.fullmatch(r"scratch:[1-9][0-9]*", x) for x in vals["Licenses"][0].lower().split(",")), \
    "Licenses %r holds no scratch:N" % vals["Licenses"][0]
print("record parsed:", " ".join(f"{k}={kv[k]}" for k in CHECKED), "WorkDir=" + pw, "Licenses=" + vals["Licenses"][0])' "$1" "$2" "$3" "$PW" <<< "$sj" \
    || stop "job $1's parsed record is not the requested held xfer job"
}
NAMES=("${J}_$MODE")
[[ ${NAMES[0]} =~ $NAME_RE ]] || stop "job name ${NAMES[0]} is not this package's"
publish() {   # verify-arrays' publish: drain the tee, write SUBMITTED straight to the connection (checked), DONE at once
  exec 1>&3 2>&3
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    [ -s "$PW/logs/tee.rc" ] && { TRC=$(cat "$PW/logs/tee.rc"); break; }; sleep 1
  done
  echo "end=$(date -u +%FT%TZ)" || stop "the connection is gone (end)"
  echo "RELAYED tee_rc=${TRC:-none}" || stop "the connection is gone (RELAYED)"
  echo "$1" || stop "the connection is gone (SUBMITTED not delivered)"
  DONE=1
  echo "$1" >> "$PW/logs/login.log" || echo "WARNING login.log append failed (this output is the receipt)"
}
SBRAN=1                                              # D01: sbatch may make a job and print nothing
out=$($TO 60 sbatch --parsable --hold -A m3246 -q xfer -C cron --licenses=SCRATCH --no-requeue -t "$tl" -J "${J}_$MODE" \
     --chdir "$PW" -o "$PW/logs/%x_%j.out" "$JOB" "${args[@]}"); src=$?
id=$out
[ -z "$out" ] || PWINO=                             # D01: sbatch printed something: a job may exist, PW stays
[[ $id =~ ^[0-9]+$ ]] && JOBS+=("$id")              # armed before sbatch's rc is read (B3)
[[ $id =~ ^[0-9]+\;[A-Za-z0-9_-]+$ ]] && ROUTED=$id # held on another cluster: cancelled there (B4)
[ "$src" = 0 ] || stop "sbatch rc $src, printed [$id]"
[ -z "$ROUTED" ] || stop "sbatch printed [$id]: a cluster-routed job (scancel -M on its cluster: see the cancel line; never released)"
[[ $id =~ ^[0-9]+$ ]] || stop "sbatch printed [$id], not a job id (this PW's jobs are cancelled by name)"
echo "$id" > "$PW/$MODE.jobid" || stop "$MODE.jobid"
jobcheck "$id" "$tl" "${J}_$MODE"
$TO 20 scontrol release "$id" || stop "release $id"
publish "SUBMITTED $MODE=$id"   # nothing is written to the tee after the release: a dead tee cannot cancel it (r2)
[ "$TRC" = 0 ] && exit 0
echo "AFTER SUBMITTED: the job stays queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
exit 4
