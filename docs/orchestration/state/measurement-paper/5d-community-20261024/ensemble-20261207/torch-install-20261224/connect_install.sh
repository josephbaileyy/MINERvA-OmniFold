#!/bin/bash
# connect_install.sh TOKEN OUTDIR [--check-only]: sends ONE pinned stream (estimators' torch_install.stream: the script, then three
# packages) to `bash -s` on the login node once, byte for byte, inside a held cov2d window with a zero reserve. The script WRITES one new
# folder in m5425's software area. Made from connect_place.sh (0fba28bc): the stream is a file and not a variable, the wall is 16 minutes.
# Runs only through run_fence.sh's row "torchinstall", on the director's GO. Order: arguments, NERSC-STOP, the stream's size and sha256,
# the window lock, OUTDIR, NERSC-STOP again, the connect, the stream's sha256 again. OUTDIR gets out.txt, err.txt,
# rc.txt, meta.txt; nothing of them is printed. The script at NERSC checks the length and the sha256 of each package itself.
# exit: 0 done; 2 refused, nothing sent; 3 the connect or the remote script failed, ran over the wall, or the stream changed meanwhile; 9 NERSC-STOP.
set -u
export LC_ALL=C
# --- constants (the test rewrites only this block)
STREAM=/home/agent/estimators-torch/out/torch_install.stream
STREAM_SHA=232b91c3e2b2cc107156d7f4dc9db93c99355eb65201432c7eb7433ee255e64a
STREAM_BYTES=229845098
STOPF=/home/agent/director-tools/hub/NERSC-STOP
LOCK=/home/agent/.cov2d/window.lock
SSH=/usr/bin/ssh
HOST=saul.nersc.gov
WALL=960
NUSER=josephrb
KEY=/home/agent/.ssh/nersc
CERT=/home/agent/.ssh/nersc-cert.pub
KNOWN=/home/agent/.ssh/known_hosts
# --- end of the constants
die() { echo "TORCHINSTALL REFUSED: $*"; exit 2; }
nostop() { if [ -e "$STOPF" ] || [ -L "$STOPF" ]; then echo "TORCHINSTALL REFUSED: NERSC-STOP exists"; exit 9; fi; [ -d "${STOPF%/*}" ] || die "the folder of NERSC-STOP is missing"; }
case "$#:${3:-}" in 2:) FLAG= ;; 3:--check-only) FLAG=--check-only ;; *) die "usage: connect_install.sh TOKEN OUTDIR [--check-only]" ;; esac
TOKEN=$1; OUTDIR=$2
[[ $TOKEN =~ ^ACK-COV2D-TORCHINSTALL-[A-Z0-9-]+$ ]] || die "the token is not a TORCHINSTALL window's"
[[ $OUTDIR =~ ^/[A-Za-z0-9._/@+-]+$ ]] || die "OUTDIR is not a plain absolute path"
case "$OUTDIR/" in */./*|*/../*) die "OUTDIR has a . or .. component" ;; esac
nostop
[ -f "$STREAM" ] && [ ! -L "$STREAM" ] || die "the stream is missing or not a plain file"
[ "$(stat -c %s -- "$STREAM")" = "$STREAM_BYTES" ] || die "the stream is not $STREAM_BYTES bytes long"
got=$(sha256sum < "$STREAM") || die "cannot read the stream"
[ "${got%% *}" = "$STREAM_SHA" ] || die "the stream is ${got%% *}, not the approved $STREAM_SHA"
[ -f "$LOCK" ] && [ ! -L "$LOCK" ] || die "no window lock"
blk=$(awk -v t="token=$TOKEN" 'BEGIN { RS = "" } { n = split($0, l, "\n"); if (l[1] == t) { print; c++ } } END { exit c != 1 }' "$LOCK") \
  || die "the token is not exactly one held window"
[ "$(printf '%s\n' "$blk" | grep -cx 'reserve=cpu=0 gpu=0 pscratch=0 cfs=0')" = 1 ] || die "the window's reserve is not all zero"
[ -x "$SSH" ] || die "no ssh"
for f in "$KEY" "$CERT" "$KNOWN"; do [ -f "$f" ] && [ -r "$f" ] || die "the key, its certificate or the known host keys are missing"; done
if [ -e "$OUTDIR" ] || [ -L "$OUTDIR" ]; then die "OUTDIR exists"; fi
if [ "$FLAG" = --check-only ]; then echo "TORCHINSTALL check-only: all checks passed, no connection made"; exit 0; fi
umask 0577                                         # files 0200, the folder 0300: written here, read by nobody before cov2d's check
mkdir -m 0300 "$OUTDIR" || die "cannot create OUTDIR"
printf 'token %s\nstream %s\nhost %s\ncommand bash -s\nstart %s\n' "$TOKEN" "$STREAM_SHA" "$HOST" "$(date -u +%FT%TZ)" > "$OUTDIR/meta.txt" || die "cannot write meta.txt"
nostop
timeout -k 10 "$WALL" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=10 \
  -o ServerAliveCountMax=3 -o ForwardAgent=no -o ProxyJump=none -o ProxyCommand=none -o StrictHostKeyChecking=yes -o UpdateHostKeys=no \
  -o UserKnownHostsFile="$KNOWN" -o GlobalKnownHostsFile=/dev/null -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$HOST" bash -s < "$STREAM" > "$OUTDIR/out.txt" 2> "$OUTDIR/err.txt"
rc=$?
echo "$rc" > "$OUTDIR/rc.txt"; echo "end $(date -u +%FT%TZ)" >> "$OUTDIR/meta.txt"
again=$(sha256sum < "$STREAM"); [ "${again%% *}" = "$STREAM_SHA" ] || { echo "TORCHINSTALL FAILED: the stream changed while it was sent (rc $rc)"; exit 3; }
if [ "$rc" = 0 ] && [ -s "$OUTDIR/out.txt" ]; then echo "TORCHINSTALL DONE rc 0: output kept for the check"; exit 0; fi
echo "TORCHINSTALL FAILED rc $rc: output kept for the check"; exit 3
