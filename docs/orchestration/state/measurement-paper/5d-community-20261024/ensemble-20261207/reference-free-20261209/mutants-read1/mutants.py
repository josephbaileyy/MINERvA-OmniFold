# (name, test file, mutated file, old, new) — #1900 read-1 fixes
T, TA, TL = "nd-unfolding/tests/test_ens_capture_refree.py", "nd-unfolding/ensemble/test_ensemble_data.py", "nd-unfolding/tests/test_ens_ll5d_b.py"
C, E, A = "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_common.py", "nd-unfolding/ensemble/ensemble_data.py"
MUTANTS = [
 ("BASELINE-refree", T, C, "__BASELINE__", ""),
 ("BASELINE-ll5d_b", TL, C, "__BASELINE__", ""),
 ("BASELINE-ensemble_data", TA, A, "__BASELINE__", ""),
 ("B1-noref-off", T, C, "clash = sorted(set(expected) & set(release_products()))", "clash = []"),
 ("B1-npz-names-off", T, C, 'odd = [n for n in expected if not n.endswith(".npz")]', "odd = []"),
 ("B2a-rerun-optional", T, C, '''    if rerun is None:
        raise ec.Refused("C-SAMECODE: no rerun-check of the validation (--validation-rerun)")
    return {"pass": True, "validation": {"done": str(Path(validation).resolve()), "sha256": expect_sha256},
            "rerun": validation_rerun(rerun[0], rerun[1], run), "files": files}''', '''    return {"pass": True, "validation": {"done": str(Path(validation).resolve()), "sha256": expect_sha256},
            "rerun": None, "files": files}'''),
 ("B2a-remade-unchecked", T, C, 'r.get("remade_sha256") != written[name]', "False"),
 ("B2a-saved-unchecked", T, C, 'r.get("saved_sha256") != saved.get(name)', "False"),
 ("B2a-memberset-unchecked", T, C, 'ms.get("missing") != [] or ms.get("extra") != []', "False"),
 ("B2a-rowset-unchecked", T, C, ' or set(names) != set(written) or set(names) != done', ""),
 ("B2a-row-pass-unchecked", T, C, 'if r.get("pass") is not True or r.get("remade_sha256")', 'if r.get("remade_sha256")'),
 ("B2b-no-preflight-s5n", T, "nd-unfolding/ensemble/ens_s5n_pseudo.py", '            preflight(wargv, mode, opts["producer_repo"])\n', ""),
 ("B2b-no-pinned-s5n", T, "nd-unfolding/ensemble/ens_s5n_pseudo.py", 'load_modules(opts["producer_repo"], pinned=mode.pinned_code())', 'load_modules(opts["producer_repo"])'),
 ("B2b-tracked-off", T, C, "if blobs[root].get(rel) != _git_blob(raw):", "if False:"),
 ("B2b-pinned-off", T, C, "elif pinned and path.name in pinned and", "elif False and"),
 ("B2b-guard-cache-off", T, C, "            if key != self._guard_key:\n", "            if False:\n"),
 ("B3-dotdot-off", T, C, '    if any(c in (".", "..") for c in str(d).split(os.sep)):\n        raise ec.Refused(f"C-INPUT: {d} has a . or .. component', '    if False:\n        raise ec.Refused(f"C-INPUT: {d} has a . or .. component'),
 ("B3-realpath-off", T, C, 'if recs[0].get("realpath") != os.path.realpath(d):', "if False:"),
 ("B3-onerror-off", T, C, "onerror=stop)", "onerror=None)"),
 ("B3-double-placement-off", T, C, 'if placed.setdefault(e["name"], d) != d:', "if False:"),
 ("B4-receipt-glob", T, E, '''["git", "-C", str(repo), "--literal-pathspecs", "ls-files", "-z", "--error-unmatch", "--",''', '''["git", "-C", str(repo), "ls-files", "-z", "--error-unmatch", "--",'''),
 ("B4-receipt-glob-both", T, E, '''        r = subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", "ls-files", "-z", "--error-unmatch", "--",
                            e["receipt"]], capture_output=True)
        path = Path(repo) / e["receipt"]
        listed = r.stdout.decode(errors="replace").split("\\0")
        if r.returncode != 0 or listed[:1] != [e["receipt"]] or''', '''        r = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--error-unmatch", "--",
                            e["receipt"]], capture_output=True)
        path = Path(repo) / e["receipt"]
        if r.returncode != 0 or'''),
 ("B4-ratio-second-read", T, C, "rho = embedded_rho_bytes(raw)", "rho = embedded_rho_bytes(ratio.read_bytes())"),
 ("B4-ratio-parse-before-pin", T, C, '''            raw = ratio.read_bytes()                    # ONE read: pinned, then parsed (read 1, B4)
''', '''            raw = ratio.read_bytes()                    # ONE read: pinned, then parsed (read 1, B4)
            embedded_rho_bytes(raw)
'''),
 ("M6-complete-stray-off", T, C, '"pass": bool(ok and not stray)', '"pass": bool(ok)'),
 ("M6-complete-unreadable-raises", T, C, "            except Exception as exc:                    # an unreadable file FAILS its row", "            except ZeroDivisionError as exc:                    # an unreadable file FAILS its row"),
 ("M7-ll5d-narrow-catch", T, "nd-unfolding/ensemble/ens_ll5d_b.py", "        except cap.STOP_ERRORS as exc:", "        except ec.Refused as exc:"),
 ("M7-pvl-narrow-catch", T, "nd-unfolding/ensemble/ens_pvl_unfold.py", "        except cap.STOP_ERRORS as exc:", "        except ec.Refused as exc:"),
 ("Q1-census-no-dir-off", T, C, 'if self.opts.get("dir_census") and not dirs:', "if False:"),
 ("Q1-signal-named-off", T, C, "if self.free and key in fields and fields[key] is None:", "if False:"),
 ("Q2-abbrev-off", T, C, "    if abbreviated:\n", "    if False:\n"),
 ("Q2-candidate-out-off", T, C, 'if any(x == "--out" or x.startswith("--out=") for x in argv[:sep + 1]):', "if False:"),
 ("LL5D-memberset-missing-off", TL, "nd-unfolding/ensemble/ens_ll5d_b.py", ' and not member_set["missing"]\n', "\n"),
 ("LL5D-remade-sha-off", TL, C, 'out["remade_sha256"] = r_sha', 'out["remade_sha256"] = None'),
 ("A-M5-executed-off", TA, A, "if {path.name: digest for path, digest in code.items()} != want:", "if False:"),
 ("A-M5-tracked-call-off", TA, A, "        common.check_tracked(code, a.producer_repo)\n", "        pass\n"),
 ("A-M5-class-substring", TA, A, 'if not isinstance(classes, list) or row["class"] not in classes:', 'if row["class"] not in classes:'),
 ("A-M6-stray-off", TA, A, "    if stray:                                       # ONE product per member", "    if False:                                       # ONE product per member"),
 ("A-M6-rehash-extra-off", TA, A, '"pass": not changed and not extra}', '"pass": not changed}'),
]
