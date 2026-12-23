"""Tests of exit_codes.py on made-up fetch outputs.   python3 -B tests/test_exit_codes.py"""
import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import exit_codes as ec  # noqa: E402
import records  # noqa: E402

ROWS = [line.split("\t")[0] for line in ec.QUEUE.read_text().splitlines()]
SMOKE = [line.split("\t")[0] for line in (PKG / "queue/smoke.tsv").read_text().splitlines()]
REST = [r for r in ROWS if r not in SMOKE]


def ran(result="product", code=0):
    return {"started": True, "cut_off": code is None, "exit_code": code, "result": result, "cpus": "n 128", "seconds": 9, "peak_gib": 1.0, "overlap_path": None}


def printed(stage, rows, name=None, spoil=lambda b: b, **more):
    body = (json.dumps({"schema": "c2-dev-records/1", "stage": stage, "stop": [], "node_hours": 0.1, "rows": rows, **more}, indent=1) + "\n").encode()
    head = f"host=x\n== FILE logs/{stage}-1.out sha256={'0' * 64} bytes=3\nab\n\n== END logs/{stage}-1.out\n== FILE {name or stage}/records.json sha256={hashlib.sha256(body).hexdigest()} bytes={len(body)}\n"
    return head.encode() + spoil(body) + f"\n== END {stage}/records.json\nend=x rc=0\n".encode()


class ExitCodes(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.top = Path(d.name)
        self.smoke, self.main = {r: ran() for r in SMOKE}, {r: ran() for r in REST}

    def run_(self, *outs, queue=ec.QUEUE):
        paths = []
        for i, raw in enumerate(outs):
            paths.append(self.top / f"{i}.txt")
            paths[-1].write_bytes(raw)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            rc = ec.main([str(p) for p in paths], queue)
        return rc, said.getvalue(), [line[9:] for line in said.getvalue().splitlines() if line.startswith("TO CLEAR ")]

    def two(self):
        return printed("smoke", self.smoke), printed("main", self.main)

    def test_nothing_to_clear(self):
        self.main[REST[5]] = ran("refused", 1)
        rc, said, listed = self.run_(*self.two())
        self.assertEqual((rc, listed), (0, []), said)
        self.assertIn("NOTHING TO CLEAR: each of the 200 rows", said)
        self.assertIn("196 rows, 195 products, 1 refusals, 0 without a result", said)
        self.assertIn(hashlib.sha256(ec.QUEUE.read_bytes()).hexdigest(), said)

    def test_a_product_with_a_bad_or_missing_exit_code(self):
        for code, word in ((1, "1"), (2, "2"), (137, "137"), (-9, "-9"), (None, "missing")):
            for stage, rows, row in (("smoke", self.smoke, SMOKE[2]), ("main", self.main, REST[70])):
                rows[row] = ran(code=code)
                rc, said, listed = self.run_(*self.two())
                self.assertEqual((rc, listed), (1, [f"{row} {stage}: product, exit code {word}"]), said)
                self.assertNotIn("NOTHING", said)
                rows[row] = ran()

    def test_it_stays_listed_after_a_redo(self):
        """The case that K1 COMPLETE hides: the redo leaves the row out, because it has a product."""
        self.main[REST[0]], self.main[REST[1]], self.main[REST[2]] = ran(code=1), ran(None, None), {"started": False}
        rc, said, listed = self.run_(*self.two(), printed("redo1", {r: ran() for r in REST[1:3]}))
        self.assertEqual((rc, listed), (1, [f"{REST[0]} main: product, exit code 1"]), said)
        self.main[REST[0]] = ran()
        self.main[REST[3]] = ran(None, 1)                          # failed without a product, then ran again
        rc, said, listed = self.run_(*self.two(), printed("redo1", {r: ran() for r in REST[1:3]}), printed("redo2", {REST[3]: ran()}))
        self.assertEqual((rc, listed), (0, []), said)

    def test_a_refusal_with_another_exit_code(self):
        for code in (0, 2, None):
            self.main[REST[9]] = ran("refused", code)
            rc, said, listed = self.run_(*self.two())
            self.assertEqual((rc, len(listed)), (1, 1), said)
            self.assertIn("refused, exit code", listed[0])

    def test_two_results_or_none(self):
        self.main[REST[4]] = {"started": False}
        rc, _, listed = self.run_(*self.two())
        self.assertEqual((rc, listed), (1, [f"{REST[4]} -: no result in any stage's record"]))
        self.main[REST[4]] = ran()
        self.main[SMOKE[0]] = ran()
        rc, _, listed = self.run_(*self.two())
        self.assertEqual((rc, listed), (1, [f"{SMOKE[0]} main: a result here and in smoke"]))
        rc, _, listed = self.run_(printed("smoke", self.smoke))
        self.assertEqual((rc, len(listed)), (1, 196))

    def test_input_that_cannot_be_used(self):
        smoke, main = self.two()
        short = self.top / "queue.tsv"
        short.write_text("".join(line + "\n" for line in ec.QUEUE.read_text().splitlines()[:-1]))
        twice = self.top / "twice.tsv"
        lines = ec.QUEUE.read_text().splitlines()
        twice.write_text("\n".join([*lines[:-1], lines[0]]) + "\n")
        more = self.top / "more.tsv"
        more.write_text("\n".join([*lines, lines[0]]) + "\n")
        stray = {**self.main, "D64_c9_k1_s1": ran()}
        for case, outs, queue in (
                ("nothing", (), ec.QUEUE), ("order", (main, smoke), ec.QUEUE), ("a gap", (smoke, printed("redo1", self.main)), ec.QUEUE),
                ("changed", (smoke, printed("main", self.main, spoil=lambda b: b.replace(b'"exit_code": 0', b'"exit_code": 1', 1))), ec.QUEUE),
                ("cut short", (smoke, main[:-3000]), ec.QUEUE), ("no records", (smoke, b"STOP no job id\n"), ec.QUEUE), ("two records", (smoke, main + main), ec.QUEUE),
                ("another folder", (smoke, printed("main", self.main, name="redo1")), ec.QUEUE), ("schema", (smoke, printed("main", self.main, schema="x")), ec.QUEUE),
                ("a stray row", (smoke, printed("main", stray)), ec.QUEUE), ("199 rows", (smoke, main), short), ("a row twice", (smoke, main), twice), ("201 lines", (smoke, main), more)):
            rc, said, listed = self.run_(*outs, queue=queue)
            self.assertEqual((rc, listed, "UNUSABLE" in said), (2, [], True), (case, said))
            self.assertEqual("200 different rows" in said, queue != ec.QUEUE, (case, said))
        for bad in ({"result": "other"}, {"result": "other", "exit_code": None}, {"exit_code": "0"}, {"exit_code": False}, {"exit_code": 0.0}, {"started": 1}, {"started": False}):
            self.main[REST[8]] = {**ran(), **bad}
            self.assertEqual(self.run_(*self.two())[0], 2, bad)
        for gone in ("result", "exit_code", "started"):
            self.main[REST[8]] = {k: v for k, v in ran().items() if k != gone}
            self.assertEqual(self.run_(*self.two())[0], 2, gone)

    def test_what_records_py_writes(self):
        """tier3-design's case with the real records.py: four products, one with exit code 1 and no STOP. It returns 0; this check lists the row."""
        root = self.top / "root"
        (root / "smoke/rows").mkdir(parents=True)
        (root / "smoke/began").write_text("0\n")
        todo = []
        for i, row in enumerate(SMOKE):
            out = root / f"{row}.npz"
            import numpy as np
            np.savez(out, meta="{}")
            todo.append(f"{row}\t{out}\n")
            r = root / "smoke/rows" / row
            r.mkdir()
            for name, text in (("start", "1"), ("end", "2"), ("rc", "1" if i == 1 else "0"), ("cpus", "n 128")):
                (r / name).write_text(text + "\n")
        (root / "smoke/todo.tsv").write_text("".join(todo))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(records.end(root, "smoke", 1), 0)
        body = (root / "smoke/records.json").read_bytes()
        raw = f"== FILE smoke/records.json sha256={hashlib.sha256(body).hexdigest()} bytes={len(body)}\n".encode() + body
        rc, said, listed = self.run_(raw, printed("main", self.main))
        self.assertEqual((rc, listed), (1, [f"{SMOKE[1]} smoke: product, exit code 1"]), said)

    def test_the_command(self):
        for i, raw in enumerate(self.two()):
            (self.top / f"{i}").write_bytes(raw)
        got = subprocess.run([sys.executable, "-I", "-B", PKG / "exit_codes.py", self.top / "0", self.top / "1"], capture_output=True, text=True)
        self.assertEqual((got.returncode, got.stderr), (0, ""), got.stdout)
        self.assertEqual(subprocess.run([sys.executable, "-I", "-B", PKG / "exit_codes.py"], capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
