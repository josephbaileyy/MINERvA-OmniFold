# The M4 launchers (committed late, 2026-12-07)

These three launchers ran under their GOs on 2026-12-03 and 12-04, but until now they existed only on the laptop, in
`~/ibucov-data/launchers-m4/`. Their runs' launcher stdouts were committed (for example
`launcher-gpurepro-m4-20261203T235349Z.txt`), but the scripts were not. The director ruled on 2026-12-07 that they go
into the next PR to main. The bytes are unchanged, and `SHA256SUMS` is their own sums file, checked here with
`shasum -a 256 -c`.

| script | sha256 |
|---|---|
| `launch-redeploy-m4.sh` | `fac0de1dfb8461163545153e1359c627ecc1af6baaf6cfd859669988ebd4581c` |
| `launch-gpu-repro-m4.sh` | `deb973de75a68c88ee57c31adc137d5ba4cc3a0699bc11cf0127eaabd97c4b2c` |
| `launch-gpu-fetch-repro-m4.sh` | `6e54496033cf931faa5d2a6b570f59a0ef6300559e176d3eb6464522423eed11` |

The local copies are removed only after this PR merges.
