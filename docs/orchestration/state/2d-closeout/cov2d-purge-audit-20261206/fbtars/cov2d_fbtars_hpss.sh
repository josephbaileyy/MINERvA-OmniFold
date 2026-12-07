#!/bin/bash
# cov2d: a durable second copy on HPSS of IBUCOV-F fetch-bulk's 4 raw transport tars (the director, 2026-12-07).
# The tars are LOCAL files (~/ibucov-data/connects/fetch-bulk-20261206T235621Z/tar/, 89 MB); nothing on pscratch or CFS
# is read or written, so no protected path is involved. Runs only on the director's GO for this script's sha, inside
# cov2d's held window.
# usage: cov2d_fbtars_hpss.sh <sha256 of this script named in the GO> <cov2d window token> [--check-only]
#
# LOCAL (before any connect; a failure exits 9, nothing written to HPSS):
#   gates: the GO sha is this file's; /usr/bin/ssh; AC power; the held window's token; the NERSC cert >= 1800 s.
#   records: tars.tsv at tier3's receipt commit and SHA256SUMS at f710ad58, each read from git and pinned by its blob id.
#   members: each <jid>.tar is a regular file (not a link) whose size and sha256 equal BOTH records.
#   bundle: one GNU-format tar of the 4 (names fetch-bulk-20261206T235621Z/<jid>.tar, uid/gid 0, mode 0644, the file's
#   mtime), written to OUT; read back with tarfile and every member re-hashed against the records; its size and sha256
#   recorded. --check-only stops after the member checks (no OUT, no bundle, no connect).
# REMOTE (saul login node; each ssh call under a local wall):
#   1 prep (exit 9 on failure): hsi/hpssquota present; hpssquota: used + bundle size fits the quota; hsi mkdir -p H;
#     H holds none of the names; a stdin put/get pilot round trip, removed after.
#   2 put: the bundle on stdin into `hsi put - : H/R.tar.part`.
#   3 hashcreate + hashverify of the part.
#   4 read-back: `hsi get -` of the part to a local file; cmp with the bundle and its sha256 must be equal.
#   5 a standard reader: on the login node, `hsi get - | tar -tvf -` (GNU tar); names, sizes and order must equal the
#     bundle's.
#   6 only when 2-5 all pass: `hsi mv` part -> H/R.tar, then `hsi ls -l` and hpssquota; "listed" only when one ls row
#     names the final file with the bundle's size and the remote script reached its end marker.
# Every hsi/hpssquota/tar call in a script fed to `bash -s` reads /dev/null (only the pilot put reads its own file), so
#   no remote tool can consume the rest of the script from ssh's stdin (the director's review, 2026-12-07).
# Exit 0 = archived, verified and renamed; 9 = stopped before writing to HPSS; 1 = stopped or failed after (the part
# name is left for a human).
set -u
set -o noclobber
export LC_ALL=C COPYFILE_DISABLE=1
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
SRC=/Users/josephbailey/ibucov-data/connects/fetch-bulk-20261206T235621Z/tar
OUTROOT=/Users/josephbailey/cov2d-data/fbtars
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
REPO=/Users/josephbailey/local-research/MINERvA-OmniFold
PMSET=pmset
# --- end of the block
HOST=saul.nersc.gov
H=/home/j/josephrb/ibucovf-fetchbulk-tars-20261206
R=fetch-bulk-tars-20261206T235621Z
JIDS="62744020 62744027 62744035 62744044"
RD=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128/receipts/connects-20261206/fetch-bulk-20261206T235621Z
C_TSV=2cd97bc8282da944985bf26bbc2c85cecef80a83     # tier3's receipt commit (#1785): tars.tsv
TSV_BLOB=ce212a3e8b51c165c70787abcfbdefe64822030a
C_SUMS=f710ad583d6fe13d6b6fbacbb6fbd594a455cf86    # the OUT committed unread: SHA256SUMS with the tar lines
SUMS_BLOB=a49fc8479cfecf3f8dfd5b038d05bc7173170c8d
PY=/usr/bin/python3

stop() { echo "STOP (nothing written to HPSS): $*"; exit 9; }
[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } || stop "usage: <sha> <token> [--check-only]"
GOSHA=$1; TOKEN=$2; FLAG=${3:-}
[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] || stop "the GO sha is not 64 hex"
[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] || stop "the token is not a cov2d ack token"
SELF=$(cd "$(dirname "$0")" && pwd -P)/$(basename "$0") || stop "script path"
s=$(shasum -a 256 "$SELF") || stop "cannot hash the script"
[ "${s%% *}" = "$GOSHA" ] || stop "the script is ${s%% *}, not the GO's $GOSHA"
[ -x "$SSH" ] || stop "no $SSH"
batt=$("$PMSET" -g batt) || stop "pmset failed"
case "$batt" in "Now drawing from 'AC Power'"*) ;; *) stop "not on AC power" ;; esac
[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || stop "no held cov2d window with token $TOKEN"
end=$(TZ=UTC ssh-keygen -L -f "$CERT" 2>/dev/null | sed -n 's/^ *Valid: from [^ ]* to \([0-9T:-]*\)$/\1/p')
[[ "$end" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$ ]] || stop "the NERSC cert could not be read"
left=$(( $(TZ=UTC date -j -f %Y-%m-%dT%H:%M:%S "$end" +%s) - $(date -u +%s) ))
[ "$left" -ge 1800 ] || stop "the NERSC cert has $left s left, under 1800"

# the records, from git, pinned by blob id
for x in "$C_TSV:$RD/tars.tsv:$TSV_BLOB" "$C_SUMS:$RD/SHA256SUMS:$SUMS_BLOB"; do
  IFS=: read -r c p b <<< "$x"
  got=$(git -C "$REPO" rev-parse --verify -q "$c:$p") || stop "git cannot resolve $c:$p"
  [ "$got" = "$b" ] || stop "$c:$p is blob $got, not $b"
done
TSV=$(git -C "$REPO" show "$C_TSV:$RD/tars.tsv") || stop "git show tars.tsv"
SUMS=$(git -C "$REPO" show "$C_SUMS:$RD/SHA256SUMS") || stop "git show SHA256SUMS"

# the members: regular, not a link, size and sha256 equal both records
MAN=""
for j in $JIDS; do
  f=$SRC/$j.tar
  [ -f "$f" ] && [ ! -L "$f" ] || stop "$f is not a regular file"
  sz=$(stat -f %z "$f") || stop "stat $f"
  sh=$(shasum -a 256 "$f") || stop "hash $f"; sh=${sh%% *}
  rows=$(printf '%s\n' "$TSV" | awk -F'\t' -v n="OUT/tar/$j.tar" '$1 == n' | wc -l | tr -d ' ')
  [ "$rows" = 1 ] || stop "tars.tsv has $rows rows for $j"
  t=$(printf '%s\n' "$TSV" | awk -F'\t' -v n="OUT/tar/$j.tar" '$1 == n {print $2" "$3}')
  [ "$t" = "$sz $sh" ] || stop "$j.tar is $sz $sh; tars.tsv says $t"
  rows=$(printf '%s\n' "$SUMS" | awk -v n="./OUT/tar/$j.tar" '$2 == n' | wc -l | tr -d ' ')
  [ "$rows" = 1 ] || stop "SHA256SUMS has $rows rows for $j"
  u=$(printf '%s\n' "$SUMS" | awk -v n="./OUT/tar/$j.tar" '$2 == n {print $1}')
  [ "$u" = "$sh" ] || stop "$j.tar is $sh; SHA256SUMS says $u"
  echo "member $j.tar: $sz bytes, sha256 $sh (equal to tars.tsv and SHA256SUMS)"
  MAN="$MAN$j.tar $sz $sh"$'\n'
done
[ "$(printf '%s' "$MAN" | wc -l | tr -d ' ')" = 4 ] || stop "not 4 members"
echo "local gates passed: script $GOSHA, token $TOKEN, AC, cert ${left}s, records $TSV_BLOB/$SUMS_BLOB"
[ "$FLAG" = --check-only ] && { echo "check-only: no bundle, no connect"; exit 0; }

TS=$(date -u +%Y%m%dT%H%M%SZ); OUT=$OUTROOT/hpss-$TS
mkdir -p "$OUTROOT" && mkdir "$OUT" || stop "could not create $OUT"
umask 077
exec >| >(tee -a "$OUT/run.log") 2>&1
echo "OUT=$OUT start $(date -u +%FT%TZ) token $TOKEN"
printf '%s\n' "$s" > "$OUT/script-sha256.txt"
printf '%s' "$MAN" > "$OUT/members.txt"

# the bundle, then its own read-back and re-hash
"$PY" -I -B -S - "$SRC" "$OUT/bundle.tar" "$OUT/members.txt" "$OUT/expected-tvf.txt" > "$OUT/bundle.txt" 2>&1 <<'PYEOF' || { cat "$OUT/bundle.txt"; stop "the bundle"; }
import hashlib, os, sys, tarfile
src, bundle, manf, exp = sys.argv[1:5]
man = [l.split() for l in open(manf).read().splitlines()]
with tarfile.open(bundle, "x", format=tarfile.GNU_FORMAT) as t:
    for name, size, sha in man:
        p = os.path.join(src, name)
        st = os.lstat(p)
        ti = tarfile.TarInfo("fetch-bulk-20261206T235621Z/" + name)
        ti.size, ti.mtime, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = st.st_size, int(st.st_mtime), 0o644, 0, 0, "", ""
        with open(p, "rb") as f:
            t.addfile(ti, f)
got = []
with tarfile.open(bundle, "r:") as t:
    for m in t:
        h = hashlib.sha256(t.extractfile(m).read()).hexdigest()
        got.append([m.name.rsplit("/", 1)[-1], str(m.size), h])
        print("bundle member %s %d %s" % (m.name, m.size, h))
if got != man:
    sys.exit("the bundle's members differ from the records")
with open(exp, "x") as f:
    for name, size, sha in man:
        f.write("fetch-bulk-20261206T235621Z/%s %s\n" % (name, size))
print("bundle: 4 members equal to the records")
PYEOF
cat "$OUT/bundle.txt"
BSZ=$(stat -f %z "$OUT/bundle.tar") || stop "stat bundle"
BSH=$(shasum -a 256 "$OUT/bundle.tar") || stop "hash bundle"; BSH=${BSH%% *}
echo "$BSH  bundle.tar" > "$OUT/bundle.sha256"; echo "bundle: $BSZ bytes, sha256 $BSH"

walled() {   # walled SECONDS IN OUTFILE ERRFILE REMOTE-COMMAND: one ssh call under a local wall (SIGALRM ends ssh)
  local w=$1 in=$2 o=$3 e=$4; shift 4
  local c=(perl -e 'alarm shift; exec @ARGV or exit 127' "$w" "$SSH" -T -o ControlPath=none -o BatchMode=yes
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o LogLevel=ERROR "$HOST" "$@")
  if [ "$o" = "$e" ]; then "${c[@]}" < "$in" > "$o" 2>&1; else "${c[@]}" < "$in" > "$o" 2> "$e"; fi
}
TAR=$H/$R.tar; TARP=$H/$R.tar.part
# 1 prep (stdin is the prep script; no remote file outside a mktemp dir in /tmp, removed after)
cat > "$OUT/prep.sh" <<EOF
set -u; export LC_ALL=C
for t in hsi hpssquota cmp tar sha256sum; do command -v "\$t" > /dev/null || { echo "no \$t"; exit 9; }; done
q=\$(hpssquota < /dev/null 2>&1) || { echo "hpssquota failed"; exit 9; }; printf '%s\n' "\$q"
tob() { awk -v v="\$1" 'BEGIN { n = v + 0; u = v; sub(/^[0-9.]+/, "", u)
  m = (u == "B") ? 1 : (u == "KiB") ? 1024 : (u == "MiB") ? 1048576 : (u == "GiB") ? 1073741824 : (u == "TiB") ? 1099511627776 : (u == "PiB") ? 1125899906842624 : -1
  if (m < 0 || v !~ /^[0-9.]+[KMGTP]?i?B\$/) { print "BAD"; exit } printf "%.0f\n", n * m }'; }
ql=\$(printf '%s\n' "\$q" | grep 'usage on HPSS' | head -1)
used=\$(tob "\$(printf '%s\n' "\$ql" | awk -F'|' '{ gsub(/ /, "", \$3); print \$3 }')")
quota=\$(tob "\$(printf '%s\n' "\$ql" | awk -F'|' '{ gsub(/ /, "", \$4); print \$4 }')")
case "\$used\$quota" in *BAD*|"") echo "cannot read the HPSS line: '\$ql'"; exit 9;; esac
echo "HPSS used \$used of \$quota bytes; need $BSZ"
[ \$(( used + $BSZ )) -le "\$quota" ] || { echo "does not fit the HPSS quota"; exit 9; }
hsi -q "mkdir -p $H" < /dev/null 2>&1 || { echo "hsi mkdir"; exit 9; }
ls=\$(hsi -q "ls -l $H" < /dev/null 2>&1) || { echo "hsi ls"; exit 9; }; printf '%s\n' "\$ls"
printf '%s\n' "\$ls" | grep -Eq "(^|[[:space:]/])\.?$R\.(tar|tar\.part|put-pilot)\\\$"; g=\$?
case "\$g" in 0) echo "$H already holds a name"; exit 9;; 1) echo "no name in $H";; *) echo "grep rc \$g"; exit 9;; esac
d=\$(mktemp -d /tmp/cov2d-fbtars.XXXXXX) || { echo "mktemp"; exit 9; }
printf 'cov2d fbtars pilot %s\n' "\$(date -u +%FT%TZ)" > "\$d/p"
hsi -q "put - : $H/.$R.put-pilot" < "\$d/p" 2>&1; pp=\$?
hsi -q "get - : $H/.$R.put-pilot" < /dev/null > "\$d/b" 2>/dev/null; pg=\$?
cmp -s "\$d/p" "\$d/b"; pc=\$?
hsi -q "rm $H/.$R.put-pilot" < /dev/null 2>&1; pr=\$?
rm -f -- "\$d/p" "\$d/b"; rmdir -- "\$d"
echo "pilot put rc=\$pp get rc=\$pg cmp rc=\$pc rm rc=\$pr"
[ "\$pp\$pg\$pc\$pr" = 0000 ] || { echo "the pilot failed"; exit 9; }
tar --version < /dev/null | head -1
echo PREP-OK
EOF
walled 300 "$OUT/prep.sh" "$OUT/prep.txt" "$OUT/prep.err" 'bash -s'; prc=$?
cat "$OUT/prep.txt" "$OUT/prep.err"; echo "prep ssh rc=$prc"
[ "$prc" -eq 0 ] && [ "$(tail -n 1 "$OUT/prep.txt")" = PREP-OK ] || stop "prep (see prep.txt)"
/usr/bin/grep -q '^tar (GNU tar)' "$OUT/prep.txt" || stop "the login node's tar is not GNU tar"

fin() { echo "rc=$1 end $(date -u +%FT%TZ)"; echo "$1" > "$OUT/rc.txt"; exit "$1"; }
# 2 put
walled 900 "$OUT/bundle.tar" "$OUT/put.txt" "$OUT/put.err" "hsi -q \"put - : $TARP\""; urc=$?
echo "put ssh rc=$urc"; cat "$OUT/put.txt" "$OUT/put.err"
[ "$urc" -eq 0 ] || { echo "STOP: the put failed; the part name $TARP may be left"; fin 1; }
bad=0
# 3 hashcreate + hashverify
printf '%s\n' "hsi -q \"hashcreate $TARP\" < /dev/null; echo \"hashcreate rc=\$?\"" "hsi -q \"hashverify $TARP\" < /dev/null; echo \"hashverify rc=\$?\"" > "$OUT/hash.sh"
walled 600 "$OUT/hash.sh" "$OUT/hash.txt" "$OUT/hash.txt" 'bash -s'; hrc=$?
cat "$OUT/hash.txt"; echo "hash ssh rc=$hrc"
[ "$hrc" -eq 0 ] && /usr/bin/grep -qx 'hashcreate rc=0' "$OUT/hash.txt" && /usr/bin/grep -qx 'hashverify rc=0' "$OUT/hash.txt" || bad=1
# 4 read-back to a local file
walled 900 /dev/null "$OUT/readback.tar" "$OUT/readback.err" "hsi -q \"get - : $TARP\""; grc=$?
RSH=$(shasum -a 256 "$OUT/readback.tar"); RSH=${RSH%% *}
cmp -s "$OUT/bundle.tar" "$OUT/readback.tar"; crc=$?
echo "read-back: ssh rc=$grc sha256 $RSH cmp rc=$crc" | tee "$OUT/readback.txt"
[ "$grc" -eq 0 ] && [ "$crc" -eq 0 ] && [ "$RSH" = "$BSH" ] || bad=1
# 5 GNU tar -tvf on the login node
printf '%s\n' "set -o pipefail" "hsi -q \"get - : $TARP\" < /dev/null | tar -tvf -" > "$OUT/tvf.sh"
walled 900 "$OUT/tvf.sh" "$OUT/tvf.txt" "$OUT/tvf.err" 'bash -s'; trc=$?
awk '{ print $6, $3 }' "$OUT/tvf.txt" > "$OUT/tvf-names.txt"
nf=$(awk 'NF != 6' "$OUT/tvf.txt" | wc -l | tr -d ' ')
if [ "$trc" -eq 0 ] && [ "$nf" = 0 ] && cmp -s "$OUT/tvf-names.txt" "$OUT/expected-tvf.txt"; then
  echo "tar -tvf: $(wc -l < "$OUT/tvf.txt" | tr -d ' ') members; EQUAL to the bundle (names, sizes, order)" | tee "$OUT/tvf-check.txt"
else
  echo "tar -tvf: ssh rc=$trc, $nf unparsed lines; DIFFERENT from the bundle" | tee "$OUT/tvf-check.txt"; bad=1
fi
# 6 the rename, only when every check passed
if [ "$bad" -eq 0 ]; then
  printf '%s\n' "set -e" "hsi -q \"mv $TARP $TAR\" < /dev/null" "hsi -q \"ls -l $TAR\" < /dev/null" "hpssquota < /dev/null" "echo MV-DONE" > "$OUT/mv.sh"
  walled 300 "$OUT/mv.sh" "$OUT/mv.txt" "$OUT/mv.txt" 'bash -s'; mrc=$?
  cat "$OUT/mv.txt"
  # listed = one `ls -l` row of the final name (basename or full path) with the bundle's size, and the script's end marker
  nl=$(awk -v s="$BSZ" -v b="$R.tar" -v f="$TAR" 'NF >= 9 && $5 == s && ($NF == b || $NF == f)' "$OUT/mv.txt" | wc -l | tr -d ' ')
  if [ "$mrc" -eq 0 ] && [ "$nl" = 1 ] && [ "$(tail -n 1 "$OUT/mv.txt")" = MV-DONE ]; then
    echo "renamed to $TAR and listed with $BSZ bytes"
  else
    echo "FAILED: the rename or its listing (ssh rc $mrc, $nl listing rows of $R.tar with $BSZ bytes)"; bad=1
  fi
else
  echo "a check failed: the archive stays at the part name $TARP"
fi
[ "$crc" -eq 0 ] && rm -f -- "$OUT/readback.tar"   # removed only when equal to bundle.tar; bundle.tar is never committed
fin "$bad"
