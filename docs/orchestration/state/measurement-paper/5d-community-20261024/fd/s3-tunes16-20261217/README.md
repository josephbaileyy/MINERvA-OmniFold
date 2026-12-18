# S3 ruling 1 producer: GENIE v3 tunes on R00–R15 (s3-tunes16-20261217)

Owner: tier3-design. Status: **RUN on the real npz 2026-12-18 (`tunes16-run-20261218T042831Z.json`); 22 tests OK. Step 4 stays CLOSED.**
The real npz come from the CFS copy by a separate fetch package (route A, its own GO and window). Nothing here has
connected to NERSC or opened a data file.

## Rulings

- DIR-RULING-S3-TUNES-VS-DATA-20261214, ruling 1: add GENIE v3.04.00 AR23_20i_00_000 and G18_10a_02_11b to the v2
  sixteen-region comparison as descriptive, post-hoc rows. v1 is unchanged. The rows are not part of the calibrated
  joint tests.
- DIR-RULING-S3-ROWS-OWNER-20261217: tier3-design owns steps 1–3. Step 4 (the join with data) is CLOSED until gates
  (a) and (b) are committed ((b) is; (a) is not yet). Its owner is decided then, with COVFIX exposure weighed.
- DIR-RULING-S3-ROWS-DEFS-20261217: option (i), "generator definitions". Exact analysis-definition rows rebuilt from
  the gst are an optional upgrade, recorded in the declaration.

## Gates (nothing here is put beside data values before both are committed)

- (a) B4's tune is named in a committed record (DECISION-20261207c-joseph-limitations-choices.md:77). Owner: the director,
  who rules by 2026-12-19T20:00Z.
- (b) **DONE 2026-12-17** (the director: "Gate (b) is CLOSED"). PR #2275 merged at
  a589aa196a1a48ef4eef8c53a98cbf2028479652 (the DECISION and the mutant record, 15/15) and #2277 at
  558099f8f27c7bb3dfa1bdda580d51e8ace445db (r2, mutants 17/17, limitation-resolver's owner read CLEARED). The
  held-out-tune replicas (2 × 2,000 at G18 and AR23). Owner: tier3-design; the ceiling was 2026-12-19T18:00Z.
  - The mechanism is LL5D A2 rev 4.2, bound in DECISION-20261209b. It makes no change to `ll5d_b.py`: the ensemble
    wrapper's override in `ens_ll5d_b.py` admits ids 51..2,000 for one stat call. (The 2026-12-17 text called it
    "the ll5d_b amendment", which was wrong.)
  - The director ruled the two open rows in DIR-RULING-S3-GATEB-20261217: in this campaign, `union_xsec` only; and A2's
    coinciding seeds accepted. They are recorded in `DECISION-20261217-director-s3-gate-b.md` (PR #2275).
  - (b) closes when that DECISION, the mutant record and limitation-resolver's owner read (2026-12-19) are committed.

## Step 2 (DONE 2026-12-17, records only)

Every `s5p_stage1_inspect.H2_EDGES` value lies exactly on the gen5d grid for both tunes, and the note's fine grid
(`s5p_stage1_inspect.FINE`) equals the gen5d edges on all five axes. So the npz alone gives exact cell sums.

## What `s3_tunes16.py` does

- **Inputs:** the two npz (`genie_v3_{ar23,g18}_xsec5d.npz`), pinned by size and sha256 (also in the committed
  `../receipts-f1/run/cluster/f1b3/f1b3-SHA256SUMS`), their committed `.meta.json`, and
  `nd-unfolding/pv-ladder/readouts/h2_definition.json`. It has no data input.
- **Checks:** each refusal exits 2 and writes nothing.
  - members, edges and shape against the fine grid;
  - the embedded meta against the committed meta;
  - phase space (gen_to_xsec5d.py's: truth muon pT [0,4.5], p|| [1.5,60], theta_mu < 20 deg, CC);
  - per nucleon (the quantity in cm^2/nucleon; the GENIE CV convention "sigma_totcc/13 x N_bin/N_cc");
  - closure: sum(density x volume) = sigma x n_in_grid / N_cc, to 1e-9;
  - the event counts.
- **Output:** one JSON. For each tune, 16 cells (cm^2/nucleon), their stat error, nevt, the unreported part and the grid
  total, plus the code and input digests, the label and the gate.
- **Label:** "generator definitions". The measured definition shift for the same GENIE extraction
  (FD-GENCMP-REPORT.md:89-92) is at most 0.062 sigma per cell (GENIE CV) and 0.063 (GENIE + MEC). It was not measured
  for AR23 or G18. <!-- absence-ok: scope of the cited table, whose rows are only GENIE CV, GENIE + MEC, NuWro and GiBUU; wording per DIR-RULING-S3-ROWS-DEFS-20261217 -->


## Tests (`test_s3_tunes16.py`)

- Cell values against an independent box assignment.
- A runtime trace of every `open()`: only the inputs, the output and Python's own modules are allowed. A planted data
  open is caught.
- Every refusal above, each writing nothing; no overwrite.
- An npz outside `--repo` is refused, and the output cites each npz by its repo path (`npz_path`), so the committed
  receipt names the committed input (added 2026-12-18: the receipt-artifact check refused a bare `npz` name).

## Commands

Fleet python: `PATH=/home/agent/miniconda3/bin:$PATH PYTHONPATH=`.

```
python3 -I -B test_s3_tunes16.py
python3 -I -B s3_tunes16.py --repo <repo> --npz ar23=<path> --npz g18=<path> --out <new json>   # the committed copies under ../s3-npz-fetch-20261217/npz-20261218T022415Z/
```

## Still to do

1. DONE 2026-12-18: the CFS npz fetch (`../s3-npz-fetch-20261217/`, #2281; DIR-GO-S3NPZFETCH-20261218); npz in #2294.
2. The declaration paragraph (step 3): post hoc, descriptive, not in the family. It names the shared SuSAv2 2p2h
   overlap (G21_11b shares AR23's) and records option (ii) as an optional upgrade.
3. DONE 2026-12-18: the run on the committed npz at 9f0fa945, rc 0 at 04:28:31Z: `tunes16-run-20261218T042831Z.json`
   (sha256 203b09f8) and its console, committed unread at 588e2a98. Read after commit: for each tune the 16 cells sum to
   its grid total and the unreported part is 0. An earlier run (02:31:11Z, scratch copies) could not be committed, since its
   JSON named the npz by bare filename only; it was not read and is superseded (sha256 2f57d4c8, kept out of the tree).
   Not put beside any data value: step 4 is CLOSED until gate (a).
