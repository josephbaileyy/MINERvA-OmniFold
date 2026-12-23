# The generator records' hydrogen half at DEF 139

**Status, 2026-12-22: built and tested locally. Nothing submitted yet.**

**Any DEF 139 value committed here is preliminary and not released.**

Three of the comparison's records (`gdefs`, `gch` and later `gnat`) need free-proton samples. `gencmp139-20261222` rebuilt only
GENIE on CH and carbon NuWro and GiBUU at DEF 139 (E_avail with the 139.57 MeV pion mass). This package makes the rest of what
`gdefs` and `gch` read:

| output | read by | made with |
|---|---|---|
| `h139/nuwro_H_*`, `h139/gibuu_H_*` (8 variants each) | gdefs, gch | `nd-unfolding/fd_gencmp_rebuild.py`, unchanged |
| `gibuu_H_alt_139.npz` | gch, row `CH_alt_weight` | MP3-C's own functions and alternative (b) weight |
| `genie139/mp3a_fine_genie_cv.npz` | gch, row `CH_genie_hydrogen` | `mp3a_build.py`'s `one()`, unchanged |

NuWro's available energy is fixed when its events are flattened, so NuWro hydrogen is first flattened again from the 30 original
event files. GiBUU and GENIE store the particles, so only the converter changes.

## Rules fixed before the run

**The 135 records are reproduced first, through the same code. The tolerance is zero: every comparison is bit for bit.**

1. **Flattening.** The 135 macro on each event file must give the pinned 135 flat file in all 12 branches and the event total.
   That also identifies the event files, which have no recorded digest. The 139 file may differ only in E_avail, and only by a
   whole number of charged pions times 0.00457 GeV (to 1e-6 of a pion).
2. **135 arrays.** NuWro and GiBUU hydrogen must equal the committed MP3-B and MP3-C arrays; the alternative weight must equal
   MP3-C's; GENIE's hydrogen and carbon must equal MP3-A's (`REF135.json` holds the digests).
3. **139 arrays.** The alternative-weight step's ordinary-weight arrays must equal the rebuild's. GENIE must reproduce order 3's
   139 product.

A failure stops everything that rests on it, and there is no fallback.

**Two 135 checks depend on old scratch files.** Whether these survive is not known; the submit step lists them.

- The other seven variants of each 135 sample are compared with the 2026-11 rebuild's own files. Any that are gone are reported
  as NOT COMPARED.
- GENIE's 135 step needs the two frozen 135 products. If either is gone it reports NOT DONE, and GENIE's 139 hydrogen then rests
  on rule 3 alone.

**What has no check at 139:** no earlier 139 hydrogen product exists. NuWro and GiBUU hydrogen rest on rules 1 and 2 and on the
driver's own event-alignment test.

## Steps

1. **Submit** (NERSC: one connect): `bash connect_gencmpH139.sh <sha> <token> submit --check-only`, then the same without
   `--check-only`. It writes the code into one new folder `/pscratch/sd/j/josephrb/gencmpH139-<UTC>` (no clone), checks that all
   183 inputs exist, lists the native NuWro-on-CH files by name and size, and submits ONE job.
2. **Fetch** after the job ends (one read-only connect, its own window): the same with `fetch gencmpH139-<UTC>`. No npz is printed.
3. **Commit each OUT** under `receipts/` before reading it.
4. **Copy home** `out/` in a third window, with a `copyhome-20261222` set. That set is not written yet.

## Limits for the GO

| | |
|---|---|
| job | one debug node, `m3246_g`, 30 minutes at most (0.5 node-h); uses no GPU |
| expected time | about 10 minutes (EST: the 135 rebuild of all six samples took 4 minutes; the 60 flattenings are untimed) |
| scratch | about 2 GB and 450 files, all in the new folder; 1.55 GB of it is the staged hydrogen copies |
| source files | the hydrogen files and pinned inputs are read without changing their access times; some are also opened normally, which moves their access times: order 3's staged GENIE files (by ROOT), and four files of `s5p-20260926/gen5d_fluxfix/` in GENIE's 135 step (`genie_cv_xsec5d.npz`, `genie_cv_xsec5d_full.npz`, `phi_t.npz`, `phi_t.json`) |

## Not tested here

There is no ROOT on this machine. The GiBUU steps ran end to end on synthetic events, where the MP3-C reader and the driver
agreed bit for bit. The flattening, NuWro's histograms and GENIE were stubbed, so the job's own 135 controls are their first
real test.

## Not in this package

- **gnat** needs the native NuWro-on-CH sample. If its event files still exist it is a later step; if not, it stays a dated 135
  record with no 139 number beside it (the director, 2026-12-22).
- **gover** is a projected value: it waits for the projection declaration and the director's go-ahead.
- The chi2 values need v2's covariance.

## Files

`mk_gencmpH139.py` writes `INPUTS-H139.sha256`, `HYDROGEN.sha256`, `REF135.json`, `submit_remote.sh` and the launcher; `--check`
compares them. `job.sh` and `hyd139.py` run on the node. `def135/` holds the 135 converters and macro that differ from today's,
each checked against its recorded 135 digest. Its `.py` files are stored as `.py.txt`, because
they are frozen data and not live code; they are sent under their real names. `NUWRO-RAW.sizes` comes from the 04:49Z listing. Tests:
`python3 -B tests/test_gencmpH139.py` (needs numpy).

**Cannot authorize:** a connect, a job, or any claim.
