"""How C4's development jobs end when something goes wrong: the second half of test_c4dev.py's rehearsals, with the same made-up inputs.

    python3 -B tests/test_ends.py [-v]

A file of its own, because launch_suites.py gives every test file 900 seconds and test_c4dev.py needed 576 of them on GitHub."""
import importlib.util
import shutil
import unittest
import unittest.mock
from pathlib import Path

spec = importlib.util.spec_from_file_location("test_c4dev", Path(__file__).with_name("test_c4dev.py"))
t = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t)
REAL, records = t.REAL, t.records


class Ends(t.Base):
    def test_3_a_failed_row_stops_the_rest(self):
        self.smoke_done()
        self.submit("main")
        self.say(fake="BREAK")
        got = self.job("main", lanes=2)
        self.assertEqual(got.returncode, 3, got.stdout)
        rec = self.records("main")
        self.assertEqual(rec["stop"], ["row h2_w64_k1_s700009 ended with 1 and no result"])
        self.assertTrue(sum(not d["started"] for d in rec["rows"].values()) > 20)
        self.assertIn("MemoryError", self.fetch("main").stdout)

    def test_8_the_time_ends(self):
        """Rows still running two minutes before the limit are ended, and the records are written; that is no STOP."""
        self.smoke_done()
        self.submit("main")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1,1,1,1,1,1,1"             # no reserve: rows start until the end
        self.say(fake="SLEEP", left=160)                     # the job ends its rows after 40 s; they would sleep for 60
        got = self.job("main", lanes=2)
        rec = self.records("main")
        self.assertEqual((got.returncode, rec["stop"]), (1, []), got.stdout + got.stderr)
        self.assertEqual(sum(d["started"] for d in rec["rows"].values()), 5)               # two lanes on each of two nodes, and one more after the refusal, which ends at once
        self.assertIn("4 were cut off or failed", got.stdout)
        cut = [d["seconds"] for d in rec["rows"].values() if d.get("cut_off")]
        self.assertTrue(len(cut) == 4 and min(cut) > 0, cut)                               # the time so far, for a redo's reserve

    def test_8b_cut_off_between_product_and_loss(self):
        """Such a row has no result. Nothing runs until its files are set aside, which needs a named permission; they are moved, not deleted."""
        self.smoke_done()
        self.submit("main")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1,1,1,1,1,1,1"
        self.say(fake="HALF", left=160)
        got = self.job("main", lanes=1)
        rec = self.records("main")
        half = sorted(r for r, d in rec["rows"].items() if d.get("half"))
        self.assertEqual((got.returncode, rec["stop"], half), (1, [], ["h3_w128_k1_s700001", "h3_w128_k1_s700002"]), got.stdout + got.stderr)
        self.assertFalse(any(rec["rows"][r]["result"] for r in half))
        self.assertIn(f"TO THE DIRECTOR AND tier3-design: a product without its loss file: {' '.join(half)}\n", got.stdout)
        self.assertNotIn("0.6931", got.stdout + self.fetch("main").stdout)
        with self.assertRaisesRegex(SystemExit, "STOP to the director .*: h3_w128_k1_s700001 h3_w128_k1_s700002"), \
                unittest.mock.patch.object(records, "rows", lambda p, real=records.rows: [(r, str(self.root) + q) for r, q in real(p)]):
            records.todo(self.here, "main", "1,1,1,1,1,1,1")
        shutil.copy(self.here / "main/records.json", self.top / "main.json")
        redo = ["redo1", "--records", self.top / "rec.json", "--earlier", self.top / "main.json", "--nodes", "2", "--time", "01:30:00", "--used", "2.5"]
        with self.assertRaisesRegex(AssertionError, "then --aside: a product without its loss file: h3_w128_k1_s700001 "):
            self.make(*redo)
        self.make(*redo, "--aside", "a test")
        old = {q.name: q.read_bytes() for q in (self.here / "dev/h3_w128/k1").iterdir()}
        loss = self.here / "dev/h3_w128/k1/nominal_a0_s700001.npz.loss.json"
        loss.touch()                                           # a complete result is never moved
        self.assertIn("is not a product without its loss file", self.submit("redo1", ok=False))
        loss.unlink()
        said = self.submit("redo1")
        self.assertIn("set aside: aside/main/h3_w128_k1_s700002\n", said)
        for r in half:
            n = f"nominal_a0_s{r[-6:]}.npz"
            self.assertEqual({q.name: q.read_bytes() for q in (self.here / "aside/main" / r).iterdir()}, {n: old[n], f"{n}.loss.json.partial-x": old[f"{n}.loss.json.partial-x"]})
        self.assertEqual({q.name for q in (self.here / "dev/h3_w128/k1").iterdir()}, {"nominal_a0_s700000.npz", "nominal_a0_s700000.npz.loss.json"})
        (self.here / "redo1.jobid").unlink()                   # as if sbatch had failed after the move: the submit can be repeated
        self.submit("redo1")
        self.args[self.args.index(f"{self.where}/job.sh") + 6] = "1400" + ",9000" * 6        # only the slowest class starts
        self.say(fake="", left=1500)
        got = self.job("redo1", lanes=1)
        self.assertTrue({self.records("redo1")["rows"][r]["result"] for r in half} == {"product"}, got.stdout + got.stderr)

    def test_3b_a_row_without_a_loss_file_stops_the_rest(self):
        self.smoke_done()
        self.submit("main")
        self.say(fake="NOLOSS")
        got = self.job("main", lanes=1)
        rec = self.records("main")
        self.assertEqual((got.returncode, len(rec["stop"]) in (1, 2)), (3, True), got.stdout)
        self.assertRegex(rec["stop"][0], r"^row h3_w128_k1_s70000[12] ended with 2 and no result$")

    def test_7b_another_torch(self):
        self.submit("smoke")
        for name, make in (("not the installed one", lambda q: q.write_text("x\n")), ("neither a file nor a folder", lambda q: q.symlink_to("a b"))):
            p = self.torch / "one-more"
            make(p)
            got = self.job("smoke", lanes=2)
            p.unlink()
            self.assertEqual((got.returncode, name in got.stdout, list((self.here / "smoke/rows").iterdir())), (2, True, []), got.stdout)
            shutil.rmtree(self.here / "smoke")
        if not REAL:
            self.say(threads="5 5")
            got = self.job("smoke", lanes=2)
            self.assertEqual((got.returncode, "STOP torch uses 5 threads, not 32: to the director" in got.stdout), (2, True), got.stdout)
            shutil.rmtree(self.here / "smoke")
            self.say(threads="5 32", dynamic="FALSE")              # ruling C4-THREADS-1222: then with MKL_DYNAMIC=FALSE, for the networks only
            got = self.job("smoke", lanes=2)
            self.assertEqual(got.returncode, 0, got.stdout + got.stderr + self.rows_said("smoke"))
            self.assertIn("threads 32 MKL_DYNAMIC FALSE;", self.records("smoke")["software"])

    def test_4_too_few_cpus_and_a_changed_file(self):
        self.smoke_done()
        self.submit("main")
        self.say(nproc=31)
        got = self.job("main", lanes=2)
        self.assertEqual((got.returncode, "may use 31 CPUs, not 32" in got.stdout, list((self.here / "main/rows").iterdir())), (3, True, []), got.stdout)
        shutil.rmtree(self.here / "main")
        with open(self.here / "repo/2d-unfolding/spl_refine.py", "a") as fh:
            fh.write("#\n")
        got = self.job("main", lanes=2)
        self.assertEqual((got.returncode, "a sent file changed" in got.stdout), (2, True))
        for p in ("main.jobid", "main"):
            q = self.here / p
            shutil.rmtree(q) if q.is_dir() else q.unlink()
        self.assertIn("a sent file changed", self.submit("main", ok=False))


if __name__ == "__main__":
    unittest.main()
