#!/bin/bash
# The pscratch removal manifest, READ-ONLY (README.md in this directory). Two connects, each on its own GO:
#   submit       the fence; sbatch --test-only of the job script; a new namespace on pscratch holding the job, its
#                config and its script, each checked by sha256 on the remote; one xfer-QOS job, ibucovf_manifest
#                (free per NERSC; logged in IBUCOVF_LOG). Every remote write runs under bash --noprofile --norc -c.
#   fetch JOBID  the job's sacct row (COMPLETED 0:0, QOS xfer, account m3246) and its stdout/stderr (no symlinks);
#                its RESULT line; a tar of its out/ (no symlinks) and the local re-check (ibucovf_manifest_check.py)
# Nothing is removed or modified anywhere; on NERSC this writes only inside its namespace.
# usage: ibucovf_manifest.sh submit OUT_DIR M [--check-only]
#        ibucovf_manifest.sh fetch JOBID OUT_DIR M [--check-only]
#   OUT_DIR must not exist (claimed with plain mkdir); M is the bound commit (the local checkout's HEAD, on origin).
# env: IBUCOVF_LOG (the IBUCOV-F submission log, required).
# Exit codes: 0 OK (fetch: every item ELIGIBLE); 2 usage; 3 a local gate; 4 the cert; 5 the fence; 6 a connect;
#             7 a remote or local check; 8 fetch: every check agrees and some item is INELIGIBLE.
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

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
JOB=$D/ibucovf_manifest_job.py; CHECK=$D/ibucovf_manifest_check.py; CONFIG=$D/config.json
DECIDE=$D/../ibucov_f_decide.py; JOBS=$D/../ibucov_f_jobs.py
JOB_SHA=ad368da50b336bfcf9c6764ade7d6f422e59f8b12ffc2c1b3b53ee85a8e05b3f
CHECK_SHA=6fa575811262ee96615b76559f07cc8330f67c153005414b2050a8f1d195c32a
CONFIG_SHA=56ccc8026757a1a09818e73f7b79a458ba16b5b05a3ba0423be20e002b59a4e0
DECIDE_SHA=b1f2a8dcd57cac3d52691ebd9fc63cb5fff9733e3db5617574beb562bb295f34
JOBS_SHA=0c921e3ba115a4f8f41d141d4619fd50173fdc31ca8124d712edb08eba2b0327
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
NS=/pscratch/sd/j/josephrb/ibucovf-manifest-20261130
NAME=ibucovf_manifest
LIMIT=24:00:00
LIMIT_S=86400
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)   # no login PATH or function survives
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1

refuse() { echo "REFUSED: $2"; exit "$1"; }
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }

# --- local gates
pin "$JOB" "$JOB_SHA"; pin "$CHECK" "$CHECK_SHA"; pin "$CONFIG" "$CONFIG_SHA"; pin "$DECIDE" "$DECIDE_SHA"
pin "$JOBS" "$JOBS_SHA"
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
echo "local gates passed: job $JOB_SHA, check $CHECK_SHA, config $CONFIG_SHA, decide $DECIDE_SHA, jobs $JOBS_SHA, M $M"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
# submit needs 2 h of cert (the job itself needs none: it runs under Slurm); fetch needs 30 min, and waits for the
# next cert if this one ends first
NEED=1800; [ "$MODE" = submit ] && NEED=7200
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT_DIR $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ echo "job $JOB_SHA"; echo "check $CHECK_SHA"; echo "config $CONFIG_SHA"; echo "decide $DECIDE_SHA";
  echo "jobs $JOBS_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; } > "$OUT/code.txt" || refuse 3 "code.txt"

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  # the fence: IBUCOV-F's bound rule (foreign fenced families live; an unlogged ibucovf_ job)
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State,ElapsedRaw,AllocTRES\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  "${SSH[@]}" "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue.txt" \
      2> "$OUT/squeue.err" || refuse 6 "squeue failed; see squeue.err"
  python3 -I -B "$DECIDE" fence "$OUT/sacct.txt" "$OUT/squeue.txt" "$LOG" > "$OUT/fence.txt" \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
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
printf '%s  %s\n%s  %s\n' $JOB_SHA ibucovf_manifest_job.py $CONFIG_SHA config.json | sha256sum -c --strict --quiet || exit 3
/usr/bin/python3 -V
exec env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B $NS/ibucovf_manifest_job.py $NS/config.json $NS/out
EOF
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"
  SB_SHA=${SB_SHA%% *}
  # every configured path, and the namespace's parent, must be canonical (no symlinked component) before anything is
  # written: the job opens them from "/" without following, so a symlinked ancestor would fail every item
  PATHS=$(python3 -I -B -c '
import json, sys
c = json.load(open(sys.argv[1]))
ps = ["/pscratch/sd/j/josephrb"]
for it in c["items"]:
    ps += [it[k] for k in ("src_dir", "cfs_dir", "manifest", "manifest_twin", "links_list", "links_twin") if it[k]]
print(" ".join(ps))' "$CONFIG") || refuse 3 "the path list"
  "${SSH[@]}" "$HOST" "${RB[*]} \"for p in $PATHS; do test \\\$(realpath -e \\\$p) = \\\$p || { echo NOT-CANONICAL \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "a configured path is missing or not canonical; see canonical.txt"
  # the scheduler accepts the script (QOS, constraint, licenses, memory) before anything is written on NERSC
  "${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test ! -e $NS; mkdir -m 700 $NS $NS/out; test ! -L $NS; cat > $NS/ibucovf_manifest_job.py\"" \
      < "$JOB" > "$OUT/put-job.txt" 2>&1 || refuse 6 "writing the job failed; see put-job.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test -d $NS && test ! -L $NS; cat > $NS/config.json\"" < "$CONFIG" \
      > "$OUT/put-config.txt" 2>&1 || refuse 6 "writing the config failed; see put-config.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test -d $NS && test ! -L $NS; cat > $NS/$NAME.sbatch\"" \
      < "$OUT/$NAME.sbatch" > "$OUT/put-sbatch.txt" 2>&1 || refuse 6 "writing the job script failed; see put-sbatch.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; cd $NS; for f in ibucovf_manifest_job.py config.json $NAME.sbatch; do test -f \\\$f && test ! -L \\\$f; done; sha256sum ibucovf_manifest_job.py config.json $NAME.sbatch\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  want=$(printf '%s  %s\n%s  %s\n%s  %s' "$JOB_SHA" ibucovf_manifest_job.py "$CONFIG_SHA" config.json \
      "$SB_SHA" "$NAME.sbatch")
  [ "$(cat "$OUT/remote-sha.txt")" = "$want" ] || refuse 7 "the remote files are not at their digests"
  raw=$("${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --parsable $NS/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged ibucovf_ job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
  ;;
fetch)
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,AllocTRES,QOS,Account\"" \
      < /dev/null > "$OUT/sacct-job.txt" 2> "$OUT/sacct-job.err" || refuse 6 "sacct failed; see sacct-job.err"
  for x in out err; do
    "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $NS && test ! -L $NS || exit 1; test -f $NS/job-$JID.$x && test ! -L $NS/job-$JID.$x || exit 1; cat $NS/job-$JID.$x\"" \
        < /dev/null > "$OUT/job.$x" 2> "$OUT/job-$x.err" || refuse 6 "the job's std$x could not be read; see job-$x.err"
  done
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "xfer" and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 xfer m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
  grep -q '^RESULT ' "$OUT/job.out" || refuse 7 "the job's stdout has no RESULT line"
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
  python3 -I -B "$CHECK" "$CONFIG" "$OUT/out" > "$OUT/check.txt"; crc=$?
  cat "$OUT/check.txt"
  [ "$crc" = 0 ] || [ "$crc" = 8 ] || refuse 7 "the re-check: $(tail -1 "$OUT/check.txt")"
  # the job's RESULT line must name every configured item, with the verdicts the re-check printed
  python3 -I -B -c '
import json, sys
res = [l for l in open(sys.argv[1]).read().splitlines() if l.startswith("RESULT ")]
items = [s["item"] + "=" + s["verdict"] for s in json.load(open(sys.argv[2]))["items"]]
cfg = [i["name"] for i in json.load(open(sys.argv[3]))["items"]]
sys.exit(0 if len(res) == 1 and res[0].split()[1:] == items and [x.split("=")[0] for x in items] == cfg else 1)' \
      "$OUT/job.out" "$OUT/out/summary.json" "$CONFIG" || refuse 7 "the RESULT line does not match summary.json and the config"
  if [ "$crc" = 8 ]; then
    date -u +%FT%TZ > "$OUT/end_utc.txt"
    echo "INELIGIBLE: the receipt is valid, and some item is not proven; that item comes off the removal list"
    exit 8
  fi
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "ibucovf_manifest $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
