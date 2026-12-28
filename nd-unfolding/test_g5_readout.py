#!/usr/bin/env python3
"""Isolated G5 CLI tests using small NPZ products and stub analysis modules."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
from types import ModuleType
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

import numpy as np


sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

NAMES = {"J": [f"J{i}" for i in range(109)], "H2": [f"H2_{i}" for i in range(32)],
         "EW": [f"EW{i}" for i in range(42)]}
ALL_NAMES = sum(NAMES.values(), [])
EXCLUSIONS = ("H2_2", "H2_10", "H2_14")
GRADED = [i for i, name in enumerate(ALL_NAMES) if name not in EXCLUSIONS]
FUNCTIONALS = ["seed first", "seed second"]
U = np.eye(len(FUNCTIONALS), len(ALL_NAMES))


class StubCells:
    def __init__(self, stage1, contract):
        self.names = NAMES
        self.vol = np.ones(len(ALL_NAMES))

    def of(self, flat):
        j, h2 = len(NAMES["J"]), len(NAMES["H2"])
        return dict(zip(NAMES, np.split(flat, [j, j + h2])))


def stub_load(file):
    with np.load(file, allow_pickle=False) as archive:
        product = {key: archive[key] for key in archive.files if key != "meta"}
        product["meta"] = json.loads(str(archive["meta"]))
    return product


def stub_load_fn(file, matrix):
    return {"f": matrix @ stub_load(file)["xsec_flat"]}


def stub_sigma(directory, matrix, first, last):
    reps = np.array([stub_load_fn(directory / f"boot_b{i}.npz", matrix)["f"]
                     for i in range(first, last + 1)])
    return reps.std(0, ddof=1), reps


def stub_functionals(contract):
    return U, contract["names"]


def stub_fine_map(path):
    if json.loads(path.read_text()) != {"cells": 16}:
        raise SystemExit("not the definition")
    return np.arange(16)


stubs = {}
for module, attributes in {
    "s5p_stage2_analyze": {"Cells": StubCells, "load": stub_load},
    "s5c_coverage": {"reported_functionals": stub_functionals},
    "s1_assemble": {"fine_map": stub_fine_map, "functional_matrix": lambda cells: np.eye(len(ALL_NAMES))[cells]},
    "s5e_analyze_candidate": {"sigma_from": stub_sigma, "load_fn": stub_load_fn},
}.items():
    stubs[module] = ModuleType(module)
    vars(stubs[module]).update(attributes)

with patch.dict(sys.modules, stubs):
    import g5_readout as g5


class ReadoutTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.out = self.root / "readout.json"
        self.boot = self.root / "sigma"
        self.boot.mkdir()
        self.data_boot = self.root / "data-boot"
        self.data_boot.mkdir()
        self.boot_pins = {"inputs": {}}
        for i, (name, key) in enumerate(g5.DATA_BOOTS.items()):  # SD over the 100: 2 times sqrt(100 / 99)
            np.savez_compressed(self.data_boot / name, meta="{}", xsec_flat=np.full(len(ALL_NAMES), 5.0 + 2 * (-1) ** i))
            self.boot_pins["inputs"][key] = {"sha256": sha256((self.data_boot / name).read_bytes()).hexdigest()}
        self.definition = {"cells": 16}
        self.paths = {role: self.root / f"{role}.npz" for role in g5.DATA + g5.PROBES}
        self.json_paths = {key: self.root / f"fixture:{key}.json" for key in g5.PINS}
        self.hash_override = {}
        self.candidate = "candidate-X"
        self.config = dict.fromkeys(g5.SHARED.values(), 1) | {"edges_index_sha256": {"data": "e1", "probe800000": "e2"}}
        self.stage1 = {"mc": {family: {"truth_denominator": self.support(names)}
                              for family, names in NAMES.items()}}
        self.receipt = {"study_N": {"N1_data": {family: {"sigma_boot_rel": self.support(names)}
                                                for family, names in NAMES.items()}}}
        self.contract = {"names": FUNCTIONALS}
        self.amendment = {"criteria": {"rounding_median_max_sigma": 0.25,
                                       "rounding_max_sigma": 1.0, "seed_movement_max_sigma": 0.125},
                          "development": {"K5": {"bootstrap_seeds": [7, 9]}}}
        self.assess = {"functional_names": FUNCTIONALS.copy(), "sigma_rel_pct": [50.0, 20.0]}
        self.base = np.array(self.support(ALL_NAMES))
        self.jit2 = self.base.copy()
        self.jit2[GRADED] += [0.125] * 89 + [0.25] * 2 + [0.5] * 88 + [1.0]
        self.product("data_base", self.base)
        self.product("data_jit1", self.base)
        self.product("data_jit2", self.jit2)
        self.product("probe_base", self.seed_flat(2.0, 5.0))
        self.product("probe_seed43", self.seed_flat(2.125, 5.0))
        self.product("probe_perm1", self.seed_flat(1.875, 5.0))
        self.product("probe_perm2", self.seed_flat(2.0, 5.125))
        for i in range(7, 10):
            self.replica(i, self.seed_flat(float(i - 6), float(i - 3)))

    @staticmethod
    def support(names):
        return [0.0 if name in EXCLUSIONS else 1.0 for name in names]

    @staticmethod
    def seed_flat(first, second):
        flat = np.ones(len(ALL_NAMES))
        flat[:2] = first, second
        return flat

    def config_sha(self):
        return sha256(json.dumps(self.config).encode()).hexdigest()

    def product(self, role, flat, outcome="HOLDS", changes=None, block=None, without=()):
        meta = g5.RAN[role] | dict.fromkeys(g5.SHARED, 1) | (changes or {})
        source = "data" if role in g5.DATA else "probe800000"
        if outcome is not None:
            # each row has also loaded a file of its own
            meta["g5"] = {"witnesses": {"outcome": outcome}, "candidate": self.candidate, "role": role,
                          "config_sha256": self.config_sha(), "edges_index_sha256": self.config["edges_index_sha256"][source],
                          "code_sha256": dict.fromkeys(g5.CODE, "1") | {f"nd-unfolding/{role}.py": role}} | (block or {})
        np.savez_compressed(self.paths[role], xsec_flat=flat,
                            meta=json.dumps({key: value for key, value in meta.items() if key not in without}))

    def replica(self, seed, flat):
        np.savez_compressed(self.boot / f"boot_b{seed}.npz", xsec_flat=flat, meta="{}")

    def run_cli(self, code, verdict, pin_override=None):
        inputs = {"config": self.config, "stage1": self.stage1, "s5c_contract": self.contract, "s5p_receipt": self.receipt,
                  "s5e_assess": self.assess, "amendment": self.amendment, "h2_definition": self.definition,
                  "data_boot_pins": self.boot_pins}
        args = ["--candidate", self.candidate, "--out", str(self.out), "--s5e-sigma-dir", str(self.boot),
                "--data-boot-dir", str(self.data_boot)]
        pins = {}
        for key, value in inputs.items():
            path = self.json_paths[key]
            content = json.dumps(value).encode()
            path.write_bytes(content)
            digest = sha256(content).hexdigest()
            pins[key] = digest[:16] if g5.PINS[key] else ""
            args.extend(["--" + key.replace("_", "-"), f"{path}:{self.hash_override.get(key, digest)}"])
        for role, path in self.paths.items():
            args.extend(["--" + role.replace("_", "-"), str(path)])
        pins.update(pin_override or {})
        with patch.dict(g5.PINS, pins):
            actual_code = g5.main(args)
        report = json.loads(self.out.read_text())
        self.assertEqual(actual_code, code, report.get("errors"))
        self.assertEqual(report["verdict"], verdict)
        self.assertEqual(report["schema"], "g5-readout/2")
        self.assertEqual(report["candidate"], self.candidate)
        return report

    def assert_ungraded(self, report):
        self.assertTrue({"graded", "median", "max", "argmax", "m_p", "cells16"}.isdisjoint(report))

    def test_exact_bounds_and_exclusions(self):
        report = self.run_cli(0, "PASS")
        self.assertEqual(report["median"], 0.25)
        self.assertEqual(report["max"], 1.0)
        self.assertEqual(report["argmax"], ALL_NAMES[GRADED[-1]])
        self.assertEqual(report["m_p"], {"seed43": 0.125, "perm1": 0.125, "perm2": 0.125})
        self.assertEqual(set(report["graded"]), {ALL_NAMES[i] for i in GRADED})
        self.assertEqual(len(report["graded"]), 180)
        self.assertEqual(report["graded"]["J0"], {"r1": 0.0, "r2": 0.125, "d": 0.125, "sigma": 1.0})
        self.assertEqual(set(report["excluded"]), set(EXCLUSIONS))
        for item in report["excluded"].values():
            self.assertEqual(item, {"reason": "FSD erratum 2: zero simulated truth weight",
                                    "is_zero": dict.fromkeys(g5.DATA, True)})
        # Treating the undefined 0/0 scores as failures would change both summary statistics.
        all_scores = [cell["d"] for cell in report["graded"].values()] + [np.inf] * 3
        self.assertGreater(np.median(all_scores), report["median"])
        self.assertGreater(max(all_scores), report["max"])
        for key, path in (self.paths | self.json_paths).items():
            self.assertEqual(report["inputs"][key]["sha256"], sha256(path.read_bytes()).hexdigest())
        for replica in self.boot.glob("*.npz"):
            record = report["inputs"]["s5e_sigma_dir"]["files"][replica.name]
            self.assertEqual(record["sha256"], sha256(replica.read_bytes()).hexdigest())
        self.assertEqual(report["code_sha256"], sha256(Path(g5.__file__).read_bytes()).hexdigest())

    def test_the_16_cells_stand_beside_the_verdict(self):
        sd = 2 * np.sqrt(100 / 99)
        self.receipt["study_N"]["N1_data"]["J"]["sigma_boot_rel"] = [1e3] * len(NAMES["J"])  # G5's own bars are far away
        jit1, jit2 = self.base.copy(), self.jit2.copy()
        jit1[0], jit1[3], jit2[3] = 1.0625, 0.5, 1.25  # cell 3: the larger movement is jitter 1's, and it is downwards
        self.product("data_jit1", jit1)
        self.product("data_jit2", jit2)
        cells = self.run_cli(0, "PASS")["cells16"]
        want = np.maximum(np.abs(jit1 - self.base), np.abs(jit2 - self.base))[:16] / sd
        np.testing.assert_allclose(list(cells["d"].values()), want, rtol=1e-14)
        self.assertEqual((list(cells["d"]), cells["argmax"], cells["V1"], cells["gated"]), (g5.CELLS16, "R03", "PASS", False))
        self.assertEqual((cells["median"], cells["max"]), (np.median(list(cells["d"].values())), cells["d"]["R03"]))

    def test_the_16_cells_bars_and_faults_never_change_the_verdict(self):
        def median(d):
            self.jit2[1:10] = 1.0 + d

        def maximum(d):
            self.jit2[1:10] = 1.125
            self.jit2[0] = 1.0 + d
        self.receipt["study_N"]["N1_data"]["J"]["sigma_boot_rel"] = [1e3] * len(NAMES["J"])  # G5's own bars are far away
        for change, below, above in ((median, 0.5, 0.505), (maximum, 2.0, 2.02)):  # 0.25 and 1.0 times the SD 2.01
            for d, want in ((below, "PASS"), (above, "FAIL")):
                with self.subTest(change=change.__name__, d=d):
                    change(d)
                    self.product("data_jit2", self.jit2)
                    self.assertEqual(self.run_cli(0, "PASS")["cells16"]["V1"], want)
        planted = 2.0 ** -126
        path = self.data_boot / "boot_b7.npz"
        right = path.read_bytes()
        np.savez_compressed(path, meta="{}", xsec_flat=np.full(len(ALL_NAMES), planted))
        self.assertEqual(self.run_cli(0, "PASS")["cells16"],
                         {"error": "boot_b7.npz is not the recorded data bootstrap", "gated": False})
        path.unlink()
        self.assertEqual(self.run_cli(0, "PASS")["cells16"], {"error": "FileNotFoundError", "gated": False})
        path.write_bytes(right)
        self.definition = {"cells": 15}
        self.assertEqual(self.run_cli(0, "PASS")["cells16"], {"error": "SystemExit", "gated": False})
        self.definition = {"cells": 16}

        def fails(file, matrix):
            if len(matrix) == 16:
                raise ValueError("a value: 1.1754")
            return stub_load_fn(file, matrix)
        with patch.object(g5, "load_fn", fails):
            self.assertEqual(self.run_cli(0, "PASS")["cells16"], {"error": "ValueError", "gated": False})

    def test_median_just_over_limit(self):
        self.jit2[GRADED[89:91]] = np.nextafter(1.25, np.inf)
        self.product("data_jit2", self.jit2)
        report = self.run_cli(1, "FAIL")
        self.assertGreater(report["median"], 0.25)
        self.assertEqual(report["max"], 1.0)

    def test_max_just_over_limit(self):
        self.jit2[GRADED[-1]] = np.nextafter(2.0, np.inf)
        self.product("data_jit2", self.jit2)
        report = self.run_cli(1, "FAIL")
        self.assertGreater(report["max"], 1.0)
        self.assertEqual(report["median"], 0.25)

    def test_seed_just_over_limit(self):
        self.product("probe_perm2", self.seed_flat(2.0, np.nextafter(5.125, np.inf)))
        report = self.run_cli(1, "FAIL")
        self.assertGreater(report["m_p"]["perm2"], 0.125)
        self.assertEqual(report["median"], 0.25)

    def test_fourth_zero_truth_refuses(self):
        self.stage1["mc"]["H2"]["truth_denominator"][0] = 0.0
        self.assertIn("H2_0", self.run_cli(3, "REFUSED")["errors"][0])

    def test_zero_sigma_outside_exclusions_refuses(self):
        self.receipt["study_N"]["N1_data"]["EW"]["sigma_boot_rel"][0] = 0.0
        self.assertIn("EW0", self.run_cli(3, "REFUSED")["errors"][0])

    def test_nonzero_excluded_value_is_invalid(self):
        self.jit2[ALL_NAMES.index("H2_10")] = 1.0
        self.product("data_jit2", self.jit2)
        report = self.run_cli(2, "INVALID")
        self.assertIn("H2_10", report["errors"][0])
        self.assertEqual(report["excluded"]["H2_10"]["is_zero"],
                         {"data_base": True, "data_jit1": True, "data_jit2": False})
        self.assert_ungraded(report)

    def test_each_product_must_be_the_run_its_role_names(self):
        report = self.run_cli(0, "PASS")
        self.assertEqual(report["shared"], dict.fromkeys(g5.SHARED, 1) | {"config_sha256": self.config_sha()})
        self.assertEqual(report["edges_index_sha256"], {"data": "e1", "probe800000": "e2"})
        self.assertEqual(report["code_of_the_rows"], dict.fromkeys(g5.CODE, "1") | {f"nd-unfolding/{r}.py": r for r in g5.RAN})
        flats = {"data_base": self.base, "data_jit1": self.base, "data_jit2": self.jit2, "probe_base": self.seed_flat(2.0, 5.0),
                 "probe_seed43": self.seed_flat(2.125, 5.0), "probe_perm1": self.seed_flat(1.875, 5.0)}
        code = dict.fromkeys(g5.CODE, "1")
        cases = [("data_base", {"jitter_seed": 1}, {}), ("data_jit1", {"jitter_seed": None}, {}),
                 ("data_jit2", {"jitter_seed": 1}, {}), ("data_base", {"construction": "pseudo"}, {}),
                 ("data_base", {"bootstrap_seed": 1}, {}), ("probe_seed43", {"estimator_seed": 42}, {}),
                 ("probe_perm1", {"permute_seed": 2}, {}), ("probe_perm1", {"pseudo_seed": 800001}, {}),
                 ("data_base", {}, {"candidate": "candidate-Y"}), ("data_base", {}, {"role": "data_jit1"}),
                 ("probe_perm1", {}, {"config_sha256": "d"}), ("data_jit1", {}, {"config_sha256": None}),
                 # a bootstrap replica, the prior set to the truth, another capacity, other edges, other code
                 ("probe_perm1", {"bootstrap_seed": 7}, {}), ("probe_base", {"prior_matches_truth": True}, {}),
                 ("data_jit1", {"capacity": [200, 16]}, {}), ("data_jit1", {}, {"edges_index_sha256": "e3"}),
                 ("data_jit1", {}, {"code_sha256": code | {"nd-unfolding/s5n_pseudo.py": "2"}}),
                 ("data_jit1", {"config": "B0"}, {}), ("probe_base", {"data": True}, {}),
                 ("probe_perm1", {}, {"edges_index_sha256": "e1"}), ("data_jit1", {}, {"edges_index_sha256": None}),
                 ("data_jit1", {}, {"code_sha256": None}), ("data_jit1", {}, {"code_sha256": {}}),
                 ("probe_perm1", {}, {"code_sha256": {k: v for k, v in code.items() if k != "nd-unfolding/s5n_pseudo.py"}})]
        cases += [("probe_perm1", {key: 2}, {}) for key in g5.SHARED]
        for role, changes, block in cases:
            with self.subTest(role=role, changes=changes, block=block):
                self.product(role, flats[role], changes=changes, block=block)
                report = self.run_cli(3, "REFUSED")
                self.assertTrue(all(error.startswith(role) for error in report["errors"]), report["errors"])
                self.assertIn(next(iter(changes | block)), report["errors"][0])
                self.assert_ungraded(report)
                self.product(role, flats[role])

    def test_a_product_that_lacks_a_key_refuses(self):
        flats = {"data_jit1": self.base, "probe_perm1": self.seed_flat(1.875, 5.0)}
        for role, flat in flats.items():
            for key in g5.RAN[role]:
                with self.subTest(role=role, key=key):
                    self.product(role, flat, without=(key,))
                    self.assertIn(key, self.run_cli(3, "REFUSED")["errors"][0])
            self.product(role, flat)

    def test_the_products_were_made_with_the_named_config(self):
        """The rows agree with each other, but not with the config on the command line."""
        for key in [*g5.SHARED.values(), "edges_index_sha256"]:
            right = self.config[key]
            with self.subTest(key=key):
                self.config[key] = {"data": "e1", "probe800000": "e4"} if key == "edges_index_sha256" else 2
                errors = self.run_cli(3, "REFUSED")["errors"]
                self.assertEqual([e.split(":")[0] for e in errors],
                                 [next((k for k, v in g5.SHARED.items() if v == key), None), "config_sha256"]
                                 if key in g5.SHARED.values() else ["config_sha256", key])
                self.config[key] = right
        self.config["note"] = "another file with the same settings"
        self.assertEqual([e.split(":")[0] for e in self.run_cli(3, "REFUSED")["errors"]], ["config_sha256"])

    def seven(self):
        for role, flat in (("data_base", self.base), ("data_jit1", self.base), ("data_jit2", self.jit2),
                           ("probe_base", self.seed_flat(2.0, 5.0)), ("probe_seed43", self.seed_flat(2.0, 5.0)),
                           ("probe_perm1", self.seed_flat(1.875, 5.0)), ("probe_perm2", self.seed_flat(2.0, 5.125))):
            self.product(role, flat)

    def test_the_seed_sentence_is_about_c1_only(self):
        self.seven()
        report = self.run_cli(0, "PASS")
        self.assertIs(report["seed43_same_bits_as_42"], True)
        self.assertNotIn("seed_clause", report)

    def test_the_seed_clause_is_called_empty_only_when_the_bits_agree(self):
        self.candidate = "C1"
        self.seven()
        self.product("probe_seed43", self.seed_flat(2.125, 5.0))
        report = self.run_cli(0, "PASS")
        self.assertIs(report["seed43_same_bits_as_42"], False)
        self.assertNotIn("seed_clause", report)
        self.product("probe_seed43", self.seed_flat(2.0, 5.0))
        report = self.run_cli(0, "PASS")
        self.assertIs(report["seed43_same_bits_as_42"], True)
        self.assertEqual(report["m_p"]["seed43"], 0.0)
        self.assertIn("tests nothing about C1's stability", report["seed_clause"])

    def test_the_same_bytes_as_another_type_are_not_the_same_bits(self):
        self.seven()
        self.product("probe_seed43", self.seed_flat(2.0, 5.0).view(np.int64))
        self.assertIs(self.run_cli(1, "FAIL")["seed43_same_bits_as_42"], False)

    def test_seven_products_without_a_config_refuse(self):
        flats = {"data_base": self.base, "data_jit1": self.base, "data_jit2": self.jit2,
                 "probe_base": self.seed_flat(2.0, 5.0), "probe_seed43": self.seed_flat(2.125, 5.0),
                 "probe_perm1": self.seed_flat(1.875, 5.0), "probe_perm2": self.seed_flat(2.0, 5.125)}
        for role, flat in flats.items():
            self.product(role, flat, block={"config_sha256": None})
        self.assertEqual(len(self.run_cli(3, "REFUSED")["errors"]), 7)

    def test_an_error_on_data_is_reported_without_its_text(self):
        def fails(*args):
            raise ValueError("a value: 1.1754")
        for owner, name in ((g5, "load"), (g5.Cells, "of")):
            with self.subTest(name=name), patch.object(owner, name, fails):
                report = self.run_cli(2, "INVALID")
                self.assertIn("data_base", report["errors"][0])
                self.assertIn("ValueError", report["errors"][0])
                self.assertNotIn("1.1754", self.out.read_text())

    def test_no_data_value_reaches_the_report(self):
        planted = 2.0 ** -126  # 1.1754943508222875e-38; a power of two keeps the ratios exact
        everywhere = {role: np.where(flat == 0.0, 0.0, flat * planted) for role, flat in
                      (("data_base", self.base), ("data_jit1", self.base), ("data_jit2", self.jit2))}
        excluded = {role: flat.copy() for role, flat in everywhere.items()}
        excluded["data_jit1"][ALL_NAMES.index("H2_2")] = planted
        text = everywhere | {"data_jit2": np.array([str(planted) + "x"] * len(self.base))}
        for case, flats, code, verdict in (("all numbers", everywhere, 0, "PASS"),
                                           ("an excluded number", excluded, 2, "INVALID"),
                                           ("text in place of numbers", text, 2, "INVALID")):
            with self.subTest(case=case):
                for role, flat in flats.items():
                    self.product(role, flat)
                self.run_cli(code, verdict)
                self.assertNotIn("1.1754", self.out.read_text())
                self.assertNotIn("e-38", self.out.read_text())

    def test_invalid_flat_shapes(self):
        for flat in (np.ones(1), self.base[None, :]):
            with self.subTest(shape=flat.shape):
                self.product("data_jit1", flat)
                report = self.run_cli(2, "INVALID")
                self.assertIn("xsec_flat", report["errors"][0])
                self.assert_ungraded(report)

    def test_duplicate_product_digest_refuses(self):
        self.paths["data_jit1"].write_bytes(self.paths["data_base"].read_bytes())
        report = self.run_cli(3, "REFUSED")
        self.assertIn("same product SHA-256", report["errors"][0])
        self.assert_ungraded(report)

    def test_duplicate_path_is_not_reopened(self):
        self.paths["data_jit1"] = path = self.paths["data_base"]
        read_bytes = Path.read_bytes
        count = 0

        def count_reads(current):
            nonlocal count
            if current == path:
                count += 1
            return read_bytes(current)

        with patch.object(Path, "read_bytes", count_reads):
            self.run_cli(3, "REFUSED")
        self.assertEqual(count, 1)

    def test_missing_product_writes_report(self):
        self.paths["probe_seed43"].unlink()
        report = self.run_cli(2, "INVALID")
        self.assertIn("probe_seed43.npz", report["errors"][0])
        self.assert_ungraded(report)

    def test_corrupt_deflate_member_writes_report(self):
        path = self.paths["data_jit1"]
        with ZipFile(path) as archive:
            offset = archive.getinfo("xsec_flat.npy").header_offset
        content = bytearray(path.read_bytes())
        filename_size, extra_size = struct.unpack_from("<HH", content, offset + 26)
        start = offset + 30 + filename_size + extra_size
        content[start] = 0x07  # Reserved DEFLATE block type.
        path.write_bytes(content)
        with self.assertRaises(zlib.error):
            stub_load(path)
        report = self.run_cli(2, "INVALID")
        self.assertIn("data_jit1", report["errors"][0])
        self.assertIn("HOLDS", report["witnesses"]["data_jit1"])
        self.assert_ungraded(report)

    def test_no_reopen_after_the_hash(self):
        read_bytes = Path.read_bytes
        product_paths = set(self.paths.values())
        expected = {role: sha256(path.read_bytes()).hexdigest() for role, path in self.paths.items()}
        counts = Counter()

        def replace_after_read(path):
            content = read_bytes(path)
            if path in product_paths:
                counts[path] += 1
                path.write_bytes(b"different bytes after the first read")
            return content

        with patch.object(Path, "read_bytes", replace_after_read):
            report = self.run_cli(0, "PASS")
        self.assertEqual(counts, dict.fromkeys(product_paths, 1))
        self.assertEqual({role: report["inputs"][role]["sha256"] for role in expected}, expected)

    def test_missing_bootstrap_file_is_invalid(self):
        (self.boot / "boot_b8.npz").unlink()
        report = self.run_cli(2, "INVALID")
        self.assertIn("boot_b8.npz", report["errors"][0])
        self.assert_ungraded(report)

    def test_one_ulp_replica_change_is_invalid(self):
        self.replica(9, self.seed_flat(np.nextafter(3.0, np.inf), 6.0))
        report = self.run_cli(2, "INVALID")
        self.assertIn("sigma_rel_pct", report["errors"][0])
        self.assert_ungraded(report)

    def test_nonpositive_seed_sigma_is_invalid(self):
        for i in range(7, 10):
            self.replica(i, self.seed_flat(2.0, float(i - 3)))
        self.assess["sigma_rel_pct"][0] = 0.0
        report = self.run_cli(2, "INVALID")
        self.assertIn(FUNCTIONALS[0], report["errors"][0])
        self.assert_ungraded(report)

    def test_witness_outcomes_precede_operands(self):
        (self.boot / "boot_b8.npz").unlink()
        self.product("data_base", np.ones(1))
        for outcome in ("JITTER NOT APPLIED", "PREMISE FAILED", "INVALID", None, "unexpected"):
            with self.subTest(outcome=outcome):
                self.product("probe_perm2", np.ones(1), outcome)
                verdict = outcome if outcome in g5.WITNESS_OUTCOMES else "INVALID"
                with patch.object(g5, "load") as load, patch.object(g5, "load_fn") as load_fn:
                    report = self.run_cli(2, verdict)
                    load.assert_not_called()
                    load_fn.assert_not_called()
                self.assertEqual(report["witnesses"]["probe_perm2"], verdict)
                self.assert_ungraded(report)

    def test_reported_functional_names_mismatch_refuses(self):
        self.assess["functional_names"].reverse()
        self.assertIn("functional_names", self.run_cli(3, "REFUSED")["errors"][0])

    def test_pin_prefix_and_full_hash_mismatch_refuse(self):
        self.assertEqual(g5.PINS, {"config": "", "stage1": "def4c67cfb59f5ae", "s5c_contract": "",
                                   "s5p_receipt": "0daa7cd8a677a38a", "s5e_assess": "84266e309d1aae0d",
                                   "amendment": "f6d3791c78154e31", "h2_definition": "b67907615fe2e903",
                                   "data_boot_pins": "93f5f2e1c4dc8d52"})
        report = self.run_cli(3, "REFUSED", {"stage1": "0" * 16})
        self.assertIn("required pin", report["errors"][0])
        self.hash_override["s5c_contract"] = "0" * 64
        self.assertIn("SHA-256 mismatch", self.run_cli(3, "REFUSED")["errors"][0])

    def test_missing_limit_refuses(self):
        del self.amendment["criteria"]["rounding_median_max_sigma"]
        self.assertIn("rounding_median_max_sigma", self.run_cli(3, "REFUSED")["errors"][0])

    def test_receipt_and_truth_length_mismatch_refuse(self):
        self.receipt["study_N"]["N1_data"]["J"]["sigma_boot_rel"].pop()
        self.assertIn("J sigma_boot_rel", self.run_cli(3, "REFUSED")["errors"][0])
        self.stage1["mc"]["J"]["truth_denominator"].append(1.0)
        self.assertIn("J truth_denominator", self.run_cli(3, "REFUSED")["errors"][0])

    def test_operand_validation_lists_all_failures_before_grading(self):
        self.base[0] = 0.0
        self.product("data_base", self.base)
        self.base[1] = -np.inf
        self.product("data_jit1", self.base)
        self.jit2[2] = np.nan
        self.product("data_jit2", self.jit2)
        self.receipt["study_N"]["N1_data"]["J"]["sigma_boot_rel"][3] = -1.0
        report = self.run_cli(2, "INVALID")
        self.assertEqual([error.split(":")[0] for error in report["errors"]], ["J0", "J1", "J2", "J3"])
        self.assert_ungraded(report)


if __name__ == "__main__":
    unittest.main()
