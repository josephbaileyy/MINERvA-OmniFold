#!/bin/bash
# The class verification's login script (verify-arrays-20261211), sent by connect_verify.sh as its verified snapshot:
#   bash -s <M'> verify <class> <PW name>     ONE job: verify_guard.py on a production PW of the §7 (A) arrays
# Built from arrays-a's login_arrays_a.sh: its cancel, stop, traps, publish, finish, jobcheck, iris and quota code is
# carried over, with the job set reduced to one debug-QOS job. In order, each refusing with STOP before any sbatch:
#   1. the arguments; ENS_DRY_RUN and Slurm input variables are not in the environment;
#   2. the PW: $P/ensemble-arraysa-<class>-<UTC>, a directory, not a symlink, production (no ENS-DEBUG-PW.json), whose
#      three jobs (three distinct ids from plain first/main/repeat.jobid) have all ENDED and are all accounted in
#      sacct (names, no pending range, main and repeat on the same tasks): a class is verified after its END;
#   3. no ensvrfy job is queued and no cov2d job is unended;
#   4. VDIR = PW/verify-<UTC>, made NEW (exclusive mkdir, 0700): the only place anything is written. On a PW an
#      earlier verification locked, the root alone is reopened for that mkdir and relocked at once;
#   5. a fresh clone at M' into VDIR/deploy/wrapper, clean, and the bound blobs (the BOUND block);
#   6. iris: this job's node-h within half the m3246_g balance (exact); pscratch headroom for the clone;
#   7. sbatch --hold of a PRIVATE copy of the bound job script: m3246_g, one GPU node, QOS debug, TL 00:30:00
#      (README, "Account"), read back (ONE record, name, account, QOS, time limit, one node, not an array,
#      gres/gpu:4, held), then released.
# SUBMITTED is published LAST (arrays-a's publish: the tee drained, then the line written straight to the connection,
# its status checked, DONE at once). Any way out before DONE cancels the job. Writes only under VDIR.
# SECOND-READER mode (§7 item 2 on a verified class; ibu-chi and LR, 2026-12-11; the director's plan rev 2):
#   bash -s <M'> second-reader <class> <PW name> <earlier VDIR name> <manifest sha256> <table file name> <table sha256>
# The same steps, with these changes:
# - before the mkdir (so a refusal leaves no new directory in the PW), the earlier VDIR's out/class-manifest.tsv must be
#   a plain single-link file with that sha256, and first/table/<table> a plain single-link file;
# - the job is named ensvrfy_sr;
# - the job runs verify_guard.py --mode second-reader with those inputs. The guard re-checks them after its lock and
#   census, hashing the table too.
# LL5D-RERUN mode (the LL5D rerun set's class verdict; the director's run option (a), 2026-12-11):
#   bash -s <M'> ll5d-rerun rerun <PW name> <plan sha256>
# The same steps, with these changes:
# - the PW is $P/ensemble-ll5d-rerun-<UTC> (ll5d-launch's set rerun); its jobs are ensll5d_rerun_first/main/repeat;
# - its preflight record is an ensemble-ll5d-run/1 PASS of set rerun whose plan sha256 is the GO's (the record has
#   no class field), with no 1000-task cap (run_ll5d_launch sets none);
# - the job is named ensvrfy_l5r and runs verify_guard.py --mode ll5d-rerun --expect-plan-sha256 <plan sha256>.
# LATREDUMP mode (the laterals class from §8 run 3's PW; the director's ruling, 2026-12-11):
#   bash -s <M'> latredump laterals ensemble-latredump-20261210b
# The same steps, with these changes:
# - the PW is exactly $P/ensemble-latredump-20261210b (run 3; ../lateral-redump-20261209/README.md, "Run 3 passed");
#   its jobs are enslat_dump/main/repeat from plain dump/main/repeat.jobid, which must hold run 3's ids 62963094,
#   62963095 and 62963096 in that order; each is exactly ONE bare, ended sacct row
#   (run 3 ran no arrays) and none of them cancelled, failed or timed out (COMPLETED only);
# - no arrays-a preflight record is read: the guard's hook pins run 3's records at the committed fetch's sha256;
# - the job is named ensvrfy_lat and runs verify_guard.py --mode latredump --class laterals; SUBMITTED reads
#   SUBMITTED latredump=<id> ….
# F0 mode (F0 rows 1-4, scoped; the director's launch ruling, 2026-12-19; DIR-RULING-F0-VERDICT-SCOPE-1219):
#   bash -s <M'> f0 f0 <PW name> <gate dir> <gate sha256>
# The same steps, with these changes:
# - the PW is $P/eav139-f0-submit-<UTC> (login_f0.sh step 4); its jobs are the plain single-link jobids.txt's
#   "<id> eav139_f0p_<name>" lines, each id once, each ONE bare sacct row with that name, ended (one not COMPLETED: a
#   named FINDING; by R-JOB a PASS receipt has none); no *.jobid or preflight is read (the GO's gate receipt binds it);
# - the gate dir is preverdict-run-<YYYYMMDD>[-<a-z>] and the gate sha256 64 hex (the guard's callee hashes the receipt);
# - the job is named ensvrfy_f0 and runs verify_guard.py --mode f0 --class f0 --gate-dir <gate dir>
#   --expect-gate-sha256 <gate sha256>; SUBMITTED reads SUBMITTED f0=<id> ….
# Not under set -u.
M=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}
J=ensvrfy
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
TL=00:30:00; THIS=0.5                       # one GPU node, 30 min (README, "Account")
NEED_KIB=4194304                            # 4 GiB: the clone and the reports
DEPLOY_INODE_CAP=4000                       # the sparse deploy's inodes (the director, 2026-12-24): 2768 at 45865fd4
                                            # plus room for growth; more is a STOP before any sbatch
JOBS=(); NAMES=(); CANCELLED=; DONE=; CLOG=; RELOCK=
NAME_RE='^ensvrfy_[a-z0-9_]{1,5}$'          # this package's job names, and only those (5: a39b2)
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
{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; } || { [ "$MODE" = second-reader ] && [ "$#" -eq 8 ]; } \
  || { [ "$MODE" = ll5d-rerun ] && [ "$#" -eq 5 ]; } || { [ "$MODE" = latredump ] && [ "$#" -eq 4 ]; } \
  || { [ "$MODE" = f0 ] && [ "$#" -eq 6 ]; } \
  || { echo "STOP usage: <M'> verify <class> <PW name> | <M'> second-reader <class> <PW name> <earlier VDIR> <manifest sha256> <table> <table sha256> | <M'> ll5d-rerun rerun <PW name> <plan sha256> | <M'> latredump laterals ensemble-latredump-20261210b | <M'> f0 f0 <PW name> <gate dir> <gate sha256>"; exit 2; }
if [ "$MODE" = second-reader ]; then
  [[ $MV =~ ^verify-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP the earlier VDIR name [$MV] is not verify-<UTC>"; exit 2; }
  [[ $MSHA =~ ^[0-9a-f]{64}$ && $TSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP a pinned sha256 is not 64 hex"; exit 2; }
  [[ $TN =~ ^[A-Za-z0-9_.-]+\.table\.npz$ ]] || { echo "STOP the table name [$TN] is not <name>.table.npz"; exit 2; }
fi
PSHA=
if [ "$MODE" = ll5d-rerun ]; then
  PSHA=$MV; MV=
  [[ $PSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the plan sha256 is not 64 hex"; exit 2; }
fi
GD=; GSHA=
if [ "$MODE" = f0 ]; then
  GD=$MV; GSHA=$MSHA; MV=; MSHA=
  [[ $GD =~ ^preverdict-run-[0-9]{8}(-[a-z])?$ ]] || { echo "STOP the gate dir [$GD] is not preverdict-run-<YYYYMMDD>[-<a-z>]"; exit 2; }
  [[ $GSHA =~ ^[0-9a-f]{64}$ ]] || { echo "STOP the gate sha256 is not 64 hex"; exit 2; }
fi
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M' is not 40 hex"; exit 2; }
[[ $CLS =~ ^[A-Za-z][A-Za-z0-9_]*$ ]] || { echo "STOP the class is not a plain name"; exit 2; }
if [ "$MODE" = ll5d-rerun ]; then
  [ "$CLS" = rerun ] || { echo "STOP ll5d-rerun verifies set rerun only, not [$CLS]"; exit 2; }
  [[ $PWN =~ ^ensemble-ll5d-rerun-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN is not an ensemble-ll5d-rerun-<UTC> PW"; exit 2; }
  TAG=l5r; JFIRST=ensll5d_rerun_first; JMAIN=ensll5d_rerun_main; JREP=ensll5d_rerun_repeat   # ll5d_login.sh's names
elif [ "$MODE" = f0 ]; then
  [ "$CLS" = f0 ] || { echo "STOP f0 verifies F0 rows 1-4 (class f0) only, not [$CLS]"; exit 2; }
  [[ $PWN =~ ^eav139-f0-submit-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN is not an eav139-f0-submit-<UTC> PW"; exit 2; }
  TAG=f0
elif [ "$MODE" = latredump ]; then
  [ "$CLS" = laterals ] || { echo "STOP latredump verifies class laterals only, not [$CLS]"; exit 2; }
  [ "$PWN" = ensemble-latredump-20261210b ] || { echo "STOP $PWN is not run 3's PW ensemble-latredump-20261210b"; exit 2; }
  TAG=lat; JFIRST=enslat_dump; JMAIN=enslat_main; JREP=enslat_repeat   # latredump_login.sh's names
else
  # the classes class_manifest_arrays_a.py accepts, bar cresp's; each roster-keyed 139 class is its own rollout step
  # (DIR-RULING-CLASS-ADMISSION-TO-EAV139-1220). setA139b2-b4 are listed before they have PWs: until then the PW gate STOPs them
  SUPPORTED=" universes seeds laterals139 periods139 periods139r seeds139 universes139 setA139 setA139b2 setA139b3 setA139b4 "
  [[ $SUPPORTED == *" $CLS "* ]] || { echo "STOP class $CLS has no class-manifest hook yet (supported:$SUPPORTED)"; exit 2; }
  [[ $PWN =~ ^ensemble-arraysa-$CLS-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN is not an ensemble-arraysa-$CLS-<UTC> PW"; exit 2; }
  TAG=${CLS:0:3}; TAG=${TAG,,}   # the arrays-a jobs use the same three-letter tag
  case "$CLS" in laterals139) TAG=l39 ;; periods139) TAG=p39 ;; periods139r) TAG=p39r ;; seeds139) TAG=s39 ;; universes139) TAG=u39 ;; setA139) TAG=a39 ;; setA139b2) TAG=a39b2 ;; setA139b3) TAG=a39b3 ;; setA139b4) TAG=a39b4 ;; esac   # except the 139 classes: run_arrays_a.job_names' job_tag
  JFIRST=ensarra_first_$TAG; JMAIN=ensarra_main_$TAG; JREP=ensarra_rep_$TAG
fi
[ -z "${ENS_DRY_RUN+x}" ] || { echo "STOP ENS_DRY_RUN is set in the login environment"; exit 2; }
bad=; for v in $(compgen -e); do case "$v" in SBATCH_*|SALLOC_*|SRUN_*|SLURM_JOB_ID|SLURM_JOBID|SLURM_CLUSTERS|SLURM_CONF|SLURM_CONF_SERVER) bad="$bad $v" ;; esac; done
[ -z "$bad" ] || { echo "STOP Slurm input variables in the login environment:$bad"; exit 2; }
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do
  [ -z "${!v+x}" ] || echo "login env: $v=[${!v}] (the job unsets it)"; done
PW=$P/$PWN
[ -d "$PW" ] && [ ! -L "$PW" ] || { echo "STOP $PW is not a directory"; exit 2; }
[ -e "$PW/ENS-DEBUG-PW.json" ] || [ -L "$PW/ENS-DEBUG-PW.json" ] && { echo "STOP $PW is a debug PW"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ) M'=$M mode=$MODE class=$CLS PW=$PW pid=$$"
ids=(); JF=(first main repeat)
[ "$MODE" = latredump ] && JF=(dump main repeat)    # latredump_login.sh writes dump/main/repeat.jobid
[ "$MODE" = f0 ] && JF=()                           # login_f0.sh writes jobids.txt instead (below)
for f in "${JF[@]}"; do                             # plain files only; three distinct ids
  [ -f "$PW/$f.jobid" ] && [ ! -L "$PW/$f.jobid" ] && [ "$(stat -c %h "$PW/$f.jobid")" = 1 ] \
    || { echo "STOP no plain single-link $f.jobid in $PW"; exit 2; }
  id=$(cat "$PW/$f.jobid") || { echo "STOP could not read $f.jobid"; exit 2; }
  [[ $id =~ ^[0-9]+$ ]] || { echo "STOP $f.jobid holds [$id]"; exit 2; }; ids+=("$id")
done
if [ "$MODE" = latredump ]; then                    # run 3's own jobs, in order (its committed fetch's sacct block)
  [ "${ids[*]}" = "62963094 62963095 62963096" ] || { echo "STOP dump/main/repeat.jobid hold [${ids[*]}], not run 3's 62963094 62963095 62963096"; exit 2; }
fi
if [ "$MODE" = f0 ]; then                           # login_f0.sh step 4: one "<id> <name>" line per sbatch
JL=$PW/jobids.txt
[ -f "$JL" ] && [ ! -L "$JL" ] && [ "$(stat -c %h "$JL")" = 1 ] || { echo "STOP no plain single-link jobids.txt in $PW"; exit 2; }
jl=$(cat "$JL") || { echo "STOP could not read jobids.txt"; exit 2; }
fids=$("$PYL" -I -B -c 'import re, sys
rows = [line.split(" ") for line in sys.stdin.read().splitlines()]
assert rows and all(len(r) == 2 and re.fullmatch(r"[0-9]+", r[0]) and re.fullmatch(r"eav139_f0p_[A-Za-z0-9_]+", r[1])
                    for r in rows), "jobids.txt is not <id> eav139_f0p_<name> lines"
assert len({r[0] for r in rows}) == len(rows), "a job id is listed twice"
print(",".join(r[0] for r in rows))' <<< "$jl") || { echo "STOP jobids.txt is not one <id> eav139_f0p_<name> line per job"; exit 2; }
st=$(sacct -n -P -X -j "$fids" -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
echo "PW jobs: [${st//$'\n'/;}]"
fok=$("$PYL" -I -B -c 'import re, sys
want = dict(line.split(" ") for line in sys.argv[1].splitlines())
END = re.compile(r"(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)\b")
rows = [line.split("|") for line in sys.stdin.read().splitlines() if line.strip()]
assert sorted(r[0] for r in rows) == sorted(want), f"sacct rows are not exactly one bare row per listed job"
for jid, name, state in rows:
    assert name == want[jid], f"job {jid} is named {name}, not {want[jid]}"
    assert END.match(state), f"job {jid} has not ended ({state})"
print(f"PW jobs ended: {len(rows)} eav139_f0p jobs, each one bare row; not COMPLETED: " + (" ".join(f"FINDING {j} {n} {s}" for j, n, s in sorted(rows) if s != "COMPLETED") or "none"))' "$jl" <<< "$st") \
  || { echo "STOP the PW's jobs are not all ended and accounted"; exit 2; }
echo "$fok"
elif [ "$MODE" = latredump ]; then                  # run 3: three bare jobs, no arrays, no arrays-a preflight
st=$(sacct -n -P -X -j "$(IFS=,; echo "${ids[*]}")" -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
echo "PW jobs: [${st//$'\n'/;}]"
"$PYL" -I -B -c 'import sys
want = dict(zip(sys.argv[1:4], sys.argv[4:7]))
assert len(want) == 3, "the three job ids are not distinct"
rows = [line.split("|") for line in sys.stdin.read().splitlines() if line.strip()]
assert sorted(r[0] for r in rows) == sorted(want), f"sacct rows {rows} are not exactly one bare row per job"
for jid, name, state in rows:
    assert name == want[jid], f"job {jid} is named {name}, not {want[jid]}"
    assert state == "COMPLETED", f"job {jid} is {state}, not COMPLETED"
print("PW jobs ended: dump, main and repeat COMPLETED")' \
  "${ids[@]}" "$JFIRST" "$JMAIN" "$JREP" <<< "$st" || { echo "STOP run 3's jobs are not exactly its three COMPLETED jobs"; exit 2; }
else
PF=$PW/preflight/preflight.json
[ -f "$PF" ] && [ ! -L "$PF" ] && [ ! -L "$PW/preflight" ] || { echo "STOP no plain preflight/preflight.json in $PW"; exit 2; }
nt=$("$PYL" -I -B -c 'import json, sys
d = json.load(open(sys.argv[1]))
ps = d["plan_summary"]
n, m, k = ps["n_tasks"], ps["n_members"], ps["members_per_task"]
mode, cls, psha = sys.argv[2:5]
assert d.get("pass") == "preflight" and d.get("pass_all") is True
if mode == "ll5d-rerun":                     # run_ll5d_launch.base_record: schema, set and plan, no class field
    assert d.get("schema") == "ensemble-ll5d-run/1"
    assert d.get("set") == "rerun" and isinstance(d.get("plan"), dict) and d["plan"].get("sha256") == psha
else:                                        # arrays-a caps its arrays at 1000; run_ll5d_launch sets no cap (ll5d read 1)
    assert d.get("class") == cls and n <= 1000
assert all(isinstance(x, int) and not isinstance(x, bool) and x >= 1 for x in (n, m, k))
assert n == -(-m // k), f"n_tasks {n} is not ceil({m} / {k})"
print(n)' "$PF" "$MODE" "$CLS" "$PSHA") || { echo "STOP the PW's preflight record is not a PASS of $CLS (plan $PSHA) with a consistent plan_summary.n_tasks"; exit 2; }
echo "PW preflight: PASS, n_tasks=$nt"
st=$(sacct -n -P -X -j "$(IFS=,; echo "${ids[*]}")" -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
echo "PW jobs: [${st//$'\n'/;}]"
# Every row belongs to one of the three ids and has its job's name; no row is a pending range ("_[...]") or unended;
# first is exactly ONE bare row; main and repeat each show exactly ONE row per task 0..n_tasks-1 (the preflight's).
"$PYL" -I -B -c 'import re, sys
first, main, rep, nt, jf, jm, jr = sys.argv[1:8]
want = {first: jf, main: jm, rep: jr}
END = re.compile(r"(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)\b")
assert len(want) == 3, "the three job ids are not distinct"
seen, tasks = {k: 0 for k in want}, {main: [], rep: []}
for line in sys.stdin.read().splitlines():
    if not line.strip():
        continue
    jid, name, state = line.split("|")
    m = re.fullmatch(r"(\d+)(?:_(\d+))?", jid)
    assert m and m.group(1) in want, f"row {line!r} is not one of the PW jobs, or is a pending range"
    assert name == want[m.group(1)], f"row {line!r}: the name is not {want[m.group(1)]}"
    assert END.match(state), f"row {line!r} has not ended"
    seen[m.group(1)] += 1
    if m.group(1) in tasks:
        assert m.group(2) is not None, f"row {line!r}: an array job without a task index"
        tasks[m.group(1)].append(int(m.group(2)))
    else:
        assert m.group(2) is None, f"row {line!r}: the first job is not a bare job"
assert all(seen.values()), f"no sacct rows for {[k for k, v in seen.items() if not v]}"
assert seen[first] == 1, f"first shows {seen[first]} rows, not one"
for j in (main, rep):
    assert sorted(tasks[j]) == list(range(int(nt))), f"job {j} shows tasks {sorted(tasks[j])}, not exactly 0..{int(nt) - 1}"
print(f"PW jobs ended: first 1, main {len(tasks[main])} tasks, repeat {len(tasks[rep])} tasks")' \
  "${ids[0]}" "${ids[1]}" "${ids[2]}" "$nt" "$JFIRST" "$JMAIN" "$JREP" <<< "$st" || { echo "STOP the PW's jobs are not all ended and accounted"; exit 2; }
fi
sq=$(squeue --me -h -o '%i %j %T %l %D') || { echo "STOP squeue failed"; exit 2; }
echo "squeue: [$(printf '%s' "$sq" | tr '\n' ';')]"
nq=$(awk -v j="$J" 'index($2, j) == 1 {n++} END {print n + 0}' <<< "$sq") || { echo "STOP could not count the queued jobs"; exit 2; }
[ "$nq" = 0 ] || { echo "STOP an $J job is queued or running"; exit 2; }
sa=$(sacct -X -n -P -S now-14days -u josephrb -o JobID,JobName,State) || { echo "STOP sacct failed"; exit 2; }
cv=$(awk -F'|' '$2 ~ /^cov2d/ && $3 !~ /^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)/' <<< "$sa") \
  || { echo "STOP could not read sacct's rows"; exit 2; }
[ -z "$cv" ] || { echo "STOP a cov2d job is unended: $cv"; exit 2; }
SRARGS=(); JN=${J}_$TAG
if [ "$MODE" = second-reader ]; then        # before the mkdir: a refusal here leaves no new directory in the PW
  for f in "$PW/$MV" "$PW/$MV/out" "$PW/first" "$PW/first/table"; do
    [ -d "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a plain directory"; exit 2; }
  done
  MANP=$PW/$MV/out/class-manifest.tsv; TABP=$PW/first/table/$TN
  for f in "$MANP" "$TABP"; do
    [ -f "$f" ] && [ ! -L "$f" ] && [ "$(stat -c %h -- "$f")" = 1 ] || { echo "STOP $f is not a plain single-link file"; exit 2; }
  done
  got=$(sha256sum < "$MANP") && got=${got%% *} || { echo "STOP could not hash $MANP"; exit 2; }
  [ "$got" = "$MSHA" ] || { echo "STOP $MANP has sha256 $got, not the GO's $MSHA"; exit 2; }
  echo "second-reader inputs: manifest $MANP sha256 $got (the GO's); table $TABP present (the job's guard hashes it)"
  SRARGS=(second-reader "$MV" "$MSHA" "$TN" "$TSHA"); JN=${J}_sr
elif [ "$MODE" = ll5d-rerun ]; then
  SRARGS=(ll5d-rerun "$PSHA"); JN=${J}_l5r
elif [ "$MODE" = latredump ]; then
  SRARGS=(latredump); JN=${J}_lat
elif [ "$MODE" = f0 ]; then
  SRARGS=(f0 "$GD" "$GSHA"); JN=${J}_f0
fi
TS=$(date -u +%Y%m%dT%H%M%SZ)
VDIR=$PW/verify-$TS
# A PW that an earlier verification locked (verify_guard.py's write lock: no write bits) gets its ROOT reopened for
# this one mkdir only, then relocked at once; nothing below the root is touched (the director's ruling, 2026-12-11).
wb=$(wbits "$PW") || { echo "STOP could not read the PW root's mode"; exit 2; }
if [ "$wb" = 0 ]; then                      # locked by an earlier verification: no write bit at all
  RELOCK=1                                  # armed BEFORE the reopen: stop, the signal traps and EXIT all relock
  chmod u+w "$PW" || stop "could not reopen the locked PW root for the mkdir"
fi
mkdir -m 0700 "$VDIR"; mrc=$?
if [ -n "$RELOCK" ]; then
  relock_pending
  [ -z "$RELOCK" ] || stop "could not relock the PW root"
  echo "PW root was reopened for the mkdir and is relocked"
fi
[ "$mrc" = 0 ] || stop "could not make $VDIR (exists?)"
mkdir "$VDIR/deploy" "$VDIR/job" || stop "mkdir under $VDIR"
CLOG=$VDIR/cancel.txt
exec 3>&1
exec > >(tee -a "$VDIR/login.log"; echo "$?" > "$VDIR/tee.rc") 2>&1
TRC=
publish() {   # arrays-a's publish: drain the tee, write SUBMITTED straight to the connection (checked), DONE at once
  exec 1>&3 2>&3
  local i
  for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
    [ -s "$VDIR/tee.rc" ] && { TRC=$(cat "$VDIR/tee.rc"); break; }; sleep 1
  done
  echo "RELAYED tee_rc=${TRC:-none}" || stop "the connection is gone (RELAYED)"
  echo "$1" || stop "the connection is gone (SUBMITTED not delivered)"
  DONE=1
  echo "$1" >> "$VDIR/login.log" || echo "WARNING login.log append failed (this output is the receipt)"
}
finish() {
  [ "$TRC" = 0 ] && exit 0
  echo "AFTER SUBMITTED: the job stays queued; the login.log tee ended [${TRC:-none}], so login.log may be short"
  exit 4
}
echo "VDIR=$VDIR"
W=$VDIR/deploy/wrapper
for v in $(compgen -e); do case "$v" in GIT_*) echo "login env: $v unset before the clone"; unset "$v" ;; esac; done
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null    # no system or user config reaches the clone (read 2)
# SPARSE DEPLOY (DIR-OK-SPARSE-DEPLOY-DESIGN-1220): a cone-mode sparse checkout of the dirs in deploy-cone.txt (bound;
# the CONE block below is its bytes, written by fill_verify_pins.py), no sparse index, set BEFORE the checkout; git
# 2.36 or later (per-worktree sparse settings), else STOP. The clone's sparse-checkout list must be the cone exactly.
gv=$(git --version) || stop "git --version"
echo "git: $gv"
[[ $gv =~ ^git\ version\ ([0-9]+)\.([0-9]+) ]] \
  && { [ "${BASH_REMATCH[1]}" -gt 2 ] || { [ "${BASH_REMATCH[1]}" -eq 2 ] && [ "${BASH_REMATCH[2]}" -ge 36 ]; }; } \
  || stop "git [$gv] is not 2.36 or later (the sparse deploy needs it)"
# --- CONE (written by fill_verify_pins.py from deploy-cone.txt at this commit; its --check fails on any drift)
cat > "$VDIR/cone.txt" <<'CONE'
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/tables/rosters
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-class-verify-20261219
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-class-verify-20261211
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/second-reader-20261211
docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/parts
docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207
nd-unfolding/ensemble
nd-unfolding/pv-ladder/readouts
CONE
# --- end CONE
[ -s "$VDIR/cone.txt" ] || stop "the CONE block is empty (fill_verify_pins.py was not run)"
git -c core.hooksPath=/dev/null clone --quiet --no-checkout "$URL" "$W" \
  && git -C "$W" -c core.hooksPath=/dev/null sparse-checkout set --cone --no-sparse-index --stdin < "$VDIR/cone.txt" \
  && git -C "$W" -c core.hooksPath=/dev/null checkout --quiet --detach "$M" || stop clone
# ONE CONFIG FILE (L39's job 63674962, 2026-12-22). `sparse-checkout set` turns on extensions.worktreeConfig and keeps
# its three settings in .git/config.worktree; verify_guard.py refuses a clone with either. This clone has one worktree,
# so the settings move to .git/config and the second file goes. Every check below runs on the clone as rewritten.
CF=$W/.git/config; CW=$W/.git/config.worktree
echo "config.worktree=[$(git config --file "$CW" --list | tr '\n' ' ')]"
for k in core.sparseCheckout core.sparseCheckoutCone index.sparse; do
  cv=$(git config --file "$CW" --get "$k") || stop "the sparse checkout set no $k"
  git config --file "$CF" "$k" "$cv" || stop "could not write $k to the clone's config"
done
git config --file "$CF" --unset extensions.worktreeConfig || stop "could not unset extensions.worktreeConfig"
rm -- "$CW" || stop "could not remove $CW"
st=$(git -C "$W" status --porcelain) || stop "git status"; h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"
echo "clone porcelain=[$st] head=$h"
[ -z "$st" ] && [ "$h" = "$M" ] || stop "the clone is not clean at M'"
sl=$(git -C "$W" sparse-checkout list) || stop "git sparse-checkout list"
xs=$(git -C "$W" config --get index.sparse) || stop "the clone has no index.sparse setting"
echo "clone cone=[$(tr '\n' ' ' <<< "$sl")] index.sparse=$xs"
[ "$sl" = "$(cat "$VDIR/cone.txt")" ] && [ "$xs" = false ] || stop "the clone is not the bound cone, or its index is sparse"
# what verify_guard.py's git_setup refuses, checked here before any sbatch (the director, 2026-12-22)
nw=$(grep -ci worktree "$CF"); [ "$nw" = 0 ] || stop "the clone's .git/config names a worktree on [$nw] lines"
for k in config.worktree commondir; do
  [ ! -e "$W/.git/$k" ] && [ ! -L "$W/.git/$k" ] || stop "the clone's .git has $k"
done
# --- BOUND (written by fill_verify_pins.py from the files at this commit; its --check fails on any drift)
cat > "$VDIR/bound.sha256" <<'SUMS'
54786f51e6b2d1991a67120652f962b14d3db79169f000fce72e168a8ab89d05  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/arrays-a-20261210/class_manifest_arrays_a.py
a3a8e0601d7f9908917ae26842d7acf6474cbb82b885bd9c64a82f079ba1546e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/class_verify_f0.py
ea53545c5de5fa07acb36000b9c2dea57a6a6da5710aa6a7dc0c87a9a13dec8e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/class_verify_roster139.py
b174e4a64e6f71f591c50d1aeaf079c2b0803b4a5fc937180e8d638af4c4071c  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/ensemble_class_verify.py
e4b182f15028158314af6e3407f78fc1f227509e3ae6cd685c3f2404f35ba40f  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-class-verify-20261219/verify_f0_class.py
f3cf80f2d8646c9545a6c70334a7732ce6018039af090c14892444db0ba4f053  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/ll5d-class-verify-20261211/verify_ll5d_class.py
5a9efc43eb9f44ddb1f5dc2a1eab57580ca584de37ceafde3c7f7cee3e286c9d  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/second-reader-20261211/second_reader.py
d788fcca3a72c315bbe1fca18733c105dbad88b0fb6db9acfe3f8b4ac971daab  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/class_manifest_latredump.py
b8fa39aca0be34f17b0fcba822f9df3a75037d9ee77a083018a81da773a483e9  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/deploy-cone.txt
d18b5bb01738fdb808e13b3dd9afd239d23acc2c8e9e09fc9c7c9186a83da003  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/deploy-needs.txt
fa82ebdcc0a16ee88c4739a20ca0040328e4abe47d35bee2046a4f34dd7878e0  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/parts/periods139.json
a7dc677c5ce5ff8fafe535685eeaac4742ccb7d30a274293c59407f793a14c0e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/parts/periods139r.json
e10f2f795a5ed1c0a66b4160c30ed5f1542d03486bfbecc4ab020543299dde1e  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/sbatch_verify.sh
8c322fc404ebf20d0a09a3ab3d70ca9fbce7b243a58ebd053800a237260df56d  docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/verify_guard.py
c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b  docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv
6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70  nd-unfolding/ensemble/ensemble_common.py
b67907615fe2e903e60ae6caa1c141fa007676c0a1b3ae9f42490d331bfdda89  nd-unfolding/pv-ladder/readouts/h2_definition.json
SUMS
# --- end BOUND
[ "$?" = 0 ] && [ -s "$VDIR/bound.sha256" ] || stop "the BOUND block is empty (fill_verify_pins.py was not run)"
# every path the verification reads is in the copy (the director, 2026-12-24): deploy-needs.txt is derived by
# sparse-deploy-20261220/make_deploy_needs.py and bound above: the bound check after this one hashes it
[ -s "$W/$HERE/deploy-needs.txt" ] || stop "the copy lacks $HERE/deploy-needs.txt"
miss=$(while IFS= read -r p; do
  case "$p" in */) [ -d "$W/$p" ] ;; *) [ -f "$W/$p" ] && [ ! -L "$W/$p" ] ;; esac || echo "$p"
done < "$W/$HERE/deploy-needs.txt") || stop "could not read the clone's deploy-needs.txt"
[ -z "$miss" ] || stop "the copy lacks $(wc -l <<< "$miss") of the paths the verification reads: $(tr '\n' ' ' <<< "$miss")"
if [ "$MODE" = f0 ]; then                    # named by the GO alone, so the list cannot hold it
  gr=${HERE%/*}/f0-20261213/gates/$GD/out.txt
  [ -f "$W/$gr" ] && [ ! -L "$W/$gr" ] || stop "the copy lacks the GO's gate receipt $gr"
fi
echo "deploy needs: $(wc -l < "$W/$HERE/deploy-needs.txt") paths, all in the copy"
(cd "$W" && sha256sum -c "$VDIR/bound.sha256") || stop "bound blobs differ"
case "$CLS" in periods139|periods139r)   # verified as ONE part of the class, never whole (PERIODS-PARTS-1222)
  pf=$HERE/parts/$CLS.json
  grep -qxE "[0-9a-f]{64}  $pf" "$VDIR/bound.sha256" || stop "$CLS is verified only with its bound part file $pf"
  grep -qxF "  \"pw\": \"$PWN\"," "$W/$pf" || stop "$pf is not the part file of $PWN" ;;
esac
cmp -s "$VDIR/cone.txt" "$W/$HERE/deploy-cone.txt" || stop "the CONE block is not the clone's deploy-cone.txt"
ni=$(set -o pipefail; find "$VDIR/deploy" -xdev | wc -l) || stop "count the deploy's inodes"
echo "deploy_inodes=$ni cap=$DEPLOY_INODE_CAP"
[ "$ni" -le "$DEPLOY_INODE_CAP" ] || stop "the deploy holds $ni inodes, over the cap $DEPLOY_INODE_CAP"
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
JOB=$VDIR/job/sbatch_verify.sh
cp "$W/$HERE/sbatch_verify.sh" "$JOB" && chmod 0500 "$JOB" || stop "copy the job script"
want=$(awk -v f="$HERE/sbatch_verify.sh" '$2 == f {print $1}' "$VDIR/bound.sha256")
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
# the job's WorkDir is set explicitly (read 8), never the login's current directory: a plain path without whitespace
[[ $VDIR =~ ^/[A-Za-z0-9_./-]+$ ]] || stop "VDIR [$VDIR] is not a plain absolute path"
vj=$(sbatch --parsable --hold "${SB[@]}" -q debug -t "$TL" -J "$JN" --chdir "$VDIR" -o "$VDIR/job-%j.out" \
     "$JOB" "$PW" "$M" "$CLS" "$VDIR" "${SRARGS[@]}") || stop "sbatch verify"
if [[ ! $vj =~ ^[0-9]+$ ]]; then
  if [[ $vj =~ ^[0-9]+\;[A-Za-z0-9_-]+$ ]]; then
    NAMES=(); stop "sbatch verify printed [$vj]: a cluster-routed job stays HELD (never released); cancel it by hand with scancel -M <cluster> <id>"
  fi
  stop "sbatch verify printed [$vj], not a job id (the name-based cancel runs)"
fi
JOBS+=("$vj"); echo "$vj" > "$VDIR/verify.jobid" || stop "verify.jobid"
jobcheck "$vj" debug "$TL" "$JN"
scontrol release "$vj" || stop "release $vj"
sqs=$(squeue -j "$vj" --start -o '%i %T %r %S' 2>&1); sqrc=$?
echo "squeue-start rc=$sqrc: [$(printf '%s' "$sqs" | tr '\n' ';')]"
echo "end=$(date -u +%FT%TZ)"
if [ "$MODE" = second-reader ]; then publish "SUBMITTED second-reader=$vj PW=$PW VDIR=$VDIR"
elif [ "$MODE" = ll5d-rerun ]; then publish "SUBMITTED ll5d-rerun=$vj PW=$PW VDIR=$VDIR"
elif [ "$MODE" = latredump ]; then publish "SUBMITTED latredump=$vj PW=$PW VDIR=$VDIR"
elif [ "$MODE" = f0 ]; then publish "SUBMITTED f0=$vj PW=$PW VDIR=$VDIR"
else publish "SUBMITTED verify=$vj PW=$PW VDIR=$VDIR"; fi
finish
