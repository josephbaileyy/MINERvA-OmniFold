# Second copy of COV2D's two per-toy truth files (GO-COV2D-TRUTHS-1222, 2026-12-22)

One read-only connect, `rc 0`. Both files matched the size and sha256 in their committed null records, on NERSC and again here after the transfer.

| tune | sha256 | bytes |
|---|---|---|
| G18 | `8bf3f0c868bfbe7ec5b9330f7bcd5472bac11450ad9ef361a1cb92bd26ba2cd7` | 542304 |
| AR23 | `b3895fbb4a0d5f2f4d4c6a4b385379f35089c1dd9fc47d146317558bb454dca1` | 542304 |

- **Where:** cov2d keeps the copies outside the repository, in a folder only its account can read. Neither file was opened as an array.
- **Scripts:** launcher `58dd7adb77c8b44561a0228bb363dde41c5f3c8adec501b11bb8597d2fbc0417`, sent script `e4ce179a630b8c8bfbc8364fc65de3e82b8432512450bb402ac92bd2b28ce6bc`. They are not committed, because the sent script names a protected path.
- **Limit:** this is one more copy, not an archive. A tape copy would need its own GO.
