# V_F's two inputs for version 2, `nd-unfolding/v2_vf_inputs.py` (infra-247, 2026-12-22)

`fd_vf_addition.py block` reads V_F and L from two files, and checks V_F = L C_e L^T with the data product's C_e. The committed files fit version 1's C_e only, so version 2 needs its own pair before that step. **Not run on version 2's C_e:** it doesn't exist yet. What the program writes is PRELIMINARY.

```
python3 -I -B nd-unfolding/v2_run_zen.py nd-unfolding/v2_vf_inputs.py --product <139 fd_data_product_cpl.json> SHA256 \
    --s1 <139 s1_assembly.npz, in version 1's layout> SHA256 --out DIR
```

**When:** after the C_PL chain's data product, before `vf-block`. The profile then names `V_F.csv` and `vf_inputs.json` as `fd_vf_addition`'s `v_f_csv` and `blocks5d_json`, in both `SOURCES` and `PINS`.

**What it does.** The director's ruling is recorded in `../v2-20261130/vf-carry-20261222/README.md`: the three band factors stay version 1's, measured at 135 MeV, and L and the eigenmode ranks come from version 2's own C_e. The program reads the factors from version 1's `blocks5d.json` by its sha256 and calls `b5d_build.fluctuation_block`, the function that made version 1's V_F, unchanged. The ruling's label is in the record.

**Checks, each of which stops the program before it writes anything:**

| | |
|---|---|
| R | version 1's C_e gives version 1's committed V_F and L, to 1e-12. This comes before the given files are opened |
| D | both inputs by sha256; the S1 file holds C_e and its meta record, which says that it was made with the 139 definition; the product's C_e is that file's, bit for bit |
| M | C_e is finite and symmetric, and all 16 modes are kept. With a lost mode the function would leave that mode's factor out without saying so |
| W | L is symmetric and commutes with C_e, V_F = L C_e L^T, and V_F - C_e is symmetric, all to 1e-12; the CSV reads back bit for bit; neither output exists |

If one of the two files is made by someone else during the run, that file stays and neither of the program's is left. `vf-block` also checks that V_F - C_e has no negative mode and that the final covariances are positive definite. Those need the other covariance terms, so they are only checked there.

The record names the OpenBLAS copy and core. It also gives the ratio of the eigenvalues on both sides of the two band edges (ranks 4 and 5, ranks 8 and 9). Near 1, small changes of C_e could move a mode into the next band. Version 1's are 1.11 and 1.56.

**Tests:** `python3 nd-unfolding/tests/test_v2_vf_inputs.py`. With version 1's C_e, `vf-block`'s own reader and checks accept the two files, and its arrays are version 1's to 1e-12. With a made-up C_e of known modes, each mode gets its band's factor. `mutants_v2_vf_inputs.py`: 39 broken copies, all caught (`mutants-v2-vf-inputs.txt`). Codex reviewed the program; its nine findings and the answers are on #2691.

On version 1's real product and S1 file the program stops at D, because that S1 file names no definition (`on-version-1s-files.txt`).
