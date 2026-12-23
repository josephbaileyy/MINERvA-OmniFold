#!/usr/bin/env python3
"""Mutants of the KNOWN_ISSUES 113 fix-validation mode (nd-unfolding/ensemble/fixval/): each replaces one exact text
(present exactly once) in one file of a temporary ``git archive`` copy of nd-unfolding at HEAD, runs the suites, and
restores the file. Never touches the working tree. A mutant is killed when a suite exits non-zero; the CONTROLS (no
behaviour change) must survive. Baseline first: every suite must pass on the unmutated copy.

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fixval-20261212/mutants_fixval.py [--only NAME]...
        [--overlay-ref REF --overlay nd-unfolding/s5c_unfold.py ...]

With ``--overlay-ref``, each ``--overlay`` path is replaced in the copy by its blob at REF (the KNOWN_ISSUES 113 fix's
files), so the suites' real-code tests (``RealForwarding``) run instead of skipping; every run then FAILS on any
skipped test.

Exit 0 only when the baseline passes, every mutant is killed and every control survives.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(subprocess.run(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
CORE = "nd-unfolding/ensemble/fixval/fixval_core.py"
LL5D = "nd-unfolding/ensemble/fixval/ens_ll5d_fix.py"
IDEN = "nd-unfolding/ensemble/fixval/ens_identity.py"
EDF = "nd-unfolding/ensemble/fixval/ens_data_fix.py"
A3_DIR = "docs/orchestration/state/measurement-paper/5d-community-20261024/a3-relocation-20261209"
#: test_ens_data_fix's ensemble_data world reads the producer's 2D module and the cov2d fence
EDF_COPY = ("2d-unfolding/unfold_2d_omnifold_unbinned.py",
            "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/rpd-reco/p0e1-20261126/"
            "production-config.ready.json",
            # swap 6's committed reference (test_ens_data_fix CommittedReference): the pinned release and one product
            "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/RELEASE-MANIFEST.tsv",
            "docs/orchestration/state/measurement-paper/5d-community-20261024/s1/readout/s1_assembly/S1seed45_b1_j101.npz")
SUITES = ("nd-unfolding/tests/test_ens_ll5d_fix.py", "nd-unfolding/tests/test_ens_identity.py",
          "nd-unfolding/tests/test_ens_data_fix.py")

MUTANTS = {
    # the fix's declared files
    "FX-sha-unchecked": (CORE, "    if not (isinstance(expect_sha256, str) and _HEX64.fullmatch(expect_sha256)):",
                         "    if False:"),
    "FX-extra-key": (CORE, 'set(doc) != {"schema", "pr", "head", "files"} or \\', "False or \\"),
    "FX-pr-bool": (CORE, "type(pr) is int and pr > 0", "isinstance(pr, int) and pr > 0"),
    "FX-head": (CORE, "isinstance(head, str) and _HEX40.fullmatch(head)", "isinstance(head, str)"),
    "FX-empty-files": (CORE, "    if not isinstance(files, dict) or not files:", "    if not isinstance(files, dict):"),
    "FX-basename": (CORE, '_BASENAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\\.py")', '_BASENAME = re.compile(r".*")'),
    # the code guard
    "G-declared-tracked": (CORE, '        if len(hits) != 1:\n            raise ec.Refused(f"fix validation: the declared',
                           '        if len(hits) > 1:\n            raise ec.Refused(f"fix validation: the declared'),
    "G-declared-digest": (CORE, "        if have != want:\n            raise ec.Refused(f\"fix validation: the deploy's",
                          "        if False:\n            raise ec.Refused(f\"fix validation: the deploy's"),
    "G-undeclared-digest": (CORE, '            if have != want:\n                bad[key] = {"want": want, "have": have, "file"',
                            '            if False:\n                bad[key] = {"want": want, "have": have, "file"'),
    "G-no-delta-ok": (CORE, "        if not delta:\n", "        if False:\n"),
    "G-effective-is-reference": (CORE, "                effective[key] = declared[base]\n",
                                 "                effective[key] = want\n"),
    "G-no-code-ok": (CORE, '        if not files:\n            raise ec.Refused(f"fix validation: {Path(ref).name} records',
                     '        if False:\n            raise ec.Refused(f"fix validation: {Path(ref).name} records'),
    "G-no-refs-ok": (CORE, '    if not references:\n        raise ec.Refused("fix validation: no --code-reference',
                     '    if False:\n        raise ec.Refused("fix validation: no --code-reference'),
    # c, c_b and power
    "C-mask-ignored": (CORE, "    m = pass_truth\n", "    m = np.ones(len(w_truth), bool)\n"),
    "C-dn-zero-kept": (CORE, "    comp[nz] = ofin[nz] / dn[nz]\n    return",
                       "    comp[nz] = ofin[nz] / dn[nz]\n    comp[~nz] = ofin[~nz]\n    return"),
    "C-order-F": (CORE, 'return comp.ravel(order="C")', 'return comp.ravel(order="F")'),
    "R-pm-dropped": (CORE, "    return w_truth * pm\n", "    return w_truth * 1.0\n"),
    "R-stream-unchecked": (CORE, "    if pm.shape != (n,) or not np.all(np.isfinite(pm)) or np.any(pm < 0) or "
                                 "np.any(pm != np.round(pm)):", "    if False:"),
    "P-threshold-zero": (CORE, "POWER_MIN_FRAC = 0.5", "POWER_MIN_FRAC = 0.0"),
    "P-always": (CORE, '"pass": bool(n_a > 0 and fail >= POWER_MIN_FRAC * n_a)}', '"pass": True}'),
    "P-no-cells-ok": (CORE, "bool(n_a > 0 and fail", "bool(n_a >= 0 and fail"),
    # one product
    "Row-identity-ignored": (CORE, 'ok = bool(identity["passes"] and pw["pass"]', 'ok = bool(pw["pass"]'),
    "Row-power-ignored": (CORE, 'identity["passes"] and pw["pass"] and code["pass"]', 'identity["passes"] and code["pass"]'),
    "Row-code-ignored": (CORE, ' and code["pass"] and rest["pass"]', ' and rest["pass"]'),
    "Row-rest-ignored": (CORE, ' and rest["pass"]\n', "\n"),
    "Row-a3-ignored": (CORE, '              and all(v["pass"] for v in a3.values()))', "              and True)"),
    "Row-manifest-sha": (CORE, "    if s_sha != saved_sha256:\n", "    if False:\n"),
    "Row-xsec-in-rest": (CORE, 'rest_r = {k: v for k, v in r_arr.items() if k != "xsec_flat"}', "rest_r = dict(r_arr)"),
    "Row-pins-saved-unchecked": (CORE, 'got["saved"] == old and got["remade"] == new and relocation_verdict',
                                 'got["remade"] == new and relocation_verdict'),
    "Row-per-run-unchecked": (CORE, '"one_sided": one_sided, "pass": not one_sided}', '"one_sided": one_sided, "pass": True}'),
    "Code-declared-digest": (CORE, "good = key in rc and key in sc and rc[key] == declared[base] and isinstance",
                             "good = key in rc and key in sc and isinstance"),
    "Code-one-sided": (CORE, "good = key in rc and key in sc and rc[key]", "good = key in rc and rc[key]"),
    "Code-empty-ok": (CORE, "    if not out:\n        ok = False", "    if not out:\n        ok = True"),
    "Code-not-normalized": (CORE, "            rc[key] = sc[key]\n", "            pass\n"),
    "Doc-missing-ignored": (CORE, 'all(r["pass"] for r in rows) and not member_set["missing"]', 'all(r["pass"] for r in rows)'),
    # C-SAMECODE: the fixval record
    "CD-schema": (CORE, 'doc.get("schema") != SCHEMA_FIXVAL or ', ""),
    "CD-member-set": (CORE, '    if not isinstance(ms, dict) or ms.get("missing") != [] or ms.get("extra") != []:',
                      "    if False:"),
    "CD-fix-binding": (CORE, '    if not fix_run or any(fix_doc.get(k) != fix_run.get(k) for k in ("sha256", "pr", "head", '
                             '"files")):', "    if False:"),
    "CD-identity": (CORE, ' or ident.get("passes") is not True', ""),
    "CD-power": (CORE, ' or pw.get("pass") is not True \\', " \\"),
    "CD-remade": (CORE, "digests[0] != digests[1] or digests[2]", "digests[2]"),
    "CD-saved": (CORE, " or digests[2] != digests[3]:", ":"),
    "CD-pins": (CORE, '        if "pins_pair" in a3:\n            pp = ', '        if False:\n            pp = '),
    "CD-class": (CORE, "        if klass is not None and klass not in classes.get(name, ()):", "        if False:"),
    "CD-rows-exact": (CORE, "    if len(set(names)) != len(names) or set(names) != set(written) or set(names) != done:",
                      "    if False:"),
    # C-SAMECODE: the run
    "SG-verdict": (CORE, '"verdict": run.get("verdict") == "PASS",', '"verdict": True,'),
    "SG-mode": (CORE, '"mode": run.get("mode") == MODE,', '"mode": True,'),
    "SG-definition": (CORE, '"definition": run.get("definition") == "135",', '"definition": True,'),
    "SG-writer": (CORE, '"writer": run.get("writer") == writer,', '"writer": True,'),
    "SG-role": (CORE, '"role": run.get("role") == role,', '"role": True,'),
    "SG-class": (CORE, '"class": run.get("class") == klass,', '"class": True,'),
    "SG-wrapper": (CORE, '"wrapper code": run.get("code_sha256") == code_sha256,', '"wrapper code": True,'),
    "SG-fixval-code": (CORE, '"fix-validation code": run.get("fixval_code_sha256") == fixval_code_digests(),',
                       '"fix-validation code": True,'),
    "SG-guard-mode": (CORE, 'guard.get("pass") is True and guard.get("mode") == MODE', 'guard.get("pass") is True'),
    "SG-declared": (CORE, '"declared files": isinstance(run.get("fix"), dict) and guard.get("fix") == run.get("fix")}',
                    '"declared files": True}'),
    "SG-one-set": (CORE, "next(iter(sets))) if len(sets) == 1 else None", "next(iter(sets))) if sets else None"),
    "SG-deploy": (CORE, '        if have != want:\n            bad[key] = {"want": want, "have": have, "n_tracked"',
                  '        if False:\n            bad[key] = {"want": want, "have": have, "n_tracked"'),
    "SG-refs": (CORE, '    if len(set(refs)) != len(refs) or set(refs) != set(checked["products"]):', "    if False:"),
    # the ll5d modes and fixval-check
    "M-def": (LL5D, '        if self.definition != "135":', "        if False:"),
    "M-role": (LL5D, "        if self.role not in FIX_ROLES:", "        if False:"),
    "M-one": (LL5D, "        if len(expected) != 1 or len(self.refs) != 1:", "        if False:"),
    "M-own": (LL5D, "        if Path(self.refs[0]).name != expected[0]:", "        if False:"),
    "M-class-none": (LL5D, "        if self.klass is None:\n", "        if False:\n"),
    "M-release": (LL5D, "        if self.klass not in cap.release_products(classes=True).get(expected[0], ()):",
                  "        if False:"),
    "M-record-mode": (LL5D, "rec.update(mode=fv.MODE,", 'rec.update(mode="reproduction",'),
    "F-samecode-swapped": (LL5D, "        self.samecode = fv.fix_samecode_guard(", "        self.samecode = cap.samecode_guard("),
    "S-twice": (LL5D, "    if fixv > 1:", "    if False:"),
    "S-exactly-one": (LL5D, "    if bool(fixv) == head_free:", "    if False:"),
    "S-fix-opts-required": (LL5D, "    if fixv and len(given) != len(FIX_OPTS):", "    if False:"),
    "S-free-no-fix": (LL5D, "    if head_free and given:", "    if False:"),
    "B-toy-unparsed": (LL5D, 'return int(mods["ll5d_b"].parse_toy(item, truth)[1])', 'return int(item.rpartition("_")[2])'),
    "B-stat-leading-zero": (LL5D, 'if not item.isdigit() or item.startswith("0"):', "if not item.isdigit():"),
    "B-control-zero": (LL5D, 'CONTROL_ITEM = re.compile(r"setA_b([1-9][0-9]*)")', 'CONTROL_ITEM = re.compile(r"setA_b([0-9]+)")'),
    "MC-toy-jittered": (LL5D, '    if role == "toy":\n        mc = inputs\n', '    if False:\n        mc = inputs\n'),
    "MC-stat-nominal": (LL5D, '        mc, _ = mods["s5p_numerics"].jittered(inputs, bkg, mods["mc"].JITTER_OFFSET + b)',
                        "        mc = inputs"),
    "FW-not-wrapped": (LL5D, "        with forwarding(mods):\n            return eb.run(", "        if True:\n            return eb.run("),
    "FW-no-cm-check": (CORE, "    if not callable(cm):\n", "    if False:\n"),
    "FW-swap-unchecked": (CORE, "        if trace.unf_inputs is before:\n", "        if False:\n"),
    "FW-restore-unchecked": (CORE, "    if trace.unf_inputs is not before:\n", "    if False:\n"),
    "FW-record-val": (LL5D, "fixval_code_sha256=fv.fixval_code_digests(), completeness_forwarding=FORWARDING)",
                      "fixval_code_sha256=fv.fixval_code_digests())"),
    "FW-record-free": (LL5D, "fixval_code_sha256=fv.fixval_code_digests(),\n                   completeness_forwarding=FORWARDING)",
                       "fixval_code_sha256=fv.fixval_code_digests())"),
    # LR's read: F1 (fixval-check pins the M' set) and R (the bound relocation verdict)
    "F1-fix-only": (LL5D, "        pinned = mprime_pins(o.saved, read_manifest(o.manifest), fix)\n",
                    '        pinned = dict(fix["files"])\n'),
    "R-cli-sha-unbound": (LL5D, "        if (o.expect_relocation_verdict_sha256, o.expect_relocation_checker_sha256) != (",
                          "        if False and (o.expect_relocation_verdict_sha256, o.expect_relocation_checker_sha256) != ("),
    "OUT-reused": (LL5D, "        cap.require_new_out(Path(a.out))\n", ""),
    "F1-many-sets": (LL5D, "    if len(sets) != 1:\n", "    if not sets:\n"),
    "F1-ref-sha": (LL5D, "        if got != sha:\n            raise ec.Refused(f\"{name}: the saved reference",
                   "        if False:\n            raise ec.Refused(f\"{name}: the saved reference"),
    "F1-after-ignored": (LL5D, '    res["pass"] = bool(res["pass"] and after["pass"])\n', ""),
    "F1-manifest-line": (LL5D, "        if len(parts) < 2 or not parts[0] or not fv._HEX64.fullmatch(parts[1]):",
                         "        if False:"),
    "R-doc-dropped": (LL5D, 'fv.fixval_doc(rows, member_set, fix, {"relocation": relocation})',
                      "fv.fixval_doc(rows, member_set, fix)"),
    "R-row-verdict": (LL5D, 'relocation_verdict=relocation.get("verdict"))', 'relocation_verdict="PASS")'),
    "R-checker-unhashed": (CORE, "    if have != checker_sha256:\n", "    if False:\n"),
    "R-guard-unbound": (CORE, '                bound = check_bound_relocation(doc.get("relocation"))',
                        '                bound = [pp.get("saved"), pp.get("remade")]'),
    "R-verdict-sha-unbound": (CORE, 'rel["verdict_file"].get("sha256") != A3_VERDICT_SHA256 \\\n',
                              "False \\\n"),
    "R-checker-sha-unbound": (CORE, 'if rel["checker"].get("sha256") != A3_CHECKER_SHA256 or ', "if "),
    "R-no-rerun": (CORE, '    if again["verdict"] != "PASS":\n', "    if False:\n"),
    "R-row-pair": (CORE, ' or \\\n                    [pp.get("saved"), pp.get("remade")] != bound:', ":"),
    "R-row-pass": (CORE, 'if pp.get("pass") is not True or pp.get("relocation_verdict")', 'if pp.get("relocation_verdict")'),
    "MC-jitter-offset": (LL5D, 'jittered(inputs, bkg, mods["mc"].JITTER_OFFSET + b)',
                         'jittered(inputs, bkg, mods["mc"].JITTER_OFFSET + b + 1)'),
    "MC-b-shifted": (LL5D, 'bootstrap_replica, w, b)', 'bootstrap_replica, w, b + 1)'),
    "Meta-b-unchecked": (LL5D, '    if role == "stat" and (meta.get("bootstrap_seed") != b or meta.get("jitter_seed") != '
                               'jitter_offset + b):', "    if False:"),
    "Load-pin-unchecked": (LL5D, "        if got != want:\n", "        if False:\n"),
    "Dir-manifest-dup": (LL5D, "        if parts[0] in want:\n", "        if False:\n"),
    "Dir-block-admitted": (LL5D, "(toy|stat|control)_", "(toy|stat|control|block)_"),
    # ens_identity (ens-build's 11, on the moved module)
    "I1 rtol loosened to 1e-9": (IDEN, 'TOLERANCE = {np.dtype("float64"): 1e-12}', 'TOLERANCE = {np.dtype("float64"): 1e-9}'),
    "I2 unknown dtype gets a default": (IDEN, "    if dt not in TOLERANCE:\n        raise", "    if False:\n        raise"),
    "I3 class (b) not checked": (IDEN, "    bad_b = (xs_new[b] != 0) | (xs_ref[b] != 0)", "    bad_b = np.zeros(int(b.sum()), bool)"),
    "I4 class (c) not checked": (IDEN, "    bad_z = (xs_new[z] != 0) | (xs_ref[z] != 0)", "    bad_z = np.zeros(int(z.sum()), bool)"),
    "I5 c_b>0==c accepted": (IDEN, "    if impossible.any():", "    if False:"),
    "I6 finiteness not checked": (IDEN, "        if not np.all(np.isfinite(v)):", "        if False:"),
    "I7 the ratio inverted": (IDEN, "xs_ref[a].astype(np.float64) * (c_b[a] / c[a])", "xs_ref[a].astype(np.float64) * (c[a] / c_b[a])"),
    "I8 the ref not scaled": (IDEN, "xs_ref[a].astype(np.float64) * (c_b[a] / c[a])", "xs_ref[a].astype(np.float64)"),
    "I9 negative completeness accepted": (IDEN, "    if np.any(c_b < 0) or np.any(c < 0):", "    if False:"),
    "I10 shape check dropped": (IDEN, "    if len(shapes) != 1 or xs_new.ndim != 1 or xs_new.size == 0:", "    if False:"),
    "I11 mixed dtypes accepted": (IDEN, "    if np.asarray(xs_ref).dtype != dt:\n        raise", "    if False:\n        raise"),
}
#: the arrays-a fix validation (ens_data_fix.py, the director's ruling of the six swaps, 2026-12-12)
EDF_MUTANTS = {
    # the frozen ensemble_data (the director's (e): sha + function identity)
    "EDF-sha-unchecked": (EDF, "    if have != ED_SHA256:", "    if False:"),
    "EDF-identity-unchecked": (EDF, "        if not (isinstance(f, types.FunctionType) and f.__module__ == ed.__name__",
                               "        if False and not (isinstance(f, types.FunctionType) and f.__module__ == ed.__name__"),
    # (no firstline or closure mutant: code == compiled[(name, line)] compares co_firstlineno, and a closure needs
    # co_freevars, which the compiled module-level code has none of: both were equivalent in edf-r7)
    # (no code-object, defaults or globals mutant of the target loop: every target is also a top-level function of the
    # pinned file, and _frozen_globals refuses the same three faults on it with the same message, so each was
    # equivalent in edf-r9; the namespace check's own mutants EDF-ns-code-unchecked, EDF-ns-defaults-unchecked and
    # EDF-ns-functions-unchecked carry them. __kwdefaults__ is the target loop's alone.)
    "EDF-kwdefaults-unchecked": (EDF, "                and f.__kwdefaults__ is None and", "                and"),
    # gating (the director's (a)): 4 and 5 only under --fix-validation; 6 only under --reference-free
    "EDF-refree-gets-4-5": (EDF, '"reference-free": ("row_operands", "capture_unfold", "wrapper_code_digests", "validation_code")}',
                            '"reference-free": ("row_operands", "capture_unfold", "wrapper_code_digests", "validation_code", '
                            '"code_pins", "check_binding")}'),
    "EDF-refree-no-6": (EDF, '"wrapper_code_digests", "validation_code")}', '"wrapper_code_digests")}'),
    "EDF-fixval-no-5": (EDF, '"wrapper_code_digests", "code_pins", "check_binding"),', '"wrapper_code_digests", "code_pins"),'),
    "EDF-restore-noop": (EDF, "        for name, f in self.orig.items():\n            setattr(ed, name, f)",
                         "        for name, f in self.orig.items():\n            pass"),
    "EDF-no-finally": (EDF, "    finally:\n        sw.restore()", "    finally:\n        pass"),
    # swap 1: the prior
    "EDF-1-prior-unswapped": (EDF, "        if key is None or key not in inputs:\n            return out",
                              "        if True:\n            return out"),
    # swap 2: forwarding and the capture
    "EDF-2-no-forwarding": (EDF, '        with fv.forwarding({"s5c_unfold": driver, "s5e_trace": sys.modules["s5e_trace"]}):\n',
                            "        if True:\n"),
    "EDF-2-no-capture": (EDF, "        self.capture = out\n", "        self.capture = None\n"),
    # swap 3: the module digest in run.json (and so in C-SAMECODE)
    "EDF-3-no-digest": (EDF, '                **{f"fixval/{k}": v for k, v in sorted(fv.fixval_code_digests().items())}}',
                        "}"),
    # swap 4 (the director's (b))
    "EDF-4-pins-v1": (EDF, 'return self.orig["code_pins"]({"code_sha256": row["files"]}, repo, writer)',
                      'return self.orig["code_pins"](meta, repo, writer)'),
    "EDF-4-reference-unchecked": (EDF, '        if row["reference_files"] != {k: v for k, v in meta["code_sha256"].items()',
                                  '        if False and row["reference_files"] != {k: v for k, v in meta["code_sha256"].items()'),
    "EDF-4-subset-declared-ok": (CORE, '        if bad:\n            raise ec.Refused("fix validation: a file outside the fix',
                                 '        if False:\n            raise ec.Refused("fix validation: a file outside the fix'),
    # swap 5 (the director's (d))
    "EDF-5-writer-unchecked": (EDF, "        if writer != WRITER or relocation or lateral:", "        if False:"),
    "EDF-5-capture-not-compared": (EDF, 'row["pass"] and same and same_shape and check["pass"]', 'row["pass"] and same_shape and check["pass"]'),
    "EDF-5-shape-not-compared": (EDF, 'row["pass"] and same and same_shape and check["pass"]', 'row["pass"] and same and check["pass"]'),
    "EDF-5-cpu-not-required": (EDF, 'row["pass"] and same and same_shape and check["pass"]', 'row["pass"] and same and same_shape'),
    "EDF-5-row-not-required": (EDF, 'row["pass"] and same and same_shape and check["pass"]', 'same and same_shape and check["pass"]'),
    "EDF-5-no-capture-ok": (EDF, "        if self.capture is None or self.guard is None:\n            raise", "        if False:\n            raise"),
    "EDF-5-comp-key-disagrees-ok": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal", "replica_weights_equal", "c_b_equal")'),
    "EDF-5-c-b-unchecked": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal", "replica_weights_equal", "c_equal")'),
    "EDF-5-key-resampled-ok": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("mask_equal", "mc_rows_equal", "replica_weights_equal", "c_equal", "c_b_equal")'),
    "EDF-5-mask-unchecked": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("comp_key_is_unresampled_w_truth", "mc_rows_equal", "replica_weights_equal", "c_equal", "c_b_equal")'),
    "EDF-5-mc-rows-unchecked": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("comp_key_is_unresampled_w_truth", "mask_equal", "replica_weights_equal", "c_equal", "c_b_equal")'),
    "EDF-5-replica-weights-unchecked": (EDF, '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal",\n                                               "replica_weights_equal", "c_equal", "c_b_equal")',
        '("comp_key_is_unresampled_w_truth", "mask_equal", "mc_rows_equal", "c_equal", "c_b_equal")'),
    "EDF-5-same-ignores-dtype": (EDF, "    return bool(a.dtype == b.dtype and a.shape == b.shape and", "    return bool(a.shape == b.shape and"),
    "EDF-5-same-ignores-shape": (EDF, " and a.shape == b.shape and a.tobytes()", " and a.tobytes()"),
    "EDF-5-argv-reread": (EDF, "        args = self.args\n", "        args = ed.producer_args(Path(self.a.argv_json), WRITER)[1]\n"),
    "EDF-5-argv-unbound-ok": (EDF, '        if self.args is None:\n            raise ec_refused("fix validation: the member names no', '        if False:\n            raise ec_refused("fix validation: the member names no'),
    "EDF-5-npz-unpinned": (EDF, "    if hashlib.sha256(raw).hexdigest() != sha:\n        raise ec_refused(f\"{path} is not the bytes", "    if False:\n        raise ec_refused(f\"{path} is not the bytes"),
    "EDF-5-raise-dropped": (EDF, "        if not check[\"pass\"]:\n            raise ec_refused(", "        if False:\n            raise ec_refused("),
    "EDF-5-other-stream": (EDF, 'fv.replica_weights(sys.modules["s5n_pseudo"].bootstrap_replica, w, b)',
                           'fv.replica_weights(sys.modules["s5n_pseudo"].bootstrap_replica, w, b + 1)'),
    "EDF-5-no-jitter": (EDF, "        if j is not None:\n            bz = np.load(", "        if False:\n            bz = np.load("),
    "EDF-5-no-seed-ok": (EDF, "        if b is None:\n            raise ec_refused(", "        if False:\n            raise ec_refused("),
    "EDF-5-c-from-w-truth": (EDF, "        c = fv.completeness(d[\"MCgen\"], mask, np.asarray(d[key], float),",
                             "        c = fv.completeness(d[\"MCgen\"], mask, np.asarray(d[\"w_truth\"], float),"),
    # swap 6 (the director's (c))
    "EDF-6-executed-not-m-prime-ok": (EDF, "        if ran != expected:", "        if ran is None:"),
    "EDF-6-m-prime-is-v1": (EDF, '        mprime = row["files"]', "        mprime = dict(ref_files)"),
    "EDF-6-committed-map-unchecked": (EDF, "        if {k: v for k, v in row[\"reference_files\"].items() if _PY_KEY.fullmatch(k)} != ref_files:",
                                      "        if False:"),
    "EDF-6-no-seed-ok": (EDF, '        if len(items) != 1 or items[0].split(":")[0] == "-":', "        if False:"),
    "EDF-6-several-pairs-ok": (EDF, '        if len(items) != 1 or items[0].split(":")[0] == "-":', '        if items[0].split(":")[0] == "-":'),
    "EDF-6-release-rows-not-one": (EDF, "    if len(rows) != 1:", "    if not rows:"),
    "EDF-6-release-sha-unchecked": (EDF, '    if val.get("reference_sha256") != sha or not location.startswith("repo:"):',
                                    '    if not location.startswith("repo:"):'),
    "EDF-6-release-bytes-unhashed": (EDF, "    if hashlib.sha256(data).hexdigest() != sha:\n        raise ec_refused(f\"C-SAMECODE: {path}",
                                     "    if False:\n        raise ec_refused(f\"C-SAMECODE: {path}"),
    "EDF-6-kind-unchecked": (EDF, ' or bind.get("kind") != fv.MODE or', " or"),
    "EDF-6-fix-unchecked": (EDF, ' for k in ("sha256", "pr", "head", "files")):\n            raise ec_refused("C-SAMECODE: the validation is not',
                            ' for k in ()):\n            raise ec_refused("C-SAMECODE: the validation is not'),
    # main
    "EDF-fresh-out-unchecked": (EDF, "            ed.absent(a.out)\n", "            pass\n"),
    "EDF-fence-unchecked": (EDF, '        ed.check_paths([Path(opts["--fix-files"]), *([Path(a.out)] if a.out is not None else []),\n'
                             '                        *([Path(a.argv_json)] if a.argv_json is not None else [])], protected)\n', ""),
    "EDF-fence-after-open": (EDF, '        ed.check_paths([Path(opts["--fix-files"]), *([Path(a.out)] if a.out is not None else []),\n'
                             '                        *([Path(a.argv_json)] if a.argv_json is not None else [])], protected)\n'
                             '        if a.out is not None:\n            ed.absent(a.out)\n'
                             '        fix = fv.read_fix_files(opts["--fix-files"], opts["--expect-fix-files-sha256"])\n',
                             '        fix = fv.read_fix_files(opts["--fix-files"], opts["--expect-fix-files-sha256"])\n'
                             '        ed.check_paths([Path(opts["--fix-files"]), *([Path(a.out)] if a.out is not None else []),\n'
                             '                        *([Path(a.argv_json)] if a.argv_json is not None else [])], protected)\n'
                             '        if a.out is not None:\n            ed.absent(a.out)\n'),
    "EDF-make-table-ok": (EDF, "        if a.make_table:\n            raise", "        if False:\n            raise"),
    "EDF-install-no-rollback": (EDF, "            self.restore()        # an interrupted install", "            pass        # an interrupted install"),
    "EDF-writer-any": (EDF, "        if a.writer != WRITER:", "        if False:"),
    "EDF-mode-mismatch-ok": (EDF, '        if bool(a.reference_free) != (kind == "reference-free"):', "        if False:"),
    "EDF-split-opts-optional": (EDF, '    if set(opts) != {"--fix-files", "--expect-fix-files-sha256"}:', "    if False:"),
    # the delta read of arrays-a: B2 (the namespace), B1 (the snapshot is the task), M7, B3
    'EDF-ns-not-called': (EDF, '    _frozen_globals(raw, path, compiled)\n',
        ''),
    'EDF-ns-try-skipped': (EDF, '            yield from _module_statements(node.body + node.orelse + node.finalbody)\n',
        '            pass\n'),
    'EDF-ns-functions-unchecked': (EDF, '            if not (isinstance(f, types.FunctionType) and code is not None and f.__globals__ is g\n',
        '            if False and (isinstance(f, types.FunctionType) and code is not None and f.__globals__ is g\n'),
    'EDF-ns-code-unchecked': (EDF, '                    and f.__closure__ is None and code == compiled.get((node.name, first))\n',
        '                    and f.__closure__ is None\n'),
    'EDF-ns-unwrap-skipped': (EDF, '                f = getattr(f, "__wrapped__", None)\n',
        '                pass\n'),
    'EDF-ns-defaults-unchecked': (EDF, '                    and (want is Ellipsis or _typed_equal(f.__defaults__, want))):\n',
        '                    ):\n'),
    'EDF-ns-imports-unchecked': (EDF, '                if g.get(name) is not sys.modules.get(module) or g.get(name) is None:\n',
        '                if False:\n'),
    'EDF-ns-from-unchecked': (EDF, '                if source is None or g.get(name, Ellipsis) is not getattr(source, alias.name, None):\n',
        '                if False:\n'),
    'EDF-ns-class-unchecked': (EDF, '            if not (isinstance(c, type) and c.__module__ == ed.__name__ and c.__qualname__ == node.name\n',
        '            if False and (isinstance(c, type) and c.__module__ == ed.__name__ and c.__qualname__ == node.name\n'),
    'EDF-ns-class-doc-unchecked': (EDF, '                    and c.__doc__ == ast.get_docstring(node, clean=False)\n',
        ''),
    'EDF-ns-class-bases-unchecked': (EDF, '                    and c.__bases__ == tuple(',
        '                    and () == tuple('),
    'EDF-ns-values-unchecked': (EDF, '                if name not in RUNTIME_NAMES and not _typed_equal(g.get(name, Ellipsis), want):\n',
        '                if False:\n'),
    'EDF-ns-untyped': (EDF, '    return type(have) is type(want) and have == want\n',
        '    return have == want\n'),
    'EDF-ns-tuple-untyped': (EDF, '        return type(have) is tuple and len(have)',
        '        return len(have)'),
    'EDF-ns-computed-skipped': (EDF, '                value = eval(compile(ast.Expression(node.value), str(path), "eval"), dict(g))\n',
        '                continue\n'),
    'EDF-ns-tuple-targets-skipped': (EDF, 'ast.Tuple)):\n            target = node.targets[0]\n',
        'ast.Name)):\n            target = node.targets[0]\n'),
    'EDF-ns-runtime-all': (EDF, 'RUNTIME_NAMES = frozenset({"_FENCE", "_previous_bytecode"})',
        'RUNTIME_NAMES = frozenset({"_FENCE", "_previous_bytecode", "ROSTER", "RC_STOP", "COLUMNS"})'),
    'EDF-6-snapshot-unchecked': (EDF, '        if not isinstance(cc, dict) or cc.get("argv_sha256") is None or cc.get("argv_sha256") != val.get("task_argv_sha256"):\n',
        '        if False:\n'),
    'EDF-6-snapshot-none-ok': (EDF, 'cc.get("argv_sha256") is None or ',
        ''),
    'EDF-after-run-skipped': (EDF, '    return after_run(sw, a, rc)\n',
        '    return rc\n'),
    'EDF-after-run-mismatch-ok': (EDF, '    if task != sw.argv_sha256:\n',
        '    if False:\n'),
    'EDF-after-run-no-record-ok': (EDF, '        if rc == 0:\n            print(json.dumps({"ens_data_fix": "STOP", "refused": "the runner returned 0',
        '        if False:\n            print(json.dumps({"ens_data_fix": "STOP", "refused": "the runner returned 0'),
    'EDF-fence-argv-unchecked': (EDF, '                        *([Path(a.argv_json)] if a.argv_json is not None else [])], protected)\n',
        '                        ], protected)\n'),
    'EDF-6-release-rows-set': (EDF, '    rows = [(r["sha256"], r["location"]) for r in csv.DictReader(io.StringIO(raw), delimiter="\\t")\n            if r.get("file_name") == name and r.get("content") == fv.cap.RELEASE_CONTENT]\n',
        '    rows = {(r["sha256"], r["location"]) for r in csv.DictReader(io.StringIO(raw), delimiter="\\t")\n            if r.get("file_name") == name and r.get("content") == fv.cap.RELEASE_CONTENT}\n'),
    'EDF-6-reference-reread': (EDF, '    copy.write_bytes(data)\n',
        '    copy.write_bytes(path.read_bytes())\n'),
    'EDF-6-reference-not-private': (EDF, '    copy.write_bytes(data)\n    return copy\n',
        '    copy.write_bytes(data)\n    return path\n'),
    'EDF-6-copy-not-removed': (EDF, '            shutil.rmtree(ref_path.parent, ignore_errors=True)\n',
        '            pass\n'),
}
MUTANTS.update(EDF_MUTANTS)

#: no behaviour change: must SURVIVE (the runner can report a survivor)
CONTROLS = {
    "K-comment": (CORE, "#: the runtime power check:", "#: the runtime power check (control):"),
    "K-docstring": (LL5D, '"""ENSEMBLE (B), ``ll5d_b``:', '"""ENSEMBLE (B), ``ll5d_b`` (control):'),
}


def run_suites(root: Path, no_skips: bool = False) -> tuple[bool, str]:
    env = dict(os.environ, LR_REPO=str(root), PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1")
    for s in SUITES:
        p = subprocess.run([sys.executable, "-B", str(root / s)], cwd=str((root / s).parent), env=env,
                           capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            tail = [x for x in p.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))][:4]
            return False, f"{Path(s).name} rc={p.returncode} {tail}"
        if no_skips and "skipped=" in p.stderr.strip().splitlines()[-1]:
            return False, f"{Path(s).name} skipped tests with the overlay: {p.stderr.strip().splitlines()[-1]}"
    return True, ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", action="append", default=[])
    ap.add_argument("--overlay-ref")
    ap.add_argument("--overlay", action="append", default=[])
    a = ap.parse_args(argv)
    if bool(a.overlay_ref) != bool(a.overlay):
        print("--overlay-ref and --overlay go together")
        return 2
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    overlay, ref = {}, None
    if a.overlay_ref:
        ref = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--verify", a.overlay_ref + "^{commit}"],
                             capture_output=True, text=True, check=True).stdout.strip()
        for rel in a.overlay:
            overlay[rel] = subprocess.run(["git", "-C", str(REPO), "show", f"{ref}:{rel}"], capture_output=True,
                                          check=True).stdout
    allm = {**MUTANTS, **CONTROLS}
    unknown = [n for n in a.only if n not in allm]
    if unknown:
        print(f"unknown mutants {unknown}")
        return 2
    chosen = {n: allm[n] for n in (a.only or allm)}
    with tempfile.TemporaryDirectory(prefix="fxm-") as tmp:
        root = Path(tmp)
        arch = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", head, "nd-unfolding",
                               "2d-unfolding/uq", A3_DIR + "/a3_relocation_check.py",
                               A3_DIR + "/run-20261209T031916Z/verdict.json", *EDF_COPY],
                              capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(root)], input=arch, check=True)
        for rel, blob in overlay.items():
            if rel in (CORE, LL5D, IDEN, EDF) or not (root / rel).is_file():
                print(f"OVERLAY {rel}: not a producer file of this copy")
                return 2
            (root / rel).write_bytes(blob)
        if overlay:
            print(f"OVERLAY {ref}: {sorted(overlay)}", flush=True)
        src = {f: (root / f).read_text() for f in {CORE, LL5D, IDEN, EDF}}
        for name, (f, old, new) in allm.items():
            if src[f].count(old) != 1:
                print(f"ANCHOR {name}: occurs {src[f].count(old)} times in {f}")
                return 2
        print(f"HEAD {head}; {sum(n in MUTANTS for n in chosen)} of {len(MUTANTS)} mutants + "
              f"{sum(n in CONTROLS for n in chosen)} of {len(CONTROLS)} controls", flush=True)
        t0 = time.time()
        ok, why = run_suites(root, no_skips=bool(overlay))
        print(f"BASELINE {'PASS' if ok else 'FAIL ' + why} ({time.time() - t0:.0f}s)", flush=True)
        if not ok:
            return 1
        survived, controls_killed = [], []
        for name, (f, old, new) in chosen.items():
            (root / f).write_text(src[f].replace(old, new))
            try:
                ok, why = run_suites(root, no_skips=bool(overlay))
            finally:
                (root / f).write_text(src[f])
            control = name in CONTROLS
            print(f"{'SURVIVED' if ok else 'killed'}{' (control)' if control else ''} {name} {why}", flush=True)
            if control and not ok:
                controls_killed.append(name)
            if not control and ok:
                survived.append(name)
        n_mut = sum(1 for n in chosen if n not in CONTROLS)
        print(f"RESULT killed {n_mut - len(survived)}/{n_mut}; survivors {survived}; controls killed {controls_killed}",
              flush=True)
        return 0 if not survived and not controls_killed else 1


if __name__ == "__main__":
    sys.exit(main())
