# A3R16: the A3 rounding probe on the 16 reported cells, on data (package; NOT YET RUN)

**State (2026-11-28):**
- The declaration is committed and pushed: `A3R16-DECLARATION.md`, sha256 `79c806ac…`, accepted by the director.
- The package below is written and tested. Nothing has connected to NERSC, and no reading on data exists.
  <!-- absence-ok: this lane's own run state; no A3R16 session has been opened (no GO yet) -->
- **Next steps:**
  1. the director's binding;
  2. one independent read (Grok, arranged by the director);
  3. cov2d's fresh ack;
  4. the sacct/squeue fence and the cert check;
  5. the director's GO for one login session (aim 11-29 or 11-30, after PTMC's 13:43Z check);
  6. then the fetch, `a3r16_analyze.py`, and the receipt.
- **The purge deadline:** the inputs' last recorded access (11-09 stat) is 2026-10-08, so they become purge-eligible
  around 2026-12-03.

**Authority:** Joseph's direct yes, via the director, 2026-11-28, to building it. The connect waits for its own GO.

## Files

| file | role | sha256 |
|---|---|---|
| `A3R16-DECLARATION.md` | readings, controls and caveats, fixed before any number | `79c806acb2c4cfd66441472cd1f7c3a7bffe372a6b93bee4c4f9522d44120a32` |
| `a3r16_remote.py` | remote reader, fed on stdin; O_NOATIME/O_NOFOLLOW; tar on stdout; writes nothing | `9e3096a491d3e0b0bc12108054546187979bce0af3010fea6bf68d468d5af5a2` |
| `a3r16_verify.py` | laptop verifier: tar vs the remote manifest and the 2026-11-09 pins; writes `data/`, `MANIFEST.tsv`, `SHA256SUMS` | `3a259a08e36a0ae02b9949dd08eb148aa07e6b6cf7b23db60ad4af7ca1dc472d` |
| `a3r16_fetch.sh` | the connect wrapper: local gates, cert, fence, one fetch, verify | `9d441856d21dfc7c2b47fcd87af1302b4dd1921f4d9bb36078bec2b47620bdf7` |
| `a3r16_analyze.py` | controls C-PIN, C-INPUT, C-A3, C-CENTRAL, C-FINITE, then readings R1–R4 | `ed69c18f4a759ab5050e72c6f46cc75013fe16840dd53436dcaf2494a56d9f6a` |
| `test_a3r16.py` | 29 tests: remote on a fake tree, verifier, analysis controls and readings, wrapper gates | `463ed0ababdc181e4e6312281e27df6b0d28454aed310a6630eff5561a3e35ab` |
| `mutants_a3r16.py` | 26 mutants on temp copies; each must fail the suite | `266a324988e68838ae76f31604219c77effd6664da6543d99980d82215c67582` |
| `power_a3r16.py` | the whole chain on the synthetic fixture: clean, then three perturbations | `cbb9e2010139699e59c5085b8c9d63755375c7f3954ce3675a12366b85aabe6c` |
| `receipts/test_a3r16.txt` | `Ran 29 tests … OK` | `bd38ac47236a86dbcebbe8d457a1deb1db7dd9299fd9ca113fb01612a62b466b` |
| `receipts/mutation.txt` | baseline passes; `MUTANTS: 26 of 26 killed`; package files unchanged | `95de45e53e45970a6a1d5d290f24816f8846efe30bafa9e8481d4c6995ffe575` |
| `receipts/power-test.txt` | `POWER OK 4` | `c31ed50dd57922f204b4252bf9b7869ce637af5060a819a3fec6f5469dccc461` |
| `receipts/check-only.txt` | the wrapper's local gates in `--check-only` mode; no connect | `0934815dcf25d3445940a3c519ccf12ae39314fb92cd9d0dcc3b24e6c79c0963` |
| `pseudo-data-fdstab/fdstab_r16.py` | the pseudo-data reading (below) | `3ef9b623ff18817a6920dd3dc9f1b9846cfa2fa78362d08a0469f2dd22fd48c6` |
| `pseudo-data-fdstab/fdstab_r16.json` | its record | `5e3b94ba5eb659ca2fe006ff9c6db1c651123dd7a8c360556d415b578c5f59f6` |

## How it will run (after the GO)

```
bash a3r16_fetch.sh ~/a3r16-data/run1                 # one login session; exit 0 prints "A3R16 FETCH OK: 103 files ..."
python3 -I -B a3r16_analyze.py ~/a3r16-data/run1 <clean checkout of main> <new record path>
```

**What the wrapper does, fail-closed, with no signals:**
- **Local gates,** each refusing with its own exit code:
  - the helpers' sha256;
  - origin/main's `a3_rounding_shifts.json` on blob `455ec80a`;
  - more than 30 minutes left on the cert.
- **The fence:** one ssh for `sacct` (14 days, PD/R/RQ/S) and `squeue --me`, both recorded. It refuses on any `s5e*`
  or `a3r16*` job of mine.
- **The fetch:** one ssh, in which `/usr/bin/python3 -I -B -` reads the remote reader on stdin under `env -i`,
  `nice 19` and `ionice -c 3`.
  - Its last stderr line must be `FETCH-DONE 103 files`.
  - On any refusal it writes no manifest, and the verifier then refuses.
- **The verifier** checks every member against the remote manifest (size, sha256, atime unchanged) and against its
  2026-11-09 pin.

**The analysis** runs the producer's own lines 147, 148, 150 and 151 verbatim (C-A3), pinned by their text sha256
`01aee82c…`. Every repo module it imports must be pinned, and the four key modules must load from the checkout.

**What the tests don't cover:**
- The wrapper's cert and fence gates need ssh and a live cert, so they are read, not mutated (the C2-EFF precedent).
- The remote reader's uid check needs a foreign-owned file, which the harness cannot make.
- O_NOFOLLOW is behind the S_ISREG lstat check, which the symlink test exercises.

**No test or check here reads the analysis note.** The declaration's quotes of `sec5_multidim.tex:119-122` are pinned
"at b2d46f6d" as text only.

## Preservation (the director's ruling, 2026-11-28)

- The fetch directory `~/a3r16-data/run1/` stays outside the repo.
- The receipt commits:
  - the three data npz (`data_R_upcast`, `data_R_jitteredge1`, `data_R_jitteredge2`; about 2.9 MB);
  - `SHA256SUMS` and the remote `MANIFEST.tsv`.
- The 100 boot files stay local only.
- No HPSS.

## Pseudo-data reading (labeled; not data)

`pseudo-data-fdstab/fdstab_r16.py` reads the following, from a checkout of main:
- FD-STAB's `cell_sd` for configuration (e): the relative rounding SD on R00–R15 over the base and 51 edge-safe
  jitters, on a GiBUU-like pseudo-experiment (`fd/receipts-stab-a1r/readout/readout-2/fd_stab.json`, sha256
  `653356ae…`);
- the reported total σ, sqrt(diag C_rep)/f (`fd_data_product_vf.json`, `1a37b082…`, key
  `C_total_plus_C_resp_plus_C_PL5D_plus_DeltaC_e`). It reproduces the record's own `relative_sigma` to 1e-12.

Its output is byte-identical to the pricing computation of 2026-11-28:

| | median over R00–R15 | max |
|---|---|---|
| rounding SD / total σ | 0.0036 | 0.0075 (R06) |
| rounding SD / cell cross section | 0.032% | 0.065% (R03) |

**Caveats:**
- It is an SD over 52 rounding realizations, not A3's max-of-two shift.
- It is on pseudo-data, not data.
- For scale, on s5e's 153 functionals FD-STAB's control gave a mean median of 0.759 and a mean max of 6.83, against
  data's 0.78 and 2.58 (the record's `data_sigma_equivalent_factor` is 1.569).
- It does not replace the data reading that this package will make.
