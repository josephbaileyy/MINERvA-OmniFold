"""Hand mutants for C-UNION (b) in ens_capture (the director's decision (A), 2026-12-09), and a re-run of every
wrapper mutant of ``wrappers-20261208/mutants_wrappers.py`` (its list ``M`` and ``DECLARED``, imported unchanged)
against the changed ``ens_capture.py``.

Layout. ``ens_capture`` now imports ``ensemble_data``, which finds its repository by walking up to
``nd-unfolding/ensemble/ensemble_common.py`` and imports ``evw5d`` from ``nd-unfolding/evw5d``, which executes the
sha-pinned ``nd-unfolding/ess_e/ess_capture.py`` at import. The earlier runner's copy (``<tmp>/nd/{ensemble,tests}``)
has none of them, so its baseline cannot pass any more. Here the copy is
``<tmp>/nd-unfolding/{ensemble,evw5d,ess_e,tests}``. Each mutant is one exact substitution in a fresh copy; the seven wrapper
test files run in it (LR_REPO points test_ens_ll5d_lat's grader extraction at this checkout). The unmutated copy runs
first (BASELINE) and must pass. The old mutants keep their numbers (M01-M95); the new ones are U01-U44.

M04's text (``if dest.exists():`` then ``tmp.unlink()``) is gone: the existence check now sits inside the readback
``try``, whose ``except`` removes the partial. M04 is applied to the same check in its new place (``M04_NOW``).

A kill is classified (codex-school read 1, finding 6): ``assert`` when a unittest ``FAIL:``/``ERROR:`` line names a
test, ``load`` when the test module did not import or the file crashed before any test ran. A ``load`` kill proves
only that the mutant breaks the import; each is listed, and a ``load`` kill of a U-mutant is a finding (the U-mutants
are meant to be caught by an assertion). The record prints the killing test file and its first failing test ids.

Run from anywhere: python3 -B mutants_union_b.py > mutants-union-b.txt
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True, check=True).stdout.strip())
SRC = REPO / "nd-unfolding"
PY = sys.executable
_spec = importlib.util.spec_from_file_location("mutants_wrappers", HERE.parent / "wrappers-20261208/mutants_wrappers.py")
_old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_old)
OLD, TESTS = list(_old.M), _old.TESTS
DECLARED = dict(_old.DECLARED)
# Measured 2026-12-09 on a copy: with per_run_symmetric=False the one-sided slurm_job case still fails, on
# check_rerun's own per_run_presence_differs (ensemble_common.py:378-379, a6dca3e9), which every caller gets.
DECLARED[85] = ("per_run_symmetric=False: ensemble_common.check_rerun already refuses a PER_RUN key present on one "
                "side only (per_run_presence_differs), so the A3 flag adds a record, not a verdict")
C = "ensemble/ens_capture.py"
S5N = "ensemble/ens_s5n_pseudo.py"
SET_PASS = """ and not member_set["missing"]
                                                     and not member_set["extra"]),"""
M04_NOW = (C, "            if dest.exists():\n                raise ec.Refused",
           "            if False:\n                raise ec.Refused")
assert OLD[3][1] == "        if dest.exists():\n            tmp.unlink()", OLD[3]
OLD[3] = M04_NOW
B_BLOCK = '''        controls[f"{role}_union_b"] = check_union_published(union, union_edges, coords, w, fi, x, edges)
        if not controls[f"{role}_union_b"]["pass"]:
            raise ec.Refused(f"{name}: C-UNION (b) fails for the {role} {controls[f'{role}_union_b']}")
'''
B_IF = '        if not controls[f"{role}_union_b"]["pass"]:'
A_IF = '        if not controls[f"{role}_union_a"]["pass"]:'
TRUTH_CALL = '''                self._union_controls(product.name, "truth", side_back["union_xtrue"], saved_ue, tc_, tw_, tfi_, xt_,
                                     edges, controls)
'''
NEW = [
    (C, B_BLOCK, ""),                                                                     # U01 (b) removed, both roles
    (C, B_IF, "        if False:"),                                                   # U02 (b) verdict ignored
    (C, B_IF, '        if role == "result" and not controls[f"{role}_union_b"]["pass"]:'),   # U03 truth (b) ignored
    (C, B_IF, '        if role == "truth" and not controls[f"{role}_union_b"]["pass"]:'),    # U04 result (b) ignored
    (C, TRUTH_CALL, ""),                                                                  # U05 truth controls removed
    (C, '"result", side_back["union_xsec"]', '"result", H'),                               # U06 result: in-memory H
    (C, '"truth", side_back["union_xtrue"]', '"truth", Ht'),                               # U07 truth: in-memory Ht
    (C, 'saved_ue = [side_back[f"union_edges_{k}"] for k in range(len(ue))]', "saved_ue = ue"),  # U08 in-memory edges
    (C, "saved_ue, coords, w, fi, xs, edges,", "saved_ue, coords, np.ones_like(w), fi, xs, edges,"),  # U09 result wts
    (C, "saved_ue, tc_, tw_, tfi_, xt_,", "saved_ue, tc_, np.ones_like(tw_), tfi_, xt_,"),        # U10 truth weights
    (C, "saved_ue, tc_, tw_, tfi_, xt_,", "saved_ue, tc_, tw_, tfi_, xs,"),                       # U11 truth vs xsec
    (C, '"truth", side_back["union_xtrue"], saved_ue, tc_, tw_, tfi_, xt_,',
        '"truth", side_back["union_xsec"], saved_ue, coords, w, fi, xs,'),                   # U12 truth checks result
    (C, "        sys.path[:] = saved_path\n", "        pass\n"),                             # U13 sys.path not restored
    (C, "                del sys.modules[name]\n", "                pass\n"),                 # U14 added modules kept
    (C, "                    sys.modules[name] = saved_mods[name]\n", "                    pass\n"),  # U15 replaced kept
    (C, "            if ours:\n                _unlink_quietly(tmp)\n            raise\n", "            raise\n"),  # U16 partial kept
    (C, "            if side_sha != written:", "            if False:"),                 # U17 readback digest unchecked
    (C, "             **UNION_B_FILES}", "             }"),                               # U18 (b)'s files undigested
    (C, A_IF, "        if False:"),                                                   # U19 (a) verdict ignored
    (C, "            ec.check_product_link(json.loads(str(side_back[\"meta\"])), prod_back)\n", ""),  # U20 no C-LINK
    (C, '            raise ec.Refused(f"{name}: C-UNION (b) fails for the {role} {controls[f\'{role}_union_b\']}")',
        "            pass"),                                                                 # U21 (b) FAIL not raised
    (C, "            os.replace(tmp, dest)\n", "            os.replace(tmp, dest)\n            tmp.touch()\n"),  # U22 partial left
    # finding 4 (the director's ruling: inside (A)): a truth capture serves one product unless a reuse key is declared
    (C, "            if self.truth_uses and key is None:", "            if False:"),        # U23 skipped hook admitted
    (C, "            if self.truth_uses and key != self.truth_key:", "            if False:"),  # U24 other key admitted
    (C, "            self.truth_uses, self.truth_key = self.truth_uses + 1, key",
        "            self.truth_uses, self.truth_key = 0, key"),                              # U25 uses never counted
    (C, "        self.truth_uses, self.truth_key = 0, None\n", ""),                          # U26 no reset on a new truth
    (S5N, "truth_reuse_key=bootstrap_truth_key if a.bootstrap_seeds is not None else None",
          "truth_reuse_key=None"),                                                         # U27 bootstraps undeclared
    (S5N, '"permute_seed", "pseudo_seed",', '"permute_seed",'),                            # U28 key misses the seed
    # the director's check: rerun-check passes only on exactly the manifest's products (A3 §6)
    (C, '"extra": sorted(have - set(want))}', '"extra": []}'),                               # U29 extras ignored
    (C, '{"missing": sorted(set(want) - have),', '{"missing": [],'),                       # U30 missing ignored
] + [(f, SET_PASS, "),") for f in ("ensemble/ens_s5n_pseudo.py", "ensemble/ens_s5p_nullexp.py",
                                     "ensemble/ens_pvl_unfold.py")]               # U31-U33 the set ignored per wrapper
NEW += [   # codex-school read 2's findings
    (C, "            if ec.sha256_file(dest) != side_sha:", "            if False:"),  # U34 published bytes unchecked
    (C, '            if json.loads(str(side_back["meta"])) != json.loads(str(out_arrays["meta"])):',
        "            if False:"),                                                   # U35 saved meta unchecked
    (C, "            if self.truth is not None and not self._truth_bound:", "            if False:"),  # U36 unbound kept
    (C, "    if Path(_mod.__file__).resolve() != _want.resolve():", "    if False:"),  # U37 a cached module used
    (C, "    if odd:", "    if False:"),                                             # U38 non-files counted
    (C, "            os.replace(tmp, dest)\n        except BaseException:\n            if ours:\n                _unlink_quietly(tmp)\n            raise\n",
        "        except BaseException:\n            if ours:\n                _unlink_quietly(tmp)\n            raise\n        os.replace(tmp, dest)\n"),  # U39 rename outside the cleanup (read 1's code)
]
NEW += [   # codex-school read 3's findings (the director approved FIX-ALL-IN-JOB, 2026-12-09)
    (C, "        except BaseException:\n            _unlink_quietly(dest)\n            raise\n",
        "        except ec.Refused:\n            _unlink_quietly(dest)\n            raise\n"),   # U40 a raising hash keeps it
    (C, "            _unlink_quietly(dest)\n", "            pass\n"),                  # U41 the changed file is kept
    (C, '        try:\n            try:\n                written = ec.write_npz_x(tmp, out_arrays)   # "xb": refuses an existing partial\n'
        '            except FileExistsError:\n                ours = False\n                raise\n',
        "        written = ec.write_npz_x(tmp, out_arrays)\n        try:\n"),       # U42 the write outside the cleanup
    (C, "            if ours:\n", "            if True:\n"),                       # U43 another's partial removed
    (C, "    except OSError:\n        pass\n", "    except OSError:\n        raise\n"),   # U44 an unlink error masks
]


def run_all(root):
    """None if every test file passes, else (test file, 'assert'|'load', first failing test ids)."""
    env = dict(os.environ, LR_REPO=str(REPO))
    for t in TESTS:
        r = subprocess.run([PY, "-B", str(root / "nd-unfolding" / t)], capture_output=True, text=True, cwd=root,
                           env=env, timeout=1800)
        if r.returncode != 0:
            out = r.stdout + r.stderr
            ids = re.findall(r"^(?:FAIL|ERROR): (\S+) \(", out, flags=re.M)
            real = [i for i in ids if i != "test_module" and not i.startswith("unittest.loader")]
            loaded = re.search(r"^Ran \d+ tests? in", out, flags=re.M) and "Failed to import test module" not in out
            return t, ("assert" if real and loaded else "load"), real[:3]
    return None


def main():
    with tempfile.TemporaryDirectory(prefix="ensunionb-") as td:
        base = Path(td) / "base"
        for d in ("ensemble", "evw5d", "ess_e"):
            shutil.copytree(SRC / d, base / "nd-unfolding" / d, ignore=shutil.ignore_patterns("__pycache__"))
        (base / "nd-unfolding/tests").mkdir()
        for t in TESTS:
            shutil.copy(SRC / t, base / "nd-unfolding" / t)
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        st = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--", "nd-unfolding/ensemble",
                             "nd-unfolding/tests", "nd-unfolding/evw5d", "nd-unfolding/ess_e"], capture_output=True, text=True).stdout
        print(f"HEAD {head} porcelain_under_copied_dirs=[{st.strip()}]", flush=True)
        base_hit = run_all(base)
        ok = base_hit is None
        print("BASELINE", "PASS" if ok else f"FAIL {base_hit}", flush=True)
        if not ok:
            print("STOP: the unmutated copy does not pass")
            return 2
        killed = declared = bad = 0
        load_kills = []
        rows = [(f"M{i:02d}", i, m) for i, m in enumerate(OLD, 1)] + [(f"U{i:02d}", None, m) for i, m in enumerate(NEW, 1)]
        for tag, i, (f, a, b) in rows:
            root = Path(td) / tag
            shutil.copytree(base, root)
            p = root / "nd-unfolding" / f
            s = p.read_text()
            if s.count(a) != 1:
                print(f"{tag} NOT-APPLIED ({s.count(a)} matches)  {f}", flush=True)
                shutil.rmtree(root)
                bad += 1
                continue
            p.write_text(s.replace(a, b))
            hit = run_all(root)
            shutil.rmtree(root)
            if hit is not None:
                killed += 1
                verdict = f"killed[{hit[1]}] by {hit[0]} {','.join(hit[2])}"
                if hit[1] == "load":
                    load_kills.append(tag)
            elif i is not None and i in DECLARED:
                declared += 1
                verdict = "SURVIVED (declared: %s)" % DECLARED[i]
            else:
                bad += 1
                verdict = "SURVIVED (UNDECLARED)"
            print(f"{tag} {verdict}  {f}: {a.strip()[:70]}", flush=True)
        u_load = [t for t in load_kills if t.startswith("U")]
        print(f"load_kills={load_kills} u_load_kills={u_load}")
        print(f"mutants={len(rows)} killed={killed} declared_survivors={declared} undeclared_or_not_applied={bad}")
        return 0 if bad == 0 and not u_load else 1


if __name__ == "__main__":
    sys.exit(main())
