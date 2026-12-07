#!/bin/bash
# cov2d: a durable copy on HPSS of tier3-design's 17 LOCAL-only record files of the 11-30/12-01 pscratch manifest and
# removal (the director, 2026-12-07). The files are LOCAL (~/ibucov-data/connects/{manifest-fetch-20261130T200328Z,
# remove-fetch-20261201T110248Z, remove-submit-20261201T065340Z}/, 1,221,190,522 B); they are read, never moved or
# changed. Nothing on pscratch or CFS is read or written, so no protected path is involved. Runs only on the director's
# GO for this script's sha, inside cov2d's held window. A variant of cov2d_fbtars_hpss.sh (fbtars/); the differences are
# in diff-from-fbtars.txt.
# usage: cov2d_peta_hpss.sh <sha256 of this script named in the GO> <cov2d window token> [--check-only]
#
# LOCAL (before any connect; a failure exits 9, nothing written to HPSS):
#   gates: the GO sha is this file's; /usr/bin/ssh; AC power; the held window's token; the NERSC cert >= 9000 s (the remote walls sum to 8400 s).
#   records: the three committed digest files (two ALL-FILES.sha256 and remote-sha.txt), each read from git at C_REC
#   and pinned by its blob id.
#   members: each of the 17 is a regular file (not a link, no link on its path below SRC) whose size equals the members
#   block and whose sha256 equals both the members block and its record's line.
#   bundle: one GNU-format tar of the 17 (names = the paths below SRC, uid/gid 0, mode 0644, the file's mtime), written
#   to OUT; read back with tarfile and every member re-hashed against the records; its size and sha256 recorded.
#   --check-only stops after the member checks (no OUT, no bundle, no connect).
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
#   no remote tool can consume the rest of the script from ssh's stdin.
# Exit 0 = archived, verified and renamed; 9 = stopped before writing to HPSS; 1 = stopped or failed after (the part
# name is left for a human).
set -u
set -o noclobber
export LC_ALL=C COPYFILE_DISABLE=1
# --- environment-bound constants (the test rewrites only this block)
SSH=/usr/bin/ssh
SRC=/Users/josephbailey/ibucov-data/connects
OUTROOT=/Users/josephbailey/cov2d-data/peta
LOCK=/Users/josephbailey/.cov2d/window.lock
CERT=/Users/josephbailey/.ssh/nersc-cert.pub
REPO=/Users/josephbailey/local-research/MINERvA-OmniFold
PMSET=pmset
# --- end of the block
# --- members and records (the test's synthetic cases rewrite only this block; its static check reads the real one)
C_REC=652b55648f26c08e3a60bafe68bf602930c2b609
RB=docs/orchestration/state/measurement-paper/5d-community-20261024/fd/ibu-coverage-f-20261128
REC_M=$RB/pscratch-manifest/receipts/fetch-20261130T200328Z/ALL-FILES.sha256
BLOB_M=c768f31ee5d057ad4764edc98959a5f6ef083b12
REC_F=$RB/pscratch-removal/receipts/fetch-r1-20261201T110248Z/ALL-FILES.sha256
BLOB_F=593643f1accea7545eeaaf9b6408ada335df4e3e
REC_S=$RB/pscratch-removal/receipts/submit-r1-20261201/remote-sha.txt
BLOB_S=4af2a12a524ea55132e284317729435c3ecd4848
N_MEMBERS=17
TOTAL=1221190522
# <path below SRC> <size> <sha256> <record M|F|S> <the record's name for it>
MEMBERS='manifest-fetch-20261130T200328Z/out.tar 455290880 1e5da8d74747b5044044ad60e8a5c7b18d4879b69909168c73c619167be19e21 M ./out.tar
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.cfs.entries.tsv 48404360 46fd118d7db637a4ae6242c17ba7d6fad64d48fa30b428403c092bc776af2bd0 M ./out/pet-final-design-20260925.cfs.entries.tsv
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.cfs.manifest 57797776 6b19c3cba4fedb1d33bf62bb57c627975d778f8500a6fd1032eb36bf59ee3c77 M ./out/pet-final-design-20260925.cfs.manifest
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.cfs.manifest.twin 57797776 6b19c3cba4fedb1d33bf62bb57c627975d778f8500a6fd1032eb36bf59ee3c77 M ./out/pet-final-design-20260925.cfs.manifest.twin
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.cfs.sha256 57797776 6b19c3cba4fedb1d33bf62bb57c627975d778f8500a6fd1032eb36bf59ee3c77 M ./out/pet-final-design-20260925.cfs.sha256
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.entries.tsv 48404238 ba43ae4acb5b5b6096dbddf06382d2e18a4c869d233504d2c05f553ff5d0c9ec M ./out/pet-final-design-20260925.entries.tsv
manifest-fetch-20261130T200328Z/out/pet-final-design-20260925.scratch.sha256 57797776 6b19c3cba4fedb1d33bf62bb57c627975d778f8500a6fd1032eb36bf59ee3c77 M ./out/pet-final-design-20260925.scratch.sha256
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.cfs.entries.tsv 18974573 0ff35f274fa8477b2cdc5d08d7549e8801a79152f8ae4bb5a1ce9f039b81e44d M ./out/pet-improvement-20260922.cfs.entries.tsv
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.cfs.manifest 22311179 97fa0811e47aebb2b480ce213232813aca8498aef218b0ce4ec281e6f7e5db40 M ./out/pet-improvement-20260922.cfs.manifest
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.cfs.manifest.twin 22311179 97fa0811e47aebb2b480ce213232813aca8498aef218b0ce4ec281e6f7e5db40 M ./out/pet-improvement-20260922.cfs.manifest.twin
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.cfs.sha256 22311179 97fa0811e47aebb2b480ce213232813aca8498aef218b0ce4ec281e6f7e5db40 M ./out/pet-improvement-20260922.cfs.sha256
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.entries.tsv 18974572 0671ef09676f737b020bff1cbd6bad4043801ac4a37de76e09561bfb17f8ac25 M ./out/pet-improvement-20260922.entries.tsv
manifest-fetch-20261130T200328Z/out/pet-improvement-20260922.scratch.sha256 22311179 97fa0811e47aebb2b480ce213232813aca8498aef218b0ce4ec281e6f7e5db40 M ./out/pet-improvement-20260922.scratch.sha256
remove-fetch-20261201T110248Z/out.tar 57886720 a716473059909775f7c5b60f657c23acc2cab5c75050374c93facf586aea7926 F out.tar
remove-fetch-20261201T110248Z/out/removal.log 57869547 495b76118bcd0ce2f6a19f928efc329b8d5c8702275b836fc725213b75fa38b1 F out/removal.log
remove-fetch-20261201T110248Z/removal-list.tsv 97474906 2039fb9791a7de84bbb64f9287ee7812ba5f5f4b32950864e82f7bce2ab2d152 F removal-list.tsv
remove-submit-20261201T065340Z/removal-list.tsv 97474906 2039fb9791a7de84bbb64f9287ee7812ba5f5f4b32950864e82f7bce2ab2d152 S removal-list.tsv'
# --- end of the members block
HOST=saul.nersc.gov
H=/home/j/josephrb/ibucovf-peta-records-20261201
R=ibucovf-peta-records-20261130-20261201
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
[ "$left" -ge 9000 ] || stop "the NERSC cert has $left s left, under 9000 (the remote walls sum to 8400 s)"

# the records, from git, pinned by blob id
for x in "M:$REC_M:$BLOB_M" "F:$REC_F:$BLOB_F" "S:$REC_S:$BLOB_S"; do
  IFS=: read -r k p b <<< "$x"
  got=$(git -C "$REPO" rev-parse --verify -q "$C_REC:$p") || stop "git cannot resolve $C_REC:$p"
  [ "$got" = "$b" ] || stop "$C_REC:$p is blob $got, not $b"
done
RECM=$(git -C "$REPO" show "$C_REC:$REC_M") || stop "git show $REC_M"
RECF=$(git -C "$REPO" show "$C_REC:$REC_F") || stop "git show $REC_F"
RECS=$(git -C "$REPO" show "$C_REC:$REC_S") || stop "git show $REC_S"

# the members: regular, not a link (nor a link on the path below SRC), size and sha256 equal the block and the record
[ -d "$SRC" ] && [ ! -L "$SRC" ] || stop "$SRC is not a directory"
MAN=""; n=0; sum=0
while read -r m sz0 sh0 k e; do
  [[ "$m" =~ ^[A-Za-z0-9._-]+(/[A-Za-z0-9._-]+)*$ ]] && [[ ! "/$m/" =~ /\.\.?/ ]] || stop "member name '$m' is not a plain relative path"
  q=$SRC
  IFS=/ read -r -a parts <<< "$m"
  for c in "${parts[@]}"; do q=$q/$c; [ ! -L "$q" ] || stop "$q is a symlink"; done
  f=$SRC/$m
  [ -f "$f" ] && [ ! -L "$f" ] || stop "$f is not a regular file"
  sz=$(stat -f %z "$f") || stop "stat $f"
  [ "$sz" = "$sz0" ] || stop "$m is $sz bytes; the members block says $sz0"
  sh=$(shasum -a 256 "$f") || stop "hash $f"; sh=${sh%% *}
  [ "$sh" = "$sh0" ] || stop "$m is $sh; the members block says $sh0"
  case "$k" in M) REC=$RECM;; F) REC=$RECF;; S) REC=$RECS;; *) stop "member $m: record '$k' unknown";; esac
  rows=$(printf '%s\n' "$REC" | awk -v n="$e" '$2 == n' | wc -l | tr -d ' ')
  [ "$rows" = 1 ] || stop "record $k has $rows rows for $e"
  u=$(printf '%s\n' "$REC" | awk -v n="$e" '$2 == n {print $1}')
  [ "$u" = "$sh" ] || stop "$m is $sh; record $k says $u"
  echo "member $m: $sz bytes, sha256 $sh (equal to the members block and record $k)"
  MAN="$MAN$m $sz $sh"$'\n'; n=$((n + 1)); sum=$((sum + sz))
done <<< "$MEMBERS"
[ "$n" = "$N_MEMBERS" ] || stop "$n members, not $N_MEMBERS"
[ "$sum" = "$TOTAL" ] || stop "the members hold $sum bytes, not $TOTAL"
[ "$(printf '%s' "$MAN" | awk '{print $1}' | sort -u | wc -l | tr -d ' ')" = "$N_MEMBERS" ] || stop "a member is listed twice"
echo "local gates passed: script $GOSHA, token $TOKEN, AC, cert ${left}s, records $BLOB_M/$BLOB_F/$BLOB_S, $n members, $sum bytes"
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
        ti = tarfile.TarInfo(name)
        ti.size, ti.mtime, ti.mode, ti.uid, ti.gid, ti.uname, ti.gname = st.st_size, int(st.st_mtime), 0o644, 0, 0, "", ""
        with open(p, "rb") as f:
            t.addfile(ti, f)
got = []
with tarfile.open(bundle, "r:") as t:
    for m in t:
        h = hashlib.sha256()
        f = t.extractfile(m)
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
        got.append([m.name, str(m.size), h.hexdigest()])
        print("bundle member %s %d %s" % (m.name, m.size, h.hexdigest()))
if got != man:
    sys.exit("the bundle's members differ from the records")
with open(exp, "x") as f:
    for name, size, sha in man:
        f.write("%s %s\n" % (name, size))
print("bundle: %d members equal to the records" % len(man))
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
d=\$(mktemp -d /tmp/cov2d-peta.XXXXXX) || { echo "mktemp"; exit 9; }
printf 'cov2d peta pilot %s\n' "\$(date -u +%FT%TZ)" > "\$d/p"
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
walled 2400 "$OUT/bundle.tar" "$OUT/put.txt" "$OUT/put.err" "hsi -q \"put - : $TARP\""; urc=$?
echo "put ssh rc=$urc"; cat "$OUT/put.txt" "$OUT/put.err"
[ "$urc" -eq 0 ] || { echo "STOP: the put failed; the part name $TARP may be left"; fin 1; }
bad=0
# 3 hashcreate + hashverify
printf '%s\n' "hsi -q \"hashcreate $TARP\" < /dev/null; echo \"hashcreate rc=\$?\"" "hsi -q \"hashverify $TARP\" < /dev/null; echo \"hashverify rc=\$?\"" > "$OUT/hash.sh"
walled 1200 "$OUT/hash.sh" "$OUT/hash.txt" "$OUT/hash.txt" 'bash -s'; hrc=$?
cat "$OUT/hash.txt"; echo "hash ssh rc=$hrc"
[ "$hrc" -eq 0 ] && /usr/bin/grep -qx 'hashcreate rc=0' "$OUT/hash.txt" && /usr/bin/grep -qx 'hashverify rc=0' "$OUT/hash.txt" || bad=1
# 4 read-back to a local file
walled 2400 /dev/null "$OUT/readback.tar" "$OUT/readback.err" "hsi -q \"get - : $TARP\""; grc=$?
RSH=$(shasum -a 256 "$OUT/readback.tar"); RSH=${RSH%% *}
cmp -s "$OUT/bundle.tar" "$OUT/readback.tar"; crc=$?
echo "read-back: ssh rc=$grc sha256 $RSH cmp rc=$crc" | tee "$OUT/readback.txt"
[ "$grc" -eq 0 ] && [ "$crc" -eq 0 ] && [ "$RSH" = "$BSH" ] || bad=1
# 5 GNU tar -tvf on the login node
printf '%s\n' "set -o pipefail" "hsi -q \"get - : $TARP\" < /dev/null | tar -tvf -" > "$OUT/tvf.sh"
walled 1800 "$OUT/tvf.sh" "$OUT/tvf.txt" "$OUT/tvf.err" 'bash -s'; trc=$?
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
