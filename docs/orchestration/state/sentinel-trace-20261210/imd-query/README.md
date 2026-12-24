# IMD QUERY: GENIE's interaction tags and final states for the 1,327 q3-undefined rows (ran on 2026-12-10)

**By** the `ibu-chi` lane (Claude Opus 5.5), 2026-12-10, at the director's request (pull-forward work). **Status:
RAN on 2026-12-10 at 15:55Z, once** (DIR-GO-IMD-20261210). Record: `run-20261210/`. As planned before the run: it runs once, on the director's GO naming `connect_imd.sh`'s
sha256, inside a cov2d window. The director gave it the lowest window priority, after T0's smoke.

It tests the hypothesis in [`../README.md`](../README.md): the 1,327 EVW5D rows whose truth q3 is undefined are inverse
muon decay (ν_μ e⁻ → μ⁻ ν_e on atomic electrons). It also reads the same tags for the 1,474 W-undefined rows, which
serve as the contrast population.

**MEASURES:** for each of the two populations, these per-row values as stored: GENIE's `mc_intType`, `mc_current`,
`mc_incoming`, `mc_incomingE`, `mc_targetZ`/`A`/`Nucleon`, `mc_Q2`, the full final-state particle list, and the
census of `mc_intType` over all 32,849,103 rows.
**CANNOT AUTHORIZE:** a change to the 5D signal definition, a catch bin, or any note wording. The director ruled on
these on 2026-12-10 (`../README.md`).
**NOT CITABLE FOR:** what MINERvA's signal definition, or Ref. [7]'s, does with this process. That is a
MINERvA-definition question.

## 1. Source: MP-2's S1 dumps, not a fresh truth-tree scan

The query reads MP-2's twelve S1 dumps, `/pscratch/sd/j/josephrb/measurement-paper/phase1/mp2/s1/s1_<pl>.npz`
([`S0-S1-REPORT.md`](../../measurement-paper/phase1/mp2/S0-S1-REPORT.md) S1).

- Each dump holds, in MCgen row order, the MasterAnaDev `Truth` entry that every one of the 32,849,103 rows joins to
  (C2, all rows matched).
- The scalars are `mc_intType`, `mc_current`, `mc_incoming`, `mc_incomingE`, `mc_targetZ/A/Nucleon`, `mc_Q2` and
  `mc_nFSPart`. The dumps also carry `mc_primFSLepton`, `mc_incomingPartVec` and the `mc_FSPart*` list.
- So the join key the sentinel record proposed (C2) is already applied. The query needs no MasterAnaDev file and no
  ROOT.
- The EVW5D rows are MCgen rows (C1 admitted them bitwise). The global row is `mcgen_row0 + i`.

**Real-input evidence for the premises:**
- *The members exist under these names.* `s1_receipt.json` records the dump code as sha256 `22129d9a…`, which is
  `measurement-paper/phase1/mp2/mp2_s1_dump.py` at `fa6345435`. That version saves `g2_<MC column>`,
  `MAD_SCALARS[3:]`, `MAD_VEC4`, the `fs_*` arrays and `fs_offsets` (`np.savez(fn_out, **rec)`). The later commit
  `2953727fc` changes only the E_avail control's pion constant.
  - eav139's defratio job 62897721 read the `g2_*`, `fs_pdg`/`fs_E`/`fs_offsets` and `mc_primFSLepton` members of these
    same twelve files, at the same sha256 pins, on 2026-12-08.
  - That run's JSON records `rows_nonfinite_q3: 1327`
    (`../../v2-20261130/eavail139/defratio-20261208/receipts/fetch-20261209/defratio.json`).
- *The input atimes stay put.* The same job read them O_NOATIME and recorded unchanged atimes (2026-10-24, the S1
  write).
- *Not yet tested on real input:*
  - `env -i` launching the `omnifold_py310` interpreter on a login node. If it fails, it fails before any input is
    opened.
  - The float32 (pT, p∥) digest of S1's stored values. C1's bitwise admission says MCgen is that cast.
  - In either case the reader refuses, rather than reporting wrong values.

## 2. What runs, and where

- **One connect:** `connect_imd.sh <its sha256> <cov2d token>`. It makes one ssh to `saul.nersc.gov`, a login node:
  - no sbatch, no job, no deploy;
  - the reader `imd_remote.py` goes on stdin as a private snapshot, hashed against `READER_SHA`;
  - the remote command is
    `env -i PATH=/usr/bin:/bin HOME=… OMP/OPENBLAS/MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 nice -n 19 ionice -c 3 /global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python -I -B -`.
- **Reads:** the twelve dumps, 13,702,781,002 bytes in all (the sum of the receipt's sizes, by command), each through one descriptor opened
  `O_RDONLY|O_NOATIME|O_NOFOLLOW`. Each file is hashed in full, rewound, and loaded member by member.
  - Nothing else is opened, apart from the interpreter's own files.
  - Before the open, the reader lstats each path: a regular file, owned by the uid, at the pinned size.
  - After reading each file it stats again. An atime or identity change stops the run with exit 4 and no JSON.
- **Writes on NERSC:** none (no file, directory or bytecode cache).
- **Output:** one JSON line on stdout into the laptop OUT. The connect does not print it: the OUT is committed before
  it is read.
  - **Expected size about 2 MB.** That is 2,801 rows at about 0.2 kB, plus about 15k particles at about 95 B. It was
    calibrated on the synthetic run: 60 rows and 156 particles give 31.8 kB.
  - **Bounded by about 15 MB,** if every row had S1's maximum of 55 particles.
- **Wall:**
  - **Expected 5–10 minutes** on a niced, idle-class login process.
  - **Basis:** defratio's compute job hashed and loaded the same 13.7 GB in 130.8 s (`defratio.json` `wall_s`).
  - **The connect's alarm is 1,800 s.** The cert gate requires 2,700 s.
- **Memory:** one member is loaded at a time, then indexed and freed. The largest is `fs_*` of 1M at about 32M
  entries.
- **Cost:** 0 node-hours (a login process).

## 3. Controls (pass rules fixed before any number is read)

The reader (`imd_remote.py`) exits 3 with no JSON on any failure, and names the control:

| | control | pass rule |
|---|---|---|
| Q0 | O_NOATIME | exists on the platform. Only the tests pass `allow_atime` |
| Q1 | each dump | its realpath equals its path (no symlink in any component); regular, owned by the uid; size and sha256 equal to `S1_PINS` (the receipt's bytes and `s1_npz_sha256.txt`, held equal by a test); (dev, inode, size, mtime) unchanged across lstat, open and load |
| Q2 | rows | each dump's `n_rows`/`mcgen_row0` equal to the pins; the pins contiguous and summing to 32,849,103; the `mc_intType` census sums to the same |
| Q3 | the selection | non-finite `g2_MC_q3` and non-finite `g2_MC_W` disjoint. Their sorted global rows and float32 (pT, p∥) reproduce `ROW_PINS`, which is [`pins.txt`](pins.txt) from `imd_pins.py` on the EVW5D central `weights.npz` (`0fceefcd…`): q3 1,327 `d8482094…`/`d812c221…`, W 1,474 `248da768…`/`3971e940…`. `g2_MC`, `g2_MC_pz` and `g2_MC_eavail` are finite on every row |
| Q4 | particles | `fs_offsets` start at 0, never decrease and end at the particle count; at every selected row they equal `mc_nFSPart` |
| — | atime and identity | unchanged after each file (exit 4). On any stop, every path lstat-ed so far is re-stat-ed and an atime move is named |

A non-finite output value (for example `mc_Q2`) is written as `null` and counted (`nonfinite_output_values`), not
refused.

The laptop verifier (`imd_verify.py OUT`) exits 7 on any failure:
- V1: rc 0, the last stderr line `IMD-DONE q3=1327 W=1474`, and the line before it giving s.out's exact byte count
  and sha256.
- V2: the sent reader is `READER_SHA`.
- V3: a single JSON line, with no NaN or Infinity, the schema, and Q0–Q4 literally `true`.
- V4: the inputs are the pins' paths, sha256 values and sizes, with atimes unchanged.
- V5: each population's rows and (pT, p∥), recomputed from the JSON, reproduce `ROW_PINS`. Every column has one
  entry per row, and the offsets agree with `mc_nFSPart`.

## 4. The readings (fixed now; `imd_verify.py` prints them after V1–V5 pass)

- **R0:** the `mc_intType` census over all rows.
- **R1:** per population, the censuses of `mc_intType`, `mc_current` and `mc_incoming`.
- **R2:** per population, the final-state PDG sets with |pdg| ≥ 10⁹ left out (nuclei and GENIE pseudo-particles), and
  the number of rows that contain one.
- **R3:** per population, the minimum and median `mc_incomingE`, and the share at or above the threshold
  E_th − 1 MeV. E_th = (m_μ² − m_e²)/(2 m_e) = 10,923.1 MeV ([`../imd-threshold.txt`](../imd-threshold.txt); a test
  holds the two equal).
- **R4:** per population, the censuses of `mc_targetNucleon` and `mc_targetZ`.
- **R5 (q3 rows):** |E_ν + m_e − Σ E_FS|, the energy balance for a target electron at rest. A row with a null
  (non-finite) FS energy or E_ν has no balance: it is counted separately and does not meet the rule.
- **The IMD rule** counts the q3 rows that meet all four parts:
  - the final state, without nuclear codes, is exactly {ν_e, μ⁻} = (12, 13);
  - `mc_incoming` is 14;
  - E_ν ≥ E_th − 1 MeV;
  - |E_ν + m_e − Σ E_FS| < 1 MeV.

  If 1,327 of 1,327 meet it, the hypothesis holds on these final states. If fewer do, the readout says which parts
  fail.

**Not decided here:**
- *The code-to-name mapping of `mc_intType`.* No repo source defines it, so the codes print raw. The IMD rule does not
  use them.
- *Whether Ref. [7]'s signal includes the process.*

## 5. Fence inputs for cov2d

From the lane's pre-check, `fence_inputs_imd.py` → [`fence-inputs.txt`](fence-inputs.txt) at the package commit.
cov2d runs its own fence; this is its input.

- **The complete NERSC touch list:**
  - the twelve dump paths;
  - their directory, which is never listed (only the twelve fixed names are lstat-ed);
  - the interpreter `/global/homes/j/josephrb/.conda/envs/omnifold_py310/bin/python` (executed, not read as data).
- **None of these is EQUAL to, UNDER or ABOVE any of the 36 protected paths or the union of
  `cov2d_protected_paths` at M.** See `fence-inputs.txt` for the counts.
- **Node class and open:**
  - login × pscratch, with the reader's own `O_RDONLY|O_NOATIME|O_NOFOLLOW` open.
  - cov2d's f82440e2 re-classification, which the director ruled on 2026-12-01, lifted the pscratch suspension:
    read_noatime is SAFE on login and compute × pscratch at 4 MiB and at 2 GiB/39-day.
  - **Outside that measured band:** `s1_1M.npz` is 2,468,716,890 bytes (above 2 GiB), and the files are about 47 days
    old (above 39). Whether that band covers this read is cov2d's call.
  - The nearest precedent is defratio's compute-node read of these exact files, with atimes unchanged.
- **Atime-named files that name these paths:** defratio's submit snapshot (`…/defratio-20261208/receipts/submit-20261208/`
  atime list and stats). cov2d ruled on 2026-12-08 that a later fence touching `…/mp2/s1` names them as a
  submit-time stat snapshot, not as non-access evidence.
- **No job,** so no sacct row and no job-name family. The login process is visible only through the OUT's `utc.txt`
  (start, end) and the JSON's `host`.
- **Reserve:** gpu 0, pscratch 0.
- **Purge:**
  - The dumps' last atime is 2026-10-24 (defratio's stat). The O_NOATIME read does not refresh it.
  - defratio's README puts purge eligibility at about 2026-12-19, and its connect refused within 7 days of that, from
    about 12-12.
  - **So this query must run before about 2026-12-19.** If it waits past that, the source may be gone, and the fallback
    is a full MasterAnaDev truth-tree scan by identity (a larger job, not packaged here).

## 6. Files and commands

| file | role |
|---|---|
| `imd_remote.py` | the reader (stdin to the login node), sha256 = `READER_SHA` in `imd_verify.py` and `connect_imd.sh` |
| `connect_imd.sh` | the one connect (gates: GO sha 2, token 2, power 3, window 3, reader 3, cert 4) |
| `imd_verify.py` | the laptop verifier and readout |
| `imd_pins.py`, `pins.txt` | the row pins from `weights.npz` |
| `test_imd.py` | the reader and verifier on twelve synthetic S1 dumps with every member and S1 dtype; every refusal; the pins held to the receipt, `s1_npz_sha256.txt`, `pins.txt` and `../imd-threshold.txt` |
| `test_connect_imd.py` | the connect on a private copy: a stub ssh, a stub pmset, a temporary window lock, real ssh-keygen certificates |
| `mutants_imd.py` | mutants of the reader, verifier and connect, run on a detached worktree copy with a baseline |
| `fence_inputs_imd.py`, `fence-inputs.txt` | the lane's fence pre-check |
| `receipts/` | the suites, mutants and fence output at the package commit; `read-r1/`, the second read (Copilot CLI, gpt-6-luna) with its dispositions |

```
# pins (local, read-only)
python3 -I -B imd_pins.py ~/ibu-chi-ops/proj5d-r2-20261210/inputs > pins.txt
# tests and mutants (TMPDIR a short private dir)
python3 -I -B test_imd.py -v; python3 -I -B test_connect_imd.py -v; python3 -I -B mutants_imd.py
# on the GO, inside cov2d's window
connect_imd.sh "$(shasum -a 256 connect_imd.sh | cut -d' ' -f1)" ACK-COV2D-… --check-only   # then without --check-only
# after the OUT is committed
python3 -I -B imd_verify.py <OUT>
```

Python 3.12.2, numpy 1.26.4 on the laptop. On NERSC: omnifold_py310, recorded in the JSON. The S1 run recorded
Python 3.10.19 and numpy 2.2.6.
