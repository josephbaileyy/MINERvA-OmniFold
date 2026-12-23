"""Tests for records.py using synthetic queues and a fixed clock. Written by a Codex task to our specification, 2026-12-23."""
import contextlib
import hashlib
import io
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import records  # noqa: E402


CLASSES = ("D256", "D128", "D64", "B0")
NOW = 10_000
CANARY = "0.12345678"


def counts(**changes):
    return dict.fromkeys(CLASSES, 0) | changes


def smoke(peak=24, hours=0):
    rows = {}
    for group, seconds, path in zip(CLASSES, (80, 60, 40, 20), ("z", "a", "z", "b")):
        rows[f"{group}_s"] = {
            "started": True, "cut_off": False, "result": "product",
            "seconds": seconds, "peak_gib": peak, "overlap_path": path,
        }
    rows["D128_s"]["result"] = "refused"
    rows["D128_s"]["overlap_path"] = None
    return {"stage": "smoke", "stop": [], "node_hours": hours, "rows": rows}


class FilesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.write("smoke/began", "8200")
        self.write("main/began", "8200")
        self.write("smoke/records.json", json.dumps(smoke(peak=16)))
        self.manifest = self.root / "k1/SHA256SUMS"

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def entry(self, row, name=None):
        return row, self.root / "products" / f"{name or row}.npz"

    def queue(self, entries, name="queue"):
        self.write(f"queue/{name}.tsv", "".join(
            f"{row}\t--out\t{path}\t--example\tvalue\n" for row, path in entries
        ))

    def todo_file(self, stage, entries):
        self.write(f"{stage}/todo.tsv", "".join(f"{row}\t{path}\n" for row, path in entries))

    def read_todo(self, stage):
        return (self.root / stage / "todo.tsv").read_text().splitlines()

    def product(self, path, overlap_path="chosen"):
        path.parent.mkdir(parents=True, exist_ok=True)
        meta = {"overlap_path": "wrong", "number": float(CANARY), "secret": CANARY}
        meta["refinement"] = {"identity": {"overlap_path": overlap_path, "secret": CANARY}}
        np.savez(path, meta=json.dumps(meta), array=np.array([float(CANARY)]))
        return path

    def refusal(self, path):
        return self.write(f"{path}.refused.json", '{"reason": "synthetic refusal"}\n')

    def row_files(self, stage, row, **changes):
        files = {
            "start": " 9900\n", "end": " 9975\n", "rc": " 0\n", "cpus": " 2,4\n",
            "time": "Unrelated line\n\tMaximum resident set size (kbytes): 17301504\n",
            "stdout": CANARY, "stderr": CANARY,
        }
        files.update(changes)
        for name, value in files.items():
            if value is not None:
                self.write(f"{stage}/rows/{row}/{name}", value)

    def end(self, stage, nodes=2):
        printed = io.StringIO()
        with patch.object(records.time, "time", return_value=NOW), contextlib.redirect_stdout(printed):
            code = records.end(self.root, stage, nodes)
        doc = json.loads((self.root / stage / "records.json").read_text())
        return code, doc, printed.getvalue()

    def test_todo_queue_selection_filtering_and_order(self):
        ids = ("B0_first", "D64_z", "D128_z", "D256_z", "D256_a",
               "D64_a", "D128_a", "B0_last", "D256_done", "D128_refused")
        entries = dict(self.entry(row) for row in ids)
        self.queue(list(entries.items()))
        smoke_rows = [self.entry("B0_smoke"), self.entry("D64_smoke")]
        self.queue(smoke_rows, "smoke")
        self.product(entries["D256_done"])
        self.refusal(entries["D128_refused"])
        expected = ("D256_z", "D256_a", "D128_z", "D128_a",
                    "D64_z", "D64_a", "B0_first", "B0_last")
        for stage, todo in [
            ("main", [(row, entries[row]) for row in expected]),
            ("redo", [(row, entries[row]) for row in expected]),
            ("smoke", smoke_rows[::-1]),
        ]:
            with self.subTest(stage=stage), contextlib.redirect_stdout(io.StringIO()) as printed:
                (self.root / stage).mkdir(exist_ok=True)
                self.assertEqual(records.todo(self.root, stage), 0)
                self.assertEqual(self.read_todo(stage), [f"{row}\t{path}" for row, path in todo])
                self.assertEqual(printed.getvalue(), f"{len(todo)} rows to run\n")

    def test_todo_rejects_product_and_refusal(self):
        row, path = self.entry("D64_both")
        self.queue([(row, path)])
        self.product(path)
        self.refusal(path)
        with self.assertRaisesRegex(SystemExit, "STOP .* has a product and a refusal"):
            records.todo(self.root, "main")
        self.assertFalse((self.root / "main/todo.tsv").exists())

    def test_end_all_row_fields_and_no_leaks(self):
        entries = dict(self.entry(f"D256_{name}") for name in
                       ("product", "refused", "absent", "cut", "failed", "no_time"))
        path = self.product(entries["D256_product"], "chosen")
        # The refusal need not contain metadata that end can parse.
        self.write(f'{entries["D256_refused"]}.refused.json', "refusal without JSON")
        self.todo_file("smoke", list(entries.items()))
        self.queue([("D256_product", path)])
        changes = {
            "product": {}, "refused": {"rc": "9"},
            "cut": {"end": None, "rc": None, "cpus": None},
            "failed": {"rc": "7", "time": "Maximum resident set size (kbytes): 12943872\n"},
            "no_time": {"time": None},
        }
        for name, files in changes.items():
            self.row_files("smoke", f"D256_{name}", **files)

        row = dict(started=True, cut_off=False, exit_code=0, result=None,
                   cpus="2,4", seconds=75, peak_gib=16.5, overlap_path=None)
        code, doc, printed = self.end("smoke")
        self.assertEqual(code, 1)
        self.assertEqual(doc, {
            "schema": "c2-dev-records/1", "stage": "smoke", "stop": [], "node_hours": 1.0,
            "rows": {
                "D256_product": row | dict(result="product", overlap_path="chosen"),
                "D256_refused": row | dict(result="refused", exit_code=9),
                "D256_absent": {"started": False},
                "D256_cut": row | dict(cut_off=True, exit_code=None, seconds=100, cpus=None),
                "D256_failed": row | dict(exit_code=7, peak_gib=12.34),
                "D256_no_time": row | dict(peak_gib=None),
            },
        })
        self.assertEqual(printed, "2 of 6 rows have a result, 3 were cut off or failed, 1 did not start\n"
                                  "largest peak 16.5 GiB\n")
        self.assertNotIn(CANARY, printed)
        self.assertNotIn(CANARY, (self.root / "smoke/records.json").read_text())
        self.assertFalse(self.manifest.exists())

    def test_end_started_directory_without_start_file(self):
        row, path = self.entry("D64_early")
        self.todo_file("smoke", [(row, path)])
        self.row_files("smoke", row, start=None, end=None, rc=None, time="unrecognized")
        code, doc, _ = self.end("smoke")
        self.assertEqual(code, 1)
        self.assertEqual(doc["rows"][row], dict(
            started=True, cut_off=False, exit_code=None, result=None,
            cpus="2,4", seconds=None, peak_gib=None, overlap_path=None,
        ))

    def test_end_stop_wins_with_and_without_missing_rows(self):
        row, path = self.entry("D256_stop")
        entries = [(row, path)]
        self.queue(entries)
        self.todo_file("main", entries)
        self.write("main/STOP", "first reason\nsecond reason\n")
        for complete in (False, True):
            with self.subTest(complete=complete):
                if complete:
                    self.product(path)
                    self.row_files("main", row)
                code, doc, printed = self.end("main")
                self.assertEqual(code, 3)
                self.assertEqual(doc["stop"], ["first reason", "second reason"])
                self.assertIn("STOP first reason\nSTOP second reason\n", printed)
                self.assertFalse(self.manifest.exists())

    def test_end_main_missing_row_does_not_write_manifest(self):
        entries = [self.entry("D64_missing")]
        self.queue(entries)
        self.todo_file("main", entries)
        self.assertEqual(self.end("main")[0], 1)
        self.assertFalse(self.manifest.exists())

    def test_end_complete_smoke_does_not_write_manifest(self):
        row, path = self.entry("B0_ready")
        self.queue([(row, path)])
        self.todo_file("smoke", [(row, path)])
        self.product(path)
        self.row_files("smoke", row)
        self.assertEqual(self.end("smoke")[0], 0)
        self.assertFalse(self.manifest.exists())

    def check_manifest(self, files):
        expected = []
        for path in sorted(files):
            relative = path.relative_to(self.root)
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            expected.append(f"{sha}  {relative}\n")
        self.assertEqual(self.manifest.read_text(), "".join(expected))
        self.assertFalse((self.root / "k1/part").exists())

    def test_end_manifest_includes_preexisting_results_in_path_order(self):
        row, path = self.entry("D256_now", "z-product")
        prior_row, prior_path = self.entry("D64_before", "a-refusal")
        self.queue([(row, path), (prior_row, prior_path)])
        self.todo_file("main", [(row, path)])
        files = [self.product(path), self.refusal(prior_path)]
        self.row_files("main", row)
        code, _, printed = self.end("main")
        self.assertEqual(code, 0)
        self.assertIn("K1 COMPLETE: 2 rows\n", printed)
        self.check_manifest(files)

    def test_end_empty_todo_writes_whole_queue_manifest(self):
        totals = (60, 60, 60, 20)
        entries = [self.entry(f"{group}_{i:02}") for group, n in zip(CLASSES, totals)
                   for i in range(n)]
        self.queue(entries)
        files = [self.refusal(path) for _, path in entries]
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(records.todo(self.root, "main"), 0)
        self.assertEqual(self.read_todo("main"), [])
        code, doc, printed = self.end("main")
        self.assertEqual(code, 0)
        self.assertEqual(doc["rows"], {})
        self.assertIn("K1 COMPLETE: 200 rows\n", printed)
        self.check_manifest(files)

    def test_end_complete_stage_with_missing_row_elsewhere_in_queue(self):
        row, path = self.entry("D64_ready")
        self.queue([(row, path), self.entry("D64_missing")])
        self.todo_file("main", [(row, path)])
        self.product(path)
        self.row_files("main", row)
        code, _, printed = self.end("main")
        self.assertEqual(code, 1)
        self.assertIn("K1 NOT COMPLETE: 1 rows of the queue have no result\n", printed)
        self.assertFalse(self.manifest.exists())

    def test_end_peak_above_equal_and_below_smoke(self):
        row, path = self.entry("D256_mem")
        self.todo_file("main", [(row, path)])
        for peak, warning in ((17, True), (16, False), (15, False)):
            with self.subTest(peak=peak):
                self.row_files("main", row, time=f"Maximum resident set size (kbytes): {peak * 2**20}")
                code, _, printed = self.end("main")
                self.assertEqual(code, 1)
                suffix = ", ABOVE the smoke's 16 GiB, from which the lanes were computed" if warning else ""
                self.assertEqual(printed.splitlines()[1], f"largest peak {float(peak)} GiB{suffix}")

    def cli(self, *args):
        call = subprocess.run([sys.executable, "-B", records.__file__, *map(str, args)],
                              cwd=self.root, capture_output=True, text=True, timeout=10)
        self.assertEqual(call.returncode, 0, call.stdout + call.stderr)
        self.assertEqual(call.stderr, "")
        return call.stdout

    def test_main_todo_end_and_plan(self):
        row, path = self.entry("D64_cli")
        self.queue([(row, path)], "smoke")
        self.assertEqual(self.cli("todo", self.root, "smoke"), "1 rows to run\n")
        self.assertEqual(self.read_todo("smoke"), [f"{row}\t{path}"])
        # No product load here so the CLI itself does not need to import numpy.
        self.refusal(path)
        self.row_files("smoke", row)
        self.assertIn("1 of 1 rows have a result", self.cli("end", self.root, "smoke", 2))
        report = self.write("synthetic.json", json.dumps(smoke()))
        plan = json.loads(self.cli("plan", report))
        self.assertEqual(plan, {
            "rows": 196, "lanes": 8, "reserve_s": 240, "rows_that_can_start": 196,
            "the_same_if_rows_take_twice_as_long": 196, "price_node_h": 0.76,
            "largest_peak_gib": 24, "overlap_paths": ["None", "z"],
        })
        earlier = self.write("earlier.json", json.dumps({"rows": {"B0_s": {"result": None}}}))
        self.assertEqual(json.loads(self.cli("plan", report, earlier))["rows"], 1)


def slow_start(seconds, n_rows, lanes, usable):
    free = [0] * lanes
    started = 0
    for group in CLASSES:
        for _ in range(n_rows[group]):
            lane = min(range(lanes), key=free.__getitem__)
            if free[lane] > usable:
                return started
            free[lane] += seconds[group]
            started += 1
    return started


class PlanTest(unittest.TestCase):
    def test_can_start_matches_plain_simulation(self):
        rng = random.Random(2947)
        cases = [
            (dict(zip(CLASSES, (8, 4, 2, 1))), dict.fromkeys(CLASSES, 3), 1, 12),
            (dict.fromkeys(CLASSES, 5), counts(D256=9), 2, 10),
            (dict.fromkeys(CLASSES, 0), dict.fromkeys(CLASSES, 4), 3, 0),
            (dict.fromkeys(CLASSES, 1), counts(D256=1), 1, -1),
            (dict.fromkeys(CLASSES, 5), counts(), 8, 5),
        ]
        for _ in range(250):
            cases.append(({g: rng.randrange(61) / 2 for g in CLASSES},
                          {g: rng.randrange(16) for g in CLASSES},
                          rng.randint(1, 12), rng.randrange(-2, 301) / 2))
        for seconds, n_rows, lanes, usable in cases:
            with self.subTest(seconds=seconds, n_rows=n_rows, lanes=lanes, usable=usable):
                expected = slow_start(seconds, n_rows, lanes, usable)
                self.assertEqual(records.can_start(seconds, n_rows, lanes, usable), expected)

    def test_plan_lane_boundaries_and_peak_cap(self):
        for lanes in range(4, 9):
            boundary = 192 / lanes
            for peak, expected in (
                (math.nextafter(boundary, 0), lanes),
                (boundary, lanes),
                (math.nextafter(boundary, math.inf), lanes - 1),
            ):
                with self.subTest(peak=peak, lanes=lanes):
                    if peak > 48:
                        with self.assertRaisesRegex(SystemExit, "a row needs"):
                            records.plan(smoke(peak), counts())
                    else:
                        plan = records.plan(smoke(peak), counts())
                        self.assertEqual(plan["lanes"], expected)
                        self.assertEqual(plan["largest_peak_gib"], peak)
        self.assertEqual(records.plan(smoke(peak=12), counts())["lanes"], 8)

    def test_plan_budget_boundary_and_used_override(self):
        doc = smoke(peak=48, hours=11.15)
        n_rows = counts(D256=15, D128=10)  # 3600 doubled row-seconds / 4 lanes
        self.assertEqual(records.plan(doc, n_rows)["price_node_h"], 0.25)
        above = math.nextafter(11.15, math.inf)
        with self.assertRaisesRegex(SystemExit, "more than 11.4"):
            records.plan(smoke(peak=48, hours=above), n_rows)
        with self.assertRaisesRegex(SystemExit, "more than 11.4"):
            records.plan(doc, n_rows, used=above)
        self.assertEqual(records.plan(smoke(peak=48, hours=99), n_rows, used=0)["price_node_h"], 0.25)
        self.assertEqual(records.plan(doc, n_rows, used=11.15)["price_node_h"], 0.25)

    def test_plan_reserve_and_both_start_counts(self):
        doc = smoke(peak=48)
        n_rows = counts(D256=60)
        for limit, fast, slow in ((600, 16, 8), (599, 12, 8)):
            with self.subTest(limit=limit):
                self.assertEqual(records.plan(doc, n_rows, nodes=1, limit_s=limit), {
                    "rows": 60, "lanes": 4, "reserve_s": 240, "rows_that_can_start": fast,
                    "the_same_if_rows_take_twice_as_long": slow, "price_node_h": 0.67,
                    "largest_peak_gib": 48, "overlap_paths": ["None", "z"],
                })
        self.assertEqual(records.plan(doc, n_rows, nodes=2, limit_s=600)["rows_that_can_start"], 32)
        doc["rows"]["D256_s"]["seconds"] = 121
        self.assertEqual(records.plan(doc, n_rows)["reserve_s"], 242)

    def test_plan_redo_uses_last_rows_and_all_stages_for_maxima(self):
        for max_stage in range(3):
            with self.subTest(max_stage=max_stage):
                doc = smoke(peak=12)
                old = {"rows": {
                    "D256_s": {"result": None, "peak_gib": 18, "seconds": 100},
                    "D128_old": {"result": None},
                }}
                last = {"rows": {
                    "D256_s": {"result": "product", "peak_gib": 20, "seconds": 105},
                    "D64_refused": {"result": "refused"},
                    "D64_retry": {"result": None, "cut_off": True, "seconds": 50},
                    "B0_retry": {"started": False},
                }}
                (doc, old, last)[max_stage]["rows"]["D256_s"].update(peak_gib=40, seconds=300)
                plan = records.plan(doc, counts(D128=50), earlier=[old, last], used=0.5)
                self.assertEqual(plan, {
                    "rows": 2, "lanes": 4, "reserve_s": 600, "rows_that_can_start": 2,
                    "the_same_if_rows_take_twice_as_long": 2, "price_node_h": 0.01,
                    "largest_peak_gib": 40, "overlap_paths": ["None", "z"],
                })

    def test_plan_redo_rejects_large_peak_in_prior_stage(self):
        old = {"rows": {"D256_s": {"result": "product", "peak_gib": 49}}}
        last = {"rows": {"D256_s": {"result": "product", "peak_gib": 12}}}
        with self.assertRaisesRegex(SystemExit, "a row needs 49 GiB"):
            records.plan(smoke(), counts(), earlier=[old, last], used=0)

    def test_plan_rejects_incomplete_smoke(self):
        variants = [("wrong stage", smoke() | {"stage": "main"}),
                    ("stop", smoke() | {"stop": ["reason"]})]
        doc = smoke()
        del doc["rows"]["D64_s"]
        variants.append(("missing row", doc))
        doc = smoke()
        doc["rows"]["D128_duplicate"] = doc["rows"].pop("D64_s")
        variants.append(("missing class and duplicate", doc))
        doc = smoke()
        doc["rows"]["D128_extra"] = doc["rows"]["D128_s"].copy()
        variants.append(("extra row", doc))
        for field, value in (("result", None), ("seconds", None), ("seconds", 0),
                             ("peak_gib", None), ("peak_gib", 0)):
            doc = smoke()
            doc["rows"]["D64_s"][field] = value
            variants.append((f"{field}={value}", doc))
        doc = smoke()
        doc["rows"]["D256_s"] = {"started": False}
        variants.append(("not started", doc))
        for case, doc in variants:
            with self.subTest(case=case), self.assertRaisesRegex(SystemExit, "smoke is not complete"):
                records.plan(doc, counts(D64=1))

    def test_plan_rejects_cut_off_smoke_with_product(self):
        doc = smoke()
        doc["rows"]["D256_s"].update(cut_off=True, seconds=100)
        with self.assertRaisesRegex(SystemExit, "smoke is not complete"):
            records.plan(doc, counts(D256=1))


if __name__ == "__main__":
    unittest.main()
