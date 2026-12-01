#!/bin/bash
# probe-c run 2's local harness: stub ssh (and timeout/getfattr for the local dry run); nothing is contacted.
# Usage: harness2.sh <empty work dir>
set -u
P="$(cd "$(dirname "$0")" && pwd)"
H=${1:?work dir}; [ -d "$H" ] && [ -z "$(ls -A "$H")" ] || { echo "need an empty dir"; exit 2; }
mkdir -p "$H/bin"
cat > "$H/bin/ssh" <<EOF
#!/bin/bash
echo "ARGV \$*" > "$H/ssh.argv"; cat > "$H/ssh.stdin"; echo "fake listing"; echo "fake banner" >&2; exit 0
EOF
printf '#!/bin/bash\nshift; exec "$@"\n' > "$H/bin/timeout"
printf '#!/bin/bash\necho stub-getfattr "$@"; exit 1\n' > "$H/bin/getfattr"
chmod +x "$H/bin/"*
export PATH="$H/bin:$PATH"
RS=$(shasum -a 256 "$P/cfg2-remote.sh" | cut -d' ' -f1)
echo "utc $(date -u +%FT%TZ) cfg2-remote $RS connect-cfg2 $(shasum -a 256 "$P/connect-cfg2.sh" | cut -d' ' -f1)"
echo "== C1 wrong GO sha"; bash "$P/connect-cfg2.sh" deadbeef "$H/c1" 2>&1; echo "rc=$? out=$([ -e "$H/c1" ] && echo yes || echo no) ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/c2"; echo "== C2 output exists"; bash "$P/connect-cfg2.sh" "$RS" "$H/c2" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]} ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
mkdir "$H/cp"; cp "$P/connect-cfg2.sh" "$P/cfg2-remote.sh" "$H/cp/"; echo "# x" >> "$H/cp/cfg2-remote.sh"; R2=$(shasum -a 256 "$H/cp/cfg2-remote.sh" | cut -d' ' -f1)
echo "== C3 changed remote copy, GO naming it"; bash "$H/cp/connect-cfg2.sh" "$R2" "$H/c3" 2>&1; echo "rc=$? ssh=$([ -e "$H/ssh.argv" ] && echo yes || echo no)"
echo "== C4 good"; bash "$P/connect-cfg2.sh" "$RS" "$H/c4" 2>&1 | sed "s|$H|H|g"; echo "rc=${PIPESTATUS[0]}"; sed "s|$H|H|g" "$H/ssh.argv"
cmp -s "$H/ssh.stdin" "$P/cfg2-remote.sh" && echo "stdin == cfg2-remote.sh"; (cd "$H/c4" && shasum -a 256 -c SHA256SUMS 2>&1 | grep -c ': OK' | sed 's/^/SHA256SUMS OK lines: /')
echo "== C5 cfg2-remote.sh locally (no /cvmfs on the Mac)"; (cd "$H" && bash -s < "$P/cfg2-remote.sh" > "$H/c5.out" 2>&1; echo "bash rc=$?"); echo "labels $(grep -c '^== ' "$H/c5.out") rc-lines $(grep -c '^rc=' "$H/c5.out")"; grep '^== ' "$H/c5.out" | sed 's/^/  /'
