#!/bin/bash
# The pscratch removal (README.md in this directory). IRREVERSIBLE on scratch; the CFS copies are only read.
# Two connects per run, each on its own cov2d ack and director GO:
#   submit       the fence; the canonical-path check; sbatch --test-only; a new namespace on pscratch holding the job,
#                its config, the removal list, the manifest's summary.json and the job script, each checked by sha256
#                on the remote; one xfer-QOS job, ibucovf_remove (free per NERSC; logged in IBUCOVF_LOG)
#   fetch JOBID  the job's sacct row (COMPLETED 0:0, QOS xfer, account m3246) and its stdout/stderr (no symlinks); its
#                RESULT line; a tar of its out/ (no symlinks); the local re-check (ibucovf_remove_check.py) of this run
#                and of every earlier run named in IBUCOVF_REMOVE_PRIOR
# On NERSC the driver writes only inside the run's namespace; the job removes only listed scratch entries.
# usage: ibucovf_remove.sh submit OUT_DIR M [--check-only]
#        ibucovf_remove.sh fetch JOBID OUT_DIR M [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir); M is the bound commit (the local checkout's HEAD, on origin).
# env: IBUCOVF_LOG (the IBUCOV-F submission log, required); IBUCOVF_REMOVE_RUN (1, 2, ...: the run number, required;
#      each run has its own namespace); IBUCOVF_REMOVE_PRIOR (fetch only: the extracted out/ of each earlier run, in
#      order, space-separated; empty for run 1).
# Exit codes: 0 OK (fetch: every item COMPLETE over the runs); 2 usage; 3 a local gate; 4 the cert; 5 the fence;
#             6 a connect; 7 a remote or local check; 8 fetch: every check agrees and some item is not COMPLETE.
umask 077
set -C
MODE=${1:-}
case "$MODE" in
submit) [ "$#" -ge 3 ] && [ "$#" -le 4 ] || { echo "REFUSED: usage: submit OUT_DIR M [--check-only]"; exit 2; }
        JID=; OUT=$2; M=$3; FLAG=${4:-} ;;
fetch)  [ "$#" -ge 4 ] && [ "$#" -le 5 ] || { echo "REFUSED: usage: fetch JOBID OUT_DIR M [--check-only]"; exit 2; }
        JID=$2; OUT=$3; M=$4; FLAG=${5:-}
        [[ "$JID" =~ ^[0-9]+$ ]] || { echo "REFUSED: job id '$JID'"; exit 2; } ;;
*) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;;
esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: OUT_DIR and a 40-hex M"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac
RUN=${IBUCOVF_REMOVE_RUN:-}
[[ "$RUN" =~ ^[1-9][0-9]?$ ]] || { echo "REFUSED: IBUCOVF_REMOVE_RUN must be 1..99"; exit 2; }

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
JOB=$D/ibucovf_remove_job.py; CHECK=$D/ibucovf_remove_check.py; CONFIG=$D/removal-config.json
LISTGZ=$D/removal-list.tsv.gz
SUMMARY=$D/../pscratch-manifest/receipts/fetch-20261130T200328Z/out/summary.json
DECIDE=$D/../ibucov_f_decide.py; JOBS=$D/../ibucov_f_jobs.py
JOB_SHA=679b367ddfa814b0bde3006fa5f87e46045fd79d9d2d93f0da18910bc0792245
CHECK_SHA=3be46c431cec2398f05b99039f2b2f217ab8302e1809851244a86b12352d8e88
CONFIG_SHA=8a46f33ebe16c57444472615acd15016b3ad93496a61e1f21a0084ca0d9b56f7
LISTGZ_SHA=47b397e302a5e41d680e5d86dfc6c6a0b5eb8ae6caf1915695400eb5af3de90b
SUMMARY_SHA=3eb12432ed5f95c819a8be19cca6a10566a655a2f6c7c46a2660ca9cb7ff5aec
DECIDE_SHA=b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34
JOBS_SHA=0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
NS=/pscratch/sd/j/josephrb/ibucovf-removal-r$RUN
NAME=ibucovf_remove
LIMIT=24:00:00
LIMIT_S=86400
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)   # no login PATH or function survives
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

LOCKED=; SBATCHED=
# a refusal before sbatch releases the submit lock; after sbatch was attempted the lock stays (the job may exist)
refuse() { echo "REFUSED: $2"; [ -n "$LOCKED" ] && [ -z "$SBATCHED" ] && rmdir "$LOCK"; exit "$1"; }
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }

# --- local gates
pin "$JOB" "$JOB_SHA"; pin "$CHECK" "$CHECK_SHA"; pin "$CONFIG" "$CONFIG_SHA"; pin "$LISTGZ" "$LISTGZ_SHA"
pin "$SUMMARY" "$SUMMARY_SHA"; pin "$DECIDE" "$DECIDE_SHA"; pin "$JOBS" "$JOBS_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
LOG=${IBUCOVF_LOG:?IBUCOVF_LOG (the submission log) is required}
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
# the config pins the uncompressed list and the manifest's summary.json: both must agree before any connect
python3 -I -B -c '
import gzip, hashlib, json, sys
c = json.load(open(sys.argv[1]))
raw = gzip.decompress(open(sys.argv[2], "rb").read())
ok = (hashlib.sha256(raw).hexdigest() == c["list_sha256"]
      and hashlib.sha256(open(sys.argv[2], "rb").read()).hexdigest() == c["list_gz_sha256"]
      and hashlib.sha256(open(sys.argv[3], "rb").read()).hexdigest() == c["summary_sha256"])
sys.exit(0 if ok else 1)' "$CONFIG" "$LISTGZ" "$SUMMARY" || refuse 3 "the config's list or summary digests do not match"
echo "local gates passed: job $JOB_SHA, check $CHECK_SHA, config $CONFIG_SHA, list.gz $LISTGZ_SHA, summary $SUMMARY_SHA, run $RUN, M $M"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
NEED=1800; [ "$MODE" = submit ] && NEED=7200
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ echo "job $JOB_SHA"; echo "check $CHECK_SHA"; echo "config $CONFIG_SHA"; echo "list.gz $LISTGZ_SHA";
  echo "summary $SUMMARY_SHA"; echo "decide $DECIDE_SHA"; echo "jobs $JOBS_SHA"; echo "run $RUN"; echo "M $M";
  echo "wrapper ${W%% *}"; } > "$OUT/code.txt" || refuse 3 "code.txt"
LIST_SHA=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["list_sha256"])' "$CONFIG") \
    || refuse 3 "the list digest"
python3 -I -B -c 'import gzip, sys; sys.stdout.buffer.write(gzip.decompress(open(sys.argv[1], "rb").read()))' \
    "$LISTGZ" > "$OUT/removal-list.tsv" || refuse 3 "the uncompressed list"
pin "$OUT/removal-list.tsv" "$LIST_SHA"

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  # one submit at a time, from the fence's squeue snapshot to the logged job id: an atomic mkdir beside the log
  LOCK=$(dirname "$LOG")/ibucovf-remove-submit.lock
  mkdir "$LOCK" 2>/dev/null || refuse 3 "another removal submit holds $LOCK (if none is running, check squeue and sacct, then rmdir it)"
  LOCKED=1
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  "${SSH[@]}" "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue.txt" \
      2> "$OUT/squeue.err" || refuse 6 "squeue failed; see squeue.err"
  python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" > "$OUT/fence.txt" \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  # one removal at a time: a queued or running ibucovf_remove, even a logged one, refuses (the fence allows logged ids)
  live=$(grep -c "|$NAME|" "$OUT/squeue.txt")
  [ "$live" = 0 ] || refuse 5 "an $NAME job is already queued or running: $(grep "|$NAME|" "$OUT/squeue.txt" | head -3)"
  echo "fence clear at $(date -u +%T)Z"
  cat > "$OUT/$NAME.sbatch" <<EOF || refuse 3 "the job script"
#!/bin/bash
#SBATCH -J $NAME
#SBATCH -A m3246
#SBATCH -q xfer
#SBATCH -C cron
#SBATCH -t $LIMIT
#SBATCH --mem=4G
#SBATCH --licenses=scratch,cfs
#SBATCH --no-requeue
#SBATCH --export=NONE
#SBATCH -o $NS/job-%j.out
#SBATCH -e $NS/job-%j.err
set -u
export PATH=/usr/bin:/bin
test -d $NS && test ! -L $NS || exit 3
cd $NS || exit 3
printf '%s  %s\n%s  %s\n%s  %s\n%s  %s\n' $JOB_SHA ibucovf_remove_job.py $CONFIG_SHA removal-config.json $LIST_SHA removal-list.tsv $SUMMARY_SHA summary.json | sha256sum -c --strict --quiet || exit 3
/usr/bin/python3 -V
env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B $NS/ibucovf_remove_job.py $NS/removal-config.json $NS/removal-list.tsv $NS/summary.json $NS/out
rc=\$?
echo "JOB-RC \$rc"
# 0 (every item COMPLETE) and 8 (some item INCOMPLETE or STOPPED, its log complete) both end the job COMPLETED 0:0,
# so the fetch saves the log either way; any other code fails the job
[ "\$rc" = 0 ] || [ "\$rc" = 8 ]
EOF
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"
  SB_SHA=${SB_SHA%% *}
  # every item's scratch and CFS directory, and the namespace's parent, must be canonical before anything is written
  # each path is checked against a plain character set, since the remote loop splits on spaces
  PATHS=$(python3 -I -B -c '
import json, re, sys
c = json.load(open(sys.argv[1]))
ps = ["/pscratch/sd/j/josephrb"]
for it in c["items"]:
    ps += [it["src_dir"], it["cfs_dir"]]
if not all(re.fullmatch(r"/[A-Za-z0-9._/-]+", p) for p in ps):
    sys.exit(1)
print(" ".join(ps))' "$CONFIG") || refuse 3 "the path list (a configured path outside [A-Za-z0-9._/-])"
  "${SSH[@]}" "$HOST" "${RB[*]} \"for p in $PATHS; do test \\\$(realpath -e \\\$p) = \\\$p || { echo NOT-CANONICAL \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "a configured path is missing or not canonical; see canonical.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test ! -e $NS; mkdir -m 700 $NS $NS/out; test ! -L $NS; cat > $NS/ibucovf_remove_job.py\"" \
      < "$JOB" > "$OUT/put-job.txt" 2>&1 || refuse 6 "writing the job failed; see put-job.txt"
  for f in removal-config.json removal-list.tsv summary.json "$NAME.sbatch"; do
    case "$f" in removal-config.json) src=$CONFIG ;; removal-list.tsv) src=$OUT/removal-list.tsv ;;
                 summary.json) src=$SUMMARY ;; *) src=$OUT/$NAME.sbatch ;; esac
    "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test -d $NS && test ! -L $NS; cat > $NS/$f\"" < "$src" \
        > "$OUT/put-$f.txt" 2>&1 || refuse 6 "writing $f failed; see put-$f.txt"
  done
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; cd $NS; for f in ibucovf_remove_job.py removal-config.json removal-list.tsv summary.json $NAME.sbatch; do test -f \\\$f && test ! -L \\\$f; done; sha256sum ibucovf_remove_job.py removal-config.json removal-list.tsv summary.json $NAME.sbatch\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  want=$(printf '%s  %s\n%s  %s\n%s  %s\n%s  %s\n%s  %s' "$JOB_SHA" ibucovf_remove_job.py "$CONFIG_SHA" \
      removal-config.json "$LIST_SHA" removal-list.tsv "$SUMMARY_SHA" summary.json "$SB_SHA" "$NAME.sbatch")
  [ "$(cat "$OUT/remote-sha.txt")" = "$want" ] || refuse 7 "the remote files are not at their digests"
  SBATCHED=1
  raw=$("${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --parsable $NS/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed or its reply was lost; see submit.err. The job may exist: check squeue and sacct, and do not resubmit"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw'. The job may exist: check squeue and sacct, log its id before any connect, and do not resubmit"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
  rmdir "$LOCK" || refuse 7 "job $jid is submitted and logged, but the submit lock $LOCK could not be removed"
  ;;
fetch)
  PRIOR=()
  for p in ${IBUCOVF_REMOVE_PRIOR:-}; do
    [[ "$p" =~ ^/[A-Za-z0-9._/-]+$ ]] || refuse 3 "an earlier run's out/ '$p' is outside [A-Za-z0-9._/-]"
    [ -d "$p" ] && [ ! -L "$p" ] || refuse 3 "an earlier run's out/ '$p' is not a directory"
    PRIOR+=("$p")
  done
  [ "${#PRIOR[@]}" -eq $((RUN - 1)) ] || refuse 3 "run $RUN needs $((RUN - 1)) earlier runs in IBUCOVF_REMOVE_PRIOR, not ${#PRIOR[@]}"
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,AllocTRES,QOS,Account\"" \
      < /dev/null > "$OUT/sacct-job.txt" 2> "$OUT/sacct-job.err" || refuse 6 "sacct failed; see sacct-job.err"
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "xfer" and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 xfer m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
  for x in out err; do
    "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $NS && test ! -L $NS || exit 1; test -f $NS/job-$JID.$x && test ! -L $NS/job-$JID.$x || exit 1; cat $NS/job-$JID.$x\"" \
        < /dev/null > "$OUT/job.$x" 2> "$OUT/job-$x.err" || refuse 6 "the job's std$x could not be read; see job-$x.err"
  done
  grep -q '^RESULT ' "$OUT/job.out" || refuse 7 "the job's stdout has no RESULT line"
  jrc=$(grep -c -x -E 'JOB-RC (0|8)' "$OUT/job.out")
  [ "$jrc" = 1 ] || refuse 7 "the job's stdout has no single JOB-RC 0 or 8 line"
  "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $NS && test ! -L $NS && test -d $NS/out && test ! -L $NS/out || exit 1; cd $NS/out || exit 1; test -f SHA256SUMS || exit 1; tar -cf - .\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar of out/ failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        n = m.name[2:] if m.name.startswith("./") else m.name
        if m.isdir() and n in ("", "."):
            continue
        if not m.isreg() or not n or "/" in n or n.startswith("."):
            sys.exit("REFUSED: tar member %r" % m.name)
        src = t.extractfile(m)
        fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
        with os.fdopen(fd, "wb") as f:
            while True:
                b = src.read(1 << 22)
                if not b:
                    break
                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  # the job's RESULT line must name every configured item with the result summary.json records
  python3 -I -B -c '
import json, sys
res = [l for l in open(sys.argv[1]).read().splitlines() if l.startswith("RESULT ")]
items = [s["item"] + "=" + s["result"] for s in json.load(open(sys.argv[2]))["items"]]
cfg = [i["name"] for i in json.load(open(sys.argv[3]))["items"]]
sys.exit(0 if len(res) == 1 and res[0].split()[1:] == items and [x.split("=")[0] for x in items] == cfg else 1)' \
      "$OUT/job.out" "$OUT/out/summary.json" "$CONFIG" || refuse 7 "the RESULT line does not match summary.json and the config"
  python3 -I -B "$CHECK" "$CONFIG" "$OUT/removal-list.tsv" "${PRIOR[@]}" "$OUT/out" > "$OUT/check.txt"; crc=$?
  cat "$OUT/check.txt"
  [ "$crc" = 0 ] || [ "$crc" = 8 ] || refuse 7 "the re-check: $(tail -1 "$OUT/check.txt")"
  if [ "$crc" = 8 ]; then
    date -u +%FT%TZ > "$OUT/end_utc.txt"
    echo "NOT COMPLETE: the runs agree, and some item is not COMPLETE; every KEEP goes to the director"
    exit 8
  fi
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "ibucovf_remove $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
