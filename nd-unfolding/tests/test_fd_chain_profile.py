"""fd_chain_profile.py and fd_chain_compare.py: the unchanged tools with their pins from a profile, and the comparison of
two runs. Run: python3 -B nd-unfolding/tests/test_fd_chain_profile.py"""
import ast
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
import fd_chain_compare as C  # noqa: E402
import fd_chain_omit as O  # noqa: E402
import fd_chain_profile as P  # noqa: E402

FDV = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd"
V1RUN = FDV / "receipts-vf/p1/run"
PY = [sys.executable, "-I", "-B"]
BASE = json.loads(P.BASE.read_bytes())
ZERO = "0" * 64


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def carried(name="t") -> dict:
    """A new profile that carries every value of the base, on this machine."""
    here = P.this_machine()
    return {"schema": P.SCHEMA, "name": name, "base_sha256": P.BASE_SHA256,
            "machine": {c: {"runs_on": dict(here), "upstream_made_on": dict(here)} for c in P.COMMANDS}, "split": {},
            "modules": {m: {k: "$carry" for k in d} for m, d in BASE["modules"].items()},
            "paths": {k: "$carry" for k in BASE["paths"]}, "flags": {k: "$carry" for k in BASE["flags"]},
            "inline": {f: {x: "$carry" for x in d} for f, d in BASE["inline"].items()}}


def swap(x, old: str, new: str):
    """``x`` with every string leaf that is ``old`` (a digest: or its first 8 digits) replaced."""
    if isinstance(x, dict):
        return {k: swap(v, old, new) for k, v in x.items()}
    if isinstance(x, list):
        return [swap(v, old, new) for v in x]
    if x == old:
        return new
    return new[:len(x)] if isinstance(x, str) and len(x) in (8, 16) and len(old) == 64 and old.startswith(x) else x


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="chain-profile-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)

    def write(self, prof: dict, name="p.json") -> Path:
        p = self.tmp / name
        p.write_text(json.dumps(prof, indent=1))
        return p

    def refused(self, prof: dict, text: str):
        with self.assertRaises(P.Stop) as e:
            P.load(self.write(prof))
        self.assertIn(text, str(e.exception))

    def drive(self, profile: Path, *args, digest=None):
        return subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "run", "--profile", str(profile), "--profile-sha256",
                               digest or sha(profile.read_bytes()), *args], capture_output=True, text=True, cwd=self.tmp)

    def inside(self, profile: Path, code: str):
        """``code`` in a fresh python after the profile is installed."""
        head = (f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport fd_chain_profile as P\n"
                f"prof = P.load({str(profile)!r}, {sha(profile.read_bytes())!r})\nP.install(prof)\n")
        r = subprocess.run([*PY, "-c", head + code], capture_output=True, text=True, cwd=self.tmp)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return r.stdout


# ------------------------------------------------------------------------------------------------ the base profile

class Base(Tmp):
    def test_the_base_is_what_the_unchanged_code_holds(self):
        r = subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "extract"], capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(r.stdout, P.BASE.read_bytes())

    def test_setting_the_base_changes_no_constant(self):
        code = ("import importlib, json\n"
                "s = sys.meta_path[0]\n"
                "s.set_, bad = s.set, []\n"
                "def check(name, M):\n"
                "    before = {k: (repr(v), type(v)) for k, v in vars(M).items() if not k.startswith('__')}\n"
                "    s.set_(name, M)\n"
                "    after = {k: (repr(v), type(v)) for k, v in vars(M).items() if not k.startswith('__')}\n"
                "    bad.extend(f'{name}.{k}' for k in before if before[k] != after[k] and k != 'subprocess')\n"
                "s.set = check\n"
                "for m in P.MODULES: importlib.import_module(m)\n"
                "print(json.dumps([bad, sorted(s.done) == sorted(P.MODULES)]))\n")
        bad, every = json.loads(self.inside(P.BASE, code))
        self.assertEqual([sorted(bad), every], [sorted(f"{m}.{f}" for m, fs in P.NOT_RUN.items() for f in fs), True])

    def test_every_committed_file_it_names_is_there_and_matches(self):
        r = subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "check", "--profile", str(P.BASE), "--files"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-2000:])

    def test_no_other_constant_is_computed_from_a_pin(self):
        """A constant a module computes from its pins must be set too, or it keeps the base's value."""
        known = {"fd_g_figures": {"ORDER", "SIXTEEN"}}                 # from fd_g_compare.PREDICTIONS' names, set before
        for m in P.MODULES:
            path = next(d / f"{m}.py" for d in (ND, *P.P2_DIRS) if (d / f"{m}.py").exists())
            pins = set(BASE["modules"][m])
            for n in ast.parse(path.read_text()).body:
                if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name):
                    name = n.targets[0].id
                    inner = {x for f in ast.walk(n.value) if isinstance(f, ast.Lambda) for x in ast.walk(f)}
                    used = {x.id for x in ast.walk(n.value) if isinstance(x, ast.Name) and x not in inner} & pins
                    if used and name not in pins | known.get(m, set()) | P.FORMATS:
                        self.fail(f"{m}.{name} is computed from {sorted(used)} and is not in the profile")


# ------------------------------------------------------------------------------------------------ a new profile

class Load(Tmp):
    def test_all_carried_is_the_base(self):
        got = P.load(self.write(carried()))
        self.assertEqual([got[k] for k in P.PARTS], [BASE[k] for k in P.PARTS])

    def test_the_template_is_refused_until_filled(self):
        self.refused(P.template("t"), "values still $todo")

    def test_a_missing_value_is_refused(self):
        for drop in (("modules", "fd_vf_addition", "OLD_F0"), ("modules", "s1_assemble"), ("paths", "s1_npz"),
                     ("flags", "--f1-root"), ("inline", "prr_read.grade_matrices"),
                     ("inline", "fd_vf_p2.xk_run_dir", "cov2d-xk-g2r-20261116/run")):
            q = carried()
            d = q
            for k in drop[:-1]:
                d = d[k]
            del d[drop[-1]]
            with self.subTest(drop):
                self.refused(q, drop[-1])

    def test_a_missing_label_is_refused(self):
        for drop in (lambda q: q["modules"]["fd_cpl_addition"].pop("LABELS"),
                     lambda q: q["modules"]["fd_vf_addition"].pop("LABELS"),
                     lambda q: q["modules"]["fd_deposit_candidate"].pop("REFERENCE_LABEL"),
                     lambda q: q["modules"]["fd_deposit_candidate"].pop("STATUS"),
                     lambda q: q["modules"]["fd_deposit_candidate"].pop("LABELS"),
                     lambda q: q["modules"]["fd_deposit_candidate"]["LABELS"].pop("covariance"),
                     *(lambda q, f=f: q["inline"][f].popitem() for f in ("fd_cpl_addition.deposit_variant",
                                                                         "fd_vf_addition.deposit_variant"))):
            q = carried()
            q["modules"]["fd_deposit_candidate"]["LABELS"] = dict(BASE["modules"]["fd_deposit_candidate"]["LABELS"])
            drop(q)
            self.refused(q, "refused")

    def test_the_status_is_one_value(self):
        for k in ("STATUS", "LABELS"):
            q = carried()
            q["modules"]["fd_deposit_candidate"][k] = "x" if k == "STATUS" else {
                **BASE["modules"]["fd_deposit_candidate"]["LABELS"], "status": "x"}
            self.refused(q, "status is not STATUS")

    def test_an_unknown_value_is_refused(self):
        q = carried()
        q["modules"]["fd_vf_addition"]["NEW"] = "x/y"
        self.refused(q, "NEW")

    def test_another_shape_is_refused(self):
        q = carried()
        q["modules"]["fd_vf_addition"]["OLD_F0"] = {"$tuple": ["docs/x"]}
        self.refused(q, "1 items, the base has 2")

    def test_a_short_digest_is_refused(self):
        q = carried()
        q["modules"]["fd_vf_addition"]["VF_BLOCK_NPZ"] = "cef8460a"
        self.refused(q, "not a 64-digit digest")

    def test_one_of_two_copies_changed_is_refused(self):
        q = carried()
        q["modules"]["fd_g_compare"]["PINS"] = {**BASE["modules"]["fd_g_compare"]["PINS"], "s1_npz": ZERO}
        self.refused(q, "one file in the base differ")

    def test_a_split_needs_a_reason_and_must_be_one(self):
        q = carried()
        q["modules"]["fd_g_compare"]["PINS"] = {**BASE["modules"]["fd_g_compare"]["PINS"], "s1_npz": ZERO}
        q["split"] = {"db000707": "a test"}
        P.load(self.write(q))
        q["split"] = {"db000707": " "}
        self.refused(q, "says why")
        q = carried()
        q["split"] = {"db000707": "nothing is split"}
        self.refused(q, "which is not split")

    def test_the_name_v1_and_another_base_are_refused(self):
        self.refused(carried("v1"), "its own name")
        self.refused({**carried(), "base_sha256": ZERO}, "its own name")

    def test_the_profile_must_be_the_bytes_named(self):
        r = self.drive(P.BASE, "vf-block", "--", "--repo", str(REPO), "--out-dir", str(self.tmp / "b"), digest=ZERO)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("STOP", r.stderr)
        self.assertFalse((self.tmp / "b").exists())


class Machine(Tmp):
    def test_a_new_profile_runs_only_on_its_machine(self):
        for role in ("runs_on", "upstream_made_on"):
            for k in P.MACHINE_KEYS:
                q = carried()
                q["machine"]["vf-block"][role][k] = "another"
                r = self.drive(self.write(q), "vf-block", "--", "--repo", str(REPO), "--out-dir", str(self.tmp / "b"))
                with self.subTest(role=role, key=k):
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn(f"machine.vf-block.{role} is not this machine", r.stderr)
                    self.assertFalse((self.tmp / "b").exists())

    def test_a_new_profile_without_a_machine_is_refused(self):
        q = carried()
        del q["machine"]["vf-block"]["upstream_made_on"]
        r = self.drive(self.write(q), "vf-block", "--", "--repo", str(REPO), "--out-dir", str(self.tmp / "b"))
        self.assertIn("machine.vf-block.upstream_made_on must give", r.stderr)

    @unittest.skipUnless(importlib.util.find_spec("threadpoolctl"), "needs threadpoolctl")
    def test_a_profile_that_says_zen_runs_every_step_on_zen(self):
        """The driver starts only through v2_run_zen.py then, and starts each step through it. No input is here, so the step stops
        after it has said which core it is on."""
        q = {**carried(), "omit": CLOSURE}
        for m in q["machine"].values():
            for role in m.values():
                role["core"] = "Zen"
        profs = {"Zen": self.write(q), "plain": self.write({**carried(), "omit": CLOSURE}, "plain.json")}
        for name, through in (("Zen", True), ("Zen", False), ("plain", False)):
            out, p = self.tmp / f"{name}-{through}", profs[name]
            r = subprocess.run([*PY, *([str(ND / "v2_run_zen.py")] if through else []), str(ND / "fd_chain_profile.py"), "run", "--profile", str(p),
                                "--profile-sha256", sha(p.read_bytes()), "first-without", "--", "--run-dir", str(out), "--scratch",
                                str(self.tmp / "none")], capture_output=True, text=True, cwd=self.tmp,
                               env={k: v for k, v in os.environ.items() if k != "OPENBLAS_CORETYPE"})
            with self.subTest(name=name, through=through):
                self.assertEqual(r.returncode, 1, r.stderr[-1500:])
                if name == "Zen" and not through:
                    self.assertIn("is not this machine (profile, here): {'core': ['Zen', ", r.stderr)
                    self.assertFalse(out.exists())
                    continue
                said = (out / "logs/without-g.err").read_text()
                self.assertEqual(said.count(" core Zen threads 1"), 2 * through, said)
                self.assertEqual(json.loads((out / "PROFILE.json").read_text())["machine"]["core"] == "Zen", through)


    @unittest.skipUnless(importlib.util.find_spec("threadpoolctl"), "needs threadpoolctl")
    def test_the_drivers_own_work_is_on_zen_with_one_thread_from_start_to_end(self):
        """vf-block works in the driver's process. Zen set by hand with two threads is refused before it starts; a second thread
        that appears during the work makes the run end with 9, and its record says so."""
        q = carried()
        for m in q["machine"].values():
            for role in m.values():
                role["core"] = "Zen"
        p, clean = self.write(q), {k: v for k, v in os.environ.items() if not k.startswith(("OPENBLAS", "OMP", "MKL"))}
        out = self.tmp / "two"
        r = subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "run", "--profile", str(p), "--profile-sha256", sha(p.read_bytes()), "vf-block",
                            "--", "--repo", str(REPO), "--out-dir", str(out)], capture_output=True, text=True, cwd=self.tmp,
                           env={**clean, "OPENBLAS_CORETYPE": "Zen", "OPENBLAS_NUM_THREADS": "2"})
        self.assertEqual((r.returncode, out.exists()), (9, False), r.stderr[-1500:])
        self.assertIn("REFUSED the driver, before", r.stderr)
        for threads, rc in ((1, 0), (2, 9)):
            out = self.tmp / f"work{threads}"
            (self.tmp / "fakework.py").write_text(f"import pathlib\ndef main(argv):\n    import threadpoolctl\n    threadpoolctl.threadpool_limits({threads})\n"
                                                  f"    pathlib.Path({str(out)!r}).mkdir()\n    return 0\n")
            code = (f"import sys\nsys.path[:0] = [{str(ND)!r}, {str(self.tmp)!r}]\nimport fd_chain_profile as P\n"
                    f"P.COMMANDS['vf-block'] = ('fakework', [])\nsys.exit(P.main(['run', '--profile', {str(p)!r}, '--profile-sha256', "
                    f"{sha(p.read_bytes())!r}, 'vf-block', '--', '--out-dir', {str(out)!r}]))\n")
            r = subprocess.run([*PY, "-c", code], capture_output=True, text=True, cwd=self.tmp,
                               env={**clean, "OPENBLAS_CORETYPE": "Zen", "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"})
            self.assertEqual((r.returncode, json.loads((out / "PROFILE.json").read_text())["rc"]), (rc, rc), r.stderr[-1500:])


# ------------------------------------------------------------------------------------------------ setting the values

class Set(Tmp):
    OLD = BASE["modules"]["fd_g_compare"]["PINS"]["s1_npz"]

    def changed(self) -> Path:
        """Every copy of the S1 assembly's digest, its path and the F1 root changed; the rest carried."""
        q = carried()
        q["modules"] = swap(BASE["modules"], self.OLD, ZERO)
        q["modules"]["fd_xcov_steps"]["S1_NPZ"] = {"$path": P.SCRATCH + "s1-new/s1.npz"}
        q["paths"]["s1_npz"] = "$P/s1-new/s1.npz"
        q["flags"]["--f1-root"] = "$P/f1-new"
        return self.write(q)

    def test_every_module_gets_the_new_value_in_this_process_and_in_both_kinds_of_step(self):
        p = self.changed()
        code = ("import json, fd_g_compare as G, fd_g_diag as D, fd_g_followup as U, fd_flux_boot as B, fd_f0_regrade as R\n"
                "import fd_cpl_addition as A, fd_vf_addition as V, fd_gencmp_e as E\n"
                "print(json.dumps([x['s1_npz'] for x in (G.PINS, D.PINS, U.PINS, U.SENS2_PINS, B.PINS, R.PINS, A.PINS)]\n"
                "                 + [E.step_pins('g_diag', {'g': 'x'}, {})['s1_npz']]))\n")
        self.assertEqual(json.loads(self.inside(p, code)), [ZERO] * 8)
        for m in ("fd_cpl_addition", "fd_vf_addition"):
            code = (f"import {m} as M, subprocess\n"
                    "r = M.subprocess.run([sys.executable, '-I', '-B', '-c', 'import sys, fd_g_compare as G; "
                    "print(G.PINS[\"s1_npz\"], sys.argv[1:])', 'a', 'b'], stdout=subprocess.PIPE, text=True)\n"
                    "print(r.returncode, r.stdout)\n")
            self.assertEqual(self.inside(p, code).split(), ["0", ZERO, "['a',", "'b']"])

    def test_a_script_step_runs_the_tools_own_main_with_its_argv(self):
        q = carried()
        q["modules"] = swap(BASE["modules"], BASE["modules"]["fd_vf_addition"]["PINS"]["v_f_csv"], ZERO)
        code = ("import fd_vf_addition as V, subprocess\n"
                f"r = V.subprocess.run([sys.executable, '-I', '-B', {str(ND / 'fd_vf_addition.py')!r}, 'block', '--repo', "
                f"{str(REPO)!r}, '--out-dir', {str(self.tmp / 'b')!r}], capture_output=True, text=True)\n"
                "print(r.returncode); print(r.stderr)\n")
        ok = self.inside(P.BASE, code)
        self.assertEqual(ok.split()[0], "0", ok)
        self.assertEqual((self.tmp / "b/vf_block.json").read_bytes(), (FDV / "with-vf/block/vf_block.json").read_bytes())
        shutil.rmtree(self.tmp / "b")
        bad = self.inside(self.write(q), code)
        self.assertEqual(bad.split()[0], "1", bad)
        self.assertIn("V0", bad)
        self.assertFalse((self.tmp / "b").exists())

    def test_an_unknown_kind_of_step_is_refused(self):
        run = P.steps({"_path": "x", "_sha256": "y"}).run
        for cmd in (["bash", "-c", "true"], [sys.executable, "-B", "x.py"]):
            with self.assertRaises(P.Stop):
                run(cmd)

    def test_the_chains_input_paths_are_the_profiles(self):
        code = ("import json, pathlib, fd_cpl_addition as A, fd_gencmp_e as E\n"
                "p = A.Paths(pathlib.Path('/d'), pathlib.Path('/p'), pathlib.Path('/b'))\n"
                "e = E.Paths(pathlib.Path('/d'), pathlib.Path('/b'), pathlib.Path('/r'), 'chdefs')\n"
                "f = [*p.f0(), *p.f1('F', 'S')]\n"
                "print(json.dumps([str(p.s1_npz), f[f.index('--s1-npz') + 1], f[f.index('--f1-root') + 1], str(e.s1_npz),\n"
                "                  str(e.s5p_root), f[f.index('--f0b-readout') + 1], f[f.index('--d16-dir') + 1]]))\n")
        self.assertEqual(json.loads(self.inside(self.changed(), code)),
                         ["/p/s1-new/s1.npz", "/p/s1-new/s1.npz", "/p/f1-new", "/r/inputs/s1-new/s1.npz", "/r/pred", "F",
                          "/d/docs/orchestration/state/s5p/stage3/f4"])

    def test_a_default_bound_to_a_pin_follows_it(self):
        q = carried()
        q["modules"] = swap(BASE["modules"], BASE["modules"]["fd_g_compare"]["PINS"]["cmodel_json"], ZERO)
        code = ("import prr_read as R, fd_deposit_candidate as DC\n"
                "d = R.check_inputs.__defaults__[-1]\n"
                "print(d['nd-unfolding/pv-ladder/readouts/cmodel_5d.json'], d is R.INPUT_PINS)\n"
                "print(all(DC.DEFAULT in f.__defaults__ for f in (DC.package, DC.reference, DC.check, DC.load_pinned)))\n")
        self.assertEqual(self.inside(self.write(q), code).split(), [ZERO, "True", "True"])

    def test_a_deposit_variants_pins_follow_and_its_labels_stay(self):
        q = carried()
        q["modules"] = swap(BASE["modules"], BASE["modules"]["fd_deposit_candidate"]["PINS"]["g_readout"], ZERO)
        code = ("import fd_deposit_candidate as DC\n"
                "print(DC.DEFAULT.pins['g_readout'], DC.DEFAULT.labels is DC.LABELS, DC.check.__defaults__[-1] is DC.DEFAULT)\n")
        self.assertEqual(self.inside(self.write(q), code).split(), [ZERO, "True", "True"])

    def test_the_deposits_labels_are_settings_and_the_base_keeps_v1s_words(self):
        code = ("import json, fd_deposit_candidate as DC, fd_cpl_addition as A, fd_vf_addition as V\n"
                "pins = {'data_product': '0' * 64, 'g_readout': '1' * 64}\n"
                "vs = [DC.DEFAULT, A.deposit_variant(pins), V.deposit_variant(pins)]\n"
                "print(json.dumps([DC.REFERENCE_LABEL, *(v.labels for v in vs), DC.DEFAULT.labels is DC.LABELS]))\n")
        old = json.loads(self.inside(P.BASE, code))
        self.assertTrue(all("aper's chi2" in x for x in (old[0], *(v["covariance"] for v in old[1:4]))))
        plain = subprocess.run([*PY, "-c", f"import sys\nsys.path.insert(0, {str(ND)!r})\n" + code], capture_output=True, text=True)
        self.assertEqual(json.loads(plain.stdout), old)                     # the unchanged tools, without this driver

        def said(x: str) -> str:
            return x.replace("The paper's chi2", "The chi2").replace("reference predictions used for the paper's chi2", "five predictions")
        q = carried()
        dc = BASE["modules"]["fd_deposit_candidate"]
        q["modules"]["fd_deposit_candidate"].update(REFERENCE_LABEL=said(dc["REFERENCE_LABEL"]),
                                                    LABELS={k: said(v) for k, v in dc["LABELS"].items()})
        for f in ("fd_cpl_addition.deposit_variant", "fd_vf_addition.deposit_variant"):
            q["inline"][f] = {k: said(v) for k, v in BASE["inline"][f].items()}
        new = json.loads(self.inside(self.write(q), code))
        self.assertEqual(new, [said(old[0]), *({k: said(v) for k, v in d.items()} for d in old[1:4]), True])
        self.assertNotIn("aper's chi2", json.dumps(new))

    def test_the_two_blocks_labels_are_settings(self):
        """The run-period block's quote its audit's numbers, and its control L compares them: with another audit, v1's words stop."""
        pair = {X: {"E": e, "a": [1.51, -0.2]} for X, e in (("PA", 0.853), ("PB", 0.56), ("PC", 0.617))}
        old = {"item1_overlap": {"identification": {"best_pair_in_DR": {"candidates": ["g:GEANT_Pion#1", "r:C_resp:meson#1"], **pair}}},
               "item3_5a_vs_5b": {"periods": {"PB": {"mean_offset": {"5A": -0.02699, "5B": -0.02724}, "difference_chi2_combined_diagonal": 81.6},
                                              "PC": {"mean_offset": {"5A": 0.04806, "5B": 0.04671}, "difference_chi2_combined_diagonal": 192.8}}}}
        new = json.loads(json.dumps(old))                   # the parts of an audit that the labels quote, with version 1's numbers
        new["item3_5a_vs_5b"]["periods"]["PB"]["mean_offset"]["5B"] = -0.0123456
        docs = [self.tmp / f"{n}.json" for n in ("old", "new")]
        for p, x in zip(docs, (old, new)):
            p.write_text(json.dumps(x))
        code = ("import json, fd_cpl_addition as A, fd_vf_addition as V\n"
                "def ok(p):\n    try:\n        A.check_labels(A.LABELS, json.load(open(p)))\n        return True\n    except A.Stop:\n        return False\n"
                f"said = [ok(p) for p in {[str(p) for p in docs]!r}]\n"
                "dp = {'labels': {'units': 'u'}}\n"
                "print(); print(json.dumps([said, A.product_labels(dp)['context_5a_5b'], V.product_labels(dp)['block']]))\n")
        a, v = (BASE["modules"][m]["LABELS"] for m in ("fd_cpl_addition", "fd_vf_addition"))
        self.assertEqual(json.loads(self.inside(P.BASE, code).splitlines()[-1]), [[True, False], a["context_5a_5b"], v["block"]])
        q = carried()
        words = a["context_5a_5b"].replace("PB -2.724%", "PB -1.235%")
        q["modules"]["fd_cpl_addition"]["LABELS"] = {**a, "context_5a_5b": words}
        q["modules"]["fd_vf_addition"]["LABELS"] = {**v, "block": "another source of the factors (test)"}
        self.assertEqual(json.loads(self.inside(self.write(q), code).splitlines()[-1]), [[False, True], words, "another source of the factors (test)"])

    def test_the_v_f_product_and_deposit_can_carry_the_period_blocks_labels(self):
        """version 1's V_F files don't say that the run-period block came after the data. The setting adds its labels and nothing else."""
        code = ("import json, fd_vf_addition as V\n"
                "dp = {'labels': {'units': 'u'}}\n"
                "pins = {'data_product': 'a', 'g_readout': 'b'}\n"
                "v = V.deposit_variant(pins)\n"
                "print(); print(json.dumps([V.product_labels(dp), v.labels, [v.key, v.name, v.pins, v.sources], V.LABELS]))\n")
        base = json.loads(self.inside(P.BASE, code).splitlines()[-1])
        q = carried()
        words = {**BASE["modules"]["fd_cpl_addition"]["LABELS"], "decision": "another decision (test)"}
        q["modules"]["fd_cpl_addition"]["LABELS"] = words
        for on in (None, False, True):
            q.pop("period_labels_in_vf", None)
            q.update({} if on is None else {"period_labels_in_vf": on})
            got = json.loads(self.inside(self.write(q), code).splitlines()[-1])
            block = [x.pop("run_period_block", None) for x in got[:2]]
            self.assertEqual(got, base)
            self.assertEqual(block, [words] * 2 if on else [None] * 2)
        self.assertIn("after the data were seen", block[1]["block"])
        for bad in ("yes", 1, None, {}):
            with self.assertRaises(P.Stop) as e:
                P.load(self.write({**q, "period_labels_in_vf": bad}))
            self.assertIn("period_labels_in_vf", str(e.exception))

    def test_a_tool_that_writes_the_period_blocks_labels_itself_stops(self):
        V = types.SimpleNamespace(A=types.SimpleNamespace(LABELS=dict.fromkeys(P.PERIOD_LABELS, "x")),
                                  product_labels=lambda dp: {"run_period_block": 1}, deposit_variant=None)
        P.period_labels(V)
        with self.assertRaises(P.Stop):
            V.product_labels({})

    def test_the_data_products_can_carry_dated_notes_beside_two_texts(self):
        """The texts stay as they are, and each product gets the notes about the texts it has."""
        code = ("import json, fd_data_product as F, fd_cpl_addition as A, fd_vf_addition as V\n"
                "dp = {'labels': {'units': 'u'}}\n"
                "print(); print(json.dumps([F.LABELS, A.product_labels(dp), V.product_labels(dp), V.deposit_variant({'data_product': 'a', "
                "'g_readout': 'b'}).labels]))\n")
        base = json.loads(self.inside(P.BASE, code).splitlines()[-1])
        self.assertIn("grades travel with this product", base[0]["limitation"])
        words = {"cells_note": "about the boxes (test)", "limitation_note": "about the grades (test)"}

        def named(text: str) -> dict:
            f = self.tmp / "notes.json"
            f.write_text(text)
            return {**carried(), "product_notes": {"path": str(f), "sha256": sha(text.encode())}}
        q = named(json.dumps(words))
        got = json.loads(self.inside(self.write(q), code).splitlines()[-1])
        self.assertEqual(got, [{**base[0], **words}, *({**b, "cells_note": words["cells_note"]} for b in base[1:3]), base[3]])
        self.refused({**q, "product_notes": {**q["product_notes"], "sha256": ZERO}}, "isn't the file named")
        for bad in (None, "notes.json", {}, {"path": "no/such/file", "sha256": ZERO}, {**q["product_notes"], "why": "x"}):
            self.refused({**q, "product_notes": bad}, "product_notes")
        for text in ({"cells_note": "x"}, {**words, "units": "x"}, {**words, "cells_note": " "}, {**words, "cells_note": 1}, ["cells_note", "limitation_note"]):
            self.refused(named(json.dumps(text)), "product_notes")
        self.refused(named("not json"), "product_notes")

    def test_a_tool_that_writes_a_note_itself_stops(self):
        notes = dict.fromkeys(P.PRODUCT_NOTES, "x")
        with self.assertRaises(P.Stop):
            P.product_notes("fd_data_product", types.SimpleNamespace(LABELS={"limitation_note": "y"}), notes)
        M = types.SimpleNamespace(product_labels=lambda dp: {"cells_note": "y"})
        P.product_notes("fd_cpl_addition", M, notes)
        with self.assertRaises(P.Stop):
            M.product_labels({})

    def test_a_deposit_built_with_other_words_differs_from_v1s_in_those_words_only(self):
        """fd_deposit_candidate's own build and check, on v1's committed data product and Stage G readout."""
        q, old = carried(), "reference predictions used for the paper's chi2; not part of the measurement"
        dc = q["modules"]["fd_deposit_candidate"]
        dc["REFERENCE_LABEL"], dc["STATUS"] = "other words (test)", "another status (test)"
        dc["LABELS"] = {k: v.replace("The paper's chi2", "The chi2")
                        for k, v in BASE["modules"]["fd_deposit_candidate"]["LABELS"].items()} | {"status": dc["STATUS"]}
        status = BASE["modules"]["fd_deposit_candidate"]["STATUS"]
        for name, prof in (("v1", P.BASE), ("new", self.write(q))):
            out, dp, g = self.tmp / name, FDV / "data-product/fd_data_product.json", FDV / "readout/fd_g_readout.json"
            code = ("import fd_deposit_candidate as DC\n"
                    f"for a in (['build', '--out-dir', {str(out)!r}], ['check', '--package', {str(out)!r}]):\n"
                    f"    assert DC.main([*a, '--data-product', {str(dp)!r}, '--g-readout', {str(g)!r}]) == 0\n")
            self.inside(prof, code)
            for f in sorted(p.name for p in out.iterdir()):
                want, got = ((d / f).read_text() for d in (FDV / "deposit-candidate", out))
                if name == "new":
                    self.assertEqual(want.count(status), int(f.endswith(".json")), f)
                    want = want.replace(old, "other words (test)").replace("The paper's chi2", "The chi2").replace(status, dc["STATUS"])
                if f.endswith(".json"):
                    want, got = ({k: v for k, v in json.loads(x).items() if k != "code_sha256"} for x in (want, got))
                self.assertEqual(got, want, f)

    def test_a_variants_stated_pin_is_kept(self):
        """A pin the profile states for DEFAULT alone is DEFAULT's, although PINS is the same object in the code."""
        q = carried()
        d = q["modules"]["fd_deposit_candidate"]["DEFAULT"] = copy.deepcopy(BASE["modules"]["fd_deposit_candidate"]["DEFAULT"])
        old = d["$fields"]["pins"]["data_product"]
        d["$fields"]["pins"]["data_product"], q["split"] = ZERO, {old[:8]: "a test"}
        code = "import fd_deposit_candidate as DC\nprint(DC.DEFAULT.pins['data_product'], DC.PINS['data_product'])\n"
        self.assertEqual(self.inside(self.write(q), code).split(), [ZERO, old])

    def test_a_module_imported_before_the_profile_is_refused(self):
        r = subprocess.run([*PY, "-c", f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport s1_assemble, fd_chain_profile as P\n"
                            f"P.install(P.load({str(P.BASE)!r}))"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("imported before the profile was installed", r.stderr)

    def test_a_pin_the_profile_does_not_name_is_refused(self):
        q = P.load(P.BASE)
        del q["modules"]["s1_assemble"]["X01_SHA256"]
        s = P.Setter(q)
        import importlib.util
        spec = importlib.util.spec_from_file_location("s1_probe", ND / "s1_assemble.py")
        M = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(M)
        with self.assertRaises(P.Stop) as e:
            s.set("s1_assemble", M)
        self.assertIn("X01_SHA256", str(e.exception))


# ------------------------------------------------------------------------------------------------ inputs inside functions

def source(m: str) -> Path:
    return next(d / f"{m}.py" for d in (ND, *P.P2_DIRS) if (d / f"{m}.py").exists())


# what a literal inside a function may be without naming an input the driver must set
FORMAT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*/\d+|class_tau_1/3|schema/config/(background|capacity)")   # a schema's name, or a control's
CODE = re.compile(r"[A-Za-z0-9_]+\.py")                        # a tool's name in its own code_sha256
FIELD = re.compile(r"/([A-Za-z0-9_*]+(/[A-Za-z0-9_*]+)*/?)?")   # a field of a JSON record: no extension
_HELP = {"nd-unfolding/pv-ladder/readouts/h2_definition.json", "nd-unfolding/pv-ladder/readouts/cmodel_5d.json",
         "s1-20261024/s1_assembly.npz", "state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt"}
DECLARED = {                                                   # {why: {module or module.function: literals}}
    "help text of a flag that is required, so no path here is a default": {
        "fd_g_diag.build_args": _HELP, "fd_g_followup.build_args": _HELP,
        "fd_flux_boot.build_args": _HELP | {"sorted_NuEConstraint_FHC_RHC_IMD.txt"},
    },
    "the run's own output, or an output of an earlier step of the same run": {
        "fd_cpl_addition": {"cpl_block.npz", "cpl_block.json", "_cells.csv", "fd_cpl_table.json", "fd_cpl_table.md", "chain.json",
                            "fd_f0b_experiments.npz", "fd_f1_experiments.npz", "fd_data_product.json", "deposit.json"},
        "fd_data_product": {"_cells.csv"},
        "fd_deposit_candidate": {"cells.csv", "covariance.csv", "correlation.csv", "deposit.json"},
        "fd_f0_regrade": {".partial.npz"},
        "fd_vf_addition": {"vf_block.npz", "vf_block.json", "_cells.csv", "fd_vf_table.json", "fd_vf_table.md", "chain.json",
                           "fd_f0_readout.json", "fd_f0_experiments.npz", "fd_f0b_experiments.npz", "fd_f1_experiments.npz",
                           "deposit.json", "table-pairs.json", "predictions-chdefs.json"},
        "fd_vf_p2": {".vf.json", ".vf.txt", "rsnregrade.vf.json", "k/k.json", "k/", "inputs/"},
        "fd_xcov_steps": {"k.json"},
    },
    "a member of a directory the profile sets, by the name its producer gives it": {
        "fd_f0_regrade": {"runs/prod/cal", "runs/prod/pow", "L-5D-PV_e_closure_tune_v1.npz", "./ratios/L-5D-PV/", "./bridged/"},
        "fd_gencmp_e": {"predictions.json"},                                                 # --run-e's pred/
        "fd_vf_addition": {"fd_g_fig_modes.json"},                                           # OLD_E_FIG
        "fd_vf_p2": {"run/v0-a1/v0.json", "run/v1-a2/v1.json", "v0-a1/v0.json", "v1-a2/v1.json"},   # keys of the run copy's list
        "fd_xcov_steps": {"v0.json", "v1.json", "partb/out/ER/xsec.root", "partb/out/S1_", "partb/out/S3_", "/xsec.root",
                          "_b-_j-.npz", "S1_CV.npz"},                                                      # RE2, K's run directory, S1's list
        "s1_assemble": {"_b-_j-.npz"},
        "valid_region": {"INPUTS.sha256"},                                                   # DECL_DIR
    },
    "the key of an input the profile sets": {
        "fd_cpl_addition": {"cresp.npz"}, "fd_vf_addition": {"V_F.csv"},
        "fd_vf_p2": {"route2.npz", "route2.json", "s1_assembly.npz"},
    },
    "where code is, a reader's name and line in the fetch list, or a file it refuses": {
        "fd_vf_p2": {"docs/analysis-note", "nd-unfolding/prior_retention", "nd-unfolding/rsn", "data_b-_j-.npz",
                     "nd-unfolding/prior_retention/prr_read.py:", ",nd-unfolding/rsn/rsn_regrade.py:", "/S3_", "run/"},
        "fd_gencmp": {"/pscratch/"},
    },
}
# fd_cpl_addition.Paths: every input in these is an attribute or a flag the profile sets (path_inputs() refuses another)
PATHS_METHODS = {("fd_cpl_addition", f) for f in ("Paths.__init__", "Paths.f0", "Paths.f1")}


def inline_literals(m: str):
    """(function, literal) for each path or digest a function of module ``m`` holds, but docstrings and argparse's help."""
    for top in ast.parse(source(m).read_text()).body:
        inner = [(f"{top.name}.{x.name}", x) for x in top.body if isinstance(x, ast.FunctionDef)] if isinstance(top, ast.ClassDef) else []
        for name, fn in ([(top.name, top)] if isinstance(top, ast.FunctionDef) else inner):
            skip = set()
            for n in ast.walk(fn):
                if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
                    skip.add(id(n.value))
                if isinstance(n, ast.keyword) and n.arg == "help":
                    skip |= {id(x) for x in ast.walk(n)}
            for n in ast.walk(fn):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip:
                    v = n.value
                    if re.fullmatch(r"[0-9a-f]{8}|[0-9a-f]{16}|[0-9a-f]{64}", v) or not re.search(r"\s", v) and (
                            "/" in v and re.search(r"[A-Za-z0-9]", v)
                            or re.fullmatch(r"[\w.+-]+\.(npz|npy|json|csv|tsv|txt|md|root|pdf|sha256|py)", v)):
                        yield name, v


class Predictions(Tmp):
    """The deposit's reference file and the figure's values file against the profile's five prediction files."""

    def files(self):
        q = carried()
        q["modules"]["fd_g_compare"]["PREDICTIONS"] = swap(BASE["modules"]["fd_g_compare"]["PREDICTIONS"],
                                                           "gen5d_fluxfix/nuwro_cv_xsec5d_full.npz", "g139/nuwro_carbon_ana.npz")
        five = [(p["name"], p["path"], p["sha256"]) for p in q["modules"]["fd_g_compare"]["PREDICTIONS"]["$tuple"]]
        ref = {"predictions": [{"name": n, "source": f, "source_sha256": h} for n, f, h in five], "source": {"sha256": ZERO}}
        fig = {"predictions": [{"name": n, "file": f, "sha256": h} for n, f, h in five],
               "inputs": {"dp": {"bytes_digest_sha256": "1" * 64}, "g": {"bytes_digest_sha256": ZERO}}}
        return q, ref, fig

    def check(self, q, ref, fig) -> tuple[int, str]:
        r = subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "predictions", "--profile", str(self.write(q)), "--reference",
                            str(self.write(ref, "ref.json")), "--figure", str(self.write(fig, "fig.json"))],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_the_same_five_files_pass(self):
        rc, text = self.check(*self.files())
        self.assertEqual(rc, 0, text)
        self.assertEqual(text.count("g139/nuwro_carbon_ana.npz"), 1)
        q, ref, fig = self.files()                      # an input without a digest beside the right one
        del fig["inputs"]["dp"]["bytes_digest_sha256"]
        self.assertEqual(self.check(q, ref, fig)[0], 0)

    def test_every_difference_is_refused(self):
        cases = {"the figure's file": lambda q, r, f: f["predictions"][3].update(sha256="2" * 64),
                 "the deposit's file": lambda q, r, f: r["predictions"][4].update(source_sha256="2" * 64),
                 "both, but not the profile's": lambda q, r, f: (r["predictions"][0].update(source_sha256="2" * 64),
                                                                 f["predictions"][0].update(sha256="2" * 64)),
                 "another path": lambda q, r, f: f["predictions"][1].update(file="x.npz"),
                 "another order": lambda q, r, f: f["predictions"].reverse(),
                 "four in the figure": lambda q, r, f: f["predictions"].pop(),
                 "four in the deposit": lambda q, r, f: r["predictions"].pop(),
                 "the deposit's path": lambda q, r, f: r["predictions"][1].update(source="x.npz"),
                 "the deposit's order": lambda q, r, f: r["predictions"].reverse(),
                 "a name in the figure": lambda q, r, f: f["predictions"][2].update(name="x"),
                 "a name in the deposit": lambda q, r, f: r["predictions"][2].update(name="x"),
                 "six in the figure": lambda q, r, f: f["predictions"].append(dict(f["predictions"][0])),
                 "six in the deposit": lambda q, r, f: r["predictions"].append(dict(r["predictions"][0])),
                 "none in the figure": lambda q, r, f: f["predictions"].clear(),
                 "none in the deposit": lambda q, r, f: r["predictions"].clear(),
                 "none in both": lambda q, r, f: (f["predictions"].clear(), r["predictions"].clear()),
                 "a figure without the list": lambda q, r, f: f.pop("predictions"),
                 "a deposit without the list": lambda q, r, f: r.pop("predictions"),
                 "a null list": lambda q, r, f: f.update(predictions=None),
                 "a deposit without its source": lambda q, r, f: r.pop("source"),
                 "a figure without inputs": lambda q, r, f: f.pop("inputs"),
                 "an entry without a digest": lambda q, r, f: f["predictions"][0].pop("sha256"),
                 "no digest on either side": lambda q, r, f: (r["source"].update(sha256=None), f["inputs"]["g"].update(bytes_digest_sha256=None)),
                 "another readout": lambda q, r, f: f["inputs"]["g"].update(bytes_digest_sha256="3" * 64)}
        for name, change in cases.items():
            with self.subTest(name):
                files = self.files()
                change(*files)
                rc, text = self.check(*files)
                self.assertEqual(rc, 1, text)
                self.assertIn("DIFFERENT", text)
                self.assertNotIn("Traceback", text)


class Inline(Tmp):
    CMODEL = "nd-unfolding/pv-ladder/readouts/cmodel_5d.json"

    def undeclared(self, m: str) -> list:
        ok = set().union(*(d.get(m, set()) for d in DECLARED.values())) | set(P.UNDER_FD.get(m, ()))
        return sorted({(f, v) for f, v in inline_literals(m) if not (
            f in P.NOT_RUN.get(m, ()) or (m, f) in PATHS_METHODS or v in P.INLINE.get(f"{m}.{f}", ()) or v in ok
            or any(v in d.get(f"{m}.{f}", ()) for d in DECLARED.values())
            or FORMAT.fullmatch(v) or CODE.fullmatch(v) or FIELD.fullmatch(v))})

    def test_every_input_a_function_writes_is_set_or_declared(self):
        for m in P.MODULES:
            with self.subTest(m):
                self.assertEqual(self.undeclared(m), [])

    def test_the_scan_sees_a_new_one(self):
        saved = P.INLINE["prr_read.grade_matrices"]
        try:
            P.INLINE["prr_read.grade_matrices"] = tuple(x for x in saved if x != self.CMODEL)
            self.assertEqual(self.undeclared("prr_read"), [("grade_matrices", self.CMODEL)])
        finally:
            P.INLINE["prr_read.grade_matrices"] = saved

    def test_nothing_is_declared_that_no_function_holds(self):
        for why, d in DECLARED.items():
            for m, names in d.items():
                mod, _, fn = m.partition(".")
                self.assertEqual(names - {v for f, v in inline_literals(mod) if fn in ("", f)}, set(), f"{m}: {why}")

    def test_a_function_no_command_runs_stops(self):
        code = ("import importlib\nbad = []\n"
                "for m, fs in P.NOT_RUN.items():\n"
                "    M = importlib.import_module(m)\n"
                "    for f in fs:\n"
                "        try: getattr(M, f)(); bad.append(f)\n"
                "        except P.Stop as e: bad += [] if 'is not run under a profile' in str(e) else [f]\n"
                "print(bad)\n")
        self.assertEqual(self.inside(P.BASE, code).strip(), "[]")

    def repo(self, cmodel: str) -> Path:
        """grade_matrices' four inputs in a scratch repository, with C_model at ``cmodel``."""
        fd = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-cpl"
        for src, dst in ((self.CMODEL, cmodel), *((f"{fd}/{x}",) * 2 for x in (
                "data-product/fd_data_product_cpl.json", "block/cpl_block.npz", "readout/fd_f0b_readout.json"))):
            (self.tmp / "repo" / dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / src, self.tmp / "repo" / dst)
        return self.tmp / "repo"

    def renamed(self, new: str, but=()) -> dict:
        """A profile with C_model's file renamed everywhere the base names it, except the parts in ``but``."""
        q = carried()
        q.update({k: json.loads(json.dumps(BASE[k]).replace(self.CMODEL, new)) for k in P.PARTS if k not in but})
        if "inline" not in but:
            q["inline"]["prr_read.grade_matrices"] = {k.replace(new, self.CMODEL): v for k, v in
                                                      q["inline"]["prr_read.grade_matrices"].items()}
        return q

    def test_a_new_c_model_file_is_the_one_grade_matrices_opens(self):
        """The director's case (2026-12-22): the path is written in the function, not in a constant."""
        new = "nd-unfolding/pv-ladder/readouts/cmodel_new.json"
        repo = self.repo(new)
        code = f"import pathlib, prr_read as R\nprint(R.grade_matrices(pathlib.Path({str(repo)!r}))[2]['pass'])\n"
        self.assertEqual(self.inside(self.write(self.renamed(new)), code).strip(), "True")
        self.assertFalse((repo / self.CMODEL).exists())

    def test_a_c_model_path_changed_in_one_place_only_is_refused(self):
        for but in ("inline", "paths", "modules"):
            with self.subTest(but):
                self.refused(self.renamed("nd-unfolding/pv-ladder/readouts/cmodel_new.json", but=(but,)), self.CMODEL)

    def test_a_c_model_that_is_not_its_digest_stops_when_opened(self):
        q = carried()
        q["modules"] = swap(BASE["modules"], BASE["modules"]["fd_g_compare"]["PINS"]["cmodel_json"], ZERO)
        code = ("import pathlib, prr_read as R\n"
                "try: R.grade_matrices(P.REPO)\n"
                "except P.Stop as e: print(e)\n")
        self.assertIn("cmodel_5d.json is opened: it is not the bytes the profile names", self.inside(self.write(q), code))
        self.assertEqual(self.inside(P.BASE, code), "")

    def test_a_file_the_profile_replaces_cannot_be_opened(self):
        p = self.write(self.renamed("nd-unfolding/pv-ladder/readouts/cmodel_new.json"))
        for how in (f"open({str(REPO / self.CMODEL)!r})", f"os.open({str(REPO / self.CMODEL)!r}, os.O_RDONLY)",
                    f"json.loads(pathlib.Path({str(REPO / self.CMODEL)!r}).read_text())"):
            code = f"import os, json, pathlib\ntry: {how}; print('opened')\nexcept P.Stop as e: print(e)\n"
            with self.subTest(how):
                self.assertIn("the base's file, which this profile replaces", self.inside(p, code))
                self.assertEqual(self.inside(P.BASE, code).strip(), "opened")

    def test_a_literal_the_function_no_longer_holds_is_refused(self):
        with self.assertRaises(P.Stop) as e:
            P.recoded((lambda: "a/b").__code__, {"a/b": "x", "c/d": "y"}, "m.f")
        self.assertIn("m.f does not hold ['c/d']", str(e.exception))

    def test_a_dict_keyed_by_paths_can_name_new_ones(self):
        new = "nd-unfolding/pv-ladder/readouts/cmodel_new.json"
        out = self.inside(self.write(self.renamed(new)), "import prr_read as R\nprint(*R.INPUT_PINS)\n").split()
        self.assertIn(new, out)
        self.assertNotIn(self.CMODEL, out)


# ------------------------------------------------------------------------------------------------ steps left out

WHY = "135 MeV pseudo-data"
CLOSURE = {k: WHY for k in ("f0", "f0b", "f1", "figures", "vatlas", "prr", "rsn")}
FD5 = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024"
CTRUN = FD5 / "fd/receipts-ct/5b/addition/run/chain.json"
# A chain's own flow on this machine: a step that needs /pscratch files or NERSC's python gets the bytes v1's run wrote for
# it; every other step, and every control of the chain, runs.
REPLAY = """
import json, pathlib, shutil, types
import {mod} as M
import fd_cpl_addition as A
BA, REAL = pathlib.Path({ba!r}), ("fd_vf_addition", "fd_cpl_addition", "fd_deposit_candidate")
step, real = {{}}, M.subprocess.run
def source(q):
    rel = q.relative_to(BA)
    if M is not A:
        return pathlib.Path({v1run!r}) / rel
    T = pathlib.Path({fd!r})
    if rel.parts[0] == "with":
        return T / "fd/with-cpl" / pathlib.Path(*rel.parts[1:])
    return T / "fd" / pathlib.Path(*rel.parts[1:])
def run(cmd, **kw):
    if step["tool"] in REAL and step["name"] not in ("block",) * (M is A):
        return real(cmd, **kw)
    for q in step["outputs"]:
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(q), q)
        if step["tool"] == "fd_data_product":
            for x in source(q).parent.glob("*.csv"):
                shutil.copyfile(x, q.parent / x.name)
    return types.SimpleNamespace(returncode=0)
M.subprocess = types.SimpleNamespace(run=run, TimeoutExpired=TimeoutError)
orig = M.Chain.run
def noted(self, name, arm, tool, argv, outputs, *a, **k):
    step.update(name=name, tool=tool, outputs=outputs)
    return orig(self, name, arm, tool, argv, outputs, *a, **k)
M.Chain.run = noted
if M is not A:
    import fd_gencmp_e as E
    if {figures!r}:                                       # without figures the chain must not ask which matplotlib this is
        M.check_renderer = lambda c, D: c.check("C the renderer", True, None)
    E.load_chdefs = lambda pred: json.loads((M.DEPLOY / M.CHDEFS_SPEC).read_bytes())
rc = M.main(["chain", "--run-dir", str(BA), "--scratch", "/pscratch/sd/j/josephrb", *{extra!r}])
"""


RULED = ("e2", "e2sens", "gover")


class Omit(Tmp):
    def profile(self, omit: dict, name="o.json") -> Path:
        return self.write({**carried(), "omit": omit}, name)

    def test_only_known_steps_with_a_reason(self):
        for omit, text in (({"f9": WHY}, "'f9' is not one of"), ({**CLOSURE, "f1": " "}, "f1 needs a reason"),
                           ({"f0": WHY}, "left out together"), *(({k: v for k, v in CLOSURE.items() if k != x}, f"['{x}'] read F0b or F1")
                             for x in ("vatlas", "prr", "rsn")),
                           ({"cr": WHY}, "without cr, xk goes too"), ({"cr": WHY, "xk": WHY, "cr-verdict": WHY}, "no verdict to leave out"),
                           (["f0"], "omit is not {step: reason}")):
            with self.subTest(omit=omit):
                self.refused({**carried(), "omit": omit}, text)

    def test_a_changed_tool_is_refused(self):
        saved = O.EDITS["fd_vf_addition.run_e"]
        try:
            O.EDITS["fd_vf_addition.run_e"] = [("figures", "not in the function", "")]
            s = P.Setter(P.load(self.profile(CLOSURE)))
            sys.path.insert(0, str(ND))
            import fd_vf_addition as V
            with self.assertRaises(SystemExit) as e:
                O.apply("fd_vf_addition", V, s.prof["omit"])
            self.assertIn("0 times, not once", str(e.exception))
        finally:
            O.EDITS["fd_vf_addition.run_e"] = saved
            for m in P.MODULES:
                sys.modules.pop(m, None)

    def test_a_phase_2_run_makes_exactly_what_is_left_in(self):
        omit = {"prr": WHY, "rsn": WHY, "xk": WHY}
        for o, args, text in (({}, [], "would not make ['prr', 'rsn', 'xk']"),
                              (omit, ["--only", "cr", "eav"], "would not make ['e2'"),
                              (omit, ["--fetch-dir", str(self.tmp)], "would make ['prr', 'rsn', 'xk'], which it does"),
                              ({"prr": WHY}, ["--fetch-dir", str(self.tmp)], "would make ['prr']"),
                              ({**omit, "eav": WHY, "vatlas": WHY}, ["--only", "cr", "eav"], "would make ['eav']")):
            with self.subTest(o=o, args=args):
                r = self.drive(self.profile(o), "p2", "--", *args, "--out-dir", str(self.tmp / "p2"))
                self.assertNotEqual(r.returncode, 0)
                self.assertIn(text, r.stderr)
                self.assertFalse((self.tmp / "p2").exists())
        code = f"import fd_vf_p2 as M\nP.omitted.check_p2(M, ['--out-dir', 'x'], {omit!r})\nprint('ok')\n"
        self.assertEqual(self.inside(self.profile(omit), code).strip(), "ok")
        seven = ["cr", "e2", "e2sens", "gch", "gdefs", "gnat", "gover"]
        omit.update(eav=WHY, vatlas=WHY)
        code = f"import fd_vf_p2 as M\nP.omitted.check_p2(M, ['--only', *{seven!r}, '--out-dir', 'x'], {omit!r})\nprint('ok')\n"
        self.assertEqual(self.inside(self.profile(omit), code).strip(), "ok")
        four = [k for k in seven if k not in RULED]                 # v2's own phase 2, by the director's rulings
        omit.update({k: WHY for k in RULED})
        code = f"import fd_vf_p2 as M\nP.omitted.check_p2(M, ['--only', *{four!r}, '--out-dir', 'x'], {omit!r})\nprint('ok')\n"
        self.assertEqual(self.inside(self.profile(omit), code).strip(), "ok")

        omit["cr"] = WHY                                            # with v2_cr.py in cr's place
        for made, end in ((["gch", "gdefs", "gnat"], "ok"), (four, "would make ['cr']")):
            code = f"import fd_vf_p2 as M\ntry:\n    P.omitted.check_p2(M, ['--only', *{made!r}, '--out-dir', 'x'], {omit!r})\n    print('ok')\nexcept SystemExit as e:\n    print(e)\n"
            self.assertIn(end, self.inside(self.profile(omit), code).strip())

    def test_phase_2_does_not_run_on_v1s_records(self):
        """The director's fourth addition (2026-12-22): "$carry" must not put a 139 matrix into a 135 record."""
        omit = {k: WHY for k in ("eav", "vatlas", "prr", "rsn", "xk")}
        seven = ["--only", "cr", "e2", "e2sens", "gch", "gdefs", "gnat", "gover"]
        r = self.drive(self.profile(omit), "p2", "--", *seven, "--out-dir", str(self.tmp / "p2"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("phase 2 would put a new matrix into the base's own records: ['gover: GOVER', 'gover: OLD_DP_CPL'", r.stderr)
        self.assertFalse((self.tmp / "p2").exists())
        base = BASE["modules"]["fd_vf_p2"]

        def new(v):
            """A constant with every digest in it changed."""
            if isinstance(v, dict):
                return {k: new(x) for k, x in v.items()}
            if isinstance(v, list):
                return [new(x) for x in v]
            return ZERO[:len(v)] if isinstance(v, str) and P.HEX.fullmatch(v) else v
        self.assertEqual(sorted(O.RECORDS), seven[1:])
        for k, names in O.RECORDS.items():
            fresh = {c: new(v) for c, v in base.items()}
            self.assertEqual(O.old_records(fresh, base, P.digests), [])
            for c in names:
                with self.subTest(readout=k, constant=c):
                    self.assertIn(f"{k}: {c}", O.old_records({**fresh, c: base[c]}, base, P.digests))
                    self.assertNotIn(f"{k}: {c}", O.old_records({**fresh, c: base[c]}, base, P.digests, {k: WHY}))
        # the records of the three left-out readouts may stay v1's; one of another readout may not
        fresh = {c: new(v) for c, v in base.items()} | {c: base[c] for c in ("E2", "E2SENS", "GOVER")}
        self.assertEqual(O.old_records(fresh, base, P.digests, {k: WHY for k in RULED}), [])
        self.assertEqual(O.old_records({**fresh, "CR": base["CR"]}, base, P.digests, {k: WHY for k in RULED}), ["cr: CR"])
        self.assertEqual(O.old_records({**fresh, "CR": base["CR"]}, base, P.digests, {k: WHY for k in (*RULED, "cr")}), [])
        self.assertEqual(O.old_records(fresh, base, P.digests, {"e2": WHY, "gover": WHY}), ["e2sens: E2SENS", "e2sens: E2"])
        left = {**omit, **{k: WHY for k in RULED}}
        r = self.drive(self.profile(left), "p2", "--", "--only", "cr", "gch", "gdefs", "gnat", "--out-dir", str(self.tmp / "p2"))
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("the base's own records: ['cr: CR'", r.stderr)
        for k in RULED:
            self.assertNotIn(f"'{k}: ", r.stderr)

    def test_the_records_are_the_constants_each_readout_reads(self):
        tree = {n.name: n for n in ast.parse(source("fd_vf_p2").read_text()).body if isinstance(n, ast.FunctionDef)}
        reads = lambda f: {x.id for x in ast.walk(tree[f]) if isinstance(x, ast.Name)}  # noqa: E731
        made = {"e2": reads("p2_e2"), "e2sens": reads("p2_e2sens"), **{k: reads("p2_overlap") for k in ("gover", "cr")},
                **{k: reads("gencmp_matrices") | reads("p2_compare") for k in ("gch", "gnat")},
                "gdefs": reads("gencmp_matrices") | reads("p2_compare") | reads("gdefs_extra")}
        base = BASE["modules"]["fd_vf_p2"]
        for k, names in made.items():
            self.assertEqual({c for c in names if c in base and P.digests(base[c])} | {k.upper(), "VF_DP"}, set(O.RECORDS[k]), k)

    def test_cr_without_its_verdict(self):
        code = ("import json, fd_vf_p2 as M\nvf, _ = M.pinned_json(M.VF_DP)\nprint(json.dumps(M.P2['cr'](vf)))\n")
        got = json.loads(self.inside(self.profile({"cr-verdict": WHY}), code).splitlines()[-1])
        old = json.loads((FDV / "with-vf/p2/cr.vf.json").read_text())
        left = got["vf_patch"].pop("left_out")
        old["vf_patch"].pop("vf_data_product_sha256")
        self.assertEqual([left["what"], left["reason"], len(left["null"])], ["cr-verdict", WHY, 9])
        for at in left["null"]:
            d, o = got, old
            *path, last = at.strip("/").split("/")
            for k in path:
                d, o = d[k], o[k]
            self.assertIsNone(d[last])
            self.assertIsInstance(o[last], str)
            d[last] = o[last]
        self.assertEqual(got, old)

    def replay(self, mod: str, omit: dict) -> list:
        ba = self.tmp / f"{mod}-{len(omit)}"
        ba.mkdir()
        extra = ["--run-e", str(FD5 / "fd/gencmp-e/rerun1")] if mod == "fd_vf_addition" else []
        out = self.inside(self.profile(omit), REPLAY.format(mod=mod, ba=str(ba), v1run=str(V1RUN / "run"), fd=str(FD5), extra=extra,
                                                                    figures="figures" not in omit)
                          + "print('rc', rc)\n")
        self.assertEqual(out.strip().splitlines()[-1], "rc 0", out[-3000:])
        made = "fd_f0|fd_f1" + "|fd_g_fig" * ("figures" in omit)
        self.assertEqual([p for p in ba.rglob("*") if omit and re.search(made, p.name)], [])
        return json.loads((ba / "chain.json").read_text())["steps"]

    def test_a_chain_without_the_closure_grades_is_v1s_less_those_steps(self):
        for mod, receipt in (("fd_vf_addition", V1RUN / "run/chain.json"), ("fd_cpl_addition", CTRUN)):
            v1 = json.loads(receipt.read_text())["steps"]

            def named(steps):
                """Each step or control as its name, its arm and its tool; the renderer's control without its detail."""
                return [(s["step"].split(": python")[0], s.get("arm"), s.get("tool")) for s in steps]
            whole, less = named(self.replay(mod, {})), named(self.replay(mod, CLOSURE))
            with self.subTest(mod):
                self.assertEqual([x for x in whole if x[1]], [x for x in named(v1) if x[1]])
                self.assertEqual(len(whole), len(v1))
                gone = re.compile(r"(R|C|S) .*\b(f0|f0b|f1|F0|figure)\b")
                files = re.compile(r"R (docs/\S+: the committed file|[a-z0-9_]+: the committed readout) is the pinned bytes")
                want = [x for x in whole if x[0] not in ("f0", "f0b", "f1", "figures", "figures_check", "C the renderer")
                        and (x[1] or files.match(x[0]) or not gone.match(x[0]))]
                self.assertEqual(less, want)

    def test_the_figures_folder_is_not_looked_for_when_they_are_left_out(self):
        for omit in (CLOSURE, {k: v for k, v in CLOSURE.items() if k != "figures"}):
            prof = json.loads(self.profile(omit).read_text())
            prof["modules"]["fd_cpl_addition"]["FD"] = "docs/not/made"
            prof["split"] = {FD5.relative_to(REPO).as_posix(): "for this test"}
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(P.check_files(P.load(self.write(prof))), 1)
            self.assertEqual("docs/not/made/fd/figures" in out.getvalue(), "figures" not in omit)
            self.assertIn("docs/not/made/fd/deposit-candidate", out.getvalue())

    def test_the_figures_stay_without_f0b(self):
        """With f0b left out and the figures not: v1's steps and controls less F0's, F0b's and F1's, and each figure step is
        given f0b's reason, S1's product and its own arm's block in F0b's place."""
        import fd_g_figures as FG
        import fd_g_figures_check as FC
        omit = {k: v for k, v in CLOSURE.items() if k != "figures"}
        for mod, receipt in (("fd_vf_addition", V1RUN / "run/chain.json"), ("fd_cpl_addition", CTRUN)):
            v1, steps = json.loads(receipt.read_text())["steps"], self.replay(mod, omit)
            gone = re.compile(r"(R|C|S) .*\b(f0|f0b|f1|F0)\b(?! readout)")
            files = re.compile(r"R (docs/\S+: the committed file|[a-z0-9_]+: the committed readout) is the pinned bytes")
            want = [(s["step"].split(": python")[0], s.get("arm")) for s in v1 if s["step"] not in ("f0", "f0b", "f1")
                    and (s.get("arm") or files.match(s["step"]) or not gone.match(s["step"]))]
            with self.subTest(mod):
                self.assertEqual([(s["step"].split(": python")[0], s.get("arm")) for s in steps], want)
                figs = [s for s in steps if s["step"] in ("figures", "figures_check")]
                self.assertEqual(len(figs), len([s for s in v1 if s["step"] in ("figures", "figures_check")]))
                blocks = {s["arm"]: s["argv"][s["argv"].index("--extra-block") + 1] for s in steps if s["step"] == "g_diag"}
                for s in figs:
                    if s["step"] == "figures":
                        a = FG.build_args(s["argv"])
                        self.assertNotIn("f0b_readout", s["pins"] or {})
                        if s["pins"]:
                            self.assertEqual(set(s["pins"]), set(FG.INPUTS) - {"f0b_readout"})
                    self.assertNotIn("--f0b-readout", s["argv"])
                    at = {k: s["argv"][s["argv"].index(k) + 1] for k in ("--without-f0b", "--s1-npz", "--extra-block-npz")}
                    self.assertEqual(at["--without-f0b"], WHY)
                    self.assertTrue(at["--s1-npz"].endswith("/s1_assembly.npz"), at)
                    self.assertEqual(at["--extra-block-npz"], blocks[s["arm"]])
        self.assertEqual(FC.INPUTS, FG.INPUTS)


# ------------------------------------------------------------------------------------------------ files not made yet

G_OLD, G_NEW = FD5 / "fd/readout/fd_g_readout.json", FD5 / "fd/with-cpl/readout/fd_g_readout.json"
UNMADE = "deadbeef" * 8


def moved(x, old: str, new: str):
    """``x`` with the path ``old`` written as ``new``, alone or after $D/."""
    if isinstance(x, dict):
        return {k: moved(v, old, new) for k, v in x.items()}
    if isinstance(x, list):
        return [moved(v, old, new) for v in x]
    return new if x == old else "$D/" + new if x == "$D/" + old else x


class Later(Tmp):
    """A profile whose Stage G readout without C_PL5D is in another place and its digest is not known yet. The committed readout
    with C_PL5D plays the new file."""

    def parts(self) -> dict:
        old, new = (q.relative_to(REPO).as_posix() for q in (G_OLD, G_NEW))
        return moved({k: BASE[k] for k in P.PARTS}, old, new)

    def later(self) -> dict:
        h, out = sha(G_OLD.read_bytes()), self.parts()
        self.n = sum(x == h for _, x in P.leaves(out))
        self.assertGreater(self.n, 5)
        return {**carried(), "split": {}, **json.loads(json.dumps(out).replace(f'"{h}"', '"$later"'))}

    def test_it_is_a_digest_no_file_has_and_opening_the_file_stops(self):
        q = self.write(self.later())
        prof = P.load(q)
        self.assertEqual(len(prof["_later"]), self.n)
        out = self.inside(q, "import fd_data_product as F, fd_cpl_addition as A\nprint(F.PINS['g_readout'], A.COMMITTED['g'][1])\n"
                             f"try:\n    open({str(G_NEW)!r})\nexcept SystemExit as e:\n    print('stopped', 'is opened' in str(e))\n")
        self.assertEqual(out.split(), [UNMADE, UNMADE, "stopped", "True"])
        self.assertFalse(any(UNMADE[:8] in json.dumps(x) for x in BASE.values()))

    def test_only_a_digest_can_be_later(self):
        for part, key in (("paths", "s1_npz"), ("flags", "--f1-root")):
            prof = carried()
            prof[part][key] = "$later"
            self.refused(prof, "'$later'")
        prof = carried()                                    # v1 gives this file no digest
        prof["modules"]["fd_vf_p2"]["XK_V0"] = json.loads(json.dumps(BASE["modules"]["fd_vf_p2"]["XK_V0"]))
        self.assertIsNone(prof["modules"]["fd_vf_p2"]["XK_V0"]["$tuple"][1])
        prof["modules"]["fd_vf_p2"]["XK_V0"]["$tuple"][1] = "$later"
        self.refused(prof, "'$later'")

    def test_fill_takes_it_from_the_file_in_the_new_place(self):
        q = self.write(self.later())
        r = subprocess.run([*PY, str(ND / "fd_chain_profile.py"), "fill", "--profile", str(q)], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        got, want = json.loads(r.stdout), swap(self.parts(), sha(G_OLD.read_bytes()), sha(G_NEW.read_bytes()))
        self.assertEqual({k: got[k] for k in P.PARTS}, want)
        self.assertEqual({k: v for k, v in got.items() if k not in P.PARTS}, {k: v for k, v in json.loads(q.read_text()).items()
                                                                          if k not in P.PARTS})
        self.assertEqual(P.load(self.write(got, "filled.json"))["_later"], [])

    def test_fill_reaches_every_file_under_the_chains_folder(self):
        """Every digest of a file under v1's FD, taken back from the same files named by another spelling of the folder."""
        part, fd = {k: BASE[k] for k in P.PARTS}, FD5.relative_to(REPO).as_posix()
        made = {sha(Path(q).read_bytes()) for q in P.named(BASE) if q.startswith(f"{FD5}/") and Path(q).is_file()}
        text, n = json.dumps(part).replace(fd, f"{fd}/../{FD5.name}"), 0
        want = text
        for h in sorted({x for _, x in P.leaves(part) if isinstance(x, str) and P.HEX.fullmatch(x) and any(m.startswith(x) for m in made)}):
            n += text.count(f'"{h}"')
            text = text.replace(f'"{h}"', '"$later"')
            want = want.replace(f'"{h}"', json.dumps(next(m for m in made if m.startswith(h))[::-1][:len(h)]))
        self.assertGreater(n, 100)
        q = self.write({**carried(), **json.loads(text)})
        new, left = P.fill_later(q)                         # v1's own bytes are no new file
        self.assertEqual((new, len(left)), (json.loads(q.read_text()), n))
        self.assertTrue(all("has the base's bytes" in x for x in left), left[:3])
        with mock.patch.object(P, "committed", lambda p: (sha(Path(p).read_bytes())[::-1], "")):    # as if each file were new
            new, left = P.fill_later(q)
        self.assertEqual(left, [])
        self.assertEqual({k: new[k] for k in P.PARTS}, json.loads(want))

    def test_fill_leaves_what_has_no_file_or_still_the_bases(self):
        h = sha(G_OLD.read_bytes())
        gone = moved(self.parts(), G_NEW.relative_to(REPO).as_posix(), "docs/not/made/yet.json")
        for part, why in ((gone, "yet.json is not committed"), ({k: BASE[k] for k in P.PARTS}, "is still the base's file")):
            prof = {**carried(), **json.loads(json.dumps(part).replace(f'"{h}"', '"$later"'))}
            new, left = P.fill_later(self.write(prof))
            self.assertEqual(new, prof)
            self.assertEqual(len(left), sum(x == "$later" for _, x in P.leaves(prof)))
            self.assertTrue(all(x.endswith(why) for x in left), left[:3])

    def split(self, other: str) -> tuple[dict, list]:
        """The V_F module's Stage G readout is ``other`` now, everyone else's is G_NEW: the filled profile and what is left."""
        old = G_OLD.relative_to(REPO).as_posix()
        prof = self.later()
        vf = moved(BASE["modules"]["fd_vf_addition"], old, other)
        prof["modules"]["fd_vf_addition"] = json.loads(json.dumps(vf).replace(f'"{sha(G_OLD.read_bytes())}"', '"$later"'))
        prof["split"] = {old: "for this test"}
        return P.fill_later(self.write(prof))

    def test_when_one_file_became_two_a_digest_is_its_neighbours_or_none(self):
        audit = FD5 / "fd/readout/fd_ct_5b_audit.json"
        for other, said in ((audit.relative_to(REPO).as_posix(), "several different ones"), ("docs/not/made/yet.json", "is not committed")):
            new, left = self.split(other)
            with self.subTest(other):
                pair = new["modules"]["fd_vf_addition"]["OLD_S"]["nopl"]["g"]["$tuple"]
                self.assertEqual(pair, [other, sha(audit.read_bytes()) if said.startswith("several") else "$later"])
                self.assertEqual(new["modules"]["fd_cpl_addition"]["COMMITTED"]["g"]["$tuple"][1], sha(G_NEW.read_bytes()))
                self.assertTrue(any(x.startswith("modules/fd_data_product/PINS/g_readout: ") and said in x for x in left), left)
                self.assertEqual(len(left), sum(x == "$later" for _, x in P.leaves(new)))

    def test_fill_takes_only_a_committed_file(self):
        """A repository of its own, so that a file can be uncommitted, or changed since."""
        repo = self.tmp / "repo"
        (repo / "docs").mkdir(parents=True)
        git = ["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", "-c", "user.name=t", "-c", "user.email=t@t.invalid"]
        subprocess.run([*git, "init", "-q"], check=True)
        for n in ("same", "edited", "gone"):
            (repo / "docs" / n).write_text(n)
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-qm", "t"], check=True)
        (repo / "docs/edited").write_text("another")
        (repo / "docs/gone").unlink()
        (repo / "docs/new").write_text("new")
        subprocess.run([*git, "add", "docs/new"], check=True)               # staged is not committed
        with mock.patch.object(P, "REPO", repo):
            self.assertEqual(P.committed(f"{repo}/docs/../docs/same"), (sha(b"same"), ""))
            for n, why in (("docs/edited", "is not the committed file"), ("docs/gone", "is not the committed file"), ("docs/new", "is not committed"),
                           ("../p.json", "is not in the repository")):
                self.assertEqual(P.committed(f"{repo}/{n}"), (None, f"{os.path.normpath(repo / n)} {why}"))

    def test_a_run_that_writes_the_stand_in_fails(self):
        for text, rc in (("x", 0), (UNMADE[:16], 1)):
            out = self.tmp / f"o{rc}"
            (self.tmp / "fakechain.py").write_text(f"import pathlib\ndef main(argv):\n    q = pathlib.Path({str(out)!r})\n    q.mkdir()\n"
                                                   f"    (q / 'a.json').write_text({text!r})\n    return 0\n")
            q = self.write(self.later())
            code = (f"import sys\nsys.path[:0] = [{str(ND)!r}, {str(self.tmp)!r}]\nimport fd_chain_profile as P\n"
                    f"P.COMMANDS['vf-block'] = ('fakechain', [])\nsys.exit(P.main(['run', '--profile', {str(q)!r}, '--profile-sha256', "
                    f"{sha(q.read_bytes())!r}, 'vf-block', '--', '--out-dir', {str(out)!r}]))\n")
            r = subprocess.run([*PY, "-c", code], capture_output=True, text=True, cwd=self.tmp)
            self.assertEqual(r.returncode, rc, r.stderr[-1500:])
            self.assertEqual("a.json holds the stand-in" in r.stderr, bool(rc))
            rec = json.loads((out / "PROFILE.json").read_text())
            self.assertEqual((rec["rc"], len(rec["later"])), (rc, self.n))


# The first run on this machine: a step that needs /pscratch files or NERSC's python gets the bytes v1's run wrote for it, so
# each step's pins must be v1's; the deposit's two steps and every control run.
FIRST = """
import json, os, pathlib, shutil, types
import fd_vf_addition as V, fd_gencmp_e as E, fd_cpl_addition as A
import fd_chain_first as M
BA, FD, CMD = pathlib.Path({ba!r}), pathlib.Path({fd!r}), {cmd!r}
step, real = {{}}, V.subprocess.run
def source(q):
    rel = q.relative_to(BA).parts
    if CMD == "without":
        return FD.joinpath("fd", *rel[1:])
    return FD.joinpath("fd/gencmp-e/rerun1/chain/chdefs", rel[0], *("figures-a2" if x == "figures" else x for x in rel[1:]))
def run(cmd, **kw):
    if step["tool"] == "fd_deposit_candidate":
        return real(cmd, **kw)
    for q in step["outputs"]:
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source(q), q)
    {edit}
    return types.SimpleNamespace(returncode=0)
V.subprocess = types.SimpleNamespace(run=run, TimeoutExpired=TimeoutError)
orig = V.Chain.run
def noted(self, name, arm, tool, argv, outputs, *a, **k):
    step.update(name=name, tool=tool, outputs=outputs)
    return orig(self, name, arm, tool, argv, outputs, *a, **k)
V.Chain.run = noted
E.load_chdefs = lambda pred: json.loads((V.DEPLOY / V.CHDEFS_SPEC).read_bytes())
print("rc", M.main([CMD, "--run-dir", str(BA), *{extra!r}], prof["omit"]))
"""


def tail(argv: list) -> list:
    """An argument list with each path as its last two parts, so that two runs' directories compare."""
    return ["/".join(x.split("/")[-2:]) .removeprefix("old-") if "/" in x and " " not in x else x for x in argv]


class First(Tmp):
    KEEP = {k: v for k, v in CLOSURE.items() if k != "figures"}
    READ = ["g", "g_diag", "g_followup", "g_sens2", "flux_boot"]

    def first(self, cmd: str, omit=None, edit="pass", rc=0, used=False, run_e=None,
              base=None) -> tuple[Path, list, str]:
        ba = self.tmp / f"{cmd}-{len(list(self.tmp.iterdir()))}"
        if used:
            ba.mkdir()
            (ba / "x").write_text("")
        prof = self.write({**carried(), **(base or {}), "omit": self.KEEP if omit is None else omit}, f"{ba.name}.json")
        extra = ["--scratch", "/pscratch/sd/j/josephrb"] if cmd == "without" else ["--run-e", str(run_e or FD5 / "fd/gencmp-e/rerun1")]
        head = (f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport fd_chain_profile as P\n"
                f"prof = P.load({str(prof)!r})\nP.install(prof)\n")
        r = subprocess.run([*PY, "-c", head + FIRST.format(ba=str(ba), fd=str(FD5), cmd=cmd, extra=extra, edit=edit)],
                           capture_output=True, text=True, cwd=self.tmp)
        if rc is None:                                      # the driver itself stopped the run
            self.assertNotEqual(r.returncode, 0)
        else:
            self.assertEqual(r.stdout.strip().splitlines()[-1:], [f"rc {rc}"], r.stdout[-1500:] + r.stderr[-1500:])
        steps = json.loads((ba / "chain.json").read_text())["steps"] if (ba / "chain.json").exists() else []
        return ba, steps, r.stderr

    def same(self, mine: dict, v1: dict):
        """The step's argument list is v1's, but for F0b's readout and the option in its place."""
        a, b = tail(mine["argv"]), tail(v1["argv"])
        for x, flags in ((b, ("--f0b-readout",)), (a, ("--without-f0b", "--s1-npz", "--extra-block-npz"))):
            for f in flags if mine["step"].startswith("figures") else ():
                i = x.index(f)
                del x[i:i + 2]
        self.assertEqual(a, b, mine["step"])

    def test_without_is_v1s_steps_each_on_the_file_before(self):
        ba, steps, _ = self.first("without")
        runs = [s for s in steps if not s.get("check")]
        self.assertEqual([s["step"] for s in runs], [*self.READ, "data_product", "deposit_build", "deposit_check", "figures",
                                                     "figures_check"])
        v1 = {s["step"]: s for s in json.loads(CTRUN.read_text())["steps"] if s.get("arm") == "without"}
        pins = {k: BASE["modules"][m]["PINS"] for k, m in (("g", "fd_g_compare"), ("g_diag", "fd_g_diag"), ("g_followup", "fd_g_followup"),
                ("flux_boot", "fd_flux_boot"), ("data_product", "fd_data_product"), ("deposit_build", "fd_deposit_candidate"),
                ("deposit_check", "fd_deposit_candidate"), ("figures", "fd_g_figures"))}
        pins["g_sens2"] = BASE["modules"]["fd_g_followup"]["SENS2_PINS"]
        for s in runs:
            if s["step"] in v1:
                self.same(s, v1[s["step"]])
            if s["step"] in pins:
                self.assertEqual(s["pins"], {k: v for k, v in pins[s["step"]].items() if (s["step"], k) != ("figures", "f0b_readout")})
        for n in ("cells.csv", "covariance.csv", "correlation.csv"):
            self.assertEqual((ba / "without/deposit-candidate" / n).read_bytes(), (FD5 / "fd/deposit-candidate" / n).read_bytes())
        self.assertEqual(len([s for s in steps if s.get("check")]), 7)
        self.assertEqual((ba / "without/figures.sha256").read_text(), "".join(
            f"{sha(q.read_bytes())}  {q.name}\n" for q in sorted((FD5 / "fd/figures").iterdir())))

    def test_ch_is_the_v_f_chains_old_arms_each_on_the_file_before(self):
        _, steps, _ = self.first("ch")
        runs = [s for s in steps if not s.get("check")]
        self.assertEqual([(s["arm"], s["step"]) for s in runs], [*(("with", k) for k in (*self.READ, "figures", "figures_check")),
                                                                 *(("nopl", k) for k in self.READ)])
        v1 = {(s["arm"][6:], s["step"]): s for s in json.loads((V1RUN / "run/chain.json").read_text())["steps"]
              if (s.get("arm") or "").startswith("E-old-")}
        for s in runs:
            old = v1[s["arm"], s["step"]]
            self.same(s, old)
            self.assertEqual(s["pins"], {k: v for k, v in old["pins"].items() if k != "f0b_readout"}, s["step"])
            self.assertEqual(s["predictions"] is None, old["predictions"] is None)
        self.assertEqual(len([s for s in steps if s.get("check")]), 15)

    def test_the_figures_go_when_the_profile_leaves_them_out(self):
        for cmd in ("without", "ch"):
            ba, steps, _ = self.first(cmd, omit=CLOSURE)
            self.assertFalse([s for s in steps if s["step"].startswith("figures")] or list(ba.rglob("*fig*")))

    def test_figures_that_would_need_f0b_are_refused(self):
        for omit in ({}, {"figures": WHY}):                 # F0b and F1 kept: the chain needs them and this run doesn't make them
            self.assertIn("this run doesn't make them", self.first("without", omit=omit, rc=1)[2])

    def test_a_used_directory_is_refused(self):
        ba, _, err = self.first("without", rc=1, used=True)
        self.assertIn("no overwrite", err)
        self.assertEqual([q.name for q in ba.iterdir()], ["x"])
        prof = self.write({**carried(), "omit": self.KEEP}, "used.json")
        for used in (ba, ba / "x"):                         # by the driver too, which leaves no record of its own there
            r = self.drive(prof, "first-without", "--", "--run-dir", str(used), "--scratch", str(self.tmp / "none"))
            self.assertEqual(r.returncode, 1)
            self.assertIn("is already used: nothing is written there", r.stderr)
        self.assertEqual([q.name for q in ba.iterdir()], ["x"])

    def test_a_readout_on_another_file_or_with_other_error_bars_stops(self):
        """Each later readout first gets the digest of the file the run really wrote before it, so one change stops one control."""
        change = ("if step['name'] in V.E_STEPS:\n        q = step['outputs'][0]; j = json.loads(q.read_text())\n"
                  "        for f, u in A.UPSTREAM.get(step['name'], {{}}).items():\n"
                  "            j['inputs_sha256'][f] = A.sha256(q.parent / pathlib.Path(A.COMMITTED[u][0]).name)\n"
                  "        if step['name'] == {step!r}: {what}\n"
                  "        q.write_text(json.dumps(j))")
        for cmd in ("without", "ch"):
            for step, what, text in (("g_sens2", "j['inputs_sha256']['g_followup_readout'] = '0' * 64", "each upstream readout's as written"),
                                     ("g", "j['extra_block']['sha256'] = '0' * 64", "it names its block's sha256"),
                                     ("g", "j['predictions'][1]['sigma_total_over_f'][3] *= 1 + 1e-9", "is sqrt(diag(C_rep))/f")):
                with self.subTest(cmd=cmd, step=step, what=what):
                    self.assertIn(text, self.first(cmd, edit=change.format(step=step, what=what), rc=1)[2])

    def test_each_step_is_pinned_to_the_file_the_run_wrote(self):
        """Stage G's readout differs from v1's in a field nothing reads, so v1's digests no longer fit."""
        edit = ("if step['name'] in V.E_STEPS:\n        q = step['outputs'][0]; j = json.loads(q.read_text()); j['argv'] = [str(q)]\n"
                "        for f, u in A.UPSTREAM.get(step['name'], {}).items():\n"
                "            j['inputs_sha256'][f] = A.sha256(q.parent / pathlib.Path(A.COMMITTED[u][0]).name)\n"
                "        q.write_text(json.dumps(j))")
        for cmd in ("without", "ch"):
            steps = [s for s in self.first(cmd, edit=edit)[1] if not s.get("check")]
            for arm in {s["arm"] for s in steps}:
                wrote = {s["step"]: list(s["outputs"].values())[0] for s in steps if s["arm"] == arm and s["outputs"]}
                n = 0
                for s in (s for s in steps if s["arm"] == arm):
                    for k, v in s["pins"].items():
                        if k == "data_product" or k.endswith("_readout"):
                            n += 1
                            self.assertEqual(v, wrote[k.removesuffix("_readout")], (cmd, arm, s["step"], k))
                self.assertEqual(n, {"without": 15, "with": 10, "nopl": 6}[arm])

    def test_ch_stops_on_other_predictions_or_another_product(self):
        run_e = self.tmp / "run-e"
        shutil.copytree(FD5 / "fd/gencmp-e/rerun1/pred", run_e / "pred")
        with open(run_e / "pred/SHA256SUMS", "a") as fh:
            fh.write("\n")
        self.assertIn("the predictions' manifest is the profile's", self.first("ch", run_e=run_e, rc=1)[2])
        product = (FD5 / "fd/with-cpl/data-product/fd_data_product_cpl.json").read_bytes()
        err = self.first("ch", base=swap({k: BASE[k] for k in P.PARTS}, sha(product), "1" * 64), rc=None)[2]
        self.assertIn("fd_data_product_cpl.json is opened: it is not the bytes the profile names", err)

    def test_the_driver_starts_it_with_what_the_profile_leaves_out(self):
        """No input is here, so the run stops at Stage G, past the check that reads ``omit``; its record is still written."""
        prof, out = self.write({**carried(), "omit": self.KEEP}), self.tmp / "run"
        r = self.drive(prof, "first-without", "--", "--run-dir", str(out), "--scratch", str(self.tmp / "none"))
        self.assertEqual(r.returncode, 1, r.stderr[-1500:])
        self.assertIn("without g exited 1", r.stderr)
        rec = json.loads((out / "PROFILE.json").read_text())
        self.assertEqual((rec["command"], rec["rc"], rec["later"], rec["omit"]), ("first-without", 1, [], self.KEEP))

    def test_it_asks_only_for_the_machine_it_runs_on(self):
        prof = carried()
        for c in ("first-ch", "cpl-block"):
            del prof["machine"][c]["upstream_made_on"]
            P.check_machine(P.load(self.write(prof)), c)
        del prof["machine"]["cpl-chain"]["upstream_made_on"]
        with self.assertRaises(P.Stop):
            P.check_machine(P.load(self.write(prof)), "cpl-chain")
        self.assertEqual({c: sorted(v) for c, v in P.template("x")["machine"].items() if len(v) == 1},
                         {c: ["runs_on"] for c in ("cpl-block", "first-without", "first-ch")})

    def test_the_run_period_block_alone(self):
        """No audit is here: the tool's own first control stops. test_v2_result.py has a run that passes."""
        audit, out = self.tmp / "audit.json", self.tmp / "block"
        audit.write_text("{}")
        argv = [x for k in ("audit-json", "periods-json", "s1-npz", "cresp-npz") for x in (f"--{k}", str(audit))]
        r = self.drive(self.write(carried()), "cpl-block", "--", *argv, "--out-dir", str(out))
        self.assertEqual(r.returncode, 1, r.stderr[-1500:])
        self.assertIn(BASE["modules"]["fd_cpl_addition"]["PINS"]["audit"][:8], r.stdout + r.stderr)
        for more in ([], ["--out-dir", str(out), "--out-dir", str(out)], ["--out-dir", str(out), "--out-d", str(self.tmp)], ["--out-dir", str(out), f"--o={self.tmp}"]):
            r = self.drive(self.write(carried()), "cpl-block", "--", *argv, *more)
            self.assertIn("give the output directory once", r.stderr)
        self.assertEqual(P.out_dir("vf-chain", ["--run-e", "a", "--run-dir", "b"]), Path("b"))
        self.assertIsNone(P.out_dir("vf-chain", ["--run-dir", "b", "--run-d", "c"]))


# ------------------------------------------------------------------------------------------------ v1 through the driver

class V1(Tmp):
    P2_SAME = ("vatlas", "gover", "cr")                    # equal to v1's records on every machine tried
    P2_ALL = ("eav", "e2", "e2sens", "gch", "gdefs", "gnat", *P2_SAME)

    def test_the_block_is_v1s_byte_for_byte(self):
        less = {**carried(), "omit": CLOSURE}
        for prof, omit in ((P.BASE, {}), (self.write(carried()), {}), (self.write(less, "less.json"), CLOSURE)):
            out = self.tmp / f"b-{prof.stem}"
            r = self.drive(prof, "vf-block", "--", "--repo", str(REPO), "--out-dir", str(out))
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            for n in ("vf_block.npz", "vf_block.json"):
                self.assertEqual((out / n).read_bytes(), (FDV / "with-vf/block" / n).read_bytes(), n)
            rec = json.loads((out / "PROFILE.json").read_text())
            self.assertEqual([rec["profile_sha256"], rec["rc"], rec["omit"]], [sha(prof.read_bytes()), 0, omit])
            self.assertEqual(r.stdout.count("[profile] left out: "), len(omit))
            self.assertEqual([rec["driver_sha256"], rec["omit_sha256"], rec["base_sha256"]],
                             [sha((ND / "fd_chain_profile.py").read_bytes()), sha((ND / "fd_chain_omit.py").read_bytes()),
                              sha(P.BASE.read_bytes())])

    def test_phase_2_is_the_unchanged_tools_byte_for_byte_or_the_same_stop(self):
        """v1 ran phase 2 on an arm64 Mac, so on another machine the tool itself differs from v1's records in late
        digits, or stops on its own control. The driver must do on each machine exactly what the tool does there."""
        for name in self.P2_ALL:
            a, b = self.tmp / f"a-{name}", self.tmp / f"b-{name}"
            t = subprocess.run([sys.executable, "-B", str(ND / "fd_vf_p2.py"), "p2", "--only", name, "--out-dir", str(a)],
                               capture_output=True, text=True, cwd=self.tmp)
            d = self.drive(P.BASE, "p2", "--", "--only", name, "--out-dir", str(b))
            with self.subTest(name):
                self.assertEqual((t.returncode, t.stderr.strip().splitlines()[-1:]),
                                 (d.returncode, d.stderr.strip().splitlines()[-1:]))
                got = {q.name: q.read_bytes() for q in b.glob("*") if q.name != "PROFILE.json"} if b.exists() else {}
                self.assertEqual({q.name: q.read_bytes() for q in a.glob("*")} if a.exists() else {}, got)
                self.assertEqual(bool(got), t.returncode == 0)
                if name in self.P2_SAME:
                    self.assertEqual(got[f"{name}.vf.json"], (FDV / f"with-vf/p2/{name}.vf.json").read_bytes())


# ------------------------------------------------------------------------------------------------ the comparison

OLDDIR, NEWDIR = "/pscratch/sd/j/josephrb/vf-20261125-p1", "/pscratch/sd/j/josephrb/v1-replay"


def relocated(old: dict) -> dict:
    """The old run as it would be written in NEWDIR: its paths, then every digest of a file those changed, repeated."""
    names = {n: b.replace(OLDDIR.encode(), NEWDIR.encode()) if Path(n).suffix in C.TEXT else b for n, b in old.items()}
    start = {n: sha(b) for n, b in old.items()}
    for _ in range(40):
        now = {n: sha(b) for n, b in names.items() if n != "chain.json"}
        moved = {start[n]: now[n] for n in now if start[n] != now[n]}
        if not moved:
            return names
        start.update(now)
        names = {n: C.SHA.sub(lambda m: moved.get(m.group().decode(), m.group().decode()).encode(), b)
                 if Path(n).suffix in C.TEXT else b for n, b in names.items()}
    raise AssertionError("the digests do not settle")


class Compare(Tmp):
    @classmethod
    def setUpClass(cls):
        cls.old = C.listed(V1RUN / "run", V1RUN / "receipts/run.sha256")
        cls.new = relocated(cls.old)

    def report(self, new: dict, times=("chain.json",)):
        return C.compare(self.old, new, C.dirs([f"{OLDDIR}={NEWDIR}"], new), list(times))

    def test_v1s_run_in_another_directory_is_equal(self):
        r = self.report(self.new)
        self.assertEqual([r["different"], r["missing"], r["extra"], len(r["equal"])], [{}, [], [], 214])
        moved = [n for n, v in r["equal"].items() if v != "bytes"]
        self.assertGreater(len(moved), 30)
        self.assertEqual(sorted(r["replacements"]), sorted(moved))

    def test_one_changed_number_fails_with_every_record_that_quotes_the_file(self):
        """The director's mutant (2026-12-22): a changed number must stay a difference."""
        name = "E/vf-with/readout/fd_g_readout.json"
        q = json.loads(self.new[name])
        q["predictions"][0]["total"]["chi2"] *= 1 + 1e-13
        self.assertNotEqual(q, json.loads(self.new[name]))
        new = dict(self.new)
        new[name] = (json.dumps(q, indent=1) + "\n").encode()
        r = self.report(new)
        self.assertIn(name, r["different"])
        self.assertIn("chi2", r["different"][name]["old"])
        # its digest rewritten wherever the changed run would have written it: those records differ too
        a, b = sha(self.new[name]).encode(), sha(new[name]).encode()
        quoting = {n for n, x in new.items() if a in x and n != name}
        self.assertTrue(quoting)
        r = self.report({n: x.replace(a, b) for n, x in new.items()})
        self.assertLessEqual({name} | quoting, set(r["different"]))

    def test_a_changed_number_fails_in_every_text_file(self):
        for name in ("table/fd_vf_table.md", "S/vf-with/readout/fd_f0b_readout.json", "chain.json"):
            m = max(re.finditer(rb"\d\.\d{2,}", self.new[name]), key=lambda x: len(x.group()))
            digit = b"1" if m.group()[-1:] != b"1" else b"2"
            new = {**self.new, name: self.new[name][:m.end() - 1] + digit + self.new[name][m.end():]}
            with self.subTest(name):
                self.assertIn(name, self.report(new)["different"])

    def test_a_changed_binary_a_missing_and_an_extra_file_fail(self):
        fig = "E/vf-with/figures/fd_g_fig_modes.pdf"
        self.assertIn(fig, self.report({**self.new, fig: self.new[fig] + b" "})["different"])
        self.assertEqual(self.report({k: v for k, v in self.new.items() if k != fig})["missing"], [fig])
        self.assertEqual(self.report({**self.new, "x.json": b"{}"})["extra"], ["x.json"])

    def test_a_wrong_digest_is_not_replaced(self):
        name = "table/fd_vf_table.json"
        h = C.SHA.search(self.new[name]).group()
        self.assertIn(name, self.report({**self.new, name: self.new[name].replace(h, ZERO.encode())})["different"])

    def test_times_are_left_out_of_the_receipt_only_and_only_when_named(self):
        new = {**self.new, "chain.json": re.sub(rb'"wall_s": [\d.]+', b'"wall_s": 99.9', self.new["chain.json"])}
        self.assertNotEqual(new["chain.json"], self.new["chain.json"])
        self.assertEqual(self.report(new)["different"], {})
        self.assertIn("chain.json", self.report(new, times=())["different"])
        rc = new["chain.json"].replace(b'"rc": 0', b'"rc": 1', 1)
        self.assertIn("chain.json", self.report({**new, "chain.json": rc})["different"])

    def test_a_longer_directory_name_is_not_replaced(self):
        used = []
        pairs = [(b"/a/old", b"/a/new")]
        self.assertEqual(C.canonical(b"/a/new/x /a/new2/x /a/new.bak \"/a/new\"", pairs, {}, used),
                         b"/a/old/x /a/new2/x /a/new.bak \"/a/old\"")
        self.assertEqual(used[0]["times"], 2)

    def test_a_new_run_that_names_the_old_directory_is_refused(self):
        with self.assertRaises(C.Refused):
            self.report({**self.new, "x.json": OLDDIR.encode()})
        for bad in ("/a=/a/b", "/a/b=/a/b", "a/b=/a/c", "/a/b", "/a/b=/a/c/"):
            with self.subTest(bad), self.assertRaises(C.Refused):
                C.dirs([bad], {})

    def test_the_command(self):
        for side, d in (("old", self.old), ("new", self.new)):
            for n, b in d.items():
                (self.tmp / side / n).parent.mkdir(parents=True, exist_ok=True)
                (self.tmp / side / n).write_bytes(b)
        (self.tmp / "new/PROFILE.json").write_text("{}")
        cmd = [*PY, str(ND / "fd_chain_compare.py"), "--old", str(V1RUN / "run"), "--listed",
               str(V1RUN / "receipts/run.sha256"), "--new", str(self.tmp / "new"), "--dir", f"{OLDDIR}={NEWDIR}",
               "--times", "chain.json"]
        r = subprocess.run([*cmd, "--out", str(self.tmp / "r.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr)
        self.assertIn("214 of 214 files equal", r.stdout)
        p = self.tmp / "new/vf/data-product/fd_data_product_vf_C_e.csv"
        p.write_bytes(p.read_bytes().replace(b"1", b"2", 1))
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("different: vf/data-product/fd_data_product_vf_C_e.csv", r.stdout)
        p.write_bytes(self.new["vf/data-product/fd_data_product_vf_C_e.csv"])
        p.rename(self.tmp / "gone.csv")
        r = subprocess.run(cmd, capture_output=True, text=True)
        self.assertEqual((r.returncode, "missing: vf/data-product/fd_data_product_vf_C_e.csv" in r.stdout), (1, True))
        sums = self.tmp / "s"
        sums.write_text(f"{ZERO}  ./chain.json\n")
        r = subprocess.run([*cmd[:cmd.index("--listed") + 1], str(sums), *cmd[cmd.index("--new"):]], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
