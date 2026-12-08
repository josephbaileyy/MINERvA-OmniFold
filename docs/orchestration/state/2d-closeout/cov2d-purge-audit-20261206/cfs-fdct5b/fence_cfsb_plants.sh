#!/bin/bash
# Plant trials of fence_cfsb.py: each plant changes ONE thing in a copy (prot.txt's line 36, the script with its launcher
# re-pinned, the launcher, or the fence itself) and must trip its own gate; the baseline must be CLEAR.
# usage: fence_cfsb_plants.sh <M> <dir holding cfs_fdct5b_copy.py + connect_cfs_fdct5b.sh> <fence_cfsb.py> <prot.txt> <workdir>
set -u
M=$1; T=$2; FENCE=$3; PROT=$4; W=$5
PY=/Users/josephbailey/miniconda3/bin/python3
mkdir "$W" || { echo "REFUSED: workdir exists"; exit 2; }
SUM=$W/summary.txt
run() { # label dir prot fence
  "$PY" -I "$4" "$M" "$2/cfs_fdct5b_copy.py" "$2/connect_cfs_fdct5b.sh" "$3" > "$W/$1.txt" 2>&1
  printf '%-18s %s | %s\n' "$1" "$(/usr/bin/grep '^failed gates' "$W/$1.txt")" "$(tail -1 "$W/$1.txt")" >> "$SUM"
}
sub() { # old new in out
  "$PY" - "$1" "$2" "$3" "$4" <<'PYEOF'
import sys; o, n, a, b = sys.argv[1:]; s = open(a).read(); assert s.count(o) == 1, o; open(b, "w").write(s.replace(o, n))
PYEOF
}
prot36() { head -35 "$PROT" > "$W/$1.prot"; echo "$2" >> "$W/$1.prot"; run "$1" "$T" "$W/$1.prot" "$FENCE"; }
plant_py() { mkdir "$W/$1"; sub "$2" "$3" "$T/cfs_fdct5b_copy.py" "$W/$1/cfs_fdct5b_copy.py"
  s2=$(shasum -a 256 "$W/$1/cfs_fdct5b_copy.py" | cut -d' ' -f1)
  sed "s/^SCRIPT_SHA=[0-9a-f]*$/SCRIPT_SHA=$s2/" "$T/connect_cfs_fdct5b.sh" > "$W/$1/connect_cfs_fdct5b.sh"
  run "$1" "$W/$1" "$PROT" "$FENCE"; }
plant_sh() { mkdir "$W/$1"; cp "$T/cfs_fdct5b_copy.py" "$W/$1/"; sub "$2" "$3" "$T/connect_cfs_fdct5b.sh" "$W/$1/connect_cfs_fdct5b.sh"
  run "$1" "$W/$1" "$PROT" "$FENCE"; }
plant_fence() { sub "$2" "$3" "$FENCE" "$W/$1-fence.py"; run "$1" "$T" "$PROT" "$W/$1-fence.py"; }
echo "fence_cfsb.py plant trials at main $M; fence $(shasum -a 256 "$FENCE" | cut -d' ' -f1); script $(shasum -a 256 "$T/cfs_fdct5b_copy.py" | cut -d' ' -f1); launcher $(shasum -a 256 "$T/connect_cfs_fdct5b.sh" | cut -d' ' -f1)" > "$SUM"
run baseline "$T" "$PROT" "$FENCE"
prot36 prot-source /pscratch/sd/j/josephrb/fd-ct-5b-20261030/dumps/lat_PB.npz
prot36 prot-under-dest /global/cfs/cdirs/m3246/josephrb/fd-ct-5b-20261030-inputs-20261207/merged/x
prot36 prot-dest-parent /global/cfs/cdirs/m3246/josephrb
prot36 prot-src-dir /pscratch/sd/j/josephrb/fd-ct-5b-20261030
plant_py scandir-src '    sums = {}' '    sums = {}; os.scandir(SRC_DIR)'
plant_py clean-src '    clean(DEST, ("SOURCE.SHA256SUMS.tmp.",))' '    clean(SRC_DIR, ("SOURCE.SHA256SUMS.tmp.",))'
plant_py src-dir-moved 'SRC_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030"' 'SRC_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/../x"'
plant_py subprocess 'import errno, fcntl,' 'import subprocess, errno, fcntl,'
plant_sh rcmd 'LC_ALL=C nice -n 19 ' 'LC_ALL=C '
plant_sh second-ssh 'rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"' 'rc=$?
ssh saul.nersc.gov ls
echo "$rc" > "$OUT/ssh-rc.txt"'
plant_sh second-dollar-ssh 'rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"' 'rc=$?
"$SSH" -T saul.nersc.gov true
echo "$rc" > "$OUT/ssh-rc.txt"'
plant_sh scp 'rc=$?
echo "$rc" > "$OUT/ssh-rc.txt"' 'rc=$?
scp x saul.nersc.gov:y
echo "$rc" > "$OUT/ssh-rc.txt"'
plant_sh script-sha 'SCRIPT_SHA=' 'SCRIPT_SHA=0'
plant_sh other-script 'SCRIPT=$HERE/cfs_fdct5b_copy.py' 'SCRIPT=$HERE/other.py'
plant_sh sends-script 'saul.nersc.gov "$RCMD" < "$SNAP"' 'saul.nersc.gov "$RCMD" < "$SCRIPT"'
plant_sh hashes-script 's=$(shasum -a 256 "$SNAP")' 's=$(shasum -a 256 "$SCRIPT")'
plant_sh no-proxyjump '-o ProxyJump=none ' ''
plant_sh agent-on '-o ForwardAgent=no' '-o ForwardAgent=yes'
plant_fence unnamed 'NAMED = {"docs/' 'NAMED = set() and {"docs/'
plant_fence unparsed-json '    try:
        walk(json.loads(' '    try:
        if fn == files[0]:
            raise ValueError("planted")
        walk(json.loads('
cat "$SUM"
bad=$(tail -n +3 "$SUM" | /usr/bin/grep -c 'FENCE CLEAR')
base=$(sed -n 2p "$SUM" | /usr/bin/grep -c 'failed gates: none | FENCE CLEAR')
[ "$base" = 1 ] && [ "$bad" = 0 ] && echo "PLANTS OK" || { echo "PLANTS NOT OK"; exit 1; }
