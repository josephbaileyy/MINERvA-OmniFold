# Version 2's assembly in version 1's layout

Nothing here is a result. PRELIMINARY (not released) applies to every file the converter writes from real inputs.

Version 1's later steps read `s1_assemble.py`'s file. Version 2's assembly (`v2_s1_assemble.py`) has another layout, so
`nd-unfolding/v2_to_s1_layout.py` writes it in version 1's:

    python3 v2_to_s1_layout.py convert --assembly A.npz --assembly-sha256 .. --readout A.json --readout-sha256 .. \
        --inputs INPUTS.json --definition-label 139 --definition pv-ladder/readouts/h2_definition.json --out NEW.npz

- `f` and every covariance block are copied byte for byte. The functional matrix `U` is version 1's own.
- `meta` names the source: `converted_from` holds the assembly's, the readout's and the inputs file's sha256.
- Only the 16 reporting cells: a projection is refused.
- `check` compares a converted pair with its source again. `convert` runs it before and after it writes.

**Tests:** `nd-unfolding/tests/test_v2_to_s1_layout.py`, 11 tests. `trial_end_to_end.py` runs the whole path on a made-up ensemble
and compares the result with version 1's own assembler on the same products (`trial_end_to_end.txt`).
