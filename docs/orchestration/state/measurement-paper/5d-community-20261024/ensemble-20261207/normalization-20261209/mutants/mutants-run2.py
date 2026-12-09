# (name, test file, mutated file, old, new) - the normalization PR, run 2 at fc9e10fe (flux_cv_*, extraction)
T, TC, TA = ("nd-unfolding/tests/test_ens_capture_refree.py", "nd-unfolding/tests/test_ens_capture.py",
             "nd-unfolding/ensemble/test_ensemble_data.py")
C, E, A = "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_common.py", "nd-unfolding/ensemble/ensemble_data.py"
S5N = "nd-unfolding/ensemble/ens_s5n_pseudo.py"
MUTANTS = [
 ("BASELINE-refree", T, C, "__BASELINE__", ""),
 ("BASELINE-capture", TC, C, "__BASELINE__", ""),
 ("BASELINE-ensemble_data", TA, A, "__BASELINE__", ""),
 # LR's three
 ("N1-side-key-dropped", TC, C, '        meta["normalization"] = norm\n', ""),
 ("N2-flux-hashed-as-float64", TC, E, "np.ascontiguousarray(flux).astype(little)", 'np.ascontiguousarray(flux).astype("<f8")'),
 ("N3-data_pot-from-another-key", TC, E, 'float(d["data_pot"]), float(d["n_nucleons"])', 'float(d["n_nucleons"]), float(d["n_nucleons"])'),
 # the rest of the checks
 ("N4-byte-order-ignored", TC, E, '        little = flux.dtype.newbyteorder("<")\n', "        little = flux.dtype\n"),
 ("N5-non-numeric-flux-accepted", TC, E, '        if flux.dtype.kind not in "fiu":', "        if False:"),
 ("N6-complete-ignores-it", TC, C, 'and row["normalization_matches"] and not row["stop"]', 'and not row["stop"]'),
 ("N7-complete-values-unchecked", TC, C, '''                and {k: v for k, v in norm.items() if k not in run_level}
                == {k: v for k, v in normalization.items() if k not in run_level}''', "                and True"),
 ("N8-capture-without-one", TC, C, '''            raise ec.Refused("a capture needs the --npz's normalization (data_pot, n_nucleons, flux sha256)")''', "            pass"),
 ("N9-side-unbound", TC, C, "        if not ec.check_normalization(norm, recorded):", "        if False:"),
 ("N10-check-ignores-the-digest", TC, E, ' and norm["input_npz_sha256"] == input_npz_sha256', ""),
 ("N11-bad-pin-accepted", TC, E, '''        if not _is_sha256(input_npz_sha256):
            raise Refused(f"normalization: {input_npz_sha256!r} is not a sha256")''', '''        if False:
            raise Refused(f"normalization: {input_npz_sha256!r} is not a sha256")'''),
 ("N12-A-unbound", TA, A, 'record["normalization"] = common.normalization_of(d, record["input_npz_sha256"])',
  'record["normalization"] = common.normalization_of(d, None)'),
 ("N13-A-side-without-it", TA, A, '"code_sha256": wrapper_code_digests(), "normalization": record["normalization"]}',
  '"code_sha256": wrapper_code_digests()}'),
 ("N14-s5n-complete-without-it", T, S5N, "mode=mode, before=before, normalization=norm, writer=WRITER)", "mode=mode, before=before, writer=WRITER)"),
 ("N15-s5n-record-without-it", T, S5N, '"input_check": inputs, "normalization": norm}', '"input_check": inputs}'),
 # LR's settlement: the extraction block
 ("X1-block-branch-dropped", TC, C, '    elif role in ("block", "control") and item != "setA_b1":', '    elif role == "control" and item != "setA_b1":'),
 ("X2-setA_b1-as-a-universe", TC, C, '    elif role in ("block", "control") and item != "setA_b1":', '    elif role in ("block", "control"):'),
 ("X3-flux-by-prefix", TC, C, 'flux = [t for t in universes if t.rpartition("_")[0] == FLUX]', 'flux = [t for t in universes if t.startswith(FLUX)]'),
 ("X4-two-flux-accepted", TC, C, "    if len(flux) > 1:\n", "    if False:\n"),
 ("X5-unknown-role-accepted", TC, C, "    if role not in LL5D_ROLES:\n", "    if False:\n"),
 ("X6-complete-ignores-extraction", TC, C, '                and norm["extraction"] == ex\n', ""),
 ("X7-digests-not-required", TC, E, "    named = all(_is_sha256(d) for d in digests) if u else all(d is None for d in digests)\n", "    named = True\n"),
]
