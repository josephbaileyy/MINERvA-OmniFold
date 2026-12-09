# (name, test file, mutated file, old, new) — #1900 delta-read (read 2) fixes, at ef599627
T, TA, TG = ("nd-unfolding/tests/test_ens_capture_refree.py", "nd-unfolding/ensemble/test_ensemble_data.py",
             "nd-unfolding/tests/test_code_guard.py")
C, A = "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_data.py"
S5N = "nd-unfolding/ensemble/ens_s5n_pseudo.py"
MUTANTS = [
 ("BASELINE-refree", T, C, "__BASELINE__", ""),
 ("BASELINE-code_guard", TG, C, "__BASELINE__", ""),
 ("BASELINE-ensemble_data", TA, A, "__BASELINE__", ""),
 # BLOCKER 1
 ("D-B1-names-off", T, C, "    if odd or not expected:\n", "    if False:\n"),
 ("D-B1-check-not-called", T, C, "        check_product_names(expected)\n", ""),
 # BLOCKER 2
 ("D-B2-marker-unchecked", T, C, "        if listed != written:\n", "        if False:\n"),
 ("D-B2-marker-not-passed", T, C, "checked = validation_rerun(rerun[0], rerun[1], run, marker, klass)",
  "checked = validation_rerun(rerun[0], rerun[1], run, None, klass)"),
 ("D-B2-complete-ignored", T, C, 'if comp.get("pass") is not True or not all(r.get("pass") is True for r in crow):',
  "if False:"),
 ("D-B2-duplicates-ignored", T, C, "if len(written) != len(side) or len(done) != len(crow):", "if False:"),
 ("D-B2-hex-unchecked", T, C, "not all(_hex64(d) for d in digests) or ", ""),
 ("D-B2-class-unchecked", T, C, "if klass is not None and klass not in classes.get(name, ()):", "if False:"),
 ("D-B2-refs-untied", T, C, 'if len(set(refs)) != len(refs) or set(refs) != set(checked["products"]):', "if False:"),
 ("D-B2-relocation-accepted", T, C, 'if not isinstance(a3, dict) or "pins_pair" in a3:', "if not isinstance(a3, dict):"),
 # BLOCKER 3
 ("D-B3-scan-off", TG, C, "    producer_tree_scan(root, dirs)                       # before any import", "    pass"),
 ("D-B3-blob-unchecked", TG, C, "elif blobs.get(rel) != _git_blob(full.read_bytes()):", "elif False:"),
 ("D-B3-dirlink-ok", TG, C, 'bad[os.path.join(cur, sd)] = "a symlinked directory"', "pass"),
 ("D-B3-pyc-ignored", TG, C, 'IMPORTABLE = (".py", ".pyc", ".so", ".pyd")', 'IMPORTABLE = (".py", ".so", ".pyd")'),
 ("D-B3-toplevel-off", TG, C, "if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root.resolve():",
  "if top.returncode != 0:"),
 ("D-B3-dir-symlink-ok", TG, C, "if d.is_symlink() or d.resolve() != root.resolve() / d.relative_to(root):", "if False:"),
 ("D-B3-cache-off", TG, C, "    if shadows:\n", "    if False:\n"),
 ("D-B3-after-scan-off", TG, C, "        producer_tree_scan(Path(dirs[0]).resolve().parent, dirs)\n", ""),
 ("D-B3-foreign-root-ok", T, C, "        if root not in roots:\n", "        if False:\n"),
 ("D-B3-s5n-after-weak", T, S5N, 'cap.origins_after(mods["_producer_dirs"], mode.pinned_code())',
  'cap.module_origins(mods["_producer_dirs"], {})'),
 # BLOCKER 4
 ("D-B4-norefs-ok", TG, C, '    if not references:\n        raise ec.Refused("reproduction mode with no --code-reference',
  '    if not references:\n        return None\n        raise ec.Refused("reproduction mode with no --code-reference'),
 ("D-B4-139-ok", TG, C, 'if self.definition != "135":', "if False:"),
 # MAJORs
 ("D-M6-direct-npz", T, C,
  "    stray += sorted(n for n in npz_listing(out) - set(before) if n not in expected and n not in sides)\n", ""),
 ("D-M6-meta-object", T, C, '                if not isinstance(meta, dict) or not isinstance(prod_meta, dict):\n'
  '                    raise ValueError("a meta is not a JSON object")\n', ""),
 ("D-M4-recheck-noop", T, C, "                if ec.sha256_file(path) != want:", "                if False:"),
 ("D-M4-s5n-verdict-ignores", T, S5N, ' and record["inputs_after"]["pass"])', ")"),
 # (A) the side from the stored column
 ("D-A-side-precast", TA, A, 'np.asarray(saved, np.float64), maps["good"].ravel(order="C")',
  'weights, maps["good"].ravel(order="C")'),
]
