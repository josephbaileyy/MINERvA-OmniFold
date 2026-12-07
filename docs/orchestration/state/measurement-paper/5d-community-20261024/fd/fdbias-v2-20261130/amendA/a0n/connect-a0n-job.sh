#!/bin/bash
# FDBIAS A0-N: the paired-recompute job's connects (A0N-JOB-DESIGN-20261206.md), eavail139 binding 3's pattern (b3p,
# job-proven by binding 1's 62487548). Each connect runs on its own GO, after a separate, unpiped cert check and a fresh
# cov2d ack.
#   submit OUT M   local gates (every binding file at its filled sha; the job readset and replay rebuild byte for byte;
#                  cov2d's 36 + atime-named fence, 0 hits); power; the cert; the fence (no job of ours pending or
#                  running, bar cov2d's exact exemptions; no unlogged fdb_a0n job); showquota; every input refused if any
#                  path component is a symlink or it is missing; the PURGE-AGE listing (stat-only atimes; within 7 days
#                  of the 56-day window refuses); sbatch --test-only; a NEW job root (mkdir, never -p) with out/ and
#                  tmp/; the deploy clone at M; every binding file checked by sha256 on the remote; the CPU-balance gate
#                  (iris); the queue fence again; one debug job, logged in FDB_A0N_LOG.
#   fetch JID OUT M  the job's sacct row and step rows; stdout and stderr; every [STOP] line printed verbatim; a tar of
#                  out/'s top-level small files; the result checked against its SHA256SUMS and the job.
# Nothing outside the new job root is written on NERSC. No CFS path is touched.
# Exit codes: 0 OK; 2 usage; 3 a local gate (incl. power); 4 the cert; 5 the fence; 6 a connect; 7 a remote or local
#             check; 8 fetch: the job STOPped (its lines are printed and saved in OUT/STOP-LINES.txt).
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
[[ "$OUT" == /* ]] || { echo "REFUSED: OUT must be an absolute path (later steps change directory)"; exit 2; }
case "$FLAG" in ""|--check-only) ;; *) echo "REFUSED: unknown flag '$FLAG'"; exit 2 ;; esac

D=$(cd "$(dirname "$0")" && pwd -P) || { echo "REFUSED: cannot resolve the script directory"; exit 3; }
R=$(git -C "$D" rev-parse --show-toplevel) || { echo "REFUSED: the script is not in a git checkout"; exit 3; }
B=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n
ROOT=/pscratch/sd/j/josephrb/fdb-a0n-run1
NAME=fdb_a0n
LIMIT=00:30:00
LIMIT_S=1800
WALL_S=1500
PURGE_DAYS=56
PURGE_MARGIN_DAYS=7
NEED_BYTES=2048914345
# every binding file the job reads, with its sha256 (filled by fill_connect_job.py from the committed files)
FILES_SHA="2e3c3e7586e33d52ef149c833e2459e0d1540abab0b1ccdf0833ccf7b3d229a3 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/a0n_job.py
e2cad89d6187ad96acd08acd359436b7f4e2d6c9e487f1a3fd6ca351231637ea docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/a0n_job.sbatch.template
b1ec73b490e870c778aedb38d2af288050588350e3a27775cf9a677c7abb0b43 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/recompute.py
31282ea9ea4f31902d2ae65d6c2c9d18d98ea2f00c310b1dbf67a4f9d54c46ca docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/a0n_truth.py
41f0095ec8057c8a00f90bed0e029c5c3353ad7d3ae1851e6b372c65a7bd159c docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/replay.json
1e5937473e96a66eabc536abc9f3b2b2845fb9bd0661fa784afba31cc3f0dd3d docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/readset-job.tsv
930326a3a7c0852d4047b5468d8ea3b63d046b896e4a4de1557e29f95102e18c docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/fine_map_int32le.bin
ac3c8e0b488dcdb3c28ac84ea3fe1c2a04e27ef105d3bc49f3b162f740410961 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/fine_volume_f64le.bin
c356787cd4893261cc57d64ba73fd8d789d6c4d9de572c5b9f2be101e1bffabd docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/make_readset_job.py
476e6b0d084a01ef2b35b58fc98f22276485713331a10b13afb52c66f060cc0d docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/make_replay.py
7f254f1e7843b5d63003319b59bb9d40cca049e6f18cb7d6204b79471f7fa973 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job_fence_check.py
dafc149a72c71df666789e0264706b1791e30f477a5ddc48d7b227660312bcf7 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/make_readset.py
58f37bbe7a1cda0a2cda09ca84dc7338e5c1a110719b11c3611d039eb4b4f1bd docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/connect-a0n.sh
805bcd08218dd675900794cc2a1f6a73f803ea8e435f2641bc8eb4adb2e0fa23 docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/readset.tsv
24f87f119073c4f125c2f753310507d4375b6f8a1b7751e59d3615dd50e90582 nd-unfolding/omnifold_nn_core.py
f8a7d2c2fcd37b025ae3c028088d496b1aea7519d347febb3d63da6511015481 nd-unfolding/pv-ladder/pvl_lib.py
d81d4f46fb55f25fdf7ce2e4b9a9a63bf876beaf754bdc250eee974579e11f5d nd-unfolding/s5c_pseudo.py
510d749a2e82fa448de6172753ae2adc9ebd81a89d4f18bf76beb5faa8bb3968 nd-unfolding/s5c_unfold.py
6726ff99c7787d1ee6dff7fa5d08df88f9df76285d98c4c462f964ac6164779f nd-unfolding/s5e_deform.py
8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c nd-unfolding/s5n_pseudo.py
40b6506d441d379e8915506d6d6cd4390b8d86bf704dfccb82fff2df86cf3913 nd-unfolding/s5p_truths.py
454001f3c9ac3aa6485d184aadb8aba65dd71dba124816962b9c3b6344920fa5 nd-unfolding/xsec_nd.py
38e47eb6b6ac63f6657022ae0cc5a2b5eaffc6a2e503735ce7222275771fea6e docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/closure-fetch/run-1/out-cnf.GuD9MD/nuwro.json
c001dce873f2a758b0f62c1a8abc5c39a7bafdab4025429e350dbadd1bd8638b docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-A/eavail-ratio-gibuu-over-genie-fluxfix.json
80e16f95702266d0e61b7529c8b5d36a5e4b140cfcde04640606b408c2b1e19b docs/orchestration/state/s5e/w2-genie-mec-over-cv-eavailW.json
3455daf3ab5321a33314ca9ab51644c34134443cc49168c3be5c06a41d0e87bb docs/orchestration/state/s5e/w3-nuwro-over-genie-pt-pz-eavail.json
2a208df97fcd63937587d67098feb542c5e7e6759693bcc0609f0eb5fa0ff767 docs/orchestration/state/s5n/eavail-ratio-nuwro-over-genie.json
8c37f5459358d1eceb08745ac81644775a32cf84bd90839e67b298c6d1991cd0 docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json
9033c952ff56a2b85f03a4b21479e0e561641223d8538f573a632582bafd2563 docs/orchestration/state/s5p/ratios/nullsF/null-genie_mec-F.json
0080495c911143be29bbd780063a85b2890cd30d10c1e5b29f1f5cdb71013a77 docs/orchestration/state/s5p/ratios/nullsF/null-gibuu_cv-F.json
9297a698f6573ea08fdb2047f621c24a18912afe0d5bafa8d8a01e304610f601 docs/orchestration/state/s5p/ratios/nullsF/null-nuwro_cv-F.json
ceea00e77dbf4b64df24141435f131b40fa769f8fb038e9d7bc99758f504bf76 docs/orchestration/state/s5p/ratios/nullsJ/null-mnvtune_v1-J.json"
HOST=saul.nersc.gov
SSH=(ssh -o ControlPath=none -o ConnectTimeout=20 -o BatchMode=yes -o LogLevel=ERROR)
PYTHON=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)
SBT=$R/$B/a0n_job.sbatch.template

refuse() { echo "REFUSED: $2"; exit "$1"; }

# --- local gates: every binding file at its filled sha; the derived files rebuild; cov2d's fence on the read set
while read -r want rel; do
  [ -n "$rel" ] || continue
  s=$(shasum -a 256 "$R/$rel") && [ "${s%% *}" = "$want" ] || refuse 3 "$rel is not $want (${s%% *})"
done <<< "$FILES_SHA"
[ "$(git -C "$D" rev-parse HEAD)" = "$M" ] || refuse 3 "the local checkout is not at M"
st=$(git -C "$D" status --porcelain) || refuse 3 "git status failed"
[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"
git -C "$D" fetch -q origin || refuse 3 "git fetch origin"
git -C "$D" merge-base --is-ancestor "$M" origin/main || refuse 3 "M is not on origin/main"
python3 -I -B "$R/$B/make_readset_job.py" --repo "$R" --check > /dev/null || refuse 3 "readset-job.tsv does not rebuild"
REF=$(python3 -I -B -c 'import json, sys; print(json.load(open(sys.argv[1]))["ref"])' "$R/$B/replay.json") \
    || refuse 3 "replay.json's ref"
python3 -I -B "$R/$B/make_replay.py" --repo "$R" --ref "$REF" --check > /dev/null || refuse 3 "replay.json does not rebuild"
FENCE_JSON=$(python3 -I -B "$R/$B/job_fence_check.py" --repo "$R") || refuse 3 "cov2d's fence on readset-job.tsv: $FENCE_JSON"
LOG=${FDB_A0N_LOG:?FDB_A0N_LOG (the submission log) is required}
ACK=${FDB_A0N_COV2D_ACK-}
[[ "$ACK" =~ ^[^[:space:]]+$ ]] || refuse 3 "FDB_A0N_COV2D_ACK (the cov2d ack id for this connect) is required"
GO=${FDB_A0N_DIRECTOR_GO-}
[[ "$GO" =~ ^[^[:space:]]+$ ]] || refuse 3 "FDB_A0N_DIRECTOR_GO (the director's GO id for this connect) is required"
# foreign jobs the submit fence may ignore, as exact id:name pairs copied from cov2d's ack for THIS connect; empty or
# unset = none. No fdb_a0n job is ever exempt.
EXEMPT=${FDB_A0N_EXEMPT_JOBS-}
[[ "$EXEMPT" != *$'\n'* && "$EXEMPT" != *$'\t'* && "$EXEMPT" != *$'\r'* ]] \
    || refuse 3 "FDB_A0N_EXEMPT_JOBS holds a newline or tab: single-space-separated id:name pairs only"
read -r -a XS <<< "$EXEMPT"                  # no glob expansion of the entries
for x in "${XS[@]}"; do
  [[ "$x" =~ ^[0-9]+(_[0-9]+)?:[A-Za-z0-9_.-]+$ ]] || refuse 3 "FDB_A0N_EXEMPT_JOBS entry '$x' is not id:name"
  [[ "${x#*:}" != fdb_a0n* ]] || refuse 3 "FDB_A0N_EXEMPT_JOBS may not exempt our own job '$x'"
done
[ ! -L "$LOG" ] || refuse 3 "the submission log is a symlink"
if [ "$MODE" = fetch ]; then
  [ -f "$LOG" ] || refuse 3 "no submission log"
  awk -v j="$JID" -v n="$NAME" '($1 "") == (j "") && $3 == n { f = 1 } END { exit !f }' "$LOG" \
      || refuse 3 "job $JID is not a logged $NAME submission"
fi
echo "local gates passed: $(printf '%s\n' "$FILES_SHA" | grep -c .) binding files at their shas, M $M, ack $ACK, GO $GO"
# The family's one submission log, printed before any connect so a wrong or empty log is visible first (follow-up F5,
# 2026-12-07: an empty log cost one window at the queue fence).
if [ -e "$LOG" ]; then
  [ -f "$LOG" ] || refuse 3 "the submission log is not a regular file"
  LS=$(shasum -a 256 "$LOG") || refuse 3 "the submission log cannot be hashed"
  LN=$(awk 'NF { n++ } END { print n + 0 }' "$LOG") || refuse 3 "the submission log cannot be read"
  echo "submission log: $LOG, $LN non-empty line(s), sha256 ${LS%% *}"
else
  echo "submission log: $LOG, absent (a submit creates it)"
fi

# --- power: AC power, OR battery >= 40% with the lid open (ioreg AppleClamshellState = No); anything else, or any
# text this cannot read, is a local-gate refusal.
PM=$(pmset -g batt) || refuse 3 "pmset -g batt failed"
IO=$(ioreg -r -k AppleClamshellState -d 1) || refuse 3 "ioreg failed"
POWER=$(python3 -I -B -c '
import re, sys
pm, io = sys.argv[1], sys.argv[2]
src = re.findall(r"^Now drawing from \x27([^\x27]+)\x27$", pm, re.M)
if len(src) != 1:
    sys.exit("pmset -g batt names no single power source")
if src[0] == "AC Power":
    print("power: AC"); sys.exit(0)
if src[0] != "Battery Power":
    sys.exit("unknown power source %r" % src[0])
pct = re.findall(r"^ -InternalBattery-0 \(id=\d+\)\t(\d+)%;", pm, re.M)
lid = re.findall(r"^\s*\"AppleClamshellState\" = (Yes|No)$", io, re.M)
if len(pct) != 1 or len(lid) != 1:
    sys.exit("cannot read one battery percentage (%d) and one AppleClamshellState (%d)" % (len(pct), len(lid)))
if int(pct[0]) > 100:
    sys.exit("pmset -g batt reports %s%%, not a percentage" % pct[0])
if int(pct[0]) < 40 or lid[0] != "No":
    sys.exit("on battery at %s%% with AppleClamshellState = %s: needs AC, or >= 40%% with the lid open" % (pct[0], lid[0]))
print("power: battery %s%%, lid open" % pct[0])' "$PM" "$IO" 2>&1) || refuse 3 "power: $POWER"
echo "$POWER"

left=$(set -o pipefail; TZ=UTC ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" | python3 -I -B -c '
import re, sys, calendar, time
m = re.search(r"Valid: from (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) to (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", sys.stdin.read())
t = lambda x: calendar.timegm(time.strptime(x, "%Y-%m-%dT%H:%M:%S"))
if t(m.group(1)) > time.time():
    sys.exit("the cert is not valid until " + m.group(1))
print(int(t(m.group(2)) - time.time()))') \
    || refuse 4 "the NERSC cert could not be read"
NEED=1800; [ "$MODE" = submit ] && NEED=3600
[ "$left" -gt "$NEED" ] 2>/dev/null || refuse 4 "the NERSC cert has under $NEED s left ($left)"
echo "cert: ${left} s left"
[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }

mkdir "$OUT" || refuse 3 "OUT $OUT exists or cannot be created"
date -u +%FT%TZ > "$OUT/start_utc.txt"
printf '%s\n' "$FENCE_JSON" > "$OUT/fence-check.json" || refuse 3 "fence-check.json"
# every connect below runs while /usr/bin/caffeinate -dims holds its assertions; -w ties it to this script's pid.
/usr/bin/caffeinate -dims -w $$ < /dev/null > /dev/null 2>&1 &
CAF=$!
for _ in 1 2 3 4 5 6 7 8 9 10; do
  c=$(ps -o command= -p "$CAF") && [ "$c" = "/usr/bin/caffeinate -dims -w $$" ] && break
  c=; sleep 0.2
done
[ -n "$c" ] || refuse 3 "caffeinate -dims did not start"
{ echo "$POWER"; echo "caffeinate pid $CAF: $c"; } > "$OUT/awake.txt" || refuse 3 "awake.txt"
# every SSH call re-checks that caffeinate still holds its assertions (inside $(...) the refusal exits the subshell
# with 3, and that call site's own || refuse then stops the script)
exec 7>&1                     # the script's own stdout: a call site's redirection must not swallow this refusal
ssh_live() { kill -0 "$CAF" 2>/dev/null || { echo "REFUSED: caffeinate (pid $CAF) is no longer running" >&7; exit 3; }
             "${SSH[@]}" "$@"; }
W=$(shasum -a 256 "$0") || refuse 3 "the wrapper's sha256"
{ printf '%s\n' "$FILES_SHA"; echo "M $M"; echo "wrapper ${W%% *}"; echo "cov2d-ack $ACK"; echo "director-go $GO"; echo "exempt $EXEMPT"; } \
    > "$OUT/code.txt" || refuse 3 "code.txt"
PATHS=$(python3 -I -B -c '
import sys
rows = [l.split("\t") for l in open(sys.argv[1]).read().splitlines()[1:] if l]
ps = sorted({r[3] for r in rows})
bad = [p for p in ps if not p.startswith("/pscratch/sd/j/josephrb/") or any(c in ("", ".", "..") for c in p[1:].split("/"))]
sys.exit("non-pscratch or non-canonical path %r" % bad[0]) if bad else print(" ".join(ps))' "$R/$B/readset-job.tsv") \
    || refuse 3 "the path list: $PATHS"

case "$MODE" in
submit)
  [ -e "$LOG" ] || { : > "$LOG" || refuse 3 "cannot create the submission log"; }
  [ -f "$LOG" ] && [ ! -L "$LOG" ] && [ -w "$LOG" ] || refuse 3 "the submission log is not a writable regular file"
  squeue_fence() {   # $1: a file suffix (the first snapshot, then the re-check before the submission)
    ssh_live "$HOST" "${RB[*]} \"squeue -h -u josephrb -o '%i|%j|%T'\"" < /dev/null > "$OUT/squeue$1.txt" \
        2> "$OUT/squeue$1.err" || refuse 6 "squeue failed; see squeue$1.err"
    python3 -I -B -c '
import sys
ex = {tuple(x.split(":", 1)) for x in sys.argv[2].split()}
rows = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
for l in rows:
    if tuple(l.split("|")[:2]) in ex:
        print("exempt by the cov2d ack:", l, flush=True)   # before the refusal reason, which tail -1 reports
left = [l for l in rows if tuple(l.split("|")[:2]) not in ex]
sys.exit("a job of ours is pending or running: %s" % left[:3] if left else 0)' "$OUT/squeue$1.txt" "$EXEMPT" \
        > "$OUT/squeue-fence$1.txt" 2>&1 || refuse 5 "the fence: $(tail -1 "$OUT/squeue-fence$1.txt")"
  }
  squeue_fence ''
  ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -u josephrb -S now-14days -o JobID,JobName,State\"" \
      < /dev/null > "$OUT/sacct.txt" 2> "$OUT/sacct.err" || refuse 6 "sacct failed; see sacct.err"
  python3 -I -B -c '
import sys
logged = {l.split()[0] for l in open(sys.argv[2]).read().splitlines() if l.strip()}
bad = [r for r in (l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip())
       if len(r) >= 2 and r[1].startswith("fdb_a0n") and r[0].split(".")[0] not in logged]
sys.exit("unlogged fdb_a0n jobs: %s" % bad[:3] if bad else 0)' "$OUT/sacct.txt" "$LOG" > "$OUT/fence.txt" 2>&1 \
      || refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"
  echo "fence clear at $(date -u +%T)Z"
  ssh_live "$HOST" 'showquota' < /dev/null > "$OUT/showquota.txt" 2>&1 || refuse 6 "showquota failed"
  # the pscratch rule: used + NEED_BYTES + one display unit <= 0.90 x (quota less one display unit)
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
used, quota, need = float(mu[1]) * U[mu[2]], float(mq[1]) * U[mq[2]], int(sys.argv[2])
qdec = len(mq[1].split(".")[1]) if "." in mq[1] else 0
quota -= 10 ** -qdec * U[mq[2]]
if quota <= 0:
    sys.exit("the printed quota %r is not above one display unit: STOP and report, no override" % c[2])
dec = len(mu[1].split(".")[1]) if "." in mu[1] else 0
after = used + need + 10 ** -dec * U[mu[2]]
print("pscratch used %.1f%%; after the job (+%d bytes and one display unit): %.1f%%" % (100 * used / quota, need, 100 * after / quota), flush=True)
sys.exit(0 if after <= 0.90 * quota else "after the job %.1f%% > 90%%: STOP and report, no override" % (100 * after / quota))' \
      "$OUT/showquota.txt" "$NEED_BYTES" > "$OUT/quota.txt" 2>&1 || refuse 7 "quota: $(tail -1 "$OUT/quota.txt")"
  echo "$(cat "$OUT/quota.txt")"
  ssh_live "$HOST" "${RB[*]} \"for p in $PATHS; do q=; for c in \\\$(echo \\\$p | tr / ' '); do q=\\\$q/\\\$c; test -L \\\$q && { echo SYMLINK-COMPONENT \\\$q; exit 1; }; done; test -e \\\$p || { echo MISSING \\\$p; exit 1; }; done\"" \
      < /dev/null > "$OUT/canonical.txt" 2>&1 || refuse 7 "an input is missing or not canonical; see canonical.txt"
  # the purge-age listing: stat-only atimes of every input (stat does not move atime)
  ssh_live "$HOST" "${RB[*]} \"date +%s; stat -c '%X %s %n' $PATHS\"" < /dev/null > "$OUT/atime.txt" 2> "$OUT/atime.err" \
      || refuse 6 "the atime listing failed; see atime.err"
  python3 -I -B -c '
import sys
lines = open(sys.argv[1]).read().splitlines()
now = int(lines[0]); limit = (int(sys.argv[2]) - int(sys.argv[3])) * 86400
want = set(sys.argv[4].split())
seen, near = set(), []
for l in lines[1:]:
    at, size, path = l.split(" ", 2)
    seen.add(path)
    if now - int(at) >= limit:                 # AT the margin is within it
        near.append("%s (atime %.1f days old)" % (path, (now - int(at)) / 86400))
if seen != want:
    sys.exit("the atime listing does not name exactly the inputs")
print("purge-age: %d inputs, %d within %s days of the purge window" % (len(seen), len(near), sys.argv[3]), flush=True)
sys.exit("STAGE FIRST (within the purge margin): " + "; ".join(near) if near else 0)' \
      "$OUT/atime.txt" "$PURGE_DAYS" "$PURGE_MARGIN_DAYS" "$PATHS" > "$OUT/purge-age.txt" 2>&1 \
      || refuse 7 "purge-age: $(tail -1 "$OUT/purge-age.txt")"
  printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { print $1 "  " $2 }' > "$OUT/binding-files.sha256" || refuse 3 "binding-files.sha256"
  FL_SHA=$(shasum -a 256 < "$OUT/binding-files.sha256") || refuse 3 "the list's sha256"; FL_SHA=${FL_SHA%% *}
  sed -e "s|__FILES_LIST_SHA__|$FL_SHA|g" -e "s|__NAME__|$NAME|g" -e "s|__LIMIT__|$LIMIT|g" -e "s|__ROOT__|$ROOT|g" \
      -e "s|__M__|$M|g" -e "s|__B__|$B|g" -e "s|__WALL_S__|$WALL_S|g" -e "s|__PYTHON__|$PYTHON|g" "$SBT" \
      > "$OUT/$NAME.sbatch" || refuse 3 "the job script"
  ! grep -q '__[A-Z_]*__' "$OUT/$NAME.sbatch" || refuse 3 "an unfilled placeholder in the job script"
  SB_SHA=$(shasum -a 256 "$OUT/$NAME.sbatch") || refuse 3 "the job script's sha256"; SB_SHA=${SB_SHA%% *}
  ssh_live "$HOST" "${RB[*]} \"sbatch --test-only\"" < "$OUT/$NAME.sbatch" > "$OUT/test-only.txt" 2>&1 \
      || refuse 6 "sbatch --test-only refused the job script; see test-only.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test ! -e $ROOT; mkdir -m 700 $ROOT; test ! -L $ROOT; \
      mkdir -m 700 $ROOT/out $ROOT/tmp; \
      git clone -q https://github.com/josephbaileyy/MINERvA-OmniFold.git $ROOT/deploy; \
      git -C $ROOT/deploy -c advice.detachedHead=false checkout -q $M; \
      test \\\"\\\$(git -C $ROOT/deploy rev-parse HEAD)\\\" = $M; st=\\\$(git -C $ROOT/deploy status --porcelain); test -z \\\"\\\$st\\\"\"" \
      < /dev/null > "$OUT/deploy.txt" 2>&1 || refuse 6 "the job root or the deploy clone failed; see deploy.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; test -d $ROOT && test ! -L $ROOT; cat > $ROOT/$NAME.sbatch\"" \
      < "$OUT/$NAME.sbatch" > "$OUT/put-sbatch.txt" 2>&1 || refuse 6 "writing the job script failed; see put-sbatch.txt"
  ssh_live "$HOST" "${RB[*]} \"set -eC; cat > $ROOT/binding-files.sha256\"" \
      < "$OUT/binding-files.sha256" > "$OUT/put-files.txt" 2>&1 || refuse 6 "writing binding-files.sha256 failed"
  ssh_live "$HOST" "${RB[*]} \"set -e; cd $ROOT/deploy; sha256sum $(printf '%s\n' "$FILES_SHA" | awk 'NF == 2 { printf "%s ", $2 }') $ROOT/$NAME.sbatch $ROOT/binding-files.sha256\"" \
      < /dev/null > "$OUT/remote-sha.txt" 2>&1 || refuse 6 "the remote sha256 failed; see remote-sha.txt"
  python3 -I -B -c '
import sys
files, out, sb, sbsha, fl, flsha = sys.argv[1:7]
want = {rel: sha for sha, rel in (l.split() for l in files.splitlines() if l.strip())}
want[sb] = sbsha
want[fl] = flsha
got = dict(reversed(l.split("  ", 1)) for l in open(out).read().splitlines())
sys.exit(0 if got == want else "remote digests differ: %s" % sorted(set(got.items()) ^ set(want.items()))[:4])' \
      "$FILES_SHA" "$OUT/remote-sha.txt" "$ROOT/$NAME.sbatch" "$SB_SHA" "$ROOT/binding-files.sha256" "$FL_SHA" \
      > "$OUT/remote-sha-check.txt" 2>&1 || refuse 7 "$(tail -1 "$OUT/remote-sha-check.txt")"
  kill -0 "$CAF" 2>/dev/null || refuse 3 "caffeinate (pid $CAF) is no longer running"
  # the CPU-balance gate (the director, 2026-12-05/06): iris in this submit's own session, right before sbatch; the
  # job's HELD node-h (LIMIT_S / 3600 x its #SBATCH -N) must fit within m3246's (Allocated - Charged) less a 20 node-h
  # reserve. A missing, duplicated or unparseable row refuses.
  ssh_live "$HOST" 'timeout 120 iris' < /dev/null > "$OUT/iris.txt" 2> "$OUT/iris.err" || refuse 6 "iris failed; see iris.err"
  python3 -I -B -c '
import re, sys
lines = open(sys.argv[1]).read().splitlines()
hdr = [l.split() for l in lines if l.split()[:1] == ["Project"]]
if hdr != [["Project", "Charged(user)", "Allocated(user)", "Charged", "Allocated"]]:
    sys.exit("iris has no single header Project Charged(user) Allocated(user) Charged Allocated")
rows = [l.split() for l in lines if l.split()[:1] == ["m3246"]]
num = r"\d+(\.\d+)?"
if len(rows) != 1 or len(rows[0]) != 5 or not all(re.fullmatch(num, x) for x in rows[0][1:]):
    sys.exit("iris has no single parseable m3246 row: %r" % rows)
charged, allocated = float(rows[0][3]), float(rows[0][4])
sb = open(sys.argv[3]).read().splitlines()
nodes = [l.split()[2] for l in sb if l.startswith("#SBATCH -N ") and len(l.split()) == 3]
if len(nodes) != 1 or not nodes[0].isdigit():
    sys.exit("the job script has no single #SBATCH -N <n> line")
held = int(sys.argv[2]) / 3600 * int(nodes[0])
left = allocated - charged
print("m3246 CPU: allocated %.1f, charged %.1f, remaining %.1f node-h; this job holds %.2f (limit x %s node(s)); reserve 20" % (allocated, charged, left, held, nodes[0]), flush=True)
sys.exit(0 if held <= left - 20 else "the job holds %.2f node-h > remaining %.1f - 20: STOP and report, no override" % (held, left))' \
      "$OUT/iris.txt" "$LIMIT_S" "$OUT/$NAME.sbatch" > "$OUT/cpu-balance.txt" 2>&1 || refuse 7 "cpu balance: $(tail -1 "$OUT/cpu-balance.txt")"
  echo "$(cat "$OUT/cpu-balance.txt")"
  squeue_fence -2                       # the fence again, immediately before the submission
  raw=$(ssh_live "$HOST" "${RB[*]} \"sbatch --parsable $ROOT/$NAME.sbatch\"" < /dev/null 2> "$OUT/submit.err") \
      || refuse 6 "the submission failed; see submit.err"
  [[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]] || refuse 6 "sbatch returned '$raw' (an unlogged fdb_a0n job refuses the next fence)"
  jid=${BASH_REMATCH[1]}
  echo "submitted job $jid"
  echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7 "job $jid is submitted but the log append failed: log it before any connect"
  echo "$jid" > "$OUT/jobid.txt"
  ;;
fetch)
  ssh_live "$HOST" "${RB[*]} \"sacct -X -n -P -j $JID -o JobID,JobName,State,ExitCode,ElapsedRaw,AllocTRES,QOS,Account,MaxRSS\"" \
      < /dev/null > "$OUT/sacct-job.txt" 2> "$OUT/sacct-job.err" || refuse 6 "sacct failed; see sacct-job.err"
  ssh_live "$HOST" "${RB[*]} \"sacct -n -P -j $JID -o JobID,MaxRSS,MaxVMSize,ElapsedRaw\"" \
      < /dev/null > "$OUT/sacct-steps.txt" 2> "$OUT/sacct-steps.err" || refuse 6 "sacct (steps) failed; see sacct-steps.err"
  for x in out err; do
    ssh_live "$HOST" "${RB[*]} \"test -d $ROOT && test ! -L $ROOT || exit 1; test -f $ROOT/job-$JID.$x && test ! -L $ROOT/job-$JID.$x || exit 1; cat $ROOT/job-$JID.$x\"" \
        < /dev/null > "$OUT/job.$x" 2> "$OUT/job-$x.err" || refuse 6 "the job's std$x could not be read; see job-$x.err"
  done
  grep '^\[STOP\]' "$OUT/job.out" > "$OUT/STOP-LINES.txt"
  if [ -s "$OUT/STOP-LINES.txt" ]; then
    echo "=== [STOP] lines for cov2d and the director, verbatim ==="; cat "$OUT/STOP-LINES.txt"
  fi
  # small files only: out/'s top-level regular files (never parts/, never a link)
  ssh_live "$HOST" "${RB[*]} \"test -d $ROOT/out && test ! -L $ROOT/out || exit 9; cd $ROOT/out || exit 9; \
      find . -maxdepth 1 -type f ! -name '*.npz' -print0 > $ROOT/fetch-list-$JID || exit 9; \
      tar --null -T $ROOT/fetch-list-$JID -cf -; trc=\\\$?; rm -f $ROOT/fetch-list-$JID; exit \\\$trc\"" \
      < /dev/null > "$OUT/out.tar" 2> "$OUT/tar.err" || refuse 6 "the tar failed; see tar.err"
  mkdir -m 700 "$OUT/out" || refuse 3 "OUT/out"
  python3 -I -B -c '
import os, sys, tarfile
dest = sys.argv[2]
with tarfile.open(sys.argv[1]) as t:
    for m in t.getmembers():
        n = m.name[2:] if m.name.startswith("./") else None      # "./" + one plain component
        if n is None or not m.isreg() or not n or "/" in n or n.startswith(".") or n.endswith(".npz") \
                or not os.path.realpath(os.path.join(dest, n)).startswith(os.path.realpath(dest) + os.sep):
            sys.exit("REFUSED: tar member %r" % m.name)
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
    refuse 8 "the job STOPped; send OUT/STOP-LINES.txt to cov2d and the director now, verbatim, and touch nothing on NERSC"
  fi
  python3 -I -B -c '
import sys
rows = [l.split("|") for l in open(sys.argv[1]).read().splitlines() if l.strip()]
ok = len(rows) == 1 and len(rows[0]) == 9 and rows[0][0] == sys.argv[2] and rows[0][1] == sys.argv[3] \
    and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0" and rows[0][6] == "debug" and rows[0][7] == "m3246"
sys.exit(0 if ok else 1)' "$OUT/sacct-job.txt" "$JID" "$NAME" || refuse 7 "job $JID is not one COMPLETED 0:0 debug m3246 $NAME row: $(head -3 "$OUT/sacct-job.txt")"
  (cd "$OUT/out" && python3 -I -B -c '
import hashlib, json, os, re, sys
need = ["a0n-recompute.jsonl", "preflight.json", "atime.json", "fence-trips.log"]
bad, ok = [], set()
for line in open("SHA256SUMS").read().splitlines():
    want, name = line.split("  ", 1)
    if "/" in name or name in ("", ".", "..") or not re.fullmatch(r"[0-9a-f]{64}", want):
        bad.append("SHA256SUMS row %r" % line); continue
    if not os.path.isfile(name):
        bad.append("missing " + name); continue
    if hashlib.sha256(open(name, "rb").read()).hexdigest() != want:
        bad.append("differs " + name)
    else:
        ok.add(name)
bad += ["unverified " + n for n in need if n not in ok]
if not bad:
    pf = json.load(open("preflight.json"))
    if not isinstance(pf, dict) or pf.get("job") != sys.argv[1]:
        bad.append("preflight.json job %r is not %s" % (pf.get("job") if isinstance(pf, dict) else pf, sys.argv[1]))
    if open("fence-trips.log").read():
        bad.append("fence-trips.log is not empty")
    rows = [json.loads(l) for l in open("a0n-recompute.jsonl").read().splitlines()]
    summ = [r for r in rows if r.get("row") == "summary"]
    res = [l for l in open(sys.argv[2]).read().splitlines() if l.startswith("RESULT ")]
    if len(summ) != 1 or len(res) != 1 or res[0].split()[1] != summ[0]["result"] or summ[0]["result"] not in ("ok", "fail"):
        bad.append("the RESULT line and the summary do not agree on ok or fail: %r %r" % (res, summ))
print("\n".join(bad) or "RESULT EVIDENCE OK (%d verified)" % len(ok))
sys.exit(1 if bad else 0)' "$JID" "$OUT/job.out" > ../result-check.txt 2>&1) || refuse 7 "the result: $(head -3 "$OUT/result-check.txt")"
  cat "$OUT/result-check.txt"
  ;;
esac
date -u +%FT%TZ > "$OUT/end_utc.txt"
echo "$NAME $MODE OK: $(cat "$OUT/start_utc.txt") to $(cat "$OUT/end_utc.txt")"
exit 0
