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
# one-group run G2 is G1. Run 3's two senders are also bound to their tables' pins (read 7). Read 8: the verdict is
# the top-level one, found by a bracket-depth scan (a nested "verdict" key does not count); RECEIPT.json and SHA256SUMS
# must be regular files; SHA256SUMS's bytes must be exactly the rows checked (no blank row the shell would strip); and
# tar never recurses (a directory swapped in after the checks is sent as an empty entry, which the receiver refuses).
# Not under set -u.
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
# read 7 (BLOCKER): run 3's two tables' pinned rows, "<sha256>  <dest>", one per member, for send3 and send3h.
# --- PINS (written by make_tapestage.py; its --check fails on any drift)
PINS3='8ff4e5e6824f3ba76d292d4bd56eeffd41f0007b83a5e6d777d76a4e0a4f0257  g5/gen5d/genie_cv_xsec5d.npz
12ae97d529adc4736f02ec881f5d957f675af0b2e208f54f65a86a103cb77aec  g5/gen5d/genie_mec_xsec5d.npz
b183fccaf620b798cf068a2e039578332fbcdc945399678f72e974420dca96fc  g5/gen5d/gibuu_cv_xsec5d.npz
3f4c7c6f575fb73d19cdff7586c37ccddd81264f65fadd07fa134f9a91e6953a  g5/gen5d/nuwro_cv_xsec5d.npz
cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2  g5/gen5d_fluxfix/genie_cv_xsec5d_full.npz'
PINS3H='8ff4e5e6824f3ba76d292d4bd56eeffd41f0007b83a5e6d777d76a4e0a4f0257  g5h/gen5d/genie_cv_xsec5d.npz
12ae97d529adc4736f02ec881f5d957f675af0b2e208f54f65a86a103cb77aec  g5h/gen5d/genie_mec_xsec5d.npz
b183fccaf620b798cf068a2e039578332fbcdc945399678f72e974420dca96fc  g5h/gen5d/gibuu_cv_xsec5d.npz
3f4c7c6f575fb73d19cdff7586c37ccddd81264f65fadd07fa134f9a91e6953a  g5h/gen5d/nuwro_cv_xsec5d.npz
cfa42210dfe9cadc8e9460333316a639bd719c9ae52ab1144be900372a9adcc2  g5h/gen5d_fluxfix/genie_cv_xsec5d_full.npz'
# --- end PINS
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
for f in RECEIPT.json SHA256SUMS; do   # read 8 (BLOCKER a)
  [ -f "$TOP/$f" ] || { echo "STOP $TOP/$f is not a regular file" >&2; exit 2; }
done
nv=$(grep -c -F '"verdict"' "$TOP/RECEIPT.json"); rc=$?
[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \"verdict\" lines, not 1 (grep rc $rc)" >&2; exit 2; }
grep -q -F '\u' "$TOP/RECEIPT.json"; rc=$?
[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a \\u escape (grep rc $rc)" >&2; exit 2; }
# read 8 (BLOCKER c): the verdict key at bracket depth 1 (directly in the top-level object), outside any string. The
# scan tracks strings and their backslash escapes; the line must also be the stager's own form of it (indent 1).
verdict=$(awk 'BEGIN { d = 0; s = 0; e = 0; n = 0; v = "" }
  { if (!s && d == 1 && match($0, /^ "verdict": "(PASS|PARTIAL)",?$/)) { n++; v = $0; sub(/^ "verdict": "/, "", v); sub(/",?$/, "", v) }
    for (i = 1; i <= length($0); i++) { c = substr($0, i, 1)
      if (s) { if (e) e = 0; else if (c == "\\") e = 1; else if (c == "\"") s = 0 }
      else if (c == "\"") s = 1; else if (c == "{" || c == "[") d++; else if (c == "}" || c == "]") d-- } }
  END { if (n == 1 && d == 0 && !s) print v }' "$TOP/RECEIPT.json")
[ "$verdict" = PASS ] || [ "$verdict" = PARTIAL ] || { echo "STOP the receipt's top-level verdict is not PASS or PARTIAL" >&2; exit 2; }
cd "$TOP" || { echo "STOP cd $TOP" >&2; exit 2; }
PTOP=$(pwd -P) || { echo "STOP pwd" >&2; exit 2; }
sums=$(cat SHA256SUMS) || { echo "STOP cannot read SHA256SUMS" >&2; exit 2; }
files=()
if [ -z "$sums" ]; then
  # read 3: a run that staged no file (every one unstaged) is a PARTIAL with an EMPTY SHA256SUMS (0 bytes): the
  # receipt and the empty sums are sent, so the receiver records the PARTIAL. Under any other verdict, or with blank
  # lines in it, an empty SHA256SUMS refuses.
  [ ! -s SHA256SUMS ] || { echo "STOP SHA256SUMS holds only blank lines" >&2; exit 2; }
  [ "$verdict" = PARTIAL ] || { echo "STOP SHA256SUMS is empty and the receipt is not PARTIAL" >&2; exit 2; }
else
  printf '%s\n' "$sums" | grep -q -v -x -E "[0-9a-f]{64}  ($G1|$G2)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*"; rc=$?
  [ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row (grep rc $rc)" >&2; exit 2; }
  # read 8 (BLOCKER b): the shell strips trailing newlines from $(cat); tar sends the file. Its bytes must be the rows.
  printf '%s\n' "$sums" | cmp -s - SHA256SUMS || { echo "STOP SHA256SUMS is not exactly its checked rows (a blank row?)" >&2; exit 2; }
  list=$(printf '%s\n' "$sums" | cut -c67-) || { echo "STOP cut" >&2; exit 2; }
  while IFS= read -r f; do
    [ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }
    [ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }
    files+=("$f")
  done <<< "$list"
fi
if [ "$1" = send3 ] || [ "$1" = send3h ]; then
  # read 7 (BLOCKER): run 3's senders are bound to their own table. Every SHA256SUMS row must be one of that table's
  # pinned rows (sha256 and dest), no row twice. g5h, a stream group whose every member must arrive, also needs a PASS
  # receipt and ALL of its pinned rows. Then every listed file is re-hashed here, before anything is sent (the
  # receiver still checks every byte it gets).
  case "$1" in send3) pins=$PINS3 ;; *) pins=$PINS3H ;; esac
  [ -n "$pins" ] || { echo "STOP no table pins for $1" >&2; exit 2; }
  if [ -n "$sums" ]; then
    printf '%s\n' "$sums" | grep -q -v -x -F -e "$pins"; rc=$?
    [ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a row that is not one of the $1 table's pins (grep rc $rc)" >&2; exit 2; }
    [ -z "$(printf '%s\n' "$sums" | sort | uniq -d)" ] || { echo "STOP SHA256SUMS lists a row twice" >&2; exit 2; }
  fi
  if [ "$1" = send3h ]; then
    [ "$verdict" = PASS ] || { echo "STOP send3h needs a PASS receipt (every g5h member must arrive)" >&2; exit 2; }
    [ "$(printf '%s\n' "$sums" | sort)" = "$(printf '%s\n' "$pins" | sort)" ] || { echo "STOP send3h: SHA256SUMS is not exactly the table's pinned members" >&2; exit 2; }
  fi
  if [ -n "$sums" ]; then
    command -v sha256sum > /dev/null || { echo "STOP no sha256sum" >&2; exit 2; }
    printf '%s\n' "$sums" | sha256sum -c --strict --quiet - >&2 || { echo "STOP a staged file is not its pinned sha256 (sha256sum -c)" >&2; exit 2; }
  fi
fi
echo "host=$(hostname) send start=$(date -u +%FT%TZ) files=${#files[@]}" >&2
tar -cf - --format=pax --no-recursion RECEIPT.json SHA256SUMS "${files[@]}"
rc=$?
echo "send end=$(date -u +%FT%TZ) tar rc=$rc" >&2
exit $rc
