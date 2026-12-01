#!/bin/bash
# cov2d sacrificial-file selection (read-only): lstat-walk of josephrb's CFS dir, pruning the protected
# xr-input directory; regular files of this user, 1-8 GiB, atime and mtime both > 30 days old; single link.
# Rev 4: the two SAC files spent in rev 3 (2026-12-01) are excluded by path. Rev 5: so are the four spent in the
# rev 4 run (2026-12-01, receipts bac9e099).
# Prints: atime_epoch mtime_epoch size nlink path, oldest atime first, at most 40. No file is opened.
set -u
R=/global/cfs/cdirs/m3246/josephrb
X=$R/two-d-followup-20261010/xr-input
P3F=$R/mnv-p3f-pet-fullevent-final/runEventLoopOmniFold_P3F_PET_FE_
echo "utc $(date -u +%FT%TZ) host $(hostname)"
timeout 600 nice -n 19 find "$R" -xdev -path "$X" -prune -o -type f -user "$(id -un)" -links 1 -size +1G -size -8G \
  -atime +30 -mtime +30 ! -path "${P3F}BeamAngleX_0_1B.root" ! -path "${P3F}BeamAngleX_1_1B.root" \
  ! -path "${P3F}BeamAngleY_0_1B.root" ! -path "${P3F}BeamAngleY_1_1B.root" \
  ! -path "${P3F}Muon_Energy_MINERvA_0_1B.root" ! -path "${P3F}Muon_Energy_MINERvA_1_1B.root" \
  -printf '%A@ %T@ %s %n %p\n' 2> /tmp/cov2d-sac-find.err > /tmp/cov2d-sac-find.out
echo "find rc $? ; err lines $(wc -l < /tmp/cov2d-sac-find.err)"
sort -n /tmp/cov2d-sac-find.out | head -40
echo "candidates $(wc -l < /tmp/cov2d-sac-find.out)"
grep -c -e 'BeamAngleX_0_1B.root' -e 'BeamAngleX_1_1B.root' -e 'BeamAngleY_0_1B.root' -e 'BeamAngleY_1_1B.root' \
  -e 'Muon_Energy_MINERvA_0_1B.root' -e 'Muon_Energy_MINERvA_1_1B.root' /tmp/cov2d-sac-find.out | sed 's/^/spent files listed: /'
rm -f /tmp/cov2d-sac-find.out /tmp/cov2d-sac-find.err
