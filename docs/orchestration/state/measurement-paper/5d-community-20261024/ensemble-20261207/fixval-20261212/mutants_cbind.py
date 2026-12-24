#!/usr/bin/env python3
"""Mutants of C-BIND across the KNOWN_ISSUES 113 code delta (nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py): each
replaces one exact text (present exactly once) in one file of a temporary ``git archive`` copy of nd-unfolding at
HEAD, runs the suite, and restores the file. Never touches the working tree. A mutant is killed when the suite exits
non-zero; the CONTROLS (no behaviour change) must survive. Baseline first: the suite must pass, with no test skipped,
on the unmutated copy. The suite's ``RealConstant`` reads git history from this checkout (``ENS_HISTORY_REPO``).

    python3 -B docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fixval-20261212/mutants_cbind.py [--only NAME]...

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
CB = "nd-unfolding/ensemble/fixval/ens_ll5d_cbind.py"
EC = "nd-unfolding/ensemble/ensemble_common.py"
SUITES = ("nd-unfolding/tests/test_ens_ll5d_cbind.py",)

MUTANTS = {
    # the allowance
    "K-old-sha": (CB, '     "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6c",',
                  '     "8981f97b96b418cfe46f1e940cb120f174053d7d3429f3b0b01a229c6c02ee6d",'),
    "K-new-blob": (CB, '"1a1898fe6b5a2c6b66d7b77d4d1f02e1fbb81f59", "882374c5b8e853b21491fa4f0ebb11b8901873a2"',
                   '"1a1898fe6b5a2c6b66d7b77d4d1f02e1fbb81f59", "882374c5b8e853b21491fa4f0ebb11b8901873a3"'),
    "K-mprime-1": (CB, 'MPRIME_1 = "e58e6db723b12e06f55162afe1c480b697f43cbd"',
                   'MPRIME_1 = "b4847a057489f4dce9f1c116bc749d7cfc83cd73"'),
    "K-4th-triple": (CB, "     \"64204d0a53218911f8877aa14a2a8e18fd503fa2\", \"5a6a6e3fa278558902e620f16e236cf65cadd0d4\"),\n)",
                     "     \"64204d0a53218911f8877aa14a2a8e18fd503fa2\", \"5a6a6e3fa278558902e620f16e236cf65cadd0d4\"),\n"
                     "    (\"nd-unfolding/fd_xcov.py\", \"0\" * 64, \"1\" * 64, \"0\" * 40, \"1\" * 40),\n)"),
    # the deploy's three files
    "D-old-blob-unchecked": (CB, "        if old_tree.get(path) != old_blob:", "        if False:"),
    "D-new-blob-unchecked": (CB, "        if tracked.get(path) != new_blob:", "        if False:"),
    "D-head-unchecked": (CB, "    if head != MPRIME:", "    if False:"),
    "D-parent-unchecked": (CB, "    if parent != MPRIME_1:", "    if False:"),
    "D-dirty-ok": (CB, "    if dirty:", "    if False:"),
    "D-basename-not-unique": (CB, "        if names.get(Path(path).name) != [path]:", "        if False:"),
    "D-commit-unchecked": (CB, '    _git(root, "cat-file", "-e", f"{MPRIME_1}^{{commit}}")\n', ""),
    # the references' recorded code
    "G-4th-file": (CB, '            if have != want:\n                bad[key] = {"want": want, "have": have, "file": hits[0], '
                       '"why": "outside the code delta"}',
                   '            if False:\n                bad[key] = {"want": want, "have": have, "file": hits[0], '
                   '"why": "outside the code delta"}'),
    "G-ref-old-unchecked": (CB, "                if want != old_sha:", "                if False:"),
    "G-unique-unchecked": (CB, "            if len(hits) != 1:\n                bad[key] = {\"want\": want, \"why\": f\"{len(hits)}",
                           "            if not hits:\n                bad[key] = {\"want\": want, \"why\": f\"{len(hits)}"),
    "G-no-delta-ok": (CB, "        if not moved:", "        if False:"),
    "G-effective-is-reference": (CB, "effective[key], moved[key] = new_sha,", "effective[key], moved[key] = want,"),
    "G-no-code-ok": (CB, "        if not files:\n            raise ec.Refused(f\"C-BIND code delta: {Path(ref).name} records no",
                     "        if False:\n            raise ec.Refused(f\"C-BIND code delta: {Path(ref).name} records no"),
    "G-no-refs-ok": (CB, '    if not references:\n        raise ec.Refused("C-BIND code delta: no --code-reference")',
                     '    if False:\n        raise ec.Refused("C-BIND code delta: no --code-reference")'),
    "G-delta-skipped": (CB, "    delta = deploy_delta(deploy_root)\n", "    delta = {\"pass\": True}\n"),
    # the loaded modules
    "L-4th-loaded": (CB, "            if old_tree.get(rel) != blob:", "            if False:"),
    "L-allowance-bytes": (CB, "                if blob != new[rel]:", "                if False:"),
    "L-outside-root": (CB, "            if root not in p.parents:", "            if False:"),
    "L-empty-ok": (CB, '"pass": bool(rows) and not outside', '"pass": not outside'),
    "L-before-ignored": (CB, '        if not mode.loaded["pass"]:', "        if False:"),
    "L-after-ignored": (CB, '    if not after["pass"]:', "    if False:"),
    # the mode (use outside route cbind)
    "M-139": (CB, '        if self.definition != "135":\n            raise ec.Refused(f"C-BIND',
              '        if False:\n            raise ec.Refused(f"C-BIND'),
    "M-fix-role": (CB, "        if reached:\n", "        if False:\n"),
    # the (role, item)s the fix reaches (ens-build's read r2, BLOCKER 1)
    "P-control-all-reached": (CB, '"control": frozenset({"setA_b1"})}', '"control": None}'),
    "P-control-none-reached": (CB, '"control": frozenset({"setA_b1"})}', '"control": frozenset()}'),
    "P-stat-unreached": (CB, '"stat": None, "control"', '"stat": frozenset(), "control"'),
    "P-items-ignored": (CB, "    return items is None or item in items", "    return True"),
    "P-unknown-role-reached": (CB, "    if role not in FIX_ITEMS:\n        return False", "    if role not in FIX_ITEMS:\n        return True"),
    "M-items-ignored": (CB, '        reached = sorted({f"{self.role}/{it}" for it in wa.item_list if fix_reaches(self.role, it)}\n                         | {n',
                        "        reached = sorted(set()\n                         | {n"),
    "M-expected-ignored": (CB, "                         | {n for n in expected if (m := PRODUCT.fullmatch(Path(n).name)) is None\n"
                               "                            or fix_reaches(m.group(2), m.group(3))})",
                           "                         | set())"),
    "M-no-refs": (CB, "        if not self.refs:", "        if False:"),
    "M-no-class": (CB, "        if self.klass is None:\n            raise ec.Refused(\"C-BIND",
                   "        if False:\n            raise ec.Refused(\"C-BIND"),
    "M-class": (CB, "            if self.klass not in release.get(n, ()):", "            if False:"),
    "M-refs-unchecked": (CB, "set(expected) | {Path(r).name for r in self.refs}", "set(expected)"),
    "M-free-ok": (CB, '        if opts.get("reference_free"):\n            raise ec.Refused("C-BIND',
                  '        if False:\n            raise ec.Refused("C-BIND'),
    "M-record-mode": (CB, "        rec.update(mode=MODE, code_delta", "        rec.update(mode=\"x\", code_delta"),
    # cbind-check
    "C-rows-ignored": (CB, '    ok = all(r["pass"] for r in rows)', "    ok = True"),
    "C-missing-ok": (CB, ' and not member_set["missing"]', ""),
    "C-extra-ok": (CB, ' and not member_set["extra"]),', '),'),
    "C-empty-ok": (CB, '"pass": bool(ok and rows and not', '"pass": bool(ok and not'),
    "C-fix-role-ok": (CB, "        if m is None or fix_reaches(m.group(2), m.group(3)):\n            raise ec.Refused(f\"{name}: not a cbind",
                      "        if m is None:\n            raise ec.Refused(f\"{name}: not a cbind"),
    "C-fix-item-is-role": (CB, "        if m is None or fix_reaches(m.group(2), m.group(3)):\n            raise ec.Refused(f\"{name}: not a cbind",
                           "        if m is None or m.group(2) in lf.FIX_ROLES:\n            raise ec.Refused(f\"{name}: not a cbind"),
    "C-release-unchecked": (CB, "        if release.get(name) != sha:", "        if False:"),
    "C-meta-role-unchecked": (CB, '    if m is None or s_meta.get("role") != m.group(2) or fix_reaches(m.group(2), m.group(3)):',
                              "    if m is None or fix_reaches(m.group(2), m.group(3)):"),
    "C-row-names-differ-ok": (CB, "    if Path(remade).name != Path(saved).name:", "    if False:"),
    "C-row-reached-ok": (CB, '    if m is None or s_meta.get("role") != m.group(2) or fix_reaches(m.group(2), m.group(3)):',
                         '    if m is None or s_meta.get("role") != m.group(2):'),
    # the run evidence
    "E-no-done-ok": (CB, "    if not dones:\n        raise", "    if False:\n        raise"),
    "E-mode": (CB, '"mode": MODE, "definition": "135",', '"definition": "135",'),
    "E-definition": (CB, '"definition": "135", "code_delta": delta_record(),', '"code_delta": delta_record(),'),
    "E-code-delta": (CB, '"definition": "135", "code_delta": delta_record(), "mprime"', '"definition": "135", "mprime"'),
    "E-mprime": (CB, '"mprime": MPRIME,\n                "mprime_1": MPRIME_1}', '\n                "mprime_1": MPRIME_1}'),
    "E-mprime-1": (CB, '\n                "mprime_1": MPRIME_1}', '}'),
    "E-role": (CB, '        if a.role != run.get("role") or any(fix_reaches(a.role, it) for it in a.item_list):',
               '        if any(fix_reaches(a.role, it) for it in a.item_list):'),
    "E-items": (CB, '        if a.role != run.get("role") or any(fix_reaches(a.role, it) for it in a.item_list):',
                '        if a.role != run.get("role"):'),
    "E-loaded": (CB, 'not (run.get("loaded_delta") or {}).get("pass")', "False"),
    "E-code-guard": (CB, '                or (run.get("code_guard") or {}).get("mode") != MODE:', "                or False:"),
    "E-after-unchecked": (CB, '        if after.get("schema") != AFTER_SCHEMA or after.get("done_sha256") != dsha or after.get("pass") is not True \\\n'
                              '                or (after.get("loaded_delta_after") or {}).get("pass") is not True:',
                          "        if False:"),
    "E-after-pass": (CB, ' or after.get("pass") is not True \\\n                or (after', ' \\\n                or (after'),
    "E-after-nested": (CB, ' \\\n                or (after.get("loaded_delta_after") or {}).get("pass") is not True:', ":"),
    # delta read: the products a run's own argv names at its marker's digest; this pid's marker; git status's blind spots
    "E-argv-unchecked": (CB, '            if prod not in named or marker["products"].get(prod) != rec.get("product_sha256"):',
                         '            if marker["products"].get(prod) != rec.get("product_sha256"):'),
    "E-marker-unchecked": (CB, '            if prod not in named or marker["products"].get(prod) != rec.get("product_sha256"):',
                           "            if prod not in named:"),
    "E-argv-except-narrow": (CB, "        except (SystemExit, ec.Refused, TypeError):", "        except SystemExit:"),
    "W-after-every-done": (CB, 'out.glob(f"RUN-*-{os.getpid()}.done")', 'out.glob("RUN-*.done")'),
    "D-assume-unchanged-ok": (CB, "    if hidden:", "    if False:"),
    "D-skip-worktree-ok": (CB, "    if unmade:", "    if False:"),
    "E-product-sha": (CB, '"pass": sha == row["remade_sha256"] and klass in', '"pass": klass in'),
    "E-class": (CB, ' and klass in classes.get(name, ())}', "}"),
    "E-run-ignored": (CB, '        row["pass"] = bool(row["pass"] and row["run"]["pass"])', '        row["pass"] = bool(row["pass"])'),
    # aliases, symlinks, the argv's role, the reference's bytes, SystemExit, the post-writer record
    "A-hex-unchecked": (CB, '        if not (isinstance(value, str) and cap._HEX64.fullmatch(value)):', "        if False:"),
    "A-disagree-ok": (CB, "        if seen.setdefault(base, value) != value:", "        if False:"),
    "A-guard-skipped": (CB, "        check_aliases(record, f\"{Path(ref).name}'s code_sha256\")\n", ""),
    "A-meta-skipped": (CB, '            check_aliases(rec, f"the {side} code_sha256")', "            pass"),
    "L-symlink-ok": (CB, "            if os.path.islink(f) or p.name != Path(f).name:", "            if False:"),
    "M-argv-role": (CB, "        if wa.role != self.role:", "        if False:"),
    "M-ref-bytes": (CB, "            if ec.sha256_file(r) != digests[Path(r).name]:", "            if False:"),
    "RM-systemexit": (CB, "    except SystemExit as exc:", "    except ArithmeticError as exc:"),
    "RM-after-not-written": (CB, "        write_after(Path(a.out), after)\n", ""),
    "W-after-pass-true": (CB, '"pass": bool(after["pass"]),', '"pass": True,'),
    "E-members": (EC, 'out = {"members_equal": sorted(remade) == sorted(saved), "arrays": {}}',
                  'out = {"members_equal": True, "arrays": {}}'),
    "R-manifest-sha": (CB, "    if s_sha != saved_sha256:", "    if False:"),
    "R-remade-not-compared": (CB, "ec.check_rerun(dict(r_arr, meta=json.dumps(r_meta))",
                              "ec.check_rerun(dict(s_arr, meta=json.dumps(r_meta))"),
    "R-code-ignored": (CB, 'is True and code["pass"]', "is True"),
    "R-a3-ignored": (CB, '                       and all(v["pass"] for v in a3.values()))', "                       )"),
    "R-pins-saved-unchecked": (CB, 'got["saved"] == old and got["remade"] == new', 'got["remade"] == new'),
    "R-pins-verdict-unchecked": (CB, ' and relocation_verdict == "PASS"}', "}"),
    "R-pins-pair-unchecked": (CB, "    if not (cap._hex64(old) and cap._hex64(new) and old != new):", "    if False:"),
    "X-old-unchecked": (CB, "good = s == allowed[base][1] and r == allowed[base][2]", "good = r == allowed[base][2]"),
    "X-new-unchecked": (CB, "good = s == allowed[base][1] and r == allowed[base][2]", "good = s == allowed[base][1]"),
    "X-other-keys-ok": (CB, "            good = s == r and s is not None", "            good = True"),
    "X-no-delta-ok": (CB, '"pass": bool(ok and n_delta)', '"pass": bool(ok)'),
    # the frozen comparator this check relies on for bit equality
    "E-allclose": (EC, "a.dtype == b.dtype and a.shape == b.shape and a.tobytes() == b.tobytes()",
                   "a.dtype == b.dtype and a.shape == b.shape and np.allclose(a, b, rtol=1e-6, atol=0)"),
}
#: no behaviour change: must SURVIVE
CONTROLS = {
    "K-comment": (CB, "#: (path, M'^1 sha256, M' sha256, M'^1 git blob, M' git blob)",
                  "#: (path, M'^1 sha256, M' sha256, M'^1 git blob, M' git blob) (control)"),
    "K-docstring": (CB, '"""ENSEMBLE (B), ``ll5d_b``: C-BIND', '"""ENSEMBLE (B), ``ll5d_b`` (control): C-BIND'),
}


def run_suites(root: Path) -> tuple[bool, str]:
    env = dict(os.environ, LR_REPO=str(root), ENS_HISTORY_REPO=str(REPO), PYTHONHASHSEED="0",
               PYTHONDONTWRITEBYTECODE="1")
    for s in SUITES:
        p = subprocess.run([sys.executable, "-B", str(root / s)], cwd=str((root / s).parent), env=env,
                           capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            tail = [x for x in p.stderr.splitlines() if x.startswith(("FAIL:", "ERROR:"))][:4]
            return False, f"{Path(s).name} rc={p.returncode} {tail}"
        last = (p.stderr.strip().splitlines() or [""])[-1]
        if "skipped=" in last:
            return False, f"{Path(s).name} skipped tests: {last}"
    return True, ""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", action="append", default=[])
    a = ap.parse_args(argv)
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    allm = {**MUTANTS, **CONTROLS}
    unknown = [n for n in a.only if n not in allm]
    if unknown:
        print(f"unknown mutants {unknown}")
        return 2
    chosen = {n: allm[n] for n in (a.only or allm)}
    with tempfile.TemporaryDirectory(prefix="cbm-") as tmp:
        root = Path(tmp)
        arch = subprocess.run(["git", "-C", str(REPO), "archive", "--format=tar", head, "nd-unfolding",
                               "2d-unfolding/uq"], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(root)], input=arch, check=True)
        src = {f: (root / f).read_text() for f in {CB, EC}}
        for name, (f, old, new) in allm.items():
            if src[f].count(old) != 1:
                print(f"ANCHOR {name}: occurs {src[f].count(old)} times in {f}")
                return 2
        print(f"HEAD {head}; {sum(n in MUTANTS for n in chosen)} of {len(MUTANTS)} mutants + "
              f"{sum(n in CONTROLS for n in chosen)} of {len(CONTROLS)} controls", flush=True)
        t0 = time.time()
        ok, why = run_suites(root)
        print(f"BASELINE {'PASS' if ok else 'FAIL ' + why} ({time.time() - t0:.0f}s)", flush=True)
        if not ok:
            return 1
        survived, controls_killed = [], []
        for name, (f, old, new) in chosen.items():
            (root / f).write_text(src[f].replace(old, new))
            try:
                ok, why = run_suites(root)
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
