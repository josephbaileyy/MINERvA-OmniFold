#!/usr/bin/env python3
"""Synthetic tests for the declared Part B reader."""
from contextlib import redirect_stderr, redirect_stdout
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

import met_partb as met

ND = Path(__file__).resolve().parents[1]
FULL_CELLS = 12
H2 = ND / "pv-ladder/readouts/h2_definition.json"
NAMES = sorted([f"{p}_{i}" for p in (*met.ZERO_PARAMETERS, "FrAbs_N", "FrAbs_pi",
                                    *(f"Model{j:02}" for j in range(26))) for i in range(2)]
               + [f"2p2h_{i}" for i in range(3)])


class AnyDigest(str):
    """A pin that agrees with every digest, so what the output holds can't come from the pin."""
    __hash__ = str.__hash__

    def __eq__(self, other):
        return True

    def __ne__(self, other):
        return False


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Bank:
    def __init__(self, directory, grid, seed=73, real_precision=False):
        self.real_precision = real_precision
        self.directory = Path(directory)
        self.bank = self.directory / "bank_v2"
        self.bank.mkdir()
        self.event = self.directory / "event.npz"
        self.cv = self.bank / "cv.npz"
        self.manifest = self.directory / "inputs-139.json"
        self.output = self.directory / "partb.npz"
        cell_map, edges, *_ = grid
        self.edges = edges
        shape = tuple(len(e) - 1 for e in edges)
        fine_ids = np.flatnonzero(cell_map == 0)
        stride = int(np.prod(shape[1:]))
        first = [fine_ids[fine_ids // stride == pt][0] for pt in range(3)]
        fine_ids = first + [np.flatnonzero(cell_map == c)[0] for c in range(1, met.N_CELLS)]
        self.first = first
        sizes = [(20, 20, 1), (20, 20, 2), (19, 21, 3)] + [(20, 2, 1)] * (met.N_CELLS - 1)
        if real_precision:  # fully detected fine cells in reporting cell 1
            full = np.flatnonzero(cell_map == 1)[1:1 + FULL_CELLS]
            assert full.size == FULL_CELLS
            fine_ids, sizes = [*fine_ids, *full], sizes + [(25, 0, 1)] * FULL_CELLS
        gen, is_detected, weights, group_ids = [], [], [], []
        for group, (fine, (nd, nm, w)) in enumerate(zip(fine_ids, sizes)):
            center = [(e[i] + e[i + 1]) / 2 for i, e in zip(np.unravel_index(fine, shape), edges)]
            gen.extend([center] * (nd + nm))
            is_detected.extend([True] * nd + [False] * nm)
            weights.extend([w] * (nd + nm))
            group_ids.extend([group] * (nd + nm))
        self.gen = np.array(gen + [[-9999.] * 5, gen[0]])
        self.wt = np.array(weights + [7, 11], dtype=np.float64)
        if real_precision:  # w_truth in 64 bits, with values that 32 bits can't hold
            self.wt *= np.random.default_rng(seed).uniform(.2, .9, self.wt.size)
            assert np.all(self.wt != self.wt.astype(np.float32))
        self.reco = np.array(is_detected + [True, True])
        self.selected = np.ones(self.wt.size, dtype=bool)
        self.selected[-1] = False
        self.groups = np.array(group_ids + [-1, -1])
        self.flux = np.ones(shape[0])
        self.flux[1:3] = [2, 4]
        self.denom = np.histogramdd(self.gen[self.selected], bins=edges,
                                    weights=self.wt[self.selected])[0]
        self.write_event()

        gen_cv = self.gen.copy()
        gen_cv[-2] = np.nan
        truth_coords = self.gen.copy()
        truth_coords[-1] = -9999
        order = np.random.default_rng(seed).permutation(self.wt.size)
        coords = dict(zip(met.TD_COORDS, truth_coords[order].T))
        np.savez(self.cv, MCgen=gen_cv, pass_truth=self.selected, pass_reco=self.reco, **coords)
        self.order = order

        self.pins = {}
        for name in NAMES:
            varied_wt, varied_tdw = self.wt.copy(), self.wt.copy()
            f0, f1, f2 = (self.groups == i for i in range(3))
            if real_precision:
                if name == "FrAbs_N_0":
                    fully_detected = self.groups >= met.N_CELLS + 2
                    varied_wt[fully_detected] *= 1.5
                    varied_tdw[fully_detected] *= 1.5
            elif name == "FrAbs_N_0":
                varied_wt[f0 & self.reco] *= 1.5
                varied_tdw[f0 & self.reco] *= 1.5
                varied_tdw[f0 & ~self.reco] *= 0.75
                varied_wt[f2 & self.reco] *= 2
                varied_tdw[f2 & self.reco] *= 2
                varied_tdw[f2 & ~self.reco] *= 0.5
            elif name == "FrAbs_N_1":
                varied_tdw[f1 & ~self.reco] *= -0.5
            elif name == "FrAbs_pi_0":
                varied_wt[f0 & self.reco] *= 2
                varied_tdw[f0] *= 2
                varied_wt[f1 & self.reco] *= 0.5
                varied_tdw[f1] *= 0.5
            elif name == "FrAbs_pi_1":
                varied_wt[0] = varied_tdw[0] = np.nan
                varied_wt[-1] = -np.inf
                varied_tdw[-1] = np.inf
            self.save_weight(name, "wt", varied_wt)
            self.save_weight(name, "tdw", varied_tdw[order])
        self.proxy_sha = self.pins[f"{met.PROXY}_tdw.npy"]
        self.write_manifest()

    def write_event(self):
        np.savez(self.event, MCgen=self.gen, pass_truth=self.selected, pass_reco=self.reco,
                 w_truth=self.wt, denom_nd=self.denom, flux=self.flux,
                 **{f"edges_{i}": e for i, e in enumerate(self.edges)})

    def save_weight(self, name, suffix, values):
        filename = f"{name}_{suffix}.npy"
        path = self.bank / filename
        np.save(path, values.astype(np.float32) if self.real_precision else values)
        self.pins[filename] = digest(path)

    def write_manifest(self):
        self.manifest.write_text(json.dumps(dict(definition="139", inputs=[
            dict(name=f"bank_v2/{name}", sha256=sha) for name, sha in sorted(self.pins.items())])))

    def run(self):
        with patch.multiple(met, N_ROWS=self.wt.size, SENTINEL_ROWS=1, CHUNK_ROWS=113,
                            EVENT_SHA256=digest(self.event), CV_SHA256=digest(self.cv),
                            MANIFEST_SHA256=digest(self.manifest), PROXY_SHA256=self.proxy_sha):
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = met.main([str(p) for p in
                                   (self.event, self.bank, self.manifest, H2, self.output)])
        return status, stdout.getvalue() + stderr.getvalue()


ATIME, MTIME = 1_600_000_000 * 10**9, 1_700_000_000 * 10**9  # read last before it was written: a read moves it


def age(paths):
    """Give each file these two times, and show that a plain read moves its access time on this disk."""
    for path in paths:
        os.utime(path, ns=(ATIME, MTIME))
        path.read_bytes()
        if path.stat().st_atime_ns == ATIME:
            raise AssertionError(f"{path.parent} doesn't record access times: set TMPDIR to a disk that does")
        os.utime(path, ns=(ATIME, MTIME))


class OriginalsTests(unittest.TestCase):
    """The 136 originals are never opened with a plain read, and none may change during a run."""

    @classmethod
    def setUpClass(cls):
        cls.grid = met.study_grid(H2)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bank = Bank(tmp.name, self.grid)
        self.originals = [self.bank.event, *self.bank.bank.iterdir()]
        self.assertEqual(len(self.originals), 136)
        age(self.originals)

    def moved(self):
        return [p.name for p in self.originals if p.stat().st_atime_ns != ATIME]

    def refused(self, message):
        status, log = self.bank.run()
        self.assertEqual(status, 1, log)
        self.assertIn(message, log)
        self.assertFalse(self.bank.output.exists())

    def test_a_full_run_moves_no_access_time(self):
        # Bank.run takes three digests with a plain read, so they are taken here first.
        opened, watched, check = set(), [], met.check_unmoved
        real = met.open_original
        digests = {p: digest(p) for p in (self.bank.event, self.bank.cv, self.bank.manifest)}
        age(self.originals)
        with patch(f"{__name__}.digest", side_effect=digests.__getitem__), \
                patch.object(met, "open_original", side_effect=lambda p: opened.add(p) or real(p)), \
                patch.object(met, "check_unmoved", side_effect=lambda b: watched.append(set(b)) or check(b)):
            status, log = self.bank.run()
        self.assertEqual(status, 0, log)
        self.assertNotIn("ATIME MOVED", log)
        with np.load(self.bank.output, allow_pickle=False) as z:
            self.assertEqual(z["atime_moved"].item(), "[]")
        self.assertEqual(self.moved(), [])
        self.assertEqual(opened, set(self.originals))
        self.assertEqual(watched, [set(self.originals)])

    def test_a_failing_open_stops_and_is_not_retried(self):
        real, digests = os.open, {p: digest(p) for p in (self.bank.event, self.bank.cv, self.bank.manifest)}
        age(self.originals)
        for path in (self.bank.event, self.bank.cv, self.bank.bank / f"{met.PROXY}_wt.npy",
                     self.bank.bank / f"{NAMES[-1]}_tdw.npy"):
            for allowed in (0, 1):  # the digest's open, then the one that loads or maps the file
                left = [allowed]

                def refuse(name, flags, *a, **k):
                    if str(name) == str(path) and flags & os.O_NOATIME:
                        if not left[0]:
                            raise PermissionError(1, "Operation not permitted", str(name))
                        left[0] -= 1
                    return real(name, flags, *a, **k)

                with self.subTest(path=path.name, allowed=allowed), patch.object(os, "open", refuse), \
                        patch(f"{__name__}.digest", side_effect=digests.__getitem__):
                    self.refused("Operation not permitted")
                    self.assertEqual(self.moved(), [])

    def test_a_platform_without_noatime_stops(self):
        digests = {p: digest(p) for p in (self.bank.event, self.bank.cv, self.bank.manifest)}
        age(self.originals)
        with patch(f"{__name__}.digest", side_effect=digests.__getitem__), patch.object(os, "O_NOATIME", None):
            self.refused("refusing a plain read")
        self.assertEqual(self.moved(), [])

    def test_a_change_during_the_run_stops(self):
        # The first weight file changes while the last variation is read, long after its own use.
        path, real = self.bank.bank / f"{NAMES[0]}_wt.npy", met.evaluate

        def new_inode():
            shutil.copy2(path, f"{path}.new")
            os.replace(f"{path}.new", path)
            os.utime(path, ns=(ATIME, MTIME))

        def longer():
            with path.open("ab") as f:
                f.write(b"x")
            os.utime(path, ns=(ATIME, MTIME))

        keep = path.read_bytes()
        for what, change in (("mtime", lambda: os.utime(path, ns=(ATIME, MTIME + 1))), ("inode", new_inode),
                             ("size", longer), ("mtime, atime", lambda: os.utime(path, ns=(ATIME + 1, MTIME + 1)))):
            path.write_bytes(keep)
            age([path])

            def evaluate(bank, pins, name, *a):
                if name == NAMES[-1]:
                    change()
                return real(bank, pins, name, *a)

            with self.subTest(what=what), patch.object(met, "evaluate", evaluate):
                self.refused(f"{path.name} changed during the run: {what}\n")

    def test_an_access_time_that_moved_alone_is_named_and_the_job_goes_on(self):
        others = [self.bank.event, self.bank.bank / f"{NAMES[0]}_wt.npy"]  # what something else reads meanwhile
        real, after = met.evaluate, {}

        def evaluate(bank, pins, name, *a):
            if name == NAMES[-1]:
                for path in others:
                    path.read_bytes()
                    after[path] = path.stat().st_atime_ns
            return real(bank, pins, name, *a)
        digests = {p: digest(p) for p in (self.bank.event, self.bank.cv, self.bank.manifest)}
        age(self.originals)
        with patch(f"{__name__}.digest", side_effect=digests.__getitem__), patch.object(met, "evaluate", evaluate):
            status, log = self.bank.run()
        self.assertEqual(status, 0, log)
        self.assertEqual(sorted(self.moved()), sorted(p.name for p in others))
        with np.load(self.bank.output, allow_pickle=False) as z:
            rows = json.loads(z["atime_moved"].item())
        self.assertEqual(rows, [dict(path=str(p), before=ATIME, after=after[p]) for p in others])
        self.assertEqual([line for line in log.splitlines() if line.startswith("ATIME MOVED")],
                         [f"ATIME MOVED: {p}, before {ATIME}, after {after[p]} (ns since 1970)" for p in others])

    def test_the_output_holds_the_digests_of_the_files_themselves(self):
        # The pins agree with anything here, so only the bytes can give the right digests.
        event, cv, manifest = (digest(p) for p in (self.bank.event, self.bank.cv, self.bank.manifest))
        wrong = AnyDigest("0" * 64)
        with patch(f"{__name__}.digest", return_value=wrong), patch.object(met, "H2_SHA256", wrong), \
                patch.dict(met.CODE_SHA256, {name: wrong for name in met.CODE_SHA256}):
            status, log = self.bank.run()
        self.assertEqual(status, 0, log)
        with np.load(self.bank.output, allow_pickle=False) as z:
            code, inputs = (json.loads(z[key].item()) for key in ("code_sha256", "input_sha256"))
        self.assertEqual(inputs, dict(event=event, cv=cv, manifest=manifest, h2_definition=digest(H2)))
        files = ["missed_event/met_partb.py", *met.CODE_SHA256]
        self.assertEqual(code, {f"nd-unfolding/{name}": digest(ND / name) for name in files})

    def test_the_map_equals_numpys(self):
        path = self.bank.directory / "array.npy"
        table = np.arange(12, dtype=np.float32).reshape(3, 4)
        for array in (table[0], table, np.asfortranarray(table), table.astype(">f8"), table.astype(np.int64)):
            for version in ((1, 0), (2, 0)):
                with path.open("wb") as f:
                    np.lib.format.write_array(f, array, version=version)
                age([path])
                ours = met.map_original(path)
                got = ours.tobytes("A")
                self.assertEqual(path.stat().st_atime_ns, ATIME)  # not when its pages are read either
                numpys = np.load(path, mmap_mode="r", allow_pickle=False)
                self.assertIs(type(ours), type(numpys))
                self.assertEqual((ours.dtype, ours.shape, ours.strides, ours.offset, ours.mode, ours.flags.writeable),
                                 (numpys.dtype, numpys.shape, numpys.strides, numpys.offset, numpys.mode, False))
                self.assertEqual(ours.flags.f_contiguous, numpys.flags.f_contiguous)
                self.assertEqual(got, numpys.tobytes("A"))
                np.testing.assert_array_equal(ours, array)

    def test_the_map_refuses_what_numpy_refuses(self):
        path = self.bank.directory / "array.npy"
        np.save(path, np.array([{}, 1], dtype=object), allow_pickle=True)
        objects = path.read_bytes()
        np.save(path, np.ones(9))
        for name, content in (("objects", objects), ("cut short", path.read_bytes()[:-8]), ("no header", b"x" * 200)):
            path.write_bytes(content)
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    np.load(path, mmap_mode="r", allow_pickle=False)
                with self.assertRaises(ValueError):
                    met.map_original(path)

    def test_a_new_process_checks_every_project_file_it_imports(self):
        # The tests above share one process, where the modules are loaded already.
        code = ("import sys, pathlib; sys.path.insert(0, sys.argv[1]); import met_partb as met\n"
                "rc = met.main(sys.argv[2:])\n"
                "nd = pathlib.Path(met.__file__).resolve().parents[1]\n"
                "files = [pathlib.Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)]\n"
                "print(rc, *sorted(str(f.relative_to(nd)) for f in files if nd in f.parents))")
        manifest = ND.parent / ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
                                "inputs-139-20261211/inputs-139.json")
        for name in met.bank_pins(manifest)[0]:  # the real names, which the made-up bank doesn't have
            for suffix in ("wt", "tdw"):
                (self.bank.bank / f"{name}_{suffix}.npy").touch()
        p = subprocess.run([sys.executable, "-B", "-c", code, str(Path(met.__file__).parent), str(self.bank.event),
                            str(self.bank.bank), str(manifest), str(H2), str(self.bank.output)],
                           capture_output=True, text=True, timeout=60)
        self.assertIn("SHA-256 mismatch for event.npz", p.stderr)
        rc, *files = p.stdout.split()
        self.assertEqual((rc, set(files) - {"missed_event/met_partb.py"}), ("1", set(met.CODE_SHA256)))


class ReaderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.grid = met.study_grid(H2)
        cls.base = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.base.cleanup)
        bank = Bank(cls.base.name, cls.grid)
        cls.bank = bank
        status, cls.log = bank.run()
        if status:
            raise AssertionError(cls.log)
        with np.load(bank.output, allow_pickle=False) as z:
            cls.product = {k: z[k] for k in z.files}

    def variation(self, name):
        return list(self.product["variations"]).index(name)

    def new_bank(self, seed=73):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Bank(tmp.name, self.grid, seed)

    def refused(self, bank, message):
        status, log = bank.run()
        self.assertEqual(status, 1, log)
        self.assertIn(message, log)
        self.assertFalse(bank.output.exists())
        self.assertEqual(list(bank.directory.glob(".partb.npz.*")), [])

    def test_equal_ratios(self):
        i = self.variation("FrAbs_pi_0")
        np.testing.assert_array_equal(self.product["B_u"][i], np.zeros(16))
        self.assertNotEqual(self.product["shift"][i, 0], 0)

    def test_planted_difference_and_flux(self):
        i = self.variation("FrAbs_N_0")
        # Central cross section 40/1 + 80/2 + 120/4. Only the first fine cell contributes B.
        denom = 110
        expected = np.zeros(16)
        expected[0] = 100 * 20 * (1.5 - .75) / denom
        np.testing.assert_allclose(self.product["B_u"][i], expected, atol=1e-12)
        shift = 100 * (5 + (19 - 21 / 2) * 3 / 4) / denom
        self.assertAlmostEqual(self.product["shift"][i, 0], shift)
        self.assertAlmostEqual(self.product["error_over_shift"][i, 0], expected[0] / shift)
        self.assertTrue(np.isnan(self.product["error_over_shift"][i, 1]))

    def test_the_docstring_lists_the_fields_of_the_output(self):
        rows = re.findall(r"^(\w+) +\(([\d, ]*)\) +(str|int64|float64) ", met.__doc__, re.M)
        listed = {name: (tuple(int(n) for n in shape.replace(",", " ").split()), kind) for name, shape, kind in rows}
        self.assertEqual(listed, {k: (v.shape, "str" if v.dtype.kind == "U" else str(v.dtype))
                                  for k, v in self.product.items()})
        self.assertEqual(self.product["schema"].item(), "met-partb/2")
        self.assertLess({"code_sha256", "input_sha256", "atime_moved"}, set(listed))

    def test_support_threshold(self):
        np.testing.assert_array_equal(self.product["detected_fine"][self.bank.first], [20, 20, 19])
        self.assertEqual(self.product["unsupported_missed_weight"][0], 63)
        self.assertAlmostEqual(self.product["unsupported_missed_percent"][0], 100 * 63 / 4 / 110)
        self.assertAlmostEqual(self.product["B_u"][self.variation("FrAbs_N_0"), 0], 100 * 15 / 110)

    def test_negative_varied_missed_sum_kept(self):
        i = self.variation("FrAbs_N_1")
        self.assertEqual(self.product["negative_missed"][i], 1)
        self.assertEqual(self.product["negative_tdw"][i], 20)
        self.assertEqual(self.product["negative_wt"][i], 0)
        self.assertAlmostEqual(self.product["B_u"][i, 0], 100 * 40 * 1.5 / 2 / 110)

    def test_nonfinite_and_alignment_counts(self):
        i = self.variation("FrAbs_pi_1")
        self.assertEqual(self.product["nonfinite_wt"][i], 2)
        self.assertEqual(self.product["nonfinite_tdw"][i], 2)
        self.assertEqual(self.product["negative_wt"][i], 0)
        self.assertAlmostEqual(self.product["B_u"][i, 0], -100 / 110)
        self.assertIn("FrAbs_pi_1:", self.log)
        self.assertEqual(self.product["sentinel_rows"], 1)
        self.assertEqual(self.product["mc_rows"], self.bank.wt.size)
        self.assertEqual(self.product["event_off_grid"], 1)
        self.assertEqual(self.product["truth_off_grid"], 2)

    def test_zero_controls_and_declaration(self):
        self.assertEqual(self.product["declaration_sha256"].item(), met.DECLARATION_SHA256)
        np.testing.assert_array_equal(self.product["zero_parameters"], met.ZERO_PARAMETERS)
        np.testing.assert_array_equal(self.product["zero_variations"], met.ZERO_VARIATIONS)
        for name in met.ZERO_VARIATIONS:
            i = self.variation(name)
            self.assertTrue(np.all(self.product["B_u"][i] == 0))
            self.assertTrue(np.all(self.product["var_B_u"][i] == 0))
        self.assertLess(self.product["zero_control_max"], 1e-4)

    def test_failed_zero_control_has_no_product(self):
        bank = self.new_bank()
        wt = bank.wt.copy()
        wt[0] *= 2
        bank.save_weight("MaNCEL_0", "wt", wt)
        bank.write_manifest()
        self.refused(bank, "zero variations FAIL")

    def test_no_early_readout(self):
        # Accept only the known status, control, count and time lines.
        lines = self.log.splitlines()
        self.assertEqual(len(lines), len(NAMES) + 8)
        self.assertRegex(lines[0], r"^alignment PASS: \d+ event rows, \d+ sentinel rows, \d+ other differences$")
        self.assertRegex(lines[1], r"^off grid: \d+ truth-selected event rows, \d+ truth-array rows$")
        for line, label in zip(lines[2:6] + lines[-2:-1], (
                "event completeness", "central proxy event weights", "central proxy fine totals",
                "central proxy grid total", "zero variations")):
            self.assertRegex(line, rf"^{label} PASS: largest deviation [0-9.e+\-]+$")
        for line, name in zip(lines[6:-2], NAMES):
            self.assertRegex(line, rf"^{re.escape(name)}: \d+\.\d+s, nonfinite_wt=\d+, nonfinite_tdw=\d+, "
                                   r"negative_wt=\d+, negative_tdw=\d+, negative_missed=\d+, "
                                   r"variance_fallback=\d+$")
        self.assertRegex(lines[-1], r"^Part B PASS: 67 variations, 16 reporting cells, \d+\.\d+s$")

    def test_fully_detected_cells_in_the_real_precision(self):
        # The real event file has 64-bit weights and the bank has 32-bit ones.
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        bank = Bank(tmp.name, self.grid, real_precision=True)
        full = bank.groups >= met.N_CELLS + 2
        self.assertEqual(np.count_nonzero(full), 25 * FULL_CELLS)
        rounding = [np.sum(bank.wt[bank.groups == g] - bank.wt[bank.groups == g].astype(np.float32))
                    for g in np.unique(bank.groups[full])]
        self.assertGreater(max(rounding), 0)    # both signs, so neither side may be larger by chance
        self.assertLess(min(rounding), 0)
        status, log = bank.run()
        self.assertEqual(status, 0, log)
        with np.load(bank.output, allow_pickle=False) as z:
            i = list(z["variations"]).index("FrAbs_N_0")
            self.assertGreater(z["shift"][i, 1], 1)          # the cells do change
            self.assertLess(abs(z["B_u"][i, 1]), 1e-10)      # and add no transfer error
            self.assertLess(z["var_B_u"][i, 1], 1e-10)

    def test_completeness_stops(self):
        bank = self.new_bank()
        bank.wt[20] += .08  # Change one missed event while the truth proxy still closes.
        bank.write_event()
        bank.save_weight(met.PROXY, "wt", bank.wt)
        bank.write_manifest()
        self.refused(bank, "event completeness FAIL")

    def test_proxy_event_weight_stops(self):
        bank = self.new_bank()
        wt = bank.wt.copy()
        wt[0] *= 1 + 2e-7
        bank.save_weight(met.PROXY, "wt", wt)
        bank.write_manifest()
        self.refused(bank, "central proxy event weights FAIL")

    def change_proxy(self, bank, change):
        truth = bank.wt.copy()
        change(truth)
        for name in met.ZERO_VARIATIONS:
            bank.save_weight(name, "tdw", truth[bank.order])
        bank.proxy_sha = bank.pins[f"{met.PROXY}_tdw.npy"]
        bank.write_manifest()

    def test_proxy_fine_total_stops(self):
        bank = self.new_bank()

        def move_weight(wt):
            wt[0] += .08                        # 0.2% in the first fine cell
            wt[40] -= .08                       # no whole-grid difference

        self.change_proxy(bank, move_weight)
        self.refused(bank, "central proxy fine totals FAIL")

    def test_proxy_whole_grid_total_stops(self):
        bank = self.new_bank()
        self.change_proxy(bank, lambda wt: np.multiply(wt, 1.00001, out=wt))
        self.refused(bank, "central proxy grid total FAIL")

    def test_proxy_hashes_stop(self):
        bank = self.new_bank()
        bank.pins["NormNCRES_1_tdw.npy"] = "1" * 64
        bank.write_manifest()
        self.refused(bank, "central truth proxy hashes disagree")

    def test_truth_row_permutation(self):
        bank = self.new_bank(seed=61)
        self.assertFalse(np.array_equal(bank.order, self.bank.order))
        status, log = bank.run()
        self.assertEqual(status, 0, log)
        with np.load(bank.output, allow_pickle=False) as z:
            for field in set(self.product) - {"input_sha256"}:
                np.testing.assert_array_equal(z[field], self.product[field], err_msg=field)
        self.assertAlmostEqual(self.product["B_u"][self.variation("FrAbs_N_0"), 0], 100 * 15 / 110)

    def test_file_hash_checked_before_use(self):
        bank = self.new_bank()
        path = bank.bank / "FrAbs_N_0_tdw.npy"
        with path.open("ab") as stream:
            stream.write(b"changed")
        self.refused(bank, "SHA-256 mismatch for FrAbs_N_0_tdw.npy")

    def test_wrong_variation_shape_refused(self):
        bank = self.new_bank()
        bank.save_weight("FrAbs_N_0", "tdw", bank.wt[:, None])
        bank.write_manifest()
        self.refused(bank, "FrAbs_N_0_tdw.npy must be a numeric array of shape")

    def test_alignment_refuses_non_sentinel_difference(self):
        bank = self.new_bank()
        with np.load(bank.cv, allow_pickle=False) as z:
            cv = {k: z[k] for k in z.files}
        cv["MCgen"][0, 0] += .01
        np.savez(bank.cv, **cv)
        self.refused(bank, "alignment FAIL: 1 other differences")

    def test_overwrite_refused_at_publication(self):
        bank = self.new_bank()
        bank.output.write_bytes(b"existing product")
        with self.assertRaises(FileExistsError):
            met.write_product(bank.output, self.product)
        self.assertEqual(bank.output.read_bytes(), b"existing product")
        self.assertEqual(list(bank.directory.glob(".partb.npz.*")), [])

    def test_the_output_is_linked_when_it_is_complete_and_on_disk(self):
        bank, real_link, real_sync, synced, linked = self.new_bank(), os.link, os.fsync, {}, []

        def sync(fd):
            real_sync(fd)
            synced[os.fstat(fd).st_ino] = os.fstat(fd).st_size

        def link(temp, target):
            self.assertEqual((temp.parent, target), (bank.output.parent, bank.output))
            self.assertEqual(synced, {temp.stat().st_ino: temp.stat().st_size})
            with np.load(temp, allow_pickle=False) as z:
                self.assertEqual(set(z.files), set(self.product))
            linked.append(temp)
            real_link(temp, target)
        renamed = AssertionError("published with a rename")
        with patch.object(os, "fsync", sync), patch.object(os, "link", link), \
                patch.object(os, "rename", side_effect=renamed), patch.object(os, "replace", side_effect=renamed):
            status, log = bank.run()
        self.assertEqual((status, len(linked)), (0, 1), log)
        self.assertEqual((linked[0].exists(), bank.output.stat().st_nlink), (False, 1))
        source = Path(met.__file__).read_text()
        for word in ("renameat", "renamex", "ctypes", "os.rename", "os.replace", ".rename(", "shutil"):
            self.assertNotIn(word, source)

    def test_an_existing_output_stops_the_job_and_keeps_its_bytes(self):
        bank, real = self.new_bank(), os.link

        def link(temp, target):  # something else writes the output just before the link
            target.write_bytes(b"another product")
            real(temp, target)
        for late in (False, True):
            if not late:
                bank.output.write_bytes(b"another product")
            with self.subTest(late=late), patch.object(os, "link", link if late else real):
                status, log = bank.run()
                self.assertEqual(status, 1, log)
                self.assertIn("File exists" if late else "output already exists", log)
                self.assertEqual(bank.output.read_bytes(), b"another product")
                self.assertEqual(list(bank.directory.glob(".partb.npz.*")), [])
            bank.output.unlink()

    def test_a_failing_link_ends_with_an_error_and_no_output(self):
        bank = self.new_bank()
        for code in (errno.EPERM, errno.EINVAL):
            with self.subTest(code=code), patch.object(os, "link", side_effect=OSError(code, os.strerror(code))):
                self.refused(bank, os.strerror(code))

    def test_variation_counts(self):
        # Count from the pinned list, never by scanning the directory.
        for count in (66, 68):
            with self.subTest(count=count):
                bank = self.new_bank()
                if count == 66:
                    del bank.pins["FrAbs_N_1_tdw.npy"]
                else:
                    extra = bank.pins["FrAbs_N_1_tdw.npy"]
                    bank.pins["New_0_tdw.npy"] = extra
                    bank.pins["New_0_wt.npy"] = extra
                bank.write_manifest()
                self.refused(bank, f"expected 67 variations, found {count}")


class FormulaTests(unittest.TestCase):
    def test_negative_central_missed_stops(self):
        with self.assertRaisesRegex(ValueError, "negative central truth or missed sum"):
            met.central_missed(np.array([2., 1.]), np.ones(2))
        np.testing.assert_array_equal(met.central_missed(np.array([1. + 1e-10, 1. - 1e-10]),
                                                        np.ones(2)), [0, 0])

    def test_combine_parameters_and_correlated_errors(self):
        p = np.array(["FrAbs_N", "FrAbs_N", "FrAbs_pi", "FrAbs_pi", "2p2h", "2p2h", "2p2h"])
        b = np.array([3., 4., -12., 5., 3., -6., 9.])[:, None]
        v = np.array([1., 4., 9., 16., 1., 4., 9.])[:, None]
        result = met.combine(p, b, v)
        squared = (9 + 16) / 2 + (144 + 25) / 2 + (9 + 36 + 81) / 3
        noise = (1 + 4) / 2 + (9 + 16) / 2 + (1 + 4 + 9) / 3
        np.testing.assert_allclose(result["B_tot_raw"], np.sqrt(squared))
        np.testing.assert_allclose(result["B_tot"], np.sqrt(squared - noise))
        expected_se = ((3 + 8) / 2 + (36 + 20) / 2 + (3 + 12 + 27) / 3) / np.sqrt(squared)
        np.testing.assert_allclose(result["B_tot_se"], expected_se)
        np.testing.assert_allclose(result["B_tot_half_width"], 2.95 * expected_se)
        zero = met.combine(p, np.zeros_like(b), v)
        np.testing.assert_allclose(zero["B_tot_se"], np.sqrt(noise))
        np.testing.assert_array_equal(zero["B_tot"], 0)

    def test_variance_fallback(self):
        # One negative square difference and one negative residual difference.
        df, tf = np.array([0, 1, -1, -1]), np.array([0, 0, 1, 1])
        dw, tw = np.array([2., 1., 0., 0.]), np.array([1.5, 1.5, 1., 1.])
        dv, tv = np.array([7., 4., 0., 0.]), np.array([2., 2., 3., 3.])
        with patch.multiple(met, N_FINE=2, N_ROWS=4):
            d, t = met.sample(df, dw), met.sample(tf, tw)
            dm, tm = met.varied_moments(d, dv), met.varied_moments(t, tv)
            missed = t.total - d.total
            supported = np.ones(2, dtype=bool)
            _, rm = met.ratios(d.total, missed, dm[0], tm[0] - dm[0], supported)
            var, fallback = met.missed_variance(d, t, dm, tm, tv, missed, rm, supported)
        self.assertEqual(fallback, 2)
        np.testing.assert_allclose(var, [2 * (2 + 3 * 1.5) ** 2, 2 * (3 - 2) ** 2])

    def repeated_null(self):
        rng = np.random.default_rng(861573)
        trials, nd, nm = 2600, 45, 35
        labels = np.repeat(np.arange(trials), nd + nm)
        is_detected = np.tile(np.arange(nd + nm) < nd, trials)
        detected_flat = np.where(is_detected, labels, -1)
        central = rng.uniform(.6, 1.4, labels.size)
        noise = rng.normal(0, np.where(is_detected, .42, .61))
        varied = 1.1 * central + noise
        wt = np.where(is_detected, varied, central)
        with patch.multiple(met, N_FINE=trials, N_CELLS=trials, N_ROWS=labels.size):
            detected = met.sample(detected_flat, central)
            truth = met.sample(labels, central)
            missed = met.central_missed(detected.total, truth.total)
            supported = np.full(trials, True)
            with patch.object(met, "weight_map", side_effect=[wt, varied]):
                b, v, _, counts = met.evaluate(None, None, "null", detected, truth, missed,
                                               supported, np.ones(trials), truth.total, np.arange(trials))
        self.assertEqual(counts["variance_fallback"], 0)
        return b, v

    def test_variance_repeated_samples(self):
        b, v = self.repeated_null()
        self.assertAlmostEqual(v.mean() / b.var(ddof=1), 1., delta=.1)

    def test_null_noise_subtraction(self):
        b, v = self.repeated_null()
        combined = met.combine(np.repeat("null", b.size), b[:, None], v[:, None])
        self.assertGreater(combined["B_tot_raw"][0], 1.)
        self.assertLess(combined["B_tot"][0], .25 * combined["B_tot_raw"][0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
