# A3R16: the A3 rounding probe on the 16 reported cells, on data (package; NOT YET RUN)

**State (2026-11-28):**
- The declaration is committed and pushed: `A3R16-DECLARATION.md`, sha256 `79c806ac…`, accepted by the director.
- The package below is written and tested, and has had one independent read (Grok; 9 findings, all fixed). Nothing has connected to NERSC, and no reading on data exists.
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
| `a3r16_remote.py` | remote reader, fed on stdin; O_NOATIME/O_NOFOLLOW; tar on stdout; writes nothing | `ec5d1332051732e680d0874207fbbc9d7bc3dca406e5c6436f202d1c69641611` |
| `a3r16_verify.py` | laptop verifier: tar vs the remote manifest and the 2026-11-09 pins; writes `data/`, `MANIFEST.tsv`, `SHA256SUMS` | `27dfa8a40397d278ad50a2eab64bc4d34a38e6b24d1885bbdbf6b5d5dfb051d8` |
| `a3r16_fetch.sh` | the connect wrapper: local gates, cert, fence, one fetch, verify | `811deb9dc17324a8caf4a280b3e5f7482843ce16bba3bb79982c3978af223051` |
| `a3r16_analyze.py` | controls C-PIN, C-INPUT, C-A3, C-CENTRAL, C-FINITE, then readings R1–R4 | `037d80e1b3c952efc193736fd45a28efac728480deb0995010ab6a15a12cd6f2` |
| `test_a3r16.py` | 35 tests: remote on a fake tree (incl. the os.open flags), verifier, analysis controls and readings (incl. a planted .pyc), real pins, the pseudo-data script, wrapper gates | `8e85734107e51096137dc04bfa72203a5e2f4b202ebf1e47e7675a250aba99f1` |
| `mutants_a3r16.py` | 33 mutants on temp copies; each must fail the suite | `b224f5d752088fe41c34bfb00a7c2962d3bae940f74d651e4cccd1bb47b39211` |
| `power_a3r16.py` | the whole chain on the synthetic fixture: clean, then three perturbations | `cbb9e2010139699e59c5085b8c9d63755375c7f3954ce3675a12366b85aabe6c` |
| `receipts/test_a3r16.txt` | `Ran 35 tests … OK` | `8ea5c58e3c02b85e6dd139f8ebbb20bf13e9d3434f87585f0b7acf4429759d29` |
| `receipts/mutation.txt` | baseline passes; `MUTANTS: 33 of 33 killed`; package files unchanged | `ab8313320d64f6abb4a110bb36fbc658505eefd80f46bc09a0f6893e453d5cd0` |
| `receipts/power-test.txt` | `POWER OK 4` | `6927f37ad7b8bc922641292b953eef3dd286868a44a56f37414f5bec73aead2f` |
| `receipts/check-only.txt` | the wrapper's local gates in `--check-only` mode; no connect | `f47d6359ec0da0cbfa8d3008fa37c8e2bf68d417bbd07394ec73c05d0c89f5aa` |
| `pseudo-data-fdstab/fdstab_r16.py` | the pseudo-data reading (below) | `2e6d42d0dd91962ea1508153d0939648bd3f4dfef5fe662f36691c1e2c77ccbd` |
| `pseudo-data-fdstab/fdstab_r16.json` | its record | `5959ef667d856fad011215f08cd2692e287bfdb41ded38cd4829ba114bbb7238` |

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
- On a host that has O_NOATIME, `test_no_noatime_refuses` is skipped and the `R-noatime-default` mutant is not
  exercised. The flags test (`test_every_read_uses_rdonly_noatime_nofollow`) covers the bit itself.

**No test or check here reads the analysis note.** The declaration's quotes of `sec5_multidim.tex:119-122` are pinned
"at b2d46f6d" as text only.

## Independent read (Grok, 2026-11-28; `reads/grok-20261128/`)

**The read:**
- grok-4.7 at reasoning effort high, `--sandbox read-only`, `--disallowed-tools Write`, stdin closed.
- It ran from a fresh directory holding only a `git archive` of this directory at 1339addf.
- The prompt says to read only inside that directory and to compute nothing on data files. It quotes the producer's
  lines.
- A probe ran first. stderr was empty, with no "sandbox could not be applied" line.
- **Verdict:** BLOCKERS=2, MAJORS=2, MINORS=5. All nine are fixed in the next commit:

| # | level | finding | fix |
|---|---|---|---|
| 1 | BLOCKER | the fence's `sacct; echo; squeue` discarded sacct's failure | `&&`-chained, with a `--- fence end` marker that must be present; static test |
| 2 | BLOCKER | a timestamp-valid `__pycache__` .pyc could run instead of the hashed source | imports under a fresh empty `sys.pycache_prefix`, no bytecode written, refuse if any appears; test plants such a .pyc (a control shows a plain import uses it); mutant `A-pycache` |
| 3 | MAJOR | `fdstab_r16.py` did not enforce its input pins, and its output was unlabeled | refuses unless both sha256 and R00–R15 hold; `"pseudo_data": true`; exit 9 refusals; tests; mutants `F-pin`, `F-label` |
| 4 | MAJOR | the suite could not see the os.open flags | the harness logs every flags value; the test requires O_RDONLY, noatime and O_NOFOLLOW and no create/write bit; mutants `R-nofollow`, `R-noatime-flag` |
| 5 | MINOR | exit codes outside the documented set | explicit usage exit 2; remote wraps main, exit 9; verifier and analysis catch all exceptions, exit 9 |
| 6 | MINOR | readings computed before C-FINITE; C-A3 refusal printed a jmax value | inputs checked finite and positive first, readings only after; the refusal text gives only the name and the relative difference |
| 7 | MINOR | `assess_receipt.json` named in the declaration but not pinned | added to PINS (`84266e30…`); `data_upcast_equals_data_R: true` required; test; mutant `A-assess` |
| 8 | MINOR | unchecked statuses (date, code.txt, timestamps) | each checked, refusing with its code |
| 9 | MINOR | stat window: post-open fstat without mtime; closing compare without st_dev | both added |

**Also from the read:**
- The test perturbations were tightened to 1e-11, and mutant `A-rtol-1e-10` was added.
- R4 (d_c) is now asserted.
- A test checks the declared PINS against this checkout.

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
