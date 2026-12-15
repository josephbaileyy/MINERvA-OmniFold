#!/bin/bash
# The stage0fetch send step (saul), sent on stdin by connect_tapestage.sh as `bash -s send` in fetch mode, after the
# fetch step. Read-only. Its stdout is ONE pax tar stream and nothing else: RECEIPT.json, SHA256SUMS and exactly the
# staged files SHA256SUMS lists (no directory entries, no .REFUSED set-asides) under TOP, which the laptop's pinned
# receiver (recv_stage0.py) reads. Every message goes to stderr. It sends only after the stager's RECEIPT.json has
# exactly one "verdict" key, at the top level, PASS or PARTIAL, and no \u escape anywhere (the stager's ASCII
# json.dumps never writes one; an escaped key could hide the real verdict). The launcher runs it under env -i (no
# BASH_ENV, TAR_OPTIONS or exported function reaches it); TAR_OPTIONS is also unset here, and a failed unset (a
# readonly variable) STOPs. SHA256SUMS is read ONCE: the rows checked are the rows sent. `send2` sends RUN 2's TOP,
# whose groups are rpd and rb; `send3` RUN 3's TOP (ONE group, g5) and `send3h` its fallback's (ONE group, g5h): for a
# one-group run G2 is G1. Not under set -u.
[ "$#" -eq 1 ] || { echo "STOP usage: send | send2 | send3 | send3h" >&2; exit 2; }
clear_slurm_env() {   # read 6 (D01): the package's ONE clearing of the Slurm client environment, the same text in each script
  cleared=
  for v in $(compgen -e SBATCH_) $(compgen -e SLURM_) $(compgen -e SQUEUE_) $(compgen -e SACCT_) $(compgen -e SCANCEL_) $(compgen -e SCONTROL_); do
    cleared="$cleared $v"; unset "$v"
  done
}
clear_slurm_env
TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212
# D01 (2026-12-13): run 2's TOP renamed; the 05:17Z TOP ensemble-stage0fetch2-20261212 stays as evidence
TOP2=/pscratch/sd/j/josephrb/ensemble-stage0fetch2r-20261213
TOP3=/pscratch/sd/j/josephrb/ensemble-stage0fetch3-20261213
TOP3H=/pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213
case "$1" in
  send) G1=s0; G2=a3 ;;
  send2) TOP=$TOP2; G1=rpd; G2=rb ;;
  send3) TOP=$TOP3; G1=g5; G2=g5 ;;
  send3h) TOP=$TOP3H; G1=g5h; G2=g5h ;;
  *) echo "STOP usage: send | send2 | send3 | send3h" >&2; exit 2 ;;
esac
unset TAR_OPTIONS 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }
[ -d "$TOP" ] && [ ! -L "$TOP" ] || { echo "STOP no $TOP" >&2; exit 2; }
for f in RECEIPT.json SHA256SUMS "$G1" "$G2"; do
  [ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] || { echo "STOP $TOP/$f is missing or a link" >&2; exit 2; }
done
nv=$(grep -c -F '"verdict"' "$TOP/RECEIPT.json"); rc=$?
[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \"verdict\" lines, not 1 (grep rc $rc)" >&2; exit 2; }
grep -q -x -E ' "verdict": "(PASS|PARTIAL)",?' "$TOP/RECEIPT.json" || { echo "STOP the receipt is not PASS or PARTIAL" >&2; exit 2; }
grep -q -F '\u' "$TOP/RECEIPT.json"; rc=$?
[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a \\u escape (grep rc $rc)" >&2; exit 2; }
cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }
PTOP=$(pwd -P) || { echo "STOP pwd" >&2; exit 2; }
sums=$(cat SHA256SUMS) || { echo "STOP cannot read SHA256SUMS" >&2; exit 2; }
files=()
if [ -z "$sums" ]; then
  # read 3: a run that staged no file (every one unstaged) is a PARTIAL with an EMPTY SHA256SUMS (0 bytes): the
  # receipt and the empty sums are sent, so the receiver records the PARTIAL. Under any other verdict, or with blank
  # lines in it, an empty SHA256SUMS refuses.
  [ ! -s SHA256SUMS ] || { echo "STOP SHA256SUMS holds only blank lines" >&2; exit 2; }
  grep -q -x -E ' "verdict": "PARTIAL",?' RECEIPT.json || { echo "STOP SHA256SUMS is empty and the receipt is not PARTIAL" >&2; exit 2; }
else
  printf '%s\n' "$sums" | grep -q -v -x -E "[0-9a-f]{64}  ($G1|$G2)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*"; rc=$?
  [ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row (grep rc $rc)" >&2; exit 2; }
  list=$(printf '%s\n' "$sums" | cut -c67-) || { echo "STOP cut" >&2; exit 2; }
  while IFS= read -r f; do
    [ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }
    [ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }
    files+=("$f")
  done <<< "$list"
fi
echo "host=$(hostname) send start=$(date -u +%FT%TZ) files=${#files[@]}" >&2
tar -cf - --format=pax RECEIPT.json SHA256SUMS "${files[@]}"
rc=$?
echo "send end=$(date -u +%FT%TZ) tar rc=$rc" >&2
exit $rc
