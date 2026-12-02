#!/bin/bash
# EAVAIL139 binding 1: the two connects (EAVAIL139-BINDING-1.md). Each runs on its own GO, after a separate, unpiped
# cert check and a fresh cov2d ack.
#   submit OUT M   local gates; the cert; the fence (no job of ours pending or running; no unlogged eav139_ job);
#                  showquota (<= 90 % after the job's ~76 GB); every configured path canonical on login (realpath);
#                  sbatch --test-only; a NEW namespace (mkdir, never -p); the deploy clone at M; every binding and code
#                  file checked by sha256 on the remote; one compute job eav139_b1, logged in EAV139_LOG.
#   fetch JID OUT M  the job's sacct row; its stdout and stderr; a tar of NS/out's small files and the receipts (no
#                  symlinks, no payloads); every [STOP] line printed for cov2d and the director, verbatim.
# Nothing outside the new namespace is written on NERSC. The job reads cov2d's protected originals only through
# eavail139_patch.py's guard (compute x pscratch x read_noatime, cov2d f82440e2).
# Exit codes: 0 OK; 2 usage; 3 a local gate; 4 the cert; 5 the fence; 6 a connect; 7 a remote or local check;
#             8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).
umask 077
set -C
MODE=${1:-}
case "$MODE" in
submit) [ "$#" -eq 3 ] || [ "$#" -eq 4 ] || { echo "REFUSED: usage: submit OUT M [--check-only]"; exit 2; }
        JID=; OUT=$2; M=$3; FLAG=${4:-} ;;
fetch)  [ "$#" -eq 4 ] || [ "$#" -eq 5 ] || { echo "REFUSED: usage: fetch JOBID OUT M [--check-only]"; exit 2; }
        JID=$2; OUT=$3; M=$4; FLAG=${5:-}
        [[ "$JID" =~ ^[0-9]+$ ]] || { echo "REFUSED: job id '$JID'"; exit 2; } ;;
*) echo "REFUSED: unknown mode '$MODE'"; exit 2 ;;
esac
[ -n "$OUT" ] && [[ "$M" =~ ^[0-9a-f]{40}$ ]] || { echo "REFUSED: usage: OUT and a 40-hex M"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
B=docs/orchestration/state/v2-20261130/eavail139/binding1
JOB=$D/eavail139_b1_job.py; CONFIG=$D/config.json; PL=$D/protected-list.txt; SBT=$D/eavail139_b1.sbatch.template
JOB_SHA=9a73b85ee6223ecfd1b00ba5cd9884057e4886bb45891811616d685b098fac68
CONFIG_SHA=da7ed231b77061957f237e95f4439037108c1f83697bd3f55673d08b242013ea
PL_SHA=8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79
SBT_SHA=7a5e9c04c6df0b4c9b33232d00ed812739427d7141acc3295f8bcaec325738ef
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
NS=/pscratch/sd/j/josephrb/eav139-b1-run1
NAME=eav139_b1
LIMIT=06:00:00
LIMIT_S=21600
NEED_BYTES=80000000000
PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)

refuse() { echo "REFUSED: $2"; exit "$1"; }
pin() { local s; s=$(shasum -a 256 "$1") && [ "${s%% *}" = "$2" ] || refuse 3 "$(basename "$1") is not $2 (${s%% *})"; }

# --- local gates
pin "$JOB" "$JOB_SHA"; pin "$CONFIG" "$CONFIG_SHA"; pin "$PL" "$PL_SHA"; pin "$SBT" "$SBT_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
LOG=${EAV139_LOG:?EAV139_LOG (the submission log) is required}
ACK=${EAV139_COV2D_ACK:?EAV139_COV2D_ACK (the cov2d ack id for this connect) is required}
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
echo "local gates passed: job $JOB_SHA, config $CONFIG_SHA, list $PL_SHA, sbatch template $SBT_SHA, M $M, ack $ACK"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from \S+ to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
print(int(calendar.timegm(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
NEED=1800; [ "$MODE" = submit ] && NEED=7200
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ echo "job $JOB_SHA"; echo "config $CONFIG_SHA"; echo "list $PL_SHA"; echo "sbatch-template $SBT_SHA"; echo "M $M";
  echo "wrapper ${W%% *}"; echo "cov2d-ack $ACK"; } > "$OUT/code.txt" || refuse 3 "code.txt"

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  # the fence (the eav139_ quiet window): no job of ours pending or running, and no unlogged eav139_ job in 14 days
  "${SSH[@]}" "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue.txt" \
      2> "$OUT/squeue.err" || refuse 6 "squeue failed; see squeue.err"
  [ ! -s "$OUT/squeue.txt" ] || refuse 5 "a job of ours is pending or running: $(head -3 "$OUT/squeue.txt")"
  "${SSH[@]}" "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  python3 -I -B -c '
import sys
logged = {l.split()[0] for l in open(sys.argv[2]).read().splitlines() if l.strip()}
bad = [r for r in (l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip())
       if len(r) >= 2 and r[1].startswith("eav139_") and r[0].split(".")[0] not in logged]
sys.exit("unlogged eav139_ jobs: %s" % bad[:3] if bad else 0)' "$OUT/sacct.txt" "$LOG" > "$OUT/fence.txt" 2>&1 \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  echo "fence clear at $(date -u +%T)Z"
  "${SSH[@]}" "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
  python3 -I -B -c '
import re, sys
U = {"KiB": 2**10, "MiB": 2**20, "GiB": 2**30, "TiB": 2**40, "PiB": 2**50}
row = [l for l in open(sys.argv[1]).read().splitlines() if re.match(r"^\|\s*pscratch\s*\|", l)]
if len(row) != 1:
    sys.exit("showquota has no single pscratch row")
c = [x.strip() for x in row[0].strip("|").split("|")]
mu, mq = re.fullmatch(r"([\d.]+)\s*(\w+)", c[1]), re.fullmatch(r"([\d.]+)\s*(\w+)", c[2])
if not (mu and mq and mu[2] in U and mq[2] in U):
    sys.exit("cannot read the pscratch row %r" % row[0])
after = (float(mu[1]) * U[mu[2]] + int(sys.argv[2])) / (float(mq[1]) * U[mq[2]])
print("pscratch after the job: %.1f%%" % (100 * after))
sys.exit(0 if after <= 0.90 else "after the job %.1f%% > 90%%" % (100 * after))' "$OUT/showquota.txt" "$NEED_BYTES" \
      > "$OUT/quota.txt" 2>&1 || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  PATHS=$(python3 -I -B -c '
import json, sys
c = json.load(open(sys.argv[1]))
ps = {"/pscratch/sd/j/josephrb"} | {p for s in c["steps"] for p in s["inputs"] if not p.startswith(c["out"])}
print(" ".join(sorted(ps)))' "$CONFIG") || refuse 3 "the path list"
  "${SSH[@]}" "$HOST" "${RB[*]} \"for p in $PATHS; do test \\\$(realpath -e \\\$p) = \\\$p || { echo NOT-CANONICAL \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "an input is missing or not canonical; see canonical.txt"
  sed -e "s|__LIMIT__|$LIMIT|g" -e "s|__NS__|$NS|g" -e "s|__DEPLOY__|$NS/deploy|g" -e "s|__M__|$M|g" \
      -e "s|9a73b85ee6223ecfd1b00ba5cd9884057e4886bb45891811616d685b098fac68|$JOB_SHA|g" -e "s|da7ed231b77061957f237e95f4439037108c1f83697bd3f55673d08b242013ea|$CONFIG_SHA|g" -e "s|8573f1f70b4c88a7bb4e5cc1dc10d6156cbaa38c8d77b6cdf175c29b2f9bee79|$PL_SHA|g" -e "s|__B__|$B|g" \
      -e "s|__PYTHON__|$PYTHON|g" "$SBT" > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
  ! grep -q '__[A-Z_]*__' "$OUT/$NAME.sbatch" || refuse 3 "an unfilled placeholder in the job script"
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"; SB_SHA=${SB_SHA%% *}
  "${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test ! -e $NS; mkdir -m 700 $NS; mkdir -m 700 $NS/out; test ! -L $NS; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $NS/deploy; \
      git -C $NS/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $NS/deploy rev-parse HEAD)\\\" = $M; test -z \\\"\\\$(git -C $NS/deploy status --porcelain)\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the namespace or the deploy clone failed; see deploy.txt"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -eC; test -d $NS && test ! -L $NS; cat > $NS/$NAME.sbatch\"" \
      < "$OUT/$NAME.sbatch" > "$OUT/put-sbatch.txt" 2>&1 || refuse 6 "writing the job script failed; see put-sbatch.txt"
  FILES=$(python3 -I -B -c '
import json, sys
c = json.load(open(sys.argv[1]))
print(" ".join(sorted(c["code"])))' "$CONFIG") || refuse 3 "the code list"
  "${SSH[@]}" "$HOST" "${RB[*]} \"set -e; cd $NS/deploy; sha256sum $B/eavail139_b1_job.py $B/config.json $B/protected-list.txt $FILES $NS/$NAME.sbatch\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  python3 -I -B -c '
import json, sys
c = json.load(open(sys.argv[1]))
got = dict(reversed(l.split("  ", 1)) for l in open(sys.argv[2]).read().splitlines())
want = {sys.argv[3] + "/eavail139_b1_job.py": sys.argv[4], sys.argv[3] + "/config.json": sys.argv[5],
        sys.argv[3] + "/protected-list.txt": sys.argv[6], sys.argv[7]: sys.argv[8], **c["code"]}
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$CONFIG" "$OUT/remote-sha.txt" "$B" "$JOB_SHA" "$CONFIG_SHA" "$PL_SHA" "$NS/$NAME.sbatch" "$SB_SHA" \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
  raw=$("${SSH[@]}" "$HOST" "${RB[*]} \"sbatch --parsable $NS/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged eav139_ job refuses the next fence)"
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
  # every [STOP] line goes to cov2d and the director verbatim, before anything else is read
  grep '^\[STOP\]' "$OUT/job.out" > "$OUT/STOP-LINES.txt"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    echo "=== [STOP] lines for cov2d and the director, verbatim ==="; cat "$OUT/STOP-LINES.txt"
  fi
  # the small files only: top-level regular files of out/ and the receipts inside the two built directories
  "${SSH[@]}" "$HOST" "${RB[*]} \"test -d $NS/out && test ! -L $NS/out || exit 1; cd $NS/out || exit 1; \
      find . -maxdepth 1 -type f -print0 > $NS/fetch-list-$JID; \
      for f in bank_v2/cv.npz.eavail139.json bank_detector_v2/detector-dump.json bank_detector_v2/detector-dump.json.eavail139.json; do \
        test -f \\\$f && test ! -L \\\$f && printf '%s\\\\0' ./\\\$f >> $NS/fetch-list-$JID; done; \
      tar --null -T $NS/fetch-list-$JID -cf -; rm -f $NS/fetch-list-$JID\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar of out/ failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        n = m.name[2:] if m.name.startswith("./") else m.name
        if not m.isreg() or not n or n.startswith(".") or ".." in n.split("/") or n.count("/") > 1:
            sys.exit("REFUSED: tar member %r" % m.name)
        if "/" in n:
            os.makedirs(os.path.join(dest, os.path.dirname(n)), mode=0o700, exist_ok=True)
        src = t.extractfile(m)
        fd = os.open(os.path.join(dest, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o444)
        with os.fdopen(fd, "wb") as f:
            while True:
                b = src.read(1 << 22)
                if not b:
                    break
                f.write(b)' "$OUT/out.tar" "$OUT/out" > "$OUT/extract.txt" 2>&1 || refuse 7 "extract: $(tail -1 "$OUT/extract.txt")"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    date -u +%FT%TZ > "$OUT/end_utc.txt"
    refuse 8 "the job STOPped; send OUT/STOP-LINES.txt (and STOP-COV2D.txt or NS-LISTING.json if present) to cov2d and the director now, verbatim, and touch nothing on NERSC"
  fi
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 8 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "regular" and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 regular m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
  [ "$(grep -c '^RESULT ok copy A1 A2 A3 size check$' "$OUT/job.out")" = 1 ] || refuse 7 "the job's stdout has no single RESULT ok line"
  (cd "$OUT/out" && shasum -a 256 -c SHA256SUMS > ../sums-check.txt 2>&1) || refuse 7 "SHA256SUMS does not verify locally"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "eav139_b1 $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
