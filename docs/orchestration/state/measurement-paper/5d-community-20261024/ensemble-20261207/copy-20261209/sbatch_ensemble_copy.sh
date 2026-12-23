#!/bin/bash
# ENSEMBLE §7 item 3: the job script of the class copy, submitted by copy_login.sh as an xfer-QOS job:
#   sbatch ... sbatch_ensemble_copy.sh <PW> <M> <class> list
#   sbatch ... sbatch_ensemble_copy.sh <PW> <M> <class> copy <list sha256>
#   sbatch ... sbatch_ensemble_copy.sh <PW> <M> <class> hpss <list sha256> <sums sha256>
# PW is this phase's new directory, $CR/<class>/<mode>. It checks the deploy (the clone at M, porcelain empty, the bound
# blobs) and reads the class's row of copy-specs.json (copy_spec.py), then runs one phase:
#   list: ensemble_copy_list.py on the pscratch stage, against the class verifier's pinned report, to PW/list.tsv
#         (numpy: see below); a `files` row (no class verifier) passes no receipts: its pinned files are the list;
#   copy: ensemble_copy.py from the stage to $DEST_PARENT/<dest_name> on CFS, against $CR/<class>/list/list.tsv at the
#         GO's sha; then COPY.SHA256SUMS and COPY-RECORD.json are copied back to PW (pscratch) at the digests the copy
#         printed, so that the fetch and the next login never read CFS;
#   hpss: ensemble_hpss.sh, filled here from the row, the GO's two shas and the bound code digests, into PW/job/.
# CFS is read and written only here, inside the job: an xfer node (login06 class: RECEIPT-20260820-oi50-hashverify.md).
# cov2d ruled xfer x CFS allowed (2026-12-09 fence review): a write to a NEW dir and a read-back of that same copy, both
# unprotected; no protected path is read. Writes on pscratch only under PW. Not under set -u.
# --- environment-bound constants (the test rewrites only this block)
PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
DEST_PARENT=/global/cfs/cdirs/m3246/josephrb/ensemble-copy-20261209   # NOT .../josephrb, which is ABOVE protected paths
# --- end of the block
PW=$1; M=$2; C=$3; MODE=$4; LSHA=$5; SSHA=$6
CR=${PW%/*/*}
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209
W=$PW/deploy/wrapper
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }
echo "host=$(hostname) node=$SLURMD_NODENAME job=$SLURM_JOB_ID class=$C mode=$MODE start=$(date -u +%FT%TZ)"
[ -n "$SLURM_JOB_ID" ] || stop "not inside a Slurm job"
case "$MODE" in
  list) [ "$#" -eq 4 ] || stop "usage: <PW> <M> <class> list" ;;
  copy) [ "$#" -eq 5 ] || stop "usage: <PW> <M> <class> copy <list sha256>" ;;
  hpss) [ "$#" -eq 6 ] || stop "usage: <PW> <M> <class> hpss <list sha256> <sums sha256>" ;;
  *) stop "mode must be list, copy or hpss" ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || stop "M is not 40 hex"
[[ $C =~ ^[a-z][a-z0-9_-]{0,40}$ ]] || stop "the class is not a class name"
[ "$PW" = "$CR/$C/$MODE" ] || stop "PW $PW is not <root>/$C/$MODE"
[ "$MODE" = list ] || [[ $LSHA =~ ^[0-9a-f]{64}$ ]] || stop "the list sha256 is not 64 hex"
[ "$MODE" != hpss ] || [[ $SSHA =~ ^[0-9a-f]{64}$ ]] || stop "the sums sha256 is not 64 hex"
set -o noclobber                  # every file this job writes under PW is new
pdir() { [ -L "$1" ] && stop "$1 is a symlink"; [ -d "$1" ] || stop "$1 is not a directory"; }     # -L first
pfile() { [ -L "$1" ] && stop "$1 is a symlink"; [ -f "$1" ] || stop "$1 is not a regular file"; }
for d in "$CR" "$CR/$C" "$PW"; do pdir "$d"; done
h=$(git -C "$W" rev-parse HEAD) || stop "git rev-parse"; st=$(git -C "$W" status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
[ -s "$PW/bound.sha256" ] || stop "no bound blobs"
pfile "$PW/bound.sha256"
# exactly the nine bound files, each once (a shortened or padded bound.sha256 refuses before sha256sum -c)
BOUND_NAMES="docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/class-verifier-20261209/ensemble_class_verify.py \
$HERE/copy-specs.json $HERE/copy_spec.py $HERE/ensemble_copy.py $HERE/ensemble_copy_list.py $HERE/ensemble_hpss.py \
$HERE/ensemble_hpss.sh $HERE/sbatch_ensemble_copy.sh nd-unfolding/ensemble/ensemble_common.py"
got=$(awk 'NF == 2 && $1 ~ /^[0-9a-f]+$/ && length($1) == 64 {print $2; next} {print "MALFORMED"}' "$PW/bound.sha256" \
      | LC_ALL=C sort | tr '\n' ' ') || stop "reading bound.sha256"
[ "$got" = "$(printf '%s\n' $BOUND_NAMES | LC_ALL=C sort | tr '\n' ' ')" ] || stop "bound.sha256 does not list exactly the 9 bound files"
(cd "$W" && sha256sum -c --quiet "$PW/bound.sha256") || stop "bound blobs differ"
SPECS_SHA=$(awk -v f="$HERE/copy-specs.json" '$2 == f {print $1}' "$PW/bound.sha256") || stop "reading the specs digest"
[[ $SPECS_SHA =~ ^[0-9a-f]{64}$ ]] || stop "no bound digest for copy-specs.json"
[ -x "$PY" ] || stop "no $PY"
spec=$("$PY" -I -B -S "$W/$HERE/copy_spec.py" "$W/$HERE/copy-specs.json" "$C" "${CR%/*}") || stop "the class row (copy_spec.py)"
S_layout=; S_stage=; S_root=; S_manifest=; S_manifest_sha256=; S_report=; S_report_sha256=; S_repeats=; S_repeats_sha256=
S_dest_name=; S_cap_bytes=; S_hpss_dir=; S_archive_name=; S_files_list_sha256=
while IFS= read -r line; do
  [[ $line =~ ^S_[a-z0-9_]+=[A-Za-z0-9._/:+-]*$ ]] || stop "an unsafe spec line: $line"
  eval "$line"
done <<< "$spec"
echo "$spec"
pin() { awk -v f="$HERE/$1" '$2 == f {print $1}' "$PW/bound.sha256"; }
out=$PW/$MODE
# child CMD...: run CMD with stderr to a NEW $out.err and stdout teed to a NEW $out.out (both under noclobber); $last is
# the child's last stdout line taken from its OWN stream, never the log reopened by path after it exits (s7.3 read 3,
# BLOCKER: a replaced or appended log cannot supply the verdict line); $rc is the child's status (pipefail)
child() {
  exec 3> "$out.out" || stop "cannot create a new $out.out"     # a planted log STOPs (rc 2) before the phase runs
  last=$(set -o pipefail; "$@" 2> "$out.err" | tee /dev/fd/3 | tail -n 1)
  rc=$?
  # the log must still be the file created on fd 3, and end in the child's own last line: a replaced or appended log
  # STOPS (read 3, BLOCKER; the director's STOP-test rule). Opened O_NOFOLLOW and held to fd 3's identity first.
  "$PY" -I -S -c '
import os, stat, sys
path, last = sys.argv[1], sys.argv[2]
a = os.fstat(3)
try:
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
except OSError as e:
    sys.exit("the phase log %s: %s" % (path, e))
b = os.fstat(fd)
if not stat.S_ISREG(b.st_mode) or (a.st_ino, a.st_dev) != (b.st_ino, b.st_dev):
    sys.exit("the phase log %s was replaced" % path)
data = b""
while True:
    c = os.read(fd, 1 << 16)
    if not c:
        break
    data += c
body = data[:-1] if data.endswith(b"\n") else data   # as tail -n 1 then $(...): LF lines, bytes, NULs dropped
if body.rsplit(b"\n", 1)[-1].replace(b"\0", b"") != os.fsencode(last):    # read 4: bytes, never decoded text
    sys.exit("the phase log %s does not end in the line its phase printed" % path)
' "$out.out" "$last" || stop "the phase log check failed (read 3, BLOCKER)"
  exec 3>&-
}
case "$MODE" in
  list)
    # the list builder imports the class verifier, which needs numpy: this python runs WITHOUT -S (its own
    # site-packages), still isolated (-I); the import is checked first and its version recorded
    npv=$("$PY" -I -B -c 'import numpy; print(numpy.__version__)') || stop "$PY cannot import numpy"
    echo "numpy $npv"
    rep=()
    [ -n "$S_repeats" ] && rep=(--repeats "$S_repeats" --expect-repeats-sha256 "$S_repeats_sha256")
    rec=(--manifest "$S_manifest" --expect-manifest-sha256 "$S_manifest_sha256" --report "$S_report" \
         --expect-report-sha256 "$S_report_sha256")
    [ "$S_layout" = files ] && rec=()      # a files row pins its files, not a class verifier's receipts
    child "$PY" -I -B "$W/$HERE/ensemble_copy_list.py" --class "$C" --layout "$S_layout" --specs "$W/$HERE/copy-specs.json" --expect-specs-sha256 "$SPECS_SHA" --stage-root "${CR%/*}" --stage "$S_stage" --root "$S_root" \
      ${rec[@]+"${rec[@]}"} ${rep[@]+"${rep[@]}"} --out "$PW/list.tsv"
    # the list's digest is the one ensemble_copy_list.py printed for the bytes it wrote (read 2, MAJOR): never
    # PW/list.tsv hashed by path; the line itself comes from the lister's own stdout (read 3, BLOCKER)
    lastl=$last
    if [ "$rc" -eq 0 ]; then
      [[ $lastl =~ ^ENS-COPY-LIST\ (.+)\ rows=[0-9]+\ sha256=([0-9a-f]{64})$ ]] && [ "${BASH_REMATCH[1]}" = "$PW/list.tsv" ] \
        || stop "list rc 0 without its ENS-COPY-LIST line for $PW/list.tsv"
      echo "${BASH_REMATCH[2]}  $PW/list.tsv"
    fi ;;
  copy)
    L=$CR/$C/list/list.tsv
    pdir "$CR/$C/list"; pfile "$L"
    # the list's sha256 is checked by ensemble_copy.py (--expect-list-sha256 "$LSHA"), on the bytes it read through the
    # list directory's descriptor; the shell no longer re-reads it by path first (s7.3 read 1, BLOCKER 4)
    # a files row's list is the row's canonical list: no other list may be copied, whatever the GO names (read 1 M1)
    [ "$S_layout" != files ] || [ "$LSHA" = "$S_files_list_sha256" ] \
      || stop "the GO's list $LSHA is not the files row's canonical list $S_files_list_sha256"
    # ensemble_copy.py makes DEST_PARENT when absent (one mkdir, never -p, through its parent's descriptor), then lstats
    # it and requires it to be its own realpath: no shell mkdir resolves its ancestors by path (read 1, BLOCKER 2)
    child "$PY" -I -B -S "$W/$HERE/ensemble_copy.py" --stage "$S_stage" --list "$L" --expect-list-sha256 "$LSHA" \
      --dest-parent "$DEST_PARENT" --dest-name "$S_dest_name" --cap-bytes "$S_cap_bytes" --record-dir "$PW"
    echo "copy rc=$rc: $last"
    if [ "$rc" -eq 0 ]; then
      # the WHOLE canonical line, from the copy's own stdout (read 3, BLOCKER): no trailing junk, no repeated field
      [[ $last =~ ^ENS-COPY\ DONE\ files=[0-9]+\ bytes=[0-9]+\ sums_sha256=([0-9a-f]{64})\ record_sha256=([0-9a-f]{64})\ atime_moved=[0-9]+$ ]] \
        || stop "copy rc 0 without a canonical DONE line"
      # ensemble_copy.py wrote both records into PW (--record-dir) and re-hashed them there through its keyed
      # descriptor (read 2, B2): the job prints those digests and reads neither record by path
      echo "${BASH_REMATCH[1]}  $PW/COPY.SHA256SUMS"
      echo "${BASH_REMATCH[2]}  $PW/COPY-RECORD.json"
    fi ;;
  hpss)
    L=$CR/$C/list/list.tsv
    pdir "$CR/$C/list"; pfile "$L"; pdir "$CR/$C/copy"; pfile "$CR/$C/copy/COPY.SHA256SUMS"
    s=$(sha256sum < "$L") || stop "cannot hash $L"
    [ "${s%% *}" = "$LSHA" ] || stop "$L is ${s%% *}, not the GO's $LSHA"
    s=$(sha256sum < "$CR/$C/copy/COPY.SHA256SUMS") || stop "cannot hash the copy phase's COPY.SHA256SUMS"
    [ "${s%% *}" = "$SSHA" ] || stop "the copy phase's COPY.SHA256SUMS is ${s%% *}, not the GO's $SSHA"
    hp=$(pin ensemble_hpss.py); cp_=$(pin ensemble_copy.py)
    [[ $hp =~ ^[0-9a-f]{64}$ ]] && [[ $cp_ =~ ^[0-9a-f]{64}$ ]] || stop "the bound code digests"
    F=$PW/job/ensemble_hpss.sh
    n=0
    while IFS= read -r line || [ -n "$line" ]; do
      case "$line" in
        DEST=__DEST__) line="DEST=$DEST_PARENT/$S_dest_name"; n=$((n + 1)) ;;
        LIST=__LIST__) line="LIST=$L"; n=$((n + 1)) ;;
        LIST_SHA=__LIST_SHA__) line="LIST_SHA=$LSHA"; n=$((n + 1)) ;;
        SUMS_SHA=__SUMS_SHA__) line="SUMS_SHA=$SSHA"; n=$((n + 1)) ;;
        H=__HPSS_DIR__) line="H=$S_hpss_dir"; n=$((n + 1)) ;;
        R=__ARCHIVE_NAME__) line="R=$S_archive_name"; n=$((n + 1)) ;;
        LANE=__LANE__) line="LANE=$PW/lane"; n=$((n + 1)) ;;
        PY=__PY__) line="PY=$PY"; n=$((n + 1)) ;;
        CODE=__CODE_DIR__) line="CODE=$W/$HERE"; n=$((n + 1)) ;;
        HPSS_PY_SHA=__HPSS_PY_SHA__) line="HPSS_PY_SHA=$hp"; n=$((n + 1)) ;;
        COPY_PY_SHA=__COPY_PY_SHA__) line="COPY_PY_SHA=$cp_"; n=$((n + 1)) ;;
      esac
      printf '%s\n' "$line"
    done < "$W/$HERE/ensemble_hpss.sh" > "$F" || stop "fill ensemble_hpss.sh"
    [ "$n" -eq 11 ] || stop "filled $n of the 11 launcher values"
    sha256sum "$F"
    bash "$F" > "$out.out" 2>&1
    rc=$?
    tail -n 1 "$out.out" ;;
esac
echo "$MODE rc=$rc"
echo "end=$(date -u +%FT%TZ)"
exit $rc
