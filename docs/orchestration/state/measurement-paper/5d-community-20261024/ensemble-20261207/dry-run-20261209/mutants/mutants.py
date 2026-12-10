"""ENS_DRY_RUN mutants: (name, mutated file, [(old, new), ...]); each run against test_ens_dry_run.py on a copy.
LR's seven (D1-D7), then the rest of the switch, the PW rule and the end."""
T = "nd-unfolding/tests/test_ens_dry_run.py"
C, E = "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_common.py"
W = {k: f"nd-unfolding/ensemble/ens_{k}.py" for k in ("s5n_pseudo", "s5p_nullexp", "pvl_unfold", "ll5d_b")}
HOOKS = 'dry = [(self.s5e_trace, "measured_side"), (self.s5n, "refine"), (self.onc, "omnifold_loop")] if self.dry_run else []'
IF_DRY = "    if dry:                                       # ENS_DRY_RUN: nothing after the stop runs, nothing is written"
MUTANTS = [
 ("BASELINE", C, []),
 # LR's
 ("D1-stop-after-the-first-write", C, [('            self._dry_stop("unfold")()', "            pass"),
   ("        self.s5n.write_product = self._write_product\n",
    '        self.s5n.write_product = self._dry_stop("unfold") if self.dry_run else self._write_product\n')]),
 ("D2-stop-with-ENS_DRY_RUN-unset", C, [("    v = os.environ.get(DRY_RUN_ENV)", '    v = os.environ.get(DRY_RUN_ENV, "1")')]),
 ("D3-PW-name-without-the-marker", C, [("        if DEBUG_PW_NAME.fullmatch(d.name) and _debug_pw_marker(d):",
                                        "        if DEBUG_PW_NAME.fullmatch(d.name):")]),
 *[(f"D4-{k}-PASS-path-runs-complete", W[k], [(IF_DRY, "    if False:")]) for k in W],
 ("D5-no-refine-hook", C, [(HOOKS, HOOKS.replace(' (self.s5n, "refine"),', ""))]),
 ("D6-no-measured_side-hook", C, [(HOOKS, HOOKS.replace('(self.s5e_trace, "measured_side"), ', ""))]),
 ("D7-fires-on-the-unfold-only", C, [(HOOKS, "dry = []")]),
 # the rest
 ("D8-no-omnifold_loop-hook", C, [(HOOKS, HOOKS.replace(', (self.onc, "omnifold_loop")', ""))]),
 ("D9-DryRunStop-an-Exception", E, [("class DryRunStop(BaseException):", "class DryRunStop(Exception):")]),
 ("D10-s5p-switch-after-imports", W["s5p_nullexp"], [
   ("            cap.dry_run_switch(Path(parse_writer_argv(wargv).out))      # before any producer import", "            pass")]),
 ("D10-pvl-switch-after-imports", W["pvl_unfold"], [
   ("            cap.dry_run_switch(Path(parse_writer_argv(wargv).out).parent)   # before any producer import",
    "            pass")]),
 ("D10-s5n-switch-after-imports", W["s5n_pseudo"], [
   ("            cap.dry_run_switch(expected(parse_writer_argv(split_candidate(wargv)))[0])   # before any producer import",
    "            pass")]),
 ("D10-ll5d_b-switch-after-imports", W["ll5d_b"], [
   ("            cap.dry_run_switch(Path(parse_writer_argv(wargv).out))      # before any producer import", "            pass")]),
 ("D11-true-accepted", C, [('    if v != "1":', '    if v not in ("1", "true"):')]),
 ("D12-normal-run-under-a-PW", C, [("        if pw is not None:\n            raise ec.Refused(f\"{out} lies under the debug PW",
                                     "        if False:\n            raise ec.Refused(f\"{out} lies under the debug PW")]),
 ("D13-linked-marker-accepted", C, [("        st = os.lstat(d / DEBUG_PW_MARKER)", "        st = os.stat(d / DEBUG_PW_MARKER)")]),
 ("D14-s5n-line-role-not-the-record-s", W["s5n_pseudo"], [
   ('        return cap.dry_run_end("ens_s5n_pseudo", WRITER, mode.role,', '        return cap.dry_run_end("ens_s5n_pseudo", WRITER, "pseudo",')]),
 ("D15-hooks-not-restored", C, [("            for (m, n), f in zip(dry, dry_orig):", "            for (m, n), f in ():")]),
 ("D16-a-later-stop-accepted", C, [("        if not c.dry_run or step != c.dry_step:", "        if not c.dry_run:")]),
 ("D17-FAIL-path-exits-0", C, [('        print(f"DRY-RUN FAIL no-estimator-hook writer={writer} role={role}", flush=True)\n'
                               '        print(json.dumps({wrapper: "STOP", "dry_run": True, "writer_rc": rc}), flush=True)\n'
                               '        return rc_stop',
                               '        print(f"DRY-RUN FAIL no-estimator-hook writer={writer} role={role}", flush=True)\n'
                               '        print(json.dumps({wrapper: "STOP", "dry_run": True, "writer_rc": rc}), flush=True)\n'
                               '        return 0')]),
]
