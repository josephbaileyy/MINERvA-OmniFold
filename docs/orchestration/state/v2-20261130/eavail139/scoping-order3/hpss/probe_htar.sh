#!/bin/bash
# EAVAIL139 A9 HPSS: a stat-only probe of the HPSS client binaries on a Perlmutter login node (the director, 2026-12-06),
# after hpss-20261206c stopped with "/usr/bin/htar: Permission denied" (rc 126) on login25 while hsi and hpssquota ran.
# It decides between a node-specific fault (re-run elsewhere) and a policy block (a streamed tar | hsi put, or xfer).
# It reads no data file, writes nothing, contacts no HPSS server and executes no HPSS client: command -v, ls -l, stat,
# test -x, id, and a login shell's command -v. Run: ssh … saul.nersc.gov 'bash -s' < this
export LC_ALL=C
echo "host $(hostname) utc $(date -u +%FT%TZ)"
echo "== id"; id; echo "groups: $(id -Gn)"
for t in htar hsi hpssquota tar; do
  p=$(command -v "$t") || { echo "== $t: not on PATH"; continue; }
  echo "== $t: $p"
  ls -lL -- "$p"
  r=$(readlink -f -- "$p"); [ "$r" = "$p" ] || { echo "   resolves to $r"; ls -l -- "$r"; }
  stat -L -c '   mode %A owner %U group %G size %s' -- "$p"
  if [ -x "$p" ]; then echo "   test -x: executable for $(id -un)"; else echo "   test -x: NOT executable for $(id -un)"; fi
done
command -v getfacl > /dev/null && { echo "== getfacl /usr/bin/htar"; getfacl -p /usr/bin/htar 2>&1; }
echo "== tar flavour"; tar --version 2>&1 | head -1
echo "== a login shell's view (bash -lc)"
bash -lc 'for t in htar hsi; do p=$(command -v $t) && { echo "$t: $p"; [ -x "$p" ] && echo "  executable" || echo "  NOT executable"; } || echo "$t: not on PATH"; done' 2>&1 | grep -v '^$'
echo "== end"
