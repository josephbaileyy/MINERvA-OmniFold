set -u -o pipefail
MODE=$1
R=/pscratch/sd/j/josephrb/eav139-order3-20261215
die() { echo "REMOTE-REFUSED: $1"; exit 7; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
test -d "$R/deploy" && test ! -L "$R/deploy" || die "deploy missing or a symlink"
test -f "$R/eav139_order3.sbatch" && test ! -L "$R/eav139_order3.sbatch" || die "the sbatch missing or a symlink"
test -f "$R/inputs.json" && test ! -L "$R/inputs.json" || die "inputs.json missing or a symlink"
h=$(git -C "$R/deploy" rev-parse HEAD) || die "deploy is not a git clone"
test "$h" = 57db9a527cae80495beb18e5c91008f92960500f || die "deploy HEAD is $h, not M"
s=$(sha256sum "$R/eav139_order3.sbatch" | cut -c1-64)
test "$s" = f69496db00f6074cb172a86be5559b249c81ffec8416fb9ae3bf036c6ee345a5 || die "the sbatch sha256 is $s"
s=$(sha256sum "$R/inputs.json" | cut -c1-64)
test "$s" = da9485ec66c01dce6dea4a28f9692174f9bb568761de445a0f6b63629370fc00 || die "inputs.json sha256 is $s"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
echo "listing-before:"; ls -la "$R"
if [ "$MODE" = dry ]; then
  echo "WOULD REMOVE $R/deploy"; echo "WOULD REMOVE $R/eav139_order3.sbatch"; echo "WOULD REMOVE $R/inputs.json"
  echo "DRY OK"; exit 0
fi
test "$MODE" = run || die "mode $MODE"
rm -rf -- /pscratch/sd/j/josephrb/eav139-order3-20261215/deploy || die "rm deploy"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/eav139_order3.sbatch || die "rm the sbatch"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/inputs.json || die "rm inputs.json"
for x in deploy eav139_order3.sbatch inputs.json; do test ! -e "$R/$x" && test ! -L "$R/$x" || die "$x still exists"; done
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
