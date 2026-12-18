#!/usr/bin/env python3
"""The sparse deploy covers every file a job reads (the director, 2026-12-12, (d)): "every pinned file and every
import closure is inside the sparse set (a test that fails if one isn't)".

A real sparse checkout, made the login's way (a no-checkout clone, ``sparse-checkout set --no-cone --stdin`` with
``sparse-paths.txt`` plus ``sparse-required.txt`` as exact paths, then the checkout), of HEAD (the wrapper) and of the
login's PRODUCER, in a temporary directory: ``git clone --shared`` of this repository, so no object is copied and
this repository is not written. Then:

* every BOUND file of the login (``fill_ll5d_pins.bound_files``) is a regular file in the wrapper checkout;
* every ``sparse-required.txt`` file (the import closure, RS4's loaded modules, the repo files they name) and every
  ``nd-unfolding/*.py`` (the table's ``producer_code_sha256``: the code guard's whole import chain) is a regular file
  in the producer checkout;
* every file the driver's gates open from the WRAPPER (ll5d-repin-r1, BLOCKER: 18 were outside the set) is there:
  ``run_ll5d_launch.check_sources`` itself passes on the wrapper checkout with the table built at the login's COMMIT
  and PRODUCER, ``check_sparse`` passes on the two checkouts, and every ``{path, sha256}`` plan.json binds (walked
  here, not read from ``sparse-wrapper.txt``) is a regular file in the wrapper checkout;
* ``sparse-required.txt`` and ``sparse-wrapper.txt`` are ``make_sparse_required.py``'s build at the PRODUCER
  (``--check``);
* the checkout holds no file outside the set (a pattern that widened to the whole tree would pass the rest).
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
import fill_ll5d_pins as fill  # noqa: E402
import run_ll5d_launch as rl  # noqa: E402

PKG = HERE.relative_to(REPO).as_posix()
LOGIN = (HERE / "ll5d_login.sh").read_text()
PRODUCER = re.search(r"^PRODUCER=([0-9a-f]{40})", LOGIN, re.M).group(1)
MAX_FILES = 5000                 # the whole tree is ~50k files: a set this large is no longer sparse


def git(*args, cwd=None):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise AssertionError(f"git {' '.join(args)}: rc {r.returncode}: {r.stderr[-500:]}")
    return r.stdout


def sparse_set() -> str:
    lines = [l for l in (HERE / "sparse-paths.txt").read_text().splitlines() if not l.startswith("#")]
    for f in ("sparse-required.txt", "sparse-wrapper.txt"):
        lines += ["/" + l for l in (HERE / f).read_text().splitlines() if not l.startswith("#")]
    return "".join(l + "\n" for l in lines)


def files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*")
            if p.is_file() and not p.is_symlink() and ".git" not in p.relative_to(root).parts}


class SparseCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.checkouts = {}
        head = git("rev-parse", "HEAD", cwd=REPO).strip()
        for name, rev in (("wrapper", head), ("producer", PRODUCER)):
            d = Path(cls.tmp.name) / name
            git("clone", "--quiet", "--shared", "--no-checkout", str(REPO), str(d))
            r = subprocess.run(["git", "-C", str(d), "sparse-checkout", "set", "--no-cone", "--stdin"],
                               input=sparse_set(), capture_output=True, text=True)
            if r.returncode:
                raise AssertionError(f"sparse-checkout set: {r.stderr[-500:]}")
            git("-C", str(d), "checkout", "--quiet", "--detach", rev)
            cls.checkouts[name] = (d, files(d))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def assert_present(self, which, wanted):
        root, have = self.checkouts[which]
        missing = sorted(set(wanted) - have)
        self.assertEqual(missing, [], f"{len(missing)} file(s) outside the sparse set in the {which} checkout")

    def test_every_bound_file_is_in_the_wrapper(self):
        bound = fill.bound_files()
        self.assertGreater(len(bound), 20)
        self.assert_present("wrapper", bound)

    def test_the_launch_package_and_its_pins_are_in_the_wrapper(self):
        self.assert_present("wrapper", [f"{PKG}/{f}" for f in ("ll5d_login.sh", "run_ll5d_launch.py", "ll5d_step.py",
                                                               "make_launch_tables.py", "sparse-paths.txt",
                                                               "sparse-required.txt", "tables/fix-files.json")])

    def test_every_required_file_and_the_import_chain_are_in_the_producer(self):
        req = [l for l in (HERE / "sparse-required.txt").read_text().splitlines() if not l.startswith("#")]
        self.assertGreater(len(req), 100)
        chain = [p for p in git("ls-tree", "--name-only", PRODUCER, "nd-unfolding/", cwd=REPO).splitlines()
                 if p.endswith(".py")]
        self.assertGreater(len(chain), 100)
        self.assert_present("producer", req + chain)

    def test_the_required_list_is_the_build_at_the_producer(self):
        r = subprocess.run([sys.executable, "-B", str(HERE / "make_sparse_required.py"), "--producer", PRODUCER,
                            "--check"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_drivers_own_gates_find_their_files_in_the_wrapper(self):
        wrapper, producer = self.checkouts["wrapper"][0], self.checkouts["producer"][0]
        commit = re.search(r"^COMMIT=([0-9a-f]{40})", LOGIN, re.M).group(1)
        table = rl.mlt.build(REPO, commit, PRODUCER)[0]
        rl.check_sources(table, wrapper)                  # raises Refused on any absent or changed source
        self.assertGreater(rl.check_sparse(wrapper, producer), 150)
        plan_paths = []

        def walk(x):
            if isinstance(x, dict):
                if isinstance(x.get("path"), str) and isinstance(x.get("sha256"), str):
                    plan_paths.append(x["path"])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        plan = __import__("json").loads((HERE / "plan.json").read_text())
        walk(plan)
        # the only absolute paths are RS5's stat-1 fix validation (done marker + fixval-check record), files in RS5's
        # PW that the purge gate re-hashes on scratch; every other bound path is a wrapper file
        fv = ((plan["gates"].get("validation_pass") or {}).get("fix_validation") or {})
        self.assertEqual(sorted(p for p in plan_paths if p.startswith("/")),
                         sorted(fv[k]["path"] for k in ("done", "fixval") if k in fv))
        plan_paths = [p for p in plan_paths if not p.startswith("/")]
        self.assertGreater(len(plan_paths), 3)
        self.assert_present("wrapper", plan_paths + [table["world"]["pins"], table["world"]["manifest"],
                                                     table["rerun_manifest"], table["fix_files"]["path"]])

    def test_the_deployed_fixval_code_is_the_validations(self):
        """DIR-RULING-SETNEW-FIX-C-1218. Set new's C-SAMECODE (fixval_core.py:427) requires the RS5 validation's
        recorded ``fixval_code_sha256`` to equal ``fixval_code_digests()``, which hashes every non-test *.py in the
        DEPLOYED fixval/ (fixval_core.py:64-67). The smoke 63407255 (2026-12-18) STOPPED on it: arrays-a's
        ens_data_fix.py (#2143) came after RS5's deploy 0f3aa74f. The real callee runs in the wrapper checkout made
        the login's way; the recorded map is read through the committed pins: plan.json's validation_pass ->
        class-verdict.json (its sha256) -> its fetch s.out (its sha256) -> the FILE block of the gate's pinned
        fixval-check record (its sha256)."""
        import hashlib
        import json
        gate = json.loads((HERE / "plan.json").read_text())["gates"]["validation_pass"]
        verdict_raw = (REPO / gate["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(verdict_raw).hexdigest(), gate["sha256"])
        verdict = json.loads(verdict_raw)
        fetch_raw = (REPO / verdict["fetch"]["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(fetch_raw).hexdigest(), verdict["fetch"]["sha256"])
        pin = gate["fix_validation"]["fixval"]
        rel = Path(pin["path"]).relative_to(verdict["pw"]).as_posix()
        hits = list(re.finditer(rb"^== FILE " + re.escape(rel.encode()) + rb" sha256=([0-9a-f]{64}) bytes=([0-9]+)\n",
                                fetch_raw, re.M))
        self.assertEqual(len(hits), 1, f"{rel}: FILE blocks in the validation's fetch")
        body = fetch_raw[hits[0].end():hits[0].end() + int(hits[0].group(2))]
        self.assertEqual(hashlib.sha256(body).hexdigest(), pin["sha256"])
        recorded = json.loads(body)["fixval_code_sha256"]
        self.assertIsInstance(recorded, dict)
        self.assertGreater(len(recorded), 0)
        root, _ = self.checkouts["wrapper"]
        ens = root / "nd-unfolding" / "ensemble"
        code = ("import json, sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import fixval_core; "
                "assert fixval_core.__file__.startswith(sys.argv[1]), fixval_core.__file__; "
                "print(json.dumps(fixval_core.fixval_code_digests(), sort_keys=True))")
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(ens / "fixval"), str(ens)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        deployed = json.loads(r.stdout)
        self.assertEqual(deployed, recorded, "the deployed fixval/ code is not RS5's validated fix-validation code")

    def test_the_checkouts_are_sparse(self):
        for which, (_, have) in self.checkouts.items():
            with self.subTest(which):
                self.assertLess(len(have), MAX_FILES)


class NotDeployed(unittest.TestCase):
    """fill_ll5d_pins.NOT_DEPLOYED and sparse-paths.txt's file negations must name the same paths
    (DIR-RULING-SETNEW-FIX-C-1218): bound_files() exits on any difference, so the pins cannot be filled for a deploy
    that holds a NOT_DEPLOYED file or that drops a file the pins still bind."""

    def test_the_committed_lists_agree_and_the_file_is_not_bound(self):
        self.assertEqual(fill.NOT_DEPLOYED, ("nd-unfolding/ensemble/fixval/ens_data_fix.py",))
        bound = fill.bound_files()
        self.assertNotIn("nd-unfolding/ensemble/fixval/ens_data_fix.py", bound)
        self.assertIn("nd-unfolding/ensemble/fixval/fixval_core.py", bound)

    def test_a_list_that_differs_from_the_negations_exits(self):
        saved = fill.NOT_DEPLOYED
        try:
            for other in ((), (*saved, "nd-unfolding/ensemble/fixval/zz_other.py"), ("nd-unfolding/ensemble/x.py",)):
                with self.subTest(other=other):
                    fill.NOT_DEPLOYED = other
                    with self.assertRaisesRegex(SystemExit, "sparse-paths.txt negates files"):
                        fill.bound_files()
        finally:
            fill.NOT_DEPLOYED = saved


class WrapperBound(unittest.TestCase):
    """make_sparse_required.wrapper_bound drops validation_pass's fix_validation and nothing else."""

    def setUp(self):
        sys.path.insert(0, str(HERE))
        import make_sparse_required as msr
        self.msr = msr
        self.plan = {"gates": {"a3_binding": {"path": "docs/a.md", "sha256": "a" * 64},
                               "validation_pass": {"path": "docs/v.json", "sha256": "b" * 64,
                                                   "fix_validation": {"done": {"path": "/pw/x.done", "sha256": "c" * 64},
                                                                      "fixval": {"path": "/pw/r.json", "sha256": "d" * 64}}}}}

    def test_only_the_fix_validation_subtree_is_dropped(self):
        out = self.msr.wrapper_bound(self.plan)
        self.assertNotIn("fix_validation", out["gates"]["validation_pass"])
        self.assertEqual(out["gates"]["validation_pass"]["path"], "docs/v.json")
        self.assertEqual(out["gates"]["a3_binding"], self.plan["gates"]["a3_binding"])
        self.assertIn("fix_validation", self.plan["gates"]["validation_pass"])       # the input is not mutated

    def test_another_absolute_path_is_kept_so_it_still_refuses(self):
        self.plan["gates"]["a3_binding"]["path"] = "/pw/elsewhere.md"
        self.assertEqual(self.msr.wrapper_bound(self.plan)["gates"]["a3_binding"]["path"], "/pw/elsewhere.md")

    def test_an_unbound_gate_passes_through(self):
        self.plan["gates"]["validation_pass"] = None
        self.assertIsNone(self.msr.wrapper_bound(self.plan)["gates"]["validation_pass"])


if __name__ == "__main__":
    unittest.main()
