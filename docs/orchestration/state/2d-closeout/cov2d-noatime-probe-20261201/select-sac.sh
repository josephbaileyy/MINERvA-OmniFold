#!/bin/bash
# cov2d rev-3 sacrificial-file selection (read-only): lstat-walk of josephrb's CFS dir, pruning the protected
# xr-input directory; regular files of this user, 1-8 GiB, atime and mtime both > 30 days old; single link.
# Prints: atime_epoch mtime_epoch size nlink path, oldest atime first, at most 40. No file is opened.
set -u
R=/global/cfs/cdirs/m3246/josephrb
X=$R/two-d-followup-20261010/xr-input
echo "utc $(date -u +%FT%TZ) host $(hostname)"
timeout 600 nice -n 19 find "$R" -xdev -path "$X" -prune -o -type f -user "$(id -un)" -links 1 -size +1G -size -8G \
  -atime +30 -mtime +30 -printf '%A@ %T@ %s %n %p\n' 2> /tmp/cov2d-sac-find.err > /tmp/cov2d-sac-find.out
echo "find rc $? ; err lines $(wc -l < /tmp/cov2d-sac-find.err)"
sort -n /tmp/cov2d-sac-find.out | head -40
echo "candidates $(wc -l < /tmp/cov2d-sac-find.out)"
rm -f /tmp/cov2d-sac-find.out /tmp/cov2d-sac-find.err
