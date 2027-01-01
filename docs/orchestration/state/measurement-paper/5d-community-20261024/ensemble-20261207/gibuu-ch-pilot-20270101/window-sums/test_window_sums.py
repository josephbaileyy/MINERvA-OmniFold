"""Offline tests with invented events and logs: the real script under a stand-in for sacct, the evaluation, the launcher's gates."""
import contextlib
import functools
import hashlib
import io
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import hc_combine                                                    # noqa: E402
import test_connector                                                # noqa: E402
sys.path.insert(0, str(HERE))
import importlib.util                                                # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(f"ws_{name}", HERE/f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


build, ws, jr = load("build"), load("window_sums"), load("jump_ratio")
PW = "gibuuch-20270104T120000Z"
STEPS = {3001: .1, 3101: .1, 3002: .5, 3102: .5}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@functools.lru_cache(maxsize=None)
def sample(seed, hydrogen, jump=1.0, n=5000):
    """Rows as in FinalEvents.dat: 15 columns, the muon in any row of its event. Cross section ~ E, times jump above 20 GeV.
    Above 10 GeV ten times as many events with a tenth of the weight, for a small error."""
    rng = random.Random(seed)
    d = json.loads((HERE.parent/"flux_phi_t.json").read_text())
    bins = list(zip(d["edges"], d["edges"][1:], d["content"]))
    picks = rng.choices(bins, weights=[v*(10 if a >= 10 else 1) for a, b, v in bins], k=n)
    rows, scale = ["# Run Event ID Charge perweight x y z E px py pz history production enu"], (2 if hydrogen else 3)/n/6
    for i, (a, b, v) in enumerate(picks, 1):
        e = min(rng.uniform(a, b), 99.99)
        w = scale*e/(10 if a >= 10 else 1)*(jump if e >= 20 else 1)*rng.uniform(.5, 1.5)
        event = [(902, -1, w), (1, 1, 0 if hydrogen else w), (101, 1, w)]
        rng.shuffle(event)
        channel = 34 if hydrogen or i % 3 else (1, 35, 34)[i // 3 % 3]
        rows += [f"  1  {i}  {p}  {q}  {x:.12E}  0.0 0.0 9.0  1.2  0.1 0.1 0.9  0  {channel}  {e:.9E}" for p, q, x in event]
    return "\n".join(rows) + "\n"


class Reading(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d = Path(temp.name)
        self.w = self.d/"scratch"/PW
        (self.d/"bin").mkdir()
        self.state("COMPLETED")

    def state(self, text):
        p = self.d/"bin/sacct"
        p.write_text(f"#!/bin/bash\necho '{text}'\n")
        p.chmod(0o755)

    def make(self, jump=1.0, plant=None):
        """A finished run; pilot.json is made by the job's own functions."""
        (self.w/"gen").mkdir(parents=True)
        (self.w/"job.jobid").write_text("123\n")
        grids = {}
        for n in ws.TASKS:
            g = self.w/f"gen/{n}"
            g.mkdir()
            (g/"FinalEvents.dat").write_text(sample(n, n > 3100, jump))
            (g/"gibuu.log").write_text("".join(f" line {i} of the run\n" for i in range(5000)))
            (g/"rc").write_text("0\n")
        if plant:
            n, text = plant
            p = self.w/f"gen/{n}/gibuu.log"
            lines = p.read_text().splitlines(True)
            lines[2500] = text+"\n"
            p.write_text("".join(lines))
        here = os.getcwd()
        try:
            os.chdir(self.w)
            for k, n in ((1, 3001), (5, 3002)):
                grids[str(k/10)] = dict(C=hc_combine.task(n, k), H=hc_combine.task(n+100, k))
        finally:
            os.chdir(here)
        (self.w/"pilot.json").write_text(json.dumps(dict(grids=grids)))
        self.pin()
        return grids

    def pin(self):
        names = [f"gen/{n}/{f}" for n in ws.TASKS for f in ("FinalEvents.dat", "gibuu.log", "rc")] + ["pilot.json"]
        (self.w/"products.sha256").write_text("".join(f"{sha(self.w/n)}  {n}\n" for n in names))

    def listing(self):
        return {str(p): (p.lstat().st_mtime_ns, p.lstat().st_ctime_ns, p.lstat().st_size) for p in self.w.rglob("*")}

    def run_script(self, rc=0, name=PW):
        s = (HERE/"read_remote.sh").read_text()
        for key, value in (("P", self.d/"scratch"), ("PY", sys.executable)):
            s, n = re.subn(f"^{key}=.*$", f"{key}={value}", s, flags=re.M)
            self.assertEqual(n, 1)
        before = self.listing()
        r = subprocess.run(["/bin/bash", "-s", "read", name], input=s, text=True, capture_output=True, cwd=self.d, timeout=60,
                           env=dict(PATH=f"{self.d}/bin:/usr/bin:/bin", TMPDIR=str(self.d)))
        self.assertEqual(r.returncode, rc, (r.stdout[-2000:], r.stderr))
        self.assertEqual(before, self.listing(), "the reading changed the run's folder")
        out = self.d/"s.out"
        out.write_text(r.stdout)
        return out

    def result(self, out):
        return json.loads(out.read_text().split("BEGIN WINDOW-SUMS\n")[1].split("END WINDOW-SUMS")[0])

    def ratio(self, out, rc):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            try:
                got = jr.main(out)
            except ValueError as exc:
                got = 3
                print(exc)
        self.assertEqual(got, rc, said.getvalue())
        return said.getvalue()

    def test_good_run(self):
        grids = self.make()
        out = self.run_script()
        d = self.result(out)
        self.assertEqual(d["faults"], [])
        for n in ws.TASKS:
            run = d["runs"][str(n)]
            self.assertIsNone(run["log"]["FATAL"])
            self.assertIsNone(run["log"]["NOTICE"])
            self.assertEqual(run["log"]["all_lines"], 5000)
            own = hc_combine.events(self.w/f"gen/{n}/FinalEvents.dat")       # the job's own reader
            mu = [next(r for r in rows if r[2] == 902) for rows in own.values()]
            for lo, hi in ws.WINDOWS:
                w = [r[4] for r in mu if lo <= r[14] < hi]
                got = run["events"][f"{lo}-{hi}"]
                self.assertEqual(got["muons"], len(w))
                self.assertAlmostEqual(got["sum_w"], sum(w), places=12)
                self.assertAlmostEqual(got["sum_w2"], sum(x*x for x in w), places=14)
        self.assertEqual(len(grids), 2)
        said = self.ratio(out, 0)
        r, err = map(float, re.search(r"^R = (\S+) \+- (\S+)", said, re.M).groups())
        self.assertLess(abs(r-1), 4*err)
        self.assertLess(err, .05)

    def test_planted_jump(self):
        for jump in (.6, 1.5):
            with self.subTest(jump):
                self.make(jump)
                said = self.ratio(self.run_script(), 4)
                self.assertIn("A JUMP", said)
                self.assertIn("error texts (FATAL) in the logs: none", said)
                self.w.rename(self.d/f"old{jump}")

    def test_planted_error_line(self):
        cases = [(3001, "forrtl: severe (24): end-of-file", "FATAL", 4), (3102, " STOP: nothing to do", "FATAL", 4),
                 (3002, "energy below the bound", "NOTICE", 0), (3101, "a small stop: here", "NOTICE", 0)]
        for n, text, name, rc in cases:
            with self.subTest(text):
                self.make(plant=(n, text))
                out = self.run_script()
                log = self.result(out)["runs"][str(n)]["log"]
                self.assertEqual((log[name]["lines"], log[name]["first"]), (1, dict(line_number=2501, line=text)))
                if name == "NOTICE":
                    self.assertIsNone(log["FATAL"])
                self.ratio(out, rc)
                self.w.rename(self.d/f"old{n}")

    def test_faults_are_told(self):
        """Each fault: exit 3, the reason is printed, the evaluation gives no answer."""
        def change(n, f, new):
            p = self.w/f"gen/{n}/{f}"
            p.write_text(new(p.read_text()))

        def first_event_twice(text):
            i = next(x for x in text.splitlines() if x.split()[2] == "902")
            return text + i + "\n"
        cases = {
            "changed log": (lambda: change(3001, "gibuu.log", lambda t: t+"x\n"), "gibuu.log differs"),
            "no events": (lambda: (self.w/"gen/3101/FinalEvents.dat").unlink(), "FinalEvents.dat: [Errno 2]"),
            "link": (lambda: ((self.w/"gen/3002/gibuu.log").rename(self.d/"real.log"),
                              (self.w/"gen/3002/gibuu.log").symlink_to(self.d/"real.log")), "Errno 40"),
            "two muons": (lambda: (change(3001, "FinalEvents.dat", first_event_twice), self.pin()), "second or invalid muon"),
            "short row": (lambda: (change(3001, "FinalEvents.dat", lambda t: t+"1 2 3\n"), self.pin()), "bad row"),
            "a lost event": (lambda: (change(3001, "FinalEvents.dat", lambda t: "\n".join(t.splitlines()[:-3])+"\n"), self.pin()),
                             "another number or sum"),
            "no record": (lambda: (self.w/"pilot.json").unlink(), "products.sha256 or pilot.json"),
        }
        for label, (plant, reason) in cases.items():
            with self.subTest(label):
                self.make()
                plant()
                out = self.run_script(rc=3)
                self.assertIn(reason, " ".join(self.result(out)["faults"]))
                self.ratio(out, 3)
                self.w.rename(self.d/f"old-{label.replace(' ', '-')}")

    def test_script_stops(self):
        self.make()
        for name in ("gibuuch-1", PW+"/../x", "gibuuc-20270104T120000Z", "gibuuch-20270104T120001Z"):
            self.run_script(rc=2, name=name)
        for state in ("RUNNING", "PENDING", "SUSPENDED", ""):
            self.state(state)
            self.assertNotIn("WINDOW-SUMS", self.run_script(rc=2).read_text())
        self.state("FAILED")                             # the job ends so if neither grid passed
        self.run_script()

    def test_limits_and_flux(self):
        integral = jr.energy_flux()
        d = json.loads(jr.FLUX.read_text())
        brute = sum(v*(a+b)/2 for a, b, v in zip(d["edges"], d["edges"][1:], d["content"]) if 20 <= a < 30)
        self.assertAlmostEqual(integral["20-30"]/brute, 1, places=12)

        def runs(r):
            one = {w: dict(sum_w=integral[w], sum_w2=1e-20, muons=9) for w in integral}
            one["20-30"] = dict(one["20-30"], sum_w=integral["20-30"]*r)
            return {str(n): dict(log=dict(FATAL=None, NOTICE=None, all_lines=1),
                                 events=dict(one, all=dict(sum_w=2.0, sum_w2=1, muons=9))) for n in ws.TASKS}
        out = self.d/"x"
        for r, rc in ((.849, 4), (.851, 0), (.97, 0), (1.099, 0), (1.101, 4)):
            out.write_text("BEGIN WINDOW-SUMS\n"+json.dumps(dict(faults=[], runs=runs(r)))+"\nEND WINDOW-SUMS\nread rc=0\n")
            self.ratio(out, rc)
        # a target with a larger cross section weighs no more than the other
        two = json.loads(json.dumps(runs(1)))             # no rows shared between runs
        for n in ("3001", "3002"):
            for row in two[n]["events"].values():
                row["sum_w"] *= 5
            two[n]["events"]["20-30"]["sum_w"] *= 1.2
        self.assertAlmostEqual(jr.ratio(two, integral, list(two))[0], 1.1, places=12)

    def test_same_patterns_and_files(self):
        for name in ("FATAL", "NOTICE"):
            a, b = getattr(ws, name), getattr(hc_combine, name)
            self.assertEqual((a.pattern, a.flags), (b.pattern, b.flags))
        self.assertEqual(ws.LEPTONS, hc_combine.LEPTONS)
        self.assertEqual(jr.WINDOWS, ws.WINDOWS)
        self.assertEqual(jr.FLUX_SHA, hc_combine.hc_flux.SOURCE)
        for name, raw in build.render(HERE).items():
            self.assertEqual((HERE/name).read_bytes(), raw, name)
        sent = (HERE/"read_remote.sh").read_text()
        for word in ("sbatch", "scancel", "scontrol", "mkdir", "rm ", "mv ", "'w'", '"w"', "write("):
            self.assertNotIn(word, sent)


class Launcher(test_connector.Connector):
    """The small test's own harness: no connection is possible in it."""
    def setUp(self):
        # build the harness's fixture from this folder's two files
        self.old = test_connector.HERE
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        f = Path(fixture.name)
        for new, name in (("connect_gibuuchsums.sh", "connect_gibuuch.sh"), ("read_remote.sh", "submit_remote.sh")):
            (f/name).write_bytes((HERE/new).read_bytes())
        (f/"fetch_remote.sh").write_text("")
        test_connector.HERE = f
        self.addCleanup(setattr, test_connector, "HERE", self.old)
        super().setUp()
        (self.d/"read_remote.sh").write_bytes((HERE/"read_remote.sh").read_bytes())
        self.s = self.d/"read_remote.sh"

    def test_guards(self):
        for args, kw in [(("read", PW), dict(pin="0"*64)), (("read", PW), dict(token="ACK-COV2D-OTHER")),
                         (("read", PW+"/bad"), dict(rc=2)), (("read",), dict(rc=2)), (("submit",), dict(rc=2)),
                         (("fetch", PW), dict(rc=2)), (("read", PW), dict(rc=4, END_DATE="2001-01-01T00:00:00")),
                         (("read", PW, "--check-only"), dict(rc=0))]:
            with self.subTest(args=args, **kw):
                self.run_mock(*args, **kw)
        (self.d/"stop").touch()
        self.assertIn(b"no new NERSC step", self.run_mock("read", PW))
        (self.d/"stop").unlink()
        self.s.write_text("changed")
        self.assertIn(b"pinned", self.run_mock("read", PW))

    def test_snapshot(self):
        self.run_mock("read", PW, rc=0)
        self.assertIn(f"bash -s read {PW}", (self.d/"args").read_text())
        self.assertEqual((self.d/"received").read_bytes(), self.s.read_bytes())


del test_connector.Connector                                         # its own tests run from its own file

if __name__ == "__main__":
    unittest.main(verbosity=2)
