"""Tests of T1's second one-node pilot (T1 erratum 8, section 3): fs4_t1_pilot.py and sbatch_fs4_t1_pilot.sh.
tests/fs4_t1_pilot_mutation.py plants, for each test, a defect the named test must catch.

Rows: the pilot's five rows against the rerun queue's run.tsv. Inputs: the input check, and its pins against the committed
receipts. Report: erratum 8's time t and its line, and the deletion. Job: the batch script run here on a stand-in deploy
(stand-ins for scontrol, srun and the entry; the real GNU time, queue generator and helper).
Run: python3 -B nd-unfolding/tests/test_fs4_t1_pilot.py
"""
import contextlib
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
import fs4_t0_entry as T0  # noqa: E402
import fs4_t1_entry as E1  # noqa: E402
import fs4_t1_pilot as PI  # noqa: E402
import fs4_t1_queue as Q  # noqa: E402

for _m in (Q, PI):
    if not Path(_m.__file__).resolve().is_relative_to(ND.resolve()):
        raise SystemExit(f"{_m.__name__} was imported from {_m.__file__}, not this tree's {ND}")
E = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
FETCH = E / "fs4-t1-fleet-20261220/receipts/fetch-main-20261222T104714Z/root"
STEP3 = E / "fix-study-20261209/step3/rerun/receipts/fetch-62950872/FETCH-SHA256SUMS.txt"
PILOT1 = E / "fs4-t1-fleet-20261220/receipts/fetch-pilot-20261223T052137Z"  # the first pilot, which ran out of memory
PILOT = "/pscratch/sd/j/josephrb/fs4-t1-pilot-20261228"


class Rows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.q = Path(cls.tmp.name) / "queue"
        cls.doc = Q.build(REPO, Q.ROOT)
        Q.write(cls.doc, cls.q)
        cls.run_lines = (cls.q / PI.RUN_FILE).read_text().splitlines(True)
        cls.text = "".join(ln for ln in cls.run_lines if ln.split("\t")[0] in PI.PILOT_IDS)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_rows_are_erratum_8s_five_and_fit_a_node(self):
        cls = self.doc["classes"]
        self.assertEqual(sorted(PI.PILOT_IDS), ["fs4_T1B0_B_P3g", "fs4_T1B0_B_W3", "fs4_T1B0_stability_j16",
                                                "fs4_T1B0_stability_j17", "fs4_T1R_stability_j47"])
        self.assertEqual(len(self.text.splitlines()), 5)
        self.assertEqual(sorted(cls[i] for i in PI.PILOT_IDS), ["other"] * 2 + ["stability"] * 3)
        self.assertLessEqual(Q.MARGIN * sum(Q.PEAKS_GIB[cls[i]] for i in PI.PILOT_IDS), Q.NODE_GIB)
        for r in self.doc["run"]:
            self.assertEqual(PI.row_class(r[0]), cls[r[0]], "the pilot's classes are the queue's")

    def test_the_root_and_the_peaks_are_the_queues(self):
        self.assertEqual((PI.NEW_ROOT, PI.PEAKS_GIB), (Q.ROOT, Q.PEAKS_GIB))

    def test_the_first_pilots_longest_task_is_its_receipts(self):
        t = [ln.split("\t") for ln in (PILOT1 / "root/records/tasks.tsv").read_text().splitlines()]
        head, rows = t[0], [dict(zip(t[0], r)) for r in t[1:]]
        self.assertEqual(len(rows), 7, head)
        done = {r["task"]: float(r["elapsed_s"]) for r in rows if r["exit"] == "0"}
        self.assertEqual((len(done), max(done.values()), max(done, key=done.get)),
                         (6, PI.FIRST_PILOT_S, "fs4_T1R_stability_j46"))

    def test_only_root_and_out_differ_from_the_queues_rows(self):
        rows = PI.pilot_rows(self.text, PI.NEW_ROOT, PI.OLD_ROOT, f"{PILOT}/products")
        orig = [ln.split("\t") for ln in self.text.splitlines()]
        self.assertEqual((len(rows), [len(r) for r in rows]), (5, [len(r) for r in orig]))
        for new, old in zip(rows, orig):
            diff = [i for i, (a, b) in enumerate(zip(new, old)) if a != b]
            self.assertEqual([old[i - 1] for i in diff], ["--root", "--out"], old[0])
            self.assertEqual(new[diff[0]], "/pscratch/sd/j/josephrb/fs4-t1-20261210")
            self.assertEqual(new[diff[1]], old[diff[1]].replace(PI.NEW_ROOT, f"{PILOT}/products", 1))
            self.assertTrue(new[diff[1]].startswith(f"{PILOT}/products/runs/"))

    def test_the_real_entry_takes_the_rows_and_their_sets_are_checked(self):
        """What can be seen here of the real entry with the two paths changed: it reads each row, its audit hook does not
        refuse the pilot's paths, and the set members.json names for the row is among the files the pilot checks. The
        sets themselves are at NERSC only."""
        forbid = T0.roots(REPO)["forbid"]
        self.assertTrue(forbid)
        doc = json.loads((FETCH / "members.json").read_text())
        listed = {ln.split("  ", 1)[1] for ln in (FETCH / "log-prep/SHA256SUMS").read_text().splitlines()}
        for r in PI.pilot_rows(self.text, PI.NEW_ROOT, PI.OLD_ROOT, f"{PILOT}/products"):
            a = r[3:]
            self.assertEqual(E1.row(a[a.index("--") + 1:])["cell"].replace("T1,", "T1"), r[0].split("_")[1])
            for p in (r[5], r[r.index("--out") + 1], PI.SET_S):
                self.assertEqual(T0.touches(p, forbid), False, r[0])
            edges = doc["members"][doc["rows"][r[0]]]["edges"]
            self.assertTrue(edges == PI.SET_S or f"{edges}/INDEX.json" in listed, r[0])

    def test_a_row_that_names_the_root_elsewhere_is_refused(self):
        r, n = next(ln for ln in self.text.splitlines() if ln.startswith("fs4_T1R")), PI.NEW_ROOT
        out = f"--out\t{n}/runs/"
        for bad in (r + f"\t{n}/x", r.replace(out, "--out\t/pscratch/x/runs/"),
                    r.replace(out, f"--out\t{n}-b/runs/"),  # a sibling of the root
                    r + f"\t--out\t{n}/runs/y",
                    r.replace(f"--root\t{n}", f"--root\t{n}-other"), r.replace("\trun\t", "\tprep\t"),
                    r.replace("--task-id\tfs4_T1R", "--task-id\tfs4_T1B0")):
            self.assertNotEqual(bad, r)
            with self.assertRaises(PI.Refusal, msg=bad[-60:]):
                PI.pilot_rows(bad, n, PI.OLD_ROOT, f"{PILOT}/products")

    def test_a_run_file_that_is_not_the_committed_one_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "records").mkdir()
            sums = ND / Q.SUMS
            self.assertIn("5 rows", PI.make_rows(self.q, sums, out))
            self.assertEqual([ln.split("\t")[0] for ln in (out / "records/rows.tsv").read_text().splitlines()],
                             [ln.split("\t")[0] for ln in self.text.splitlines()])
            other = out / "q"
            other.mkdir()
            whole = "".join(self.run_lines)
            (other / PI.RUN_FILE).write_text(whole.replace("--iters\t5", "--iters\t6", 1))
            with self.assertRaisesRegex(PI.Refusal, "sha256"):
                PI.make_rows(other, sums, out)
            (other / "sums").write_text(f"{PI.sha256(other / PI.RUN_FILE)}  {PI.RUN_FILE}\n")
            with self.assertRaisesRegex(PI.Refusal, "sha256", msg="a queue and its sums that moved together"):
                PI.make_rows(other, other / "sums", out)
            one = next(ln for ln in self.run_lines if ln.startswith("fs4_T1B0_B_W3\t"))
            for text in (whole.replace(one, ""), whole + one):  # its own sums; a row missing, a row twice
                (other / PI.RUN_FILE).write_text(text)
                (other / "sums").write_text(f"{PI.sha256(other / PI.RUN_FILE)}  {PI.RUN_FILE}\n")
                with self.assertRaisesRegex(PI.Refusal, "each of the pilot's rows once"):
                    PI.make_rows(other, other / "sums", out, pin=PI.sha256(other / PI.RUN_FILE))


class Inputs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.old, self.s = Path(t.name) / "old", Path(t.name) / "edges"
        for f, b in (("sets/a/INDEX.json", "1"), ("sets/a/E1_ref.json", "2"), ("prep/a.json", "3"), ("members.json", "4")):
            (self.old / f).parent.mkdir(parents=True, exist_ok=True)
            (self.old / f).write_text(b)
        self.s.mkdir()
        for f in PI.SET_S_SHA256:
            (self.s / f).write_text(f)
        self.sums = self.old / "log-prep/SHA256SUMS"
        self.sums.parent.mkdir()
        self.sums.write_text("".join(f"{PI.sha256(self.old / f)}  {f}\n" for f in
                                     ("prep/a.json", "sets/a/E1_ref.json", "sets/a/INDEX.json")))
        self.kw = {"sums_sha": PI.sha256(self.sums), "n": 3, "members_sha": PI.sha256(self.old / "members.json"),
                   "s_sha": {f: PI.sha256(self.s / f) for f in PI.SET_S_SHA256}}

    def refusal(self, **kw):
        with self.assertRaises(PI.Refusal) as c:
            PI.check(self.old, self.s, **{**self.kw, **kw})
        return str(c.exception)

    def test_the_pins_are_the_committed_receipts(self):
        done = json.loads((FETCH / "log-prep/DONE").read_text())
        self.assertEqual((done["sums_sha256"], done["members_sha256"]), (PI.PREP_SUMS_SHA256, PI.MEMBERS_SHA256))
        sums = FETCH / "log-prep/SHA256SUMS"
        self.assertEqual((PI.sha256(sums), len(sums.read_text().splitlines())), (PI.PREP_SUMS_SHA256, PI.PREP_FILES))
        listed = dict(reversed(ln.split("  ", 1)) for ln in STEP3.read_text().splitlines())
        self.assertEqual({f: listed[f".{PI.SET_S}/{f}"] for f in PI.SET_S_SHA256}, PI.SET_S_SHA256)
        members = json.loads((FETCH / "members.json").read_text())["members"]
        s = [m for m in members.values() if m["edges"] == PI.SET_S]
        self.assertEqual(len(s), 1, "members.json reuses set S from the same place")
        self.assertEqual({"INDEX.json": s[0]["index_sha256"], **{f"E1_{r}.json": h for r, h in s[0]["role_files"].items()}},
                         PI.SET_S_SHA256)

    def test_every_missing_or_different_file_is_named(self):
        self.assertIn("3 prep files", PI.check(self.old, self.s, **self.kw))
        (self.old / "prep/a.json").unlink()
        (self.old / "sets/a/INDEX.json").write_text("other")
        (self.s / "E1_reg.json").unlink()
        why = self.refusal()
        for x in ("3 input files", f"MISSING {self.old}/prep/a.json", f"DIFFERENT {self.old}/sets/a/INDEX.json",
                  f"MISSING {self.s}/E1_reg.json"):
            self.assertIn(x, why)

    def test_a_bad_file_in_either_place_is_enough(self):
        (self.s / "INDEX.json").write_text("other")
        self.assertIn(f"1 input files are missing or different\nDIFFERENT {self.s}/INDEX.json", self.refusal())
        (self.s / "INDEX.json").write_text("INDEX.json")
        self.assertIn("3 prep files", PI.check(self.old, self.s, **self.kw))
        (self.old / "sets/a/E1_ref.json").write_text("other")
        self.assertIn(f"DIFFERENT {self.old}/sets/a/E1_ref.json", self.refusal())

    def test_a_link_counts_as_missing(self):
        p = self.old / "prep/a.json"
        p.rename(self.old / "elsewhere")
        p.symlink_to(self.old / "elsewhere")
        self.assertIn(f"MISSING {p}", self.refusal())

    def test_the_list_itself_is_checked_first(self):
        self.assertIn("DIFFERENT", self.refusal(sums_sha="0" * 64))
        self.assertIn("members.json", self.refusal(members_sha="0" * 64))
        self.assertIn("not 4 lines", self.refusal(n=4))
        self.sums.write_text(self.sums.read_text().replace("prep/a.json", "sets/../../x"))
        self.assertIn("under sets/ and prep/", self.refusal(sums_sha=PI.sha256(self.sums)))


def tasks(longest, peak=29.0, **kw):
    t = {"task": "fs4_T1R_stability_j46", "class": "stability", "exit": 0, "elapsed_s": longest, "peak_gib": 43.0,
         "start": "1.0", "end": "2.0"}
    return [{**t, **kw}, {**t, "task": "fs4_T1R_B_P2r", "class": "other", "elapsed_s": 5.0, "peak_gib": peak}]


class Report(unittest.TestCase):
    def test_an_empty_memory_reading_is_skipped_and_counted(self):
        with tempfile.TemporaryDirectory() as t:
            rec = Path(t) / "records"
            rec.mkdir()
            (rec / "rows.tsv").write_text("fs4_T1R_stability_j46\tx\n")
            for text, want in (("1\t2097152\n2\t\n3\t1048576\n4", (2, 2, 1.0)), ("", (0, 0, None)), (None, (0, 0, None))):
                if text is None:
                    (rec / "memavailable.tsv").unlink()
                else:
                    (rec / "memavailable.tsv").write_text(text)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(PI.report(Path(t)), 1)
                doc = json.loads((rec / "REPORT").read_text())
                self.assertEqual((doc["memavailable_readings"], doc["memavailable_lines_skipped"], doc["memavailable_min_gib"]), want)

    def test_t_and_its_line_of_the_table(self):
        slow = "STOP to the director: too slow for 0:45"
        for longest, t, line in ((100.0, 1094.06944, "run jobs of 0:45"),  # the first pilot's 999.84 s is the longest
                                 (1000.0, 1094.232, "run jobs of 0:45"), (2048.0, 2159.0, "run jobs of 0:45"),
                                 (2048.98, 2159.99568, "run jobs of 0:45"), (2048.99, 2160.00584, slow), (2846.0, 2969.768, slow)):
            ok, doc = PI.verdict(tasks(longest))
            self.assertEqual((ok, doc["t_s"], doc["line"]), (True, t, line), longest)

    def test_an_unfinished_task_is_a_stop(self):
        for kw in ({"exit": 124}, {"exit": 1}, {"exit": None}, {"elapsed_s": None}, {"peak_gib": None}, {"start": None}, {"end": None}):
            t = tasks(100.0, **kw)
            ok, doc = PI.verdict(t)
            self.assertEqual((ok, doc["t_s"], doc["not_finished"]), (False, None, [t[0]["task"]]), kw)
            self.assertIn("STOP", doc["line"])
        self.assertFalse(PI.verdict([])[0])

    def test_a_row_that_never_ran_is_named(self):
        """The report is about erratum 8's five rows, also if rows.tsv has lost one."""
        with tempfile.TemporaryDirectory() as t:
            rec, *ids = Path(t) / "records", *PI.PILOT_IDS
            rec.mkdir()
            for i in ids:
                for suffix, text in (("start", "1.0"), ("end", "2.0"), ("rc", "0"), ("time", "\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:00.00\n"
                                                                                       "\tMaximum resident set size (kbytes): 1048576\n")):
                    (rec / f"{i}.{suffix}").write_text(text + "\n")
            (rec / "rows.tsv").write_text("".join(f"{i}\tx\n" for i in ids))
            for lost, want in ((None, (0, [], "run jobs of 0:45")), (ids[-1], (1, [ids[-1]], "STOP to the director: a task failed or did not finish"))):
                if lost:
                    (rec / "rows.tsv").write_text("".join(f"{i}\tx\n" for i in ids[:-1]))
                    for p in rec.glob(f"{lost}.*"):
                        p.unlink()
                with contextlib.redirect_stdout(io.StringIO()):
                    rc = PI.report(Path(t))
                doc = json.loads((rec / "REPORT").read_text())
                self.assertEqual((rc, doc["not_finished"], doc["line"], doc["tasks"]), (*want, 5))

    def test_a_task_over_its_declared_peak_is_a_stop(self):
        doc = PI.verdict(tasks(100.0, peak=29.3))[1]
        self.assertEqual((doc["tasks_over_declared_peak"], doc["line"]), ([], "run jobs of 0:45"))
        for longest in (100.0, 2846.0):
            doc = PI.verdict(tasks(longest, peak=29.4))[1]
            self.assertEqual((doc["tasks_over_declared_peak"], doc["line"]),
                             (["fs4_T1R_B_P2r"], "STOP to the director: a task is over its declared peak"))

    def test_gnu_times_record_is_read_and_the_lanes_status_counts(self):
        with tempfile.TemporaryDirectory() as d:
            rec, i = Path(d), "fs4_T1B0_stability_j13"
            (rec / f"{i}.time").write_text("Command terminated by signal 9\n"
                                           "\tElapsed (wall clock) time (h:mm:ss or m:ss): 1:02:03\n"
                                           "\tMaximum resident set size (kbytes): 15728640\n\tExit status: 0\n")
            (rec / f"{i}.rc").write_text("137\n")
            t = PI.task(rec, i)
            self.assertEqual((t["elapsed_s"], t["peak_gib"], t["exit"], t["class"]), (3723.0, 15.0, 137, "stability"))
            self.assertEqual(PI.seconds("24:12.50"), 1452.5)
            self.assertIsNone(PI.task(rec, "fs4_T1B0_stability_j14")["exit"], "no record is not a success")

    def test_the_products_and_the_finished_tasks_logs_are_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            for f in ("products/runs/T1R/a.npz", "logs/a.log", "logs/b.log", "logs/c.log", "records/x"):
                (out / f).parent.mkdir(parents=True, exist_ok=True)
                (out / f).write_text("x")
            (out / "records/a.rc").write_text("0\n")
            (out / "records/b.rc").write_text("1\n")   # c left no status at all
            self.assertIn("['b.log', 'c.log']", PI.clean(out))
            self.assertEqual(sorted(p.name for p in out.iterdir()), ["logs", "records"])
            self.assertEqual(sorted(p.name for p in (out / "logs").iterdir()), ["b.log", "c.log"])
            self.assertIn("products/ (1 files)", (out / "records/DELETED").read_text())


# A stand-in entry: records its argv, writes a product and a log line, and fails or hangs for the ids the test names.
STUB_ENTRY = '''import json, os, signal, sys, time
from pathlib import Path
a = sys.argv[1:]; tid = a[a.index("--task-id") + 1]; side = Path(os.environ["PILOT_SIDE"])
(side / f"{tid}.json").write_text(json.dumps({"argv": a, "cwd": os.getcwd(), "cpus": os.environ.get("SLURM_CPUS_PER_TASK")}))
print("a log line of", tid)
out = Path(a[a.index("--out") + 1]); out.mkdir(parents=True, exist_ok=True); (out / f"{tid}.npz").write_text("p")
if tid in os.environ.get("PILOT_DEAF", "").split():
    signal.signal(signal.SIGTERM, signal.SIG_IGN); big = b"x" * (300 << 20)
if tid in os.environ.get("PILOT_HANG", "").split(): time.sleep(60)
sys.exit(1 if tid in os.environ.get("PILOT_FAIL", "").split() else 0)
'''


class Job(unittest.TestCase):
    """The batch script, run here."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        r = self.r = Path(t.name).resolve()
        self.D, self.OUT, self.side = r / "deploy", r / "scratch/fs4-t1-pilot-20261228", r / "side"
        nd, b = self.D / "nd-unfolding", r / "bin"
        for p in (nd, b, self.side, r / "scratch", r / "mods"):
            p.mkdir(parents=True)
        # the inputs: two prep files and set S, with the helper's pins moved to them
        old, s = r / "scratch/fs4-t1-old", r / "scratch/edges"
        for f in ("sets/a/INDEX.json", "prep/a.json", "members.json", "log-prep/SHA256SUMS"):
            (old / f).parent.mkdir(parents=True, exist_ok=True)
            (old / f).write_text(f)
        s.mkdir()
        for f in PI.SET_S_SHA256:
            (s / f).write_text(f)
        (old / "log-prep/SHA256SUMS").write_text("".join(f"{PI.sha256(old / f)}  {f}\n" for f in ("prep/a.json", "sets/a/INDEX.json")))
        self.old, self.s = old, s
        pins = {"OLD_ROOT": str(old), "SET_S": str(s), "SET_S_SHA256": {f: PI.sha256(s / f) for f in PI.SET_S_SHA256}}
        chk = {"sums_sha": PI.sha256(old / "log-prep/SHA256SUMS"), "n": 2, "members_sha": PI.sha256(old / "members.json")}
        (nd / "fs4_t1_pilot.py").write_text(
            f"import functools, sys\nsys.path.insert(0, {str(ND)!r})\nimport fs4_t1_pilot as p\n"
            f"for k, v in {pins!r}.items(): setattr(p, k, v)\np.check = functools.partial(p.check, **{chk!r})\nsys.exit(p.main())\n")
        (nd / "fs4_t1_queue.py").write_text(
            f"import sys\nsys.path.insert(0, {str(ND)!r})\nimport fs4_t1_queue as q\nsys.exit(q.main(sys.argv[1:]))\n")
        (nd / Q.SUMS).write_text((ND / Q.SUMS).read_text())
        (nd / "fs4_t1_entry.py").write_text(STUB_ENTRY)
        (self.D / "setup_salloc_env.sh").write_text(
            f'echo "$UNSET_VARIABLE"; [ -z "$PILOT_RACE" ] || mkdir "$PILOT_RACE"; export PYTHONPATH={str(r / "mods")!r} PATH={str(r / "envbin")!r}:"$PATH"\n')
        (r / "envbin").mkdir()  # the environment's python3; the one before it fails, as the nodes' own 3.6 would
        (r / "envbin/python3").write_text(f'#!/bin/bash\nexec {sys.executable} "$@"\n')
        (r / "envbin/python3").chmod(0o755)
        for m in ("lightgbm", "scipy"):
            (r / "mods" / f"{m}.py").write_text("")
        for name, text in {
                "python3": 'echo "a python3 from outside the environment" >&2; exit 99\n',
                "scontrol": 'echo "JobId=$3 QOS=${P_QOS:-gpu_regular} TimeLimit=${P_TL:-01:15:00}"\n',
                "srun": 'printf "%s\\n" "$@" > "$PILOT_SIDE/srun"\nwhile [ "${1#--}" != "$1" ]; do shift; done\n'
                        'export SLURM_CPUS_PER_TASK=16\nexec "$@"\n'}.items():
            (b / name).write_text("#!/bin/bash\n" + text)
            (b / name).chmod(0o755)
        g = ["git", "-C", str(self.D), "-c", "user.name=t", "-c", "user.email=t@t"]
        for a in (["git", "init", "-q", str(self.D)], g + ["add", "-A"], g + ["commit", "-q", "-m", "x"]):
            subprocess.run(a, check=True)
        self.pin = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        self.env = {**os.environ, "PATH": f"{b}:/usr/bin:/bin", "PILOT_SIDE": str(self.side),
                    "SLURM_JOB_ID": "77", "SLURM_JOB_NAME": "fs4t1_pilot", "SLURM_JOB_NUM_NODES": "1", "FS4_PILOT_SAMPLE_S": "1"}

    def cmd(self, out=None, pin=None):
        return ["bash", str(ND / "sbatch_fs4_t1_pilot.sh"), str(self.D), pin or self.pin, str(out or self.OUT)]

    def job(self, out=None, pin=None, **env):
        return subprocess.run(self.cmd(out, pin), capture_output=True, text=True, env={**self.env, **env}, timeout=300)

    def state(self):
        return {str(p.relative_to(self.r)): p.read_bytes() for d in (self.old, self.s) for p in sorted(d.rglob("*")) if p.is_file()}

    def test_a_whole_pilot(self):
        before = self.state()
        p = self.job()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        rows = [ln.split("\t") for ln in (self.OUT / "records/rows.tsv").read_text().splitlines()]
        self.assertEqual(len(rows), 5)
        for r in rows:
            ran = json.loads((self.side / f"{r[0]}.json").read_text())
            self.assertEqual((ran["argv"], ran["cwd"], ran["cpus"]), (r[3:], str(self.D), None), "the row's own command")
            self.assertEqual(r[5], str(self.old))
            self.assertTrue((self.OUT / f"records/{r[0]}.start").is_file() and (self.OUT / f"records/{r[0]}.end").is_file())
        self.assertEqual([x.name for x in self.OUT.iterdir()], ["records"], "the products and the logs are gone")
        doc = json.loads((self.OUT / "records/REPORT").read_text())
        self.assertEqual((doc["tasks"], doc["not_finished"], doc["line"]), (5, [], "run jobs of 0:45"))
        self.assertGreater(doc["memavailable_readings"], 0)
        self.assertGreater(doc["memavailable_min_gib"], 0)
        table = (self.OUT / "records/tasks.tsv").read_text().splitlines()
        self.assertEqual(len(table), 6)
        self.assertNotIn("None", "\n".join(table), "every task has its peak and times")
        self.assertIn("products/ (5 files)", (self.OUT / "records/DELETED").read_text())
        self.assertNotIn("a log line of", p.stdout + p.stderr, "no task's log is printed")
        self.assertEqual(self.state(), before, "nothing is written in the stopped root or set S")
        self.assertIn("--cpu-bind=none", (self.side / "srun").read_text())

    def test_a_failed_tasks_log_stays_and_its_products_go(self):
        bad = "fs4_T1B0_B_P3g"
        p = self.job(PILOT_FAIL=bad)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual(sorted(x.name for x in self.OUT.iterdir()), ["logs", "records"])
        self.assertEqual([x.name for x in (self.OUT / "logs").iterdir()], [f"{bad}.log"])
        self.assertEqual(json.loads((self.OUT / "records/REPORT").read_text())["not_finished"], [bad])
        self.assertEqual(len(list((self.OUT / "records").glob("*.rc"))), 5, "the other tasks still ran to their end")
        self.assertNotIn("a log line of", p.stdout + p.stderr)

    def test_a_task_past_the_deadline_is_ended_and_measured(self):
        slow = "fs4_T1R_stability_j47"
        p = self.job(PILOT_HANG=slow, FS4_PILOT_DEADLINE_S="20")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual((self.OUT / f"records/{slow}.rc").read_text().strip(), "124")
        t = PI.task(self.OUT / "records", slow)
        self.assertLess(t["elapsed_s"], 25)
        self.assertGreater(t["peak_gib"], 0)
        self.assertEqual(json.loads((self.OUT / "records/REPORT").read_text())["not_finished"], [slow])
        self.assertIn('DEADLINE_S="${FS4_PILOT_DEADLINE_S:-4200}"', (ND / "sbatch_fs4_t1_pilot.sh").read_text())

    def test_a_task_that_ignores_the_first_signal_is_killed_with_its_own_peak(self):
        slow = "fs4_T1R_stability_j47"
        p = self.job(PILOT_HANG=slow, PILOT_DEAF=slow, FS4_PILOT_DEADLINE_S="15")
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertEqual((self.OUT / f"records/{slow}.rc").read_text().strip(), "137")
        t = PI.task(self.OUT / "records", slow)
        self.assertGreater(t["peak_gib"], 0.29, "the task's peak, not timeout's")
        self.assertLess(t["elapsed_s"], 35)
        self.assertEqual(json.loads((self.OUT / "records/REPORT").read_text())["not_finished"], [slow])
        self.assertEqual([x.name for x in (self.OUT / "logs").iterdir()], [f"{slow}.log"])
        self.assertFalse((self.OUT / "products").exists())

    def test_a_cancelled_job_still_deletes_the_products(self):
        ids = " ".join(PI.PILOT_IDS)
        p = subprocess.Popen(self.cmd(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             env={**self.env, "PILOT_HANG": ids}, start_new_session=True)
        for _ in range(600):
            if len(list(self.OUT.glob("products/runs/**/*.npz"))) == 5:
                break
            time.sleep(0.1)
        else:
            self.fail("the tasks never wrote their products")
        os.killpg(p.pid, signal.SIGTERM)  # as scancel --full does
        out, err = p.communicate(timeout=60)
        self.assertEqual(p.returncode, 1, out + err)
        self.assertFalse((self.OUT / "products").exists(), out + err)
        self.assertTrue((self.OUT / "records/DELETED").is_file())

    def refused(self, p, why):
        self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
        self.assertIn(why, p.stderr)
        self.assertFalse(self.OUT.exists(), "a refusal writes nothing")
        self.assertEqual(list(self.side.iterdir()), [], "no task ran")

    def test_another_shape_of_job_is_refused(self):
        for why, env in (("QOS", {"P_QOS": "gpu_debug"}), ("QOS", {"P_QOS": "regular_1"}), ("TimeLimit", {"P_TL": "00:45:00"}),
                         ("1 node", {"SLURM_JOB_NUM_NODES": "2"}), ("job name", {"SLURM_JOB_NAME": "fs4t1_run_0"}),
                         ("Slurm job", {"SLURM_JOB_ID": ""})):
            with self.subTest(env=env):
                self.refused(self.job(**env), why)

    def test_a_deploy_off_its_pin_is_refused(self):
        self.refused(self.job(pin="0" * 40), "pinned")
        (self.D / "stray").write_text("x")
        self.refused(self.job(), "untracked")

    def test_a_missing_input_stops_the_job_before_any_task(self):
        (self.s / "E1_ref.json").unlink()
        (self.old / "prep/a.json").write_text("changed")
        p = self.job()
        self.refused(p, "inputs")
        self.assertIn("E1_ref.json", p.stderr)
        self.assertIn("prep/a.json", p.stderr)

    def test_the_pilots_directory_is_new_and_its_own(self):
        for out in (self.old, self.r / "scratch/fs4-t1-20261222", self.r / "scratch/fs4-t1-pilot-20261228/x"):
            p = self.job(out=out)
            self.assertEqual(p.returncode, 2)
            self.assertIn("not an absolute", p.stderr)
        s, n = "/pscratch/sd/j/josephrb", "fs4-t1-pilot-20261229"
        (self.r / "alias").symlink_to(f"{s}/fs4-t1-20261222")
        for out in (f"{s}/fs4-t1-20261210/{n}", f"{s}/fs4-t1-20261222/a/{n}", f"{s}/pfbs-20261210/edges/{n}", self.r / "alias" / n):
            with self.subTest(out=out):
                self.refused(self.job(out=out), "is inside /pscratch")
        for out in (f"{self.r}/scratch/x/../{n}", f"{self.r}/./{n}", f"{self.r}//{n}"):
            with self.subTest(out=out):
                self.refused(self.job(out=out), "a . or .. part")
        self.OUT.mkdir()
        (self.OUT / "keep").write_text("x")
        p = self.job()
        self.assertEqual((p.returncode, [x.name for x in self.OUT.iterdir()]), (2, ["keep"]), p.stderr)
        self.assertIn(f"{self.OUT} exists", p.stderr, "refused before the environment is loaded, not only by mkdir")

    def test_a_directory_made_by_another_job_meanwhile_is_left_alone(self):
        """Made after the check that it is new, before this job makes it."""
        p = self.job(PILOT_RACE=str(self.OUT))
        self.assertEqual((p.returncode, list(self.OUT.iterdir()), list(self.side.iterdir())), (2, [], []), p.stderr)
        self.assertIn("cannot make", p.stderr)

    def test_only_the_environments_python_is_used(self):
        """The nodes' /usr/bin/python3 is 3.6.15 (final-members-20261210/period-stage-20261210's receipt)."""
        code = [ln for ln in (ND / "sbatch_fs4_t1_pilot.sh").read_text().splitlines() if not ln.lstrip().startswith("#")]
        self.assertFalse([ln for ln in code if "/python" in ln], "no python by its path")
        (self.D / "setup_salloc_env.sh").write_text("true\n")  # an environment that brings no python3
        g = ["git", "-C", str(self.D), "-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(g + ["commit", "-qam", "y"], check=True)
        pin = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        self.refused(self.job(pin=pin), "lightgbm")

    def test_a_queue_that_is_not_the_committed_one_is_refused(self):
        """also when the committed sum that differs is another file's than the pilot's: the job checks the whole queue"""
        sums = self.D / "nd-unfolding" / Q.SUMS
        good = sums.read_text().splitlines()
        g = ["git", "-C", str(self.D), "-c", "user.name=t", "-c", "user.email=t@t"]
        for name in (PI.RUN_FILE, "prep.tsv"):
            with self.subTest(name=name):
                lines = ["0" * 64 + ln[64:] if ln.split()[1] == name else ln for ln in good]
                self.assertEqual(sum(a != b for a, b in zip(good, lines)), 1)
                sums.write_text("\n".join(lines) + "\n")
                subprocess.run(g + ["commit", "-qam", name], check=True)
                pin = subprocess.run(g + ["rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
                p = self.job(pin=pin)
                self.assertEqual(p.returncode, 2, p.stdout + p.stderr)
                self.assertIn("rows could not be made", p.stderr)
                self.assertEqual([x.name for x in self.OUT.iterdir()], ["records"])
                self.assertEqual(list(self.side.iterdir()), [], "no task ran")
                shutil.rmtree(self.OUT)


if __name__ == "__main__":
    unittest.main()
