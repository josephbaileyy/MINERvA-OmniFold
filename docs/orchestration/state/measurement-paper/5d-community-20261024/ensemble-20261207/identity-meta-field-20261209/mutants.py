# (name, test file, mutated file, old, new) - product_identity_sha256's meta_field
TA, E = "nd-unfolding/ensemble/test_ensemble_data.py", "nd-unfolding/ensemble/ensemble_common.py"
MUTANTS = [
 ("BASELINE-ensemble_data", TA, E, "__BASELINE__", ""),
 ("I1-tag-is-the-field-name", TA, E, 'h.update(b"meta\\0" + json.dumps(meta', 'h.update(meta_field.encode() + b"\\0" + json.dumps(meta'),
 ("I2-loop-excludes-only-meta", TA, E, "for name in sorted(k for k in arrays if k != meta_field):", 'for name in sorted(k for k in arrays if k != "meta"):'),
 ("I3-meta-read-only-from-meta", TA, E, "    if meta_field in arrays:\n        meta = strip_per_run(json.loads(str(arrays[meta_field])))",
  '    if "meta" in arrays:\n        meta = strip_per_run(json.loads(str(arrays["meta"])))'),
 ("I4-link-ignores-meta_field", TA, E, "product_identity_sha256(product_arrays, meta_field)", "product_identity_sha256(product_arrays)"),
]
