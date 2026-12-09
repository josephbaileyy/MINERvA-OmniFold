# (name, test file, mutated file, old, new) - the normalization PR, at 064b8ea1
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
 ("N7-complete-values-unchecked", TC, C, '''                and {k: v for k, v in norm.items() if k != "input_npz_sha256"}
                == {k: v for k, v in normalization.items() if k != "input_npz_sha256"}''', "                and True"),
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
 ("N14-s5n-complete-without-it", T, S5N, "mode=mode, before=before, normalization=norm)", "mode=mode, before=before)"),
 ("N15-s5n-record-without-it", T, S5N, '"input_check": inputs, "normalization": norm}', '"input_check": inputs}'),
]
