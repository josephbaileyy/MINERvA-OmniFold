set -u -o pipefail
MODE=$1
INV=${2-}
R=/pscratch/sd/j/josephrb/eav139-order3-20261215
K=/pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217
die() { echo "REMOTE-REFUSED: $1"; exit 9; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
inv() { find "$R/deploy" "$R/code" "$R/env" "$R/tmp" "$R/cnull" "$R/gen5d" "$R/gen5d_fluxfix" "$R/eav139_order3.sbatch" \
          "$R/inputs.json" "$R/binding-files.sha256" "$R/verify-before.json" -printf '%y %s %T@ %p\n' \
          | LC_ALL=C sort | sha256sum | cut -c1-64; }
fence() { q=$(squeue -h -u josephrb -o '%j|%T') || die "squeue failed"
          printf '%s\n' "$q" | awk -F'|' '$1 ~ /^(eav139_|ensll5d)/ { f = 1 } END { exit f }' || die "an order3 or RS5 job is in squeue ($1)"; }
case "$MODE" in dry) ;; run) [[ "$INV" =~ ^[0-9a-f]{64}$ ]] || die "run needs the dry's inventory digest" ;; *) die "mode $MODE" ;; esac
fence first
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
test ! -e "$K" && test ! -L "$K" || die "the kept dir $K exists"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
for d in deploy code env tmp cnull gen5d gen5d_fluxfix; do
  test -d "$R/$d" && test ! -L "$R/$d" || die "$d missing, not a directory, or a symlink"
done
h=$(git -C "$R/deploy" rev-parse HEAD) || die "deploy is not a git clone"
test "$h" = 57fc46c0c5b530572b453ddfb9e14fd30b67b788 || die "deploy HEAD is $h, not M"
chk() { test -f "$R/$1" && test ! -L "$R/$1" || die "$1 missing, not a regular file, or a symlink"
        s=$(sha256sum "$R/$1" | cut -c1-64) || die "sha256sum $1"; test "$s" = "$2" || die "$1 sha256 is $s, not $2"; CHK=$s; }
chk eav139_order3.sbatch e031b0123663b3299ddbed1689eec7efae420b10aa995df71e8be9d4b1346d89
chk inputs.json da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00
chk binding-files.sha256 c7bed781e6509fdd7d3f86bd814fc2401e90db26335373a990c57b68eee96f20
chk verify-before.json 0ecb609d515da5329d0d87b358e3953a3b5b6842deb2f1764b43e940bcdc6422
chk cnull/cnull_p1.root 8d1c9f78d2f3d49f455d0c47cf9a58fc18b8a3d0828a0c9fa1fbceb377a56454
P1=$CHK
I=$(inv) || die "the inventory"
echo "inventory-sha256 $I"
if [ "$MODE" = run ]; then test "$I" = "$INV" || die "the inventory is $I, not the dry's $INV"; fi
st=$(git --no-optional-locks -C "$R/deploy" status --porcelain --ignored --untracked-files=all) || die "git status of deploy"
echo "deploy-status-lines $(printf '%s' "$st" | grep -c '^')"; printf '%s\n' "$st" | sed '/^$/d; s/^/  deploy-status: /'
echo "listing-before:"; ls -la "$R"
echo "deploy: $(find "$R/deploy" | wc -l) entries"
echo "targets except deploy (type size path):"
find "$R/code" "$R/env" "$R/tmp" "$R/cnull" "$R/gen5d" "$R/gen5d_fluxfix" "$R/eav139_order3.sbatch" \
    "$R/inputs.json" "$R/binding-files.sha256" "$R/verify-before.json" -printf '%y %s %p\n' | LC_ALL=C sort -k3 \
    || die "the target listing"
T10=("$R/deploy" "$R/code" "$R/env" "$R/tmp" "$R/gen5d" "$R/gen5d_fluxfix" "$R/eav139_order3.sbatch" "$R/inputs.json" \
     "$R/binding-files.sha256" "$R/verify-before.json")
n=$(du -sb --apparent-size "${T10[@]}" | awk '{ s += $1 } END { print s }') || die "du apparent"
a=$(du -sB1 "${T10[@]}" | awk '{ s += $1 } END { print s }') || die "du allocated"
c=$(du -sb --apparent-size "$R/cnull" | awk '{ print $1 }') || die "du cnull"
echo "target-bytes-apparent $n"
echo "target-bytes-allocated $a"
echo "kept-cnull-bytes-apparent $c"
if [ "$MODE" = dry ]; then
  echo "WOULD MOVE $R/cnull -> $K/cnull"
  for x in deploy code env tmp gen5d gen5d_fluxfix eav139_order3.sbatch inputs.json binding-files.sha256 verify-before.json; do
    echo "WOULD REMOVE $R/$x"; done
  echo "DRY OK"; exit 0
fi
fence "before removing"
echo "REMOVING"
mkdir -- /pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217 || die "mkdir the kept dir"
mv -T -- /pscratch/sd/j/josephrb/eav139-order3-20261215/cnull /pscratch/sd/j/josephrb/eav139-order3-r7-cnull-20261217/cnull \
    || die "mv cnull"
s=$(sha256sum "$K/cnull/cnull_p1.root" | cut -c1-64) || die "sha256sum of the kept cnull_p1.root"
test "$s" = "$P1" || die "the kept cnull_p1.root is $s, not $P1"
echo "kept $K/cnull (cnull_p1.root $s)"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy || die "rm deploy"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/code || die "rm code"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/env || die "rm env"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/tmp || die "rm tmp"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/gen5d || die "rm gen5d"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/gen5d_fluxfix || die "rm gen5d_fluxfix"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch || die "rm the sbatch"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json || die "rm inputs.json"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256 || die "rm binding-files.sha256"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/verify-before.json || die "rm verify-before.json"
for x in deploy code env tmp cnull gen5d gen5d_fluxfix eav139_order3.sbatch inputs.json binding-files.sha256 verify-before.json; do
  test ! -e "$R/$x" && test ! -L "$R/$x" || die "$x still exists"
done
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "freed-bytes-apparent $n"
echo "freed-bytes-allocated $a"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
