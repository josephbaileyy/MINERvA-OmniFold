# PTMC-BINDING-3 pre-flight on the real fetched inputs (2026-12-01): 7/7 PASS, committed before the re-score

**The command,** from the binding checkout at `0a806a58`, which is M‴ `436baaa0` plus the binding commit (PINS-B3.json):

```
cd 2d-unfolding/ptmc && PINS=launch/bound/PINS-B3.json && ROWS=$(python3 -c "import json;print(json.load(open('$PINS'))['rows'])") \
  && ~/ptmc-pyroot-venv/bin/python3 ptmc_preflight_inputs.py --tree ~/ptmc-score-20261201/tree --d4 ~/ptmc-score-20261201/d4 \
     --repo <the binding checkout> --rows ~/ptmc-sessions/q-rows/oofvc_rows.npz --rows-sha256 "$ROWS" --pins "$PINS"
```

**The inputs** are the same fetched files the STOPped score used (`../score-20261201/`):
- the D4 products extracted from `d4.tar.gz` (`38cecfaf…`);
- the rows from S0's fetch;
- the tree S2 built.

**The result:** rc 0 (`preflight-rc.txt`) and empty stderr. Every check printed PASS (`preflight-output.txt`, verbatim):
- check_bytes (tree, own, rows, driver edges);
- the committed cells;
- the committed central marker;
- the staging manifest;
- the publication 000 and E_R 001;
- the products bound to their markers and the readout.

The pre-flight computes no IBU, T, bar or reading, and prints no counts or values. The re-score's command goes to the
director for a GO.
