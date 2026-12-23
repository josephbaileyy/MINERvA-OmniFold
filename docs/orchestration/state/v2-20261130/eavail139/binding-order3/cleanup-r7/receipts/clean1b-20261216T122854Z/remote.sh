set -u -o pipefail
R=/pscratch/sd/j/josephrb/eav139-order3-20261215
F=/pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256
die() { echo "REMOTE-REFUSED: $1"; exit 9; }
fp() { find "$R/staged" -printf '%y %s %T@ %p\n' | LC_ALL=C sort | sha256sum | cut -c1-64; }
test -d "$R" && test ! -L "$R" || die "job root missing or a symlink"
test -d "$R/staged" && test ! -L "$R/staged" || die "staged/ missing or a symlink"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt is not the stage's marker"
B=$(fp) || die "staged/ fingerprint (before)"
echo "staged-fingerprint-before $B"
test -f "$F" && test ! -L "$F" || die "binding-files.sha256 missing, not a regular file, or a symlink"
s=$(sha256sum "$F" | cut -c1-64) || die "sha256sum"
test "$s" = ae2656efafdae70e959fdfb559b46bcce5d24981daf6084346a27eb5bdcc2bc9 || die "binding-files.sha256 sha256 is $s"
echo "listing-before:"; ls -la "$R"
rm -f -- /pscratch/sd/j/josephrb/eav139-order3-20261215/binding-files.sha256 || die "rm binding-files.sha256"
test ! -e "$F" && test ! -L "$F" || die "binding-files.sha256 still exists"
A=$(fp) || die "staged/ fingerprint (after)"
echo "staged-fingerprint-after $A"
test "$A" = "$B" || die "staged/ changed: $B -> $A"
printf 'STAGE PASS\n' | cmp -s - "$R/STAGE-PASS.txt" || die "STAGE-PASS.txt changed"
echo "listing-after:"; ls -la "$R"
echo "RUN OK"
