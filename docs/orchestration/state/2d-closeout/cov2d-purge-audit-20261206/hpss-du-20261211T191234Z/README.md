# HPSS per-directory sizes of /home/j/josephrb (cov2d, 2026-12-11)

<!-- absence-ok: this README records one status run and its output file -->

The director asked for this on 2026-12-11, after the ENSEMBLE universes archive brought m3246's HPSS to about 98% of
quota. It gives Joseph per-directory sizes for choosing between more allocation and deleting superseded archives.

- `status.txt`: the raw output of `cov2d_status.sh TOKEN OUTDIR 63027160 --hpss-du`.
  - Script: `~/cov2d-ops/rev11-installed/status/cov2d_status.sh`, sha256
    `eb301a8da3adc127e0dc7572923adc33a551c9e8d76d229920cb053548359afb`, installed on the director's OK after the director
    diffed it.
  - Window: zero-reserve status window `ACK-COV2D-STATUS-20261211T191234Z` (`token.txt`), released at 19:12:46Z.
  - The `== hsi du` section has three columns: 512-byte blocks, file count, directory. Its last line is hsi's total:
    1056851213 blocks, 152 files, 541,107,820,712 bytes.
  - The run made one read-only `hsi -q "du -s /home/j/josephrb/*"`. It read HPSS metadata only, with no member listing
    and no data read.
- Whether to delete or keep any archive is not decided here. That is Joseph's call, through the director.
